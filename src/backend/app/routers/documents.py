from typing import Optional, List, Dict, Any
from uuid import uuid4
from datetime import datetime, date, timezone
from pathlib import Path
import hashlib
import hmac
import json
import mimetypes
import os
import time
from fastapi import APIRouter, Depends, Query, HTTPException, status, Request, Header
from fastapi.responses import HTMLResponse, Response
import asyncpg
from app.config import settings
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, BaseMeta, current_actor_id, parse_multipart_form_body
from app.schemas.documents import (
    DocumentsSummaryOut,
    DocumentTypeOut,
    DocumentOut, DocumentCreateIn, DocumentUpdateIn,
    DocumentGenerateIn,
    DocumentAccessLogOut
)
from app.services.document_templates import render_document_html, ensure_official_saudi_document_types, OFFICIAL_SAUDI_DOCUMENT_TYPES
from app.services.deed_sync_service import sync_deed_from_document
from app.services.pdf_service import async_render_html_to_pdf_bytes, safe_content_disposition
from app.services.audit_service import AuditService
from app.services.pmc_scope_service import sync_contract_hierarchy_units, get_contract_scope_assets

VAULT_STORAGE_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent / "storage" / "documents"
MAX_DOC_UPLOAD_BYTES = 25 * 1024 * 1024


def _build_safe_vault_disk_name(doc_id: str, version_no: int, raw_file_name: str, force_pdf: bool = False) -> str:
    """
    Constructs a filesystem-safe disk filename strictly <= 180 UTF-8 bytes
    so long Arabic document titles + Arabic project/building names never trigger Errno 36 (NAME_MAX=255 bytes).
    """
    base = os.path.basename(raw_file_name or "document.pdf").replace(" ", "_").replace("/", "_").replace("\\", "_")
    if force_pdf and not base.lower().endswith(".pdf"):
        base = f"{base}.pdf"
    stem, ext = os.path.splitext(base)
    if force_pdf and not ext:
        ext = ".pdf"
    prefix = f"{doc_id}_v{version_no}_"
    max_stem_bytes = max(32, 180 - len(prefix.encode("utf-8")) - len(ext.encode("utf-8")))
    while len(stem.encode("utf-8")) > max_stem_bytes and len(stem) > 1:
        stem = stem[:-1]
    stem = stem.rstrip("_-") or "doc"
    return f"{prefix}{stem}{ext}"


def _sign_document_token(doc_id: str, action: str, exp_ts: int) -> str:
    msg = f"{doc_id}:{action}:{exp_ts}".encode("utf-8")
    return hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def _verify_document_token(doc_id: str, action: str, exp_ts: int, token: str) -> bool:
    if exp_ts < int(time.time()):
        return False
    expected = _sign_document_token(doc_id, action, exp_ts)
    return hmac.compare_digest(expected, token or "")


async def _resolve_doc_actor(conn: asyncpg.Connection, x_user_id: Optional[str], fallback_uid: Optional[str] = None) -> Optional[str]:
    cand = x_user_id or current_actor_id.get() or fallback_uid
    if cand and cand != "GUEST":
        ok = await conn.fetchval("SELECT user_id FROM users WHERE user_id = $1", cand)
        if ok:
            return ok
    return await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at ASC LIMIT 1")

router = APIRouter(tags=["Document Management"])

def normalize_arabic(text: str) -> str:
    """Normalize Arabic letters: alef variations to plain alef, teh marbuta to heh, alef maqsura to yeh."""
    if not text:
        return ""
    trans = str.maketrans({
        'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا',
        'ة': 'ه',
        'ى': 'ي',
    })
    return text.lower().translate(trans)

# ---------------------------------------------------------
# Summary / KPIs
# ---------------------------------------------------------
@router.get("/documents/summary", response_model=ResponseEnvelope[DocumentsSummaryOut])
async def get_documents_summary(conn: asyncpg.Connection = Depends(get_db)):
    total_docs = await conn.fetchval("SELECT count(*) FROM documents") or 0
    active_docs = await conn.fetchval("SELECT count(*) FROM documents WHERE status = 'ACTIVE'") or 0
    expiring_soon = await conn.fetchval(
        """
        SELECT count(*) FROM documents 
        WHERE status = 'ACTIVE' 
          AND expires_at IS NOT NULL 
          AND expires_at >= CURRENT_DATE 
          AND expires_at <= CURRENT_DATE + interval '30 days'
        """
    ) or 0
    expired = await conn.fetchval(
        "SELECT count(*) FROM documents WHERE expires_at IS NOT NULL AND expires_at < CURRENT_DATE"
    ) or 0
    total_access = await conn.fetchval("SELECT count(*) FROM document_access_log") or 0

    return ResponseEnvelope(data=DocumentsSummaryOut(
        total_documents=total_docs,
        active_documents=active_docs,
        expiring_soon_count=expiring_soon,
        expired_count=expired,
        total_access_events=total_access
    ))


# ---------------------------------------------------------
# Official Company Licenses & Expiry Tracking
# ---------------------------------------------------------
@router.get("/documents/company-licenses", response_model=ResponseEnvelope[Dict[str, Any]])
async def get_company_licenses(conn: asyncpg.Connection = Depends(get_db)):
    """
    Returns official enterprise compliance licenses and documents (CR, Fal, Balady, Civil Defense)
    with exact days remaining, validation status, and renewal warning indicators.
    """
    org = await conn.fetchrow("""
        SELECT organization_id, organization_code, legal_name, trade_name,
               cr_number, fal_license_number, fal_license_expiry,
               balady_license_number, balady_license_expiry,
               civil_defense_license_number, civil_defense_expiry,
               national_address, city, tax_number, metadata
        FROM organizations
        LIMIT 1
    """)
    org_dict = dict(org) if org else {}
    if isinstance(org_dict.get("metadata"), str):
        try:
            org_dict["metadata"] = json.loads(org_dict["metadata"])
        except Exception:
            pass

    docs = await conn.fetch("""
        SELECT d.document_id, dt.code AS document_type_code, dt.name AS document_type_name,
               d.file_name, d.storage_uri, d.issued_at, d.expires_at, d.status,
               d.notes, d.metadata,
               CURRENT_DATE as current_date,
               CASE 
                   WHEN d.expires_at IS NULL THEN NULL
                   ELSE (d.expires_at - CURRENT_DATE)
               END AS days_remaining,
               CASE 
                   WHEN d.expires_at IS NOT NULL AND d.expires_at < CURRENT_DATE THEN 'EXPIRED'
                   WHEN d.expires_at IS NOT NULL AND d.expires_at <= CURRENT_DATE + interval '60 days' THEN 'EXPIRING_SOON'
                   ELSE 'VALID'
               END AS compliance_status
        FROM documents d
        JOIN document_types dt ON d.document_type_id = dt.document_type_id
        WHERE d.organization_id = 'organization-1' AND d.document_id LIKE 'doc-comp-%'
        ORDER BY d.expires_at ASC NULLS LAST, d.issued_at DESC
    """)

    docs_list = []
    has_expiring_soon = False
    has_expired = False
    for r in docs:
        item = dict(r)
        if isinstance(item.get("metadata"), str):
            try:
                item["metadata"] = json.loads(item["metadata"])
            except Exception:
                pass
        if item.get("compliance_status") == "EXPIRING_SOON":
            has_expiring_soon = True
        elif item.get("compliance_status") == "EXPIRED":
            has_expired = True
        docs_list.append(item)

    return ResponseEnvelope(data={
        "organization": org_dict,
        "licenses": docs_list,
        "has_expiring_soon": has_expiring_soon,
        "has_expired": has_expired,
        "total_licenses": len(docs_list)
    })


