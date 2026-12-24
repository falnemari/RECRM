"""
Database migration for:
  1. Adding unit_name, description, civil_defense_license_no, civil_defense_license_expiry,
     health_license_no, and health_license_expiry to `units`.
  2. Seeding `CLINICS / MEDICAL CENTERS` ('العيادات والمراكز الطبية') into `property_types`.
  3. Seeding `MINISTRY_OF_HEALTH_LICENSE` and ensuring `CIVIL_DEFENSE_LICENSE` in `document_types`.
"""
import asyncio
import os
import sys
from pathlib import Path
import asyncpg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT / "src" / "backend"))

from app.services.document_templates import ensure_official_saudi_document_types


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
            # 1. Add descriptive & license columns to units
            await conn.execute("""
                ALTER TABLE units
                    ADD COLUMN IF NOT EXISTS unit_name VARCHAR(200),
                    ADD COLUMN IF NOT EXISTS description TEXT,
                    ADD COLUMN IF NOT EXISTS civil_defense_license_no VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS civil_defense_license_expiry DATE,
                    ADD COLUMN IF NOT EXISTS health_license_no VARCHAR(100),
                    ADD COLUMN IF NOT EXISTS health_license_expiry DATE;
            """)

            # 2. Seed Medical Clinics / Centers property type
            existing_clinic = await conn.fetchval(
                "SELECT property_type_id FROM property_types WHERE UPPER(code) IN ('CLINIC', 'CLINICS / MEDICAL CENTERS')"
            )
            if not existing_clinic:
                rows = await conn.fetch("SELECT property_type_id FROM property_types")
                nums = [
                    int(r["property_type_id"].split("-")[1])
                    for r in rows
                    if r["property_type_id"] and "-" in r["property_type_id"] and r["property_type_id"].split("-")[1].isdigit()
                ]
                next_pt_id = f"property_type-{(max(nums) + 1) if nums else 65}"
                await conn.execute(
                    """
                    INSERT INTO property_types (property_type_id, code, name_ar, name_en, category)
                    VALUES ($1, $2, $3, $4, $5)
                    """,
                    next_pt_id,
                    "CLINICS / MEDICAL CENTERS",
                    "العيادات والمراكز الطبية",
                    "Clinics & Medical Centers",
                    "COMMERCIAL",
                )
                print(f"[{db_name}] Inserted property_type: {next_pt_id} (CLINICS / MEDICAL CENTERS)")
            else:
                print(f"[{db_name}] Property type already exists: {existing_clinic}")

            # 3. Sync official Saudi document types (including MINISTRY_OF_HEALTH_LICENSE & CIVIL_DEFENSE_LICENSE)
            synced = await ensure_official_saudi_document_types(conn)
            print(f"[{db_name}] Synced {synced} official Saudi document types.")
    finally:
        await conn.close()


if __name__ == "__main__":
    target = os.getenv("DB_NAME", "re_db")
    asyncio.run(run_migration(target))
