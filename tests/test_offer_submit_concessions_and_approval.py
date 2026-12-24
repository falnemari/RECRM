import pytest
import asyncpg
import json
import sys, os
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))
from app.config import settings
from app.services.workflow_engine import WorkflowEngine

@pytest.mark.asyncio
async def test_offer_submit_concessions_and_approval_workflow():
    conn = await asyncpg.connect(settings.asyncpg_dsn)
    tr = conn.transaction()
    await tr.start()
    try:
        # 1. Verify workflow template outcome transitions has requires_fields: offer_concessions
        tmpl = await conn.fetchrow(
            "SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_OFFER_SUBMIT'"
        )
        assert tmpl is not None
        transitions = json.loads(tmpl["outcome_transitions"])
        assert "REQUIRES_APPROVAL" in transitions
        assert transitions["REQUIRES_APPROVAL"]["requires_fields"] == "offer_concessions"

        # 2. Setup mock data using existing org and users
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
        agent_id = await conn.fetchval(
            """
            SELECT u.user_id FROM users u 
            JOIN user_roles ur ON u.user_id = ur.user_id 
            JOIN roles r ON ur.role_id = r.role_id 
            WHERE r.role_code IN ('SALES_AGENT', 'SYS_ADMIN') AND u.status = 'ACTIVE' 
            LIMIT 1
            """
        )
        mgr_id = await conn.fetchval("SELECT manager_user_id FROM users WHERE user_id = $1", agent_id)
        if not mgr_id:
            mgr_id = await conn.fetchval(
                """
                SELECT u.user_id FROM users u 
                JOIN user_roles ur ON u.user_id = ur.user_id 
                JOIN roles r ON ur.role_id = r.role_id 
                WHERE r.role_code IN ('BRANCH_MANAGER', 'SALES_DIRECTOR') AND u.status = 'ACTIVE' 
                LIMIT 1
                """
            ) or agent_id

        cust_id = "test-cust-conc-01"
        opp_id = "test-opp-conc-01"
        unit_id = "test-unit-conc-01"
        task_id = "test-task-offer-submit-conc-01"

        await conn.execute(
            """
            INSERT INTO customers (customer_id, organization_id, customer_type, first_name, last_name, mobile, status)
            VALUES ($1, $2, 'INDIVIDUAL', 'Tariq', 'Al-Otaibi', '+966550099887', 'ACTIVE')
            ON CONFLICT (customer_id) DO NOTHING
            """,
            cust_id, org_id
        )
        pt_id = await conn.fetchval("SELECT property_type_id FROM property_types LIMIT 1")
        await conn.execute(
            """
            INSERT INTO units (unit_id, unit_number, property_type_id, asking_price, status)
            VALUES ($1, 'U-CONC-01', $2, 1000000.0, 'AVAILABLE')
            ON CONFLICT (unit_id) DO UPDATE SET asking_price = 1000000.0
            """,
            unit_id, pt_id
        )
        await conn.execute(
            """
            INSERT INTO opportunities (opportunity_id, customer_id, assigned_user_id, stage, expected_value)
            VALUES ($1, $2, $3, 'NEGOTIATION', 1000000.0)
            ON CONFLICT (opportunity_id) DO UPDATE SET expected_value = 1000000.0
            """,
            opp_id, cust_id, agent_id
        )
        await conn.execute(
            """
            INSERT INTO tasks (task_id, assigned_user_id, customer_id, opportunity_id, title, status, template_id, priority)
            VALUES ($1, $2, $3, $4, 'تقديم العرض المالي للوحدة', 'PENDING', 'TASK_OFFER_SUBMIT', 'HIGH')
            ON CONFLICT (task_id) DO UPDATE SET status = 'PENDING'
            """,
            task_id, agent_id, cust_id, opp_id
        )

        # 3. Complete task with outcome REQUIRES_APPROVAL and special concessions including structured installments
        concession_types = ["PRICE_DISCOUNT", "PAYMENT_SCHEDULE", "MAINTENANCE_MODIFICATIONS", "DEPOSIT_EXTENSION", "COMMISSION_DISCOUNT"]
        concessions_details = "طلب العميل خصم 7% مع تجزئة دفعة الإفراغ على دفعتين بشيكين مصدقين بفارق 45 يوماً"
        approval_justification = "العميل جاهز للسداد الفوري للشيك الأول والمبلغ معقول جداً لسرعة الإغلاق"
        proposed_offer = 930000.0  # 7% discount
        installments_schedule = [
            {
                "seq": 1,
                "name": "العربون المبدئي (تثبيت الحجز)",
                "type": "DEPOSIT",
                "method": "BANK_TRANSFER",
                "timing_type": "IMMEDIATE",
                "timing_desc": "فوري عند الحجز (خلال مهلة العربون)",
                "amount": 46500.0,
                "pct": 5.0
            },
            {
                "seq": 2,
                "name": "شيك مصرفي مصدق لدى مجلس الإفراغ العقاري",
                "type": "CONVEYANCE_CHECK",
                "method": "CASHIER_CHECK",
                "timing_type": "AT_CONVEYANCE",
                "timing_desc": "لدى مجلس الإفراغ العقاري (يوم الإفراغ)",
                "amount": 441750.0,
                "pct": 47.5
            },
            {
                "seq": 3,
                "name": "شيك مصرفي مصدق مؤجل بعد الإفراغ",
                "type": "DEFERRED_CHECK",
                "method": "CASHIER_CHECK",
                "timing_type": "DAYS_AFTER",
                "days_after": 45,
                "timing_desc": "مؤجل يستحق بعد مهلة قدرها (45) يوماً من تاريخ الإفراغ (إخلال جوهري حال التعثر)",
                "amount": 441750.0,
                "pct": 47.5,
                "material_breach_clause": True
            }
        ]

        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task_id,
            user_id=agent_id,
            outcome="REQUIRES_APPROVAL",
            viewing_data={
                "unit_id": unit_id,
                "offer_amount": proposed_offer,
                "concession_types": concession_types,
                "concessions_details": concessions_details,
                "approval_justification": approval_justification,
                "installments_schedule": installments_schedule,
                "deposit_extension_days": 5,
                "proposed_commission_rate": 1.5,
                "proposed_commission_amount": 13950.0
            }
        )

        assert res["status"] == "COMPLETED"
        assert res["task_id"] == task_id

        # 4. Verify Offer Record in DB
        offer = await conn.fetchrow(
            "SELECT * FROM offers WHERE opportunity_id = $1 ORDER BY submitted_at DESC LIMIT 1",
            opp_id
        )
        assert offer is not None
        assert offer["status"] == "PENDING_APPROVAL"
        assert float(offer["offer_amount"]) == proposed_offer
        assert concessions_details in (offer["concessions_details"] or "")
        assert approval_justification in (offer["approval_justification"] or "")
        assert offer["deposit_extension_days"] == 5
        assert float(offer["proposed_commission_rate"]) == 1.5
        assert offer["installments_schedule"] is not None
        saved_sched = json.loads(offer["installments_schedule"]) if isinstance(offer["installments_schedule"], str) else offer["installments_schedule"]
        assert len(saved_sched) == 3
        assert saved_sched[1]["method"] == "CASHIER_CHECK"
        assert saved_sched[2]["days_after"] == 45

        # 5. Verify Manager Approval Task was spawned
        mgr_task = await conn.fetchrow(
            "SELECT * FROM tasks WHERE parent_task_id = $1 AND template_id = 'TASK_OFFER_MANAGER_APPROVAL'",
            task_id
        )
        assert mgr_task is not None
        assert mgr_task["priority"] == "URGENT"

        # 6. Verify Archived Document in documents table has concessions & installments in metadata
        doc = await conn.fetchrow(
            "SELECT * FROM documents WHERE opportunity_id = $1 ORDER BY created_at DESC LIMIT 1",
            opp_id
        )
        assert doc is not None
        assert "عرض_سعر_رسمي_للوحدة" in doc["file_name"]
        doc_meta = json.loads(doc["metadata"]) if isinstance(doc["metadata"], str) else dict(doc["metadata"])
        assert doc_meta.get("requires_manager_approval") is True
        assert "PAYMENT_SCHEDULE" in str(doc_meta.get("concession_types"))
        assert "تجزئة دفعة الإفراغ" in str(doc_meta.get("concessions_details"))
        assert "العميل جاهز للسداد الفوري" in str(doc_meta.get("approval_justification"))
        assert doc_meta.get("installments_schedule") is not None

        # 7. Verify Document HTML rendering contains structured installments table
        from app.services.document_templates import render_document_html
        doc_dict = dict(doc)
        doc_dict["metadata"] = doc_meta
        html_rendered = render_document_html(doc_dict)
        assert "خطاب عرض شراء مالي مشروط بتسهيلات استثنائية" in html_rendered
        assert "قيد اعتماد مدير المبيعات" in html_rendered
        assert "جدول وآلية السداد الاستثنائية" in html_rendered
        assert "الاشتراطات المساحية والتنظيمية للموقع" in html_rendered
        assert "ملحق الشروط والتسهيلات الاستثنائية المرفوعة للاعتماد الإداري" in html_rendered
        assert "تفنيد جدول السداد والدفعات الاستثنائي المعتمد بالعرض" in html_rendered
        assert "شيك مصرفي مصدق لدى مجلس الإفراغ العقاري" in html_rendered
        assert "شيك مصرفي مصدق مؤجل بعد الإفراغ" in html_rendered
        assert "اعتماد مدير المبيعات التنفيذي" in html_rendered

        # 8. Verify End-to-End: Contract Draft inherits installments & Record Signature generates deterministic payments!
        # Manager Approves
        await WorkflowEngine.record_offer_decision(
            conn=conn,
            offer_id=offer["offer_id"],
            decision="APPROVED",
            user_id=mgr_id
        )

        # Create Reservation
        res_id = "test-res-conc-01"
        await conn.execute(
            """
            INSERT INTO reservations (reservation_id, opportunity_id, unit_id, customer_id, reservation_number, deposit_amount, status)
            VALUES ($1, $2, $3, $4, 'RES-CONC-01', 46500.0, 'CONFIRMED')
            """,
            res_id, opp_id, unit_id, cust_id
        )

        # Initiate Contract Draft
        draft_res = await WorkflowEngine.initiate_contract_draft(
            conn=conn,
            reservation_id=res_id,
            contract_type="SALE",
            contract_value=proposed_offer,
            user_id=agent_id
        )
        c_id = draft_res["contract_id"]
        c_row = await conn.fetchrow("SELECT * FROM contracts WHERE contract_id = $1", c_id)
        assert c_row["installments_schedule"] is not None

        # Record Signature
        sig_res = await WorkflowEngine.advance_contract_lifecycle(
            conn=conn,
            contract_id=c_id,
            action="RECORD_SIGNATURE",
            user_id=agent_id
        )
        assert sig_res["action"] == "RECORD_SIGNATURE"
        updated_c = await conn.fetchrow("SELECT status FROM contracts WHERE contract_id = $1", c_id)
        assert updated_c["status"] == "SIGNED"

        # Verify Deterministic Payments in DB strictly match installments_schedule
        payments = await conn.fetch("SELECT * FROM payments WHERE contract_id = $1 ORDER BY due_date ASC, payment_id ASC", c_id)
        assert len(payments) == 3

        # Payment 1: Earnest Deposit
        p1 = payments[0]
        assert float(p1["amount_due"]) == 46500.0
        assert float(p1["amount_paid"]) == 46500.0
        assert p1["status"] == "PAID"
        assert p1["method"] == "BANK_TRANSFER"

        # Payment 2: Conveyance Cashier Check
        p2 = payments[1]
        assert float(p2["amount_due"]) == 441750.0
        assert float(p2["amount_paid"]) == 0.0
        assert p2["status"] == "DUE"
        assert p2["method"] == "CASHIER_CHECK"
        assert "مجلس الإفراغ" in (p2["notes"] or "")

        # Payment 3: Deferred Cashier Check (45 days)
        p3 = payments[2]
        assert float(p3["amount_due"]) == 441750.0
        assert float(p3["amount_paid"]) == 0.0
        assert p3["status"] == "DUE"
        assert p3["method"] == "CASHIER_CHECK"
        assert "مؤجل" in (p3["notes"] or "")
        assert (p3["due_date"] - p2["due_date"]).days == 45

    finally:
        await tr.rollback()
        await conn.close()


