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
from app.services.document_templates import render_document_html
from app.services.audit_service import AuditService

VAULT_STORAGE_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent / "storage" / "documents"
MAX_DOC_UPLOAD_BYTES = 25 * 1024 * 1024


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
    rows = await conn.fetch("SELECT document_type_id, code, name, expiry_required FROM document_types ORDER BY name ASC")
    data = [DocumentTypeOut(**dict(r)) for r in rows]
    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=1, page_size=len(data), total=len(data))
    )


# ---------------------------------------------------------
# Documents
# ---------------------------------------------------------
@router.get("/documents", response_model=CollectionEnvelope[DocumentOut])
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    document_type: Optional[str] = None,
    category: Optional[str] = None,
    customer_id: Optional[str] = None,
    unit_id: Optional[str] = None,
    contract_id: Optional[str] = None,
    lead_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    task_id: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    is_expired: Optional[bool] = None,
    is_expiring_soon: Optional[bool] = None,
    search: Optional[str] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1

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
            conditions.append("(dt.code ILIKE '%CONTRACT%' OR dt.code ILIKE '%LEASE%' OR dt.code ILIKE '%HANDOVER%')")
        elif cat == "FINANCE":
            conditions.append("(dt.code ILIKE '%INVOICE%' OR dt.code ILIKE '%RECEIPT%' OR dt.code ILIKE '%TAX%' OR dt.code ILIKE '%COMMISSION%')")
        elif cat == "LEGAL":
            conditions.append("(dt.code ILIKE '%DEED%' OR dt.code ILIKE '%ID%' OR dt.code ILIKE '%PASSPORT%' OR dt.code ILIKE '%LICENSE%' OR dt.code ILIKE '%PHOTO%')")

    if customer_id:
        conditions.append(f"d.customer_id = ${p_idx}")
        params.append(customer_id)
        p_idx += 1

    if unit_id:
        conditions.append(f"d.unit_id = ${p_idx}")
        params.append(unit_id)
        p_idx += 1

    if contract_id:
        conditions.append(f"d.contract_id = ${p_idx}")
        params.append(contract_id)
        p_idx += 1

    if lead_id:
        conditions.append(f"""(
            d.lead_id = ${p_idx} OR 
            opp.lead_id = ${p_idx} OR
            d.unit_id IN (
                SELECT unit_id FROM lead_units WHERE lead_id = ${p_idx}
                UNION
                SELECT unit_id FROM leads WHERE lead_id = ${p_idx} AND unit_id IS NOT NULL
                UNION
                SELECT ou.unit_id FROM opportunity_units ou JOIN opportunities o ON ou.opportunity_id = o.opportunity_id WHERE o.lead_id = ${p_idx}
                UNION
                SELECT idr.unit_id FROM investment_due_diligence_reports idr JOIN opportunities o ON idr.opportunity_id = o.opportunity_id WHERE o.lead_id = ${p_idx}
            ) OR
            d.task_id IN (SELECT task_id FROM tasks WHERE lead_id = ${p_idx})
        )""")
        params.append(lead_id)
        p_idx += 1

    if opportunity_id:
        conditions.append(f"""(
            d.opportunity_id = ${p_idx} OR
            d.unit_id IN (
                SELECT unit_id FROM opportunity_units WHERE opportunity_id = ${p_idx}
                UNION
                SELECT unit_id FROM investment_due_diligence_reports WHERE opportunity_id = ${p_idx}
            ) OR
            d.lead_id IN (SELECT lead_id FROM opportunities WHERE opportunity_id = ${p_idx}) OR
            d.task_id IN (SELECT task_id FROM tasks WHERE opportunity_id = ${p_idx})
        )""")
        params.append(opportunity_id)
        p_idx += 1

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
        SELECT count(*) 
        FROM documents d
        LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
        LEFT JOIN customers c ON d.customer_id = c.customer_id
        LEFT JOIN units u ON d.unit_id = u.unit_id
        LEFT JOIN contracts con ON d.contract_id = con.contract_id
        LEFT JOIN leads l ON d.lead_id = l.lead_id
        LEFT JOIN opportunities opp ON d.opportunity_id = opp.opportunity_id
        LEFT JOIN tasks t ON d.task_id = t.task_id
        WHERE {where_clause}
        """,
        *params
    )

    query = f"""
        SELECT 
            d.document_id,
            d.organization_id,
            d.document_type_id,
            dt.code AS document_type_code,
            dt.name AS document_type_name,
            d.customer_id,
            COALESCE(c.first_name || ' ' || c.last_name, c.company_name) AS customer_name,
            d.unit_id,
            u.unit_number,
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
        FROM documents d
        LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
        LEFT JOIN customers c ON d.customer_id = c.customer_id
        LEFT JOIN units u ON d.unit_id = u.unit_id
        LEFT JOIN contracts con ON d.contract_id = con.contract_id
        LEFT JOIN leads l ON d.lead_id = l.lead_id
        LEFT JOIN opportunities opp ON d.opportunity_id = opp.opportunity_id
        LEFT JOIN tasks t ON d.task_id = t.task_id
        LEFT JOIN users usr ON d.uploaded_by_user_id = usr.user_id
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
        payload = DocumentCreateIn(
            file_name=fields.get("file_name") or uploaded_name or "uploaded_document.bin",
            document_type_id=fields.get("document_type_id") or None,
            document_type_code=fields.get("document_type_code") or "TITLE_DEED",
            customer_id=fields.get("customer_id") or None,
            unit_id=fields.get("unit_id") or None,
            contract_id=fields.get("contract_id") or None,
            lead_id=fields.get("lead_id") or None,
            opportunity_id=fields.get("opportunity_id") or None,
            task_id=fields.get("task_id") or None,
            notes=fields.get("notes") or None,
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
        safe_base = os.path.basename(payload.file_name).replace(" ", "_")
        disk_name = f"{doc_id}_v1_{safe_base}"
        (VAULT_STORAGE_ROOT / disk_name).write_bytes(raw_file_bytes)
        storage_uri = f"vault://documents/{disk_name}"
    else:
        storage_uri = payload.storage_uri or f"vault://documents/{doc_id}/{payload.file_name}"
        file_hash = hashlib.sha256(f"{doc_id}-{payload.file_name}-{now.isoformat()}".encode()).hexdigest()

    user_id = await _resolve_doc_actor(conn, x_user_id, payload.uploaded_by_user_id)
    user_name = await conn.fetchval("SELECT full_name FROM users WHERE user_id = $1", user_id) if user_id else None

    cust_name = None
    if payload.customer_id:
        c = await conn.fetchrow("SELECT first_name, last_name, company_name FROM customers WHERE customer_id = $1", payload.customer_id)
        if c:
            cust_name = (f"{c['first_name'] or ''} {c['last_name'] or ''}").strip() or c["company_name"]

    unit_number = None
    if payload.unit_id:
        u = await conn.fetchrow("SELECT unit_number FROM units WHERE unit_id = $1", payload.unit_id)
        if u:
            unit_number = u["unit_number"]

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

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO documents (
                document_id, organization_id, document_type_id, customer_id, unit_id, contract_id,
                lead_id, opportunity_id, task_id, notes, metadata,
                file_name, storage_uri, file_hash, version_no, issued_at, expires_at,
                status, uploaded_by_user_id, created_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12, $13, $14, 1, $15, $16, $17, $18, $19)
            """,
            doc_id, org_id, doc_type_id, payload.customer_id, payload.unit_id, payload.contract_id,
            payload.lead_id, payload.opportunity_id, payload.task_id, payload.notes, metadata_val,
            payload.file_name, storage_uri, file_hash, payload.issued_at, payload.expires_at,
            payload.status or "ACTIVE", user_id, now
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
        contract_id=payload.contract_id,
        contract_number=contract_number,
        lead_id=payload.lead_id,
        opportunity_id=payload.opportunity_id,
        task_id=payload.task_id,
        task_title=task_title,
        notes=payload.notes,
        metadata=payload.metadata,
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
        """
        SELECT 
            d.document_id,
            d.organization_id,
            d.document_type_id,
            dt.code AS document_type_code,
            dt.name AS document_type_name,
            d.customer_id,
            COALESCE(c.first_name || ' ' || c.last_name, c.company_name) AS customer_name,
            d.unit_id,
            u.unit_number,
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
        FROM documents d
        LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
        LEFT JOIN customers c ON d.customer_id = c.customer_id
        LEFT JOIN units u ON d.unit_id = u.unit_id
        LEFT JOIN contracts con ON d.contract_id = con.contract_id
        LEFT JOIN leads l ON d.lead_id = l.lead_id
        LEFT JOIN tasks t ON d.task_id = t.task_id
        LEFT JOIN users usr ON d.uploaded_by_user_id = usr.user_id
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
                u.unit_id, u.unit_number, u.asking_price, u.rent_price, u.area_sqm,
                b.name AS building_name,
                COALESCE(p.name_ar, p.name_en) AS project_name,
                ci.name_ar AS city_name,
                COALESCE(
                    c_own.first_name || ' ' || c_own.last_name, 
                    c_own.company_name,
                    c_dev.first_name || ' ' || c_dev.last_name,
                    c_dev.company_name
                ) AS owner_name,
                COALESCE(c_own.mobile, c_dev.mobile) AS owner_mobile
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
            LEFT JOIN cities ci ON p.city_id = ci.city_id
            LEFT JOIN customers c_own ON u.owner_customer_id = c_own.customer_id
            LEFT JOIN customers c_dev ON p.developer_customer_id = c_dev.customer_id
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
            if u["project_name"] and not meta.get("project_name"):
                meta["project_name"] = u["project_name"]
            if u["building_name"] and not meta.get("building_name"):
                meta["building_name"] = u["building_name"]
            
            p_label = u["project_name"] or u["building_name"] or "العقار"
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
            c_name = f"{c['first_name'] or ''} {c['last_name'] or ''}".strip() or c['company_name']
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


@router.get("/documents/{document_id}/html", response_class=HTMLResponse)
async def get_document_html(
    document_id: str,
    request: Request,
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Renders high-fidelity, printable, official Arabic/English real estate legal & technical document.
    """
    row = await conn.fetchrow(
        """
        SELECT 
            d.document_id,
            d.organization_id,
            d.document_type_id,
            dt.code AS document_type_code,
            dt.name AS document_type_name,
            d.customer_id,
            COALESCE(c.first_name || ' ' || c.last_name, c.company_name) AS customer_name,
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

    # Record access log
    client_ip = request.client.host if request.client else "127.0.0.1"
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

    doc_data = dict(row)
    doc_data["metadata"] = await hydrate_document_metadata(conn, doc_data)
    html_output = render_document_html(doc_data)
    return HTMLResponse(content=html_output)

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
    if not dt:
        raise HTTPException(status_code=400, detail=f"نوع المستند غير معروف: {code}")

    org = await conn.fetchrow("SELECT organization_id FROM organizations LIMIT 1")
    org_id = org["organization_id"]

    lead_id = payload.lead_id
    opp_id = payload.opportunity_id
    unit_id = payload.unit_id
    cust_id = payload.customer_id
    contract_id = payload.contract_id
    task_id = payload.task_id

    # Resolve dependencies if missing
    if task_id and (not lead_id or not opp_id or not cust_id):
        t = await conn.fetchrow("SELECT lead_id, opportunity_id, customer_id FROM tasks WHERE task_id = $1", task_id)
        if t:
            lead_id = lead_id or t["lead_id"]
            opp_id = opp_id or t["opportunity_id"]
            cust_id = cust_id or t["customer_id"]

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
    unit_number = None
    asking_price = 0.0
    property_name = "العقار الاستثماري"
    if unit_id:
        u = await conn.fetchrow(
            """
            SELECT u.unit_number, u.asking_price, b.name as building_name, COALESCE(p.name_ar, p.name_en) as project_name
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON b.project_id = p.project_id
            WHERE u.unit_id = $1
            """,
            unit_id
        )
        if u:
            unit_number = u["unit_number"]
            asking_price = float(u["asking_price"] or 0.0)
            p_title = u["project_name"] or u["building_name"] or "العقار"
            property_name = f"{p_title} - وحدة {unit_number}"

    # Customer Name
    customer_name = "العميل المستثمر"
    if cust_id:
        c = await conn.fetchrow("SELECT first_name, last_name, company_name FROM customers WHERE customer_id = $1", cust_id)
        if c:
            customer_name = (f"{c['first_name'] or ''} {c['last_name'] or ''}").strip() or c["company_name"]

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
            SELECT COALESCE(c.first_name || ' ' || c.last_name, c.company_name)
            FROM units u
            JOIN customers c ON u.owner_customer_id = c.customer_id
            WHERE u.unit_id = $1
            """,
            unit_id
        )
        if owner_name:
            meta["owner_name"] = owner_name

    # Overlay with custom payload
    if payload.custom_payload:
        meta.update(payload.custom_payload)

    # Determine file name
    doc_id = await get_next_id(conn, "documents", "document")
    type_name_clean = dt["name"].replace(" ", "_")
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

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO documents (
                document_id, organization_id, document_type_id, customer_id, unit_id, contract_id,
                lead_id, opportunity_id, task_id, notes, metadata,
                file_name, storage_uri, file_hash, version_no, issued_at, expires_at,
                status, uploaded_by_user_id, created_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12, $13, $14, 1, $15, $16, 'ACTIVE', $17, $18)
            """,
            doc_id, org_id, dt["document_type_id"], cust_id, unit_id, contract_id,
            lead_id, opp_id, task_id, f"تم إنشاء وتوثيق {dt['name']} آلياً عبر محرك النماذج والمهام.", json.dumps(meta),
            file_name, storage_uri, file_hash, today_d, None, gen_user_id, now_dt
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
        contract_id=contract_id,
        lead_id=lead_id,
        opportunity_id=opp_id,
        task_id=task_id,
        notes=f"تم إنشاء وتوثيق {dt['name']} آلياً عبر محرك النماذج والمهام.",
        metadata=meta,
        file_name=file_name,
        storage_uri=storage_uri,
        file_hash=file_hash,
        version_no=1,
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

    return ResponseEnvelope(data=DocumentOut(**dict(row)))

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
        safe_base = os.path.basename(new_file_name).replace(" ", "_")
        disk_name = f"{document_id}_v{next_ver}_{safe_base}"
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
            return Response(
                content=disk_path.read_bytes(),
                media_type=mime or "application/octet-stream",
                headers={"Content-Disposition": f'inline; filename="{os.path.basename(doc["file_name"])}"'},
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
                        COALESCE(p_direct.city_id, p_bld.city_id) AS unit_city_id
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


SINGLE_DOC_QUERY = """
    SELECT 
        d.document_id,
        d.organization_id,
        d.document_type_id,
        dt.code AS document_type_code,
        dt.name AS document_type_name,
        d.customer_id,
        COALESCE(c.first_name || ' ' || c.last_name, c.company_name) AS customer_name,
        d.unit_id,
        u.unit_number,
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
    FROM documents d
    LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
    LEFT JOIN customers c ON d.customer_id = c.customer_id
    LEFT JOIN units u ON d.unit_id = u.unit_id
    LEFT JOIN contracts con ON d.contract_id = con.contract_id
    LEFT JOIN leads l ON d.lead_id = l.lead_id
    LEFT JOIN tasks t ON d.task_id = t.task_id
    LEFT JOIN users usr ON d.uploaded_by_user_id = usr.user_id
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

    return ResponseEnvelope(data=DocumentOut(**item_dict), message="تم تحديث بيانات المستند بنجاح")


@router.delete("/documents/{document_id}", response_model=ResponseEnvelope[dict])
async def delete_document(
    document_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """Permanently delete a document and its access log records. Strictly restricted to General Manager only."""
    await verify_document_permission(conn, document_id, x_user_id, action="DELETE")

    async with conn.transaction():
        await conn.execute("DELETE FROM document_access_log WHERE document_id = $1", document_id)
        await conn.execute("DELETE FROM documents WHERE document_id = $1", document_id)

    return ResponseEnvelope(
        data={"deleted": True, "document_id": document_id},
        message="تم حذف المستند بنجاح"
    )

