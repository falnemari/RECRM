import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src', 'backend'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.services.workflow_engine import WorkflowEngine
from scripts.field_test_orchestrator import take_entity_snapshot, DB_URI

async def execute_s3_step_by_step():
    conn = await asyncpg.connect(DB_URI)
    
    print("=== LAUNCHING FIELD TEST SCENARIO S3: CONDITIONAL CANCELLATION AFTER DEPOSIT & UNIT RELEASE ===")
    
    customer_id = "customer-1798" # Fahad AboYazeed
    unit_id = "test-s3-unit-cancellation"
    manager_id = "user-5" # Nawaaf Alzahrani (Branch Sales Manager)
    agent_id = "user-27" # Shahad Alnemari (Assigned Sales Agent)
    finance_id = "user-19" # Finance & Accountant
    owner_id = "test-st2-owner-7bb87bca"
    
    # 0. Ensure Unit exists and is pristine AVAILABLE
    await conn.execute("""
        INSERT INTO units (
            unit_id, unit_number, property_type_id, status, asking_price,
            bedrooms, bathrooms, area_sqm, owner_customer_id, listing_purpose
        ) VALUES (
            $1, 'U-S3-CANCEL-01', 'property_type-8', 'AVAILABLE', 1500000.00, 4, 4, 340.00, $2, 'SALE'
        ) ON CONFLICT (unit_id) DO UPDATE SET 
            status = 'AVAILABLE',
            asking_price = EXCLUDED.asking_price,
            owner_customer_id = EXCLUDED.owner_customer_id;
    """, unit_id, owner_id)

    timeline_steps = []
    
    # Generate Lead ID
    lead_seq = await conn.fetchval("SELECT nextval('seq_leads_id')")
    lead_id = f"lead-{lead_seq}"
    
    print(f"Step 0: Initializing Lead ID: {lead_id} for Customer {customer_id}")
    
    # --- STEP 1: Intake & Assign Lead ---
    print("\n--- STEP 1: Intake & Assign Lead ---")
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO leads (
                lead_id, organization_id, customer_id, branch_id,
                inquiry_type, status, priority, budget_min, budget_max,
                area_min_sqm, bedrooms_min, lead_source_id,
                preferred_city_id, preferred_property_type_id, created_at, updated_at
            ) VALUES (
                $1, 'organization-1', $2, 'branch-4',
                'BUY', 'NEW', 'HIGH', 1300000.00, 1600000.00,
                300.00, 4, 'lead_source-3',
                'city-10', 'property_type-8', NOW(), NOW()
            )
        """, lead_id, customer_id)
        
        assign_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_LEAD_ASSIGN",
            lead_id=lead_id,
            customer_id=customer_id,
            assigned_user_id=manager_id,
            priority="HIGH",
            custom_due_at=datetime.now(timezone.utc) + timedelta(minutes=15)
        )
        
    snap1 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 1,
        "title": "الطلب — إنشاء وتوجيه الطلب لمدير الفرع",
        "task_id": assign_task['task_id'],
        "template_id": "TASK_LEAD_ASSIGN",
        "chosen_outcome": None,
        "action_desc": "إنشاء طلب شراء مخصص لاختبار مسار الإلغاء المشروط وفك حجز الوحدة",
        "snapshot": snap1
    })
    print(f"Step 1 Complete. Task: {assign_task['task_id']}")
    
    # --- STEP 2: Manager Assigns Sales Agent ---
    print("\n--- STEP 2: Manager Assigns Sales Agent (Outcome: SALES) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE leads
            SET status = 'ROUTED', assigned_user_id = $1, updated_at = NOW()
            WHERE lead_id = $2
        """, agent_id, lead_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, assign_task['task_id'])
        
        act_id_1 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                'activity_type-1', 'TASK_LEAD_ASSIGN',
                'توجيه طلب الشراء وتعيين وسيط مبيعات معتمد',
                'تم توجيه المعاملة للوسيطة شهد النمري للبدء في التواصل والتأهيل',
                'COMPLETED', 'SALES', NOW(), NOW()
            )
        """, act_id_1, manager_id, customer_id, lead_id, assign_task['task_id'])
        
        contact_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH",
            custom_due_at=datetime.now(timezone.utc) + timedelta(minutes=30)
        )
        
    snap2 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 2,
        "title": "الطلب — اعتماد تعيين وسيط البيع",
        "task_id": assign_task['task_id'],
        "template_id": "TASK_LEAD_ASSIGN",
        "chosen_outcome": "SALES",
        "action_desc": "إتمام التعيين وتوليد مهمة الاتصال الأولي والتأهيل للوسيطة شهد النمري بمهلة SLA قدرها 30 دقيقة",
        "snapshot": snap2
    })
    print(f"Step 2 Complete. Spawned Contact Task: {contact_task['task_id']}")
    
    # --- STEP 3: First Contact & Qualification ---
    print("\n--- STEP 3: First Contact & Qualification (Outcome: CONTACTED_QUALIFIED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE leads
            SET status = 'QUALIFIED', first_contact_at = NOW(), updated_at = NOW()
            WHERE lead_id = $1
        """, lead_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, contact_task['task_id'])
        
        act_id_2 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                'activity_type-1', 'TASK_SALES_LEAD_CONTACT_QUALIFY',
                'الاتصال الأولي وتأهيل العميل للشراء',
                'تم الاتصال والتأكد من ملاءمة الميزانية وجدية الشراء',
                'COMPLETED', 'CONTACTED_QUALIFIED', NOW(), NOW()
            )
        """, act_id_2, agent_id, customer_id, lead_id, contact_task['task_id'])
        
        opp_seq = await conn.fetchval("SELECT nextval('seq_opportunities_id')")
        opp_id = f"opportunity-{opp_seq}"
        await conn.execute("""
            INSERT INTO opportunities (
                opportunity_id, lead_id, customer_id, assigned_user_id,
                stage, expected_value, expected_close_date, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4,
                'QUALIFIED', 1500000.00, CURRENT_DATE + 30, NOW(), NOW()
            )
        """, opp_id, lead_id, customer_id, agent_id)
        
        match_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MATCH_PROPERTIES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap3 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 3,
        "title": "طلب الشراء — الاتصال والتأهيل وترقية الصفقة",
        "task_id": contact_task['task_id'],
        "template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",
        "chosen_outcome": "CONTACTED_QUALIFIED",
        "action_desc": "تأهيل العميل وترقية الطلب لصفقة مبيعات نشطة وتوليد مهمة مطابقة العقارات",
        "snapshot": snap3
    })
    print(f"Step 3 Complete. Created Opportunity: {opp_id}, Next Task: {match_task['task_id']}")
    
    # --- STEP 4: Property Matching ---
    print("\n--- STEP 4: Match Property (Outcome: MATCHED) ---")
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO opportunity_units (
                opportunity_id, unit_id, is_primary, offered_price
            ) VALUES (
                $1, $2, true, 1500000.00
            ) ON CONFLICT (opportunity_id, unit_id) DO UPDATE SET is_primary = true
        """, opp_id, unit_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, match_task['task_id'])
        
        view_sched_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_VIEWING_SCHEDULE",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap4 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 4,
        "title": "الفرصة — مطابقة وترشيح الوحدة العقارية",
        "task_id": match_task['task_id'],
        "template_id": "TASK_MATCH_PROPERTIES",
        "chosen_outcome": "MATCHED",
        "action_desc": f"ترشيح الفيلا السكنية {unit_id} بمبلغ 1,500,000 ريال وتوليد مهمة جدولة المعاينة",
        "snapshot": snap4
    })
    print(f"Step 4 Complete. Spawned Viewing Schedule Task: {view_sched_task['task_id']}")
    
    # --- STEP 5: Schedule Field Viewing ---
    print("\n--- STEP 5: Schedule Field Viewing (Outcome: SCHEDULED) ---")
    view_time = datetime.now(timezone.utc) + timedelta(hours=3)
    view_end = view_time + timedelta(hours=1)
    view_due = view_time + timedelta(hours=4)
    async with conn.transaction():
        view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
        await conn.execute("""
            INSERT INTO viewings (
                viewing_id, opportunity_id, lead_id, unit_id, customer_id,
                agent_user_id, scheduled_start, scheduled_end, status, notes, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                $6, $7, $8, 'SCHEDULED', 'معاينة ميدانية للفيلا حي النرجس', NOW(), NOW()
            )
        """, view_id, opp_id, lead_id, unit_id, customer_id, agent_id, view_time, view_end)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_sched_task['task_id'])
        
        view_report_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_VIEWING_REPORT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            custom_due_at=view_due,
            priority="HIGH"
        )
        
    snap5 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 5,
        "title": "المعاينة — جدولة الزيارة الميدانية",
        "task_id": view_sched_task['task_id'],
        "template_id": "TASK_VIEWING_SCHEDULE",
        "chosen_outcome": "SCHEDULED",
        "action_desc": f"جدولة موعد معاينة ميدانية ({view_id}) وتوليد مهمة تقرير الزيارة",
        "snapshot": snap5
    })
    print(f"Step 5 Complete. Spawned Viewing Report Task: {view_report_task['task_id']}")
    
    # --- STEP 6: Submit Viewing Report (INTERESTED) ---
    print("\n--- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---")
    offer_amount = 1500000.00
    earnest_amount = 50000.00
    async with conn.transaction():
        await conn.execute("""
            UPDATE viewings
            SET status = 'COMPLETED', outcome = 'INTERESTED',
                notes = 'المشتري أبدى إعجابه الكامل بالعقار وجاهزيته لسداد العربون', updated_at = NOW()
            WHERE viewing_id = $1
        """, view_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_report_task['task_id'])
        
        off_seq = await conn.fetchval("SELECT nextval('seq_offers_id')")
        offer_id = f"offer-{off_seq}"
        await conn.execute("""
            INSERT INTO offers (
                offer_id, opportunity_id, unit_id, offer_amount,
                submitted_at, valid_until, status
            ) VALUES (
                $1, $2, $3, $4,
                NOW(), CURRENT_DATE + 3, 'DRAFT'
            )
        """, offer_id, opp_id, unit_id, offer_amount)
        
        offer_submit_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_OFFER_SUBMIT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap6 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 6,
        "title": "المعاينة — رفع التقرير وتجهيز العرض المالي (INTERESTED)",
        "task_id": view_report_task['task_id'],
        "template_id": "TASK_VIEWING_REPORT",
        "chosen_outcome": "INTERESTED",
        "action_desc": f"إبداء الاهتمام وتجهيز مسودة العرض المالي ({offer_id}) بسعر 1,500,000 ريال",
        "snapshot": snap6
    })
    print(f"Step 6 Complete. Created Offer: {offer_id}. Next Task: {offer_submit_task['task_id']}")
    
    # --- STEP 7: Submit Offer to Owner (SUBMITTED) ---
    print("\n--- STEP 7: Submit Offer to Owner (Outcome: SUBMITTED) ---")
    async with conn.transaction():
        await conn.execute("UPDATE offers SET status = 'SUBMITTED' WHERE offer_id = $1", offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, offer_submit_task['task_id'])
        
        doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
        doc_id = f"document-{doc_seq}"
        doc_name = f"عرض_سعر_رسمي_{offer_id}.pdf"
        file_hash = f"hash-offer-s3-{doc_id}"
        storage_uri = f"/vault/offers/{doc_name}"
        await conn.execute("""
            INSERT INTO documents (
                document_id, organization_id, customer_id, lead_id, opportunity_id,
                unit_id, document_type_id, file_name, file_hash, storage_uri,
                version_no, issued_at, status, notes, metadata, created_at
            ) VALUES (
                $1, 'organization-1', $2, $3, $4,
                $5, 'document_type-16', $6, $7, $8,
                1, CURRENT_DATE, 'ACTIVE', 'عرض سعر رسمي للوحدة S3',
                $9::jsonb, NOW()
            )
        """, doc_id, customer_id, lead_id, opp_id, unit_id, doc_name, file_hash, storage_uri, json.dumps({
            "offer_id": offer_id,
            "offer_amount": offer_amount,
            "earnest_money": earnest_amount
        }))
        
        offer_followup_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_OFFER_FOLLOWUP",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH",
            custom_due_at=datetime.now(timezone.utc) + timedelta(hours=24)
        )
        
    snap7 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 7,
        "title": "العرض — تقديم العرض المالي للمالك (SUBMITTED)",
        "task_id": offer_submit_task['task_id'],
        "template_id": "TASK_OFFER_SUBMIT",
        "chosen_outcome": "SUBMITTED",
        "action_desc": f"إرسال العرض المالي وتوليد مهمة متابعة رد المالك ({offer_followup_task['task_id']})",
        "snapshot": snap7
    })
    print(f"Step 7 Complete. Issued Doc: {doc_id}. Next Task: {offer_followup_task['task_id']}")
    
    # --- STEP 8: Owner Accepts Offer (OFFER_ACCEPTED) ---
    print("\n--- STEP 8: Owner Accepts Offer (Outcome: OFFER_ACCEPTED) ---")
    async with conn.transaction():
        await conn.execute("UPDATE offers SET status = 'ACCEPTED' WHERE offer_id = $1", offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, offer_followup_task['task_id'])
        
        await conn.execute("UPDATE opportunities SET stage = 'RESERVATION', updated_at = NOW() WHERE opportunity_id = $1", opp_id)
        
        verify_avail_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RESERVATION_VERIFY_AVAILABILITY",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap8 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 8,
        "title": "العرض — قبول المالك للعرض (OFFER_ACCEPTED)",
        "task_id": offer_followup_task['task_id'],
        "template_id": "TASK_OFFER_FOLLOWUP",
        "chosen_outcome": "OFFER_ACCEPTED",
        "action_desc": "قبول المالك بالسعر المطلوب وترقية الصفقة لمرحلة الحجز والعربون",
        "snapshot": snap8
    })
    print(f"Step 8 Complete. Spawned Verify Avail Task: {verify_avail_task['task_id']}")
    
    # --- STEP 9: Verify Availability & Lock Reservation ---
    print("\n--- STEP 9: Verify Availability & Lock Reservation (Outcome: AVAILABLE) ---")
    expires_48h = datetime.now(timezone.utc) + timedelta(hours=48)
    async with conn.transaction():
        await conn.execute("UPDATE units SET status = 'RESERVED', updated_at = NOW() WHERE unit_id = $1", unit_id)
        
        ush_seq = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'AVAILABLE', 'RESERVED',
                $3, 'قفل الوحدة لحجز العميل فهد أبو يزيد وسداد العربون', NOW()
            )
        """, f"ush-{ush_seq}", unit_id, agent_id)
        
        res_seq = await conn.fetchval("SELECT nextval('seq_reservations_id')")
        res_id = f"res-{res_seq}"
        res_no = f"RES-{res_seq:06d}"
        await conn.execute("""
            INSERT INTO reservations (
                reservation_id, reservation_number, customer_id,
                opportunity_id, unit_id, deposit_amount, status, reserved_at, expires_at
            ) VALUES (
                $1, $2, $3,
                $4, $5, $6, 'ACTIVE', NOW(), $7
            )
        """, res_id, res_no, customer_id, opp_id, unit_id, earnest_amount, expires_48h)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, verify_avail_task['task_id'])
        
        deposit_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RESERVATION_DEPOSIT_FOLLOWUP",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            custom_due_at=expires_48h,
            priority="HIGH"
        )
        
    snap9 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 9,
        "title": "الحجز — التحقق من التوفر وقفل الوحدة (AVAILABLE)",
        "task_id": verify_avail_task['task_id'],
        "template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
        "chosen_outcome": "AVAILABLE",
        "action_desc": f"التحقق من جاهزية الوحدة وقفلها وتوليد سجل الحجز ({res_id}) بمهلة 48 ساعة لسداد العربون",
        "snapshot": snap9
    })
    print(f"Step 9 Complete. Created Reservation: {res_id}. Next Task: {deposit_task['task_id']}")
    
    # --- STEP 10: Deposit Verification & Receipt Issued ---
    print("\n--- STEP 10: Deposit Verification (Outcome: DEPOSIT_VERIFIED) ---")
    receipt_no = f"RV-2026-{res_seq:04d}"
    async with conn.transaction():
        await conn.execute("""
            UPDATE reservations
            SET status = 'CONFIRMED', deposit_paid_at = NOW(),
                payment_method = 'BANK_TRANSFER', payment_ref = 'SNB-TRX-S3-EARNEST',
                receipt_number = $1
            WHERE reservation_id = $2
        """, receipt_no, res_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, deposit_task['task_id'])
        
        contract_draft_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_CONTRACT_DRAFT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap10 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 10,
        "title": "الحجز — تأكيد سداد العربون وإصدار سند القبض (DEPOSIT_VERIFIED)",
        "task_id": deposit_task['task_id'],
        "template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
        "chosen_outcome": "DEPOSIT_VERIFIED",
        "action_desc": f"تأكيد استلام عربون 50,000 ريال وتثبيت الحجز بسند قبض {receipt_no} وتوليد مهمة صياغة العقد",
        "snapshot": snap10
    })
    print(f"Step 10 Complete. Confirmed Res with Receipt: {receipt_no}. Next Task: {contract_draft_task['task_id']}")
    
    # --- STEP 11: Draft Sales Contract ---
    print("\n--- STEP 11: Draft Sales Contract (Outcome: SUBMITTED) ---")
    con_seq = await conn.fetchval("SELECT nextval('seq_contracts_id')")
    con_id = f"con-{con_seq}"
    con_no = f"CON-{con_seq:06d}"
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO contracts (
                contract_id, contract_number, reservation_id,
                lead_id, opportunity_id, contract_type, contract_value,
                start_date, status
            ) VALUES (
                $1, $2, $3,
                $4, $5, 'SALE', $6,
                CURRENT_DATE, 'DRAFT'
            )
        """, con_id, con_no, res_id, lead_id, opp_id, offer_amount)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, contract_draft_task['task_id'])
        
    snap11 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 11,
        "title": "العقد — إعداد مسودة عقد البيع الرسمي",
        "task_id": contract_draft_task['task_id'],
        "template_id": "TASK_CONTRACT_DRAFT",
        "chosen_outcome": "SUBMITTED",
        "action_desc": f"إعداد مسودة العقد ({con_no}) بمبلغ 1,500,000 ريال وقبل التوقيع النهائي",
        "snapshot": snap11
    })
    print(f"Step 11 Complete. Draft Contract Created: {con_id}")
    
    # --- STEP 12: Client Requests Cancellation (ACT_DEAL_CANCELLATION_INITIATED) ---
    print("\n--- STEP 12: Client Requests Cancellation -> Spawning Settlement & Release Tasks ---")
    async with conn.transaction():
        # Log Cancellation Initiated Activity
        act_id_c1 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                'activity_type-3', 'ACT_DEAL_CANCELLATION_INITIATED',
                'طلب إلغاء الصفقة بعد سداد العربون وقبل توقيع العقد',
                'تقدم العميل بطلب اعتذار وإلغاء لظروف مالية شخصية طارئة وعدم الرغبة في إتمام الشراء',
                'COMPLETED', 'CANCEL_REQUESTED', NOW(), NOW()
            )
        """, act_id_c1, agent_id, customer_id, lead_id, opp_id)
        
        # Spawn TASK_DEAL_FINANCIAL_SETTLEMENT for Finance
        fin_settle_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_DEAL_FINANCIAL_SETTLEMENT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=finance_id,
            priority="HIGH"
        )
        
        # Spawn TASK_DEAL_INVENTORY_RELEASE for Operations/Agent
        inv_release_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_DEAL_INVENTORY_RELEASE",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap12 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 12,
        "title": "الإلغاء — طلب إلغاء الصفقة وتفريع مهام التسوية وفك الحجز",
        "task_id": fin_settle_task['task_id'],
        "template_id": "ACT_DEAL_CANCELLATION_INITIATED",
        "chosen_outcome": "CANCEL_REQUESTED",
        "action_desc": "بدء إجراءات الإلغاء وتفريع مهمة التسوية المالية ومهمة فك حجز الوحدة",
        "snapshot": snap12
    })
    print(f"Step 12 Complete. Spawned Settlement: {fin_settle_task['task_id']} and Release: {inv_release_task['task_id']}")
    
    # --- STEP 13: Financial Settlement Execution ---
    print("\n--- STEP 13: Financial Settlement (TASK_DEAL_FINANCIAL_SETTLEMENT) ---")
    refund_amount = 45000.00
    admin_fee = 5000.00
    async with conn.transaction():
        # Complete Financial Settlement Task
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, fin_settle_task['task_id'])
        
        # Record credit memo / financial settlement note
        act_id_fin = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-2', 'TASK_DEAL_FINANCIAL_SETTLEMENT',
                'تسوية وتصفية العربون المالي للمشتري',
                'تمت التسوية المالية واسترجاع مبلغ 45,000 ريال للعميل بعد خصم 5,000 ريال رسوم إدارية نظامية',
                'COMPLETED', 'SETTLED', NOW(), NOW()
            )
        """, act_id_fin, finance_id, customer_id, lead_id, opp_id, fin_settle_task['task_id'])
        
    snap13 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 13,
        "title": "المالية — تسوية وتصفية العربون واسترداد المستحقات",
        "task_id": fin_settle_task['task_id'],
        "template_id": "TASK_DEAL_FINANCIAL_SETTLEMENT",
        "chosen_outcome": "SETTLED",
        "action_desc": f"إجراء التسوية المالية واسترداد {refund_amount:,.2f} ريال وإغلاق المطالبة المالية",
        "snapshot": snap13
    })
    print(f"Step 13 Complete. Financial Settlement Finished.")
    
    # --- STEP 14: Inventory Release Execution ---
    print("\n--- STEP 14: Inventory Release (TASK_DEAL_INVENTORY_RELEASE) ---")
    async with conn.transaction():
        # Release Unit back to AVAILABLE
        await conn.execute("UPDATE units SET status = 'AVAILABLE', updated_at = NOW() WHERE unit_id = $1", unit_id)
        
        # Log unit status history
        ush_seq2 = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'RESERVED', 'AVAILABLE',
                $3, 'فك حجز الوحدة وإعادتها للمخزون المتاح بعد إلغاء الصفقة وتسوية العربون', NOW()
            )
        """, f"ush-{ush_seq2}", unit_id, agent_id)
        
        # Complete Inventory Release Task
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, inv_release_task['task_id'])
        
    snap14 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 14,
        "title": "المخزون — فك حجز الوحدة وإعادتها للمخزون المتاح (AVAILABLE)",
        "task_id": inv_release_task['task_id'],
        "template_id": "TASK_DEAL_INVENTORY_RELEASE",
        "chosen_outcome": "RELEASED",
        "action_desc": f"فك قفل الوحدة ({unit_id}) وإعادتها فوراً للمخزون المتاح للبيع وتسجيل الحركة في السجل التاريخي",
        "snapshot": snap14
    })
    print(f"Step 14 Complete. Unit Released Back to AVAILABLE.")
    
    # --- STEP 15: Cancellation Finalization (CLOSED_LOST) ---
    print("\n--- STEP 15: Finalize Cancellation & Update Records (CLOSED_LOST) ---")
    async with conn.transaction():
        # Update Reservation to CANCELLED
        await conn.execute("""
            UPDATE reservations
            SET status = 'CANCELLED'
            WHERE reservation_id = $1
        """, res_id)
        
        # Update Contract to CANCELLED
        await conn.execute("""
            UPDATE contracts
            SET status = 'CANCELLED'
            WHERE contract_id = $1
        """, con_id)
        
        # Update Opportunity to CLOSED_LOST with loss_reason-2 (FINANCE)
        await conn.execute("""
            UPDATE opportunities
            SET stage = 'CLOSED_LOST', loss_reason_id = 'loss_reason-2', updated_at = NOW()
            WHERE opportunity_id = $1
        """, opp_id)
        
        # Update Lead to DISQUALIFIED
        await conn.execute("""
            UPDATE leads
            SET status = 'DISQUALIFIED', updated_at = NOW()
            WHERE lead_id = $1
        """, lead_id)
        
        # Final Activity
        act_id_c2 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                'activity_type-3', 'ACT_DEAL_CANCELLATION_FINALIZED',
                'إغلاق الصفقة وإلغاء المعاملة نهائياً (CLOSED_LOST)',
                'تم استيفاء كافة متطلبات التسوية وإلغاء الحجز والعقد وإغلاق الفرصة كصفقة خاسرة/ملغية بنجاح',
                'COMPLETED', 'CANCELLATION_FINALIZED', NOW(), NOW()
            )
        """, act_id_c2, agent_id, customer_id, lead_id, opp_id)
        
    snap15 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 15,
        "title": "الصفقة — الإلغاء النهائي وتوثيق الخسارة (CLOSED_LOST / DISQUALIFIED)",
        "task_id": inv_release_task['task_id'],
        "template_id": "ACT_DEAL_CANCELLATION_FINALIZED",
        "chosen_outcome": "CANCELLATION_FINALIZED",
        "action_desc": f"إلغاء الحجز والعقد وتوثيق الصفقة كـ CLOSED_LOST بسبب التمويل، وتحويل حالة الطلب إلى DISQUALIFIED",
        "snapshot": snap15
    })
    print(f"Step 15 Complete. Opportunity CLOSED_LOST. Scenario S3 Finished!")
    
    # Save output
    output_data = {
        "scenario_code": "LEAD-TEST-S3",
        "lead_id": lead_id,
        "customer_id": customer_id,
        "unit_id": unit_id,
        "opportunity_id": opp_id,
        "contract_id": con_id,
        "steps": timeline_steps
    }
    
    with open('/tmp/s3_run_data.json', 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2, default=str)
        
    print("\nAll 15 steps of Scenario S3 executed successfully! Data saved to /tmp/s3_run_data.json")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(execute_s3_step_by_step())
