"""
Idempotent PostgreSQL schema migration & live record enrichment for:
1. Cleaning legacy 'New' / 'Customer' placeholders on COMPANY customers (e.g. customer-1850).
2. 3-Tier Asset Ownership & Marketing Hierarchy (Project Developer vs Building Owner vs Unit Owner).
3. Architectural Floor Breakdown (basements_count, has_ground_floor, upper_floors_count, has_annex, floor_label).
4. Standalone Units & Standalone Buildings in a City & District without requiring a Project or Building.
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))

import asyncpg
from app.config import settings


DDL_STATEMENTS = [
    # 1. Projects: add district_name
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS district_name VARCHAR(150);",

    # 2. Buildings: optional project_id + city/district + owner/developer + architectural floor breakdown
    "ALTER TABLE buildings ALTER COLUMN project_id DROP NOT NULL;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS city_id VARCHAR(50) REFERENCES cities(city_id);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS district_name VARCHAR(150);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS owner_customer_id VARCHAR(50) REFERENCES customers(customer_id);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS developer_customer_id VARCHAR(50) REFERENCES customers(customer_id);",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS basements_count SMALLINT DEFAULT 0;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS has_ground_floor BOOLEAN DEFAULT TRUE;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS upper_floors_count SMALLINT;",
    "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS has_annex BOOLEAN DEFAULT FALSE;",

    # 3. Units: direct city_id, district_name, developer_customer_id, and floor_label
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS city_id VARCHAR(50) REFERENCES cities(city_id);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS district_name VARCHAR(150);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS developer_customer_id VARCHAR(50) REFERENCES customers(customer_id);",
    "ALTER TABLE units ADD COLUMN IF NOT EXISTS floor_label VARCHAR(80);",
]


async def run_migration(dsn: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        db_name = await conn.fetchval("SELECT current_database()")
        print(f"[migrate] Connected to database: {db_name}")

        async with conn.transaction():
            for sql in DDL_STATEMENTS:
                await conn.execute(sql)

            # 1. Clean legacy 'New Customer' placeholder on COMPANY records
            cleaned = await conn.execute(
                """
                UPDATE customers
                SET first_name = NULL,
                    last_name = NULL,
                    updated_at = NOW()
                WHERE customer_type = 'COMPANY'
                  AND LOWER(TRIM(COALESCE(first_name, ''))) = 'new'
                  AND LOWER(TRIM(COALESCE(last_name, ''))) = 'customer'
                """
            )
            print(f"[migrate] Cleaned COMPANY placeholder rows: {cleaned}")

            # 2. Enrich user's active test records if present (project-346 & building-199 / TOWER_MK_346_01)
            await conn.execute(
                """
                UPDATE projects
                SET district_name = COALESCE(district_name, 'حي البيعة')
                WHERE project_id = 'project-346'
                """
            )
            await conn.execute(
                """
                UPDATE buildings b
                SET city_id = COALESCE(b.city_id, p.city_id, 'city-10'),
                    district_name = COALESCE(b.district_name, p.district_name, 'حي البيعة'),
                    owner_customer_id = COALESCE(b.owner_customer_id, p.developer_customer_id, 'customer-1850'),
                    developer_customer_id = COALESCE(b.developer_customer_id, p.developer_customer_id, 'customer-1850'),
                    basements_count = 1,
                    has_ground_floor = TRUE,
                    upper_floors_count = 2,
                    has_annex = TRUE,
                    floors_count = 5
                FROM projects p
                WHERE b.building_id = 'building-199' AND b.project_id = p.project_id
                """
            )

            # 3. Backfill inherited city_id / developer_customer_id / owner_customer_id where missing
            await conn.execute(
                """
                UPDATE buildings b
                SET city_id = COALESCE(b.city_id, p.city_id),
                    district_name = COALESCE(b.district_name, p.district_name),
                    developer_customer_id = COALESCE(b.developer_customer_id, p.developer_customer_id),
                    owner_customer_id = COALESCE(b.owner_customer_id, p.developer_customer_id)
                FROM projects p
                WHERE b.project_id = p.project_id
                  AND (b.city_id IS NULL OR b.developer_customer_id IS NULL OR b.owner_customer_id IS NULL)
                """
            )
            await conn.execute(
                """
                UPDATE units u
                SET city_id = COALESCE(u.city_id, b.city_id, p.city_id),
                    district_name = COALESCE(u.district_name, b.district_name, p.district_name)
                FROM buildings b
                LEFT JOIN projects p ON COALESCE(b.project_id) = p.project_id
                WHERE u.building_id = b.building_id
                  AND u.city_id IS NULL
                """
            )
            await conn.execute(
                """
                UPDATE units u
                SET city_id = COALESCE(u.city_id, p.city_id),
                    district_name = COALESCE(u.district_name, p.district_name)
                FROM projects p
                WHERE u.project_id = p.project_id
                  AND u.city_id IS NULL
                """
            )

        c1850 = await conn.fetchrow(
            "SELECT customer_id, customer_type, first_name, last_name, company_name FROM customers WHERE customer_id = 'customer-1850'"
        )
        p346 = await conn.fetchrow(
            "SELECT project_id, name_ar, developer_customer_id, city_id, district_name FROM projects WHERE project_id = 'project-346'"
        )
        b199 = await conn.fetchrow(
            "SELECT building_id, building_code, name, project_id, city_id, district_name, owner_customer_id, developer_customer_id, floors_count, basements_count, has_ground_floor, upper_floors_count, has_annex FROM buildings WHERE building_id = 'building-199'"
        )
        print("[migrate] customer-1850:", dict(c1850) if c1850 else None)
        print("[migrate] project-346:", dict(p346) if p346 else None)
        print("[migrate] building-199:", dict(b199) if b199 else None)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migration(settings.asyncpg_dsn))
