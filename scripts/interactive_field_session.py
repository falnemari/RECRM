#!/usr/bin/env python3
"""
Interactive Scenario Runner (أداة إدارة وتوثيق السيناريوهات التفاعلية المخصصة)
=============================================================================
Allows step-by-step custom scenario execution with dynamic UI option inspection,
custom payload recording, 18-table snapshot capture, and automatic Runbook generation.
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

async def get_lead_pending_tasks(conn, lead_id):
    """Fetch pending tasks for a given lead."""
    return await conn.fetch("""
        SELECT t.task_id, t.template_id, t.title, t.status, t.owner_role,
               t.assigned_user_id, t.due_at, t.opportunity_id,
               wt.standard_title_ar, wt.standard_title_en, wt.outcome_transitions,
               wt.default_sla_minutes
        FROM tasks t
        JOIN workflow_templates wt ON t.template_id = wt.template_id
        WHERE t.lead_id = $1 AND t.status IN ('PENDING', 'IN_PROGRESS', 'OVERDUE')
        ORDER BY t.created_at ASC
    """, lead_id)

async def print_task_choices(task):
    """Display UI decision choices for the task in a structured format."""
    print(f"\n=================================================================")
    print(f"  المهمة المعلقة: [{task['task_id']}]")
    print(f"  القالب: {task['standard_title_ar']} ({task['template_id']})")
    print(f"  المكلف: {task['assigned_user_id']} | الدور: {task['owner_role']}")
    print(f"=================================================================")
    
    transitions = task['outcome_transitions']
    if isinstance(transitions, str):
        try: transitions = json.loads(transitions)
        except: transitions = {}
        
    print("\nالخيارات المتاحة في الواجهة (Available UI Outcomes):")
    for code, meta in transitions.items():
        req = meta.get('requires_fields', '—')
        nxt = meta.get('next_template_id', '— (نهاية/إغلاق)')
        print(f"  🔘 [{code}] : {meta.get('label_ar')} ({meta.get('label_en')})")
        print(f"      - القالب اللاحق : {nxt}")
        print(f"      - الحقول المطلوبة: {req}\n")

if __name__ == "__main__":
    print(f"Interactive Scenario Runner ready. Target Database: {DB_NAME}")
