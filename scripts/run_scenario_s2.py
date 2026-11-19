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

async def execute_s2_step_by_step():
    conn = await asyncpg.connect(DB_URI)
    
    print("=== LAUNCHING FIELD TEST SCENARIO S2: SALES NEGOTIATION, PROPERTY ALTERNATIVES & CONCESSIONS ===")
    
    customer_id = "customer-1798" # Fahad AboYazeed
    unit_a_id = "test-s2-unit-A"
    unit_b_id = "test-s2-unit-B"
    manager_id = "user-5" # Nawaaf Alzahrani (Branch Sales Manager)
    agent_id = "user-27" # Shahad Alnemari (Assigned Sales Agent)
    legal_id = "user-51" # Legal Reviewer
    finance_id = "user-19" # Finance & Accountant
    owner_id = "test-st2-owner-7bb87bca"
    
    # 0. Ensure Units A and B exist and are pristine
    await conn.execute("""
        INSERT INTO units (
            unit_id, unit_number, property_type_id, status, asking_price,
            bedrooms, bathrooms, area_sqm, owner_customer_id, listing_purpose
        ) VALUES 
        ($1, 'U-S2-A01', 'property_type-8', 'AVAILABLE', 1900000.00, 5, 5, 420.00, $3, 'SALE'),
        ($2, 'U-S2-B02', 'property_type-8', 'AVAILABLE', 1800000.00, 5, 6, 450.00, $3, 'SALE')
        ON CONFLICT (unit_id) DO UPDATE SET 
            status = 'AVAILABLE',
            asking_price = EXCLUDED.asking_price,
            owner_customer_id = EXCLUDED.owner_customer_id;
    """, unit_a_id, unit_b_id, owner_id)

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
                'BUY', 'NEW', 'HIGH', 1500000.00, 2000000.00,
                350.00, 5, 'lead_source-3',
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
        "action_desc": "إنشاء طلب شراء تفاوضي عالي القيمة وتوجيهه لمدير مبيعات الفرع",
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
                'الاتصال الأولي واستكمال معايير التأهيل للشراء',
                'تم الاتصال بالعميل فهد أبو يزيد، تم استيفاء معايير الميزانية وتأكيد الرغبة في فيلا حديثة',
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
                'QUALIFIED', 1900000.00, CURRENT_DATE + 30, NOW(), NOW()
            )
        """, opp_id, lead_id, customer_id, agent_id)
        
        match_task_1, _ = await WorkflowEngine.spawn_task_from_template(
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
        "title": "طلب الشراء — الاتصال الأولي واستكمال التأهيل وترقية الصفقة",
        "task_id": contact_task['task_id'],
        "template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",
        "chosen_outcome": "CONTACTED_QUALIFIED",
        "action_desc": "تأهيل العميل وترقية الطلب لصفقة مبيعات نشطة وتوليد مهمة مطابقة العقارات",
        "snapshot": snap3
    })
    print(f"Step 3 Complete. Created Opportunity: {opp_id}, Next Task: {match_task_1['task_id']}")
    
    # --- STEP 4: Initial Matching with Unit A ---
    print("\n--- STEP 4: Match Property (Unit A) (Outcome: MATCHED) ---")
    async with conn.transaction():
        await conn.execute("""
            INSERT INTO opportunity_units (
                opportunity_id, unit_id, is_primary, offered_price
            ) VALUES (
                $1, $2, true, 1900000.00
            ) ON CONFLICT (opportunity_id, unit_id) DO UPDATE SET is_primary = true
        """, opp_id, unit_a_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, match_task_1['task_id'])
        
        view_sched_task_1, _ = await WorkflowEngine.spawn_task_from_template(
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
        "title": "الفرصة — مطابقة وترشيح العقار الأول (الوحدة A)",
        "task_id": match_task_1['task_id'],
        "template_id": "TASK_MATCH_PROPERTIES",
        "chosen_outcome": "MATCHED",
        "action_desc": f"ترشيح الفيلا السكنية الأولى {unit_a_id} بمبلغ 1,900,000 ريال وتوليد مهمة جدولة المعاينة",
        "snapshot": snap4
    })
    print(f"Step 4 Complete. Spawned Viewing Schedule Task: {view_sched_task_1['task_id']}")
    
    # --- STEP 5: Schedule Field Viewing (Unit A) ---
    print("\n--- STEP 5: Schedule Field Viewing (Unit A) (Outcome: SCHEDULED) ---")
    view_time_1 = datetime.now(timezone.utc) + timedelta(hours=2)
    view_end_1 = view_time_1 + timedelta(hours=1)
    view_due_1 = view_time_1 + timedelta(hours=4)
    async with conn.transaction():
        view_id_1 = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
        await conn.execute("""
            INSERT INTO viewings (
                viewing_id, opportunity_id, lead_id, unit_id, customer_id,
                agent_user_id, scheduled_start, scheduled_end, status, notes, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                $6, $7, $8, 'SCHEDULED', 'معاينة ميدانية للفيلا A بحي الملقا', NOW(), NOW()
            )
        """, view_id_1, opp_id, lead_id, unit_a_id, customer_id, agent_id, view_time_1, view_end_1)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_sched_task_1['task_id'])
        
        view_report_task_1, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_VIEWING_REPORT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            custom_due_at=view_due_1,
            priority="HIGH"
        )
        
    snap5 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 5,
        "title": "المعاينة — جدولة زيارة الفيلا A",
        "task_id": view_sched_task_1['task_id'],
        "template_id": "TASK_VIEWING_SCHEDULE",
        "chosen_outcome": "SCHEDULED",
        "action_desc": f"جدولة موعد معاينة ميدانية للفيلا A ({view_id_1}) وتوليد مهمة تقرير الزيارة",
        "snapshot": snap5
    })
    print(f"Step 5 Complete. Spawned Viewing Report Task 1: {view_report_task_1['task_id']}")
    
    # --- STEP 6: Submit Viewing Report (Outcome: NEEDS_ANOTHER_UNIT) ---
    print("\n--- STEP 6: Submit Viewing Report (Unit A) (Outcome: NEEDS_ANOTHER_UNIT) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE viewings
            SET status = 'COMPLETED', outcome = 'NEEDS_ANOTHER_UNIT',
                notes = 'تمت المعاينة لكن المشتري لم يناسبه التوزيع الداخلي للمجلس وطلب فيلا بديلة بمساحة حوش أكبر',
                updated_at = NOW()
            WHERE viewing_id = $1
        """, view_id_1)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_report_task_1['task_id'])
        
        act_id_v1 = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-4', 'TASK_VIEWING_REPORT',
                'رفع تقرير معاينة الفيلا A — طلب وحدة بديلة',
                'المشتري يرغب في فيلا بديلة بحي النرجس بتشطيب مودرن وحوش واسع',
                'COMPLETED', 'NEEDS_ANOTHER_UNIT', NOW(), NOW()
            )
        """, act_id_v1, agent_id, customer_id, lead_id, opp_id, view_report_task_1['task_id'])
        
        # Spawns back to TASK_MATCH_PROPERTIES!
        match_task_2, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MATCH_PROPERTIES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap6 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 6,
        "title": "المعاينة الأولى — رفع التقرير وطلب خيار بديل (NEEDS_ANOTHER_UNIT)",
        "task_id": view_report_task_1['task_id'],
        "template_id": "TASK_VIEWING_REPORT",
        "chosen_outcome": "NEEDS_ANOTHER_UNIT",
        "action_desc": "توثيق عدم ملاءمة العقار الأول وإعادة التوجيه لمهمة مطابقة وترشيح عقار بديل",
        "snapshot": snap6
    })
    print(f"Step 6 Complete. Rematching Triggered! Next Task: {match_task_2['task_id']}")
    
    # --- STEP 7: Rematch Alternative Property (Unit B) ---
    print("\n--- STEP 7: Rematch Alternative Property (Unit B) (Outcome: MATCHED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE opportunity_units SET is_primary = false WHERE opportunity_id = $1
        """, opp_id)
        
        await conn.execute("""
            INSERT INTO opportunity_units (
                opportunity_id, unit_id, is_primary, offered_price
            ) VALUES (
                $1, $2, true, 1800000.00
            ) ON CONFLICT (opportunity_id, unit_id) DO UPDATE SET is_primary = true, offered_price = 1800000.00
        """, opp_id, unit_b_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, match_task_2['task_id'])
        
        view_sched_task_2, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_VIEWING_SCHEDULE",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap7 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 7,
        "title": "الفرصة — مطابقة العقار البديل (الوحدة B - حي النرجس)",
        "task_id": match_task_2['task_id'],
        "template_id": "TASK_MATCH_PROPERTIES",
        "chosen_outcome": "MATCHED",
        "action_desc": f"ترشيح الفيلا البديلة {unit_b_id} بمبلغ 1,800,000 ريال وتوليد مهمة جدولة المعاينة الثانية",
        "snapshot": snap7
    })
    print(f"Step 7 Complete. Spawned Viewing Schedule Task 2: {view_sched_task_2['task_id']}")
    
    # --- STEP 8: Schedule and Reschedule Field Viewing (Testing RESCHEDULE_VIEWING) ---
    print("\n--- STEP 8: Reschedule Viewing & Final Schedule (Outcome: RESCHEDULE_VIEWING -> SCHEDULED) ---")
    view_time_2_orig = datetime.now(timezone.utc) + timedelta(hours=6)
    view_end_2_orig = view_time_2_orig + timedelta(hours=1)
    view_time_2_resched = datetime.now(timezone.utc) + timedelta(days=1, hours=2)
    view_end_2_resched = view_time_2_resched + timedelta(hours=1)
    view_due_2 = view_time_2_resched + timedelta(hours=4)
    async with conn.transaction():
        view_id_2 = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
        await conn.execute("""
            INSERT INTO viewings (
                viewing_id, opportunity_id, lead_id, unit_id, customer_id,
                agent_user_id, scheduled_start, scheduled_end, status, notes, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                $6, $7, $8, 'SCHEDULED', 'الموعد الأصلي للمعاينة', NOW(), NOW()
            )
        """, view_id_2, opp_id, lead_id, unit_b_id, customer_id, agent_id, view_time_2_orig, view_end_2_orig)
        
        # Log activity: Reschedule Requested by Client
        act_id_resched = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-4', 'TASK_VIEWING_SCHEDULE',
                'طلب إعادة جدولة موعد المعاينة بناء على ظرف طارئ للعميل',
                'تم تأجيل موعد زيارة الفيلا B إلى الغد الساعة 4 عصراً',
                'COMPLETED', 'RESCHEDULE_VIEWING', NOW(), NOW()
            )
        """, act_id_resched, agent_id, customer_id, lead_id, opp_id, view_sched_task_2['task_id'])
        
        # Update viewing to rescheduled time
        await conn.execute("""
            UPDATE viewings
            SET scheduled_start = $1, scheduled_end = $2,
                notes = 'تم تعديل الموعد بناء على طلب العميل', updated_at = NOW()
            WHERE viewing_id = $3
        """, view_time_2_resched, view_end_2_resched, view_id_2)
        
        # Complete scheduling task
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_sched_task_2['task_id'])
        
        view_report_task_2, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_VIEWING_REPORT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            custom_due_at=view_due_2,
            priority="HIGH"
        )
        
    snap8 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 8,
        "title": "المعاينة الثانية — إعادة الجدولة وتثبيت الموعد الميداني",
        "task_id": view_sched_task_2['task_id'],
        "template_id": "TASK_VIEWING_SCHEDULE",
        "chosen_outcome": "RESCHEDULE_VIEWING",
        "action_desc": f"إعادة جدولة موعد المعاينة للغد وتوليد مهمة تقرير المعاينة للفيلا البديلة ({view_id_2})",
        "snapshot": snap8
    })
    print(f"Step 8 Complete. Spawned Viewing Report Task 2: {view_report_task_2['task_id']}")
    
    # --- STEP 9: Second Viewing Report (Unit B - INTERESTED) ---
    print("\n--- STEP 9: Second Viewing Report (Unit B) (Outcome: INTERESTED) ---")
    initial_offer_amount = 1650000.00 # Discount 8.33% > 5%
    async with conn.transaction():
        await conn.execute("""
            UPDATE viewings
            SET status = 'COMPLETED', outcome = 'INTERESTED',
                notes = 'العميل معجب جداً بالفيلا B ومستعد لتقديم عرض شراء فوري بسعر 1,650,000 ريال نقداً',
                updated_at = NOW()
            WHERE viewing_id = $1
        """, view_id_2)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, view_report_task_2['task_id'])
        
        # Create Offer with Discount
        off_seq = await conn.fetchval("SELECT nextval('seq_offers_id')")
        offer_id = f"offer-{off_seq}"
        await conn.execute("""
            INSERT INTO offers (
                offer_id, opportunity_id, unit_id, offer_amount,
                submitted_at, valid_until, status, concession_types,
                concessions_details, approval_justification
            ) VALUES (
                $1, $2, $3, $4,
                NOW(), CURRENT_DATE + 3, 'DRAFT',
                ARRAY['PRICE_DISCOUNT'],
                'طلب خصم 150,000 ريال (8.33%) مقابل جاهزية الدفع الفوري',
                'المشتري جاهز نقداً ولديه موافقة بنكية وسداد فوري'
            )
        """, offer_id, opp_id, unit_b_id, initial_offer_amount)
        
        offer_submit_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_OFFER_SUBMIT",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap9 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 9,
        "title": "المعاينة الثانية — رفع التقرير وتجهيز عرض شراء مخفض (INTERESTED)",
        "task_id": view_report_task_2['task_id'],
        "template_id": "TASK_VIEWING_REPORT",
        "chosen_outcome": "INTERESTED",
        "action_desc": f"إبداء الاهتمام الكامل وتجهيز مسودة عرض شراء مخفض ({offer_id}) بمبلغ 1,650,000 ريال",
        "snapshot": snap9
    })
    print(f"Step 9 Complete. Created Offer: {offer_id}, Spawned Offer Submit Task: {offer_submit_task['task_id']}")
    
    # --- STEP 10: Submit Discounted Offer (Outcome: REQUIRES_APPROVAL) ---
    print("\n--- STEP 10: Submit Offer with Discount Concessions (Outcome: REQUIRES_APPROVAL) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE offers
            SET status = 'PENDING_APPROVAL'
            WHERE offer_id = $1
        """, offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, offer_submit_task['task_id'])
        
        act_id_sub = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-2', 'TASK_OFFER_SUBMIT',
                'تصعيد العرض لاعتماد مدير الفرع (خصم استثنائي > 5%)',
                'تم تصعيد العرض لمراجعة مدير المبيعات لكون الخصم 8.33% يتجاوز الصلاحية المباشرة للوسيط',
                'COMPLETED', 'REQUIRES_APPROVAL', NOW(), NOW()
            )
        """, act_id_sub, agent_id, customer_id, lead_id, opp_id, offer_submit_task['task_id'])
        
        mgr_approval_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_OFFER_MANAGER_APPROVAL",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=manager_id,
            priority="HIGH",
            custom_due_at=datetime.now(timezone.utc) + timedelta(hours=4)
        )
        
    snap10 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 10,
        "title": "العرض — تصعيد العرض المخفض لاعتماد مدير الفرع (REQUIRES_APPROVAL)",
        "task_id": offer_submit_task['task_id'],
        "template_id": "TASK_OFFER_SUBMIT",
        "chosen_outcome": "REQUIRES_APPROVAL",
        "action_desc": "تصعيد العرض لحوكمة الخصومات وتوليد مهمة اعتماد مدير المبيعات",
        "snapshot": snap10
    })
    print(f"Step 10 Complete. Spawned Manager Approval Task: {mgr_approval_task['task_id']}")
    
    # --- STEP 11: Branch Manager Review & Approval ---
    print("\n--- STEP 11: Manager Review & Approval (Outcome: APPROVED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE offers
            SET status = 'MANAGER_APPROVED'
            WHERE offer_id = $1
        """, offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, mgr_approval_task['task_id'])
        
        act_id_mgr = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-2', 'TASK_OFFER_MANAGER_APPROVAL',
                'اعتماد مدير الفرع للتسهيلات والخصم السعري',
                'تمت الموافقة من مدير المبيعات نواف الزهراني على شروط العرض بناء على الجدوى وسرعة السداد',
                'COMPLETED', 'APPROVED', NOW(), NOW()
            )
        """, act_id_mgr, manager_id, customer_id, lead_id, opp_id, mgr_approval_task['task_id'])
        
        # Issue official offer document
        doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
        doc_id = f"document-{doc_seq}"
        doc_name = f"عرض_شراء_معتمد_خصم_{offer_id}.pdf"
        file_hash = f"hash-offer-s2-{doc_id}"
        storage_uri = f"/vault/offers/{doc_name}"
        await conn.execute("""
            INSERT INTO documents (
                document_id, organization_id, customer_id, lead_id, opportunity_id,
                unit_id, document_type_id, file_name, file_hash, storage_uri,
                version_no, issued_at, status, notes, metadata, created_at
            ) VALUES (
                $1, 'organization-1', $2, $3, $4,
                $5, 'document_type-16', $6, $7, $8,
                1, CURRENT_DATE, 'ACTIVE', 'عرض سعر رسمي معتمد بتسهيلات سعرية استثنائية',
                $9::jsonb, NOW()
            )
        """, doc_id, customer_id, lead_id, opp_id, unit_b_id, doc_name, file_hash, storage_uri, json.dumps({
            "offer_id": offer_id,
            "approved_by": manager_id,
            "discount_rate": "8.33%",
            "offer_amount": initial_offer_amount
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
        
    snap11 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 11,
        "title": "العرض — اعتماد مدير الفرع للتسهيلات وتقديم العرض للمالك (APPROVED)",
        "task_id": mgr_approval_task['task_id'],
        "template_id": "TASK_OFFER_MANAGER_APPROVAL",
        "chosen_outcome": "APPROVED",
        "action_desc": f"اعتماد العرض من مدير المبيعات وإصدار وثيقة العرض الرسمية ({doc_id}) وتوليد مهمة متابعة رد المالك",
        "snapshot": snap11
    })
    print(f"Step 11 Complete. Offer Approved by Manager. Next Task: {offer_followup_task['task_id']}")
    
    # --- STEP 12: Owner Counter-Offer (Outcome: COUNTER_OFFER) ---
    print("\n--- STEP 12: Owner Counter-Offer (Outcome: COUNTER_OFFER) ---")
    counter_amount = 1700000.00
    async with conn.transaction():
        await conn.execute("""
            UPDATE offers
            SET status = 'COUNTERED',
                concessions_details = 'المالك يقترح سعراً مضاداً قدره 1,700,000 ريال كحد أدنى للبيع'
            WHERE offer_id = $1
        """, offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, offer_followup_task['task_id'])
        
        act_id_cnt = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-2', 'TASK_OFFER_FOLLOWUP',
                'استلام عرض مالي مضاد من مالك الوحدة',
                'المالك رفض 1.65 مليون وعرض البيع بـ 1.70 مليون مع مهلة سداد مرنة',
                'COMPLETED', 'COUNTER_OFFER', NOW(), NOW()
            )
        """, act_id_cnt, agent_id, customer_id, lead_id, opp_id, offer_followup_task['task_id'])
        
        negotiate_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_SALE_NEGOTIATE_CONCESSIONS",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap12 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 12,
        "title": "العرض — استلام عرض مضاد من المالك (COUNTER_OFFER)",
        "task_id": offer_followup_task['task_id'],
        "template_id": "TASK_OFFER_FOLLOWUP",
        "chosen_outcome": "COUNTER_OFFER",
        "action_desc": f"توثيق العرض المضاد من المالك بمبلغ {counter_amount:,.2f} ريال وتوليد مهمة التفاوض على التخفيض",
        "snapshot": snap12
    })
    print(f"Step 12 Complete. Counter-Offer Logged. Spawned Negotiation Task: {negotiate_task['task_id']}")
    
    # --- STEP 13: Negotiation Compromise Agreement (CONCESSION_AGREED) ---
    print("\n--- STEP 13: Negotiation Compromise Agreement (Outcome: CONCESSION_AGREED) ---")
    final_deal_amount = 1680000.00 # Compromise price
    earnest_amount = 50000.00
    async with conn.transaction():
        await conn.execute("""
            UPDATE offers
            SET offer_amount = $1, status = 'ACCEPTED',
                concessions_details = 'تم الاتفاق النهائي بين المشتري والمالك على سعر وسطي 1,680,000 ريال وسداد عربون 50,000 ريال'
            WHERE offer_id = $2
        """, final_deal_amount, offer_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, negotiate_task['task_id'])
        
        act_id_agr = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
        await conn.execute("""
            INSERT INTO activities (
                activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                activity_type_id, template_id, subject, description,
                status, outcome, completed_at, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                'activity_type-2', 'TASK_SALE_NEGOTIATE_CONCESSIONS',
                'التوصل لاتفاق نهائي وسعر توافقي بين الطرفين',
                'نجاح الوساطة في تقريب وجهات النظر والاتفاق على 1,680,000 ريال والترقية لمرحلة الحجز والعربون',
                'COMPLETED', 'CONCESSION_AGREED', NOW(), NOW()
            )
        """, act_id_agr, agent_id, customer_id, lead_id, opp_id, negotiate_task['task_id'])
        
        await conn.execute("UPDATE opportunities SET stage = 'RESERVATION', expected_value = $1, updated_at = NOW() WHERE opportunity_id = $2", final_deal_amount, opp_id)
        
        verify_avail_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_RESERVATION_VERIFY_AVAILABILITY",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap13 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 13,
        "title": "التفاوض — التوصل لاتفاق نهائي وسعر توافقي (CONCESSION_AGREED)",
        "task_id": negotiate_task['task_id'],
        "template_id": "TASK_SALE_NEGOTIATE_CONCESSIONS",
        "chosen_outcome": "CONCESSION_AGREED",
        "action_desc": f"حسم المفاوضات بنجاح بسعر توافقي {final_deal_amount:,.2f} ريال وترقية الصفقة لمرحلة الحجز",
        "snapshot": snap13
    })
    print(f"Step 13 Complete. Deal Price Agreed: {final_deal_amount}. Next Task: {verify_avail_task['task_id']}")
    
    # --- STEP 14: Verify Availability & Lock Reservation ---
    print("\n--- STEP 14: Verify Availability & Lock Reservation (Outcome: AVAILABLE) ---")
    expires_48h = datetime.now(timezone.utc) + timedelta(hours=48)
    async with conn.transaction():
        await conn.execute("UPDATE units SET status = 'RESERVED', updated_at = NOW() WHERE unit_id = $1", unit_b_id)
        
        ush_seq = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'AVAILABLE', 'RESERVED',
                $3, 'قفل الوحدة لحجز العميل فهد أبو يزيد بعد اكتمال التفاوض', NOW()
            )
        """, f"ush-{ush_seq}", unit_b_id, agent_id)
        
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
        """, res_id, res_no, customer_id, opp_id, unit_b_id, earnest_amount, expires_48h)
        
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
        
    snap14 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 14,
        "title": "الحجز — قفل الوحدة وتوليد سجل الحجز (AVAILABLE)",
        "task_id": verify_avail_task['task_id'],
        "template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
        "chosen_outcome": "AVAILABLE",
        "action_desc": f"التحقق من جاهزية الوحدة وقفلها وتوليد سجل الحجز ({res_id}) بمهلة 48 ساعة لسداد العربون",
        "snapshot": snap14
    })
    print(f"Step 14 Complete. Created Reservation: {res_id}. Next Task: {deposit_task['task_id']}")
    
    # --- STEP 15: Deposit Verification & Receipt Issued ---
    print("\n--- STEP 15: Deposit Verification (Outcome: DEPOSIT_VERIFIED) ---")
    receipt_no = f"RV-2026-{res_seq:04d}"
    async with conn.transaction():
        await conn.execute("""
            UPDATE reservations
            SET status = 'CONFIRMED', deposit_paid_at = NOW(),
                payment_method = 'BANK_TRANSFER', payment_ref = 'SNB-TRX-S2-88291',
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
        
    snap15 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 15,
        "title": "الحجز — التحقق من سداد العربون وإصدار سند القبض (DEPOSIT_VERIFIED)",
        "task_id": deposit_task['task_id'],
        "template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
        "chosen_outcome": "DEPOSIT_VERIFIED",
        "action_desc": f"تأكيد استلام عربون 50,000 ريال وتثبيت الحجز بسند قبض {receipt_no} وتوليد مهمة صياغة العقد",
        "snapshot": snap15
    })
    print(f"Step 15 Complete. Confirmed Res with Receipt: {receipt_no}. Next Task: {contract_draft_task['task_id']}")
    
    # --- STEP 16: Draft Sales Contract ---
    print("\n--- STEP 16: Draft Sales Contract (Outcome: SUBMITTED) ---")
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
        """, con_id, con_no, res_id, lead_id, opp_id, final_deal_amount)
        
        await conn.execute("UPDATE opportunities SET stage = 'CONTRACT', updated_at = NOW() WHERE opportunity_id = $1", opp_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, contract_draft_task['task_id'])
        
        legal_review_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_CONTRACT_INTERNAL_REVIEW",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=legal_id,
            priority="HIGH"
        )
        
    snap16 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 16,
        "title": "العقد — إعداد مسودة عقد البيع الرسمي وإحالته للتدقيق القانوني",
        "task_id": contract_draft_task['task_id'],
        "template_id": "TASK_CONTRACT_DRAFT",
        "chosen_outcome": "SUBMITTED",
        "action_desc": f"صياغة مسودة العقد المالي والبنود الخاصة ({con_no}) وإحالتها للمستشار القانوني",
        "snapshot": snap16
    })
    print(f"Step 16 Complete. Created Contract: {con_id}. Next Task: {legal_review_task['task_id']}")
    
    # --- STEP 17: Legal Review & Approval ---
    print("\n--- STEP 17: Legal Review & Approval (Outcome: APPROVED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE contracts
            SET status = 'APPROVED'
            WHERE contract_id = $1
        """, con_id)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, legal_review_task['task_id'])
        
        contract_sign_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_CONTRACT_SIGNATURE",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=agent_id,
            priority="HIGH"
        )
        
    snap17 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 17,
        "title": "العقد — المراجعة والاعتماد القانوني (APPROVED)",
        "task_id": legal_review_task['task_id'],
        "template_id": "TASK_CONTRACT_INTERNAL_REVIEW",
        "chosen_outcome": "APPROVED",
        "action_desc": "اعتماد مسودة العقد ومطابقتها للمتطلبات النظامية وتوليد مهمة توقيع الأطراف",
        "snapshot": snap17
    })
    print(f"Step 17 Complete. Contract Approved. Next Task: {contract_sign_task['task_id']}")
    
    # --- STEP 18: Contract Signature & Activation ---
    print("\n--- STEP 18: Contract Signature & Activation (Outcome: SIGNED) ---")
    async with conn.transaction():
        await conn.execute("""
            UPDATE contracts
            SET status = 'ACTIVE', signed_at = NOW()
            WHERE contract_id = $1
        """, con_id)
        
        await conn.execute("UPDATE units SET status = 'SOLD', updated_at = NOW() WHERE unit_id = $1", unit_b_id)
        
        ush_seq2 = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
        await conn.execute("""
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, reason, changed_at
            ) VALUES (
                $1, $2, 'RESERVED', 'SOLD',
                $3, 'إتمام بيع الوحدة رسمياً بموجب عقد البيع المعتمد بعد التفاوض', NOW()
            )
        """, f"ush-{ush_seq2}", unit_b_id, agent_id)
        
        # Down payment
        pay_seq1 = await conn.fetchval("SELECT nextval('seq_payments_id')")
        await conn.execute("""
            INSERT INTO payments (
                payment_id, contract_id, payment_reference, amount_due, amount_paid,
                due_date, paid_at, status, method
            ) VALUES (
                $1, $2, $3, $4, $4,
                CURRENT_DATE, NOW(), 'PAID', 'BANK_TRANSFER'
            )
        """, f"pay-{pay_seq1}", con_id, f"PAY-{pay_seq1:06d}", earnest_amount)
        
        # Balance
        pay_seq2 = await conn.fetchval("SELECT nextval('seq_payments_id')")
        rem_balance = final_deal_amount - earnest_amount
        await conn.execute("""
            INSERT INTO payments (
                payment_id, contract_id, payment_reference, amount_due, amount_paid,
                due_date, paid_at, status, method
            ) VALUES (
                $1, $2, $3, $4, 0.00,
                CURRENT_DATE + 30, NULL, 'DUE', NULL
            )
        """, f"pay-{pay_seq2}", con_id, f"PAY-{pay_seq2:06d}", rem_balance)
        
        await conn.execute("""
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = NOW()
            WHERE task_id = $1
        """, contract_sign_task['task_id'])
        
        fee_collect_task, _ = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_COLLECT_SAUDI_FEES",
            lead_id=lead_id,
            opportunity_id=opp_id,
            customer_id=customer_id,
            assigned_user_id=finance_id,
            priority="HIGH"
        )
        
    snap18 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 18,
        "title": "العقد — توقيع العقد الرسمي وتفعيل البيع وتوليد الدفعات (SIGNED)",
        "task_id": contract_sign_task['task_id'],
        "template_id": "TASK_CONTRACT_SIGNATURE",
        "chosen_outcome": "SIGNED",
        "action_desc": f"توقيع العقد، تحويل حالة الوحدة إلى مباعة SOLD، وتسجيل دفعات الحساب البنكي",
        "snapshot": snap18
    })
    print(f"Step 18 Complete. Contract Signed. Next Task: {fee_collect_task['task_id']}")
    
    # --- STEP 19: Invoicing Saudi Statutory Fees (2.5% + 15% VAT + 5% RETT) ---
    print("\n--- STEP 19: Invoicing Saudi Statutory Fees ---")
    brokerage_fee = final_deal_amount * 0.025 # 42,000 SAR
    vat_brokerage = brokerage_fee * 0.15 # 6,300 SAR
    total_customer_inv = brokerage_fee + vat_brokerage # 48,300 SAR
    rett_fee = final_deal_amount * 0.05 # 84,000 SAR
    async with conn.transaction():
        # Customer Invoice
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
                CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'SADAD-S2-FEES',
                'فاتورة عمولة وسعي الوساطة العقارية للعميل فهد أبو يزيد بعد التفاوض',
                $11::jsonb, NOW(), NOW()
            )
        """, inv_id1, inv_no1, customer_id, con_id, opp_id, unit_b_id, lead_id,
             brokerage_fee, vat_brokerage, total_customer_inv,
             json.dumps([{
                 "item_ar": "عمولة وسعي وساطة عقارية نظامية (2.5%)",
                 "item_en": "Statutory Brokerage Fee (2.5%)",
                 "amount": brokerage_fee,
                 "vat_rate": 15.0,
                 "vat_amount": vat_brokerage,
                 "total": total_customer_inv
             }]))
             
        # Owner RETT Invoice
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
                CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'ZATCA-RETT-S2',
                'فاتورة ضريبة التصرفات العقارية (5% هيئة الزكاة والضريبة والجمارك)',
                $9::jsonb, NOW(), NOW()
            )
        """, inv_id2, inv_no2, owner_id, con_id, opp_id, unit_b_id, lead_id,
             rett_fee,
             json.dumps([{
                 "item_ar": "ضريبة التصرفات العقارية (5% — ZATCA)",
                 "item_en": "Real Estate Transaction Tax (RETT 5%)",
                 "amount": rett_fee,
                 "vat_rate": 0.0,
                 "vat_amount": 0.0,
                 "total": rett_fee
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
        
    snap19 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 19,
        "title": "المالية — تحصيل وتدقيق الرسوم والضرائب النظامية (2.5% سعي + 15% ضريبة + 5% تصرفات)",
        "task_id": fee_collect_task['task_id'],
        "template_id": "TASK_COLLECT_SAUDI_FEES",
        "chosen_outcome": None,
        "action_desc": f"إصدار وسداد فواتير سعي الوساطة ({inv_no1}) وضريبة التصرفات العقارية ({inv_no2})",
        "snapshot": snap19
    })
    print(f"Step 19 Complete. Invoices Issued. Next Task: {comm_settle_task['task_id']}")
    
    # --- STEP 20: Commission Audit & Disbursement ---
    print("\n--- STEP 20: Commission Audit & Disbursement ---")
    agent_rate = 30.0 # 30%
    comm_amount = brokerage_fee * (agent_rate / 100.0) # 12,600 SAR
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
                'نسبة عمولة 30.0% من صافي سعي المكتب (42,000.00 ر.س) بعد التفاوض واستبعاد الضرائب.'
            )
        """, comm_id, con_id, agent_id, final_deal_amount, brokerage_fee, vat_brokerage, agent_rate, comm_amount)
        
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
        
    snap20 = await take_entity_snapshot(conn, lead_id, customer_id)
    timeline_steps.append({
        "step_no": 20,
        "title": "المالية — تدقيق واعتماد وصرف عمولة الوسيط وإغلاق الصفقة (CLOSED_WON)",
        "task_id": comm_settle_task['task_id'],
        "template_id": "TASK_COMMISSION_SETTLEMENT",
        "chosen_outcome": None,
        "action_desc": f"صرف عمولة الوسيط ({comm_id}) بمبلغ {comm_amount:,.2f} ريال وإغلاق الصفقة بنجاح تام",
        "snapshot": snap20
    })
    print(f"Step 20 Complete. Commission Disbursed: {comm_id}. Opportunity CLOSED_WON!")
    
    # Save output
    output_data = {
        "scenario_code": "LEAD-TEST-S2",
        "lead_id": lead_id,
        "customer_id": customer_id,
        "unit_id": unit_b_id,
        "opportunity_id": opp_id,
        "contract_id": con_id,
        "steps": timeline_steps
    }
    
    with open('/tmp/s2_run_data.json', 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2, default=str)
        
    print("\nAll 20 steps of Scenario S2 executed successfully! Data saved to /tmp/s2_run_data.json")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(execute_s2_step_by_step())
