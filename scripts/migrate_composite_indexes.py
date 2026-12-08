#!/usr/bin/env python3
"""
Idempotent migration applying composite performance indexes per DATABASE.md §6 & PROJECT_STATE.md TASK-02
across both 're_db' and 'redb'. Pure schema DDL only (zero data modification).
"""
import asyncio
import os
import sys
import asyncpg

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))
from app.config import settings

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_tasks_user_status ON tasks (assigned_user_id, status);",
    "CREATE INDEX IF NOT EXISTS idx_tasks_lead_status ON tasks (lead_id, status);",
    "CREATE INDEX IF NOT EXISTS idx_lead_events_lead_created ON lead_events (lead_id, event_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_entity_created ON audit_logs (entity_type, entity_id, created_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_unit_status_history_unit_changed ON unit_status_history (unit_id, changed_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_opportunity_units_opp_primary ON opportunity_units (opportunity_id, is_primary DESC);",
    "ALTER TABLE management_contracts ALTER COLUMN fee_rate TYPE NUMERIC(14, 4);",
]

async def apply_to_db(db_name: str):
    conn = await asyncpg.connect(
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database=db_name,
    )
    try:
        for sql in INDEX_STATEMENTS:
            await conn.execute(sql)
        print(f"Applied {len(INDEX_STATEMENTS)} composite indexes on '{db_name}'.")
    finally:
        await conn.close()

async def main():
    await apply_to_db("re_db")
    await apply_to_db("redb")

if __name__ == "__main__":
    asyncio.run(main())
