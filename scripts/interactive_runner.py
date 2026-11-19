#!/usr/bin/env python3
"""
Interactive Scenario Runner (المشغل التفاعلي للسيناريوهات الميدانية المخصصة)
=============================================================================
Manages live interactive field sessions on 'redb' (protecting 're_db').
Records step-by-step UI choices, form payloads, and differential 18-table snapshots.
"""

import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Setup paths
backend_dir = Path(__file__).resolve().parent.parent / "src" / "backend"
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.workflow_engine import WorkflowEngine
from scripts.field_test_orchestrator import take_entity_snapshot

DB_NAME = os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "redb"))
DB_URI = f"postgresql://postgres:fAlnemari%401392@localhost:5432/{DB_NAME}"
SESSION_FILE = "/tmp/interactive_session.json"

async def init_interactive_lead(customer_id="customer-1798", branch_id="branch-4", manager_id="user-5"):
    conn = await asyncpg.connect(DB_URI)
    try:
        lead_seq = await conn.fetchval("SELECT nextval('seq_leads_id')")
        lead_id = f"lead-{lead_seq}"
        
        async with conn.transaction():
            # Create Lead in NEW state
            await conn.execute("""
                INSERT INTO leads (
                    lead_id, organization_id, customer_id, branch_id, inquiry_type,
                    status, priority, budget_min, budget_max, area_min_sqm, bedrooms_min,
                    lead_source_id, assigned_user_id, preferred_city_id, preferred_property_type_id,
                    created_at, updated_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, 'BUY',
                    'NEW', 'HIGH', 1500000.00, 2200000.00, 350.00, 4,
                    'lead_source-1', $4, 'city-10', 'property_type-8',
                    NOW(), NOW()
                )
            """, lead_id, customer_id, branch_id, manager_id)

            # Spawn Initial Task: TASK_LEAD_ASSIGN
            assign_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_LEAD_ASSIGN",
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=manager_id,
                priority="HIGH"
            )

        snap1 = await take_entity_snapshot(conn, lead_id, customer_id)
        
        session_data = {
            "lead_id": lead_id,
            "customer_id": customer_id,
            "branch_id": branch_id,
            "manager_id": manager_id,
            "unit_id": "test-s2-unit-A",
            "opportunity_id": None,
            "steps": [
                {
                    "step_no": 1,
                    "title": "التقاط وتوثيق الطلب وتوليد مهمة التوجيه الإداري",
                    "task_id": assign_task["task_id"],
                    "template_id": "TASK_LEAD_INTAKE",
                    "chosen_outcome": None,
                    "action_desc": "التقاط طلب شراء فيلا سكنية برياض بميزانية (1.5M - 2.2M ر.س) وإسناد مهمة التوجيه لمدير الفرع",
                    "snapshot": snap1
                }
            ]
        }
        
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"SESSION_INITIALIZED: lead_id={lead_id}, task_id={assign_task['task_id']}")
        return session_data, assign_task
    finally:
        await conn.close()

async def get_current_task_info(task_id):
    conn = await asyncpg.connect(DB_URI)
    try:
        row = await conn.fetchrow("""
            SELECT t.task_id, t.lead_id, t.opportunity_id, t.template_id, t.title,
                   t.assigned_user_id, t.status, wt.standard_title_ar, wt.standard_title_en,
                   wt.owner_role, wt.default_sla_minutes, wt.outcome_transitions
            FROM tasks t
            JOIN workflow_templates wt ON t.template_id = wt.template_id
            WHERE t.task_id = $1
        """, task_id)
        return dict(row) if row else None
    finally:
        await conn.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "init":
        asyncio.run(init_interactive_lead())
