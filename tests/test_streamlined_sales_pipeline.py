import pytest
import asyncpg
from datetime import datetime, timezone, timedelta
from app.services.workflow_engine import WorkflowEngine

@pytest.mark.asyncio
async def test_streamlined_sales_pipeline_end_to_end():
    conn = await asyncpg.connect("postgresql://postgres:fAlnemari%401392@localhost:5432/redb")
    
    try:
        # 1. Verify templates exist in workflow_templates
        templates = await conn.fetch("""
            SELECT template_id, standard_title_ar, next_template_id, outcome_transitions
            FROM workflow_templates
            WHERE template_id IN ('TASK_SALES_LEAD_CONTACT_QUALIFY', 'TASK_LEAD_FOLLOWUP_QUALIFY', 'TASK_MATCH_PROPERTIES')
        """)
        found_ids = {t["template_id"] for t in templates}
        assert "TASK_SALES_LEAD_CONTACT_QUALIFY" in found_ids
        assert "TASK_LEAD_FOLLOWUP_QUALIFY" in found_ids
        assert "TASK_MATCH_PROPERTIES" in found_ids

        import json
        tmpl_map = {t["template_id"]: (json.loads(t["outcome_transitions"]) if isinstance(t["outcome_transitions"], str) else t["outcome_transitions"]) for t in templates}
        assert list(tmpl_map["TASK_SALES_LEAD_CONTACT_QUALIFY"].keys()) == [
            "CONTACTED_QUALIFIED", "CALLBACK_REQUESTED", "UNREACHABLE", "NOT_INTERESTED", "INVALID_CONTACT"
        ]
        assert list(tmpl_map["TASK_LEAD_FOLLOWUP_QUALIFY"].keys()) == [
            "CONTACTED_QUALIFIED", "CALLBACK_REQUESTED", "UNREACHABLE", "NOT_INTERESTED"
        ]

        # 2. Verify next_template resolution for TASK_LEAD_ASSIGN with outcome SALES
        next_tmpl = await WorkflowEngine.resolve_next_task_template(conn, "TASK_LEAD_ASSIGN", "SALES")
        assert next_tmpl == "TASK_SALES_LEAD_CONTACT_QUALIFY"

        # 3. Create a test lead
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"
        agent_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1") or "user-51"

        lead_id = "test-lead-streamlined-" + str(int(datetime.now().timestamp()))
        await conn.execute("""
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, $3, 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id, org_id, cust_id)

        # 4. Spawn TASK_SALES_LEAD_CONTACT_QUALIFY
        contact_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=cust_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        assert contact_task is not None
        assert contact_task["template_id"] == "TASK_SALES_LEAD_CONTACT_QUALIFY"

        # 5. Complete with CONTACTED_QUALIFIED (testing alias and normalization)
        complete_res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=contact_task["task_id"],
            user_id=agent_id,
            outcome="CONTACTED & QUALIFIED",
            notes="عميل مؤهل ومهتم بشراء فيلا شمال الرياض",
            qualification_data={
                "inquiry_type": "BUY",
                "priority": "URGENT",
                "bedrooms_min": 5,
                "area_min_sqm": 450,
                "budget_min": 2500000,
                "budget_max": 3500000
            }
        )
        assert complete_res["status"] == "COMPLETED"
        assert complete_res["business_transition"]["status"] == "QUALIFIED"

        # Verify lead status, first_contact_at, and qualification fields update
        lead_row = await conn.fetchrow("""
            SELECT status, priority, first_contact_at, budget_min, budget_max, bedrooms_min, area_min_sqm 
            FROM leads WHERE lead_id = $1
        """, lead_id)
        assert lead_row["status"] == "QUALIFIED"
        assert lead_row["priority"] == "URGENT"
        assert lead_row["bedrooms_min"] == 5
        assert float(lead_row["area_min_sqm"]) == 450.0
        assert lead_row["first_contact_at"] is not None
        assert float(lead_row["budget_min"]) == 2500000.0

        # Verify next task is TASK_MATCH_PROPERTIES
        next_task = complete_res["business_transition"]["matching_task"]
        assert next_task is not None
        assert next_task["template_id"] == "TASK_MATCH_PROPERTIES"

        # 6. Complete TASK_MATCH_PROPERTIES
        unit_id = await conn.fetchval("SELECT unit_id FROM units WHERE status = 'AVAILABLE' LIMIT 1") or "unit-1"
        match_res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=next_task["task_id"],
            user_id=agent_id,
            outcome="MATCHED",
            notes="تم ترشيح الوحدات المطابقة",
            viewing_data={"unit_ids": [unit_id]}
        )
        assert match_res["status"] == "COMPLETED"
        assert match_res["viewing_task"] is not None
        assert match_res["viewing_task"]["template_id"] == "TASK_VIEWING_SCHEDULE"

        # Cleanup
        await conn.execute("DELETE FROM communications WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM opportunity_units WHERE opportunity_id = $1", complete_res["business_transition"]["opportunity_id"])
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM opportunities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_streamlined_unreachable_retry_and_terminal():
    conn = await asyncpg.connect("postgresql://postgres:fAlnemari%401392@localhost:5432/redb")
    
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"
        agent_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1") or "user-51"

        lead_id = "test-lead-unreachable-" + str(int(datetime.now().timestamp()))
        await conn.execute("""
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, $3, 'BUY', 'ASSIGNED', 'HIGH', NOW(), NOW())
        """, lead_id, org_id, cust_id)

        # 1. Attempt 1 on TASK_SALES_LEAD_CONTACT_QUALIFY: UNREACHABLE
        task1, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )
        res1 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task1["task_id"],
            user_id=agent_id,
            outcome="UNREACHABLE",
            notes="لم يرد العميل - المحاولة الأولى"
        )
        # Should record first_contact_at and spawn follow-up 1
        lead_after_1 = await conn.fetchrow("SELECT first_contact_at FROM leads WHERE lead_id = $1", lead_id)
        assert lead_after_1["first_contact_at"] is not None
        task2 = res1["business_transition"]["followup_task"]
        assert task2["template_id"] == "TASK_LEAD_FOLLOWUP_QUALIFY"
        assert task2["retry_count"] == 1

        # 2. Attempt 2 on TASK_LEAD_FOLLOWUP_QUALIFY: UNREACHABLE
        res2 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task2["task_id"],
            user_id=agent_id,
            outcome="UNREACHABLE",
            notes="لم يرد العميل - المحاولة الثانية"
        )
        task3 = res2["business_transition"]["followup_task"]
        assert task3["template_id"] == "TASK_LEAD_FOLLOWUP_QUALIFY"
        assert task3["retry_count"] == 2

        # 3. Attempt 3 on TASK_LEAD_FOLLOWUP_QUALIFY: UNREACHABLE (ceiling reached!)
        res3 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task3["task_id"],
            user_id=agent_id,
            outcome="UNREACHABLE",
            notes="لم يرد العميل - المحاولة الثالثة والأخيرة"
        )
        assert res3["business_transition"]["max_retries_exceeded"] is True
        assert res3["business_transition"]["new_status"] == "UNREACHABLE"

        # Verify lead status is terminal UNREACHABLE
        lead_after_3 = await conn.fetchval("SELECT status FROM leads WHERE lead_id = $1", lead_id)
        assert lead_after_3 == "UNREACHABLE"

        # Cleanup
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_reservation_deposit_uses_agreed_discounted_offer_price():
    """
    Rule: Reservation deposit must be calculated based on the agreed discounted offer price (e.g. 1,300,000 SAR -> 65,000 SAR)
    and NEVER the original asking/listing price (e.g. 1,350,000 SAR -> 67,500 SAR).
    """
    conn = await asyncpg.connect("postgresql://postgres:fAlnemari%401392@localhost:5432/redb")
    try:
        tr = conn.transaction()
        await tr.start()

        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
        cust_id = "test-cust-dep-discount"
        lead_id = "test-lead-dep-discount"
        opp_id = "test-opp-dep-discount"
        unit_id = "test-unit-dep-discount"
        agent_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1") or "user-51"

        await conn.execute("""
            INSERT INTO customers (customer_id, organization_id, customer_type, first_name, last_name, mobile, status, created_at, updated_at)
            VALUES ($1, $2, 'INDIVIDUAL', 'Test', 'Buyer', '+966551122334', 'ACTIVE', NOW(), NOW())
        """, cust_id, org_id)

        await conn.execute("""
            INSERT INTO units (unit_id, unit_number, property_type_id, asking_price, status, created_at, updated_at)
            VALUES ($1, 'Unit-Dep-Test', 'property_type-8', 1350000.0, 'AVAILABLE', NOW(), NOW())
        """, unit_id)

        await conn.execute("""
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, $3, 'BUY', 'QUALIFIED', 'HIGH', NOW(), NOW())
        """, lead_id, org_id, cust_id)

        await conn.execute("""
            INSERT INTO opportunities (opportunity_id, lead_id, customer_id, assigned_user_id, stage, expected_value, created_at, updated_at)
            VALUES ($1, $2, $3, $4, 'NEGOTIATION', 1300000.0, NOW(), NOW())
        """, opp_id, lead_id, cust_id, agent_id)

        # Record accepted discounted offer: 1,300,000 SAR
        await conn.execute("""
            INSERT INTO offers (offer_id, opportunity_id, unit_id, offer_amount, status, submitted_at, valid_until)
            VALUES ('offer-dep-test', $1, $2, 1300000.0, 'ACCEPTED', NOW(), NOW() + INTERVAL '7 days')
        """, opp_id, unit_id)

        # Call create_unit_reservation without explicit deposit_amount
        res = await WorkflowEngine.create_unit_reservation(
            conn=conn,
            opportunity_id=opp_id,
            unit_id=unit_id,
            customer_id=cust_id,
            deposit_amount=None,
            expiry_hours=48,
            user_id=agent_id
        )

        assert res is not None
        # Assert deposit is exactly 5% of 1,300,000 (= 65,000.0) NOT 5% of 1,350,000 (= 67,500.0)
        assert float(res["deposit_amount"]) == 65000.0, f"Expected 65,000 SAR (5% of 1.3M) but got {res['deposit_amount']}"

        # Check in DB
        db_dep = await conn.fetchval("SELECT deposit_amount FROM reservations WHERE reservation_id = $1", res["reservation_id"])
        assert float(db_dep) == 65000.0

        await tr.rollback()
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_unreachable_and_callback_datetime_resolution():
    """Verify UNREACHABLE custom vs default 3h SLA and CALLBACK_REQUESTED scheduled_at."""
    from app.config import settings
    conn = await asyncpg.connect(settings.asyncpg_dsn)
    tr = conn.transaction()
    await tr.start()
    try:
        now_dt = datetime.now(timezone.utc)
        cust_id = await conn.fetchval("SELECT customer_id FROM customers LIMIT 1") or "customer-1"
        agent_id = "user-27"

        # 1. Test UNREACHABLE without custom callback_at -> should default to ~3 hours
        lead_id1 = "test-lead-unreach-def"
        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id1, cust_id)

        task1, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id1,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )

        res1 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task1["task_id"],
            user_id=agent_id,
            outcome="UNREACHABLE"
        )
        assert res1["status"] == "COMPLETED"
        next_t1 = res1["business_transition"]["followup_task"]
        t1_due = next_t1["due_at"]
        diff_hours1 = (t1_due - now_dt).total_seconds() / 3600.0
        assert 2.9 <= diff_hours1 <= 3.1, f"Expected ~3 hours SLA, got {diff_hours1} hours"

        # 2. Test UNREACHABLE WITH custom callback_at -> should adopt custom datetime
        lead_id2 = "test-lead-unreach-custom"
        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id2, cust_id)

        task2, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id2,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )

        custom_time = now_dt + timedelta(hours=18)
        res2 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task2["task_id"],
            user_id=agent_id,
            outcome="UNREACHABLE",
            viewing_data={"callback_at": custom_time.isoformat()}
        )
        next_t2 = res2["business_transition"]["followup_task"]
        t2_due = next_t2["due_at"]
        diff_hours2 = (t2_due - now_dt).total_seconds() / 3600.0
        assert 17.9 <= diff_hours2 <= 18.1, f"Expected custom ~18 hours, got {diff_hours2} hours"

        # 3. Test CALLBACK_REQUESTED -> should adopt custom datetime and populate activities.scheduled_at
        lead_id3 = "test-lead-callback-req"
        await conn.execute("""
            INSERT INTO leads (lead_id, customer_id, organization_id, inquiry_type, status, priority, created_at, updated_at)
            VALUES ($1, $2, 'organization-1', 'BUY', 'NEW', 'HIGH', NOW(), NOW())
        """, lead_id3, cust_id)

        task3, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id3,
            customer_id=cust_id,
            assigned_user_id=agent_id
        )

        req_time = now_dt + timedelta(days=1, hours=2)
        res3 = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task3["task_id"],
            user_id=agent_id,
            outcome="CALLBACK_REQUESTED",
            viewing_data={"callback_at": req_time.isoformat()}
        )
        next_t3 = res3["business_transition"]["followup_task"]
        assert next_t3["priority"] == "HIGH"
        diff_hours3 = (next_t3["due_at"] - now_dt).total_seconds() / 3600.0
        assert 25.9 <= diff_hours3 <= 26.1

        # Verify activity scheduled_at
        act3 = res3.get("activity")
        assert act3 is not None
        act_row = await conn.fetchrow("SELECT scheduled_at FROM activities WHERE activity_id = $1", act3["activity_id"])
        assert act_row["scheduled_at"] is not None
        diff_act_hours = (act_row["scheduled_at"] - now_dt).total_seconds() / 3600.0
        assert 25.9 <= diff_act_hours <= 26.1

        await tr.rollback()
    finally:
        await conn.close()
