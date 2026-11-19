import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src', 'backend'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from app.services.workflow_engine import WorkflowEngine
from scripts.field_test_orchestrator import take_entity_snapshot

DB_NAME = os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "redb"))
DB_URI = f"postgresql://postgres:fAlnemari%401392@localhost:5432/{DB_NAME}"

async def execute_s1_step_by_step():
    conn = await asyncpg.connect(DB_URI)
    try:
        print("=== LAUNCHING FIELD TEST SCENARIO S1: GOLDEN SALES PIPELINE ===")
        
        customer_id = "customer-1798"
        unit_id = "test-st2-unit-03e979c6"
        branch_id = "branch-4"
        manager_id = "user-5"
        agent_id = "user-27"
        accountant_id = "user-19"
        
        # Ensure unit is AVAILABLE before starting
        await conn.execute("UPDATE units SET status = 'AVAILABLE' WHERE unit_id = $1", unit_id)
        
        # Next sequence for lead
        lead_seq = await conn.fetchval("SELECT nextval('seq_leads_id')")
        lead_id = f"lead-{lead_seq}"
        print(f"Step 0: Initializing Lead ID: {lead_id} for Customer {customer_id}")
        
        timeline_steps = []
        
        # =========================================================================
        # STEP 1: Intake & Assign Lead (TASK_LEAD_ASSIGN)
        # =========================================================================
        print("\n--- STEP 1: Intake & Assign Lead ---")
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
                    'NEW', 'HIGH', 1200000.00, 1800000.00, 250.00, 4,
                    'lead_source-3', NULL, 'city-10', 'property_type-8',
                    NOW(), NOW()
                )
            """, lead_id, customer_id, branch_id)
            
            # Spawn TASK_LEAD_ASSIGN
            assign_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_LEAD_ASSIGN",
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=manager_id,
                priority="HIGH"
            )
            
            # Log ACT_LEAD_ROUTED (no organization_id)
            act_id_1 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5,
                    'activity_type-5', 'ACT_LEAD_ROUTED', 'الطلب — توجيه لمدير الفرع',
                    'طلب جديد وارد بدون وسيط. تم توجيهه تلقائياً إلى مدير الفرع المعني لتعيين وسيط مبيعات خلال 15 دقيقة.',
                    'COMPLETED', 'ROUTED', NOW()
                )
            """, act_id_1, customer_id, lead_id, assign_task['task_id'], manager_id)

        snap1 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 1,
            "title": "الطلب — إنشاء وتوجيه الطلب لمدير الفرع",
            "task_id": assign_task['task_id'],
            "template_id": "TASK_LEAD_ASSIGN",
            "chosen_outcome": None,
            "action_desc": "إنشاء طلب شراء جديد وتوجيهه لمدير مبيعات الفرع بمهلة 15 دقيقة",
            "snapshot": snap1
        })
        print(f"Step 1 Complete. Task: {assign_task['task_id']}")

        # =========================================================================
        # STEP 2: Manager Completes Assignment (SALES -> TASK_SALES_LEAD_CONTACT_QUALIFY)
        # =========================================================================
        print("\n--- STEP 2: Manager Assigns Sales Agent (Outcome: SALES) ---")
        async with conn.transaction():
            # Update task to COMPLETED
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, assign_task['task_id'])
            
            # Update Lead to ROUTED and assign agent
            due_30m = datetime.now(timezone.utc) + timedelta(minutes=30)
            await conn.execute("""
                UPDATE leads
                SET status = 'ROUTED', assigned_user_id = $1, first_contact_due_at = $2, updated_at = NOW()
                WHERE lead_id = $3
            """, agent_id, due_30m, lead_id)
            
            # Spawn next task: TASK_SALES_LEAD_CONTACT_QUALIFY
            contact_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_SALES_LEAD_CONTACT_QUALIFY",
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )
            
            # Log ACT_LEAD_ASSIGNED
            act_id_2 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5,
                    'activity_type-2', 'ACT_LEAD_ASSIGNED', 'الطلب — تعيين وتوجيه الوسيط',
                    'تم تعيين الطلب للوسيطة (شهد النمري). تم إسناد مهمة الاتصال الأولي واستكمال التأهيل (مهلة 30 دقيقة).',
                    'COMPLETED', 'ASSIGNED', NOW()
                )
            """, act_id_2, customer_id, lead_id, assign_task['task_id'], agent_id)

        snap2 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 2,
            "title": "الطلب — اعتماد تعيين وسيط البيع",
            "task_id": assign_task['task_id'],
            "template_id": "TASK_LEAD_ASSIGN",
            "chosen_outcome": "SALES",
            "action_desc": "تعيين الوسيطة شهد النمري وتوليد مهمة الاتصال الأولي بمهلة SLA قدرها 30 دقيقة",
            "snapshot": snap2
        })
        print(f"Step 2 Complete. Spawned Contact Task: {contact_task['task_id']}")

        # =========================================================================
        # STEP 3: Sales Agent Contacts & Qualifies (CONTACTED_QUALIFIED -> Opportunity Created)
        # =========================================================================
        print("\n--- STEP 3: First Contact & Qualification (Outcome: CONTACTED_QUALIFIED) ---")
        async with conn.transaction():
            complete_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=contact_task['task_id'],
                user_id=agent_id,
                outcome="CONTACTED_QUALIFIED",
                notes="تم التواصل مع الأستاذ فهد أبو يزيد هاتفياً واستيفاء كافة رغبات الشراء وتأكيد الجدية والقدرة التمويلية لشراء فيلا شمال الرياض.",
                qualification_data={
                    "inquiry_type": "BUY",
                    "priority": "HIGH",
                    "preferred_city_id": "city-10",
                    "preferred_property_type_id": "property_type-8",
                    "budget_min": 1400000.00,
                    "budget_max": 1800000.00,
                    "bedrooms_min": 4,
                    "area_min_sqm": 250.00
                }
            )
            matching_task = complete_res["business_transition"]["matching_task"]
            opp_id = complete_res["business_transition"]["opportunity_id"]

        snap3 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 3,
            "title": "طلب الشراء — الاتصال الأولي واستكمال التأهيل",
            "task_id": contact_task['task_id'],
            "template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",
            "chosen_outcome": "CONTACTED_QUALIFIED",
            "action_desc": "نجاح الاتصال والتأهيل وقفل مؤشر سرعة الاستجابة وترقية الطلب لصفقة بيع وتوليد مهمة مطابقة العقارات",
            "snapshot": snap3
        })
        print(f"Step 3 Complete. Created Opportunity: {opp_id}, Next Task: {matching_task['task_id']}")

        # =========================================================================
        # STEP 4: Match Property & Recommend Unit (MATCHED -> TASK_VIEWING_SCHEDULE)
        # =========================================================================
        print("\n--- STEP 4: Match Property (Outcome: MATCHED) ---")
        async with conn.transaction():
            match_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=matching_task['task_id'],
                user_id=agent_id,
                outcome="MATCHED",
                notes="تمت مطابقة وترشيح الوحدة العقارية المتميزة U-ST2-03e979c6 وإرسال العرض المبدئي للعميل ونالت إعجابه المبدئي.",
                viewing_data={"unit_ids": [unit_id]}
            )
            viewing_sched_task = match_res["viewing_task"]

        snap4 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 4,
            "title": "الفرصة — مطابقة وترشيح العقارات المناسبة",
            "task_id": matching_task['task_id'],
            "template_id": "TASK_MATCH_PROPERTIES",
            "chosen_outcome": "MATCHED",
            "action_desc": "ربط الوحدة العقارية بالصفقة وترقيتها لمرحلة المعاينة وتوليد مهمة جدولة الزيارة الميدانية",
            "snapshot": snap4
        })
        print(f"Step 4 Complete. Spawned Viewing Schedule Task: {viewing_sched_task['task_id']}")

        # =========================================================================
        # STEP 5: Schedule Field Viewing (SCHEDULED -> TASK_VIEWING_REPORT)
        # =========================================================================
        print("\n--- STEP 5: Schedule Field Viewing (Outcome: SCHEDULED) ---")
        now_dt = datetime.now(timezone.utc)
        view_start = now_dt + timedelta(days=1, hours=10)
        view_end = view_start + timedelta(hours=1)
        
        async with conn.transaction():
            # Create viewing record in viewings
            view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
            await conn.execute("""
                INSERT INTO viewings (
                    viewing_id, customer_id, lead_id, opportunity_id,
                    unit_id, agent_user_id, scheduled_start, scheduled_end, status, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    $5, $6, $7, $8, 'SCHEDULED', NOW()
                )
            """, view_id, customer_id, lead_id, opp_id, unit_id, agent_id, view_start, view_end)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, viewing_sched_task['task_id'])
            
            # Spawn TASK_VIEWING_REPORT
            report_due = view_end + timedelta(hours=2)
            view_report_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_VIEWING_REPORT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                custom_due_at=report_due,
                priority="HIGH"
            )
            
            # Log activity
            act_id_v = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, scheduled_at, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_SCHEDULED', 'المعاينة — تأكيد موعد الزيارة الميدانية',
                    'تم التنسيق مع العميل والمالك وتأكيد موعد المعاينة الميدانية للوحدة U-ST2-03e979c6.',
                    'COMPLETED', 'SCHEDULED', $7, NOW()
                )
            """, act_id_v, customer_id, lead_id, opp_id, viewing_sched_task['task_id'], agent_id, view_start)

        snap5 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 5,
            "title": "المعاينة — جدولة الزيارة الميدانية",
            "task_id": viewing_sched_task['task_id'],
            "template_id": "TASK_VIEWING_SCHEDULE",
            "chosen_outcome": "SCHEDULED",
            "action_desc": "تأكيد حجز موعد المعاينة الميدانية وإصدار بطاقة المعاينة وتوليد مهمة تقرير الزيارة",
            "snapshot": snap5
        })
        print(f"Step 5 Complete. Spawned Viewing Report Task: {view_report_task['task_id']}")

        # =========================================================================
        # STEP 6: Submit Viewing Report (INTERESTED -> TASK_OFFER_SUBMIT)
        # =========================================================================
        print("\n--- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---")
        offer_amount = 1600000.00
        earnest_amount = 80000.00 # 5%
        
        async with conn.transaction():
            # Update viewing to COMPLETED
            await conn.execute("""
                UPDATE viewings
                SET status = 'COMPLETED', outcome = 'INTERESTED', notes = 'أبدى العميل إعجابه التام بالتشطيبات والموقع ورغبته في شراء الوحدة وتقديم عرض بسعر الطرح.'
                WHERE viewing_id = $1
            """, view_id)
            
            # Update opportunity stage to NEGOTIATION and value
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'NEGOTIATION', expected_value = $1, updated_at = NOW()
                WHERE opportunity_id = $2
            """, offer_amount, opp_id)
            
            # Create offer record in offers table
            offer_seq = await conn.fetchval("SELECT nextval('seq_offers_id')")
            offer_id = f"offer-{offer_seq}"
            await conn.execute("""
                INSERT INTO offers (
                    offer_id, opportunity_id, unit_id, offer_amount,
                    submitted_at, valid_until, status, concession_types, concessions_details,
                    approval_justification
                ) VALUES (
                    $1, $2, $3, $4,
                    NOW(), NOW() + interval '7 days', 'DRAFT',
                    'NONE', 'عرض شراء بسعر الطرح المطلوب 1,600,000 ريال',
                    'العرض مطابق لسعر الطرح ولا يتطلب أي خصم سعري'
                )
            """, offer_id, opp_id, unit_id, offer_amount)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, view_report_task['task_id'])
            
            # Spawn TASK_OFFER_SUBMIT
            offer_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_OFFER_SUBMIT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )
            
            # Log activity
            act_id_vr = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_REPORT', 'المعاينة — تقييم الزيارة الميدانية',
                    'تمت الزيارة الميدانية بنجاح والعميل مهتم وجاد ويرغب بتقديم عرض شراء رسمي.',
                    'COMPLETED', 'INTERESTED', NOW()
                )
            """, act_id_vr, customer_id, lead_id, opp_id, view_report_task['task_id'], agent_id)

        snap6 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 6,
            "title": "المعاينة — رفع تقرير وتقييم الزيارة",
            "task_id": view_report_task['task_id'],
            "template_id": "TASK_VIEWING_REPORT",
            "chosen_outcome": "INTERESTED",
            "action_desc": "توثيق نجاح المعاينة وترقية الصفقة للتفاوض وإنشاء مسودة العرض وتوليد مهمة تقديم العرض المالي",
            "snapshot": snap6
        })
        print(f"Step 6 Complete. Created Offer: {offer_id}, Spawned Offer Submit Task: {offer_task['task_id']}")

        # =========================================================================
        # STEP 7: Submit Offer to Owner (SUBMITTED -> TASK_OFFER_FOLLOWUP)
        # =========================================================================
        print("\n--- STEP 7: Submit Offer to Owner (Outcome: SUBMITTED) ---")
        async with conn.transaction():
            # Update offer status to SUBMITTED
            await conn.execute("""
                UPDATE offers
                SET status = 'SUBMITTED'
                WHERE offer_id = $1
            """, offer_id)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, offer_task['task_id'])
            
            # Issue official document: Commercial Offer PDF
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_name = f"عرض_سعر_رسمي_للوحدة_U-ST2-03e979c6_{offer_id}.pdf"
            storage_uri = f"/vault/workflows/commercial_offer/{doc_name}"
            file_hash = f"hash-offer-{doc_id}"
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, 'document_type-16', $6, $7, $8,
                    1, CURRENT_DATE, 'ACTIVE', 'عرض سعر رسمي معتمد للوحدة U-ST2-03e979c6 بمبلغ 1,600,000.00 ريال',
                    $9::jsonb, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id, doc_name, file_hash, storage_uri, json.dumps({
                "offer_id": offer_id,
                "unit_number": "U-ST2-03e979c6",
                "offer_amount": offer_amount,
                "earnest_money": earnest_amount,
                "customer_name": "Fahad AboYazeed"
            }))
            
            # Spawn TASK_OFFER_FOLLOWUP
            offer_followup_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_OFFER_FOLLOWUP",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )

        snap7 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 7,
            "title": "العرض — تقديم وتوثيق العرض المالي للمالك",
            "task_id": offer_task['task_id'],
            "template_id": "TASK_OFFER_SUBMIT",
            "chosen_outcome": "SUBMITTED",
            "action_desc": "إرسال العرض المالي للمالك وتوثيق المستند الرسمي وتوليد مهمة متابعة رد المالك",
            "snapshot": snap7
        })
        print(f"Step 7 Complete. Issued Doc: {doc_id}, Spawned Offer Followup: {offer_followup_task['task_id']}")

        # =========================================================================
        # STEP 8: Owner Accepts Offer (OFFER_ACCEPTED -> TASK_RESERVATION_VERIFY_AVAILABILITY)
        # =========================================================================
        print("\n--- STEP 8: Owner Accepts Offer (Outcome: OFFER_ACCEPTED) ---")
        async with conn.transaction():
            # Update offer status to ACCEPTED
            await conn.execute("""
                UPDATE offers
                SET status = 'ACCEPTED'
                WHERE offer_id = $1
            """, offer_id)
            
            # Update opportunity stage to RESERVATION
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'RESERVATION', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, offer_followup_task['task_id'])
            
            # Spawn TASK_RESERVATION_VERIFY_AVAILABILITY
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
            "title": "العرض — متابعة رد المالك وقبول العرض",
            "task_id": offer_followup_task['task_id'],
            "template_id": "TASK_OFFER_FOLLOWUP",
            "chosen_outcome": "OFFER_ACCEPTED",
            "action_desc": "موافقة المالك على العرض وترقية الصفقة لمرحلة الحجز وتوليد مهمة التحقق من جاهزية الوحدة",
            "snapshot": snap8
        })
        print(f"Step 8 Complete. Spawned Verify Avail Task: {verify_avail_task['task_id']}")

        # =========================================================================
        # STEP 9: Verify Unit Availability & Lock Reservation (AVAILABLE -> TASK_RESERVATION_DEPOSIT_FOLLOWUP)
        # =========================================================================
        print("\n--- STEP 9: Verify Availability & Lock Reservation (Outcome: AVAILABLE) ---")
        async with conn.transaction():
            # Atomic lock unit status
            await conn.execute("""
                UPDATE units
                SET status = 'RESERVED', updated_at = NOW()
                WHERE unit_id = $1
            """, unit_id)
            
            # Log unit status history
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
            
            # Create Reservation record
            res_seq = await conn.fetchval("SELECT nextval('seq_reservations_id')")
            res_id = f"res-{res_seq}"
            res_no = f"RES-{res_seq:06d}"
            expires_48h = datetime.now(timezone.utc) + timedelta(hours=48)
            
            await conn.execute("""
                INSERT INTO reservations (
                    reservation_id, reservation_number, customer_id,
                    opportunity_id, unit_id, deposit_amount, status, reserved_at, expires_at
                ) VALUES (
                    $1, $2, $3,
                    $4, $5, $6, 'ACTIVE', NOW(), $7
                )
            """, res_id, res_no, customer_id, opp_id, unit_id, earnest_amount, expires_48h)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, verify_avail_task['task_id'])
            
            # Spawn TASK_RESERVATION_DEPOSIT_FOLLOWUP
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
            "title": "الحجز — التحقق من جاهزية وتوفر الوحدة",
            "task_id": verify_avail_task['task_id'],
            "template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
            "chosen_outcome": "AVAILABLE",
            "action_desc": "تأكيد جاهزية الوحدة وقفلها بالمخزون (RESERVED) وإنشاء الحجز الرسمي وتوليد مهمة سداد العربون بمهلة 48 ساعة",
            "snapshot": snap9
        })
        print(f"Step 9 Complete. Created Reservation: {res_id} ({res_no}), Spawned Deposit Task: {deposit_task['task_id']}")

        # =========================================================================
        # STEP 10: Deposit Verification & Receipt (DEPOSIT_VERIFIED -> TASK_CONTRACT_DRAFT)
        # =========================================================================
        print("\n--- STEP 10: Deposit Verification (Outcome: DEPOSIT_VERIFIED) ---")
        receipt_no = f"RV-2026-{res_seq:04d}"
        
        async with conn.transaction():
            # Update reservation to CONFIRMED
            await conn.execute("""
                UPDATE reservations
                SET status = 'CONFIRMED', deposit_paid_at = NOW(), payment_method = 'BANK_TRANSFER',
                    payment_ref = 'DEP-VERIFIED-S1', receipt_number = $1
                WHERE reservation_id = $2
            """, receipt_no, res_id)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, deposit_task['task_id'])
            
            # Spawn TASK_CONTRACT_DRAFT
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
            "title": "الحجز — متابعة سداد وتدقيق العربون المالي",
            "task_id": deposit_task['task_id'],
            "template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
            "chosen_outcome": "DEPOSIT_VERIFIED",
            "action_desc": "إيداع وتدقيق العربون بالحساب البنكي وإصدار سند القبض الرسمي وتوليد مهمة صياغة العقد الرسمي",
            "snapshot": snap10
        })
        print(f"Step 10 Complete. Confirmed Res with Receipt: {receipt_no}, Spawned Contract Draft: {contract_draft_task['task_id']}")

        # =========================================================================
        # STEP 11: Draft Sales Contract (SUBMITTED -> TASK_CONTRACT_INTERNAL_REVIEW)
        # =========================================================================
        print("\n--- STEP 11: Draft Sales Contract (Outcome: SUBMITTED) ---")
        async with conn.transaction():
            # Create contract in DRAFT
            con_seq = await conn.fetchval("SELECT nextval('seq_contracts_id')")
            con_id = f"con-{con_seq}"
            con_no = f"CON-{con_seq:06d}"
            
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
            
            # Update opportunity stage to CONTRACT
            await conn.execute("UPDATE opportunities SET stage = 'CONTRACT', updated_at = NOW() WHERE opportunity_id = $1", opp_id)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, contract_draft_task['task_id'])
            
            # Spawn TASK_CONTRACT_INTERNAL_REVIEW (Legal)
            legal_user = "user-51" # SysAdmin/Legal
            legal_review_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_INTERNAL_REVIEW",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=legal_user,
                priority="HIGH"
            )

        snap11 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 11,
            "title": "العقد — صياغة وإعداد مسودة العقد الرسمي",
            "task_id": contract_draft_task['task_id'],
            "template_id": "TASK_CONTRACT_DRAFT",
            "chosen_outcome": "SUBMITTED",
            "action_desc": "إعداد مسودة عقد البيع وإحالتها للإدارة القانونية للتدقيق والاعتماد الداخلي",
            "snapshot": snap11
        })
        print(f"Step 11 Complete. Created Contract: {con_id} ({con_no}), Spawned Legal Review: {legal_review_task['task_id']}")

        # =========================================================================
        # STEP 12: Legal Internal Review (APPROVED -> TASK_CONTRACT_SIGNATURE)
        # =========================================================================
        print("\n--- STEP 12: Legal Review & Approval (Outcome: APPROVED) ---")
        async with conn.transaction():
            # Update contract to PENDING_SIGNATURE
            await conn.execute("""
                UPDATE contracts
                SET status = 'PENDING_SIGNATURE'
                WHERE contract_id = $1
            """, con_id)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, legal_review_task['task_id'])
            
            # Spawn TASK_CONTRACT_SIGNATURE
            sign_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_SIGNATURE",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )

        snap12 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 12,
            "title": "العقد — المراجعة القانونية والاعتماد الداخلي",
            "task_id": legal_review_task['task_id'],
            "template_id": "TASK_CONTRACT_INTERNAL_REVIEW",
            "chosen_outcome": "APPROVED",
            "action_desc": "اعتماد المسودة وتجهيزها للتوقيع الرسمي وتوليد مهمة متابعة توقيع الأطراف",
            "snapshot": snap12
        })
        print(f"Step 12 Complete. Approved Contract for Signature. Spawned Signature Task: {sign_task['task_id']}")

        # =========================================================================
        # STEP 13: Contract Signature & Activation (SIGNED -> Handover & Payments)
        # =========================================================================
        print("\n--- STEP 13: Contract Signature & Activation (Outcome: SIGNED) ---")
        async with conn.transaction():
            # Update contract to SIGNED -> ACTIVE
            await conn.execute("""
                UPDATE contracts
                SET status = 'ACTIVE', signed_at = NOW()
                WHERE contract_id = $1
            """, con_id)
            
            # Update reservation to CONVERTED
            await conn.execute("UPDATE reservations SET status = 'CONVERTED' WHERE reservation_id = $1", res_id)
            
            # Update unit to SOLD
            await conn.execute("UPDATE units SET status = 'SOLD', updated_at = NOW() WHERE unit_id = $1", unit_id)
            
            # Log unit status history
            ush_seq2 = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
            await conn.execute("""
                INSERT INTO unit_status_history (
                    unit_status_history_id, unit_id, old_status, new_status,
                    changed_by_user_id, reason, changed_at
                ) VALUES (
                    $1, $2, 'RESERVED', 'SOLD',
                    $3, 'إتمام بيع الوحدة رسمياً بموجب عقد البيع المعتمد', NOW()
                )
            """, f"ush-{ush_seq2}", unit_id, agent_id)
            
            # Generate Payments (Down payment + Due balance)
            pay_seq1 = await conn.fetchval("SELECT nextval('seq_payments_id')")
            pay_id1 = f"pay-{pay_seq1}"
            pay_ref1 = f"PAY-{pay_seq1:06d}"
            await conn.execute("""
                INSERT INTO payments (
                    payment_id, contract_id, payment_reference, amount_due, amount_paid,
                    due_date, paid_at, status, method
                ) VALUES (
                    $1, $2, $3, $4, $4,
                    CURRENT_DATE, NOW(), 'PAID', 'BANK_TRANSFER'
                )
            """, pay_id1, con_id, pay_ref1, earnest_amount)
            
            pay_seq2 = await conn.fetchval("SELECT nextval('seq_payments_id')")
            pay_id2 = f"pay-{pay_seq2}"
            pay_ref2 = f"PAY-{pay_seq2:06d}"
            remaining_balance = offer_amount - earnest_amount
            await conn.execute("""
                INSERT INTO payments (
                    payment_id, contract_id, payment_reference, amount_due, amount_paid,
                    due_date, paid_at, status, method
                ) VALUES (
                    $1, $2, $3, $4, 0.00,
                    CURRENT_DATE + 30, NULL, 'DUE', NULL
                )
            """, pay_id2, con_id, pay_ref2, remaining_balance)
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, sign_task['task_id'])
            
            # Spawn TASK_CONTRACT_HANDOVER
            pm_user = "user-4" # Property Management
            handover_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_HANDOVER",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=pm_user,
                priority="HIGH"
            )
            
            # Spawn TASK_COLLECT_SAUDI_FEES (Accountant)
            collect_fees_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_COLLECT_SAUDI_FEES",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=accountant_id,
                priority="HIGH"
            )

        snap13 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 13,
            "title": "العقد — توقيع وتفعيل العقد الرسمي وتوليد الدفعات",
            "task_id": sign_task['task_id'],
            "template_id": "TASK_CONTRACT_SIGNATURE",
            "chosen_outcome": "SIGNED",
            "action_desc": "اكتمال توقيع العقد وتحويل الوحدة لمباعة (SOLD) وتوليد جدول الأقساط وإطلاق مهام الرسوم والتسليم",
            "snapshot": snap13
        })
        print(f"Step 13 Complete. Activated Contract {con_id}. Unit is SOLD. Payments created.")

        # =========================================================================
        # STEP 14: Invoicing Saudi Statutory Fees (TASK_COLLECT_SAUDI_FEES)
        # =========================================================================
        print("\n--- STEP 14: Invoicing Saudi Statutory Fees (2.5% Brokerage + 15% VAT + 5% RETT) ---")
        brokerage_fee = offer_amount * 0.025 # 40,000 SAR
        vat_brokerage = brokerage_fee * 0.15 # 6,000 SAR
        total_customer_inv = brokerage_fee + vat_brokerage # 46,000 SAR
        rett_fee = offer_amount * 0.05 # 80,000 SAR (ZATCA RETT)
        
        async with conn.transaction():
            # Customer Invoice (Brokerage + VAT)
            inv_seq1 = await conn.fetchval("SELECT nextval('seq_invoices_id')")
            inv_id1 = f"inv-{inv_seq1}"
            inv_no1 = f"INV-202611-{inv_seq1:04d}-CUST"
            await conn.execute("""
                INSERT INTO invoices (
                    invoice_id, invoice_number, invoice_type, transaction_type,
                    payer_type, payer_customer_id, contract_id, opportunity_id, unit_id, lead_id,
                    subtotal, vat_rate, vat_amount, total_amount, amount_paid, status,
                    due_date, paid_at, payment_method, payment_reference, notes, line_items,
                    created_at, updated_at
                ) VALUES (
                    $1, $2, 'TAX_INVOICE', 'SALE',
                    'CUSTOMER', $3, $4, $5, $6, $7,
                    $8, 15.00, $9, $10, $10, 'PAID',
                    CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'SADAD-S1-FEES',
                    'فاتورة عمولة وسعي الوساطة العقارية للعميل فهد أبو يزيد',
                    $11::jsonb, NOW(), NOW()
                )
            """, inv_id1, inv_no1, customer_id, con_id, opp_id, unit_id, lead_id,
                 brokerage_fee, vat_brokerage, total_customer_inv,
                 json.dumps([{
                     "item_ar": "عمولة وسعي وساطة عقارية نظامية (2.5%)",
                     "item_en": "Statutory Brokerage Fee (2.5%)",
                     "amount": brokerage_fee,
                     "vat_rate": 15.0,
                     "vat_amount": vat_brokerage,
                     "total": total_customer_inv
                 }]))
            
            # Owner Invoice (5% RETT)
            owner_id = await conn.fetchval("SELECT owner_customer_id FROM units WHERE unit_id = $1", unit_id) or customer_id
            inv_seq2 = await conn.fetchval("SELECT nextval('seq_invoices_id')")
            inv_id2 = f"inv-{inv_seq2}"
            inv_no2 = f"INV-202611-{inv_seq2:04d}-OWNR"
            await conn.execute("""
                INSERT INTO invoices (
                    invoice_id, invoice_number, invoice_type, transaction_type,
                    payer_type, payer_customer_id, contract_id, opportunity_id, unit_id, lead_id,
                    subtotal, vat_rate, vat_amount, total_amount, amount_paid, status,
                    due_date, paid_at, payment_method, payment_reference, notes, line_items,
                    created_at, updated_at
                ) VALUES (
                    $1, $2, 'TAX_INVOICE', 'SALE',
                    'OWNER', $3, $4, $5, $6, $7,
                    $8, 0.00, 0.00, $8, $8, 'PAID',
                    CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'ZATCA-RETT-S1',
                    'فاتورة ضريبة التصرفات العقارية (5% هيئة الزكاة والضريبة والجمارك)',
                    $9::jsonb, NOW(), NOW()
                )
            """, inv_id2, inv_no2, owner_id, con_id, opp_id, unit_id, lead_id,
                 rett_fee,
                 json.dumps([{
                     "item_ar": "ضريبة التصرفات العقارية (5% — ZATCA)",
                     "item_en": "Real Estate Transaction Tax (RETT 5%)",
                     "amount": rett_fee,
                     "vat_rate": 0.0,
                     "vat_amount": 0.0,
                     "total": rett_fee
                 }]))
            
            # Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, collect_fees_task['task_id'])
            
            # Spawn TASK_COMMISSION_SETTLEMENT
            comm_settle_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_COMMISSION_SETTLEMENT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=accountant_id,
                priority="HIGH"
            )

        snap14 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 14,
            "title": "المالية — تحصيل وتدقيق الرسوم والضرائب النظامية",
            "task_id": collect_fees_task['task_id'],
            "template_id": "TASK_COLLECT_SAUDI_FEES",
            "chosen_outcome": None,
            "action_desc": "إصدار وسداد فاتورة سعي الوساطة وضريبة القيمة المضافة وفاتورة ضريبة التصرفات العقارية (RETT)",
            "snapshot": snap14
        })
        print(f"Step 14 Complete. Issued Invoices {inv_no1} and {inv_no2}. Spawned Commission Settlement: {comm_settle_task['task_id']}")

        # =========================================================================
        # STEP 15: Agent Commission Audit, Approval & Disbursement
        # =========================================================================
        print("\n--- STEP 15: Commission Audit & Disbursement (TASK_COMMISSION_SETTLEMENT) ---")
        agent_rate = 30.0 # 30%
        comm_amount = brokerage_fee * (agent_rate / 100.0) # 12,000 SAR
        
        async with conn.transaction():
            comm_seq = await conn.fetchval("SELECT nextval('seq_commissions_id')")
            comm_id = f"comm-{comm_seq}"
            await conn.execute("""
                INSERT INTO commissions (
                    commission_id, contract_id, user_id, commission_type, compensation_type,
                    gross_deal_value, gross_brokerage_amount, gov_fees_deducted,
                    net_commission_base, rate, amount, status, approved_at, paid_at,
                    calculation_notes
                ) VALUES (
                    $1, $2, $3, 'SALES', 'COMMISSION',
                    $4, $5, $6,
                    $5, $7, $8, 'APPROVED', NOW(), NOW(),
                    'نسبة عمولة 30.0% من صافي سعي المكتب (40,000.00 ر.س) بعد استبعاد ضريبة القيمة المضافة والرسوم الحكومية.'
                )
            """, comm_id, con_id, agent_id, offer_amount, brokerage_fee, vat_brokerage, agent_rate, comm_amount)
            
            # Complete commission task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, comm_settle_task['task_id'])
            
            # Complete handover task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, handover_task['task_id'])
            
            # Promote Opportunity to CLOSED_WON!
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'CLOSED_WON', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)

        snap15 = await take_entity_snapshot(conn, lead_id, customer_id)
        timeline_steps.append({
            "step_no": 15,
            "title": "المالية — تدقيق واعتماد وصرف عمولة الوسيط وتسليم العقار",
            "task_id": comm_settle_task['task_id'],
            "template_id": "TASK_COMMISSION_SETTLEMENT",
            "chosen_outcome": None,
            "action_desc": "صرف عمولة الوسيطة شهد النمري (12,000 ر.س) بعد خصم الضرائب وإتمام التسليم وترقية الصفقة لـ CLOSED_WON",
            "snapshot": snap15
        })
        print(f"Step 15 Complete. Commission Disbursed: {comm_id}. Opportunity CLOSED_WON!")
        
        # Save timeline to file
        with open("/tmp/s1_run_data.json", "w", encoding="utf-8") as f:
            json.dump({
                "lead_id": lead_id,
                "customer_id": customer_id,
                "unit_id": unit_id,
                "opportunity_id": opp_id,
                "contract_id": con_id,
                "steps": timeline_steps
            }, f, ensure_ascii=False, indent=2, default=str)
            
        print("\nAll 15 steps executed successfully! Data saved to /tmp/s1_run_data.json")

    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(execute_s1_step_by_step())
