import asyncio
import asyncpg
from app.config import settings


async def migrate():
    print(f"[migrate_docs] Connecting to database: {settings.DB_NAME}")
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
                ALTER TABLE documents
                    ADD COLUMN IF NOT EXISTS project_id VARCHAR(64) REFERENCES projects(project_id) ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS building_id VARCHAR(64) REFERENCES buildings(building_id) ON DELETE SET NULL;
                CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents(project_id);
                CREATE INDEX IF NOT EXISTS idx_documents_building_id ON documents(building_id);
                """
            )
            # Backfill building_id and project_id for existing unit-linked documents
            await conn.execute(
                """
                UPDATE documents d
                SET building_id = COALESCE(d.building_id, u.building_id),
                    project_id = COALESCE(d.project_id, u.project_id, b.project_id)
                FROM units u
                LEFT JOIN buildings b ON u.building_id = b.building_id
                WHERE d.unit_id = u.unit_id
                  AND (d.building_id IS NULL OR d.project_id IS NULL)
                """
            )
        print("[migrate_docs] Migration completed successfully.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())
