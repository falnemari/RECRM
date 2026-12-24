import asyncio
import hashlib
import json
from datetime import datetime, date, timezone
import asyncpg

from app.config import settings
from app.database import get_next_id
from app.routers.documents import hydrate_document_metadata, _resolve_doc_asset_hierarchy
from app.services.document_templates import ensure_official_saudi_document_types


async def backfill():
    print(f"[backfill_contracts] Connecting to database: {settings.DB_NAME}")
    conn = await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    try:
        await ensure_official_saudi_document_types(conn)
        org_id = await conn.fetchval("SELECT organization_id FROM organizations WHERE status = 'ACTIVE' LIMIT 1") or "organization-1"
        actor_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY user_id LIMIT 1") or "user-51"

        rows = await conn.fetch(
            """
            SELECT c.*
            FROM contracts c
            WHERE NOT EXISTS (SELECT 1 FROM documents d WHERE d.contract_id = c.contract_id)
            ORDER BY c.contract_id
            """
        )
        print(f"[backfill_contracts] Found {len(rows)} unlinked contracts.")
        created_count = 0

        for c in rows:
            ten = await conn.fetchrow(
                "SELECT * FROM tenancies WHERE contract_number = $1 OR contract_number = $2 LIMIT 1",
                c["contract_number"], c["contract_id"],
            )
            res_row = None
            if c["reservation_id"]:
                res_row = await conn.fetchrow("SELECT * FROM reservations WHERE reservation_id = $1", c["reservation_id"])
            opp_id = c["opportunity_id"] or (res_row["opportunity_id"] if res_row else None) or (ten["opportunity_id"] if ten else None)
            lead_id = c["lead_id"] or (ten["lead_id"] if ten else None)
            if not lead_id and opp_id:
                lead_id = await conn.fetchval("SELECT lead_id FROM opportunities WHERE opportunity_id = $1", opp_id)

            cust_id = (
                (ten["tenant_customer_id"] if ten else None)
                or (res_row["customer_id"] if res_row else None)
                or (await conn.fetchval("SELECT customer_id FROM opportunities WHERE opportunity_id = $1", opp_id) if opp_id else None)
                or (await conn.fetchval("SELECT customer_id FROM leads WHERE lead_id = $1", lead_id) if lead_id else None)
            )
            unit_id = (
                (ten["unit_id"] if ten else None)
                or (res_row["unit_id"] if res_row else None)
                or (await conn.fetchval("SELECT unit_id FROM opportunity_units WHERE opportunity_id = $1 ORDER BY is_primary DESC LIMIT 1", opp_id) if opp_id else None)
                or (await conn.fetchval("SELECT unit_id FROM lead_units WHERE lead_id = $1 ORDER BY is_primary DESC LIMIT 1", lead_id) if lead_id else None)
                or (await conn.fetchval("SELECT unit_id FROM leads WHERE lead_id = $1", lead_id) if lead_id else None)
            )

            c_type = (c["contract_type"] or "SALE").upper()
            if c_type == "SALE":
                doc_code = "SALE_CONTRACT"
                prefix = "عقد_بيع_موثق"
            elif ten and (ten["contract_type"] or "").upper() == "COMMERCIAL":
                doc_code = "COMMERCIAL_LEASE"
                prefix = "عقد_إيجار_تجاري"
            else:
                doc_code = "LEASE"
                prefix = "عقد_إيجار_سكني"

            dt = await conn.fetchrow("SELECT document_type_id, name FROM document_types WHERE code = $1", doc_code)
            asset_info = await _resolve_doc_asset_hierarchy(conn, None, None, unit_id)

            base_meta = {
                "contract_id": c["contract_id"],
                "contract_number": c["contract_number"],
                "contract_type": c_type,
                "contract_amount": float(c["contract_value"] or 0.0),
                "start_date": c["start_date"].isoformat() if c["start_date"] else None,
                "end_date": c["end_date"].isoformat() if c["end_date"] else None,
                "backfilled_historical": True,
            }
            meta = await hydrate_document_metadata(
                conn,
                {
                    "document_type_code": doc_code,
                    "customer_id": cust_id,
                    "unit_id": unit_id,
                    "building_id": asset_info["building_id"],
                    "project_id": asset_info["project_id"],
                    "lead_id": lead_id,
                    "opportunity_id": opp_id,
                    "contract_id": c["contract_id"],
                    "metadata": base_meta,
                },
            )

            doc_id = await get_next_id(conn, "documents", "document")
            file_name = f"{prefix}_{c['contract_number']}_{doc_id}.pdf"
            storage_uri = f"/vault/generated/{doc_code.lower()}/{file_name}"
            now_dt = datetime.now(timezone.utc)
            file_hash = hashlib.sha256(f"{doc_id}-{file_name}-{now_dt.isoformat()}".encode()).hexdigest()
            doc_status = "ARCHIVED" if (c["status"] or "").upper() in ("CANCELLED", "TERMINATED") else "ACTIVE"
            issued_d = c["start_date"] or date.today()
            expires_d = c["end_date"]

            async with conn.transaction():
                await conn.execute(
                    """
                    INSERT INTO documents (
                        document_id, organization_id, document_type_id, customer_id,
                        unit_id, building_id, project_id, contract_id, lead_id, opportunity_id,
                        notes, metadata, file_name, storage_uri, file_hash, version_no,
                        issued_at, expires_at, status, uploaded_by_user_id, created_at
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13,$14,$15,1,$16,$17,$18,$19,$20)
                    """,
                    doc_id, org_id, dt["document_type_id"], cust_id,
                    unit_id, asset_info["building_id"], asset_info["project_id"], c["contract_id"],
                    lead_id, opp_id,
                    f"ربط وأرشفة رسمية تلقائية للعقد {c['contract_number']} ({c['status']}).",
                    json.dumps(meta, default=str),
                    file_name, storage_uri, file_hash, issued_d, expires_d, doc_status, actor_id, now_dt,
                )
            created_count += 1
            print(f"  + {c['contract_id']} ({c['contract_number']}) -> {doc_id} [{doc_code}, {doc_status}]")

        rem = await conn.fetchval(
            "SELECT count(*) FROM contracts c WHERE NOT EXISTS (SELECT 1 FROM documents d WHERE d.contract_id = c.contract_id)"
        )
        print(f"[backfill_contracts] Done. Created: {created_count}, Remaining unlinked: {rem}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(backfill())