@router.post("/documents/check-and-spawn-license-reminders", response_model=ResponseEnvelope[Dict[str, Any]])
async def check_and_spawn_license_reminders(
    threshold_days: int = Query(60, ge=1, le=365),
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Evaluates official company licenses. If any license is within threshold_days (default 60 days) of expiry,
    automatically generates an official renewal & compliance reminder task assigned to General Management.
    """
    total_docs = await conn.fetchval("""
        SELECT COUNT(*) FROM documents
        WHERE organization_id = 'organization-1'
          AND document_id LIKE 'doc-comp-%'
          AND status = 'ACTIVE'
    """)

    expiring_docs = await conn.fetch("""
        SELECT d.document_id, dt.name AS document_type_name, dt.code,
               d.file_name, d.expires_at,
               (d.expires_at - CURRENT_DATE) AS days_remaining
        FROM documents d
        JOIN document_types dt ON d.document_type_id = dt.document_type_id
        WHERE d.organization_id = 'organization-1'
          AND d.document_id LIKE 'doc-comp-%'
          AND d.status = 'ACTIVE'
          AND d.expires_at IS NOT NULL
          AND d.expires_at <= CURRENT_DATE + make_interval(days => $1)
          AND d.expires_at >= CURRENT_DATE
        ORDER BY d.expires_at ASC
    """, threshold_days)

    admin_user = await conn.fetchrow("SELECT user_id, full_name FROM users WHERE user_id = 'user-51' OR manager_user_id IS NULL ORDER BY (user_id = 'user-51') DESC LIMIT 1")
    admin_id = admin_user["user_id"] if admin_user else "user-1"

    spawned = []
    for doc in expiring_docs:
        doc_id = doc["document_id"]
        doc_name = doc["document_type_name"]
        days = doc["days_remaining"]
        exp_date = doc["expires_at"]

        existing = await conn.fetchrow("""
            SELECT task_id, title FROM tasks
            WHERE template_id = 'TASK_COMPANY_LICENSE_RENEWAL'
              AND title LIKE $1
              AND status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
        """, f"%{doc_id}%")

        if not existing:
            all_task_ids = await conn.fetch("SELECT task_id FROM tasks WHERE task_id LIKE 'task-%'")
            t_nums = [int(r["task_id"].split("-")[1]) for r in all_task_ids if r["task_id"].split("-")[1].isdigit()]
            next_t_num = max(t_nums) + 1 if t_nums else 1
            new_task_id = f"task-{next_t_num}"

            task_title = f"تجديد ترخيص رسمي: {doc_name} ({doc_id}) - ينتهي خلال {days} يوماً"
            pri = "URGENT" if days <= 15 else "HIGH"

            due_datetime = datetime.combine(exp_date, datetime.min.time(), tzinfo=timezone.utc)
            await conn.execute("""
                INSERT INTO tasks (
                    task_id, template_id, title,
                    priority, status, assigned_user_id, due_at, created_at
                ) VALUES (
                    $1, 'TASK_COMPANY_LICENSE_RENEWAL', $2,
                    $3, 'OPEN', $4, $5, NOW()
                )
            """, new_task_id, task_title, pri, admin_id, due_datetime)

            spawned.append({
                "task_id": new_task_id,
                "document_id": doc_id,
                "document_name": doc_name,
                "days_remaining": days,
                "expires_at": str(exp_date)
            })

    total_eval = total_docs or 0
    if not expiring_docs:
        msg = f"تم فحص {total_eval} تراخيص ووثائق رسمية للمنشأة. جميع التراخيص سارية المفعول ولا توجد تراخيص توشك على الانتهاء خلال {threshold_days} يوماً."
    elif spawned:
        msg = f"تم رصد {len(expiring_docs)} تراخيص توشك على الانتهاء، وتوليد {len(spawned)} مهام تجديد رسمية جديدة للإدارة العامة."
    else:
        msg = f"تم رصد {len(expiring_docs)} تراخيص توشك على الانتهاء، ومهام التجديد مفتوحة ومجدولة مسبقاً لدى الإدارة العامة."

    return ResponseEnvelope(data={
        "total_evaluated_count": total_eval,
        "expiring_soon_count": len(expiring_docs),
        "spawned_reminders_count": len(spawned),
        "threshold_days": threshold_days,
        "reminders": spawned,
        "message": msg
    })


# ---------------------------------------------------------
# Document Types Reference
# ---------------------------------------------------------
@router.get("/document-types", response_model=CollectionEnvelope[DocumentTypeOut])
async def list_document_types(conn: asyncpg.Connection = Depends(get_db)):
    count = await conn.fetchval("SELECT count(*) FROM document_types") or 0
    if count < len(OFFICIAL_SAUDI_DOCUMENT_TYPES):
        await ensure_official_saudi_document_types(conn)
    rows = await conn.fetch("SELECT document_type_id, code, name, expiry_required FROM document_types ORDER BY name ASC")
    data = [DocumentTypeOut(**dict(r)) for r in rows]
    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=1, page_size=len(data), total=len(data))
    )


# ---------------------------------------------------------
# Documents
# ---------------------------------------------------------
DOC_SELECT_FIELDS = """
    d.document_id,
    d.organization_id,
    d.document_type_id,
    dt.code AS document_type_code,
    dt.name AS document_type_name,
    d.customer_id,
    CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END AS customer_name,
    d.unit_id,
    u.unit_number,
    COALESCE(d.building_id, u.building_id) AS building_id,
    dbld.name AS building_name,
    COALESCE(d.project_id, u.project_id, dbld.project_id) AS project_id,
    COALESCE(dprj.name_ar, dprj.name_en) AS project_name,
    d.contract_id,
    con.contract_number,
    d.lead_id,
    d.opportunity_id,
    d.task_id,
    t.title AS task_title,
    d.notes,
    d.metadata,
    d.file_name,
    d.storage_uri,
    d.file_hash,
    d.version_no,
    d.issued_at,
    d.expires_at,
    d.status,
    d.uploaded_by_user_id,
    usr.full_name AS uploaded_by_name,
    d.created_at,
    CASE WHEN d.expires_at IS NOT NULL AND d.expires_at < CURRENT_DATE THEN true ELSE false END AS is_expired,
    CASE WHEN d.status = 'ACTIVE' AND d.expires_at IS NOT NULL AND d.expires_at >= CURRENT_DATE AND d.expires_at <= CURRENT_DATE + interval '30 days' THEN true ELSE false END AS is_expiring_soon
"""

DOC_FROM_JOINS = """
    FROM documents d
    LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
    LEFT JOIN customers c ON d.customer_id = c.customer_id
    LEFT JOIN units u ON d.unit_id = u.unit_id
    LEFT JOIN buildings dbld ON COALESCE(d.building_id, u.building_id) = dbld.building_id
    LEFT JOIN projects dprj ON COALESCE(d.project_id, u.project_id, dbld.project_id) = dprj.project_id
    LEFT JOIN contracts con ON d.contract_id = con.contract_id
    LEFT JOIN leads l ON d.lead_id = l.lead_id
    LEFT JOIN opportunities opp ON d.opportunity_id = opp.opportunity_id
    LEFT JOIN tasks t ON d.task_id = t.task_id
    LEFT JOIN users usr ON d.uploaded_by_user_id = usr.user_id
"""


async def _resolve_doc_asset_hierarchy(
    conn: asyncpg.Connection,
    project_id: Optional[str],
    building_id: Optional[str],
    unit_id: Optional[str],
) -> Dict[str, Optional[str]]:
    """Resolve missing building_id / project_id and display names from unit -> building -> project."""
    eff_unit_num = None
    eff_bld_id = building_id
    eff_bld_name = None
    eff_prj_id = project_id
    eff_prj_name = None

    if unit_id:
        u = await conn.fetchrow(
            """
            SELECT u.unit_number, u.building_id, b.name AS building_name,
                   COALESCE(u.project_id, b.project_id) AS project_id,
                   COALESCE(p.name_ar, p.name_en) AS project_name
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
            WHERE u.unit_id = $1
            """,
            unit_id,
        )
        if u:
            eff_unit_num = u["unit_number"]
            eff_bld_id = eff_bld_id or u["building_id"]
            eff_bld_name = u["building_name"]
            eff_prj_id = eff_prj_id or u["project_id"]
            eff_prj_name = u["project_name"]

    if eff_bld_id and (not eff_bld_name or not eff_prj_id):
        b = await conn.fetchrow(
            """
            SELECT b.name AS building_name, b.project_id, COALESCE(p.name_ar, p.name_en) AS project_name
            FROM buildings b
            LEFT JOIN projects p ON b.project_id = p.project_id
            WHERE b.building_id = $1
            """,
            eff_bld_id,
        )
        if b:
            eff_bld_name = eff_bld_name or b["building_name"]
            eff_prj_id = eff_prj_id or b["project_id"]
            eff_prj_name = eff_prj_name or b["project_name"]

    if eff_prj_id and not eff_prj_name:
        eff_prj_name = await conn.fetchval(
            "SELECT COALESCE(name_ar, name_en) FROM projects WHERE project_id = $1",
            eff_prj_id,
        )

    return {
        "unit_number": eff_unit_num,
        "building_id": eff_bld_id,
        "building_name": eff_bld_name,
        "project_id": eff_prj_id,
        "project_name": eff_prj_name,
    }


@router.get("/documents", response_model=CollectionEnvelope[DocumentOut])
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    document_type: Optional[str] = None,
    category: Optional[str] = None,
    customer_id: Optional[str] = None,
    unit_id: Optional[str] = None,
    building_id: Optional[str] = None,
    project_id: Optional[str] = None,
    contract_id: Optional[str] = None,
    lead_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    task_id: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    is_expired: Optional[bool] = None,
    is_expiring_soon: Optional[bool] = None,
    active_only: Optional[bool] = False,
    include_inherited: Optional[bool] = False,
    search: Optional[str] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1
    parent_bld_id: Optional[str] = None
    parent_prj_id: Optional[str] = None

    if document_type:
        conditions.append(f"dt.code = ${p_idx}")
        params.append(document_type.upper())
        p_idx += 1

    if category and category.strip().upper() != "ALL":
        cat = category.strip().upper()
        if cat == "COMPANY":
            conditions.append("(d.organization_id = 'organization-1' AND (d.document_id LIKE 'doc-comp-%' OR dt.code IN ('COMMERCIAL_REGISTER', 'FAL_LICENSE', 'MUNICIPAL_LICENSE', 'CIVIL_DEFENSE_LICENSE', 'COMMERCIAL_ACTIVITIES')))")
        elif cat == "INSPECTION":
            conditions.append("(dt.code ILIKE '%DILIGENCE%' OR dt.code ILIKE '%TAQEEM%' OR dt.code ILIKE '%BASELINE%' OR dt.code ILIKE '%SOIL%' OR dt.code ILIKE '%DEFECT%' OR dt.code ILIKE '%COMPARATIVE%')")
        elif cat == "OFFERS":
            conditions.append("(dt.code ILIKE '%OFFER%' OR dt.code ILIKE '%COUNTER%' OR dt.code ILIKE '%RESERVATION%')")
        elif cat == "CONTRACTS":
            conditions.append("(dt.code ILIKE '%CONTRACT%' OR dt.code ILIKE '%LEASE%' OR dt.code ILIKE '%AGREEMENT%' OR dt.code ILIKE '%HANDOVER%' OR dt.code ILIKE '%SECURITY_DEPOSIT%' OR dt.code ILIKE '%WORK_ORDER%')")
        elif cat == "MANAGEMENT":
            conditions.append("(dt.code IN ('MANAGEMENT_CONTRACT', 'OWNER_STATEMENT', 'MAINTENANCE_WORK_ORDER', 'SECURITY_DEPOSIT_SETTLEMENT'))")
        elif cat == "MARKETING":
            conditions.append("(dt.code IN ('ADVERTISING_MEDIA_CONTRACT', 'REGA_AD_AUTHORIZATION', 'CAMPAIGN_EXECUTION_ORDER', 'BROKERAGE_MARKETING_CONTRACT'))")
        elif cat == "FINANCE":
            conditions.append("(dt.code ILIKE '%INVOICE%' OR dt.code ILIKE '%RECEIPT%' OR dt.code ILIKE '%TAX%' OR dt.code ILIKE '%COMMISSION%' OR dt.code ILIKE '%OWNER_STATEMENT%' OR dt.code ILIKE '%MORTGAGE%')")
        elif cat == "LEGAL":
            conditions.append("(dt.code ILIKE '%DEED%' OR dt.code ILIKE '%ID%' OR dt.code ILIKE '%PASSPORT%' OR dt.code ILIKE '%LICENSE%' OR dt.code ILIKE '%PHOTO%' OR dt.code ILIKE '%AUTHORIZATION%')")

    if customer_id:
        conditions.append(f"d.customer_id = ${p_idx}")
        params.append(customer_id)
        p_idx += 1

    if unit_id:
        if include_inherited:
            u_parents = await conn.fetchrow(
                "SELECT u.building_id, COALESCE(u.project_id, b.project_id) AS eff_project_id FROM units u LEFT JOIN buildings b ON u.building_id = b.building_id WHERE u.unit_id = $1",
                unit_id,
            )
            if u_parents:
                parent_bld_id = u_parents["building_id"]
                parent_prj_id = u_parents["eff_project_id"]
        uid_idx = p_idx
        params.append(unit_id)
        p_idx += 1
        inh_parts = []
        if include_inherited and parent_bld_id:
            params.append(parent_bld_id)
            inh_parts.append(f"(d.building_id = ${p_idx} AND d.unit_id IS NULL)")
            p_idx += 1
        if include_inherited and parent_prj_id:
            params.append(parent_prj_id)
            inh_parts.append(f"(d.project_id = ${p_idx} AND d.building_id IS NULL AND d.unit_id IS NULL)")
            p_idx += 1
        extra_inh = f" OR {' OR '.join(inh_parts)}" if inh_parts else ""
        conditions.append(f"""(
            d.unit_id = ${uid_idx} OR
            d.opportunity_id IN (SELECT opportunity_id FROM opportunity_units WHERE unit_id = ${uid_idx}) OR
            d.lead_id IN (
                SELECT lead_id FROM lead_units WHERE unit_id = ${uid_idx}
                UNION
                SELECT lead_id FROM leads WHERE unit_id = ${uid_idx}
            ) OR
            d.contract_id IN (
                SELECT c2.contract_id FROM contracts c2
                LEFT JOIN reservations r2 ON c2.reservation_id = r2.reservation_id
                LEFT JOIN tenancies t2 ON c2.contract_number = t2.contract_number OR c2.contract_id = t2.contract_number
                LEFT JOIN opportunity_units ou2 ON c2.opportunity_id = ou2.opportunity_id
                WHERE COALESCE(r2.unit_id, t2.unit_id, ou2.unit_id) = ${uid_idx}
            ) OR
            (d.metadata->>'management_contract_id') IN (
                SELECT management_contract_id FROM managed_units WHERE unit_id = ${uid_idx}
            ){extra_inh}
        )""")

    if building_id:
        bid_idx = p_idx
        params.append(building_id)
        p_idx += 1
        extra_bld_inh = ""
        if include_inherited:
            parent_prj_id = await conn.fetchval("SELECT project_id FROM buildings WHERE building_id = $1", building_id)
            if parent_prj_id:
                params.append(parent_prj_id)
                extra_bld_inh = f" OR (d.project_id = ${p_idx} AND d.building_id IS NULL AND d.unit_id IS NULL)"
                p_idx += 1
        conditions.append(f"""(
            d.building_id = ${bid_idx} OR
            u.building_id = ${bid_idx} OR
            d.opportunity_id IN (
                SELECT ou.opportunity_id FROM opportunity_units ou
                JOIN units u2 ON ou.unit_id = u2.unit_id
                WHERE u2.building_id = ${bid_idx}
            ) OR
            d.lead_id IN (
                SELECT lu.lead_id FROM lead_units lu
                JOIN units u2 ON lu.unit_id = u2.unit_id
                WHERE u2.building_id = ${bid_idx}
                UNION
                SELECT l2.lead_id FROM leads l2
                JOIN units u2 ON l2.unit_id = u2.unit_id
                WHERE u2.building_id = ${bid_idx}
            ) OR
            d.contract_id IN (
                SELECT c2.contract_id FROM contracts c2
                LEFT JOIN reservations r2 ON c2.reservation_id = r2.reservation_id
                LEFT JOIN tenancies t2 ON c2.contract_number = t2.contract_number OR c2.contract_id = t2.contract_number
                LEFT JOIN opportunity_units ou2 ON c2.opportunity_id = ou2.opportunity_id
                JOIN units u2 ON COALESCE(r2.unit_id, t2.unit_id, ou2.unit_id) = u2.unit_id
                WHERE u2.building_id = ${bid_idx}
            ) OR
            (d.metadata->>'management_contract_id') IN (
                SELECT management_contract_id FROM managed_buildings WHERE building_id = ${bid_idx}
                UNION
                SELECT mu.management_contract_id FROM managed_units mu
                JOIN units u2 ON mu.unit_id = u2.unit_id
                WHERE u2.building_id = ${bid_idx}
            ){extra_bld_inh}
        )""")

    if project_id:
        conditions.append(f"""(
            d.project_id = ${p_idx} OR
            u.project_id = ${p_idx} OR
            dbld.project_id = ${p_idx} OR
            d.building_id IN (SELECT building_id FROM buildings WHERE project_id = ${p_idx}) OR
            d.opportunity_id IN (
                SELECT ou.opportunity_id FROM opportunity_units ou
                JOIN units u2 ON ou.unit_id = u2.unit_id
                LEFT JOIN buildings b2 ON u2.building_id = b2.building_id
                WHERE u2.project_id = ${p_idx} OR b2.project_id = ${p_idx}
            ) OR
            d.lead_id IN (
                SELECT lu.lead_id FROM lead_units lu
                JOIN units u2 ON lu.unit_id = u2.unit_id
                LEFT JOIN buildings b2 ON u2.building_id = b2.building_id
                WHERE u2.project_id = ${p_idx} OR b2.project_id = ${p_idx}
                UNION
                SELECT l2.lead_id FROM leads l2
                JOIN units u2 ON l2.unit_id = u2.unit_id
                LEFT JOIN buildings b2 ON u2.building_id = b2.building_id
                WHERE u2.project_id = ${p_idx} OR b2.project_id = ${p_idx}
            ) OR
            d.contract_id IN (
                SELECT c2.contract_id FROM contracts c2
                LEFT JOIN reservations r2 ON c2.reservation_id = r2.reservation_id
                LEFT JOIN tenancies t2 ON c2.contract_number = t2.contract_number OR c2.contract_id = t2.contract_number
                LEFT JOIN opportunity_units ou2 ON c2.opportunity_id = ou2.opportunity_id
                JOIN units u2 ON COALESCE(r2.unit_id, t2.unit_id, ou2.unit_id) = u2.unit_id
                LEFT JOIN buildings b2 ON u2.building_id = b2.building_id
                WHERE u2.project_id = ${p_idx} OR b2.project_id = ${p_idx}
            ) OR
            (d.metadata->>'management_contract_id') IN (
                SELECT management_contract_id FROM managed_projects WHERE project_id = ${p_idx}
                UNION
                SELECT mb.management_contract_id FROM managed_buildings mb
                JOIN buildings b2 ON mb.building_id = b2.building_id
                WHERE b2.project_id = ${p_idx}
                UNION
                SELECT mu.management_contract_id FROM managed_units mu
                JOIN units u2 ON mu.unit_id = u2.unit_id
                LEFT JOIN buildings b2 ON u2.building_id = b2.building_id
                WHERE u2.project_id = ${p_idx} OR b2.project_id = ${p_idx}
            )
        )""")
        params.append(project_id)
        p_idx += 1

    if contract_id:
        conditions.append(f"d.contract_id = ${p_idx}")
        params.append(contract_id)
        p_idx += 1

    deal_mode = bool(lead_id or opportunity_id)
    eff_lead_id: Optional[str] = lead_id
    eff_opp_ids: List[str] = [opportunity_id] if opportunity_id else []
    deal_campaign_id: Optional[str] = None
    deal_unit_ids: List[str] = []
    deal_building_ids: List[str] = []
    deal_project_ids: List[str] = []
    deal_pmc_ids: List[str] = []

    if deal_mode:
        if opportunity_id and not eff_lead_id:
            eff_lead_id = await conn.fetchval(
                "SELECT lead_id FROM opportunities WHERE opportunity_id = $1",
                opportunity_id,
            )
        if eff_lead_id and not eff_opp_ids:
            opp_rows_for_lead = await conn.fetch(
                "SELECT opportunity_id FROM opportunities WHERE lead_id = $1",
                eff_lead_id,
            )
            eff_opp_ids = [r["opportunity_id"] for r in opp_rows_for_lead if r["opportunity_id"]]

        lead_meta_row = None
        if eff_lead_id:
            lead_meta_row = await conn.fetchrow(
                "SELECT unit_id, building_id, project_id, campaign_id FROM leads WHERE lead_id = $1",
                eff_lead_id,
            )
            if lead_meta_row:
                deal_campaign_id = lead_meta_row["campaign_id"]

        # 1. Resolve active selected unit(s) of this deal (preferring narrowed opportunity_units when available)
        if eff_opp_ids:
            ou_u_rows = await conn.fetch(
                """
                SELECT DISTINCT unit_id FROM (
                    SELECT ou.unit_id FROM opportunity_units ou WHERE ou.opportunity_id = ANY($1::varchar[])
                    UNION
                    SELECT cu.unit_id FROM contract_units cu JOIN contracts cw ON cu.contract_id = cw.contract_id WHERE cw.opportunity_id = ANY($1::varchar[]) AND cw.status != 'CANCELLED'
                    UNION
                    SELECT tw.unit_id FROM tenancies tw WHERE tw.opportunity_id = ANY($1::varchar[]) AND tw.status != 'CANCELLED' AND tw.unit_id IS NOT NULL
                    UNION
                    SELECT tu.unit_id FROM tenancy_units tu JOIN tenancies tw2 ON tu.tenancy_id = tw2.tenancy_id WHERE tw2.opportunity_id = ANY($1::varchar[]) AND tw2.status != 'CANCELLED'
                    UNION
                    SELECT rw.unit_id FROM reservations rw WHERE rw.opportunity_id = ANY($1::varchar[]) AND rw.status != 'CANCELLED' AND rw.unit_id IS NOT NULL
                    UNION
                    SELECT idr.unit_id FROM investment_due_diligence_reports idr WHERE idr.opportunity_id = ANY($1::varchar[]) AND idr.unit_id IS NOT NULL
                ) du WHERE unit_id IS NOT NULL
                """,
                eff_opp_ids,
            )
            deal_unit_ids = [r["unit_id"] for r in ou_u_rows if r["unit_id"]]

        if not deal_unit_ids and eff_lead_id:
            lu_u_rows = await conn.fetch(
                """
                SELECT DISTINCT unit_id FROM (
                    SELECT lu.unit_id FROM lead_units WHERE lead_id = $1
                    UNION
                    SELECT l_u.unit_id FROM leads l_u WHERE l_u.lead_id = $1 AND l_u.unit_id IS NOT NULL
                ) dlu WHERE unit_id IS NOT NULL
                """,
                eff_lead_id,
            )
            deal_unit_ids = [r["unit_id"] for r in lu_u_rows if r["unit_id"]]

        # 2. Resolve parent building(s) & project(s) for legal asset document inheritance
        if deal_unit_ids:
            asset_p_rows = await conn.fetch(
                """
                SELECT DISTINCT u_p.building_id, COALESCE(u_p.project_id, b_p.project_id) AS eff_project_id
                FROM units u_p
                LEFT JOIN buildings b_p ON u_p.building_id = b_p.building_id
                WHERE u_p.unit_id = ANY($1::varchar[])
                """,
                deal_unit_ids,
            )
            deal_building_ids = list({r["building_id"] for r in asset_p_rows if r["building_id"]})
            deal_project_ids = list({r["eff_project_id"] for r in asset_p_rows if r["eff_project_id"]})
        elif lead_meta_row:
            if lead_meta_row["building_id"]:
                deal_building_ids = [lead_meta_row["building_id"]]
                b_prj = await conn.fetchval("SELECT project_id FROM buildings WHERE building_id = $1", lead_meta_row["building_id"])
                if b_prj:
                    deal_project_ids = [b_prj]
            if lead_meta_row["project_id"] and lead_meta_row["project_id"] not in deal_project_ids:
                deal_project_ids.append(lead_meta_row["project_id"])

        # 3. Resolve active Property Management Contracts (PMC) covering the selected unit(s), building(s), or project(s)
        if deal_unit_ids or deal_building_ids or deal_project_ids:
            pmc_rows = await conn.fetch(
                """
                SELECT DISTINCT mc.management_contract_id
                FROM management_contracts mc
                WHERE mc.status = 'ACTIVE'
                  AND (mc.end_date IS NULL OR mc.end_date >= CURRENT_DATE)
                  AND (
                      (cardinality($1::varchar[]) > 0 AND EXISTS (
                          SELECT 1 FROM managed_units mu WHERE mu.management_contract_id = mc.management_contract_id AND mu.unit_id = ANY($1::varchar[])
                      ))
                      OR (cardinality($2::varchar[]) > 0 AND EXISTS (
                          SELECT 1 FROM managed_buildings mb WHERE mb.management_contract_id = mc.management_contract_id AND mb.building_id = ANY($2::varchar[])
                      ))
                      OR (cardinality($3::varchar[]) > 0 AND EXISTS (
                          SELECT 1 FROM managed_projects mp WHERE mp.management_contract_id = mc.management_contract_id AND mp.project_id = ANY($3::varchar[])
                      ))
                  )
                """,
                deal_unit_ids,
                deal_building_ids,
                deal_project_ids,
            )
            deal_pmc_ids = [r["management_contract_id"] for r in pmc_rows if r["management_contract_id"]]

        deal_or_clauses: List[str] = []

        if eff_lead_id:
            lid_idx = p_idx
            params.append(eff_lead_id)
            p_idx += 1
            deal_or_clauses.append(
                f"(d.lead_id = ${lid_idx} OR opp.lead_id = ${lid_idx} OR con.lead_id = ${lid_idx} OR d.task_id IN (SELECT task_id FROM tasks WHERE lead_id = ${lid_idx}))"
            )

        if eff_opp_ids:
            oids_idx = p_idx
            params.append(eff_opp_ids)
            p_idx += 1
            deal_or_clauses.append(
                f"(d.opportunity_id = ANY(${oids_idx}::varchar[]) OR con.opportunity_id = ANY(${oids_idx}::varchar[]) OR d.task_id IN (SELECT task_id FROM tasks WHERE opportunity_id = ANY(${oids_idx}::varchar[])))"
            )

        # Include Marketing Campaign documents ONLY if this lead actually originated from / is linked to that campaign
        if deal_campaign_id:
            dcamp_idx = p_idx
            params.append(deal_campaign_id)
            p_idx += 1
            deal_or_clauses.append(
                f"(d.status = 'ACTIVE' AND (d.metadata->>'campaign_id') = ${dcamp_idx})"
            )

        # Include active legal/ownership/regulatory/PMC asset documents of the selected unit(s) (direct + inherited from Building/Project + active PMC)
        # Strict isolation: exclude documents tied to OTHER leads/opportunities/contracts or marketing campaigns
        asset_sub_clauses: List[str] = []
        if deal_unit_ids:
            du_idx = p_idx
            params.append(deal_unit_ids)
            p_idx += 1
            asset_sub_clauses.append(f"d.unit_id = ANY(${du_idx}::varchar[])")
        if deal_building_ids:
            db_idx = p_idx
            params.append(deal_building_ids)
            p_idx += 1
            asset_sub_clauses.append(f"(d.unit_id IS NULL AND d.building_id = ANY(${db_idx}::varchar[]))")
        if deal_project_ids:
            dp_idx = p_idx
            params.append(deal_project_ids)
            p_idx += 1
            asset_sub_clauses.append(f"(d.unit_id IS NULL AND d.building_id IS NULL AND d.project_id = ANY(${dp_idx}::varchar[]))")
        if deal_pmc_ids:
            dpmc_idx = p_idx
            params.append(deal_pmc_ids)
            p_idx += 1
            asset_sub_clauses.append(f"((d.metadata->>'management_contract_id') = ANY(${dpmc_idx}::varchar[]))")

        if asset_sub_clauses:
            deal_or_clauses.append(
                f"""(
                    d.status = 'ACTIVE'
                    AND (d.expires_at IS NULL OR d.expires_at >= CURRENT_DATE)
                    AND d.lead_id IS NULL
                    AND d.opportunity_id IS NULL
                    AND d.contract_id IS NULL
                    AND COALESCE(d.metadata->>'campaign_id', '') = ''
                    AND ({' OR '.join(asset_sub_clauses)})
                )"""
            )

        if deal_or_clauses:
            conditions.append(f"({' OR '.join(deal_or_clauses)})")
        else:
            conditions.append("FALSE")

    if task_id:
        conditions.append(f"d.task_id = ${p_idx}")
        params.append(task_id)
        p_idx += 1

    if status_filter:
        conditions.append(f"d.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if is_expired:
        conditions.append("d.expires_at IS NOT NULL AND d.expires_at < CURRENT_DATE")

    if is_expiring_soon:
        conditions.append("d.status = 'ACTIVE' AND d.expires_at IS NOT NULL AND d.expires_at >= CURRENT_DATE AND d.expires_at <= CURRENT_DATE + interval '30 days'")

    if active_only:
        conditions.append(
            """(
                d.status = 'ACTIVE'
                AND (d.expires_at IS NULL OR d.expires_at >= CURRENT_DATE)
                AND NOT EXISTS (
                    SELECT 1 FROM contracts c_exp
                    WHERE c_exp.contract_id = d.contract_id
                      AND (
                          c_exp.status IN ('EXPIRED', 'TERMINATED', 'CANCELLED')
                          OR (c_exp.end_date IS NOT NULL AND c_exp.end_date < CURRENT_DATE AND UPPER(COALESCE(c_exp.contract_type, '')) != 'SALE')
                      )
                )
                AND NOT EXISTS (
                    SELECT 1 FROM contracts c_ten
                    JOIN tenancies t_exp ON (t_exp.contract_number = c_ten.contract_number OR t_exp.contract_number = c_ten.contract_id)
                    WHERE c_ten.contract_id = d.contract_id
                      AND (t_exp.status IN ('EXPIRED', 'TERMINATED', 'CANCELLED') OR (t_exp.end_date IS NOT NULL AND t_exp.end_date < CURRENT_DATE))
                )
                AND NOT EXISTS (
                    SELECT 1 FROM management_contracts mc_exp
                    WHERE mc_exp.management_contract_id = (d.metadata->>'management_contract_id')
                      AND (mc_exp.status IN ('EXPIRED', 'TERMINATED', 'CANCELLED') OR (mc_exp.end_date IS NOT NULL AND mc_exp.end_date < CURRENT_DATE))
                )
            )"""
        )

    if search and search.strip():
        s_raw = f"%{search.strip()}%"
        s_norm = f"%{normalize_arabic(search.strip())}%"
        conditions.append(f"""(
            d.document_id ILIKE ${p_idx} OR
            d.file_name ILIKE ${p_idx} OR
            translate(lower(COALESCE(d.file_name, '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1} OR
            dt.code ILIKE ${p_idx} OR
            dt.name ILIKE ${p_idx} OR
            translate(lower(COALESCE(dt.name, '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1} OR
            c.first_name ILIKE ${p_idx} OR
            c.last_name ILIKE ${p_idx} OR
            c.company_name ILIKE ${p_idx} OR
            translate(lower(COALESCE(c.first_name || ' ' || c.last_name || ' ' || COALESCE(c.company_name, ''), '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1} OR
            c.mobile ILIKE ${p_idx} OR
            c.email ILIKE ${p_idx} OR
            u.unit_number ILIKE ${p_idx} OR
            con.contract_number ILIKE ${p_idx} OR
            d.lead_id ILIKE ${p_idx} OR
            d.opportunity_id ILIKE ${p_idx} OR
            d.task_id ILIKE ${p_idx} OR
            t.title ILIKE ${p_idx} OR
            translate(lower(COALESCE(t.title, '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1} OR
            d.notes ILIKE ${p_idx} OR
            translate(lower(COALESCE(d.notes, '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1} OR
            CAST(d.metadata AS text) ILIKE ${p_idx} OR
            translate(lower(COALESCE(CAST(d.metadata AS text), '')), 'أإآٱةى', 'ااااهي') LIKE ${p_idx + 1}
        )""")
        params.extend([s_raw, s_norm])
        p_idx += 2

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(
        f"""
        SELECT count(DISTINCT d.document_id)
        {DOC_FROM_JOINS}
        WHERE {where_clause}
        """,
        *params
    )

    query = f"""
        SELECT DISTINCT {DOC_SELECT_FIELDS}
        {DOC_FROM_JOINS}
        WHERE {where_clause}
        ORDER BY d.created_at DESC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = []
    for r in rows:
        item_dict = dict(r)
        if isinstance(item_dict.get("metadata"), str):
            try:
                item_dict["metadata"] = json.loads(item_dict["metadata"])
            except Exception:
                pass
        if include_inherited and unit_id:
            if parent_bld_id and item_dict.get("building_id") == parent_bld_id and not item_dict.get("unit_id"):
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"موروث من المبنى ({item_dict.get('building_name') or parent_bld_id})"
            elif parent_prj_id and item_dict.get("project_id") == parent_prj_id and not item_dict.get("building_id") and not item_dict.get("unit_id"):
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"موروث من المشروع ({item_dict.get('project_name') or parent_prj_id})"
            else:
                item_dict["is_inherited"] = False
                item_dict["source_label"] = "مباشر / عقد مرتبط"
        elif include_inherited and building_id:
            if parent_prj_id and item_dict.get("project_id") == parent_prj_id and not item_dict.get("building_id") and not item_dict.get("unit_id"):
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"موروث من المشروع ({item_dict.get('project_name') or parent_prj_id})"
            else:
                item_dict["is_inherited"] = False
                item_dict["source_label"] = "مباشر للمبنى"
        elif deal_mode:
            doc_meta = item_dict.get("metadata") if isinstance(item_dict.get("metadata"), dict) else {}
            doc_camp_id = doc_meta.get("campaign_id")
            doc_pmc_id = doc_meta.get("management_contract_id")
            doc_pmc_num = doc_meta.get("contract_number") or doc_meta.get("pmc_contract_number") or doc_pmc_id
            if item_dict.get("lead_id") or item_dict.get("opportunity_id") or item_dict.get("contract_id"):
                item_dict["is_inherited"] = False
                item_dict["source_label"] = "📄 مستند إجرائي خاص بالصفقة"
            elif doc_camp_id and deal_campaign_id and doc_camp_id == deal_campaign_id:
                item_dict["is_inherited"] = False
                item_dict["source_label"] = f"📣 مستند الحملة الإعلانية ({doc_camp_id})"
            elif doc_pmc_id and doc_pmc_id in deal_pmc_ids:
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"🔑 عقد إدارة الأملاك الساري للوحدة ({doc_pmc_num})"
            elif item_dict.get("unit_id") and item_dict.get("unit_id") in deal_unit_ids:
                item_dict["is_inherited"] = False
                item_dict["source_label"] = f"🏠 وثيقة قانونية للوحدة (#{item_dict.get('unit_number') or item_dict.get('unit_id')})"
            elif item_dict.get("building_id") in deal_building_ids and not item_dict.get("unit_id"):
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"🏢 موروث من المبنى ({item_dict.get('building_name') or item_dict.get('building_id')})"
            elif item_dict.get("project_id") in deal_project_ids and not item_dict.get("building_id") and not item_dict.get("unit_id"):
                item_dict["is_inherited"] = True
                item_dict["source_label"] = f"🏗️ موروث من المشروع ({item_dict.get('project_name') or item_dict.get('project_id')})"
        data.append(DocumentOut(**item_dict))

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.post("/documents/upload-url", response_model=ResponseEnvelope[Dict[str, Any]])
async def generate_document_upload_url(
    file_name: str = Query("document.pdf"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
):
    exp_ts = int(time.time()) + 3600
    sig = _sign_document_token(file_name, "UPLOAD", exp_ts)
    return ResponseEnvelope(
        data={
            "file_name": file_name,
            "upload_url": f"/api/v1/documents?expires={exp_ts}&token={sig}",
            "method": "POST",
            "expires_in_seconds": 3600,
        },
        meta=BaseMeta(),
    )


@router.post("/documents", response_model=ResponseEnvelope[DocumentOut], status_code=status.HTTP_201_CREATED)
async def create_document(
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    ct = request.headers.get("content-type", "")
    raw_file_bytes: Optional[bytes] = None
    if "multipart/form-data" in ct:
        fields, files = parse_multipart_form_body(ct, await request.body())
        uploaded_name = None
        if "file" in files:
            uploaded_name, raw_file_bytes, _ = files["file"]
        elif files:
            uploaded_name, raw_file_bytes, _ = next(iter(files.values()))
        parsed_meta = None
        if fields.get("metadata"):
            try:
                parsed_meta = json.loads(fields["metadata"])
            except Exception:
                parsed_meta = None
        payload = DocumentCreateIn(
            file_name=fields.get("file_name") or uploaded_name or "uploaded_document.bin",
            document_type_id=fields.get("document_type_id") or None,
            document_type_code=fields.get("document_type_code") or "TITLE_DEED",
            customer_id=fields.get("customer_id") or None,
            unit_id=fields.get("unit_id") or None,
            building_id=fields.get("building_id") or None,
            project_id=fields.get("project_id") or None,
            contract_id=fields.get("contract_id") or None,
            lead_id=fields.get("lead_id") or None,
            opportunity_id=fields.get("opportunity_id") or None,
            task_id=fields.get("task_id") or None,
            notes=fields.get("notes") or None,
            metadata=parsed_meta,
            issued_at=date.fromisoformat(fields["issued_at"][:10]) if fields.get("issued_at") else None,
            expires_at=date.fromisoformat(fields["expires_at"][:10]) if fields.get("expires_at") else None,
            status=fields.get("status") or "ACTIVE",
            uploaded_by_user_id=fields.get("uploaded_by_user_id") or None,
        )
    else:
        payload = DocumentCreateIn(**(await request.json()))

    org = await conn.fetchrow("SELECT organization_id FROM organizations WHERE status = 'ACTIVE' LIMIT 1")
    if not org:
        org = await conn.fetchrow("SELECT organization_id FROM organizations LIMIT 1")
    org_id = org["organization_id"]

    doc_type_id = payload.document_type_id
    code = (payload.document_type_code or "TITLE_DEED").upper()
    doc_type_name = "Document"

    if not doc_type_id and code:
        dt = await conn.fetchrow("SELECT document_type_id, name FROM document_types WHERE code = $1", code)
        if not dt and code in OFFICIAL_SAUDI_DOCUMENT_TYPES:
            await ensure_official_saudi_document_types(conn)
            dt = await conn.fetchrow("SELECT document_type_id, name FROM document_types WHERE code = $1", code)
        if dt:
            doc_type_id = dt["document_type_id"]
            doc_type_name = dt["name"]

    doc_id = await get_next_id(conn, "documents", "document")
    now = datetime.now(timezone.utc)

    if raw_file_bytes is not None:
        if len(raw_file_bytes) == 0:
            raise HTTPException(status_code=400, detail="Uploaded document file is empty.")
        if len(raw_file_bytes) > MAX_DOC_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="Uploaded document exceeds 25MB limit.")
        file_hash = hashlib.sha256(raw_file_bytes).hexdigest()
        VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        disk_name = _build_safe_vault_disk_name(doc_id, 1, payload.file_name, force_pdf=False)
        (VAULT_STORAGE_ROOT / disk_name).write_bytes(raw_file_bytes)
        storage_uri = f"vault://documents/{disk_name}"
    else:
        storage_uri = payload.storage_uri or f"vault://documents/{doc_id}/{payload.file_name}"
        file_hash = hashlib.sha256(f"{doc_id}-{payload.file_name}-{now.isoformat()}".encode()).hexdigest()

    user_id = await _resolve_doc_actor(conn, x_user_id, payload.uploaded_by_user_id)
    user_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", user_id) if user_id else None

    cust_name = None
    if payload.customer_id:
        c = await conn.fetchrow("SELECT customer_type, first_name, last_name, company_name FROM customers WHERE customer_id = $1", payload.customer_id)
        if c:
            from app.schemas.common import format_customer_display_name
            cust_name = format_customer_display_name(dict(c))

    asset_info = await _resolve_doc_asset_hierarchy(
        conn, payload.project_id, payload.building_id, payload.unit_id
    )
    unit_number = asset_info["unit_number"]
    eff_building_id = asset_info["building_id"]
    eff_building_name = asset_info["building_name"]
    eff_project_id = asset_info["project_id"]
    eff_project_name = asset_info["project_name"]

    contract_number = None
    if payload.contract_id:
        con = await conn.fetchrow("SELECT contract_number FROM contracts WHERE contract_id = $1", payload.contract_id)
        if con:
            contract_number = con["contract_number"]

    task_title = None
    if payload.task_id:
        t = await conn.fetchrow("SELECT title FROM tasks WHERE task_id = $1", payload.task_id)
        if t:
            task_title = t["title"]

    metadata_val = json.dumps(payload.metadata) if payload.metadata else None

    synced_meta = dict(payload.metadata) if payload.metadata else None

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO documents (
                document_id, organization_id, document_type_id, customer_id, unit_id, building_id, project_id, contract_id,
                lead_id, opportunity_id, task_id, notes, metadata,
                file_name, storage_uri, file_hash, version_no, issued_at, expires_at,
                status, uploaded_by_user_id, created_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13::jsonb, $14, $15, $16, 1, $17, $18, $19, $20, $21)
            """,
            doc_id, org_id, doc_type_id, payload.customer_id, payload.unit_id, eff_building_id, eff_project_id, payload.contract_id,
            payload.lead_id, payload.opportunity_id, payload.task_id, payload.notes, metadata_val,
            payload.file_name, storage_uri, file_hash, payload.issued_at, payload.expires_at,
            payload.status or "ACTIVE", user_id, now
        )

        # Synchronize structured deed record in `asset_deeds` when deed_number is provided
        if synced_meta:
            synced_deed_id = await sync_deed_from_document(
                conn=conn,
                doc_id=doc_id,
                doc_type_code=code,
                project_id=eff_project_id,
                building_id=eff_building_id,
                unit_id=payload.unit_id,
                issued_at=payload.issued_at,
                metadata=synced_meta,
            )
            if synced_deed_id:
                synced_meta["deed_id"] = synced_deed_id
                await conn.execute(
                    "UPDATE documents SET metadata = $1::jsonb WHERE document_id = $2",
                    json.dumps(synced_meta), doc_id,
                )

        # Log creation/upload action
        client_ip = request.client.host if request.client else "127.0.0.1"
        await conn.execute(
            """
            INSERT INTO document_access_log (
                document_id, user_id, action, accessed_at, ip_address
            ) VALUES ($1, $2, 'UPLOAD', $3, $4)
            """,
            doc_id, user_id, now, client_ip
        )
        await AuditService.record(
            conn, "DOCUMENT", doc_id, "UPLOAD", user_id=user_id,
            new_val={"file_name": payload.file_name, "version_no": 1, "file_hash": file_hash},
        )

    is_exp = bool(payload.expires_at and payload.expires_at < date.today())

    out = DocumentOut(
        document_id=doc_id,
        organization_id=org_id,
        document_type_id=doc_type_id,
        document_type_code=code,
        document_type_name=doc_type_name,
        customer_id=payload.customer_id,
        customer_name=cust_name,
        unit_id=payload.unit_id,
        unit_number=unit_number,
        building_id=eff_building_id,
        building_name=eff_building_name,
        project_id=eff_project_id,
        project_name=eff_project_name,
        contract_id=payload.contract_id,
        contract_number=contract_number,
        lead_id=payload.lead_id,
        opportunity_id=payload.opportunity_id,
        task_id=payload.task_id,
        task_title=task_title,
        notes=payload.notes,
        metadata=synced_meta,
        file_name=payload.file_name,
        storage_uri=storage_uri,
        file_hash=file_hash,
        version_no=1,
        issued_at=payload.issued_at,
        expires_at=payload.expires_at,
        status=payload.status or "ACTIVE",
        uploaded_by_user_id=user_id,
        uploaded_by_name=user_name,
        created_at=now,
        is_expired=is_exp,
        is_expiring_soon=False
    )
    return ResponseEnvelope(data=out)

@router.get("/documents/{document_id}", response_model=ResponseEnvelope[DocumentOut])
async def get_document(
    document_id: str,
    request: Request,
    conn: asyncpg.Connection = Depends(get_db)
):
    row = await conn.fetchrow(
        f"""
        SELECT {DOC_SELECT_FIELDS}
        {DOC_FROM_JOINS}
        WHERE d.document_id = $1
        """,
        document_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")

    item_dict = dict(row)
    if isinstance(item_dict.get("metadata"), str):
        try:
            item_dict["metadata"] = json.loads(item_dict["metadata"])
        except Exception:
            pass

    # Record access log
    default_user = await conn.fetchrow("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1")
    user_id = default_user["user_id"] if default_user else row["uploaded_by_user_id"]
    client_ip = request.client.host if request.client else "127.0.0.1"
    
    await conn.execute(
        """
        INSERT INTO document_access_log (
            document_id, user_id, action, accessed_at, ip_address
        ) VALUES ($1, $2, 'VIEW', NOW(), $3)
        """,
        document_id, user_id, client_ip
    )

    return ResponseEnvelope(data=DocumentOut(**item_dict))

async def hydrate_document_metadata(conn: asyncpg.Connection, doc_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enriches document metadata with live, accurate database records from linked
    Units, Projects, Buildings, Cities, Customers (Buyer/Tenant/Investor and Owner/Landlord/Seller),
    Leads, Opportunities, Offers, and Reservations.
    Guarantees no erroneous fallback numbers or placeholder party names.
    """
    meta = doc_data.get("metadata") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except Exception:
            meta = {}
    else:
        meta = dict(meta)

    unit_id = doc_data.get("unit_id") or meta.get("unit_id")
    customer_id = doc_data.get("customer_id") or meta.get("customer_id")
    lead_id = doc_data.get("lead_id") or meta.get("lead_id")
    opp_id = doc_data.get("opportunity_id") or meta.get("opportunity_id")

    # 1. Unit, Project, Building, City, and Owner Information
    if unit_id:
        u = await conn.fetchrow(
            """
            SELECT 
                u.unit_id, u.unit_number, u.asking_price, u.rent_price, u.area_sqm, u.floor_no, u.floor_label,
                b.name AS building_name,
                COALESCE(p.name_ar, p.name_en) AS project_name,
                ci.name_ar AS city_name,
                COALESCE(u.district_name, b.district_name, p.district_name) AS district_name,
                COALESCE(
                    CASE WHEN c_own.customer_type = 'COMPANY' AND COALESCE(TRIM(c_own.company_name), '') <> '' THEN c_own.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c_own.first_name, ''), ' ', COALESCE(c_own.last_name, ''))), ''), c_own.company_name) END,
                    CASE WHEN c_dev.customer_type = 'COMPANY' AND COALESCE(TRIM(c_dev.company_name), '') <> '' THEN c_dev.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c_dev.first_name, ''), ' ', COALESCE(c_dev.last_name, ''))), ''), c_dev.company_name) END
                ) AS owner_name,
                CASE WHEN c_dev.customer_type = 'COMPANY' AND COALESCE(TRIM(c_dev.company_name), '') <> '' THEN c_dev.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c_dev.first_name, ''), ' ', COALESCE(c_dev.last_name, ''))), ''), c_dev.company_name) END AS developer_name,
                COALESCE(c_own.mobile, c_dev.mobile) AS owner_mobile
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
            LEFT JOIN cities ci ON COALESCE(u.city_id, b.city_id, p.city_id) = ci.city_id
            LEFT JOIN customers c_own ON COALESCE(u.owner_customer_id, b.owner_customer_id) = c_own.customer_id
            LEFT JOIN customers c_dev ON COALESCE(u.developer_customer_id, b.developer_customer_id, p.developer_customer_id) = c_dev.customer_id
            WHERE u.unit_id = $1
            """,
            unit_id
        )
        if u:
            if not meta.get("unit_number"):
                meta["unit_number"] = u["unit_number"]
            if u["area_sqm"] and not meta.get("area_sqm"):
                meta["area_sqm"] = float(u["area_sqm"])
            if u["asking_price"] and not meta.get("asking_price"):
                meta["asking_price"] = float(u["asking_price"])
            if u["rent_price"] and not meta.get("rent_price"):
                meta["rent_price"] = float(u["rent_price"])
            if u["city_name"] and not meta.get("city_name"):
                meta["city_name"] = u["city_name"]
            if u["district_name"] and not meta.get("district_name"):
                meta["district_name"] = u["district_name"]
            if u["floor_label"] and not meta.get("floor_label"):
                meta["floor_label"] = u["floor_label"]
            if u["developer_name"] and not meta.get("developer_name"):
                meta["developer_name"] = u["developer_name"]
            if u["project_name"] and not meta.get("project_name"):
                meta["project_name"] = u["project_name"]
            if u["building_name"] and not meta.get("building_name"):
                meta["building_name"] = u["building_name"]
            
            p_label = u["project_name"] or u["building_name"] or u["district_name"] or u["city_name"] or "العقار"
            if not meta.get("property_name") or "العقار محل" in str(meta.get("property_name", "")):
                meta["property_name"] = f"{p_label} - وحدة {u['unit_number']}".strip()
            
            owner_resolved = u["owner_name"] or (f"مالك {p_label}" if p_label else "مالك العقار المعتمد")
            if not meta.get("owner_name") or meta.get("owner_name") in ("مالك العقار المعتمد", "المالك / شركة الاستثمار العقاري"):
                meta["owner_name"] = owner_resolved
            if not meta.get("seller_name") or meta.get("seller_name") in ("مالك العقار المعتمد", "المالك / شركة الاستثمار العقاري"):
                meta["seller_name"] = owner_resolved

    # 2. Customer (Buyer / Tenant / Investor) Information
    if customer_id:
        c = await conn.fetchrow(
            """
            SELECT customer_id, customer_type, first_name, last_name, company_name, mobile
            FROM customers WHERE customer_id = $1
            """,
            customer_id
        )
        if c:
            from app.schemas.common import format_customer_display_name
            c_name = format_customer_display_name(dict(c))
            if (c["customer_type"] or "").upper() == "COMPANY":
                rep = f"{c['first_name'] or ''} {c['last_name'] or ''}".strip()
                if rep and rep.lower() != "new customer" and not meta.get("authorized_person_name"):
                    meta["authorized_person_name"] = rep
            if not meta.get("customer_name") or meta.get("customer_name") in ("العميل", "العميل المستفيد", "العميل مقدم العرض"):
                meta["customer_name"] = c_name
            if not meta.get("buyer_name"):
                meta["buyer_name"] = c_name
            if not meta.get("party_b"):
                meta["party_b"] = c_name
            if not meta.get("customer_mobile"):
                meta["customer_mobile"] = c["mobile"]

    # 3. Lead Inquiry Type & Budget
    if lead_id:
        l = await conn.fetchrow("SELECT inquiry_type, budget_min, budget_max FROM leads WHERE lead_id = $1", lead_id)
        if l and l["inquiry_type"]:
            meta["inquiry_type"] = l["inquiry_type"]

    # 4. Opportunity, Latest Offer, Reservation, and Inspection Report
    if opp_id:
        opp = await conn.fetchrow("SELECT expected_value, stage, lead_id FROM opportunities WHERE opportunity_id = $1", opp_id)
        if opp:
            if not meta.get("inquiry_type") and opp["lead_id"]:
                inq = await conn.fetchval("SELECT inquiry_type FROM leads WHERE lead_id = $1", opp["lead_id"])
                if inq:
                    meta["inquiry_type"] = inq
            if opp["expected_value"] and not meta.get("expected_value"):
                meta["expected_value"] = float(opp["expected_value"])

        # Latest offer
        offer = await conn.fetchrow(
            "SELECT * FROM offers WHERE opportunity_id = $1 ORDER BY submitted_at DESC LIMIT 1",
            opp_id
        )
        if offer:
            meta.setdefault("offer_id", offer["offer_id"])
            meta.setdefault("offer_amount", float(offer["offer_amount"]))
            meta.setdefault("offer_status", offer["status"])
            meta.setdefault("decision", offer["status"])
            if offer["valid_until"] and not meta.get("valid_until"):
                meta["valid_until"] = offer["valid_until"].isoformat()
            if offer.get("concession_types") and not meta.get("concession_types"):
                meta["concession_types"] = offer["concession_types"]
            if offer.get("concessions_details") and not meta.get("concessions_details"):
                meta["concessions_details"] = offer["concessions_details"]
            if offer.get("approval_justification") and not meta.get("approval_justification"):
                meta["approval_justification"] = offer["approval_justification"]
            if offer.get("installments_schedule") and not meta.get("installments_schedule"):
                raw_os = offer["installments_schedule"]
                meta["installments_schedule"] = json.loads(raw_os) if isinstance(raw_os, str) else raw_os
            if offer.get("status") == "PENDING_APPROVAL":
                meta["requires_manager_approval"] = True

        # Latest reservation
        res = await conn.fetchrow(
            "SELECT * FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC LIMIT 1",
            opp_id
        )
        if res:
            meta.setdefault("reservation_id", res["reservation_id"])
            meta.setdefault("reservation_number", res["reservation_number"])
            if res["deposit_amount"]:
                meta.setdefault("deposit_amount", float(res["deposit_amount"]))
            if res["expires_at"] and not meta.get("expires_at"):
                meta["expires_at"] = res["expires_at"].isoformat()

        # Latest inspection report
        report_ref = meta.get("report_ref") or meta.get("report_id")
        ddr = None
        if report_ref:
            ddr = await conn.fetchrow(
                "SELECT * FROM investment_due_diligence_reports WHERE report_id = $1",
                report_ref
            )
        if not ddr and opp_id:
            ddr = await conn.fetchrow(
                "SELECT * FROM investment_due_diligence_reports WHERE opportunity_id = $1 ORDER BY created_at DESC LIMIT 1",
                opp_id
            )
        if not ddr and unit_id:
            ddr = await conn.fetchrow(
                "SELECT * FROM investment_due_diligence_reports WHERE unit_id = $1 ORDER BY created_at DESC LIMIT 1",
                unit_id
            )
        if ddr:
            meta.setdefault("report_id", ddr["report_id"])
            meta.setdefault("report_ref", ddr["report_id"])
            if ddr["estimated_capex_sar"] is not None:
                meta.setdefault("estimated_capex_sar", float(ddr["estimated_capex_sar"]))
            if ddr["suggested_price_adjustment_sar"] is not None:
                meta.setdefault("suggested_price_adjustment_sar", float(ddr["suggested_price_adjustment_sar"]))
            if ddr["structural_condition"]:
                meta.setdefault("structural_condition", ddr["structural_condition"])
            if ddr["building_age_years"] is not None:
                meta.setdefault("building_age_years", ddr["building_age_years"])
            if ddr["saudi_building_code_compliant"] is not None:
                meta.setdefault("saudi_building_code_compliant", ddr["saudi_building_code_compliant"])
            if ddr["hvac_status"]:
                meta.setdefault("hvac_status", ddr["hvac_status"])
            if ddr["elevators_status"]:
                meta.setdefault("elevators_status", ddr["elevators_status"])
            if ddr["roofing_and_insulation_status"]:
                meta.setdefault("roofing_and_insulation_status", ddr["roofing_and_insulation_status"])
            if ddr["plumbing_network_status"]:
                meta.setdefault("plumbing_network_status", ddr["plumbing_network_status"])
            if ddr["electrical_network_status"]:
                meta.setdefault("electrical_network_status", ddr["electrical_network_status"])
            if ddr["fire_safety_compliance"]:
                meta.setdefault("fire_safety_compliance", ddr["fire_safety_compliance"])
            if ddr["technical_notes"]:
                meta.setdefault("technical_notes", ddr["technical_notes"])
            if ddr["actual_occupancy_rate"] is not None:
                meta.setdefault("actual_occupancy_rate", float(ddr["actual_occupancy_rate"]))
                meta.setdefault("occupancy_rate", f"{float(ddr['actual_occupancy_rate']):.1f}%")
            if ddr["occupied_units_count"] is not None:
                meta.setdefault("occupied_units", int(ddr["occupied_units_count"]))
                meta.setdefault("occupied_units_count", int(ddr["occupied_units_count"]))
            if ddr["total_units_inspected"] is not None:
                occ_cnt = int(ddr["occupied_units_count"] or 1)
                tot_cnt = max(int(ddr["total_units_inspected"] or 1), occ_cnt)
                meta.setdefault("total_units", tot_cnt)
                meta.setdefault("total_units_inspected", tot_cnt)
            if ddr["rent_roll_verified"] is not None:
                meta.setdefault("rent_roll_verified", ddr["rent_roll_verified"])
            if ddr["property_manager_interview_notes"]:
                meta.setdefault("property_manager_interview_notes", ddr["property_manager_interview_notes"])
                meta.setdefault("property_manager_notes", ddr["property_manager_interview_notes"])
            if ddr["commercial_viability_score"] is not None:
                meta.setdefault("commercial_viability_score", ddr["commercial_viability_score"])
            if ddr["recommendation"]:
                meta.setdefault("recommendation", ddr["recommendation"])
            if ddr["purchase_price_sar"] is not None:
                meta.setdefault("purchase_price", float(ddr["purchase_price_sar"]))
                meta.setdefault("asking_price", float(ddr["purchase_price_sar"]))
            if ddr["gross_annual_rent_sar"] is not None:
                meta.setdefault("gross_annual_rent", float(ddr["gross_annual_rent_sar"]))
                meta.setdefault("gross_rent", float(ddr["gross_annual_rent_sar"]))
            if ddr["vacancy_allowance_sar"] is not None:
                meta.setdefault("annual_vacancy_allowance", float(ddr["vacancy_allowance_sar"]))
                meta.setdefault("vacancy_allowance", float(ddr["vacancy_allowance_sar"]))
            if ddr["effective_gross_income_sar"] is not None:
                meta.setdefault("effective_gross_income", float(ddr["effective_gross_income_sar"]))
            if ddr["operating_expenses_opex_sar"] is not None:
                meta.setdefault("annual_operating_expenses", float(ddr["operating_expenses_opex_sar"]))
                meta.setdefault("operating_expenses", float(ddr["operating_expenses_opex_sar"]))
            if ddr["net_operating_income_noi_sar"] is not None:
                meta.setdefault("net_operating_income", float(ddr["net_operating_income_noi_sar"]))
                meta.setdefault("target_noi", float(ddr["net_operating_income_noi_sar"]))
            if ddr["total_investment_basis_sar"] is not None:
                meta.setdefault("total_investment_basis", float(ddr["total_investment_basis_sar"]))
            if ddr["gross_yield_percent"] is not None:
                meta.setdefault("gross_yield_percent", float(ddr["gross_yield_percent"]))
            if ddr["cap_rate_percent"] is not None:
                meta.setdefault("cap_rate", float(ddr["cap_rate_percent"]))
                meta.setdefault("cap_rate_percent", float(ddr["cap_rate_percent"]))
            if ddr["net_yield_percent"] is not None:
                meta.setdefault("net_yield_percent", float(ddr["net_yield_percent"]))
            if ddr["cash_invested_sar"] is not None:
                meta.setdefault("cash_invested", float(ddr["cash_invested_sar"]))
            if ddr["cash_on_cash_return_percent"] is not None:
                meta.setdefault("cash_on_cash_return_percent", float(ddr["cash_on_cash_return_percent"]))

            insp_user_id = ddr.get("inspector_user_id") or doc_data.get("uploaded_by_user_id")
            if insp_user_id and not meta.get("inspector_name"):
                insp_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", insp_user_id)
                if insp_name:
                    meta["inspector_name"] = insp_name

        if not meta.get("inspector_name") and doc_data.get("uploaded_by_user_id"):
            insp_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", doc_data["uploaded_by_user_id"])
            if insp_name:
                meta["inspector_name"] = insp_name

    # 5. Contract & Commission Information
    contract_id = doc_data.get("contract_id") or meta.get("contract_id")
    contract = None
    if contract_id:
        contract = await conn.fetchrow("SELECT * FROM contracts WHERE contract_id = $1", contract_id)
    elif opp_id:
        contract = await conn.fetchrow(
            """
            SELECT c.* FROM contracts c
            JOIN reservations r ON c.reservation_id = r.reservation_id
            WHERE r.opportunity_id = $1
            ORDER BY c.signed_at DESC NULLS LAST, c.contract_id DESC LIMIT 1
            """,
            opp_id
        )
    if contract:
        meta.setdefault("contract_id", contract["contract_id"])
        meta.setdefault("contract_number", contract["contract_number"])
        if contract["contract_value"]:
            meta.setdefault("contract_amount", float(contract["contract_value"]))
            meta.setdefault("offer_amount", float(contract["contract_value"]))
        if contract["signed_at"]:
            meta.setdefault("signed_at", contract["signed_at"].isoformat() if hasattr(contract["signed_at"], "isoformat") else str(contract["signed_at"]))
        if contract.get("start_date"):
            meta.setdefault("start_date", contract["start_date"].isoformat() if hasattr(contract["start_date"], "isoformat") else str(contract["start_date"]))
        if contract.get("end_date"):
            meta.setdefault("end_date", contract["end_date"].isoformat() if hasattr(contract["end_date"], "isoformat") else str(contract["end_date"]))
        if contract.get("installments_schedule") and not meta.get("installments_schedule"):
            raw_cs = contract["installments_schedule"]
            meta["installments_schedule"] = json.loads(raw_cs) if isinstance(raw_cs, str) else raw_cs

        pay_rows = await conn.fetch(
            """
            SELECT payment_id, payment_reference, due_date, amount_due, amount_paid, paid_at, method, status, notes
            FROM payments WHERE contract_id = $1 ORDER BY due_date ASC, payment_id ASC
            """,
            contract["contract_id"],
        )
        if pay_rows:
            if not meta.get("installments_schedule"):
                meta["installments_schedule"] = [
                    {
                        "seq": idx + 1,
                        "name": pr["notes"] or f"الدفعة #{idx + 1}",
                        "type": "DEPOSIT" if pr["status"] == "PAID" and idx == 0 else "CUSTOM",
                        "method": pr["method"] or "BANK_TRANSFER",
                        "due_date": pr["due_date"].isoformat() if hasattr(pr["due_date"], "isoformat") else str(pr["due_date"] or "--"),
                        "timing_desc": pr["due_date"].isoformat() if hasattr(pr["due_date"], "isoformat") else str(pr["due_date"] or "--"),
                        "amount": float(pr["amount_due"] or 0.0),
                        "amount_paid": float(pr["amount_paid"] or 0.0),
                        "paid_at": pr["paid_at"].isoformat() if pr["paid_at"] and hasattr(pr["paid_at"], "isoformat") else (str(pr["paid_at"]) if pr["paid_at"] else None),
                        "payment_reference": pr["payment_reference"],
                        "status": pr["status"],
                    }
                    for idx, pr in enumerate(pay_rows)
                ]
            elif isinstance(meta.get("installments_schedule"), list):
                # Reconcile live payment statuses from `payments` onto the contract's installment schedule
                unmatched_pays = [dict(pr) for pr in pay_rows]
                synced_sched = []
                for idx, item in enumerate(meta["installments_schedule"]):
                    if not isinstance(item, dict):
                        synced_sched.append(item)
                        continue
                    item_copy = dict(item)
                    item_amt = float(item_copy.get("amount") or 0.0)
                    item_name = str(item_copy.get("name") or "").strip()
                    matched_idx = None
                    # 1. Exact notes + amount match
                    for p_i, pr in enumerate(unmatched_pays):
                        if item_name and str(pr.get("notes") or "").strip() == item_name and abs(float(pr.get("amount_due") or 0.0) - item_amt) < 1.0:
                            matched_idx = p_i
                            break
                    # 2. Amount match
                    if matched_idx is None:
                        for p_i, pr in enumerate(unmatched_pays):
                            if abs(float(pr.get("amount_due") or 0.0) - item_amt) < 1.0:
                                matched_idx = p_i
                                break
                    # 3. Positional fallback if counts match
                    if matched_idx is None and len(meta["installments_schedule"]) == len(pay_rows) and unmatched_pays:
                        matched_idx = 0
                    if matched_idx is not None:
                        pr = unmatched_pays.pop(matched_idx)
                        item_copy["status"] = pr["status"]
                        item_copy["amount_paid"] = float(pr.get("amount_paid") or 0.0)
                        if pr.get("paid_at"):
                            item_copy["paid_at"] = pr["paid_at"].isoformat() if hasattr(pr["paid_at"], "isoformat") else str(pr["paid_at"])
                        if pr.get("payment_reference"):
                            item_copy["payment_reference"] = pr["payment_reference"]
                        if pr.get("method"):
                            item_copy["method"] = pr["method"]
                        if pr.get("due_date"):
                            item_copy["due_date"] = pr["due_date"].isoformat() if hasattr(pr["due_date"], "isoformat") else str(pr["due_date"])
                    synced_sched.append(item_copy)
                meta["installments_schedule"] = synced_sched
        
        # Check linked commission
        comm = await conn.fetchrow("SELECT * FROM commissions WHERE contract_id = $1 ORDER BY commission_id DESC LIMIT 1", contract["contract_id"])
        if comm:
            meta.setdefault("commission_amount", float(comm["amount"]))
            meta.setdefault("commission_rate", float(comm["rate"]))
            if comm.get("user_id"):
                b_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", comm["user_id"])
                if b_name:
                    meta.setdefault("broker_name", b_name)

        # Check linked tenancy for rental contracts
        tenancy = await conn.fetchrow(
            """
            SELECT * FROM tenancies 
            WHERE contract_number = $1 OR ejar_contract_number = $1 OR tenancy_id = $1
            LIMIT 1
            """,
            contract["contract_number"]
        )
        if tenancy:
            meta.setdefault("payment_frequency", tenancy["payment_frequency"])
            meta.setdefault("start_date", tenancy["start_date"].isoformat() if hasattr(tenancy["start_date"], "isoformat") else str(tenancy["start_date"]))
            meta.setdefault("end_date", tenancy["end_date"].isoformat() if hasattr(tenancy["end_date"], "isoformat") else str(tenancy["end_date"]))
            meta.setdefault("rent_price", float(tenancy["rent_amount"]))
            meta.setdefault("contract_amount", float(tenancy["rent_amount"]))
            meta.setdefault("ejar_contract_number", tenancy["ejar_contract_number"] or tenancy["contract_number"])
            if tenancy["bank_name"]:
                meta.setdefault("bank_name", tenancy["bank_name"])
            if tenancy["bank_iban"]:
                meta.setdefault("bank_iban", tenancy["bank_iban"])
            if tenancy["bank_beneficiary"]:
                meta.setdefault("bank_beneficiary", tenancy["bank_beneficiary"])
            if tenancy["maintenance_terms"]:
                meta.setdefault("maintenance_terms", tenancy["maintenance_terms"])
            if tenancy["notes"]:
                meta.setdefault("notes", tenancy["notes"])
                meta.setdefault("special_conditions", tenancy["notes"])

            rc_rows = await conn.fetch(
                "SELECT rent_collection_id, due_date, amount_due, amount_paid, status FROM rent_collections WHERE tenancy_id = $1 ORDER BY due_date ASC",
                tenancy["tenancy_id"]
            )
            if rc_rows:
                meta["installments"] = [
                    {
                        "ref": r["rent_collection_id"],
                        "due_date": r["due_date"].isoformat() if hasattr(r["due_date"], "isoformat") else str(r["due_date"]),
                        "amount_due": float(r["amount_due"]),
                        "amount_paid": float(r["amount_paid"]),
                        "status": r["status"]
                    }
                    for r in rc_rows
                ]
                meta["installments_count"] = len(rc_rows)

    if not contract and (meta.get("contract_number") or customer_id):
        tenancy = None
        if meta.get("contract_number"):
            tenancy = await conn.fetchrow(
                "SELECT * FROM tenancies WHERE contract_number = $1 OR ejar_contract_number = $1",
                meta["contract_number"]
            )
        if not tenancy and customer_id:
            tenancy = await conn.fetchrow(
                "SELECT * FROM tenancies WHERE tenant_customer_id = $1 ORDER BY start_date DESC LIMIT 1",
                customer_id
            )
        if tenancy:
            meta.setdefault("contract_number", tenancy["contract_number"])
            meta.setdefault("ejar_contract_number", tenancy["ejar_contract_number"] or tenancy["contract_number"])
            meta.setdefault("payment_frequency", tenancy["payment_frequency"])
            meta.setdefault("start_date", tenancy["start_date"].isoformat() if hasattr(tenancy["start_date"], "isoformat") else str(tenancy["start_date"]))
            meta.setdefault("end_date", tenancy["end_date"].isoformat() if hasattr(tenancy["end_date"], "isoformat") else str(tenancy["end_date"]))
            meta.setdefault("rent_price", float(tenancy["rent_amount"]))
            meta.setdefault("contract_amount", float(tenancy["rent_amount"]))
            if tenancy["bank_name"]:
                meta.setdefault("bank_name", tenancy["bank_name"])
            if tenancy["bank_iban"]:
                meta.setdefault("bank_iban", tenancy["bank_iban"])
            if tenancy["bank_beneficiary"]:
                meta.setdefault("bank_beneficiary", tenancy["bank_beneficiary"])
            if tenancy["maintenance_terms"]:
                meta.setdefault("maintenance_terms", tenancy["maintenance_terms"])
            if tenancy["notes"]:
                meta.setdefault("notes", tenancy["notes"])
                meta.setdefault("special_conditions", tenancy["notes"])

            rc_rows = await conn.fetch(
                "SELECT rent_collection_id, due_date, amount_due, amount_paid, status FROM rent_collections WHERE tenancy_id = $1 ORDER BY due_date ASC",
                tenancy["tenancy_id"]
            )
            if rc_rows:
                meta["installments"] = [
                    {
                        "ref": r["rent_collection_id"],
                        "due_date": r["due_date"].isoformat() if hasattr(r["due_date"], "isoformat") else str(r["due_date"]),
                        "amount_due": float(r["amount_due"]),
                        "amount_paid": float(r["amount_paid"]),
                        "status": r["status"]
                    }
                    for r in rc_rows
                ]
                meta["installments_count"] = len(rc_rows)

    # 5b. Property Management Contract, Owner Statement, Work Order & Advertising Campaign Hydration
    doc_code_upper = (doc_data.get("document_type_code") or "").upper()
    mc_id = meta.get("management_contract_id")
    if mc_id or doc_code_upper == "MANAGEMENT_CONTRACT":
        mc_row = None
        if mc_id:
            mc_row = await conn.fetchrow("SELECT * FROM management_contracts WHERE management_contract_id = $1", mc_id)
        elif customer_id:
            mc_row = await conn.fetchrow(
                "SELECT * FROM management_contracts WHERE customer_id = $1 ORDER BY start_date DESC NULLS LAST LIMIT 1",
                customer_id,
            )
        if mc_row:
            await sync_contract_hierarchy_units(conn, mc_row["management_contract_id"])
            scope_assets = await get_contract_scope_assets(conn, mc_row["management_contract_id"])
            meta.setdefault("management_contract_id", mc_row["management_contract_id"])
            meta.setdefault("pmc_contract_number", mc_row["contract_number"])
            meta.setdefault("contract_number", mc_row["contract_number"])
            meta.setdefault("fee_type", mc_row["fee_type"])
            if mc_row["fee_rate"] is not None:
                meta.setdefault("fee_rate", float(mc_row["fee_rate"]))
            if "management_scope" in mc_row and mc_row["management_scope"]:
                meta.setdefault("management_scope", mc_row["management_scope"])
            if "billing_cycle" in mc_row and mc_row["billing_cycle"]:
                meta.setdefault("billing_cycle", mc_row["billing_cycle"])
            if "auto_include_future_units" in mc_row:
                meta.setdefault("auto_include_future_units", bool(mc_row["auto_include_future_units"]))
            if mc_row["start_date"]:
                meta.setdefault("start_date", mc_row["start_date"].isoformat())
            if mc_row["end_date"]:
                meta.setdefault("end_date", mc_row["end_date"].isoformat())
            if mc_row["customer_id"] and not meta.get("owner_name"):
                own_n = await conn.fetchval(
                    "SELECT CASE WHEN customer_type = 'COMPANY' AND COALESCE(TRIM(company_name), '') <> '' THEN company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, ''))), ''), company_name) END FROM customers WHERE customer_id = $1",
                    mc_row["customer_id"],
                )
                if own_n:
                    meta["owner_name"] = own_n
            if scope_assets.get("managed_projects"):
                meta.setdefault("managed_projects", scope_assets["managed_projects"])
            if scope_assets.get("managed_buildings"):
                meta.setdefault("managed_buildings", scope_assets["managed_buildings"])
            if scope_assets.get("managed_units"):
                meta.setdefault("managed_units", scope_assets["managed_units"])
            if not meta.get("property_name"):
                parts = []
                if scope_assets.get("managed_projects"):
                    parts.append("، ".join(p.get("name_ar") or p.get("name_en") or p["project_id"] for p in scope_assets["managed_projects"]))
                if scope_assets.get("managed_buildings"):
                    parts.append("، ".join(b.get("name") or b["building_id"] for b in scope_assets["managed_buildings"]))
                if scope_assets.get("managed_units"):
                    parts.append(f"({len(scope_assets['managed_units'])} وحدة عقارية)")
                if parts:
                    meta["property_name"] = " — ".join(parts)

    # 5c. Multi-Owner / Legal Representatives (POA) & Multi-Deed / REGA Statutory Disclosures Hydration
    eff_unit_id = unit_id
    eff_bld_id = doc_data.get("building_id") or meta.get("building_id")
    eff_prj_id = doc_data.get("project_id") or meta.get("project_id")
    if eff_unit_id and (not eff_bld_id or not eff_prj_id or not meta.get("unit_name")):
        ubp = await conn.fetchrow(
            """
            SELECT u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
                   u.title_deed_number, u.unit_name, u.description,
                   u.civil_defense_license_no, u.health_license_no
            FROM units u LEFT JOIN buildings b ON u.building_id = b.building_id WHERE u.unit_id = $1
            """,
            eff_unit_id,
        )
        if ubp:
            eff_bld_id = eff_bld_id or ubp["building_id"]
            eff_prj_id = eff_prj_id or ubp["project_id"]
            if ubp["title_deed_number"] and not meta.get("deed_number"):
                meta["deed_number"] = ubp["title_deed_number"]
            if ubp["unit_name"] and not meta.get("unit_name"):
                meta["unit_name"] = ubp["unit_name"]
            if ubp["description"] and not meta.get("unit_description"):
                meta["unit_description"] = ubp["description"]
            if ubp["civil_defense_license_no"] and not meta.get("civil_defense_license_no"):
                meta["civil_defense_license_no"] = ubp["civil_defense_license_no"]
            if ubp["health_license_no"] and not meta.get("health_license_no"):
                meta["health_license_no"] = ubp["health_license_no"]
    if eff_bld_id and not eff_prj_id:
        b_row = await conn.fetchrow("SELECT project_id, title_deed_number FROM buildings WHERE building_id = $1", eff_bld_id)
        if b_row:
            eff_prj_id = b_row["project_id"]
            if b_row["title_deed_number"] and not meta.get("deed_number"):
                meta["deed_number"] = b_row["title_deed_number"]
    if eff_prj_id and not meta.get("deed_number"):
        p_deed = await conn.fetchval("SELECT title_deed_number FROM projects WHERE project_id = $1", eff_prj_id)
        if p_deed:
            meta["deed_number"] = p_deed

    if eff_unit_id or eff_bld_id or eff_prj_id:
        ao_rows = await conn.fetch(
            """
            SELECT ao.*,
                   CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END AS customer_name
            FROM asset_ownerships ao
            LEFT JOIN customers c ON ao.customer_id = c.customer_id
            WHERE ao.status = 'ACTIVE'
              AND (
                  ($1::text IS NOT NULL AND ao.unit_id = $1)
                  OR ($2::text IS NOT NULL AND ao.building_id = $2)
                  OR ($3::text IS NOT NULL AND ao.project_id = $3)
              )
            ORDER BY ao.is_primary DESC, ao.ownership_share_percent DESC NULLS LAST, ao.created_at ASC
            """,
            eff_unit_id, eff_bld_id, eff_prj_id,
        )
        if ao_rows:
            role_ar = {"OWNER": "مالك أصيل", "CO_OWNER": "مالك شريك", "LEGAL_REPRESENTATIVE": "ممثل نظامي", "AGENT_POA": "وكيل شرعي", "HEIR": "وريث", "TRUSTEE": "وصي"}
            owners_list = [
                {
                    "customer_id": r["customer_id"],
                    "customer_name": r["customer_name"],
                    "role_type": r["role_type"],
                    "role_label": role_ar.get((r["role_type"] or "").upper(), r["role_type"]),
                    "ownership_share_percent": float(r["ownership_share_percent"] or 100.0),
                    "poa_number": r["poa_number"],
                    "poa_date": r["poa_date"].isoformat() if r["poa_date"] else None,
                    "poa_scope": r["poa_scope"],
                }
                for r in ao_rows
            ]
            meta.setdefault("owners_list", owners_list)
            pure_owners = [o for o in owners_list if o["role_type"] in ("OWNER", "CO_OWNER", "HEIR")]
            if len(pure_owners) > 1:
                meta["owner_name"] = "، ".join(f"{o['customer_name']} ({o['ownership_share_percent']:g}%)" for o in pure_owners)
            elif len(pure_owners) == 1:
                meta["owner_name"] = pure_owners[0]["customer_name"]
            rep_row = next((r for r in ao_rows if r["role_type"] in ("LEGAL_REPRESENTATIVE", "AGENT_POA", "TRUSTEE") or r["poa_number"]), None)
            if rep_row:
                meta.setdefault("representative_name", rep_row["customer_name"])
                if rep_row["poa_number"]:
                    meta.setdefault("poa_number", rep_row["poa_number"])
                if rep_row["poa_date"]:
                    meta.setdefault("poa_date", rep_row["poa_date"].isoformat())
                if rep_row["poa_scope"]:
                    meta.setdefault("poa_scope", rep_row["poa_scope"])

        deed_rows = await conn.fetch(
            """
            SELECT * FROM asset_deeds
            WHERE status = 'ACTIVE'
              AND (
                  ($1::text IS NOT NULL AND unit_id = $1)
                  OR ($2::text IS NOT NULL AND building_id = $2)
                  OR ($3::text IS NOT NULL AND project_id = $3)
              )
            ORDER BY is_primary DESC, created_at ASC
            """,
            eff_unit_id, eff_bld_id, eff_prj_id,
        )
        if deed_rows:
            deeds_list = [
                {
                    "deed_id": r["deed_id"],
                    "deed_number": r["deed_number"],
                    "deed_type": r["deed_type"],
                    "deed_date": r["deed_date"].isoformat() if r["deed_date"] else None,
                    "issuing_authority": r["issuing_authority"],
                    "area_sqm": float(r["area_sqm"]) if r["area_sqm"] is not None else None,
                    "encumbrance_status": r["encumbrance_status"],
                    "mortgage_holder": r["mortgage_holder"],
                    "encumbrance_details": r["encumbrance_details"],
                    "disputes_disclosure": r["disputes_disclosure"],
                    "easements_rights": r["easements_rights"],
                    "utilities_services_status": r["utilities_services_status"],
                    "material_facts_disclosure": r["material_facts_disclosure"],
                }
                for r in deed_rows
            ]
            meta.setdefault("deeds_list", deeds_list)
            first_deed = deeds_list[0]
            meta.setdefault("deed_number", "، ".join(d["deed_number"] for d in deeds_list))
            if first_deed["deed_date"]:
                meta.setdefault("deed_date", first_deed["deed_date"])
            for fk in ("deed_type", "issuing_authority", "encumbrance_status", "encumbrance_details", "mortgage_holder", "disputes_disclosure", "easements_rights", "utilities_services_status", "material_facts_disclosure"):
                if first_deed.get(fk):
                    meta.setdefault(fk, first_deed[fk])

    dist_id = meta.get("distribution_id")
    if dist_id or doc_code_upper == "OWNER_STATEMENT":
        d_row = None
        if dist_id:
            d_row = await conn.fetchrow("SELECT * FROM owner_yield_distributions WHERE distribution_id = $1", dist_id)
        elif customer_id:
            d_row = await conn.fetchrow(
                "SELECT * FROM owner_yield_distributions WHERE owner_customer_id = $1 ORDER BY period_end DESC LIMIT 1",
                customer_id,
            )
        if d_row:
            meta.setdefault("distribution_id", d_row["distribution_id"])
            meta.setdefault("period_start", str(d_row["period_start"]))
            meta.setdefault("period_end", str(d_row["period_end"]))
            meta.setdefault("gross_rent_collected", float(d_row["gross_rent_collected"] or 0.0))
            meta.setdefault("management_fee_amount", float(d_row["management_fee_amount"] or 0.0))
            if "management_fee_vat_amount" in d_row:
                meta.setdefault("management_fee_vat_amount", float(d_row["management_fee_vat_amount"] or 0.0))
            meta.setdefault("maintenance_expenses_deducted", float(d_row["maintenance_expenses_deducted"] or 0.0))
            meta.setdefault("other_deductions", float(d_row["other_deductions"] or 0.0))
            if "carried_forward_deficit" in d_row:
                meta.setdefault("carried_forward_deficit", float(d_row["carried_forward_deficit"] or 0.0))
            if "closing_deficit_balance" in d_row:
                meta.setdefault("closing_deficit_balance", float(d_row["closing_deficit_balance"] or 0.0))
            if "fee_invoice_id" in d_row and d_row["fee_invoice_id"]:
                meta.setdefault("fee_invoice_id", d_row["fee_invoice_id"])
            meta.setdefault("net_yield_amount", float(d_row["net_yield_amount"] or 0.0))
            if d_row["bank_name"]:
                meta.setdefault("bank_name", d_row["bank_name"])
            if d_row["iban"]:
                meta.setdefault("iban", d_row["iban"])
            if d_row["payment_reference"]:
                meta.setdefault("payment_reference", d_row["payment_reference"])

    wo_id = meta.get("work_order_id")
    if wo_id or doc_code_upper == "MAINTENANCE_WORK_ORDER":
        wo_row = None
        if wo_id:
            wo_row = await conn.fetchrow(
                """
                SELECT wo.*, v.vendor_name, v.tax_number AS vendor_tax_number,
                       mt.description AS issue_description, mt.unit_id AS ticket_unit_id
                FROM maintenance_work_orders wo
                LEFT JOIN vendors v ON wo.vendor_id = v.vendor_id
                LEFT JOIN maintenance_tickets mt ON wo.ticket_id = mt.ticket_id
                WHERE wo.work_order_id = $1
                """,
                wo_id,
            )
        elif unit_id:
            wo_row = await conn.fetchrow(
                """
                SELECT wo.*, v.vendor_name, v.tax_number AS vendor_tax_number,
                       mt.description AS issue_description, mt.unit_id AS ticket_unit_id
                FROM maintenance_work_orders wo
                JOIN maintenance_tickets mt ON wo.ticket_id = mt.ticket_id
                LEFT JOIN vendors v ON wo.vendor_id = v.vendor_id
                WHERE mt.unit_id = $1
                ORDER BY wo.work_order_id DESC LIMIT 1
                """,
                unit_id,
            )
        if wo_row:
            meta.setdefault("work_order_id", wo_row["work_order_id"])
            meta.setdefault("ticket_id", wo_row["ticket_id"])
            if wo_row["vendor_name"]:
                meta.setdefault("vendor_name", wo_row["vendor_name"])
            if wo_row["vendor_tax_number"]:
                meta.setdefault("vendor_tax_number", wo_row["vendor_tax_number"])
            if wo_row["cost_bearer"]:
                meta.setdefault("cost_bearer", wo_row["cost_bearer"])
            if wo_row["quoted_amount"] is not None:
                meta.setdefault("quoted_amount", float(wo_row["quoted_amount"]))
            if wo_row["approved_amount"] is not None:
                meta.setdefault("approved_amount", float(wo_row["approved_amount"]))
            if wo_row["vat_amount"] is not None:
                meta.setdefault("vat_amount", float(wo_row["vat_amount"]))
            if wo_row["total_amount"] is not None:
                meta.setdefault("total_amount", float(wo_row["total_amount"]))
            if wo_row["issue_description"]:
                meta.setdefault("issue_description", wo_row["issue_description"])

    camp_id = meta.get("campaign_id")
    if camp_id or doc_code_upper in ("ADVERTISING_MEDIA_CONTRACT", "CAMPAIGN_EXECUTION_ORDER", "REGA_AD_AUTHORIZATION"):
        camp_ctx = await _resolve_campaign_document_context(conn, camp_id)
        camp_row = camp_ctx.get("campaign")
        if camp_row:
            meta["campaign_id"] = camp_row["campaign_id"]
            meta.setdefault("campaign_name", camp_row["name"])
            meta.setdefault("channel", camp_row["channel"])
            if camp_row["budget"] is not None:
                meta.setdefault("budget", float(camp_row["budget"]))
            if camp_row.get("actual_spend") is not None:
                meta.setdefault("actual_spend", float(camp_row["actual_spend"]))
            if camp_row.get("funding_source"):
                meta.setdefault("funding_source", camp_row["funding_source"])
            if camp_row.get("owner_share_percent") is not None:
                meta.setdefault("owner_share_percent", float(camp_row["owner_share_percent"]))
            if camp_row["start_date"]:
                meta.setdefault("start_date", camp_row["start_date"].isoformat())
            if camp_row["end_date"]:
                meta.setdefault("end_date", camp_row["end_date"].isoformat())
            if camp_row["utm_source"]:
                meta.setdefault("utm_source", camp_row["utm_source"])
            if camp_row["utm_medium"]:
                meta.setdefault("utm_medium", camp_row["utm_medium"])
            if camp_row["utm_campaign"]:
                meta.setdefault("utm_campaign", camp_row["utm_campaign"])
            if camp_row["impressions_count"] is not None:
                meta.setdefault("impressions_count", int(camp_row["impressions_count"]))
            if camp_row["clicks_count"] is not None:
                meta.setdefault("clicks_count", int(camp_row["clicks_count"]))
            if camp_ctx.get("rega_ad_license_number") and not meta.get("rega_ad_license_number"):
                meta["rega_ad_license_number"] = camp_ctx["rega_ad_license_number"]
            if camp_ctx.get("owner_name"):
                meta["owner_name"] = camp_ctx["owner_name"]
                if not meta.get("customer_name") or meta.get("customer_name") in ("العميل المستثمر", "Unknown", "--"):
                    meta["customer_name"] = camp_ctx["owner_name"]
            if camp_ctx.get("property_name") and (not meta.get("property_name") or meta.get("property_name") == "العقار الاستثماري"):
                meta["property_name"] = camp_ctx["property_name"]
            if camp_ctx.get("deed_number") and not meta.get("deed_number"):
                meta["deed_number"] = camp_ctx["deed_number"]
            if camp_ctx.get("management_contract_number") and not meta.get("management_contract_number"):
                meta["management_contract_number"] = camp_ctx["management_contract_number"]
            if camp_ctx.get("vendor_name") and not meta.get("vendor_name"):
                meta["vendor_name"] = camp_ctx["vendor_name"]
            if camp_ctx.get("asking_price") and not float(meta.get("asking_price") or 0):
                meta["asking_price"] = float(camp_ctx["asking_price"])
            if camp_ctx.get("inquiry_type") and not meta.get("inquiry_type"):
                meta["inquiry_type"] = camp_ctx["inquiry_type"]

    # 6. Financial Values Reconciliation
    if not meta.get("offer_amount"):
        if meta.get("expected_value"):
            meta["offer_amount"] = float(meta["expected_value"])
        elif meta.get("asking_price"):
            meta["offer_amount"] = float(meta["asking_price"])
        elif meta.get("deposit_amount") and float(meta["deposit_amount"]) > 0:
            meta["offer_amount"] = float(meta["deposit_amount"]) / 0.05
        elif meta.get("rent_price"):
            meta["offer_amount"] = float(meta["rent_price"])

    if not meta.get("deposit_amount") and meta.get("offer_amount"):
        meta["deposit_amount"] = float(meta["offer_amount"]) * 0.05

    if not meta.get("earnest_money") and meta.get("deposit_amount"):
        meta["earnest_money"] = float(meta["deposit_amount"])

    return meta


async def _resolve_campaign_document_context(conn: asyncpg.Connection, camp_id: Optional[str]) -> Dict[str, Any]:
    """Resolves real owner, building, project, deed, PMC contract, vendor, and FAL license for a campaign."""
    from app.schemas.common import format_customer_display_name

    camp_row = None
    if camp_id:
        camp_row = await conn.fetchrow("SELECT * FROM campaigns WHERE campaign_id = $1", camp_id)
    else:
        camp_row = await conn.fetchrow("SELECT * FROM campaigns ORDER BY campaign_id DESC LIMIT 1")
    if not camp_row:
        return {}

    cid = camp_row["campaign_id"]
    bld_id = camp_row.get("building_id")
    prj_id = camp_row.get("project_id")
    own_id = camp_row.get("owner_customer_id")
    pmc_id = camp_row.get("management_contract_id")
    ven_id = camp_row.get("vendor_id")
    fal_lic = camp_row.get("rega_ad_license_number")
    unit_id = camp_row.get("target_property_id")

    # Fallback resolution from linked listings if campaign links were not explicitly set
    lst = await conn.fetchrow(
        """
        SELECT lst.listing_id, lst.unit_id, lst.building_id, lst.project_id,
               lst.external_listing_id, lst.price_override,
               (SELECT lu.unit_id FROM listing_units lu WHERE lu.listing_id = lst.listing_id LIMIT 1) AS first_bundle_unit_id
        FROM listings lst
        WHERE lst.campaign_id = $1
        ORDER BY lst.status = 'PUBLISHED' DESC, lst.listing_id ASC
        LIMIT 1
        """,
        cid,
    )
    if lst:
        unit_id = unit_id or lst["unit_id"] or lst["first_bundle_unit_id"]
        bld_id = bld_id or lst["building_id"]
        prj_id = prj_id or lst["project_id"]
        fal_lic = fal_lic or lst["external_listing_id"]

    asking_price = float(lst["price_override"] or 0.0) if (lst and lst["price_override"] and float(lst["price_override"]) > 0) else 0.0
    unit_number = None
    inquiry_type = "RENT"
    total_bundle_area_sqm = None

    # Aggregate all units covered by this campaign's listings so multi-unit & multi-listing campaigns report full scope & value
    camp_lu_rows = await conn.fetch(
        """
        SELECT DISTINCT ON (u.unit_id)
            u.unit_id, u.unit_number, u.area_sqm, u.asking_price, u.rent_price, u.building_id, u.project_id, u.owner_customer_id
        FROM listings lst_c
        LEFT JOIN listing_units lu ON lu.listing_id = lst_c.listing_id
        JOIN units u ON u.unit_id = COALESCE(lu.unit_id, lst_c.unit_id)
        WHERE lst_c.campaign_id = $1
        ORDER BY u.unit_id, u.unit_number ASC
        """,
        cid,
    )
    if len(camp_lu_rows) > 1:
        nums_all = [str(r["unit_number"] or r["unit_id"]) for r in camp_lu_rows]
        unit_number = ", ".join(nums_all[:4]) + (f" (+{len(nums_all) - 4} وحدات)" if len(nums_all) > 4 else f" ({len(nums_all)} وحدات)")
        total_bundle_area_sqm = round(sum(float(r["area_sqm"] or 0.0) for r in camp_lu_rows), 2) or None
        if not asking_price:
            asking_price = round(sum(float(r["rent_price"] or r["asking_price"] or 0.0) for r in camp_lu_rows), 2)
        if any(r["asking_price"] and not r["rent_price"] for r in camp_lu_rows):
            inquiry_type = "BUY"
        bld_id = bld_id or camp_lu_rows[0]["building_id"]
        prj_id = prj_id or camp_lu_rows[0]["project_id"]
        own_id = own_id or camp_lu_rows[0]["owner_customer_id"]
    elif unit_id:
        u_row = await conn.fetchrow(
            "SELECT unit_number, area_sqm, building_id, project_id, owner_customer_id, asking_price, rent_price, title_deed_number FROM units WHERE unit_id = $1",
            unit_id,
        )
        if u_row:
            unit_number = u_row["unit_number"]
            total_bundle_area_sqm = float(u_row["area_sqm"]) if u_row["area_sqm"] is not None else None
            bld_id = bld_id or u_row["building_id"]
            prj_id = prj_id or u_row["project_id"]
            own_id = own_id or u_row["owner_customer_id"]
            if not asking_price:
                asking_price = float(u_row["rent_price"] or u_row["asking_price"] or 0.0)
            if u_row["asking_price"] and not u_row["rent_price"]:
                inquiry_type = "BUY"

    building_name = None
    deed_number = None
    if bld_id:
        b_row = await conn.fetchrow(
            "SELECT name, project_id, owner_customer_id, title_deed_number FROM buildings WHERE building_id = $1",
            bld_id,
        )
        if b_row:
            building_name = b_row["name"]
            prj_id = prj_id or b_row["project_id"]
            own_id = own_id or b_row["owner_customer_id"]
            deed_number = b_row["title_deed_number"]
        if not asking_price:
            agg_rent = await conn.fetchval(
                "SELECT COALESCE(SUM(COALESCE(rent_price, asking_price, 0)), 0) FROM units WHERE building_id = $1",
                bld_id,
            )
            if agg_rent:
                asking_price = float(agg_rent)

    project_name = None
    project_deed_fallback = None
    if prj_id:
        p_row = await conn.fetchrow(
            "SELECT COALESCE(name_ar, name_en) AS pname, owner_customer_id, developer_customer_id, title_deed_number FROM projects WHERE project_id = $1",
            prj_id,
        )
        if p_row:
            project_name = p_row["pname"]
            own_id = own_id or p_row["owner_customer_id"] or p_row["developer_customer_id"]
            project_deed_fallback = p_row["title_deed_number"]

    # Resolve PMC contract if missing
    pmc_number = None
    if pmc_id:
        mc_row = await conn.fetchrow(
            "SELECT contract_number, customer_id FROM management_contracts WHERE management_contract_id = $1",
            pmc_id,
        )
        if mc_row:
            pmc_number = mc_row["contract_number"]
            own_id = own_id or mc_row["customer_id"]
    elif bld_id or prj_id or unit_id:
        mc_row = await conn.fetchrow(
            """
            SELECT mc.management_contract_id, mc.contract_number, mc.customer_id
            FROM management_contracts mc
            WHERE mc.status = 'ACTIVE' AND (
                ($1::text IS NOT NULL AND EXISTS (SELECT 1 FROM managed_buildings mb WHERE mb.management_contract_id = mc.management_contract_id AND mb.building_id = $1))
                OR ($2::text IS NOT NULL AND EXISTS (SELECT 1 FROM managed_projects mp WHERE mp.management_contract_id = mc.management_contract_id AND mp.project_id = $2))
                OR ($3::text IS NOT NULL AND EXISTS (SELECT 1 FROM managed_units mu WHERE mu.management_contract_id = mc.management_contract_id AND mu.unit_id = $3))
            )
            ORDER BY mc.start_date DESC NULLS LAST LIMIT 1
            """,
            bld_id, prj_id, unit_id,
        )
        if mc_row:
            pmc_id = mc_row["management_contract_id"]
            pmc_number = mc_row["contract_number"]
            own_id = own_id or mc_row["customer_id"]

    # Resolve most specific deed_number from asset_deeds hierarchy (Unit -> Building -> Project), then fallback to project title_deed_number
    if not deed_number and (unit_id or bld_id or prj_id):
        deed_number = await conn.fetchval(
            """
            SELECT deed_number FROM asset_deeds
            WHERE status = 'ACTIVE' AND (
                ($1::text IS NOT NULL AND unit_id = $1)
                OR ($2::text IS NOT NULL AND building_id = $2)
                OR ($3::text IS NOT NULL AND project_id = $3)
            )
            ORDER BY ($1::text IS NOT NULL AND unit_id = $1) DESC,
                     ($2::text IS NOT NULL AND building_id = $2) DESC,
                     is_primary DESC NULLS LAST,
                     created_at DESC
            LIMIT 1
            """,
            unit_id, bld_id, prj_id,
        )
    deed_number = deed_number or project_deed_fallback

    owner_name = None
    if own_id:
        c_row = await conn.fetchrow(
            "SELECT customer_type, first_name, last_name, company_name FROM customers WHERE customer_id = $1",
            own_id,
        )
        if c_row:
            owner_name = format_customer_display_name(dict(c_row), fallback=None)

    vendor_name = None
    if ven_id:
        vendor_name = await conn.fetchval("SELECT vendor_name FROM vendors WHERE vendor_id = $1", ven_id)

    prop_parts = [p for p in (project_name, building_name, f"وحدة {unit_number}" if unit_number and not building_name else None) if p]
    property_name = " - ".join(prop_parts) if prop_parts else (camp_row["name"] or None)

    return {
        "campaign": dict(camp_row),
        "owner_customer_id": own_id,
        "owner_name": owner_name,
        "building_id": bld_id,
        "building_name": building_name,
        "project_id": prj_id,
        "project_name": project_name,
        "unit_id": unit_id,
        "unit_number": unit_number,
        "management_contract_id": pmc_id,
        "management_contract_number": pmc_number,
        "vendor_id": ven_id,
        "vendor_name": vendor_name,
        "deed_number": deed_number,
        "rega_ad_license_number": fal_lic,
        "property_name": property_name,
        "asking_price": asking_price,
        "area_sqm": total_bundle_area_sqm,
        "inquiry_type": inquiry_type,
    }


async def _build_document_rendered_html(conn: asyncpg.Connection, document_id: str) -> tuple[Dict[str, Any], str]:
    """Fetch full document context, hydrate live metadata, and render official HTML."""
    row = await conn.fetchrow(
        """
        SELECT 
            d.document_id,
            d.organization_id,
            d.document_type_id,
            dt.code AS document_type_code,
            dt.name AS document_type_name,
            d.customer_id,
            CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END AS customer_name,
            d.unit_id,
            u.unit_number,
            u.asking_price,
            COALESCE(p.name_ar, p.name_en) AS project_name,
            b.name AS building_name,
            d.contract_id,
            con.contract_number,
            d.lead_id,
            d.opportunity_id,
            opp.expected_value,
            d.task_id,
            t.title AS task_title,
            d.notes,
            d.metadata,
            d.file_name,
            d.storage_uri,
            d.version_no,
            d.issued_at,
            d.expires_at,
            d.status,
            d.created_at
        FROM documents d
        LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
        LEFT JOIN customers c ON d.customer_id = c.customer_id
        LEFT JOIN units u ON d.unit_id = u.unit_id
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN projects p ON b.project_id = p.project_id
        LEFT JOIN contracts con ON d.contract_id = con.contract_id
        LEFT JOIN leads l ON d.lead_id = l.lead_id
        LEFT JOIN opportunities opp ON d.opportunity_id = opp.opportunity_id
        LEFT JOIN tasks t ON d.task_id = t.task_id
        WHERE d.document_id = $1
        """,
        document_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="الوثيقة غير موجودة في الخزينة")

    doc_data = dict(row)
    doc_data["metadata"] = await hydrate_document_metadata(conn, doc_data)
    html_output = render_document_html(doc_data)
    return doc_data, html_output


async def _seal_and_get_document_bytes(
    conn: asyncpg.Connection,
    document_id: str,
) -> tuple[str, Optional[bytes], str]:
    """
    Return immutable stored bytes if present on disk under vault://documents/.
    Otherwise render official HTML -> binary PDF, seal onto disk, and update storage_uri + SHA-256 hash.
    """
    doc = await conn.fetchrow(
        "SELECT document_id, file_name, storage_uri, version_no FROM documents WHERE document_id = $1",
        document_id,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_name = doc["file_name"] or f"{document_id}.pdf"
    uri = doc["storage_uri"] or ""
    if uri.startswith("vault://documents/"):
        rel = uri[len("vault://documents/"):]
        disk_path = VAULT_STORAGE_ROOT / rel
        if disk_path.is_file():
            raw = disk_path.read_bytes()
            mime, _ = mimetypes.guess_type(file_name)
            return file_name, raw, (mime or ("application/pdf" if raw.startswith(b"%PDF") else "application/octet-stream"))

    _, html_output = await _build_document_rendered_html(conn, document_id)
    pdf_bytes = await async_render_html_to_pdf_bytes(html_output)
    if not pdf_bytes:
        return file_name, None, "text/html"

    ver = int(doc["version_no"] or 1)
    VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    disk_name = _build_safe_vault_disk_name(document_id, ver, file_name, force_pdf=True)
    (VAULT_STORAGE_ROOT / disk_name).write_bytes(pdf_bytes)

    real_uri = f"vault://documents/{disk_name}"
    real_hash = hashlib.sha256(pdf_bytes).hexdigest()
    await conn.execute(
        "UPDATE documents SET storage_uri = $1, file_hash = $2 WHERE document_id = $3",
        real_uri, real_hash, document_id,
    )
    return safe_base, pdf_bytes, "application/pdf"


@router.get("/documents/{document_id}/html", response_class=HTMLResponse)
async def get_document_html(
    document_id: str,
    request: Request,
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Renders high-fidelity, printable, official Arabic/English real estate legal & technical document.
    """
    _, html_output = await _build_document_rendered_html(conn, document_id)

    # Record access log
    client_ip = request.client.host if (request and request.client) else "127.0.0.1"
    active_user = await conn.fetchrow("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1")
    viewer_user_id = active_user["user_id"] if active_user else "user-1"
    await conn.execute(
        """
        INSERT INTO document_access_log (
            document_id, user_id, action, accessed_at, ip_address
        ) VALUES ($1, $2, 'VIEW_HTML', NOW(), $3)
        """,
        document_id, viewer_user_id, client_ip
    )
    return HTMLResponse(content=html_output)


@router.get("/documents/{document_id}/pdf")
async def get_document_pdf(
    document_id: str,
    download: bool = Query(False),
    request: Request = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    """
    Returns an immutable binary %PDF-1.4 file for the requested document.
    Generates and seals the binary PDF onto disk on first request if not already sealed.
    """
    file_name, file_bytes, media_type = await _seal_and_get_document_bytes(conn, document_id)
    user_id = await _resolve_doc_actor(conn, x_user_id)
    client_ip = request.client.host if (request and request.client) else "127.0.0.1"
    await conn.execute(
        "INSERT INTO document_access_log (document_id, user_id, action, accessed_at, ip_address) VALUES ($1, $2, 'DOWNLOAD_PDF', NOW(), $3)",
        document_id, user_id, client_ip,
    )
    if file_bytes is None:
        return await get_document_html(document_id=document_id, request=request, conn=conn)

    disp = "attachment" if download else "inline"
    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": safe_content_disposition(disp, file_name, f"{document_id}.pdf"),
        },
    )

@router.post("/documents/generate", response_model=ResponseEnvelope[DocumentOut], status_code=status.HTTP_201_CREATED)
async def generate_workflow_document(
    payload: DocumentGenerateIn,
    request: Request,
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    On-demand document generation & official vault registration endpoint.
    Aggregates data from linked Task, Lead, Opportunity, Inspection Report, Contract, or Unit,
    synthesizes legal/financial/technical metadata snapshot, and creates an official record in `documents`.
    """
    code = payload.document_type_code.upper()
    dt = await conn.fetchrow("SELECT document_type_id, name, expiry_required FROM document_types WHERE code = $1", code)
    if not dt and code in OFFICIAL_SAUDI_DOCUMENT_TYPES:
        await ensure_official_saudi_document_types(conn)
        dt = await conn.fetchrow("SELECT document_type_id, name, expiry_required FROM document_types WHERE code = $1", code)
    if not dt:
        raise HTTPException(status_code=400, detail=f"نوع المستند غير معروف: {code}")

    org = await conn.fetchrow("SELECT organization_id FROM organizations LIMIT 1")
    org_id = org["organization_id"]

    lead_id = payload.lead_id
    opp_id = payload.opportunity_id
    unit_id = payload.unit_id
    building_id = payload.building_id
    project_id = payload.project_id
    cust_id = payload.customer_id
    contract_id = payload.contract_id
    task_id = payload.task_id
    camp_id = (payload.custom_payload or {}).get("campaign_id")
    force_new_version = bool((payload.custom_payload or {}).get("force_new_version"))
    next_version_no = 1

    # Campaign Context & Anti-Duplication Governance
    camp_ctx: Dict[str, Any] = {}
    if camp_id:
        camp_ctx = await _resolve_campaign_document_context(conn, str(camp_id))
        if camp_ctx:
            cust_id = cust_id or camp_ctx.get("owner_customer_id")
            building_id = building_id or camp_ctx.get("building_id")
            project_id = project_id or camp_ctx.get("project_id")
            unit_id = unit_id or camp_ctx.get("unit_id")

        existing_camp_doc = await conn.fetchrow(
            """
            SELECT d.*, dt.code AS document_type_code, dt.name AS document_type_name,
                   u.full_name AS uploaded_by_name
            FROM documents d
            JOIN document_types dt ON d.document_type_id = dt.document_type_id
            LEFT JOIN users u ON d.uploaded_by_user_id = u.user_id
            WHERE d.document_type_id = $1
              AND d.status = 'ACTIVE'
              AND d.metadata->>'campaign_id' = $2
            ORDER BY d.version_no DESC NULLS LAST, d.created_at DESC
            LIMIT 1
            """,
            dt["document_type_id"], str(camp_id),
        )
        if existing_camp_doc:
            if not force_new_version:
                # Re-hydrate and upgrade existing active document if it had generic placeholders, without creating a duplicate!
                ex_meta = existing_camp_doc["metadata"]
                if isinstance(ex_meta, str):
                    try:
                        ex_meta = json.loads(ex_meta)
                    except Exception:
                        ex_meta = {}
                ex_meta = dict(ex_meta or {})
                if payload.custom_payload:
                    for k, v in payload.custom_payload.items():
                        if k != "force_new_version" and v is not None:
                            ex_meta[k] = v
                ex_meta = await hydrate_document_metadata(
                    conn,
                    {
                        "document_type_code": code,
                        "customer_id": existing_camp_doc["customer_id"] or cust_id,
                        "unit_id": existing_camp_doc["unit_id"] or unit_id,
                        "lead_id": existing_camp_doc["lead_id"],
                        "opportunity_id": existing_camp_doc["opportunity_id"],
                        "contract_id": existing_camp_doc["contract_id"],
                        "metadata": ex_meta,
                    },
                )
                eff_cust_id = existing_camp_doc["customer_id"] or cust_id
                eff_bld_id = existing_camp_doc["building_id"] or building_id
                eff_prj_id = existing_camp_doc["project_id"] or project_id
                eff_unit_id = existing_camp_doc["unit_id"] or unit_id
                eff_cust_name = camp_ctx.get("owner_name") or ex_meta.get("owner_name") or ex_meta.get("customer_name")
                asset_res = await _resolve_doc_asset_hierarchy(conn, eff_prj_id, eff_bld_id, eff_unit_id)

                # Re-seal stored PDF if metadata/owner was upgraded from generic fallback
                eff_storage_uri = existing_camp_doc["storage_uri"]
                eff_file_hash = existing_camp_doc["file_hash"]
                prev_meta_raw = existing_camp_doc["metadata"]
                prev_meta = json.loads(prev_meta_raw) if isinstance(prev_meta_raw, str) else dict(prev_meta_raw or {})
                if prev_meta.get("customer_name") in (None, "العميل المستثمر") or prev_meta.get("property_name") in (None, "العقار الاستثماري") or not existing_camp_doc["customer_id"]:
                    doc_render_ctx = {
                        "document_id": existing_camp_doc["document_id"],
                        "document_type_code": code,
                        "document_type_name": dt["name"],
                        "customer_id": eff_cust_id,
                        "customer_name": eff_cust_name,
                        "unit_id": eff_unit_id,
                        "unit_number": camp_ctx.get("unit_number"),
                        "asking_price": float(ex_meta.get("asking_price") or camp_ctx.get("asking_price") or 0.0),
                        "building_id": asset_res["building_id"],
                        "building_name": asset_res["building_name"],
                        "project_id": asset_res["project_id"],
                        "project_name": asset_res["project_name"],
                        "contract_id": existing_camp_doc["contract_id"],
                        "contract_number": ex_meta.get("contract_number") or camp_ctx.get("management_contract_number"),
                        "lead_id": existing_camp_doc["lead_id"],
                        "opportunity_id": existing_camp_doc["opportunity_id"],
                        "task_id": existing_camp_doc["task_id"],
                        "metadata": ex_meta,
                        "file_name": existing_camp_doc["file_name"],
                        "issued_at": existing_camp_doc["issued_at"] or date.today(),
                        "created_at": existing_camp_doc["created_at"],
                        "status": "ACTIVE",
                        "version_no": int(existing_camp_doc["version_no"] or 1),
                    }
                    up_html = render_document_html(doc_render_ctx)
                    up_pdf = await async_render_html_to_pdf_bytes(up_html)
                    if up_pdf:
                        VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
                        disk_name = _build_safe_vault_disk_name(
                            existing_camp_doc["document_id"],
                            int(existing_camp_doc["version_no"] or 1),
                            existing_camp_doc["file_name"],
                            force_pdf=True,
                        )
                        (VAULT_STORAGE_ROOT / disk_name).write_bytes(up_pdf)
                        eff_storage_uri = f"vault://documents/{disk_name}"
                        eff_file_hash = hashlib.sha256(up_pdf).hexdigest()

                await conn.execute(
                    """
                    UPDATE documents
                    SET customer_id = COALESCE(customer_id, $1),
                        building_id = COALESCE(building_id, $2),
                        project_id = COALESCE(project_id, $3),
                        unit_id = COALESCE(unit_id, $4),
                        metadata = $5::jsonb,
                        storage_uri = $6,
                        file_hash = $7
                    WHERE document_id = $8
                    """,
                    eff_cust_id, eff_bld_id, eff_prj_id, eff_unit_id,
                    json.dumps(ex_meta, ensure_ascii=False),
                    eff_storage_uri, eff_file_hash,
                    existing_camp_doc["document_id"],
                )
                return ResponseEnvelope(data=DocumentOut(
                    document_id=existing_camp_doc["document_id"],
                    organization_id=existing_camp_doc["organization_id"],
                    document_type_id=existing_camp_doc["document_type_id"],
                    document_type_code=code,
                    document_type_name=dt["name"],
                    customer_id=eff_cust_id,
                    customer_name=eff_cust_name,
                    unit_id=eff_unit_id,
                    unit_number=camp_ctx.get("unit_number"),
                    building_id=asset_res["building_id"],
                    building_name=asset_res["building_name"],
                    project_id=asset_res["project_id"],
                    project_name=asset_res["project_name"],
                    contract_id=existing_camp_doc["contract_id"],
                    lead_id=existing_camp_doc["lead_id"],
                    opportunity_id=existing_camp_doc["opportunity_id"],
                    task_id=existing_camp_doc["task_id"],
                    notes=existing_camp_doc["notes"],
                    metadata=ex_meta,
                    file_name=existing_camp_doc["file_name"],
                    storage_uri=eff_storage_uri,
                    file_hash=eff_file_hash,
                    version_no=int(existing_camp_doc["version_no"] or 1),
                    issued_at=existing_camp_doc["issued_at"],
                    expires_at=existing_camp_doc["expires_at"],
                    status="ACTIVE",
                    uploaded_by_user_id=existing_camp_doc["uploaded_by_user_id"],
                    uploaded_by_name=existing_camp_doc["uploaded_by_name"],
                    created_at=existing_camp_doc["created_at"],
                    is_expired=False,
                    is_expiring_soon=False,
                ))
            else:
                next_version_no = int(existing_camp_doc["version_no"] or 1) + 1
                await conn.execute(
                    """
                    UPDATE documents
                    SET status = 'ARCHIVED'
                    WHERE document_type_id = $1 AND status = 'ACTIVE' AND metadata->>'campaign_id' = $2
                    """,
                    dt["document_type_id"], str(camp_id),
                )

    # Resolve dependencies if missing
    if task_id and (not lead_id or not opp_id or not cust_id):
        t = await conn.fetchrow("SELECT lead_id, opportunity_id, customer_id, campaign_id FROM tasks WHERE task_id = $1", task_id)
        if t:
            lead_id = lead_id or t["lead_id"]
            opp_id = opp_id or t["opportunity_id"]
            cust_id = cust_id or t["customer_id"]
            if not camp_id and t.get("campaign_id"):
                camp_id = t["campaign_id"]
                camp_ctx = await _resolve_campaign_document_context(conn, str(camp_id))
                cust_id = cust_id or camp_ctx.get("owner_customer_id")
                building_id = building_id or camp_ctx.get("building_id")
                project_id = project_id or camp_ctx.get("project_id")
                unit_id = unit_id or camp_ctx.get("unit_id")

    if opp_id and (not lead_id or not cust_id):
        opp = await conn.fetchrow("SELECT lead_id, customer_id FROM opportunities WHERE opportunity_id = $1", opp_id)
        if opp:
            lead_id = lead_id or opp["lead_id"]
            cust_id = cust_id or opp["customer_id"]

    if not unit_id and opp_id:
        unit_id = await conn.fetchval(
            "SELECT unit_id FROM opportunity_units WHERE opportunity_id = $1 ORDER BY is_primary DESC LIMIT 1", opp_id
        )
    if not unit_id and lead_id:
        unit_id = await conn.fetchval(
            "SELECT unit_id FROM lead_units WHERE lead_id = $1 ORDER BY is_primary DESC LIMIT 1", lead_id
        ) or await conn.fetchval("SELECT unit_id FROM leads WHERE lead_id = $1", lead_id)

    # Fetch Unit & Building info
    unit_number = camp_ctx.get("unit_number")
    asking_price = float(camp_ctx.get("asking_price") or 0.0)
    property_name = camp_ctx.get("property_name") or "العقار الاستثماري"
    if unit_id:
        u = await conn.fetchrow(
            """
            SELECT u.unit_number, u.asking_price, u.rent_price, b.name as building_name, COALESCE(p.name_ar, p.name_en) as project_name
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON b.project_id = p.project_id
            WHERE u.unit_id = $1
            """,
            unit_id
        )
        if u:
            unit_number = camp_ctx.get("unit_number") or u["unit_number"]
            if not asking_price:
                asking_price = float(u["asking_price"] or u["rent_price"] or 0.0)
            p_title = u["project_name"] or u["building_name"] or "العقار"
            if not camp_ctx.get("property_name"):
                property_name = f"{p_title} - وحدة {unit_number}"

    # Customer Name
    customer_name = camp_ctx.get("owner_name") or "العميل المستثمر"
    if cust_id:
        c = await conn.fetchrow("SELECT customer_type, first_name, last_name, company_name FROM customers WHERE customer_id = $1", cust_id)
        if c:
            from app.schemas.common import format_customer_display_name
            customer_name = format_customer_display_name(dict(c), fallback=customer_name)

    # Check inspection report if available
    ddr = None
    if opp_id:
        ddr = await conn.fetchrow(
            "SELECT * FROM investment_due_diligence_reports WHERE opportunity_id = $1 ORDER BY created_at DESC LIMIT 1",
            opp_id
        )
    if not ddr and unit_id:
        ddr = await conn.fetchrow(
            "SELECT * FROM investment_due_diligence_reports WHERE unit_id = $1 ORDER BY created_at DESC LIMIT 1",
            unit_id
        )

    # Build Metadata Snapshot
    meta: Dict[str, Any] = {
        "property_name": property_name,
        "unit_number": unit_number,
        "customer_name": customer_name,
        "asking_price": asking_price,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }

    if ddr:
        insp_user_id = ddr.get("inspector_user_id")
        insp_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", insp_user_id) if insp_user_id else None
        occ_cnt = int(ddr["occupied_units_count"] or 1)
        tot_cnt = max(int(ddr["total_units_inspected"] or 1), occ_cnt)
        meta.update({
            "report_ref": ddr["report_id"],
            "report_id": ddr["report_id"],
            "inspector_name": insp_name or "م. الفاحص المعتمد",
            "structural_condition": ddr["structural_condition"],
            "building_age_years": ddr["building_age_years"],
            "saudi_building_code_compliant": ddr["saudi_building_code_compliant"],
            "hvac_status": ddr["hvac_status"],
            "elevators_status": ddr["elevators_status"],
            "roofing_and_insulation_status": ddr["roofing_and_insulation_status"],
            "plumbing_network_status": ddr["plumbing_network_status"],
            "electrical_network_status": ddr["electrical_network_status"],
            "fire_safety_compliance": ddr["fire_safety_compliance"],
            "technical_notes": ddr["technical_notes"],
            "estimated_capex_sar": float(ddr["estimated_capex_sar"] or 0.0),
            "suggested_price_adjustment_sar": float(ddr["suggested_price_adjustment_sar"] or ddr["estimated_capex_sar"] or 0.0),
            "recommendation": ddr["recommendation"],
            "actual_occupancy_rate": float(ddr["actual_occupancy_rate"] or 95.0),
            "occupancy_rate": f"{float(ddr['actual_occupancy_rate'] or 95.0):.1f}%",
            "occupied_units": occ_cnt,
            "total_units": tot_cnt,
            "rent_roll_verified": ddr["rent_roll_verified"],
            "property_manager_interview_notes": ddr["property_manager_interview_notes"],
            "commercial_viability_score": ddr["commercial_viability_score"],
            "purchase_price": float(ddr.get("purchase_price_sar") or asking_price),
            "gross_annual_rent": float(ddr.get("gross_annual_rent_sar") or 0.0),
            "gross_rent": float(ddr.get("gross_annual_rent_sar") or 0.0),
            "annual_vacancy_allowance": float(ddr.get("vacancy_allowance_sar") or 0.0),
            "effective_gross_income": float(ddr.get("effective_gross_income_sar") or 0.0),
            "annual_operating_expenses": float(ddr.get("operating_expenses_opex_sar") or 0.0),
            "net_operating_income": float(ddr.get("net_operating_income_noi_sar") or 0.0),
            "target_noi": float(ddr.get("net_operating_income_noi_sar") or 0.0),
            "total_investment_basis": float(ddr.get("total_investment_basis_sar") or 0.0),
            "gross_yield_percent": float(ddr.get("gross_yield_percent") or 0.0),
            "cap_rate": float(ddr.get("cap_rate_percent") or 0.0),
            "net_yield_percent": float(ddr.get("net_yield_percent") or 0.0),
            "cash_invested": float(ddr.get("cash_invested_sar") or asking_price),
            "cash_on_cash_return_percent": float(ddr.get("cash_on_cash_return_percent") or 0.0),
            "acquisition_price": float(ddr.get("purchase_price_sar") or (asking_price - float(ddr.get("suggested_price_adjustment_sar") or 0.0)))
        })

    # Enrich with latest offer and reservation if available
    if opp_id:
        offer_row = await conn.fetchrow(
            "SELECT * FROM offers WHERE opportunity_id = $1 ORDER BY submitted_at DESC LIMIT 1",
            opp_id
        )
        if offer_row:
            meta.update({
                "offer_id": offer_row["offer_id"],
                "offer_amount": float(offer_row["offer_amount"]),
                "offer_status": offer_row["status"],
                "decision": offer_row["status"],
                "valid_until": offer_row["valid_until"].isoformat() if offer_row["valid_until"] else None,
                "earnest_money": float(offer_row["offer_amount"]) * 0.05
            })

        res_row = await conn.fetchrow(
            "SELECT * FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC LIMIT 1",
            opp_id
        )
        if res_row:
            meta.update({
                "reservation_id": res_row["reservation_id"],
                "reservation_number": res_row["reservation_number"],
                "deposit_amount": float(res_row["deposit_amount"] or 0.0),
                "expires_at": res_row["expires_at"].isoformat() if res_row["expires_at"] else None
            })

    if unit_id:
        owner_name = await conn.fetchval(
            """
            SELECT CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END
            FROM units u
            JOIN customers c ON u.owner_customer_id = c.customer_id
            WHERE u.unit_id = $1
            """,
            unit_id
        )
        if owner_name:
            meta["owner_name"] = owner_name

    # Overlay with custom payload and hydrate domain entities (PMC, Marketing Campaign, Work Orders, Deals)
    if payload.custom_payload:
        meta.update(payload.custom_payload)
    meta = await hydrate_document_metadata(
        conn,
        {
            "document_type_code": code,
            "customer_id": cust_id,
            "unit_id": unit_id,
            "lead_id": lead_id,
            "opportunity_id": opp_id,
            "contract_id": contract_id,
            "metadata": meta,
        },
    )

    # Determine file name (strip long English parenthetical subtitle so filenames stay concise and readable)
    doc_id = await get_next_id(conn, "documents", "document")
    short_dt_name = dt["name"].split("(")[0].strip() or dt["name"]
    type_name_clean = short_dt_name.replace(" ", "_")
    prop_clean = property_name.replace(" ", "_").replace("-", "_")
    file_name = f"{type_name_clean}_{prop_clean}_{doc_id}.pdf"
    if payload.custom_title:
        file_name = f"{payload.custom_title.replace(' ', '_')}_{doc_id}.pdf"

    storage_uri = f"/vault/generated/{code.lower()}/{file_name}"
    file_hash = hashlib.sha256(f"{doc_id}-{file_name}-{datetime.now().isoformat()}".encode()).hexdigest()
    now_dt = datetime.now(timezone.utc)
    today_d = date.today()

    active_user = await conn.fetchrow("SELECT user_id, full_name FROM users WHERE status = 'ACTIVE' LIMIT 1")
    gen_user_id = active_user["user_id"] if active_user else "user-1"
    gen_user_name = active_user["full_name"] if active_user else "النظام"

    asset_resolved = await _resolve_doc_asset_hierarchy(conn, project_id, building_id, unit_id)
    building_id = asset_resolved["building_id"]
    project_id = asset_resolved["project_id"]

    # Synthesize official HTML and compile immutable binary PDF with real SHA-256 hash
    doc_render_ctx = {
        "document_id": doc_id,
        "document_type_code": code,
        "document_type_name": dt["name"],
        "customer_id": cust_id,
        "customer_name": customer_name,
        "unit_id": unit_id,
        "unit_number": unit_number,
        "asking_price": asking_price,
        "building_id": building_id,
        "building_name": asset_resolved["building_name"],
        "project_id": project_id,
        "project_name": asset_resolved["project_name"],
        "contract_id": contract_id,
        "contract_number": meta.get("contract_number"),
        "lead_id": lead_id,
        "opportunity_id": opp_id,
        "task_id": task_id,
        "metadata": meta,
        "file_name": file_name,
        "issued_at": today_d,
        "created_at": now_dt,
        "status": "ACTIVE",
        "version_no": next_version_no,
    }
    rendered_html = render_document_html(doc_render_ctx)
    pdf_bytes = await async_render_html_to_pdf_bytes(rendered_html)
    if pdf_bytes:
        VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        disk_name = _build_safe_vault_disk_name(doc_id, next_version_no, file_name, force_pdf=True)
        (VAULT_STORAGE_ROOT / disk_name).write_bytes(pdf_bytes)
        storage_uri = f"vault://documents/{disk_name}"
        file_hash = hashlib.sha256(pdf_bytes).hexdigest()

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO documents (
                document_id, organization_id, document_type_id, customer_id, unit_id, building_id, project_id, contract_id,
                lead_id, opportunity_id, task_id, notes, metadata,
                file_name, storage_uri, file_hash, version_no, issued_at, expires_at,
                status, uploaded_by_user_id, created_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13::jsonb, $14, $15, $16, $17, $18, $19, 'ACTIVE', $20, $21)
            """,
            doc_id, org_id, dt["document_type_id"], cust_id, unit_id, building_id, project_id, contract_id,
            lead_id, opp_id, task_id, f"تم إنشاء وتوثيق {dt['name']} آلياً عبر محرك النماذج والمهام.", json.dumps(meta, ensure_ascii=False),
            file_name, storage_uri, file_hash, next_version_no, today_d, None, gen_user_id, now_dt
        )

        client_ip = request.client.host if request.client else "127.0.0.1"
        await conn.execute(
            """
            INSERT INTO document_access_log (
                document_id, user_id, action, accessed_at, ip_address
            ) VALUES ($1, $2, 'GENERATE', NOW(), $3)
            """,
            doc_id, gen_user_id, client_ip
        )

    out = DocumentOut(
        document_id=doc_id,
        organization_id=org_id,
        document_type_id=dt["document_type_id"],
        document_type_code=code,
        document_type_name=dt["name"],
        customer_id=cust_id,
        customer_name=customer_name,
        unit_id=unit_id,
        unit_number=unit_number,
        building_id=building_id,
        building_name=asset_resolved["building_name"],
        project_id=project_id,
        project_name=asset_resolved["project_name"],
        contract_id=contract_id,
        lead_id=lead_id,
        opportunity_id=opp_id,
        task_id=task_id,
        notes=f"تم إنشاء وتوثيق {dt['name']} آلياً عبر محرك النماذج والمهام.",
        metadata=meta,
        file_name=file_name,
        storage_uri=storage_uri,
        file_hash=file_hash,
        version_no=next_version_no,
        issued_at=today_d,
        expires_at=None,
        status="ACTIVE",
        uploaded_by_user_id=gen_user_id,
        uploaded_by_name=gen_user_name,
        created_at=now_dt,
        is_expired=False,
        is_expiring_soon=False
    )
    return ResponseEnvelope(data=out)

@router.post("/documents/{document_id}/versions", response_model=ResponseEnvelope[DocumentOut])
async def upload_document_version(
    document_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    doc = await conn.fetchrow("SELECT * FROM documents WHERE document_id = $1", document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    ct = request.headers.get("content-type", "")
    raw_file_bytes: Optional[bytes] = None
    new_file_name = doc["file_name"]
    new_notes = doc["notes"]
    new_expires_at = doc["expires_at"]
    explicit_uri = None

    if "multipart/form-data" in ct:
        fields, files = parse_multipart_form_body(ct, await request.body())
        if "file" in files:
            up_name, raw_file_bytes, _ = files["file"]
            new_file_name = fields.get("file_name") or up_name or new_file_name
        elif files:
            up_name, raw_file_bytes, _ = next(iter(files.values()))
            new_file_name = fields.get("file_name") or up_name or new_file_name
        elif fields.get("file_name"):
            new_file_name = fields["file_name"]
        if fields.get("notes"):
            new_notes = fields["notes"]
        if fields.get("expires_at"):
            new_expires_at = date.fromisoformat(fields["expires_at"][:10])
    else:
        body = await request.json()
        new_file_name = body.get("file_name") or new_file_name
        explicit_uri = body.get("storage_uri")
        if "notes" in body and body["notes"] is not None:
            new_notes = body["notes"]
        if body.get("expires_at"):
            new_expires_at = date.fromisoformat(str(body["expires_at"])[:10])

    next_ver = int(doc["version_no"] or 1) + 1
    now = datetime.now(timezone.utc)

    if raw_file_bytes is not None:
        if len(raw_file_bytes) == 0:
            raise HTTPException(status_code=400, detail="Uploaded version file is empty.")
        file_hash = hashlib.sha256(raw_file_bytes).hexdigest()
        VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        disk_name = _build_safe_vault_disk_name(document_id, next_ver, new_file_name, force_pdf=False)
        (VAULT_STORAGE_ROOT / disk_name).write_bytes(raw_file_bytes)
        new_uri = f"vault://documents/{disk_name}"
    else:
        new_uri = explicit_uri or f"vault://documents/{document_id}/v{next_ver}/{new_file_name}"
        file_hash = hashlib.sha256(f"{document_id}-v{next_ver}-{new_file_name}-{now.isoformat()}".encode()).hexdigest()

    user_id = await _resolve_doc_actor(conn, x_user_id)
    client_ip = request.client.host if request.client else "127.0.0.1"

    async with conn.transaction():
        await conn.execute(
            """
            UPDATE documents
            SET file_name = $1, storage_uri = $2, file_hash = $3, version_no = $4,
                notes = $5, expires_at = $6, uploaded_by_user_id = COALESCE($7, uploaded_by_user_id)
            WHERE document_id = $8
            """,
            new_file_name, new_uri, file_hash, next_ver, new_notes, new_expires_at, user_id, document_id,
        )
        await conn.execute(
            "INSERT INTO document_access_log (document_id, user_id, action, accessed_at, ip_address) VALUES ($1, $2, 'NEW_VERSION', NOW(), $3)",
            document_id, user_id, client_ip,
        )
        await AuditService.record(
            conn, "DOCUMENT", document_id, "NEW_VERSION", user_id=user_id,
            old_val={"version_no": doc["version_no"], "file_name": doc["file_name"]},
            new_val={"version_no": next_ver, "file_name": new_file_name, "file_hash": file_hash},
        )

    return await get_document(document_id=document_id, request=request, conn=conn)


@router.post("/documents/{document_id}/access-url", response_model=ResponseEnvelope[dict])
async def generate_access_url(
    document_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    doc = await conn.fetchrow("SELECT document_id, file_name, storage_uri, version_no FROM documents WHERE document_id = $1", document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    user_id = await _resolve_doc_actor(conn, x_user_id)
    client_ip = request.client.host if request.client else "127.0.0.1"

    await conn.execute(
        """
        INSERT INTO document_access_log (
            document_id, user_id, action, accessed_at, ip_address
        ) VALUES ($1, $2, 'ACCESS_URL', NOW(), $3)
        """,
        document_id, user_id, client_ip
    )

    exp_ts = int(time.time()) + 3600
    sig = _sign_document_token(document_id, "DOWNLOAD", exp_ts)
    if doc.get("storage_uri") and doc["storage_uri"].startswith("/ui/"):
        access_url = doc["storage_uri"]
    else:
        access_url = f"/api/v1/documents/{document_id}/download?expires={exp_ts}&token={sig}"

    return ResponseEnvelope(data={
        "document_id": str(document_id),
        "file_name": doc["file_name"],
        "version_no": doc["version_no"],
        "access_url": access_url,
        "expires_in_seconds": 3600
    })


@router.get("/documents/{document_id}/download")
async def download_signed_document(
    document_id: str,
    expires: int = Query(...),
    token: str = Query(...),
    request: Request = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    if not _verify_document_token(document_id, "DOWNLOAD", expires, token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired signed document download URL.")

    doc = await conn.fetchrow("SELECT document_id, file_name, storage_uri FROM documents WHERE document_id = $1", document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    user_id = await _resolve_doc_actor(conn, x_user_id)
    client_ip = request.client.host if (request and request.client) else "127.0.0.1"
    await conn.execute(
        "INSERT INTO document_access_log (document_id, user_id, action, accessed_at, ip_address) VALUES ($1, $2, 'DOWNLOAD', NOW(), $3)",
        document_id, user_id, client_ip,
    )

    uri = doc["storage_uri"] or ""
    if uri.startswith("vault://documents/"):
        rel = uri[len("vault://documents/"):]
        disk_path = VAULT_STORAGE_ROOT / rel
        if disk_path.is_file():
            mime, _ = mimetypes.guess_type(doc["file_name"])
            raw_bytes = disk_path.read_bytes()
            return Response(
                content=raw_bytes,
                media_type=mime or ("application/pdf" if raw_bytes.startswith(b"%PDF") else "application/octet-stream"),
                headers={"Content-Disposition": safe_content_disposition("inline", doc["file_name"], f"{document_id}.pdf")},
            )

    sealed_name, pdf_bytes, media_type = await _seal_and_get_document_bytes(conn, document_id)
    if pdf_bytes is not None:
        return Response(
            content=pdf_bytes,
            media_type=media_type,
            headers={"Content-Disposition": safe_content_disposition("inline", sealed_name, f"{document_id}.pdf")},
        )

    html_resp = await get_document_html(document_id=document_id, request=request, conn=conn)
    return html_resp

@router.get("/documents/{document_id}/access-log", response_model=CollectionEnvelope[DocumentAccessLogOut])
async def get_document_access_log(
    document_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    total = await conn.fetchval("SELECT count(*) FROM document_access_log WHERE document_id = $1", document_id)

    rows = await conn.fetch(
        """
        SELECT 
            dal.document_access_id,
            dal.document_id,
            dal.user_id,
            u.full_name AS user_name,
            dal.action,
            dal.accessed_at,
            dal.ip_address
        FROM document_access_log dal
        LEFT JOIN users u ON dal.user_id = u.user_id
        WHERE dal.document_id = $1
        ORDER BY dal.accessed_at DESC
        LIMIT $2 OFFSET $3
        """,
        document_id, page_size, offset
    )
    data = [DocumentAccessLogOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.post("/documents/{document_id}/archive", response_model=ResponseEnvelope[dict])
async def archive_document(
    document_id: str,
    request: Request,
    conn: asyncpg.Connection = Depends(get_db)
):
    doc = await conn.fetchrow("SELECT document_id, status FROM documents WHERE document_id = $1", document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    default_user = await conn.fetchrow("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1")
    user_id = default_user["user_id"] if default_user else "user-1"
    client_ip = request.client.host if request.client else "127.0.0.1"

    async with conn.transaction():
        await conn.execute("UPDATE documents SET status = 'ARCHIVED' WHERE document_id = $1", document_id)
        await conn.execute(
            """
            INSERT INTO document_access_log (
                document_id, user_id, action, accessed_at, ip_address
            ) VALUES ($1, $2, 'ARCHIVE', NOW(), $3)
            """,
            document_id, user_id, client_ip
        )

    return ResponseEnvelope(data={"document_id": str(document_id), "status": "ARCHIVED"})


async def verify_document_permission(
    conn: asyncpg.Connection,
    document_id: str,
    x_user_id: Optional[str],
    action: str = "EDIT"
) -> Dict[str, Any]:
    """
    Validates document edit and delete permissions:
    - DELETE: strictly restricted to General Manager / Admins (GENERAL_MANAGER, SYS_ADMIN, ADMIN).
      Branch managers and other roles are forbidden (403).
    - EDIT:
      - General Manager / Admins: full access to edit any document.
      - Branch Manager: can edit documents related to inventory in their branch
        (unit located in branch's city or assigned to agent in branch, or lead/uploader in branch).
      - Other roles: 403 Forbidden.
    """
    doc = await conn.fetchrow(
        """
        SELECT 
            d.document_id,
            d.unit_id,
            d.lead_id,
            d.opportunity_id,
            d.contract_id,
            d.customer_id,
            d.uploaded_by_user_id
        FROM documents d
        WHERE d.document_id = $1
        """,
        document_id
    )
    if not doc:
        raise HTTPException(status_code=404, detail="المستند غير موجود")

    target_user_id = x_user_id
    if not target_user_id:
        target_user = await conn.fetchrow("SELECT user_id FROM users WHERE user_id = 'user-51' AND status = 'ACTIVE' LIMIT 1")
        if not target_user:
            target_user = await conn.fetchrow("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at LIMIT 1")
        target_user_id = target_user["user_id"] if target_user else None

    if not target_user_id:
        raise HTTPException(status_code=401, detail="المستخدم غير معرّف")

    user_row = await conn.fetchrow(
        """
        SELECT u.user_id, u.branch_id, b.city_id AS branch_city_id,
               COALESCE(array_agg(r.role_code) FILTER (WHERE r.role_code IS NOT NULL), ARRAY[]::varchar[]) AS roles
        FROM users u
        LEFT JOIN branches b ON u.branch_id = b.branch_id
        LEFT JOIN user_roles ur ON u.user_id = ur.user_id
        LEFT JOIN roles r ON ur.role_id = r.role_id
        WHERE u.user_id = $1
        GROUP BY u.user_id, u.branch_id, b.city_id
        """,
        target_user_id
    )
    if not user_row:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")

    roles = set(r.upper() for r in user_row["roles"])
    is_gm_or_admin = bool(roles & {"GENERAL_MANAGER", "SYS_ADMIN", "ADMIN"})
    is_branch_mgr = bool(roles & {"BRANCH_MANAGER", "SALES_MANAGER"})

    if action == "DELETE":
        if not is_gm_or_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="عملية حذف المستندات محصورة بالمدير العام فقط. ليس لديك الصلاحية لحذف المستندات."
            )
        return dict(doc)

    if action == "EDIT":
        if is_gm_or_admin:
            return dict(doc)

        if is_branch_mgr:
            user_branch_id = user_row["branch_id"]
            user_city_id = user_row["branch_city_id"]

            is_branch_inventory = False

            # Check unit connection for branch inventory
            if doc["unit_id"]:
                unit_row = await conn.fetchrow(
                    """
                    SELECT 
                        u.unit_id,
                        COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) AS unit_city_id
                    FROM units u
                    LEFT JOIN buildings b ON u.building_id = b.building_id
                    LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
                    LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
                    WHERE u.unit_id = $1
                    """,
                    doc["unit_id"]
                )
                if unit_row and user_city_id and unit_row["unit_city_id"] == user_city_id:
                    is_branch_inventory = True
            else:
                # For non-unit documents, check lead or uploader branch connection
                if doc["lead_id"]:
                    lead_branch = await conn.fetchval("SELECT branch_id FROM leads WHERE lead_id = $1", doc["lead_id"])
                    if lead_branch and lead_branch == user_branch_id:
                        is_branch_inventory = True

                if not is_branch_inventory and doc["opportunity_id"]:
                    opp_branch = await conn.fetchval(
                        """
                        SELECT COALESCE(l.branch_id, u.branch_id)
                        FROM opportunities o
                        LEFT JOIN leads l ON o.lead_id = l.lead_id
                        LEFT JOIN users u ON o.assigned_user_id = u.user_id
                        WHERE o.opportunity_id = $1
                        """,
                        doc["opportunity_id"]
                    )
                    if opp_branch and opp_branch == user_branch_id:
                        is_branch_inventory = True

                if not is_branch_inventory and doc["uploaded_by_user_id"]:
                    uploader_branch = await conn.fetchval("SELECT branch_id FROM users WHERE user_id = $1", doc["uploaded_by_user_id"])
                    if uploader_branch and uploader_branch == user_branch_id:
                        is_branch_inventory = True

            if not is_branch_inventory:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="لا تملك صلاحية تعديل هذا المستند، التعديل متاح فقط لمدراء الفروع على مستندات المخزون التابعة لفرعهم وللمدير العام لكافة المستندات."
                )
            return dict(doc)

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ليس لديك صلاحية لتعديل المستندات. الصلاحية متاحة لمدراء الفروع والمدير العام."
        )

    return dict(doc)


SINGLE_DOC_QUERY = f"""
    SELECT {DOC_SELECT_FIELDS}
    {DOC_FROM_JOINS}
    WHERE d.document_id = $1
"""


@router.put("/documents/{document_id}", response_model=ResponseEnvelope[DocumentOut])
async def update_document(
    document_id: str,
    payload: DocumentUpdateIn,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """Update document attributes. Restricted to Branch Managers (branch inventory) and General Manager (all)."""
    await verify_document_permission(conn, document_id, x_user_id, action="EDIT")

    payload_dict = payload.model_dump(exclude_unset=True)
    if not payload_dict:
        row = await conn.fetchrow(SINGLE_DOC_QUERY, document_id)
        item_dict = dict(row)
        if isinstance(item_dict.get("metadata"), str):
            try:
                item_dict["metadata"] = json.loads(item_dict["metadata"])
            except Exception:
                pass
        return ResponseEnvelope(data=DocumentOut(**item_dict), message="لم يتم إجراء أي تعديل")

    if "document_type_code" in payload_dict and not payload_dict.get("document_type_id"):
        dt = await conn.fetchrow("SELECT document_type_id FROM document_types WHERE code = $1", payload_dict["document_type_code"].upper())
        if dt:
            payload_dict["document_type_id"] = dt["document_type_id"]
    payload_dict.pop("document_type_code", None)

    if "metadata" in payload_dict and isinstance(payload_dict["metadata"], dict):
        payload_dict["metadata"] = json.dumps(payload_dict["metadata"])

    if any(k in payload_dict for k in ("unit_id", "building_id", "project_id")):
        cur_links = await conn.fetchrow("SELECT unit_id, building_id, project_id FROM documents WHERE document_id = $1", document_id)
        eff_u = payload_dict.get("unit_id", cur_links["unit_id"] if cur_links else None)
        eff_b = payload_dict.get("building_id", cur_links["building_id"] if cur_links else None)
        eff_p = payload_dict.get("project_id", cur_links["project_id"] if cur_links else None)
        resolved = await _resolve_doc_asset_hierarchy(conn, eff_p, eff_b, eff_u)
        if "building_id" not in payload_dict and resolved["building_id"] and not eff_b:
            payload_dict["building_id"] = resolved["building_id"]
        if "project_id" not in payload_dict and resolved["project_id"] and not eff_p:
            payload_dict["project_id"] = resolved["project_id"]

    updates = []
    params = []
    p_idx = 1
    for k, v in payload_dict.items():
        updates.append(f"{k} = ${p_idx}")
        params.append(v)
        p_idx += 1

    updates.append("version_no = version_no + 1")

    params.append(document_id)
    await conn.execute(
        f"UPDATE documents SET {', '.join(updates)} WHERE document_id = ${p_idx}",
        *params
    )

    # Record access log
    client_ip = request.client.host if request.client else "127.0.0.1"
    user_id = x_user_id or "user-51"
    await conn.execute(
        """
        INSERT INTO document_access_log (
            document_id, user_id, action, accessed_at, ip_address
        ) VALUES ($1, $2, 'UPDATE', NOW(), $3)
        """,
        document_id, user_id, client_ip
    )

    row = await conn.fetchrow(SINGLE_DOC_QUERY, document_id)
    item_dict = dict(row)
    if isinstance(item_dict.get("metadata"), str):
        try:
            item_dict["metadata"] = json.loads(item_dict["metadata"])
        except Exception:
            pass

    if isinstance(item_dict.get("metadata"), dict):
        await sync_deed_from_document(
            conn=conn,
            doc_id=document_id,
            doc_type_code=item_dict.get("document_type_code"),
            project_id=item_dict.get("project_id"),
            building_id=item_dict.get("building_id"),
            unit_id=item_dict.get("unit_id"),
            issued_at=item_dict.get("issued_at"),
            metadata=item_dict.get("metadata"),
        )

    return ResponseEnvelope(data=DocumentOut(**item_dict), message="تم تحديث بيانات المستند بنجاح")


@router.delete("/documents/{document_id}", response_model=ResponseEnvelope[dict])
async def delete_document(
    document_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """Permanently delete a document and its access log records. Strictly restricted to General Manager only."""
    doc_info = await verify_document_permission(conn, document_id, x_user_id, action="DELETE")
    old_uri = await conn.fetchval("SELECT storage_uri FROM documents WHERE document_id = $1", document_id)

    async with conn.transaction():
        await conn.execute("DELETE FROM document_access_log WHERE document_id = $1", document_id)
        await conn.execute("DELETE FROM documents WHERE document_id = $1", document_id)

    if old_uri and old_uri.startswith("vault://documents/"):
        rel = old_uri[len("vault://documents/"):]
        still_ref = await conn.fetchval("SELECT 1 FROM documents WHERE storage_uri = $1 LIMIT 1", old_uri)
        if not still_ref:
            disk_path = VAULT_STORAGE_ROOT / rel
            if disk_path.is_file():
                try:
                    disk_path.unlink()
                except OSError:
                    pass

    return ResponseEnvelope(
        data={"deleted": True, "document_id": document_id},
        message="تم حذف المستند بنجاح"
    )

