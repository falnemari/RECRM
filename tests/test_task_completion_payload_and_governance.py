"""
Automated Test for Immutable Task Completion Payload & Outcome Governance
========================================================================
Validates that:
1. Every task completed stores its full payload in `tasks.completion_payload` (JSONB).
2. Outcome-specific data (e.g., callback_at for CALLBACK_REQUESTED, budget/priority for QUALIFIED) is preserved.
3. Unset/irrelevant fields are NOT included in completion_payload.
"""

import unittest
import os
import sys
import json
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))

import asyncpg
from app.config import settings
from app.services.workflow_engine import WorkflowEngine


class TestTaskCompletionPayload(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.conn = await asyncpg.connect(settings.asyncpg_dsn)
        self.org_id = await self.conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        self.cust_id = await self.conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"
        self.agent_id = await self.conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1") or "user-51"

    async def asyncTearDown(self):
        await self.conn.close()

    async def test_completion_payload_callback_requested(self):
        lead_id = f"test-lead-cb-{int(datetime.now().timestamp() * 1000)}"
        await self.conn.execute("""
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, $3, 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id, self.org_id, self.cust_id)

        task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=self.conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=self.cust_id,
            assigned_user_id=self.agent_id
        )
        task_id = task["task_id"]

        cb_time = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
        payload = {
            "outcome": "CALLBACK_REQUESTED",
            "notes": "طلب العميل معاودة الاتصال بعد الظهر لمناسبة وقته.",
            "callback_at": cb_time
        }

        res = await WorkflowEngine.complete_task_with_outcome(
            conn=self.conn,
            task_id=task_id,
            user_id=self.agent_id,
            outcome="CALLBACK_REQUESTED",
            notes=payload["notes"],
            viewing_data={"callback_at": cb_time},
            completion_payload=payload
        )
        self.assertEqual(res["status"], "COMPLETED")

        row = await self.conn.fetchrow("SELECT completion_payload, status FROM tasks WHERE task_id = $1", task_id)
        self.assertEqual(row["status"], "COMPLETED")
        self.assertIsNotNone(row["completion_payload"])
        cp = row["completion_payload"]
        if isinstance(cp, str):
            cp = json.loads(cp)
        self.assertEqual(cp["outcome"], "CALLBACK_REQUESTED")
        self.assertEqual(cp["callback_at"], cb_time)
        self.assertEqual(cp["notes"], payload["notes"])
        # Ensure unrelated contract fields are NOT in payload
        self.assertNotIn("contract_type", cp)
        self.assertNotIn("payment_frequency", cp)

    async def test_completion_payload_qualification_fields(self):
        lead_id = f"test-lead-qual-{int(datetime.now().timestamp() * 1000)}"
        await self.conn.execute("""
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, $3, 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id, self.org_id, self.cust_id)

        task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=self.conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=self.cust_id,
            assigned_user_id=self.agent_id
        )
        task_id = task["task_id"]

        valid_prop_type = await self.conn.fetchval("SELECT property_type_id FROM property_types LIMIT 1")
        valid_city = await self.conn.fetchval("SELECT city_id FROM cities LIMIT 1")

        payload = {
            "outcome": "CONTACTED_QUALIFIED",
            "notes": "تم استكمال معايير التأهيل الميداني للعميل.",
            "priority": "HIGH",
            "budget_min": 1200000.0,
            "budget_max": 2000000.0,
            "inquiry_type": "BUY",
            "preferred_property_type_id": valid_prop_type,
            "preferred_city_id": valid_city
        }

        res = await WorkflowEngine.complete_task_with_outcome(
            conn=self.conn,
            task_id=task_id,
            user_id=self.agent_id,
            outcome="CONTACTED_QUALIFIED",
            notes=payload["notes"],
            qualification_data=payload,
            completion_payload=payload
        )
        self.assertEqual(res["status"], "COMPLETED")

        row = await self.conn.fetchrow("SELECT completion_payload, status FROM tasks WHERE task_id = $1", task_id)
        self.assertEqual(row["status"], "COMPLETED")
        cp = row["completion_payload"]
        if isinstance(cp, str):
            cp = json.loads(cp)
        self.assertEqual(cp["outcome"], "CONTACTED_QUALIFIED")
        self.assertEqual(cp["priority"], "HIGH")
        self.assertEqual(float(cp["budget_min"]), 1200000.0)
        self.assertEqual(float(cp["budget_max"]), 2000000.0)
        self.assertNotIn("contract_type", cp)
        self.assertNotIn("payment_frequency", cp)
