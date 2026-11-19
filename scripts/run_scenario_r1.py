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

async def execute_r1_step_by_step():
    conn = await asyncpg.connect(DB_URI)
    
    print("=== LAUNCHING FIELD TEST SCENARIO R1: GOLDEN RENTAL PIPELINE (EJAR COMPLIANT) ===")
    
    customer_id = "customer-1798" # Fahad AboYazeed (Tenant)
    unit_id = "test-r1-rental-unit"
    manager_id = "user-5" # Nawaaf Alzahrani (Branch Sales/Leasing Manager)
    agent_id = "user-27" # Shahad Alnemari (Assigned Leasing Agent)
    finance_id = "user-19" # Finance & Accountant
    owner_id = "test-st2-owner-7bb87bca" # Landlord
    
    annual_rent = 75000.00
    security_deposit = 5000.00
    
    # 0. Ensure Rental Unit exists and is pristine AVAILABLE
    await conn.execute("""
        INSERT INTO units (
            unit_id, unit_number, property_type_id, status, rent_price,
            bedrooms, bathrooms, area_sqm, owner_customer_id, listing_purpose
        ) VALUES (
            $1, 'U-R1-LUX-01', 'property_type-8', 'AVAILABLE', $2, 4, 4, 300.00, $3, 'RENT'
        ) ON CONFLICT (unit_id) DO UPDATE SET 
            status = 'AVAILABLE',
            rent_price = EXCLUDED.rent_price,
            owner_customer_id = EXCLUDED.owner_customer_id;
    """, unit_id, annual_rent, owner_id)

    timeline_steps = []
    
    # Generate Lead ID
    lead_seq = await conn.fetchval("SELECT nextval('seq_leads_id')")
    lead_id = f"lead-{lead_seq}"
    
    print(f"Step 0: Initializing Rental Lead ID: {lead_id} for Customer {customer_id}")
    
    # --- STEP 1: Intake & Assign Rental Lead ---
    print("\n--- STEP 1: Intake & Assign Rental Lead ---")
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO leads (
                lead_id, organization_id, customer_id, branch_id,
                inquiry_type, status, priority, budget_min, budget_max,
                area_min_sqm, bedrooms_min, lead_source_id,
                preferred_city_id, preferred_property_type_id, created_at, updated_at
            ) VALUES (
                $1, 'organization-1', $2, 'branch-4',
                'RENT', 'NEW', 'HIGH', 60000.00, 85000.00,
                250.00, 4, 'lead_source-3',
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
        "title": "طلب الإيجار — إنشاء وتوجيه طلب التأجير لمدير الفرع",
        "task_id": assign_task['task_id'],
        "template_id": "TASK_LEAD_ASSIGN",
        "chosen_outcome": None,
        "action_desc": "إنشاء طلب تأجير سنوي جديد وتوجيهه لمدير مبيعات وتأجير الفرع بمهلة 15 دقيقة",
        "snapshot": snap1
    })
    print(f"Step 1 Complete. Task: {assign_task['task_id']}")
    
    # --- STEP 2: Manager Assigns Rental Agent (Outcome: RENT) ---
    print("\n--- STEP 2: Manager Assigns Rental Agent (Outcome: RENT) ---")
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
                'توجيه طلب الإيجار وتعيين وسيط تأجير معتمد',
                'تم توجيه المعاملة لمسؤولة التأجير شهد النمري للبدء في التواصل والتأهيل السريع',
                'COMPLETED', 'RENT', NOW(), NOW()
            )
        """, act_id_1, manager_id, customer_id, lead_id, assign_task['task_id'])
        
        contact_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RENT_LEAD_CONTACT_QUALIFY",
            lead_id=lead_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH",
            custom_due_at=datetime.now(timezone.utc) + timedelta(minutes=30)
        )
        
    snap2 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 2,
        "title": "طلب الإيجار — اعتماد تعيين وسيط التأجير",
        "task_id": assign_task['task_id'],
        "template_id": "TASK_LEAD_ASSIGN",
        "chosen_outcome": "RENT",
        "action_desc": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة",
        "snapshot": snap2
    })
    print(f"Step 2 Complete. Spawned Rental Contact Task: {contact_task['task_id']}")
    
    # --- STEP 3: First Contact & Qualification (Outcome: CONTACTED_QUALIFIED) ---
    print("\n--- STEP 3: Rental First Contact & Qualification (Outcome: CONTACTED_QUALIFIED) ---")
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
                'activity_type-1', 'TASK_RENT_LEAD_CONTACT_QUALIFY',
                'الاتصال الأولي واستكمال تأهيل المستأجر',
                'تم الاتصال بالمستأجر فهد أبو يزيد، تم استيفاء معايير الميزانية وتأكيد السكن العائلي فورياً',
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
                'QUALIFIED', $5, CURRENT_DATE + 30, NOW(), NOW()
            )
        """, opp_id, lead_id, customer_id, agent_id, annual_rent)
        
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
        "title": "طلب الإيجار — الاتصال الأولي واستكمال التأهيل وترقية الصفقة",
        "task_id": contact_task['task_id'],
        "template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",
        "chosen_outcome": "CONTACTED_QUALIFIED",
        "action_desc": "استيفاء معايير التأهيل الإيجاري وترقية الطلب لصفقة إيجارية نشطة",
        "snapshot": snap3
    })
    print(f"Step 3 Complete. Created Opportunity: {opp_id}, Next Task: {match_task['task_id']}")
    
    # --- STEP 4: Match Rental Property ---
    print("\n--- STEP 4: Match Rental Property (Outcome: MATCHED) ---")
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO opportunity_units (
                opportunity_id, unit_id, is_primary, offered_price
            ) VALUES (
                $1, $2, true, $3
            ) ON CONFLICT (opportunity_id, unit_id) DO UPDATE SET is_primary = true
        """, opp_id, unit_id, annual_rent)
        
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
        "title": "الفرصة — مطابقة وترشيح العقار الإيجاري",
        "task_id": match_task['task_id'],
        "template_id": "TASK_MATCH_PROPERTIES",
        "chosen_outcome": "MATCHED",
        "action_desc": f"ترشيح العقار الإيجاري {unit_id} بإيجار سنوي قدره {annual_rent:,.2f} ريال وتوليد مهمة المعاينة",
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
                $6, $7, $8, 'SCHEDULED', 'معاينة ميدانية للفيلا الإيجارية حي النرجس', NOW(), NOW()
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
        "action_desc": f"جدولة موعد معاينة ميدانية للعقار الإيجاري ({view_id}) وتوليد مهمة تقرير الزيارة",
        "snapshot": snap5
    })
    print(f"Step 5 Complete. Spawned Viewing Report Task: {view_report_task['task_id']}")
    
    # --- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---
    print("\n--- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE viewings
            SET status = 'COMPLETED', outcome = 'INTERESTED',
                notes = 'المستأجر أبدى رغبته الأكيدة في الاستئجار وجاهز لإبرام العقد وسداد الدفعة الأولى',
                updated_at = NOW()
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
        """, offer_id, opp_id, unit_id, annual_rent)
        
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
        "title": "المعاينة — رفع التقرير وتجهيز العرض الإيجاري (INTERESTED)",
        "task_id": view_report_task['task_id'],
        "template_id": "TASK_VIEWING_REPORT",
        "chosen_outcome": "INTERESTED",
        "action_desc": f"إبداء الرغبة المؤكدة وتجهيز مسودة عرض الإيجار ({offer_id}) بقيمة 75,000 ريال سنوياً",
        "snapshot": snap6
    })
    print(f"Step 6 Complete. Created Offer: {offer_id}. Next Task: {offer_submit_task['task_id']}")
    
    # --- STEP 7: Submit Offer to Owner (Outcome: SUBMITTED) ---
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
        doc_name = f"طلب_استئجار_رسمي_{offer_id}.pdf"
        file_hash = f"hash-offer-r1-{doc_id}"
        storage_uri = f"/vault/offers/{doc_name}"
        await conn.execute("""
            INSERT INTO documents (
                document_id, organization_id, customer_id, lead_id, opportunity_id,
                unit_id, document_type_id, file_name, file_hash, storage_uri,
                version_no, issued_at, status, notes, metadata, created_at
            ) VALUES (
                $1, 'organization-1', $2, $3, $4,
                $5, 'document_type-16', $6, $7, $8,
                1, CURRENT_DATE, 'ACTIVE', 'طلب استئجار رسمي للوحدة R1',
                $9::jsonb, NOW()
            )
        """, doc_id, customer_id, lead_id, opp_id, unit_id, doc_name, file_hash, storage_uri, json.dumps({
            "offer_id": offer_id,
            "annual_rent": annual_rent,
            "security_deposit": security_deposit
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
        "title": "العرض — تقديم طلب الاستئجار للمؤجر (SUBMITTED)",
        "task_id": offer_submit_task['task_id'],
        "template_id": "TASK_OFFER_SUBMIT",
        "chosen_outcome": "SUBMITTED",
        "action_desc": f"إرسال طلب الاستئجار الرسمي للمؤجر وتوليد مهمة متابعة رد المؤجر ({offer_followup_task['task_id']})",
        "snapshot": snap7
    })
    print(f"Step 7 Complete. Issued Doc: {doc_id}. Next Task: {offer_followup_task['task_id']}")
    
    # --- STEP 8: Owner Accepts Offer (Outcome: OFFER_ACCEPTED) ---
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
        "title": "العرض — قبول المؤجر للطلب الإيجاري (OFFER_ACCEPTED)",
        "task_id": offer_followup_task['task_id'],
        "template_id": "TASK_OFFER_FOLLOWUP",
        "chosen_outcome": "OFFER_ACCEPTED",
        "action_desc": "موافقة المؤجر على التأجير وترقية الصفقة لمرحلة الحجز واستلام العربون والضمان",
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
                $3, 'قفل الوحدة الإيجارية لحجز المستأجر وسداد الضمان', NOW()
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
        """, res_id, res_no, customer_id, opp_id, unit_id, security_deposit, expires_48h)
        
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
        "title": "الحجز — قفل الوحدة وتوليد سجل الحجز الإيجاري (AVAILABLE)",
        "task_id": verify_avail_task['task_id'],
        "template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
        "chosen_outcome": "AVAILABLE",
        "action_desc": f"التحقق من جاهزية الوحدة وقفلها وتوليد سجل الحجز ({res_id}) بمهلة 48 ساعة لسداد الضمان",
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
                payment_method = 'BANK_TRANSFER', payment_ref = 'SNB-TRX-R1-SEC-DEP',
                receipt_number = $1
            WHERE reservation_id = $2
        """, receipt_no, res_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, deposit_task['task_id'])
        
        tenancy_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RENT_PREPARE_TENANCY",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap10 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 10,
        "title": "الحجز — التحقق من سداد مبلغ الضمان والتأمين (DEPOSIT_VERIFIED)",
        "task_id": deposit_task['task_id'],
        "template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
        "chosen_outcome": "DEPOSIT_VERIFIED",
        "action_desc": f"تأكيد استلام مبلغ التأمين {security_deposit:,.2f} ريال وتوليد مهمة صياغة وإبرام عقد الإيجار الرسمي",
        "snapshot": snap10
    })
    print(f"Step 10 Complete. Confirmed Res with Receipt: {receipt_no}. Next Task: {tenancy_task['task_id']}")
    
    # --- STEP 11: Execute Tenancy Agreement & Ejar Integration (Outcome: AGREEMENT_EXECUTED) ---
    print("\n--- STEP 11: Execute Tenancy Agreement & Ejar Integration (Outcome: AGREEMENT_EXECUTED) ---")
    con_seq = await conn.fetchval("SELECT nextval('seq_contracts_id')")
    con_id = f"con-{con_seq}"
    con_no = f"CON-RENT-{con_seq:06d}"
    ejar_no = f"EJAR-2026-{con_seq:06d}"
    
    installments_data = [
        {"installment_no": 1, "due_date": str(datetime.now().date()), "amount": 37500.0, "status": "PAID"},
        {"installment_no": 2, "due_date": str((datetime.now() + timedelta(days=180)).date()), "amount": 37500.0, "status": "DUE"}
    ]
    
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO contracts (
                contract_id, contract_number, reservation_id,
                lead_id, opportunity_id, contract_type, contract_value,
                start_date, end_date, signed_at, status, ejar_contract_number, installments_schedule
            ) VALUES (
                $1, $2, $3,
                $4, $5, 'RENT', $6,
                CURRENT_DATE, CURRENT_DATE + 365, NOW(), 'ACTIVE', $7, $8::jsonb
            )
        """, con_id, con_no, res_id, lead_id, opp_id, annual_rent, ejar_no, json.dumps(installments_data))
        
        # Unit marked RENTED
        await conn.execute("UPDATE units SET status = 'RENTED', updated_at = NOW() WHERE unit_id = $1", unit_id)
        
        ush_seq2 = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'RESERVED', 'RENTED',
                $3, 'تأجير الوحدة رسمياً وتفعيل عقد إيجار الإلكتروني', NOW()
            )
        """, f"ush-{ush_seq2}", unit_id, agent_id)
        
        # Schedule rent payments
        pay_seq1 = await conn.fetchval("SELECT nextval('seq_payments_id')")
        await conn.execute("""
            INSERT INTO payments (
                payment_id, contract_id, payment_reference, amount_due, amount_paid,
                due_date, paid_at, status, method
            ) VALUES (
                $1, $2, $3, 37500.00, 37500.00,
                CURRENT_DATE, NOW(), 'PAID', 'MADA'
            )
        """, f"pay-{pay_seq1}", con_id, f"PAY-RENT-{pay_seq1:06d}")
        
        pay_seq2 = await conn.fetchval("SELECT nextval('seq_payments_id')")
        await conn.execute("""
            INSERT INTO payments (
                payment_id, contract_id, payment_reference, amount_due, amount_paid,
                due_date, paid_at, status, method
            ) VALUES (
                $1, $2, $3, 37500.00, 0.00,
                CURRENT_DATE + 180, NULL, 'DUE', NULL
            )
        """, f"pay-{pay_seq2}", con_id, f"PAY-RENT-{pay_seq2:06d}")
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, tenancy_task['task_id'])
        
        # Fee collection task
        fee_collect_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_COLLECT_SAUDI_FEES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=finance_id,
            priority="HIGH"
        )
        
        # Rent collection monitoring task
        collection_mon_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RENT_COLLECTION_MONITORING",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id="user-4", # Property Management
            priority="MEDIUM"
        )
        
    snap11 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 11,
        "title": "الإيجار — إبرام وتوثيق العقد عبر شبكة إيجار وتوليد جدول الدفعات",
        "task_id": tenancy_task['task_id'],
        "template_id": "TASK_RENT_PREPARE_TENANCY",
        "chosen_outcome": "AGREEMENT_EXECUTED",
        "action_desc": f"توثيق العقد ({ejar_no}) بشبكة إيجار، تحويل حالة الوحدة إلى مؤجرة RENTED، وجدولة الدفعات النصف سنوية",
        "snapshot": snap11
    })
    print(f"Step 11 Complete. Tenancy Active: {ejar_no}. Spawned Fees & Monitoring Tasks.")
    
    # --- STEP 12: Invoicing Statutory Rental Brokerage Fee ---
    print("\n--- STEP 12: Invoicing Statutory Rental Brokerage Fee ---")
    brokerage_fee = annual_rent * 0.025 # 1,875 SAR (2.5% max statutory cap)
    vat_brokerage = brokerage_fee * 0.15 # 281.25 SAR
    total_tenant_inv = brokerage_fee + vat_brokerage # 2,156.25 SAR
    async with conn.transaction():
        inv_seq = await conn.fetchval("SELECT nextval('seq_invoices_id')")
        inv_id = f"inv-{inv_seq}"
        inv_no = f"INV-202611-{inv_seq:04d}-RENT"
        await conn.execute("""
            INSERT INTO invoices (
                invoice_id, invoice_number, invoice_type, transaction_type,
                payer_type, payer_customer_id, contract_id, opportunity_id, unit_id, lead_id,
                subtotal, vat_rate, vat_amount, total_amount, amount_paid, status,
                due_date, paid_at, payment_method, payment_reference, notes, line_items,
                created_at, updated_at
            ) VALUES (
                $1, $2, 'TAX_INVOICE', 'RENT',
                'CUSTOMER', $3, $4, $5, $6, $7,
                $8, 15.00, $9, $10, $10, 'PAID',
                CURRENT_DATE + 7, NOW(), 'MADA', 'SADAD-RENT-FEES',
                'فاتورة سعي وساطة التأجير النظامية للعميل فهد أبو يزيد',
                $11::jsonb, NOW(), NOW()
            )
        """, inv_id, inv_no, customer_id, con_id, opp_id, unit_id, lead_id,
             brokerage_fee, vat_brokerage, total_tenant_inv,
             json.dumps([{
                 "item_ar": "عمولة وسعي وساطة تأجير معتمدة (2.5%)",
                 "item_en": "Statutory Rental Brokerage Fee (2.5%)",
                 "amount": brokerage_fee,
                 "vat_rate": 15.0,
                 "vat_amount": vat_brokerage,
                 "total": total_tenant_inv
             }]))
             
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, fee_collect_task['task_id'])
        
        comm_settle_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_COMMISSION_SETTLEMENT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=finance_id,
            priority="HIGH"
        )
        
    snap12 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 12,
        "title": "المالية — تحصيل وتدقيق رسوم وساطة التأجير (2.5% سعي + 15% ضريبة)",
        "task_id": fee_collect_task['task_id'],
        "template_id": "TASK_COLLECT_SAUDI_FEES",
        "chosen_outcome": None,
        "action_desc": f"إصدار وسداد فاتورة سعي التأجير الضريبية ({inv_no}) بمبلغ {total_tenant_inv:,.2f} ريال",
        "snapshot": snap12
    })
    print(f"Step 12 Complete. Invoiced Brokerage Fee: {inv_no}. Next Task: {comm_settle_task['task_id']}")
    
    # --- STEP 13: Commission Disbursement & Deal Won ---
    print("\n--- STEP 13: Commission Disbursement & Deal Won ---")
    agent_rate = 25.0 # 25% for leasing
    comm_amount = brokerage_fee * (agent_rate / 100.0) # 468.75 SAR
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
                $1, $2, $3, 'RENT', 'COMMISSION',
                $4, $5, $6,
                $5, $7, $8, 'APPROVED', NOW(), NOW(),
                'نسبة عمولة تأجير 25.0% من سعي المكتب بعد استبعاد الضرائب.'
            )
        """, comm_id, con_id, agent_id, annual_rent, brokerage_fee, vat_brokerage, agent_rate, comm_amount)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, comm_settle_task['task_id'])
        
        # Promote Opportunity to CLOSED_WON!
        await conn.execute("""
            UPDATE opportunities
            SET stage = 'CLOSED_WON', updated_at = NOW()
            WHERE opportunity_id = $1
        """, opp_id)
        
    snap13 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 13,
        "title": "المالية — صرف عمولة وسيط التأجير وإغلاق الصفقة (CLOSED_WON)",
        "task_id": comm_settle_task['task_id'],
        "template_id": "TASK_COMMISSION_SETTLEMENT",
        "chosen_outcome": None,
        "action_desc": f"صرف عمولة الوسيط ({comm_id}) بمبلغ {comm_amount:,.2f} ريال وإغلاق الصفقة الإيجارية بنجاح",
        "snapshot": snap13
    })
    print(f"Step 13 Complete. Commission Disbursed: {comm_id}. Opportunity CLOSED_WON!")
    
    # Save output
    output_data = {
        "scenario_code": "LEAD-TEST-R1",
        "lead_id": lead_id,
        "customer_id": customer_id,
        "unit_id": unit_id,
        "opportunity_id": opp_id,
        "contract_id": con_id,
        "steps": timeline_steps
    }
    
    with open('/tmp/r1_run_data.json', 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2, default=str)
        
    print("\nAll 13 steps of Scenario R1 executed successfully! Data saved to /tmp/r1_run_data.json")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(execute_r1_step_by_step())
