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

async def execute_r3_step_by_step():
    conn = await asyncpg.connect(DB_URI)
    
    print("=== LAUNCHING FIELD TEST SCENARIO R3: RENTAL TERMS REJECTION, CANCELLATION & DISQUALIFICATION ===")
    
    customer_id = "customer-1798" # Fahad AboYazeed (Tenant)
    unit_id = "test-r3-rental-unit"
    manager_id = "user-5" # Nawaaf Alzahrani (Branch Leasing Manager)
    agent_id = "user-27" # Shahad Alnemari (Assigned Leasing Agent)
    finance_id = "user-19" # Finance & Accountant
    owner_id = "test-st2-owner-7bb87bca" # Landlord
    
    annual_rent = 65000.00
    security_deposit = 4000.00
    
    # 0. Ensure Rental Unit exists and is pristine AVAILABLE
    await conn.execute("""
        INSERT INTO units (
            unit_id, unit_number, property_type_id, status, rent_price,
            bedrooms, bathrooms, area_sqm, owner_customer_id, listing_purpose
        ) VALUES (
            $1, 'U-R3-REJECT-03', 'property_type-8', 'AVAILABLE', $2, 3, 3, 220.00, $3, 'RENT'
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
                'RENT', 'NEW', 'HIGH', 50000.00, 70000.00,
                200.00, 3, 'lead_source-3',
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
        "action_desc": "إنشاء طلب إيجار مخصص لاختبار سيناريو رفض بنود العقد والاستبعاد",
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
                'توجيه طلب الإيجار وتعيين وسيط تأجير',
                'تم توجيه المعاملة لمسؤولة التأجير شهد النمري',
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
        "action_desc": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل",
        "snapshot": snap2
    })
    print(f"Step 2 Complete. Spawned Rental Contact Task: {contact_task['task_id']}")
    
    # --- STEP 3: Rental First Contact & Qualification (Outcome: CONTACTED_QUALIFIED) ---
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
        "title": "طلب الإيجار — الاتصال والتأهيل وترقية الصفقة",
        "task_id": contact_task['task_id'],
        "template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",
        "chosen_outcome": "CONTACTED_QUALIFIED",
        "action_desc": "تأهيل المستأجر وترقية المعاملة لصفقة إيجارية وتوليد مهمة مطابقة العقار",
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
        "action_desc": f"ترشيح العقار {unit_id} بقيمة إيجارية {annual_rent:,.2f} ريال",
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
                $6, $7, $8, 'SCHEDULED', 'معاينة ميدانية للعقار الإيجاري', NOW(), NOW()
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
        "action_desc": f"جدولة موعد المعاينة الميدانية للعقار ({view_id})",
        "snapshot": snap5
    })
    print(f"Step 5 Complete. Spawned Viewing Report Task: {view_report_task['task_id']}")
    
    # --- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---
    print("\n--- STEP 6: Submit Viewing Report (Outcome: INTERESTED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE viewings
            SET status = 'COMPLETED', outcome = 'INTERESTED',
                notes = 'المستأجر أبدى رغبة مبدئية ولكن مع اشتراط الاطلاع على شروط عقد الإيجار',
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
        "title": "المعاينة — رفع التقرير وتجهيز العرض المالي (INTERESTED)",
        "task_id": view_report_task['task_id'],
        "template_id": "TASK_VIEWING_REPORT",
        "chosen_outcome": "INTERESTED",
        "action_desc": f"رفع تقرير المعاينة وتجهيز مسودة عرض الإيجار ({offer_id})",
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
        "action_desc": f"إرسال العرض للمؤجر وتوليد مهمة متابعة الرد",
        "snapshot": snap7
    })
    print(f"Step 7 Complete. Next Task: {offer_followup_task['task_id']}")
    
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
        "title": "العرض — موافقة المؤجر على الطلب (OFFER_ACCEPTED)",
        "task_id": offer_followup_task['task_id'],
        "template_id": "TASK_OFFER_FOLLOWUP",
        "chosen_outcome": "OFFER_ACCEPTED",
        "action_desc": "قبول المؤجر وترقية الصفقة لمرحلة الحجز واستلام العربون والضمان",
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
                $3, 'قفل الوحدة لحجز المستأجر وسداد الضمان', NOW()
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
        "title": "الحجز — قفل الوحدة وتوليد سجل الحجز (AVAILABLE)",
        "task_id": verify_avail_task['task_id'],
        "template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
        "chosen_outcome": "AVAILABLE",
        "action_desc": f"قفل الوحدة وتوليد سجل الحجز ({res_id}) بمهلة 48 ساعة لسداد الضمان",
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
                payment_method = 'BANK_TRANSFER', payment_ref = 'SNB-TRX-R3-DEP',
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
        "title": "الحجز — التحقق من سداد الضمان وإصدار سند القبض (DEPOSIT_VERIFIED)",
        "task_id": deposit_task['task_id'],
        "template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
        "chosen_outcome": "DEPOSIT_VERIFIED",
        "action_desc": f"تأكيد استلام مبلغ الضمان {security_deposit:,.2f} ريال وتوليد مهمة صياغة عقد الإيجار الرسمي",
        "snapshot": snap10
    })
    print(f"Step 10 Complete. Confirmed Res with Receipt: {receipt_no}. Next Task: {tenancy_task['task_id']}")
    
    # --- STEP 11: Tenancy Terms Rejected by Tenant (Outcome: TERMS_REJECTED) ---
    print("\n--- STEP 11: Tenancy Terms Rejected by Tenant (Outcome: TERMS_REJECTED) ---")
    async with conn.transaction():
        # Complete tenancy task with TERMS_REJECTED
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, tenancy_task['task_id'])
        
        act_id_rej = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-3', 'TASK_RENT_PREPARE_TENANCY',
                'رفض المستأجر لبنود وشروط العقد الإيجاري وصرف النظر',
                'المستأجر رفض شرط المؤجر بتحمل الصيانة الدورية واشتراط كفيل غارم ورفض التوقيع وصرف النظر نهائياً',
                'COMPLETED', 'TERMS_REJECTED', NOW(), NOW()
            )
        """, act_id_rej, agent_id, customer_id, lead_id, opp_id, tenancy_task['task_id'])
        
        # Release Unit back to AVAILABLE
        await conn.execute("UPDATE units SET status = 'AVAILABLE', updated_at = NOW() WHERE unit_id = $1", unit_id)
        
        ush_seq2 = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'RESERVED', 'AVAILABLE',
                $3, 'فك حجز الوحدة وإعادتها للمخزون المتاح بعد رفض بنود العقد من المستأجر', NOW()
            )
        """, f"ush-{ush_seq2}", unit_id, agent_id)
        
        # Cancel Reservation & Refund Deposit
        await conn.execute("""
            UPDATE reservations
            SET status = 'CANCELLED'
            WHERE reservation_id = $1
        """, res_id)
        
        # Close Opportunity as CLOSED_LOST (loss_reason-4: OTHER / Terms Disagreement)
        await conn.execute("""
            UPDATE opportunities
            SET stage = 'CLOSED_LOST', loss_reason_id = 'loss_reason-4', updated_at = NOW()
            WHERE opportunity_id = $1
        """, opp_id)
        
        # Mark Lead as DISQUALIFIED
        await conn.execute("""
            UPDATE leads
            SET status = 'DISQUALIFIED', updated_at = NOW()
            WHERE lead_id = $1
        """, lead_id)
        
    snap11 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 11,
        "title": "الإيجار — رفض بنود العقد وصرف النظر وفك حجز الوحدة (TERMS_REJECTED)",
        "task_id": tenancy_task['task_id'],
        "template_id": "TASK_RENT_PREPARE_TENANCY",
        "chosen_outcome": "TERMS_REJECTED",
        "action_desc": "توثيق رفض المستأجر لبنود العقد، فك حجز الوحدة وإعادتها لمتاح AVAILABLE، وإغلاق الصفقة كـ CLOSED_LOST واستبعاد الطلب",
        "snapshot": snap11
    })
    print(f"Step 11 Complete. Deal CLOSED_LOST due to Terms Rejection. Scenario R3 Finished!")
    
    # Save output
    output_data = {
        "scenario_code": "LEAD-TEST-R3",
        "lead_id": lead_id,
        "customer_id": customer_id,
        "unit_id": unit_id,
        "opportunity_id": opp_id,
        "contract_id": None,
        "steps": timeline_steps
    }
    
    with open('/tmp/r3_run_data.json', 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2, default=str)
        
    print("\nAll 11 steps of Scenario R3 executed successfully! Data saved to /tmp/r3_run_data.json")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(execute_r3_step_by_step())
