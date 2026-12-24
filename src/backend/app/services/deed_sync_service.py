"""
Bi-directional synchronization helpers between `documents` (vault records) and `asset_deeds`
(structured REGA title deed & statutory disclosure records).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import asyncpg

from app.database import get_next_id
from app.services.document_templates import ensure_official_saudi_document_types

VAULT_STORAGE_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent / "storage" / "documents"

DEED_DOCUMENT_CODES = {
    "TITLE_DEED",
    "REAL_ESTATE_REGISTRY_DEED",
    "UNIT_SUBDIVISION_DOC",
    "ENCUMBRANCE_LIEN_CERT",
}

DOC_CODE_TO_DEED_TYPE = {
    "TITLE_DEED": "ELECTRONIC_DEED",
    "REAL_ESTATE_REGISTRY_DEED": "REAL_ESTATE_REGISTRY",
    "UNIT_SUBDIVISION_DOC": "SUBDIVISION_DEED",
    "ENCUMBRANCE_LIEN_CERT": "ELECTRONIC_DEED",
}

DEED_TYPE_TO_DOC_CODE = {
    "ELECTRONIC_DEED": "TITLE_DEED",
    "REAL_ESTATE_REGISTRY": "REAL_ESTATE_REGISTRY_DEED",
    "SUBDIVISION_DEED": "UNIT_SUBDIVISION_DOC",
}


def _parse_opt_date(val: Any) -> Optional[date]:
    if val is None or val == "":
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    s = str(val).strip()
    if not s:
        return None
    return date.fromisoformat(s[:10])


def _parse_opt_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except Exception:
        return None


def _parse_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "on")


async def _resolve_asset_hierarchy_with_owner(
    conn: asyncpg.Connection,
    project_id: Optional[str],
    building_id: Optional[str],
    unit_id: Optional[str],
) -> Dict[str, Optional[str]]:
    eff_u = unit_id
    eff_b = building_id
    eff_p = project_id
    eff_owner: Optional[str] = None

    if eff_u:
        r = await conn.fetchrow(
            """
            SELECT u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
                   COALESCE(u.owner_customer_id, b.owner_customer_id, p_direct.owner_customer_id, p_bld.owner_customer_id) AS owner_customer_id
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
            LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
            WHERE u.unit_id = $1
            """,
            eff_u,
        )
        if r:
            eff_b = eff_b or r["building_id"]
            eff_p = eff_p or r["project_id"]
            eff_owner = r["owner_customer_id"]

    if eff_b and (not eff_p or not eff_owner):
        r = await conn.fetchrow(
            """
            SELECT b.project_id, COALESCE(b.owner_customer_id, p.owner_customer_id, p.developer_customer_id) AS owner_customer_id
            FROM buildings b
            LEFT JOIN projects p ON b.project_id = p.project_id
            WHERE b.building_id = $1
            """,
            eff_b,
        )
        if r:
            eff_p = eff_p or r["project_id"]
            eff_owner = eff_owner or r["owner_customer_id"]

    if eff_p and not eff_owner:
        eff_owner = await conn.fetchval(
            "SELECT COALESCE(owner_customer_id, developer_customer_id) FROM projects WHERE project_id = $1",
            eff_p,
        )

    return {
        "unit_id": eff_u,
        "building_id": eff_b,
        "project_id": eff_p,
        "owner_customer_id": eff_owner,
    }


async def sync_deed_from_document(
    conn: asyncpg.Connection,
    doc_id: str,
    doc_type_code: Optional[str],
    project_id: Optional[str],
    building_id: Optional[str],
    unit_id: Optional[str],
    issued_at: Optional[date],
    metadata: Optional[Dict[str, Any]],
) -> Optional[str]:
    """
    When a document of type TITLE_DEED / REAL_ESTATE_REGISTRY_DEED / UNIT_SUBDIVISION_DOC / ENCUMBRANCE_LIEN_CERT
    includes `deed_number` in metadata and links to a unit/building/project, synchronize a structured record in `asset_deeds`.
    """
    code = (doc_type_code or "").upper()
    if code not in DEED_DOCUMENT_CODES or not metadata:
        return None

    deed_number = str(metadata.get("deed_number") or "").strip()
    if len(deed_number) < 2:
        return None

    hier = await _resolve_asset_hierarchy_with_owner(conn, project_id, building_id, unit_id)
    eff_u, eff_b, eff_p = hier["unit_id"], hier["building_id"], hier["project_id"]
    if eff_u:
        asset_level = "UNIT"
    elif eff_b:
        asset_level = "BUILDING"
    elif eff_p:
        asset_level = "PROJECT"
    else:
        return None

    deed_type = str(metadata.get("deed_type") or DOC_CODE_TO_DEED_TYPE.get(code, "ELECTRONIC_DEED")).strip().upper()
    deed_date = _parse_opt_date(metadata.get("deed_date")) or issued_at
    issuing_authority = str(metadata.get("issuing_authority") or "").strip() or None
    area_sqm = _parse_opt_float(metadata.get("area_sqm"))
    encumbrance_status = str(metadata.get("encumbrance_status") or "CLEAR").strip().upper()
    mortgage_holder = str(metadata.get("mortgage_holder") or "").strip() or None
    encumbrance_details = str(metadata.get("encumbrance_details") or "").strip() or None
    disputes_disclosure = str(metadata.get("disputes_disclosure") or "").strip() or None
    easements_rights = str(metadata.get("easements_rights") or "").strip() or None
    utilities_services_status = str(metadata.get("utilities_services_status") or "").strip() or None
    material_facts_disclosure = str(metadata.get("material_facts_disclosure") or "").strip() or None
    is_primary = _parse_bool(metadata.get("is_primary"), default=False)

    existing_deed_id = await conn.fetchval(
        "SELECT deed_id FROM asset_deeds WHERE document_id = $1 LIMIT 1",
        doc_id,
    )
    if existing_deed_id:
        await conn.execute(
            """
            UPDATE asset_deeds
            SET asset_level = $1, project_id = $2, building_id = $3, unit_id = $4,
                deed_number = $5, deed_type = $6, deed_date = $7, issuing_authority = $8, area_sqm = $9,
                encumbrance_status = $10, mortgage_holder = $11, encumbrance_details = $12,
                disputes_disclosure = $13, easements_rights = $14, utilities_services_status = $15,
                material_facts_disclosure = $16, is_primary = $17
            WHERE deed_id = $18
            """,
            asset_level, eff_p, eff_b, eff_u,
            deed_number, deed_type, deed_date, issuing_authority, area_sqm,
            encumbrance_status, mortgage_holder, encumbrance_details,
            disputes_disclosure, easements_rights, utilities_services_status,
            material_facts_disclosure, is_primary, existing_deed_id,
        )
        deed_id = existing_deed_id
    else:
        deed_id = await get_next_id(conn, "asset_deeds", "deed")
        await conn.execute(
            """
            INSERT INTO asset_deeds (
                deed_id, asset_level, project_id, building_id, unit_id,
                deed_number, deed_type, deed_date, issuing_authority, area_sqm,
                encumbrance_status, mortgage_holder, encumbrance_details,
                disputes_disclosure, easements_rights, utilities_services_status,
                material_facts_disclosure, document_id, is_primary, status
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,'ACTIVE')
            """,
            deed_id, asset_level, eff_p, eff_b, eff_u,
            deed_number, deed_type, deed_date, issuing_authority, area_sqm,
            encumbrance_status, mortgage_holder, encumbrance_details,
            disputes_disclosure, easements_rights, utilities_services_status,
            material_facts_disclosure, doc_id, is_primary,
        )

    if is_primary:
        if asset_level == "UNIT" and eff_u:
            await conn.execute("UPDATE units SET title_deed_number = $1 WHERE unit_id = $2", deed_number, eff_u)
        elif asset_level == "BUILDING" and eff_b:
            await conn.execute("UPDATE buildings SET title_deed_number = $1 WHERE building_id = $2", deed_number, eff_b)
        elif asset_level == "PROJECT" and eff_p:
            await conn.execute("UPDATE projects SET title_deed_number = $1 WHERE project_id = $2", deed_number, eff_p)

    return deed_id


async def sync_document_from_deed(
    conn: asyncpg.Connection,
    deed_row: Dict[str, Any],
    org_id: str,
    customer_id: Optional[str] = None,
    file_name: Optional[str] = None,
    raw_file_bytes: Optional[bytes] = None,
    expires_at: Optional[date] = None,
    user_id: Optional[str] = None,
    client_ip: str = "127.0.0.1",
) -> str:
    """
    Create and link an official document record in `documents` whenever a deed is created via
    `/api/v1/assets/deeds` without an existing `document_id`.
    """
    deed_id = deed_row["deed_id"]
    deed_number = deed_row["deed_number"]
    deed_type = (deed_row.get("deed_type") or "ELECTRONIC_DEED").upper()
    doc_code = DEED_TYPE_TO_DOC_CODE.get(deed_type, "TITLE_DEED")

    dt = await conn.fetchrow("SELECT document_type_id, name FROM document_types WHERE code = $1", doc_code)
    if not dt:
        await ensure_official_saudi_document_types(conn)
        dt = await conn.fetchrow("SELECT document_type_id, name FROM document_types WHERE code = $1", doc_code)

    hier = await _resolve_asset_hierarchy_with_owner(
        conn,
        deed_row.get("project_id"),
        deed_row.get("building_id"),
        deed_row.get("unit_id"),
    )
    eff_customer_id = customer_id or hier["owner_customer_id"]

    if not user_id:
        user_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at ASC LIMIT 1")

    doc_id = await get_next_id(conn, "documents", "document")
    now = datetime.now(timezone.utc)
    issued_at = _parse_opt_date(deed_row.get("deed_date")) or date.today()
    clean_num = deed_number.replace(" ", "_").replace("/", "-")
    eff_file_name = (file_name or "").strip() or f"صك_ملكية_{clean_num}_{doc_id}.pdf"

    if raw_file_bytes is not None and len(raw_file_bytes) > 0:
        file_hash = hashlib.sha256(raw_file_bytes).hexdigest()
        VAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        safe_base = os.path.basename(eff_file_name).replace(" ", "_")
        disk_name = f"{doc_id}_v1_{safe_base}"
        (VAULT_STORAGE_ROOT / disk_name).write_bytes(raw_file_bytes)
        storage_uri = f"vault://documents/{disk_name}"
    else:
        storage_uri = f"/vault/generated/{doc_code.lower()}/{eff_file_name}"
        file_hash = hashlib.sha256(f"{doc_id}-{deed_id}-{deed_number}-{now.isoformat()}".encode()).hexdigest()

    meta_payload = {
        "deed_id": deed_id,
        "deed_number": deed_number,
        "deed_type": deed_type,
        "deed_date": issued_at.isoformat() if issued_at else None,
        "issuing_authority": deed_row.get("issuing_authority"),
        "area_sqm": float(deed_row["area_sqm"]) if deed_row.get("area_sqm") is not None else None,
        "encumbrance_status": deed_row.get("encumbrance_status") or "CLEAR",
        "mortgage_holder": deed_row.get("mortgage_holder"),
        "encumbrance_details": deed_row.get("encumbrance_details"),
        "disputes_disclosure": deed_row.get("disputes_disclosure"),
        "easements_rights": deed_row.get("easements_rights"),
        "utilities_services_status": deed_row.get("utilities_services_status"),
        "material_facts_disclosure": deed_row.get("material_facts_disclosure"),
        "is_primary": bool(deed_row.get("is_primary")),
    }
    notes_txt = f"صك رقم {deed_number} — حالة القيود: {meta_payload['encumbrance_status']}"
    if meta_payload["disputes_disclosure"]:
        notes_txt += f" • الإفصاح: {meta_payload['disputes_disclosure']}"

    await conn.execute(
        """
        INSERT INTO documents (
            document_id, organization_id, document_type_id, customer_id, unit_id, building_id, project_id,
            notes, metadata, file_name, storage_uri, file_hash, version_no,
            issued_at, expires_at, status, uploaded_by_user_id, created_at
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb,$10,$11,$12,1,$13,$14,'ACTIVE',$15,$16)
        """,
        doc_id, org_id, dt["document_type_id"] if dt else None,
        eff_customer_id, hier["unit_id"], hier["building_id"], hier["project_id"],
        notes_txt, json.dumps(meta_payload), eff_file_name, storage_uri, file_hash,
        issued_at, expires_at, user_id, now,
    )
    await conn.execute(
        "UPDATE asset_deeds SET document_id = $1 WHERE deed_id = $2",
        doc_id, deed_id,
    )
    await conn.execute(
        "INSERT INTO document_access_log (document_id, user_id, action, accessed_at, ip_address) VALUES ($1, $2, 'UPLOAD', $3, $4)",
        doc_id, user_id, now, client_ip,
    )
    return doc_id
