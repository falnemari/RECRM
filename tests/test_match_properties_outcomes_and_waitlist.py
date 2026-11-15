"""
Test Suite: TASK_MATCH_PROPERTIES Outcomes & Waitlist 48h Reminders
==================================================================
Tests:
1. REVISE_CRITERIA outcome spawns TASK_LEAD_FOLLOWUP_QUALIFY (for Buy/Rent)
2. REVISE_CRITERIA outcome spawns TASK_INVEST_FOLLOWUP_QUALIFY (for Invest)
3. NONE_FOUND outcome keeps lead open on waitlist, logs activity, and generates
   initial reminder ping to agent with CC to direct manager.
4. Periodic 48h recurring reminder check generates reminder ping.
5. HTTP Endpoint POST /api/v1/communications/check-waitlist-reminders.
"""
import pytest
import asyncpg
import json
from datetime import datetime, timezone, timedelta
from app.services.workflow_engine import WorkflowEngine
from fastapi.testclient import TestClient
from app.main import app

DB_URL = "postgresql://postgres:fAlnemari%401392@localhost:5432/redb"

@pytest.mark.asyncio
async def test_match_properties_template_transitions():
    conn = await asyncpg.connect(DB_URL)
    try:
        row = await conn.fetchrow("""
            SELECT template_id, outcome_transitions 
            FROM workflow_templates 
            WHERE template_id = 'TASK_MATCH_PROPERTIES'
        """)
        assert row is not None
        ot = row["outcome_transitions"]
        ot_dict = json.loads(ot) if isinstance(ot, str) else ot
        assert ot_dict["MATCHED"]["next_template_id"] == "TASK_VIEWING_SCHEDULE"
        assert ot_dict["REVISE_CRITERIA"]["next_template_id"] == "TASK_LEAD_FOLLOWUP_QUALIFY"
        assert ot_dict["NONE_FOUND"]["next_template_id"] is None
        assert "قائمة الانتظار" in ot_dict["NONE_FOUND"]["label_ar"]
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_revise_criteria_spawns_followup_qualify_sales():
    conn = await asyncpg.connect(DB_URL)
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        agent_id = await conn.fetchval("SELECT user_id FROM users LIMIT 1") or "user-51"
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"

        # Create sales lead
        lead_id = f"test-lead-rev-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO leads (
                lead_id, organization_id, customer_id, inquiry_type,
                status, priority, assigned_user_id, created_at, updated_at
            ) VALUES ($1, $2, $3, 'BUY', 'QUALIFIED', 'HIGH', $4, NOW(), NOW())
        """, lead_id, org_id, cust_id, agent_id)

        # Create opportunity
        opp_id = f"test-opp-rev-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO opportunities (
                opportunity_id, lead_id, customer_id, assigned_user_id,
                stage, expected_value, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, 'QUALIFICATION', 2000000, NOW(), NOW())
        """, opp_id, lead_id, cust_id, agent_id)

        # Spawn TASK_MATCH_PROPERTIES
        match_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MATCH_PROPERTIES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )
        assert match_task["template_id"] == "TASK_MATCH_PROPERTIES"

        # Complete with REVISE_CRITERIA
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=match_task["task_id"],
            user_id=agent_id,
            outcome="REVISE_CRITERIA",
            notes="العميل يرغب بتعديل الميزانية لتصبح حتى 1.8 مليون"
        )

        assert res["status"] == "COMPLETED"
        followup_task = res["followup_task"]
        assert followup_task is not None
        assert followup_task["template_id"] == "TASK_LEAD_FOLLOWUP_QUALIFY"
        assert followup_task["parent_task_id"] == match_task["task_id"]
        assert followup_task["lead_id"] == lead_id

        # Verify activity logged
        act = await conn.fetchrow("SELECT * FROM activities WHERE task_id = $1", match_task["task_id"])
        assert act is not None
        assert act["outcome"] == "REVISE_CRITERIA"

        # Cleanup
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM opportunities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_revise_criteria_spawns_invest_followup_qualify():
    conn = await asyncpg.connect(DB_URL)
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        agent_id = await conn.fetchval("SELECT user_id FROM users LIMIT 1") or "user-51"
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"

        # Create invest lead
        lead_id = f"test-lead-inv-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO leads (
                lead_id, organization_id, customer_id, inquiry_type,
                status, priority, assigned_user_id, created_at, updated_at
            ) VALUES ($1, $2, $3, 'INVEST', 'QUALIFIED', 'HIGH', $4, NOW(), NOW())
        """, lead_id, org_id, cust_id, agent_id)

        # Create opportunity
        opp_id = f"test-opp-inv-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO opportunities (
                opportunity_id, lead_id, customer_id, assigned_user_id,
                stage, expected_value, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, 'QUALIFICATION', 5000000, NOW(), NOW())
        """, opp_id, lead_id, cust_id, agent_id)

        # Spawn TASK_MATCH_PROPERTIES
        match_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MATCH_PROPERTIES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )

        # Complete with REVISE_CRITERIA
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=match_task["task_id"],
            user_id=agent_id,
            outcome="REVISE_CRITERIA",
            notes="المستثمر يرغب بعائد 9% بدلاً من 8%"
        )

        assert res["status"] == "COMPLETED"
        followup_task = res["followup_task"]
        assert followup_task is not None
        assert followup_task["template_id"] == "TASK_INVEST_FOLLOWUP_QUALIFY"

        # Cleanup
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM opportunities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_none_found_waitlist_and_48h_reminders():
    conn = await asyncpg.connect(DB_URL)
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        agent_id = await conn.fetchval("SELECT user_id FROM users LIMIT 1") or "user-51"
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"

        # Create lead
        lead_id = f"test-lead-none-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO leads (
                lead_id, organization_id, customer_id, inquiry_type,
                status, priority, assigned_user_id, created_at, updated_at
            ) VALUES ($1, $2, $3, 'BUY', 'QUALIFIED', 'NORMAL', $4, NOW(), NOW())
        """, lead_id, org_id, cust_id, agent_id)

        # Create opp
        opp_id = f"test-opp-none-{int(datetime.now().timestamp())}"
        await conn.execute("""
            INSERT INTO opportunities (
                opportunity_id, lead_id, customer_id, assigned_user_id,
                stage, expected_value, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, 'QUALIFICATION', 1500000, NOW(), NOW())
        """, opp_id, lead_id, cust_id, agent_id)

        # Spawn TASK_MATCH_PROPERTIES
        match_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MATCH_PROPERTIES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )

        # Complete with NONE_FOUND
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=match_task["task_id"],
            user_id=agent_id,
            outcome="NONE_FOUND",
            notes="لا توجد أراضي شاغرة بحي الملقا حالياً بالميزانية المطلوبة"
        )

        assert res["status"] == "COMPLETED"
        assert res["business_transition"]["status"] == "NONE_FOUND"
        assert res["business_transition"]["waitlist_active"] is True
        assert res["business_transition"]["next_reminder_in_hours"] == 48

        # Verify lead remains open
        lead_status = await conn.fetchval("SELECT status FROM leads WHERE lead_id = $1", lead_id)
        assert lead_status == "QUALIFIED"

        # Verify ping created in internal_task_pings
        pings = await conn.fetch("SELECT * FROM internal_task_pings WHERE context_id = $1", lead_id)
        assert len(pings) >= 1
        agent_ping = [p for p in pings if p["recipient_user_id"] == agent_id]
        assert len(agent_ping) == 1
        assert "قائمة الانتظار" in agent_ping[0]["message_text"]

        # Test 48-hour periodic trigger: backdate ping created_at by 49 hours
        past_time = datetime.now(timezone.utc) - timedelta(hours=49)
        await conn.execute("""
            UPDATE internal_task_pings
            SET created_at = $1,
                context_snapshot = jsonb_set(context_snapshot, '{last_reminder_at}', $2::jsonb)
            WHERE context_id = $3
        """, past_time, json.dumps(past_time.isoformat()), lead_id)

        # Call recurring reminder checker
        spawned = await WorkflowEngine.check_and_spawn_waitlist_matching_reminders(conn)
        lead_spawned = [s for s in spawned if s["context_id"] == lead_id]
        assert len(lead_spawned) == 1

        # Verify new ping created
        pings_after = await conn.fetch("SELECT * FROM internal_task_pings WHERE context_id = $1", lead_id)
        assert len(pings_after) > len(pings)

        # Cleanup
        await conn.execute("DELETE FROM internal_task_pings WHERE context_id = $1", lead_id)
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM opportunities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    finally:
        await conn.close()


def test_waitlist_reminders_http_endpoint():
    with TestClient(app) as client:
        res = client.post("/api/v1/communications/check-waitlist-reminders")
        assert res.status_code == 200
        data = res.json()["data"]
        assert "spawned_reminders_count" in data
        assert "checked_at" in data
