"""
Idempotent PostgreSQL schema migration for:
1. Decision-maker Asset Specifications on `projects`, `buildings`, and `units`.
2. Hierarchical Property Management Contracts (`management_contracts` supporting PROJECT, BUILDING, UNITS, MIXED scopes)
   plus `managed_projects` and `managed_buildings` bridge tables for automatic child adoption.
3. Building-level & Project-level Maintenance Tickets (`maintenance_tickets` with nullable `unit_id` + `building_id` / `project_id`).
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))

import asyncpg
from app.config import settings


DDL_STATEMENTS = [
    # 1. Projects Specifications
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS project_code VARCHAR(60);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS project_type VARCHAR(40) DEFAULT 'MIXED_USE';",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS owner_customer_id VARCHAR(50) REFERENCES customers(customer_id);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS total_land_area_sqm NUMERIC(14, 2);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS total_built_up_area_sqm NUMERIC(14, 2);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS planned_buildings_count INTEGER;",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS planned_units_count INTEGER;",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS title_deed_number VARCHAR(80);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS wafi_license_number VARCHAR(80);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS building_permit_number VARCHAR(80);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS estimated_budget_sar NUMERIC(16, 2);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS expected_annual_yield_percent NUMERIC(6, 2);",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS facilities_amenities TEXT;",
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS description_ar TEXT;",

    # 2. Buildings Specifications
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS building_type VARCHAR(40) DEFAULT 'MIXED_USE';",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'ACTIVE';",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS land_area_sqm NUMERIC(12, 2);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS total_built_area_sqm NUMERIC(12, 2);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS leasable_area_sqm NUMERIC(12, 2);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS planned_units_count INTEGER;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS elevators_count SMALLINT DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS parking_spaces_count INTEGER DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS construction_year SMALLINT;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS electricity_meters_count INTEGER DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS water_meters_count INTEGER DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS title_deed_number VARCHAR(80);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS building_permit_number VARCHAR(80);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS asking_price_sar NUMERIC(16, 2);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS expected_annual_rent_sar NUMERIC(14, 2);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS annual_operating_expenses_sar NUMERIC(12, 2) DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS notes TEXT;",

    # 3. Units Operational & Legal Specifications
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS electricity_meter_no VARCHAR(60);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS water_meter_no VARCHAR(60);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS title_deed_number VARCHAR(80);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS furnishing_status VARCHAR(30) DEFAULT 'UNFURNISHED';",

    # 4. Hierarchical Property Management Contracts & Scope Tables
    "ALTER TABLE management_contracts ADD COLUMN IF NOT EXISTS management_scope VARCHAR(30) DEFAULT 'UNITS';",
    "ALTER TABLE management_contracts ADD COLUMN IF NOT EXISTS auto_include_future_units BOOLEAN DEFAULT TRUE;",
    "ALTER TABLE management_contracts ADD COLUMN IF NOT EXISTS billing_cycle VARCHAR(30) DEFAULT 'ANNUAL';",
    "ALTER TABLE management_contracts ADD COLUMN IF NOT EXISTS notes TEXT;",
    """
    CREATE TABLE IF NOT EXISTS managed_projects (
        management_contract_id VARCHAR(50) NOT NULL REFERENCES management_contracts(management_contract_id) ON DELETE CASCADE,
        project_id VARCHAR(50) NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
        management_start DATE,
        management_end DATE,
        auto_include_children BOOLEAN DEFAULT TRUE,
        PRIMARY KEY (management_contract_id, project_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS managed_buildings (
        management_contract_id VARCHAR(50) NOT NULL REFERENCES management_contracts(management_contract_id) ON DELETE CASCADE,
        building_id VARCHAR(50) NOT NULL REFERENCES buildings(building_id) ON DELETE CASCADE,
        management_start DATE,
        management_end DATE,
        auto_include_units BOOLEAN DEFAULT TRUE,
        PRIMARY KEY (management_contract_id, building_id)
    );
    """,

    # 5. Building & Project Level Maintenance Tickets Support
    "ALTER TABLE maintenance_tickets ALTER COLUMN unit_id DROP NOT NULL;",
    "ALTER TABLE maintenance_tickets ADD COLUMN IF NOT EXISTS building_id VARCHAR(50) REFERENCES buildings(building_id);",
    "ALTER TABLE maintenance_tickets ADD COLUMN IF NOT EXISTS project_id VARCHAR(50) REFERENCES projects(project_id);",
]


async def run_migration(dsn: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        db_name = await conn.fetchval("SELECT current_database()")
        print(f"[migrate_specs_pmc] Connected to database: {db_name}")
        async with conn.transaction():
            for sql in DDL_STATEMENTS:
                await conn.execute(sql)

            await conn.execute(
                """
                UPDATE buildings
                SET status = COALESCE(status, 'ACTIVE'),
                    building_type = COALESCE(building_type, 'MIXED_USE')
                WHERE status IS NULL OR building_type IS NULL
                """
            )
            await conn.execute(
                """
                UPDATE projects
                SET project_type = COALESCE(project_type, 'MIXED_USE')
                WHERE project_type IS NULL
                """
            )
            # Clean default city on building-200 if null? Keep its owner_customer_id intact!
            b200 = await conn.fetchrow(
                "SELECT building_id, building_code, name, owner_customer_id, developer_customer_id, floors_count, status FROM buildings WHERE building_id = 'building-200'"
            )
            print("[migrate_specs_pmc] building-200:", dict(b200) if b200 else None)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migration(settings.asyncpg_dsn))
