"""
Migration to support multi-target Real Estate Listings:
- UNIT (single unit)
- MULTI_UNIT (bundle/group of units via listing_units)
- BUILDING (entire building)
- PROJECT (entire real estate project)
Also adds optional campaign_id attribution and price_override on listings.
"""
import asyncio
import os
from pathlib import Path
import asyncpg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


async def run_migration(db_name: str):
    conn = await asyncpg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        database=db_name,
    )
    try:
        async with conn.transaction():
            await conn.execute("""
                ALTER TABLE listings
                    ALTER COLUMN unit_id DROP NOT NULL,
                    ADD COLUMN IF NOT EXISTS target_scope VARCHAR(20) NOT NULL DEFAULT 'UNIT',
                    ADD COLUMN IF NOT EXISTS building_id VARCHAR REFERENCES buildings(building_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS project_id VARCHAR REFERENCES projects(project_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR REFERENCES campaigns(campaign_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS price_override NUMERIC(14,2);
            """)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'chk_listings_target_scope'
                    ) THEN
                        ALTER TABLE listings
                            ADD CONSTRAINT chk_listings_target_scope
                            CHECK (target_scope IN ('UNIT', 'MULTI_UNIT', 'BUILDING', 'PROJECT'));
                    END IF;
                END$$;
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS listing_units (
                    listing_id VARCHAR NOT NULL REFERENCES listings(listing_id) ON UPDATE CASCADE ON DELETE CASCADE,
                    unit_id VARCHAR NOT NULL REFERENCES units(unit_id) ON UPDATE CASCADE ON DELETE CASCADE,
                    sort_order INT NOT NULL DEFAULT 1,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    PRIMARY KEY (listing_id, unit_id)
                );
            """)
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_listing_units_unit_id ON listing_units (unit_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_listings_building_id ON listings (building_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_listings_project_id ON listings (project_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_listings_campaign_id ON listings (campaign_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_listings_target_scope ON listings (target_scope);")

            # Idempotent backfill for existing single-unit listings
            await conn.execute("""
                INSERT INTO listing_units (listing_id, unit_id, sort_order)
                SELECT listing_id, unit_id, 1
                FROM listings
                WHERE unit_id IS NOT NULL
                ON CONFLICT (listing_id, unit_id) DO NOTHING;
            """)
            await conn.execute("""
                UPDATE listings l
                SET
                    building_id = COALESCE(l.building_id, u.building_id),
                    project_id = COALESCE(l.project_id, u.project_id, b.project_id)
                FROM units u
                LEFT JOIN buildings b ON u.building_id = b.building_id
                WHERE l.unit_id = u.unit_id
                  AND (l.building_id IS NULL OR l.project_id IS NULL);
            """)
        print(f"[{db_name}] Migrated listings & listing_units for UNIT/MULTI_UNIT/BUILDING/PROJECT + campaign attribution.")
    finally:
        await conn.close()


if __name__ == "__main__":
    target = os.getenv("DB_NAME", "re_db")
    asyncio.run(run_migration(target))
