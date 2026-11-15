import asyncio
import asyncpg

DATABASES = ["re_db", "redb"]
PASSWORD = "fAlnemari@1392"

async def migrate_indices():
    for db in DATABASES:
        print(f"Connecting to {db}...")
        conn = await asyncpg.connect(host="localhost", port=5432, user="postgres", password=PASSWORD, database=db)
        try:
            await conn.execute("""
                DROP INDEX IF EXISTS idx_prevent_duplicate_open_task;
                CREATE UNIQUE INDEX idx_prevent_duplicate_open_task 
                ON tasks (
                    COALESCE(lead_id, ''), 
                    COALESCE(opportunity_id, ''), 
                    COALESCE(customer_id, ''), 
                    template_id
                )
                WHERE status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
                  AND (lead_id IS NOT NULL OR opportunity_id IS NOT NULL OR customer_id IS NOT NULL);

                DROP INDEX IF EXISTS idx_prevent_duplicate_operational_task;
                CREATE UNIQUE INDEX idx_prevent_duplicate_operational_task
                ON tasks (
                    title,
                    template_id
                )
                WHERE status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
                  AND lead_id IS NULL AND opportunity_id IS NULL AND customer_id IS NULL;
            """)
            print(f"Successfully migrated indices in {db}")
        finally:
            await conn.close()

if __name__ == "__main__":
    asyncio.run(migrate_indices())
