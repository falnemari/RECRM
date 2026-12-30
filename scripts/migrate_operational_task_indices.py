import asyncio
import os
import asyncpg
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
DATABASES = ["re_db", "redb"]
HOST = os.getenv("DB_HOST", "localhost")
PORT = int(os.getenv("DB_PORT", "5432"))
USER = os.getenv("DB_USER", "postgres")
PASSWORD = os.getenv("DB_PASSWORD", "fAlnemari@1392")


async def migrate_indices():
    for db in DATABASES:
        print(f"Connecting to {db}...")
        conn = await asyncpg.connect(host=HOST, port=PORT, user=USER, password=PASSWORD, database=db)
        try:
            await conn.execute("""
                DROP INDEX IF EXISTS idx_prevent_duplicate_open_task;
                CREATE UNIQUE INDEX idx_prevent_duplicate_open_task 
                ON tasks (
                    COALESCE(lead_id, ''), 
                    COALESCE(opportunity_id, ''), 
                    COALESCE(customer_id, ''), 
                    COALESCE(campaign_id, ''),
                    template_id
                )
                WHERE status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
                  AND (lead_id IS NOT NULL OR opportunity_id IS NOT NULL OR customer_id IS NOT NULL OR campaign_id IS NOT NULL);

                DROP INDEX IF EXISTS idx_prevent_duplicate_operational_task;
                CREATE UNIQUE INDEX idx_prevent_duplicate_operational_task
                ON tasks (
                    title,
                    template_id
                )
                WHERE status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
                  AND lead_id IS NULL AND opportunity_id IS NULL AND customer_id IS NULL AND campaign_id IS NULL;
            """)
            print(f"Successfully migrated indices in {db}")
        finally:
            await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate_indices())
