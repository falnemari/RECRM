import pytest
import asyncpg
from datetime import datetime, timezone, timedelta
from app.services.workflow_engine import WorkflowEngine

DB_URL = f"postgresql://postgres:fAlnemari%401392@localhost:5432/re_db"

@pytest.mark.asyncio
async def test_viewing_schedule_rescheduled_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        # Create a test lead & opportunity
        lead_id = "test-lead-resched-1"
        opp_id = "test-opp-resched-1"
        task_id = "test-task-viewing-sched-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_SCHEDULE', 'المعاينة — جدولة الزيارة الميدانية', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        # Complete with outcome RESCHEDULED
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="RESCHEDULED",
            notes="تعذر التنسيق اليوم مع المالك"
        )

        assert res["status"] == "COMPLETED"
        assert res["outcome"] == "RESCHEDULED"
        assert res.get("next_task") is not None
        assert res["next_task"]["template_id"] == "TASK_VIEWING_RESCHEDULE"
        assert res["next_task"]["parent_task_id"] == task_id

        # Verify no scheduled viewing was erroneously inserted
        viewing = await conn.fetchrow("SELECT * FROM viewings WHERE lead_id = $1 AND status = 'SCHEDULED'", lead_id)
        assert viewing is None

        # Verify activity
        act = await conn.fetchrow("SELECT * FROM activities WHERE task_id = $1", task_id)
        assert act is not None
        assert act["outcome"] == "RESCHEDULED"

    finally:
        await tr.rollback()
        await conn.close()

@pytest.mark.asyncio
async def test_viewing_schedule_cancelled_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        lead_id = "test-lead-cancel-1"
        opp_id = "test-opp-cancel-1"
        task_id = "test-task-viewing-cancel-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_SCHEDULE', 'المعاينة — جدولة الزيارة الميدانية', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        # Complete with outcome CANCELLED
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="CANCELLED",
            notes="العميل ألغى المعاينة"
        )

        assert res["status"] == "COMPLETED"
        assert res["outcome"] == "CANCELLED"
        assert res.get("next_task") is None

        # Verify no open tasks spawned
        open_tasks = await conn.fetch("SELECT * FROM tasks WHERE lead_id = $1 AND status != 'COMPLETED'", lead_id)
        assert len(open_tasks) == 0

    finally:
        await tr.rollback()
        await conn.close()

@pytest.mark.asyncio
async def test_viewing_report_needs_another_unit_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        lead_id = "test-lead-vr-needs-1"
        opp_id = "test-opp-vr-needs-1"
        task_id = "test-task-vr-needs-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_REPORT', 'المعاينة — رفع تقرير وتقييم الزيارة', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        res = await WorkflowEngine.complete_property_viewing_report(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="NEEDS_ANOTHER_UNIT",
            feedback_notes="العقار لم يناسب العميل ويرغب بوحدة بديلة"
        )

        assert res["outcome"] == "NEEDS_ANOTHER_UNIT"
        t_status = await conn.fetchval("SELECT status FROM tasks WHERE task_id = $1", task_id)
        assert t_status == "COMPLETED"
        assert res.get("next_action") is not None
        spawned = res["next_action"].get("task")
        assert spawned is not None
        assert spawned["template_id"] == "TASK_MATCH_PROPERTIES"
        assert spawned["parent_task_id"] == task_id

    finally:
        await tr.rollback()
        await conn.close()

@pytest.mark.asyncio
async def test_viewing_report_requests_another_viewing_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        lead_id = "test-lead-vr-sec-1"
        opp_id = "test-opp-vr-sec-1"
        task_id = "test-task-vr-sec-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_REPORT', 'المعاينة — رفع تقرير وتقييم الزيارة', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        res = await WorkflowEngine.complete_property_viewing_report(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="REQUESTS_ANOTHER_VIEWING",
            feedback_notes="طلب زيارة ثانية بصحبة العائلة"
        )

        assert res["outcome"] == "REQUESTS_ANOTHER_VIEWING"
        t_status = await conn.fetchval("SELECT status FROM tasks WHERE task_id = $1", task_id)
        assert t_status == "COMPLETED"
        assert res.get("next_action") is not None
        spawned = res["next_action"].get("task")
        assert spawned is not None
        assert spawned["template_id"] == "TASK_VIEWING_RESCHEDULE"
        assert spawned["parent_task_id"] == task_id

    finally:
        await tr.rollback()
        await conn.close()

@pytest.mark.asyncio
async def test_viewing_report_no_show_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        lead_id = "test-lead-vr-noshow-1"
        opp_id = "test-opp-vr-noshow-1"
        task_id = "test-task-vr-noshow-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_REPORT', 'المعاينة — رفع تقرير وتقييم الزيارة', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        res = await WorkflowEngine.complete_property_viewing_report(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="NO_SHOW",
            feedback_notes="العميل لم يحضر"
        )

        assert res["outcome"] == "NO_SHOW"
        t_status = await conn.fetchval("SELECT status FROM tasks WHERE task_id = $1", task_id)
        assert t_status == "COMPLETED"
        assert res.get("next_action") is not None
        spawned = res["next_action"].get("task")
        assert spawned is not None
        assert spawned["template_id"] == "TASK_VIEWING_RESCHEDULE"

    finally:
        await tr.rollback()
        await conn.close()

@pytest.mark.asyncio
async def test_viewing_report_cancelled_outcome():
    conn = await asyncpg.connect(DB_URL)
    tr = conn.transaction()
    await tr.start()
    try:
        lead_id = "test-lead-vr-cancel-1"
        opp_id = "test-opp-vr-cancel-1"
        task_id = "test-task-vr-cancel-1"
        user_id = "user-27"
        cust_id = "customer-1798"

        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'QUALIFIED', $3, NOW(), NOW())
        """, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, assigned_user_id, created_at, updated_at)
            VALUES ($1, $2, $3, 'VIEWING', $4, NOW(), NOW())
        """, opp_id, lead_id, cust_id, user_id)

        await conn.execute("""
            INSERT INTO tasks (task_id, template_id, title, status, lead_id, opportunity_id, customer_id, assigned_user_id, created_at)
            VALUES ($1, 'TASK_VIEWING_REPORT', 'المعاينة — رفع تقرير وتقييم الزيارة', 'PENDING', $2, $3, $4, $5, NOW())
        """, task_id, lead_id, opp_id, cust_id, user_id)

        res = await WorkflowEngine.complete_property_viewing_report(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="CANCELLED",
            feedback_notes="تم إلغاء الزيارة"
        )

        assert res["outcome"] == "CANCELLED"
        t_status = await conn.fetchval("SELECT status FROM tasks WHERE task_id = $1", task_id)
        assert t_status == "COMPLETED"
        assert res.get("next_action") is None

    finally:
        await tr.rollback()
        await conn.close()
