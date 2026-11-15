import asyncio
import asyncpg
from app.config import settings

async def migrate():
    queries = [
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS project_id character varying REFERENCES projects(project_id) ON UPDATE CASCADE ON DELETE SET NULL;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS building_id character varying REFERENCES buildings(building_id) ON UPDATE CASCADE ON DELETE SET NULL;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS floor_no smallint;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS total_floors smallint;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS bathrooms_min smallint;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS parking_spaces smallint;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS orientation character varying;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS annual_operating_expenses numeric;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS annual_vacancy_rate numeric;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS investment_notes text;"
    ]
    for db in [settings.DB_NAME, "re_db", "redb"]:
        try:
            conn = await asyncpg.connect(f"postgresql://{settings.DB_USER}:{settings.DB_PASSWORD}@{settings.DB_HOST}:{settings.DB_PORT}/{db}")
            for q in queries:
                await conn.execute(q)
            print(f"✓ Migration applied to {db}")
            await conn.close()
        except Exception as e:
            print(f"Skipping or error for {db}: {e}")

if __name__ == "__main__":
    asyncio.run(migrate())