@pytest.mark.asyncio
async def test_offer_followup_outcomes():
    conn = await asyncpg.connect(settings.asyncpg_dsn)
    tr = conn.transaction()
    await tr.start()
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
        user_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' LIMIT 1")
        pt_id = await conn.fetchval("SELECT property_type_id FROM property_types LIMIT 1")

        cust_id = "test-cust-fup-01"
        opp_id = "test-opp-fup-01"
        unit_id = "test-unit-fup-01"
        offer_id = "test-offer-fup-01"
        task_id = "test-task-fup-01"

        await conn.execute(
            """
            INSERT INTO customers (customer_id, organization_id, customer_type, first_name, last_name, mobile, status)
            VALUES ($1, $2, 'INDIVIDUAL', 'Fahad', 'Al-Ahmadi', '+966551122334', 'ACTIVE')
            ON CONFLICT (customer_id) DO NOTHING
            """,
            cust_id, org_id
        )
        await conn.execute(
            """
            INSERT INTO units (unit_id, unit_number, property_type_id, asking_price, status)
            VALUES ($1, 'U-FUP-01', $2, 850000.0, 'AVAILABLE')
            ON CONFLICT (unit_id) DO UPDATE SET asking_price = 850000.0
            """,
            unit_id, pt_id
        )
        await conn.execute(
            """
            INSERT INTO opportunities (opportunity_id, customer_id, assigned_user_id, stage, expected_value)
            VALUES ($1, $2, $3, 'OFFER', 800000.0)
            ON CONFLICT (opportunity_id) DO UPDATE SET stage = 'OFFER', expected_value = 800000.0
            """,
            opp_id, cust_id, user_id
        )
        await conn.execute(
            """
            INSERT INTO offers (offer_id, opportunity_id, unit_id, offer_amount, status)
            VALUES ($1, $2, $3, 800000.0, 'SUBMITTED')
            ON CONFLICT (offer_id) DO UPDATE SET status = 'SUBMITTED'
            """,
            offer_id, opp_id, unit_id
        )
        await conn.execute(
            """
            INSERT INTO tasks (task_id, assigned_user_id, customer_id, opportunity_id, title, status, template_id, priority)
            VALUES ($1, $2, $3, $4, 'العرض — متابعة رد العميل قبل انتهاء الصلاحية', 'PENDING', 'TASK_OFFER_FOLLOWUP', 'HIGH')
            ON CONFLICT (task_id) DO UPDATE SET status = 'PENDING'
            """,
            task_id, user_id, cust_id, opp_id
        )

        # 1. Test OFFER_ACCEPTED outcome
        res = await WorkflowEngine.complete_task_with_outcome(
            conn=conn,
            task_id=task_id,
            user_id=user_id,
            outcome="OFFER_ACCEPTED",
            notes="تمت موافقة المالك رسمياً على العرض وتثبيت الاتفاق"
        )
        assert res["status"] == "COMPLETED"
        assert res["business_transition"]["decision"] == "ACCEPTED"
        assert res["business_transition"]["new_stage"] == "NEGOTIATION"

        # Check DB updates: stage remains NEGOTIATION until TASK_RESERVATION_VERIFY_AVAILABILITY locks unit
        offer_row = await conn.fetchrow("SELECT status FROM offers WHERE offer_id = $1", offer_id)
        assert offer_row["status"] == "ACCEPTED"
        opp_row = await conn.fetchrow("SELECT stage FROM opportunities WHERE opportunity_id = $1", opp_id)
        assert opp_row["stage"] == "NEGOTIATION"

        # Verify next task spawned is TASK_RESERVATION_VERIFY_AVAILABILITY
        next_t = res["business_transition"]["next_task"]
        assert next_t is not None
        assert next_t["template_id"] == "TASK_RESERVATION_VERIFY_AVAILABILITY"

        # Verify activity recorded is ACT_OFFER_DECISION
        act = res["activity"]
        assert act is not None
        assert act["template_id"] == "ACT_OFFER_DECISION"
        assert act["outcome"] == "ACCEPTED"

    finally:
        await tr.rollback()
        await conn.close()

