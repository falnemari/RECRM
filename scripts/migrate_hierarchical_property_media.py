"""
Migration to support hierarchical property_media across PROJECT -> BUILDING -> UNIT.
Allows media/floorplans uploaded on a Project or Building to be inherited automatically by child Units and Listings.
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
                ALTER TABLE property_media
                    ALTER COLUMN unit_id DROP NOT NULL,
                    ADD COLUMN IF NOT EXISTS building_id VARCHAR REFERENCES buildings(building_id) ON UPDATE CASCADE ON DELETE CASCADE,
                    ADD COLUMN IF NOT EXISTS project_id VARCHAR REFERENCES projects(project_id) ON UPDATE CASCADE ON DELETE CASCADE,
                    ADD COLUMN IF NOT EXISTS asset_level VARCHAR(20) NOT NULL DEFAULT 'UNIT';
            """)
            await conn.execute("""
                UPDATE property_media
                SET asset_level = CASE
                    WHEN unit_id IS NOT NULL THEN 'UNIT'
                    WHEN building_id IS NOT NULL THEN 'BUILDING'
                    WHEN project_id IS NOT NULL THEN 'PROJECT'
                    ELSE 'UNIT'
                END;
            """)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'chk_property_media_asset_level'
                    ) THEN
                        ALTER TABLE property_media
                            ADD CONSTRAINT chk_property_media_asset_level
                            CHECK (asset_level IN ('PROJECT', 'BUILDING', 'UNIT'));
                    END IF;
                END$$;
            """)
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_property_media_building_id ON property_media (building_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_property_media_project_id ON property_media (project_id);")
        print(f"[{db_name}] Migrated property_media for hierarchical Project -> Building -> Unit inheritance.")
    finally:
        await conn.close()


if __name__ == "__main__":
    target = os.getenv("DB_NAME", "re_db")
    asyncio.run(run_migration(target))
