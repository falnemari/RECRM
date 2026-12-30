#!/usr/bin/env python3
"""
ترقية قاعدة البيانات لدعم تأجير/التعاقد على ومعاينة مجموعة من الوحدات العقارية ضمن عقد موحد واحد.
Idempotent schema migration adding:
  - viewing_units  (يربط الزيارة الميدانية الواحدة بعدة وحدات عقارية)
  - tenancy_units  (يربط عقد الإيجار الواحد في tenancies بعدة وحدات مع حصة الإيجار لكل وحدة)
  - contract_units (يربط سجل العقد في contracts بكافة الوحدات المشمولة فيه)
مع تعبئة السجلات التاريخية القائمة تلقائياً (Backfill) دون المساس بأي بيانات حالية.
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "backend"))

import asyncpg
from app.config import settings


DDL_SQL = """
CREATE TABLE IF NOT EXISTS viewing_units (
    viewing_id VARCHAR(64) NOT NULL REFERENCES viewings(viewing_id) ON DELETE CASCADE,
    unit_id VARCHAR(64) NOT NULL REFERENCES units(unit_id) ON DELETE CASCADE,
    sort_order INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (viewing_id, unit_id)
);
CREATE INDEX IF NOT EXISTS idx_viewing_units_unit_id ON viewing_units(unit_id);

CREATE TABLE IF NOT EXISTS tenancy_units (
    tenancy_id VARCHAR(64) NOT NULL REFERENCES tenancies(tenancy_id) ON DELETE CASCADE,
    unit_id VARCHAR(64) NOT NULL REFERENCES units(unit_id) ON DELETE CASCADE,
    unit_rent_amount NUMERIC(15, 2),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenancy_id, unit_id)
);
CREATE INDEX IF NOT EXISTS idx_tenancy_units_unit_id ON tenancy_units(unit_id);

CREATE TABLE IF NOT EXISTS contract_units (
    contract_id VARCHAR(64) NOT NULL REFERENCES contracts(contract_id) ON DELETE CASCADE,
    unit_id VARCHAR(64) NOT NULL REFERENCES units(unit_id) ON DELETE CASCADE,
    allocated_value NUMERIC(15, 2),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (contract_id, unit_id)
);
CREATE INDEX IF NOT EXISTS idx_contract_units_unit_id ON contract_units(unit_id);

-- Backfill existing single-unit viewings
INSERT INTO viewing_units (viewing_id, unit_id, sort_order)
SELECT viewing_id, unit_id, 1
FROM viewings
WHERE unit_id IS NOT NULL
ON CONFLICT (viewing_id, unit_id) DO NOTHING;

-- Backfill existing single-unit tenancies
INSERT INTO tenancy_units (tenancy_id, unit_id, unit_rent_amount, is_primary, sort_order)
SELECT tenancy_id, unit_id, rent_amount, TRUE, 1
FROM tenancies
WHERE unit_id IS NOT NULL
ON CONFLICT (tenancy_id, unit_id) DO NOTHING;

-- Backfill existing contracts linked via reservations
INSERT INTO contract_units (contract_id, unit_id, allocated_value, is_primary, sort_order)
SELECT c.contract_id, r.unit_id, c.contract_value, TRUE, 1
FROM contracts c
JOIN reservations r ON c.reservation_id = r.reservation_id
WHERE r.unit_id IS NOT NULL
ON CONFLICT (contract_id, unit_id) DO NOTHING;

-- Backfill existing contracts linked via tenancies
INSERT INTO contract_units (contract_id, unit_id, allocated_value, is_primary, sort_order)
SELECT c.contract_id, t.unit_id, COALESCE(c.contract_value, t.rent_amount), TRUE, 1
FROM contracts c
JOIN tenancies t ON (c.contract_number = t.contract_number OR c.ejar_contract_number = t.contract_number)
WHERE t.unit_id IS NOT NULL
ON CONFLICT (contract_id, unit_id) DO NOTHING;
"""


async def migrate_db(db_name: str):
    conn = await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=db_name,
    )
    try:
        async with conn.transaction():
            await conn.execute(DDL_SQL)
        vu = await conn.fetchval("SELECT count(*) FROM viewing_units")
        tu = await conn.fetchval("SELECT count(*) FROM tenancy_units")
        cu = await conn.fetchval("SELECT count(*) FROM contract_units")
        print(f"[{db_name}] Multi-unit migration completed (viewing_units={vu}, tenancy_units={tu}, contract_units={cu}).")
    finally:
        await conn.close()


async def main():
    for db in ("re_db", "redb"):
        await migrate_db(db)


if __name__ == "__main__":
    asyncio.run(main())
