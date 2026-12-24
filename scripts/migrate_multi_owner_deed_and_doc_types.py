import asyncio
import asyncpg
from app.config import settings
from app.services.document_templates import ensure_official_saudi_document_types


async def migrate():
    print(f"[migrate_legal_vault] Connecting to database: {settings.DB_NAME}")
    conn = await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    try:
        async with conn.transaction():
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS asset_ownerships (
                    ownership_id VARCHAR(64) PRIMARY KEY,
                    asset_level VARCHAR(20) NOT NULL CHECK (asset_level IN ('PROJECT', 'BUILDING', 'UNIT')),
                    project_id VARCHAR(64) REFERENCES projects(project_id) ON DELETE CASCADE,
                    building_id VARCHAR(64) REFERENCES buildings(building_id) ON DELETE CASCADE,
                    unit_id VARCHAR(64) REFERENCES units(unit_id) ON DELETE CASCADE,
                    customer_id VARCHAR(64) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
                    role_type VARCHAR(40) NOT NULL DEFAULT 'OWNER',
                    ownership_share_percent NUMERIC(6,2) DEFAULT 100.00,
                    representative_for_customer_id VARCHAR(64) REFERENCES customers(customer_id) ON DELETE SET NULL,
                    poa_number VARCHAR(120),
                    poa_date DATE,
                    poa_expiry_date DATE,
                    poa_scope TEXT,
                    id_document_id VARCHAR(64) REFERENCES documents(document_id) ON DELETE SET NULL,
                    poa_document_id VARCHAR(64) REFERENCES documents(document_id) ON DELETE SET NULL,
                    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
                    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
                    notes TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS idx_asset_ownerships_project ON asset_ownerships(project_id);
                CREATE INDEX IF NOT EXISTS idx_asset_ownerships_building ON asset_ownerships(building_id);
                CREATE INDEX IF NOT EXISTS idx_asset_ownerships_unit ON asset_ownerships(unit_id);

                CREATE TABLE IF NOT EXISTS asset_deeds (
                    deed_id VARCHAR(64) PRIMARY KEY,
                    asset_level VARCHAR(20) NOT NULL CHECK (asset_level IN ('PROJECT', 'BUILDING', 'UNIT')),
                    project_id VARCHAR(64) REFERENCES projects(project_id) ON DELETE CASCADE,
                    building_id VARCHAR(64) REFERENCES buildings(building_id) ON DELETE CASCADE,
                    unit_id VARCHAR(64) REFERENCES units(unit_id) ON DELETE CASCADE,
                    deed_number VARCHAR(120) NOT NULL,
                    deed_type VARCHAR(40) NOT NULL DEFAULT 'ELECTRONIC_DEED',
                    deed_date DATE,
                    issuing_authority VARCHAR(160),
                    area_sqm NUMERIC(14,2),
                    encumbrance_status VARCHAR(40) NOT NULL DEFAULT 'CLEAR',
                    mortgage_holder VARCHAR(180),
                    encumbrance_details TEXT,
                    disputes_disclosure TEXT,
                    easements_rights TEXT,
                    utilities_services_status TEXT,
                    material_facts_disclosure TEXT,
                    document_id VARCHAR(64) REFERENCES documents(document_id) ON DELETE SET NULL,
                    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
                    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS idx_asset_deeds_project ON asset_deeds(project_id);
                CREATE INDEX IF NOT EXISTS idx_asset_deeds_building ON asset_deeds(building_id);
                CREATE INDEX IF NOT EXISTS idx_asset_deeds_unit ON asset_deeds(unit_id);

                CREATE SEQUENCE IF NOT EXISTS seq_asset_ownerships_id START 1;
                CREATE SEQUENCE IF NOT EXISTS seq_asset_deeds_id START 1;
                """
            )
            await ensure_official_saudi_document_types(conn)
        print("[migrate_legal_vault] Tables and Saudi document types synced successfully.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())
