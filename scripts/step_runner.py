#!/usr/bin/env python3
"""
Step Runner for Interactive Scenarios
"""

import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent / "src" / "backend"
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.workflow_engine import WorkflowEngine
from scripts.field_test_orchestrator import take_entity_snapshot

DB_NAME = os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "redb"))
DB_URI = f"postgresql://postgres:fAlnemari%401392@localhost:5432/{DB_NAME}"
SESSION_FILE = "/tmp/interactive_session.json"

async def step2_assign(agent_id="user-27", outcome="SALES"):
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        manager_id = session['manager_id']
        task_id = session['steps'][0]['task_id']
        
        async with conn.transaction():
            # 1. Complete task
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 2. Update Lead
            await conn.execute("""
                UPDATE leads
                SET assigned_user_id = $1, status = 'IN_PROGRESS',
                    first_contact_due_at = NOW() + INTERVAL '30 minutes',
                    updated_at = NOW()
                WHERE lead_id = $2
            """, agent_id, lead_id)
            
            # 3. Log Activity
            act_id = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, user_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, scheduled_at, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    'activity_type-1', 'ACT_LEAD_ASSIGNED',
                    'تم توجيه وتعيين الطلب للوسيطة شهد النمري',
                    'إسناد طلب الشراء للوسيطة المختصة بمهلة SLA قدرها 30 دقيقة للاتصال الأولي',
                    'COMPLETED', $5, NOW(), NOW(), NOW()
                )
            """, act_id, customer_id, lead_id, manager_id, outcome)
            
            # 4. Spawn next task: TASK_SALES_LEAD_CONTACT_QUALIFY
            next_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id='TASK_SALES_LEAD_CONTACT_QUALIFY',
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority='HIGH'
            )
            
        snap2 = await take_entity_snapshot(conn, lead_id, customer_id)
        
        session['steps'].append({
            'step_no': 2,
            'title': 'الإدارة — تعيين وتوجيه الطلب لوسيط المبيعات',
            'task_id': task_id,
            'template_id': 'TASK_LEAD_ASSIGN',
            'chosen_outcome': outcome,
            'action_desc': f'اعتماد وتوجيه الطلب للوسيطة شهد النمري ({agent_id}) وتوليد مهمة الاتصال الأولي والتأهيل بمهلة SLA قدرها 30 دقيقة',
            'snapshot': snap2
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_2_COMPLETED: next_task_id={next_task['task_id']}")
        return next_task
    finally:
        await conn.close()

async def step3_unreachable():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21289'
        
        async with conn.transaction():
            # 1. Complete task-21289
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 2. Update Lead
            await conn.execute("""
                UPDATE leads
                SET status = 'IN_PROGRESS',
                    first_contact_at = NOW(),
                    updated_at = NOW()
                WHERE lead_id = $1
            """, lead_id)
            
            # 3. Log Activity
            act_id = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, user_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, scheduled_at, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    'activity_type-1', 'ACT_LEAD_FIRST_CONTACT',
                    'محاولة اتصال أولية بالعميل — تعذر الوصول',
                    'تم الاتصال بالعميل فهد أبو يزيد على رقم الجوال المسجل ولم يتم الرد، وجدولة محاولة متابعة ثانية للوسيطة',
                    'COMPLETED', 'UNREACHABLE', NOW(), NOW(), NOW()
                )
            """, act_id, customer_id, lead_id, agent_id)
            
            # 4. Spawn next task: TASK_LEAD_FOLLOWUP_QUALIFY
            next_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id='TASK_LEAD_FOLLOWUP_QUALIFY',
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority='HIGH'
            )
            
        snap3 = await take_entity_snapshot(conn, lead_id, customer_id)
        
        session['steps'].append({
            'step_no': 3,
            'title': 'الوساطة — محاولة الاتصال الأولي واستكمال التأهيل',
            'task_id': task_id,
            'template_id': 'TASK_SALES_LEAD_CONTACT_QUALIFY',
            'chosen_outcome': 'UNREACHABLE',
            'action_desc': 'تسجيل محاولة اتصال أولية متعثرة (لا يوجد رد) وجدولة مهمة متابعة اتصال ثانية للوسيطة بمهلة 3 ساعات',
            'snapshot': snap3
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_3_COMPLETED: next_task_id={next_task['task_id']}")
        return next_task
    finally:
        await conn.close()

async def step4_callback():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21290'
        callback_time = datetime.now(timezone.utc) + timedelta(hours=1)
        
        async with conn.transaction():
            # 1. Complete task-21290
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 2. Update Lead
            await conn.execute("""
                UPDATE leads
                SET status = 'IN_PROGRESS',
                    updated_at = NOW()
                WHERE lead_id = $1
            """, lead_id)
            
            # 3. Log Activity
            act_id = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, user_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, scheduled_at, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    'activity_type-1', 'ACT_LEAD_CALLBACK_REQUESTED',
                    'طلب العميل معاودة الاتصال بعد ساعة',
                    'تواصل العميل وطلب إعادة الاتصال بعد ساعة نظراً لوجوده في اجتماع لاستكمال متطلبات الشراء والميزانية',
                    'COMPLETED', 'CALLBACK_REQUESTED', $5, NOW(), NOW()
                )
            """, act_id, customer_id, lead_id, agent_id, callback_time)
            
            # 4. Spawn next follow-up task: TASK_LEAD_FOLLOWUP_QUALIFY with custom due date
            next_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id='TASK_LEAD_FOLLOWUP_QUALIFY',
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority='HIGH'
            )
            
            # Update due_at of the new task to the exact requested callback time
            await conn.execute("""
                UPDATE tasks
                SET due_at = $1
                WHERE task_id = $2
            """, callback_time, next_task['task_id'])
            
        snap4 = await take_entity_snapshot(conn, lead_id, customer_id)
        
        session['steps'].append({
            'step_no': 4,
            'title': 'الوساطة — طلب العميل تأجيل الاتصال ومعاودة الاتصال بعد ساعة',
            'task_id': task_id,
            'template_id': 'TASK_LEAD_FOLLOWUP_QUALIFY',
            'chosen_outcome': 'CALLBACK_REQUESTED',
            'action_desc': 'تسجيل رغبة العميل في معاودة الاتصال بعد ساعة وجدولة مهمة متابعة وتأهيل محددة الموعد',
            'snapshot': snap4
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_4_COMPLETED: next_task_id={next_task['task_id']}")
        return next_task
    finally:
        await conn.close()

async def step5_qualify():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21291'
        
        async with conn.transaction():
            complete_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=task_id,
                user_id=agent_id,
                outcome="CONTACTED_QUALIFIED",
                notes="العميل مهتم وجاهز ولديه سيولة نقدية جاهزة (كاش معتمد) ويبحث عن فيلا للشراء العاجل خلال 30 يوماً بميزانية 1.2M إلى 2.5M ر.س",
                qualification_data={
                    "inquiry_type": "BUY",
                    "priority": "HIGH",
                    "preferred_city_id": "city-10",
                    "preferred_property_type_id": "property_type-8",
                    "budget_min": 1200000.00,
                    "budget_max": 2500000.00,
                    "bedrooms_min": 4,
                    "area_min_sqm": 350.00
                }
            )
            matching_task = complete_res["business_transition"]["matching_task"]
            opp_id = complete_res["business_transition"]["opportunity_id"]
            
        snap5 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['opportunity_id'] = opp_id
        session['steps'].append({
            'step_no': 5,
            'title': 'الوساطة — نجاح المتابعة واستكمال التأهيل وترقية الطلب لصفقة بيع نشطة',
            'task_id': task_id,
            'template_id': 'TASK_LEAD_FOLLOWUP_QUALIFY',
            'chosen_outcome': 'CONTACTED_QUALIFIED',
            'action_desc': f'نجاح الاتصال المجدول واستيفاء رغبات العميل وتحديث الميزانية إلى (1.2M - 2.5M ر.س) وترقية الطلب لصفقة نشطة ({opp_id}) وتوليد مهمة ترشيح العقارات',
            'snapshot': snap5
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_5_COMPLETED: opp_id={opp_id}, next_task_id={matching_task['task_id']}")
        return matching_task, opp_id
    finally:
        await conn.close()

async def step7_requalify():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21293'
        
        async with conn.transaction():
            complete_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=task_id,
                user_id=agent_id,
                outcome="CONTACTED_QUALIFIED",
                notes="تم الاتصال بالعميل واستيفاء الشروط المحدثة: العميل مهتم وجاهز للشراء العاجل (كاش معتمد) واشترط مساحة 400م² فأكثر للفيلا بميزانية 1.2M إلى 2.5M ر.س",
                qualification_data={
                    "inquiry_type": "BUY",
                    "priority": "HIGH",
                    "preferred_city_id": "city-10",
                    "preferred_property_type_id": "property_type-8",
                    "budget_min": 1200000.00,
                    "budget_max": 2500000.00,
                    "bedrooms_min": 4,
                    "area_min_sqm": 400.00
                }
            )
            # Update leads area_min_sqm explicitly to 400.00
            await conn.execute("""
                UPDATE leads
                SET area_min_sqm = 400.00, updated_at = NOW()
                WHERE lead_id = $1
            """, lead_id)
            
            matching_task = complete_res["business_transition"]["matching_task"]
            opp_id = complete_res["business_transition"]["opportunity_id"]
            
        snap7 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 7,
            'title': 'الوساطة — استيفاء الشروط المعدلة (اشتراط مساحة 400م² فأكثر) والعودة لترشيح العقارات',
            'task_id': task_id,
            'template_id': 'TASK_LEAD_FOLLOWUP_QUALIFY',
            'chosen_outcome': 'CONTACTED_QUALIFIED',
            'action_desc': 'استيفاء شروط البحث المعدلة مع العميل واشتراط مساحة 400م² كحد أدنى وتحديث السجلات وإعادة توليد مهمة مطابقة العقارات',
            'snapshot': snap7
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_7_COMPLETED: opp_id={opp_id}, next_task_id={matching_task['task_id']}")
        return matching_task
    finally:
        await conn.close()

async def step8_match():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21294'
        unit_id = 'test-s2-unit-A'
        
        async with conn.transaction():
            match_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=task_id,
                user_id=agent_id,
                outcome="MATCHED",
                notes="تمت مطابقة وترشيح الفيلا السكنية الحديثة U-S2-A01 (مساحة 420م²، 5 غرف) بسعر 1,900,000 ر.س وإرسال العرض للعميل وأبدى رغبته في المعاينة الميدانية",
                viewing_data={"unit_ids": [unit_id]}
            )
            viewing_sched_task = match_res.get("viewing_task") or match_res.get("next_task")
            if not viewing_sched_task and "business_transition" in match_res:
                viewing_sched_task = match_res["business_transition"].get("viewing_task") or match_res["business_transition"].get("next_task")
                
        snap8 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['unit_id'] = unit_id
        session['steps'].append({
            'step_no': 8,
            'title': 'الفرصة — ترشيح ومطابقة الفيلا السكنية (U-S2-A01) للعميل',
            'task_id': task_id,
            'template_id': 'TASK_MATCH_PROPERTIES',
            'chosen_outcome': 'MATCHED',
            'action_desc': f'ترشيح الفيلا U-S2-A01 بمساحة 420م² وسعر 1.9 مليون ر.س وتوثيق إعجاب العميل المبدئي وتوليد مهمة جدولة المعاينة الميدانية',
            'snapshot': snap8
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        next_task_id = viewing_sched_task['task_id'] if viewing_sched_task else 'UNKNOWN'
        print(f"STEP_8_COMPLETED: next_task_id={next_task_id}")
        return viewing_sched_task
    finally:
        await conn.close()

async def step10_reschedule_confirm():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21296'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        
        # Calculate next Friday 16:30
        now_dt = datetime.now(timezone.utc)
        days_ahead = (4 - now_dt.weekday()) % 7 # Friday is weekday 4
        if days_ahead == 0: days_ahead = 7
        target_friday = (now_dt + timedelta(days=days_ahead)).replace(hour=13, minute=30, second=0, microsecond=0) # 13:30 UTC = 16:30 KSA
        view_start = target_friday
        view_end = view_start + timedelta(hours=1)
        
        async with conn.transaction():
            # 1. Create viewing record in viewings
            view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
            await conn.execute("""
                INSERT INTO viewings (
                    viewing_id, customer_id, lead_id, opportunity_id,
                    unit_id, agent_user_id, scheduled_start, scheduled_end, status, notes, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    $5, $6, $7, $8, 'SCHEDULED', 'تم التنسيق مع العميل والمالك للمعاينة يوم الجمعة الساعة 04:30 عصراً', NOW()
                )
            """, view_id, customer_id, lead_id, opp_id, unit_id, agent_id, view_start, view_end)
            
            # 2. Update Opportunity stage to VIEWING
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'VIEWING', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # 3. Complete task-21296
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_VIEWING_REPORT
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
            
            # 5. Log activity
            act_id_v = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, scheduled_at, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_SCHEDULED', 'المعاينة — تأكيد الموعد البديل للزيارة الميدانية',
                    'تم التنسيق التوافقي مع العميل والمالك وتأكيد موعد المعاينة الميدانية البديل يوم الجمعة القادم الساعة 04:30 عصراً للفيلا U-S2-A01',
                    'COMPLETED', 'SCHEDULED', $7, NOW()
                )
            """, act_id_v, customer_id, lead_id, opp_id, task_id, agent_id, view_start)
            
        snap10 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 10,
            'title': 'المعاينة — تأكيد الموعد البديل للمعاينة الميدانية (يوم الجمعة 04:30 عصراً)',
            'task_id': task_id,
            'template_id': 'TASK_VIEWING_RESCHEDULE',
            'chosen_outcome': 'SCHEDULED',
            'action_desc': f'تأكيد حجز الموعد البديل للمعاينة يوم الجمعة 04:30 عصراً للفيلا U-S2-A01 ({view_id}) وترقية الصفقة لمرحلة المعاينة وتوليد مهمة تقرير الزيارة',
            'snapshot': snap10
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_10_COMPLETED: next_task_id={view_report_task['task_id']}")
        return view_report_task
    finally:
        await conn.close()

async def step12_reschedule_confirm():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21298'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        
        # Calculate next Friday 20:30
        now_dt = datetime.now(timezone.utc)
        days_ahead = (4 - now_dt.weekday()) % 7 # Friday is weekday 4
        if days_ahead == 0: days_ahead = 7
        target_friday = (now_dt + timedelta(days=days_ahead)).replace(hour=17, minute=30, second=0, microsecond=0) # 17:30 UTC = 20:30 KSA
        view_start = target_friday
        view_end = view_start + timedelta(hours=1)
        
        async with conn.transaction():
            # 1. Create viewing record in viewings
            view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
            await conn.execute("""
                INSERT INTO viewings (
                    viewing_id, customer_id, lead_id, opportunity_id,
                    unit_id, agent_user_id, scheduled_start, scheduled_end, status, notes, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    $5, $6, $7, $8, 'SCHEDULED', 'تم التنسيق مع العميل والمالك للمعاينة المسائية يوم الجمعة الساعة 08:30 مساءً', NOW()
                )
            """, view_id, customer_id, lead_id, opp_id, unit_id, agent_id, view_start, view_end)
            
            # 2. Complete task-21298
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 3. Spawn TASK_VIEWING_REPORT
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
            
            # 4. Log activity
            act_id_v = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, scheduled_at, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_SCHEDULED', 'المعاينة — تأكيد الموعد المسائي البديل للمعاينة',
                    'تم التواصل مع العميل والتنسيق مع المالك وتأكيد موعد المعاينة المسائي البديل يوم الجمعة القادم الساعة 08:30 مساءً للفيلا U-S2-A01',
                    'COMPLETED', 'SCHEDULED', $7, NOW()
                )
            """, act_id_v, customer_id, lead_id, opp_id, task_id, agent_id, view_start)
            
        snap12 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 12,
            'title': 'المعاينة — تأكيد الموعد المسائي البديل للمعاينة الميدانية (يوم الجمعة 08:30 مساءً)',
            'task_id': task_id,
            'template_id': 'TASK_VIEWING_RESCHEDULE',
            'chosen_outcome': 'SCHEDULED',
            'action_desc': f'تأكيد حجز الموعد المسائي البديل يوم الجمعة 08:30 مساءً للفيلا U-S2-A01 ({view_id}) وتوليد مهمة تقرير الزيارة الميدانية',
            'snapshot': snap12
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_12_COMPLETED: next_task_id={view_report_task['task_id']}")
        return view_report_task
    finally:
        await conn.close()

async def step14_match_alternative():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21300'
        new_unit_id = 'test-st2-unit-7bb87bca'
        
        async with conn.transaction():
            # Update previous opportunity_units is_primary to False
            await conn.execute("""
                UPDATE opportunity_units
                SET is_primary = FALSE
                WHERE opportunity_id = $1
            """, session['opportunity_id'])
            
            match_res = await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=task_id,
                user_id=agent_id,
                outcome="MATCHED",
                notes="تمت مطابقة وترشيح الفيلا السكنية الفاخرة البديلة U-ST2-7bb87bca بسعر 2,000,000 ر.س ومساحة 420م² ونالت إعجاب العميل المبدئي",
                viewing_data={"unit_ids": [new_unit_id]}
            )
            viewing_sched_task = match_res.get("viewing_task") or match_res.get("next_task")
            if not viewing_sched_task and "business_transition" in match_res:
                viewing_sched_task = match_res["business_transition"].get("viewing_task") or match_res["business_transition"].get("next_task")
                
        snap14 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['unit_id'] = new_unit_id
        session['steps'].append({
            'step_no': 14,
            'title': 'الفرصة — ترشيح ومطابقة الفيلا السكنية البديلة (U-ST2-7bb87bca) للعميل',
            'task_id': task_id,
            'template_id': 'TASK_MATCH_PROPERTIES',
            'chosen_outcome': 'MATCHED',
            'action_desc': f'ترشيح الفيلا البديلة U-ST2-7bb87bca بمساحة 420م² وسعر 2.0 مليون ر.س وتوليد مهمة جدولة المعاينة الميدانية',
            'snapshot': snap14
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        next_task_id = viewing_sched_task['task_id'] if viewing_sched_task else 'UNKNOWN'
        print(f"STEP_14_COMPLETED: next_task_id={next_task_id}")
        return viewing_sched_task
    finally:
        await conn.close()

async def step15_schedule_alternative():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21301'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        
        # Calculate next Saturday 20:30
        now_dt = datetime.now(timezone.utc)
        days_ahead = (5 - now_dt.weekday()) % 7 # Saturday is weekday 5
        if days_ahead == 0: days_ahead = 7
        target_saturday = (now_dt + timedelta(days=days_ahead)).replace(hour=17, minute=30, second=0, microsecond=0) # 17:30 UTC = 20:30 KSA
        view_start = target_saturday
        view_end = view_start + timedelta(hours=1)
        
        async with conn.transaction():
            # 1. Create viewing record in viewings
            view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
            await conn.execute("""
                INSERT INTO viewings (
                    viewing_id, customer_id, lead_id, opportunity_id,
                    unit_id, agent_user_id, scheduled_start, scheduled_end, status, notes, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    $5, $6, $7, $8, 'SCHEDULED', 'تم التنسيق مع العميل والمالك لمعاينة الفيلا البديلة يوم السبت الساعة 08:30 مساءً', NOW()
                )
            """, view_id, customer_id, lead_id, opp_id, unit_id, agent_id, view_start, view_end)
            
            # 2. Update Opportunity stage to VIEWING
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'VIEWING', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # 3. Complete task-21301
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_VIEWING_REPORT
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
            
            # 5. Log activity
            act_id_v = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, scheduled_at, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_SCHEDULED', 'المعاينة — تأكيد موعد معاينة الفيلا البديلة',
                    'تم التنسيق مع العميل والمالك وتأكيد موعد معاينة الفيلا البديلة U-ST2-7bb87bca يوم السبت القادم الساعة 08:30 مساءً',
                    'COMPLETED', 'SCHEDULED', $7, NOW()
                )
            """, act_id_v, customer_id, lead_id, opp_id, task_id, agent_id, view_start)
            
        snap15 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 15,
            'title': 'المعاينة — تأكيد موعد الزيارة الميدانية للفيلا البديلة (يوم السبت 08:30 مساءً)',
            'task_id': task_id,
            'template_id': 'TASK_VIEWING_SCHEDULE',
            'chosen_outcome': 'SCHEDULED',
            'action_desc': f'تأكيد حجز موعد المعاينة للفيلا البديلة U-ST2-7bb87bca ({view_id}) يوم السبت الساعة 08:30 مساءً وتوليد مهمة تقرير الزيارة',
            'snapshot': snap15
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_15_COMPLETED: next_task_id={view_report_task['task_id']}")
        return view_report_task
    finally:
        await conn.close()

async def step17_schedule_sunday():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21303'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        
        # Calculate next Sunday 20:30
        now_dt = datetime.now(timezone.utc)
        days_ahead = (6 - now_dt.weekday()) % 7 # Sunday is weekday 6
        if days_ahead == 0: days_ahead = 7
        target_sunday = (now_dt + timedelta(days=days_ahead)).replace(hour=17, minute=30, second=0, microsecond=0) # 17:30 UTC = 20:30 KSA
        view_start = target_sunday
        view_end = view_start + timedelta(hours=1)
        
        async with conn.transaction():
            # 1. Create viewing record in viewings
            view_id = await conn.fetchval("SELECT 'viewing-' || nextval('seq_viewings_id')")
            await conn.execute("""
                INSERT INTO viewings (
                    viewing_id, customer_id, lead_id, opportunity_id,
                    unit_id, agent_user_id, scheduled_start, scheduled_end, status, notes, created_at
                ) VALUES (
                    $1, $2, $3, $4,
                    $5, $6, $7, $8, 'SCHEDULED', 'تم التنسيق مع العميل والمالك للزيارة الإضافية يوم الأحد الساعة 08:30 مساءً', NOW()
                )
            """, view_id, customer_id, lead_id, opp_id, unit_id, agent_id, view_start, view_end)
            
            # 2. Update Opportunity stage to VIEWING
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'VIEWING', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # 3. Complete task-21303
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_VIEWING_REPORT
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
            
            # 5. Log activity
            act_id_v = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, scheduled_at, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_SCHEDULED', 'المعاينة — تأكيد موعد الزيارة الإضافية',
                    'تم التنسيق مع العميل والمالك وتأكيد موعد الزيارة الإضافية يوم الأحد الساعة 08:30 مساءً للفيلا U-ST2-7bb87bca',
                    'COMPLETED', 'SCHEDULED', $7, NOW()
                )
            """, act_id_v, customer_id, lead_id, opp_id, task_id, agent_id, view_start)
            
        snap17 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 17,
            'title': 'المعاينة — تأكيد موعد الزيارة الإضافية (يوم الأحد 08:30 مساءً)',
            'task_id': task_id,
            'template_id': 'TASK_VIEWING_RESCHEDULE',
            'chosen_outcome': 'SCHEDULED',
            'action_desc': f'تأكيد حجز موعد الزيارة الإضافية يوم الأحد 08:30 مساءً للفيلا U-ST2-7bb87bca ({view_id}) وتوليد مهمة تقرير الزيارة',
            'snapshot': snap17
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_17_COMPLETED: next_task_id={view_report_task['task_id']}")
        return view_report_task
    finally:
        await conn.close()

async def step18_viewing_report_interested():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21304'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_amount = 1850000.00
        
        async with conn.transaction():
            # 1. Update opportunity stage to NEGOTIATION and expected value
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'NEGOTIATION', expected_value = $1, updated_at = NOW()
                WHERE opportunity_id = $2
            """, offer_amount, opp_id)
            
            # 2. Create offer record in offers table
            offer_seq = await conn.fetchval("SELECT nextval('seq_offers_id')")
            offer_id = f"offer-{offer_seq}"
            await conn.execute("""
                INSERT INTO offers (
                    offer_id, opportunity_id, unit_id, offer_amount,
                    submitted_at, valid_until, status, concession_types,
                    concessions_details, approval_justification
                ) VALUES (
                    $1, $2, $3, $4,
                    NOW(), CURRENT_DATE + 3, 'DRAFT',
                    ARRAY['PRICE_DISCOUNT'],
                    'طلب خصم 150,000 ر.س (7.5%) من سعر الطرح (2.0M) مقابل الدفع الفوري كاش',
                    'المشتري جاد والملاءة المالية نقدية كاش معتمد وسداد فوري'
                )
            """, offer_id, opp_id, unit_id, offer_amount)
            
            # 3. Complete task-21304
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_OFFER_SUBMIT
            offer_submit_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_OFFER_SUBMIT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )
            
            # 5. Log activity
            act_id_vr = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, customer_id, lead_id, opportunity_id, task_id, user_id,
                    activity_type_id, template_id, subject, description, status, outcome, completed_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-4', 'ACT_VIEWING_REPORT', 'المعاينة — تقييم الزيارة وطلب تقديم عرض مالي',
                    'تمت الزيارة الميدانية الإضافية بنجاح ونالت الفيلا U-ST2-7bb87bca الإعجاب، والعميل جاهز بتقديم سوم مالي 1,850,000 ر.س',
                    'COMPLETED', 'INTERESTED', NOW()
                )
            """, act_id_vr, customer_id, lead_id, opp_id, task_id, agent_id)
            
        snap18 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 18,
            'title': 'المعاينة — تقييم الزيارة الإضافية وتقديم السوم المالي (1,850,000 ر.س)',
            'task_id': task_id,
            'template_id': 'TASK_VIEWING_REPORT',
            'chosen_outcome': 'INTERESTED',
            'action_desc': f'توثيق رغبة العميل بشراء الفيلا U-ST2-7bb87bca وتقديم سوم 1.85 مليون ر.س ({offer_id}) بخصم 7.5% وترقية الصفقة لـ NEGOTIATION وتوليد مهمة تقديم العرض',
            'snapshot': snap18
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_18_COMPLETED: offer_id={offer_id}, next_task_id={offer_submit_task['task_id']}")
        return offer_submit_task
    finally:
        await conn.close()

async def step19_submit_for_approval():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        manager_id = session['manager_id']
        agent_id = 'user-27'
        task_id = 'task-21305'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        offer_amount = 1850000.00
        earnest_money = offer_amount * 0.05 # 92,500.00 SAR
        
        async with conn.transaction():
            # 1. Update offer status to PENDING_APPROVAL
            await conn.execute("""
                UPDATE offers
                SET status = 'PENDING_APPROVAL'
                WHERE offer_id = $1
            """, offer_id)
            
            # 2. Issue Document: Formal Offer Draft
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "offer_id": offer_id,
                "unit_number": "U-ST2-7bb87bca",
                "offer_amount": offer_amount,
                "customer_name": "Fahad AboYazeed",
                "earnest_money": earnest_money,
                "discount_percentage": 7.5
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, 'document_type-16', $6, $7, $8,
                    1, CURRENT_DATE, 'ACTIVE', 'عرض سعر رسمي مشروط للفيلا U-ST2-7bb87bca بمبلغ 1,850,000.00 ريال',
                    $9::jsonb, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id,
               f"عرض_شراء_رسمي_مشروط_للوحدة_U-ST2-7bb87bca_{offer_id}.pdf",
               f"hash-offer-{doc_id}",
               f"s3://recrm-docs/offers/{doc_id}.pdf",
               doc_meta)
            
            # 3. Complete task-21305
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_OFFER_MANAGER_APPROVAL
            mgr_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_OFFER_MANAGER_APPROVAL",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=manager_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=4)
            )
            
            # 5. Log activity
            act_id_sub = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_OFFER_SUBMIT',
                    'تصعيد العرض لاعتماد مدير الفرع (خصم استثنائي 7.5%)',
                    'تم تصعيد العرض لمراجعة مدير المبيعات لكون الخصم 7.5% يتجاوز الصلاحية المباشرة للوسيط',
                    'COMPLETED', 'REQUIRES_APPROVAL', NOW(), NOW()
                )
            """, act_id_sub, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap19 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 19,
            'title': 'العرض — صياغة العرض المشروط وتصعيده لاعتماد مدير الفرع',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_SUBMIT',
            'chosen_outcome': 'REQUIRES_APPROVAL',
            'action_desc': f'صياغة العرض المالي ({offer_id}) وتوثيق المستند ({doc_id}) وتصعيده لمدير الفرع معاذ النمري لتجاوز الخصم 5%',
            'snapshot': snap19
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_19_COMPLETED: doc_id={doc_id}, next_task_id={mgr_task['task_id']}")
        return mgr_task
    finally:
        await conn.close()

async def step20_manager_approve():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        manager_id = session['manager_id']
        agent_id = 'user-27'
        task_id = 'task-21306'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        
        async with conn.transaction():
            # 1. Update offer status to MANAGER_APPROVED
            await conn.execute("""
                UPDATE offers
                SET status = 'MANAGER_APPROVED',
                    approval_justification = 'موافقة مدير الفرع بناءً على الملاءة التمويلية العالية للعميل وسرعة السداد النقدي الكاش'
                WHERE offer_id = $1
            """, offer_id)
            
            # 2. Complete task-21306
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 3. Spawn TASK_OFFER_FOLLOWUP for agent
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
            
            # 4. Log activity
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
                    'تمت الموافقة من مدير الفرع معاذ النمري على شروط العرض بناء على الجدوى وسرعة السداد النقدي الكاش',
                    'COMPLETED', 'APPROVED', NOW(), NOW()
                )
            """, act_id_mgr, manager_id, customer_id, lead_id, opp_id, task_id)
            
        snap20 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 20,
            'title': 'العرض — اعتماد مدير الفرع للخصم السعري وإحالته للمالك للمتابعة',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_MANAGER_APPROVAL',
            'chosen_outcome': 'APPROVED',
            'action_desc': f'اعتماد مدير الفرع للعرض المشروط ({offer_id}) وتوليد مهمة متابعة رد المالك بمهلة 24 ساعة للوسيطة شهد النمري',
            'snapshot': snap20
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_20_COMPLETED: next_task_id={offer_followup_task['task_id']}")
        return offer_followup_task
    finally:
        await conn.close()

async def step21_owner_counter_offer():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21307'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        counter_amount = 1950000.00
        
        async with conn.transaction():
            # 1. Update offer status to COUNTERED and set counter-offer details
            await conn.execute("""
                UPDATE offers
                SET status = 'COUNTERED',
                    concessions_details = 'المالك يقترح سعراً مضاداً قدره 1,950,000 ر.س كحد أدنى للموافقة على البيع الفوري'
                WHERE offer_id = $1
            """, offer_id)
            
            # 2. Complete task-21307
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 3. Spawn TASK_SALE_NEGOTIATE_CONCESSIONS for agent
            negotiate_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_SALE_NEGOTIATE_CONCESSIONS",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )
            
            # 4. Log activity
            act_id_cnt = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_OFFER_FOLLOWUP',
                    'استلام عرض مالي مضاد من مالك الوحدة (1,950,000 ر.س)',
                    'المالك رفض 1.85 مليون وعرض البيع بـ 1.95 مليون كحد أدنى مع الاستعداد للإفراغ الفوري',
                    'COMPLETED', 'COUNTER_OFFER', NOW(), NOW()
                )
            """, act_id_cnt, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap21 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 21,
            'title': 'العرض — استلام عرض مالي مضاد من المالك (1,950,000 ر.س)',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_FOLLOWUP',
            'chosen_outcome': 'COUNTER_OFFER',
            'action_desc': f'توثيق العرض المضاد من المالك بمبلغ 1,950,000 ر.س وتوليد مهمة التفاوض والوصول لاتفاق تسوية للوسيطة شهد النمري',
            'snapshot': snap21
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_21_COMPLETED: next_task_id={negotiate_task['task_id']}")
        return negotiate_task
    finally:
        await conn.close()

async def step23_prepare_second_offer():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        manager_id = session['manager_id']
        agent_id = 'user-27'
        task_id = 'task-21309'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        offer_amount = 1875000.00
        earnest_money = offer_amount * 0.05 # 93,750.00 SAR
        discount_pct = 6.25
        
        async with conn.transaction():
            # 1. Update offer status to PENDING_APPROVAL and update amount & details
            await conn.execute("""
                UPDATE offers
                SET offer_amount = $1,
                    status = 'PENDING_APPROVAL',
                    concession_types = '{PRICE_DISCOUNT}',
                    concessions_details = 'تقديم سوم ثانٍ من المشتري بمبلغ 1,875,000 ر.س (بخصم 6.25% بمقدار 125,000 ر.س) مع الالتزام بسداد كامل المبلغ نقداً عند الإفراغ وتوفير شيك عربون 5%',
                    approval_justification = 'رفع السوم بمقدار 25,000 ر.س عن السومة السابقة (1,850,000 ر.س) لتقليص الفارق مع طلب المالك (1,950,000 ر.س)، والعميل جاهز للشراء الفوري كاش',
                    valid_until = NOW() + INTERVAL '2 days'
                WHERE offer_id = $2
            """, offer_amount, offer_id)
            
            # 2. Issue Document: Formal Offer Draft (Round 2)
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "offer_id": offer_id,
                "unit_number": "U-ST2-7bb87bca",
                "offer_amount": offer_amount,
                "customer_name": "Fahad AboYazeed",
                "earnest_money": earnest_money,
                "discount_percentage": discount_pct,
                "bid_round": 2
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, 'document_type-16', $6, $7, $8,
                    2, CURRENT_DATE, 'ACTIVE', $9, $10, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id,
               f"مسودة_عرض_شراء_معدل_السومة_الثانية_U-ST2-7bb87bca_{offer_id}.pdf",
               f"hash-offer-{doc_id}",
               f"s3://recrm-docs/offers/{doc_id}.pdf",
               "مسودة عرض الشراء الرسمي المعدل (السومة الثانية 1,875,000 ر.س)",
               doc_meta)
            
            # 3. Complete task-21309
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_OFFER_MANAGER_APPROVAL
            mgr_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_OFFER_MANAGER_APPROVAL",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=manager_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=4)
            )
            
            # 5. Log activity
            act_id_sub = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_OFFER_PREPARE',
                    'إعداد ورفع العرض المالي المعدل (السوم الثاني: 1,875,000 ر.س)',
                    'تم رفع السوم الثاني من المشتري بمبلغ 1,875,000 ر.س بخصم 6.25% لاعتماد مدير الفرع قبل إعادة رفعه للمالك',
                    'COMPLETED', 'REQUIRES_APPROVAL', NOW(), NOW()
                )
            """, act_id_sub, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap23 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 23,
            'title': 'العرض — إعداد ورفع العرض المالي المعدل (السوم الثاني: 1,875,000 ر.س) لاعتماد الإدارة',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_PREPARE',
            'chosen_outcome': 'REQUIRES_APPROVAL',
            'action_desc': f'صياغة العرض المالي المعدل ({offer_id}) بمبلغ 1,875,000 ر.س وتوثيق المستند ({doc_id}) وتصعيده لمدير الفرع نواف الزهراني لتجاوز الخصم 5% (6.25%)',
            'snapshot': snap23
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_23_COMPLETED: doc_id={doc_id}, next_task_id={mgr_task['task_id']}")
        return mgr_task
    finally:
        await conn.close()

async def step24_manager_approve_second_offer():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        manager_id = session['manager_id']
        agent_id = 'user-27'
        task_id = 'task-21310'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        
        async with conn.transaction():
            # 1. Update offer status to MANAGER_APPROVED
            await conn.execute("""
                UPDATE offers
                SET status = 'MANAGER_APPROVED',
                    approval_justification = 'موافقة مدير الفرع نواف الزهراني على السوم الثاني (1,875,000 ر.س) بناء على الملاءة المالية وسرعة الإفراغ الكاش'
                WHERE offer_id = $1
            """, offer_id)
            
            # 2. Complete task-21310
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 3. Spawn TASK_OFFER_FOLLOWUP for agent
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
            
            # 4. Log activity
            act_id_mgr = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_OFFER_MANAGER_APPROVAL',
                    'اعتماد مدير الفرع للسوم الثاني (1,875,000 ر.س)',
                    'تمت الموافقة من مدير الفرع نواف الزهراني على السوم الثاني 1,875,000 ر.س وتوجيه العرض للوسيطة شهد النمري لعرضه على المالك',
                    'COMPLETED', 'APPROVED', NOW(), NOW()
                )
            """, act_id_mgr, manager_id, customer_id, lead_id, opp_id, task_id)
            
        snap24 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 24,
            'title': 'العرض — اعتماد مدير الفرع للسوم الثاني (1,875,000 ر.س) وإحالته لمتابعة رد المالك',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_MANAGER_APPROVAL',
            'chosen_outcome': 'APPROVED',
            'action_desc': f'اعتماد مدير الفرع نواف الزهراني للعرض المعدل ({offer_id}) وتوليد مهمة متابعة رد المالك بمهلة 24 ساعة للوسيطة شهد النمري',
            'snapshot': snap24
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_24_COMPLETED: next_task_id={offer_followup_task['task_id']}")
        return offer_followup_task
    finally:
        await conn.close()

async def step25_offer_accepted():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21311'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        offer_id = 'offer-996'
        final_price = 1875000.00
        earnest_money = final_price * 0.05 # 93,750.00 SAR
        
        async with conn.transaction():
            # 1. Update offer status to ACCEPTED
            await conn.execute("""
                UPDATE offers
                SET status = 'ACCEPTED'
                WHERE offer_id = $1
            """, offer_id)
            
            # 2. Advance Opportunity stage to RESERVATION & update expected_value
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'RESERVATION',
                    expected_value = $1,
                    updated_at = NOW()
                WHERE opportunity_id = $2
            """, final_price, opp_id)
            
            # 3. Update offered_price in opportunity_units
            await conn.execute("""
                UPDATE opportunity_units
                SET offered_price = $1
                WHERE opportunity_id = $2 AND unit_id = $3
            """, final_price, opp_id, unit_id)
            
            # 4. Issue Document: Offer Decision Notice (document_type-17)
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "offer_id": offer_id,
                "unit_number": "U-ST2-7bb87bca",
                "agreed_amount": final_price,
                "customer_name": "Fahad AboYazeed",
                "earnest_money": earnest_money,
                "decision": "ACCEPTED"
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, 'document_type-17', $6, $7, $8,
                    1, CURRENT_DATE, 'ACTIVE', $9, $10, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id,
               f"إشعار_قبول_العرض_المالي_واتفاق_الشراء_U-ST2-7bb87bca_{offer_id}.pdf",
               f"hash-decision-{doc_id}",
               f"s3://recrm-docs/decisions/{doc_id}.pdf",
               "إشعار موافقة وقبول مالك الوحدة على العرض المالي بمبلغ 1,875,000 ر.س والبدء بإجراءات الحجز",
               doc_meta)
            
            # 5. Complete task-21311
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 6. Spawn TASK_RESERVATION_VERIFY_AVAILABILITY
            res_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_RESERVATION_VERIFY_AVAILABILITY",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=2)
            )
            
            # 7. Log activity
            act_id_acc = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_OFFER_FOLLOWUP',
                    'متابعة العرض — توثيق قبول المالك رسمياً لمبلغ 1,875,000 ر.س',
                    'أبدى مالك الوحدة موافقته وقبوله الرسمي للسوم الثاني بمبلغ 1,875,000 ر.س نقداً، وتمت ترقية الصفقة لمرحلة الحجز وقفل العقار',
                    'COMPLETED', 'OFFER_ACCEPTED', NOW(), NOW()
                )
            """, act_id_acc, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap25 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 25,
            'title': 'العرض — توثيق قبول المالك الرسمي للسعر (1,875,000 ر.س) وترقية الصفقة للحجز',
            'task_id': task_id,
            'template_id': 'TASK_OFFER_FOLLOWUP',
            'chosen_outcome': 'OFFER_ACCEPTED',
            'action_desc': f'قبول المالك للعرض ({offer_id}) وتوثيق المستند ({doc_id}) وترقية الصفقة إلى RESERVATION وتوليد مهمة التحقق من جاهزية الوحدة وسداد العربون للوسيطة شهد النمري',
            'snapshot': snap25
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_25_COMPLETED: doc_id={doc_id}, next_task_id={res_task['task_id']}")
        return res_task
    finally:
        await conn.close()

async def step26_verify_availability_lock():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21312'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        final_price = 1875000.00
        earnest_amount = final_price * 0.05 # 93,750.00 SAR
        expires_48h = datetime.now(timezone.utc) + timedelta(hours=48)
        
        async with conn.transaction():
            # 1. Lock unit status in inventory to RESERVED
            await conn.execute("""
                UPDATE units
                SET status = 'RESERVED', updated_at = NOW()
                WHERE unit_id = $1
            """, unit_id)
            
            # 2. Log unit status change
            ush_seq = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
            ush_id = f"ush-{ush_seq}"
            await conn.execute("""
                INSERT INTO unit_status_history (
                    unit_status_history_id, unit_id, old_status, new_status,
                    changed_by_user_id, reason, changed_at
                ) VALUES (
                    $1, $2, 'AVAILABLE', 'RESERVED',
                    $3, 'قفل الوحدة لحجز العميل فهد أبو يزيد وسداد العربون', NOW()
                )
            """, ush_id, unit_id, agent_id)
            
            # 3. Create Reservation record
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
            
            # 4. Complete task-21312
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 5. Spawn TASK_RESERVATION_DEPOSIT_FOLLOWUP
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
            
            # 6. Log activity
            act_id_res = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_RESERVATION_VERIFY_AVAILABILITY',
                    'الحجز — التحقق من جاهزية وتوفر الوحدة وقفل المخزون',
                    'تم التحقق من جاهزية الفيلا وخلوها من أي ارتباطات سابقة، وقفل حالتها إلى RESERVED وإنشاء الحجز الرسمي وتوليد مهمة سداد العربون',
                    'COMPLETED', 'AVAILABLE', NOW(), NOW()
                )
            """, act_id_res, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap26 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 26,
            'title': 'الحجز — التحقق من جاهزية الوحدة وقفلها بالمخزون وإنشاء الحجز الرسمي',
            'task_id': task_id,
            'template_id': 'TASK_RESERVATION_VERIFY_AVAILABILITY',
            'chosen_outcome': 'AVAILABLE',
            'action_desc': f'تأكيد جاهزية الفيلا وقفل حالتها في المخزون (RESERVED) وإنشاء سجل الحجز ({res_no}) بمبلغ عربون 93,750 ر.س وتوليد مهمة متابعة سداد وتدقيق العربون للوسيطة شهد النمري',
            'snapshot': snap26
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_26_COMPLETED: res_id={res_id}, res_no={res_no}, next_task_id={deposit_task['task_id']}")
        return deposit_task
    finally:
        await conn.close()

async def step27_deposit_verified():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21313'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        final_price = 1875000.00
        earnest_amount = final_price * 0.05 # 93,750.00 SAR
        res_id = 'res-1136'
        res_no = 'RES-001136'
        receipt_no = 'RV-2026-1136'
        
        async with conn.transaction():
            # 1. Update reservation to CONFIRMED and record receipt & payment details
            await conn.execute("""
                UPDATE reservations
                SET status = 'CONFIRMED',
                    deposit_paid_at = NOW(),
                    payment_method = 'BANK_TRANSFER',
                    payment_ref = 'DEP-VERIFIED-CUSTOM-1136',
                    receipt_number = $1
                WHERE reservation_id = $2
            """, receipt_no, res_id)
            
            # 2. Issue Document: Payment Receipt (document_type-4)
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "reservation_number": res_no,
                "receipt_number": receipt_no,
                "unit_number": "U-ST2-7bb87bca",
                "deposit_amount": earnest_amount,
                "customer_name": "Fahad AboYazeed",
                "payment_method": "BANK_TRANSFER",
                "payment_ref": "DEP-VERIFIED-CUSTOM-1136",
                "statutory_deposit_cap": "5%"
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, 'document_type-4', $6, $7, $8,
                    1, CURRENT_DATE, 'ACTIVE', $9, $10, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id,
               f"سند_قبض_عربون_حجز_{res_no}_{receipt_no}.pdf",
               f"hash-receipt-{doc_id}",
               f"s3://recrm-docs/receipts/{doc_id}.pdf",
               f"سند قبض رسمي لعربون حجز الوحدة U-ST2-7bb87bca بمبلغ {earnest_amount:,.2f} ريال",
               doc_meta)
            
            # 3. Complete task-21313
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 4. Spawn TASK_CONTRACT_DRAFT
            contract_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_DRAFT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=24)
            )
            
            # 5. Log activity
            act_id_rec = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_RESERVATION_DEPOSIT_FOLLOWUP',
                    'الحجز — استلام وتدقيق العربون المالي وإصدار سند القبض',
                    'تم التحقق من إيداع شيك / حوالة العربون بمبلغ 93,750 ر.س (5%) وإصدار سند القبض RV-2026-1136 وتأكيد الحجز رسمياً',
                    'COMPLETED', 'DEPOSIT_VERIFIED', NOW(), NOW()
                )
            """, act_id_rec, agent_id, customer_id, lead_id, opp_id, task_id)
            
        snap27 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 27,
            'title': 'الحجز — تدقيق واستلام العربون المالي وإصدار سند القبض الرسمي',
            'task_id': task_id,
            'template_id': 'TASK_RESERVATION_DEPOSIT_FOLLOWUP',
            'chosen_outcome': 'DEPOSIT_VERIFIED',
            'action_desc': f'تأكيد استلام وتدقيق العربون (93,750 ر.س) وإصدار سند القبض ({receipt_no}) وتوثيق المستند ({doc_id}) وتوليد مهمة صياغة عقد البيع الرسمي للوسيطة شهد النمري',
            'snapshot': snap27
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_27_COMPLETED: receipt_no={receipt_no}, doc_id={doc_id}, next_task_id={contract_task['task_id']}")
        return contract_task
    finally:
        await conn.close()

async def step28_draft_contract():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        legal_user = 'user-51'
        task_id = 'task-21314'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        res_id = 'res-1136'
        final_price = 1875000.00
        earnest_deposit = 93750.00
        remaining_balance = final_price - earnest_deposit
        
        async with conn.transaction():
            # 1. Create contract in DRAFT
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
            """, con_id, con_no, res_id, lead_id, opp_id, final_price)
            
            # 2. Advance Opportunity stage to CONTRACT
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'CONTRACT', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # 3. Issue Document: Sale Contract Draft (document_type-2)
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "contract_id": con_id,
                "contract_number": con_no,
                "unit_number": "U-ST2-7bb87bca",
                "customer_name": "Fahad AboYazeed",
                "contract_value": final_price,
                "earnest_deposit_paid": earnest_deposit,
                "remaining_balance": remaining_balance,
                "payment_terms": "سداد نقدي كاش فوري عند الإفراغ"
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-2', $7, $8, $9,
                    1, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id, con_id,
               f"مسودة_عقد_بيع_رسمي_مبدئي_{con_no}_{unit_id}.pdf",
               f"hash-contract-{doc_id}",
               f"s3://recrm-docs/contracts/{doc_id}.pdf",
               f"مسودة عقد بيع نهائي للفيلا U-ST2-7bb87bca بمبلغ {final_price:,.2f} ريال",
               doc_meta)
            
            # 4. Complete task-21314
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 5. Spawn TASK_CONTRACT_INTERNAL_REVIEW (Legal)
            legal_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_INTERNAL_REVIEW",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=legal_user,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=24)
            )
            
            # 6. Log activity
            act_id_con = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_CONTRACT_DRAFT',
                    'العقد — إعداد مسودة عقد البيع وإحالتها للمراجعة القانونية',
                    'تم إعداد مسودة عقد البيع الرسمي رقم ' || $7 || ' بمبلغ 1,875,000 ر.س وإحالتها للإدارة القانونية للتدقيق والاعتماد الداخلي',
                    'COMPLETED', 'SUBMITTED', NOW(), NOW()
                )
            """, act_id_con, agent_id, customer_id, lead_id, opp_id, task_id, con_no)
            
        session['contract_id'] = con_id
        session['contract_number'] = con_no
        snap28 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 28,
            'title': 'العقد — صياغة وإعداد مسودة العقد الرسمي وإحالتها للمراجعة القانونية',
            'task_id': task_id,
            'template_id': 'TASK_CONTRACT_DRAFT',
            'chosen_outcome': 'SUBMITTED',
            'action_desc': f'إنشاء مسودة العقد الرسمي ({con_no}) بمبلغ 1,875,000 ر.س وتوثيق المستند ({doc_id}) وترقية الصفقة إلى CONTRACT وتوليد مهمة التدقيق والاعتماد للإدارة القانونية',
            'snapshot': snap28
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_28_COMPLETED: con_id={con_id}, con_no={con_no}, doc_id={doc_id}, next_task_id={legal_task['task_id']}")
        return legal_task
    finally:
        await conn.close()

async def step29_legal_approve_contract():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        legal_user = 'user-51'
        task_id = 'task-21315'
        opp_id = session['opportunity_id']
        con_id = session['contract_id']
        con_no = session['contract_number']
        
        async with conn.transaction():
            # 1. Update contract to PENDING_SIGNATURE
            await conn.execute("""
                UPDATE contracts
                SET status = 'PENDING_SIGNATURE'
                WHERE contract_id = $1
            """, con_id)
            
            # 2. Complete task-21315
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 3. Spawn TASK_CONTRACT_SIGNATURE
            sign_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_SIGNATURE",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=48)
            )
            
            # 4. Log activity
            act_id_leg = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_CONTRACT_INTERNAL_REVIEW',
                    'العقد — الاعتماد القانوني لمسودة العقد وتجهيزه للتوقيع',
                    'تمت المراجعة والتدقيق القانوني لمسودة عقد البيع رقم ' || $7 || ' واعتمادها رسمياً للتوقيع والإفراغ العقاري',
                    'COMPLETED', 'APPROVED', NOW(), NOW()
                )
            """, act_id_leg, legal_user, customer_id, lead_id, opp_id, task_id, con_no)
            
        snap29 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 29,
            'title': 'العقد — المراجعة والاعتماد القانوني لمسودة العقد الداخلي',
            'task_id': task_id,
            'template_id': 'TASK_CONTRACT_INTERNAL_REVIEW',
            'chosen_outcome': 'APPROVED',
            'action_desc': f'اعتماد مسودة العقد ({con_no}) قانونياً وتحديث حالتها إلى PENDING_SIGNATURE وتوليد مهمة توقيع العقد والإفراغ للوسيطة شهد النمري',
            'snapshot': snap29
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_29_COMPLETED: next_task_id={sign_task['task_id']}")
        return sign_task
    finally:
        await conn.close()

async def step30_sign_contract_activate():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        pm_user = 'user-4'
        task_id = 'task-21316'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        con_id = session['contract_id']
        con_no = session['contract_number']
        res_id = 'res-1136'
        final_price = 1875000.00
        earnest_deposit = 93750.00
        remaining_balance = final_price - earnest_deposit
        
        async with conn.transaction():
            # 1. Update contract to ACTIVE & signed_at
            await conn.execute("""
                UPDATE contracts
                SET status = 'ACTIVE', signed_at = NOW()
                WHERE contract_id = $1
            """, con_id)
            
            # 2. Update reservation to CONVERTED
            await conn.execute("""
                UPDATE reservations
                SET status = 'CONVERTED'
                WHERE reservation_id = $1
            """, res_id)
            
            # 3. Update unit to SOLD
            await conn.execute("""
                UPDATE units
                SET status = 'SOLD', updated_at = NOW()
                WHERE unit_id = $1
            """, unit_id)
            
            # 4. Log unit status history (RESERVED -> SOLD)
            ush_seq = await conn.fetchval("SELECT nextval('seq_unit_status_history_id')")
            ush_id = f"ush-{ush_seq}"
            await conn.execute("""
                INSERT INTO unit_status_history (
                    unit_status_history_id, unit_id, old_status, new_status,
                    changed_by_user_id, reason, changed_at
                ) VALUES (
                    $1, $2, 'RESERVED', 'SOLD',
                    $3, 'إتمام بيع الوحدة رسمياً بموجب عقد البيع المعتمد ' || $4, NOW()
                )
            """, ush_id, unit_id, agent_id, con_no)
            
            # 5. Advance Opportunity stage to WON
            await conn.execute("""
                UPDATE opportunities
                SET stage = 'WON', updated_at = NOW()
                WHERE opportunity_id = $1
            """, opp_id)
            
            # 6. Generate Payments (Earnest paid + Remaining balance)
            pay_seq1 = await conn.fetchval("SELECT nextval('seq_payments_id')")
            pay_id1 = f"pay-{pay_seq1}"
            pay_ref1 = f"PAY-{pay_seq1:06d}"
            await conn.execute("""
                INSERT INTO payments (
                    payment_id, contract_id, payment_reference, amount_due, amount_paid,
                    due_date, paid_at, status, method, notes
                ) VALUES (
                    $1, $2, $3, $4, $4,
                    CURRENT_DATE, NOW(), 'PAID', 'BANK_TRANSFER', 'الدفعة الأولى المقدمة (العربون 5%)'
                )
            """, pay_id1, con_id, pay_ref1, earnest_deposit)
            
            pay_seq2 = await conn.fetchval("SELECT nextval('seq_payments_id')")
            pay_id2 = f"pay-{pay_seq2}"
            pay_ref2 = f"PAY-{pay_seq2:06d}"
            await conn.execute("""
                INSERT INTO payments (
                    payment_id, contract_id, payment_reference, amount_due, amount_paid,
                    due_date, paid_at, status, method, notes
                ) VALUES (
                    $1, $2, $3, $4, 0.00,
                    CURRENT_DATE + 30, NULL, 'DUE', NULL, 'المتبقي من ثمن العقار عند الإفراغ النهائي'
                )
            """, pay_id2, con_id, pay_ref2, remaining_balance)
            
            # 7. Issue Document: Signed Sale Contract (document_type-2)
            doc_seq = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id = f"document-{doc_seq}"
            doc_meta = json.dumps({
                "contract_id": con_id,
                "contract_number": con_no,
                "unit_number": "U-ST2-7bb87bca",
                "customer_name": "Fahad AboYazeed",
                "contract_value": final_price,
                "status": "SIGNED_ACTIVE",
                "deed_transfer_status": "READY_FOR_NOTARY"
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-2', $7, $8, $9,
                    2, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id, customer_id, lead_id, opp_id, unit_id, con_id,
               f"عقد_بيع_نهائي_موثق_{con_no}_{unit_id}.pdf",
               f"hash-signed-contract-{doc_id}",
               f"s3://recrm-docs/contracts/{doc_id}.pdf",
               f"عقد بيع نهائي موثق وموقع لكافة الأطراف للفيلا U-ST2-7bb87bca بمبلغ {final_price:,.2f} ريال",
               doc_meta)
            
            # 8. Complete task-21316
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 9. Spawn Handover task & Collect Fees task
            handover_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_CONTRACT_HANDOVER",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=pm_user,
                priority="HIGH"
            )
            
            collect_fees_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_COLLECT_SAUDI_FEES",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH"
            )
            
            # 10. Log activity
            act_id_sgn = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_CONTRACT_SIGNATURE',
                    'العقد — توقيع العقد الرسمي وتفعيله وإفراغ الوحدة',
                    'تم اكتمال توقيع عقد البيع ' || $7 || ' بين المالك والمشتري بمبلغ 1,875,000 ر.س، وتحويل حالة العقار إلى SOLD وإطلاق مسارات الرسوم والتسليم',
                    'COMPLETED', 'SIGNED', NOW(), NOW()
                )
            """, act_id_sgn, agent_id, customer_id, lead_id, opp_id, task_id, con_no)
            
        session['handover_task_id'] = handover_task['task_id']
        session['collect_fees_task_id'] = collect_fees_task['task_id']
        snap30 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 30,
            'title': 'العقد — توقيع وتفعيل العقد الرسمي وتحويل العقار لمباع (SOLD)',
            'task_id': task_id,
            'template_id': 'TASK_CONTRACT_SIGNATURE',
            'chosen_outcome': 'SIGNED',
            'action_desc': f'اكتمال توقيع العقد ({con_no}) وترقية الصفقة لـ WON وتحويل حالة العقار إلى مباع (SOLD) وتوليد جدول الأقساط ({pay_ref1}, {pay_ref2}) ومهمتي التسليم والفوترة الرسمية',
            'snapshot': snap30
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_30_COMPLETED: doc_id={doc_id}, handover_task={handover_task['task_id']}, collect_fees_task={collect_fees_task['task_id']}")
        return handover_task, collect_fees_task
    finally:
        await conn.close()

async def step31_collect_saudi_fees():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        task_id = 'task-21318'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        con_id = session['contract_id']
        final_price = 1875000.00
        
        # Statutory calculations
        brokerage_fee = final_price * 0.025 # 46,875.00 SAR (2.5%)
        vat_brokerage = brokerage_fee * 0.15 # 7,031.25 SAR (15% VAT)
        total_customer_inv = brokerage_fee + vat_brokerage # 53,906.25 SAR
        rett_fee = final_price * 0.05 # 93,750.00 SAR (5% RETT)
        
        async with conn.transaction():
            # Get owner_id
            owner_id = await conn.fetchval("SELECT owner_customer_id FROM units WHERE unit_id = $1", unit_id) or customer_id
            
            # 1. Invoice 1: Customer Invoice (Brokerage 2.5% + 15% VAT)
            inv_seq1 = await conn.fetchval("SELECT nextval('seq_invoices_id')")
            inv_id1 = f"inv-{inv_seq1}"
            inv_no1 = f"INV-202611-{inv_seq1:04d}-CUST"
            items_cust = json.dumps([{
                "item_ar": "عمولة وسعي وساطة عقارية نظامية (2.5%)",
                "item_en": "Statutory Brokerage Fee (2.5%)",
                "amount": float(brokerage_fee),
                "vat_rate": 15.0,
                "vat_amount": float(vat_brokerage),
                "total": float(total_customer_inv)
            }], ensure_ascii=False)
            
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
                    CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'SADAD-FEES-CUSTOM',
                    'فاتورة عمولة وسعي الوساطة العقارية للعميل فهد أبو يزيد',
                    $11::jsonb, NOW(), NOW()
                )
            """, inv_id1, inv_no1, customer_id, con_id, opp_id, unit_id, lead_id,
                 brokerage_fee, vat_brokerage, total_customer_inv, items_cust)
            
            # 2. Invoice 2: Owner Invoice (5% RETT - Real Estate Transaction Tax)
            inv_seq2 = await conn.fetchval("SELECT nextval('seq_invoices_id')")
            inv_id2 = f"inv-{inv_seq2}"
            inv_no2 = f"INV-202611-{inv_seq2:04d}-OWNR"
            items_ownr = json.dumps([{
                "item_ar": "ضريبة التصرفات العقارية (5% — ZATCA)",
                "item_en": "Real Estate Transaction Tax (RETT 5%)",
                "amount": float(rett_fee),
                "vat_rate": 0.0,
                "vat_amount": 0.0,
                "total": float(rett_fee)
            }], ensure_ascii=False)
            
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
                    CURRENT_DATE + 7, NOW(), 'BANK_TRANSFER', 'ZATCA-RETT-CUSTOM',
                    'فاتورة ضريبة التصرفات العقارية (5% هيئة الزكاة والضريبة والجمارك)',
                    $9::jsonb, NOW(), NOW()
                )
            """, inv_id2, inv_no2, owner_id, con_id, opp_id, unit_id, lead_id,
                 rett_fee, items_ownr)
            
            # 3. Documents for invoices
            doc_seq1 = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id1 = f"document-{doc_seq1}"
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-7', $7, $8, $9,
                    1, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id1, customer_id, lead_id, opp_id, unit_id, con_id,
               f"فاتورة_ضريبية_سعي_وساطة_{inv_no1}.pdf",
               f"hash-inv-{doc_id1}",
               f"s3://recrm-docs/invoices/{doc_id1}.pdf",
               f"فاتورة ضريبية رسمية لسعي الوساطة العقارية بمبلغ {total_customer_inv:,.2f} ريال",
               items_cust)
            
            doc_seq2 = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id2 = f"document-{doc_seq2}"
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-19', $7, $8, $9,
                    1, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id2, owner_id, lead_id, opp_id, unit_id, con_id,
               f"شهادة_سداد_ضريبة_التصرفات_العقارية_{inv_no2}.pdf",
               f"hash-rett-{doc_id2}",
               f"s3://recrm-docs/tax/{doc_id2}.pdf",
               f"شهادة سداد ضريبة التصرفات العقارية (RETT 5%) بمبلغ {rett_fee:,.2f} ريال",
               items_ownr)
            
            # 4. Complete task-21318
            await conn.execute("""
                UPDATE tasks
                SET status = 'COMPLETED', completed_at = NOW()
                WHERE task_id = $1
            """, task_id)
            
            # 5. Spawn TASK_COMMISSION_SETTLEMENT
            comm_settle_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_COMMISSION_SETTLEMENT",
                lead_id=lead_id,
                opportunity_id=opp_id,
                customer_id=customer_id,
                assigned_user_id=agent_id,
                priority="HIGH",
                custom_due_at=datetime.now(timezone.utc) + timedelta(hours=48)
            )
            
            # 6. Log activity
            act_id_fee = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_COLLECT_SAUDI_FEES',
                    'المالية — تحصيل وتدقيق الرسوم والضرائب النظامية',
                    'تم إصدار وسداد فاتورة سعي الوساطة شاملة الضريبة (' || $7 || ' ر.س) وفاتورة ضريبة التصرفات العقارية (' || $8 || ' ر.س) وتوليد مهمة صرف العمولة',
                    'COMPLETED', 'FEES_COLLECTED', NOW(), NOW()
                )
            """, act_id_fee, agent_id, customer_id, lead_id, opp_id, task_id,
               f"{total_customer_inv:,.2f}", f"{rett_fee:,.2f}")
            
        session['customer_invoice_id'] = inv_id1
        session['owner_invoice_id'] = inv_id2
        session['comm_settle_task_id'] = comm_settle_task['task_id']
        snap31 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 31,
            'title': 'المالية — تحصيل وتدقيق الرسوم والضرائب النظامية (سعي + ضريبة + تصرفات)',
            'task_id': task_id,
            'template_id': 'TASK_COLLECT_SAUDI_FEES',
            'chosen_outcome': 'FEES_COLLECTED',
            'action_desc': f'إصدار وسداد فاتورة سعي الوساطة ({inv_no1}) بمبلغ 53,906.25 ر.س وفاتورة ضريبة التصرفات ({inv_no2}) بمبلغ 93,750 ر.س وتوليد مهمة صرف عمولة الوسيط',
            'snapshot': snap31
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_31_COMPLETED: inv_cust={inv_no1}, inv_ownr={inv_no2}, next_comm_task={comm_settle_task['task_id']}")
        return comm_settle_task
    finally:
        await conn.close()

async def step32_commission_handover_closed_won():
    conn = await asyncpg.connect(DB_URI)
    try:
        with open(SESSION_FILE, 'r', encoding='utf-8') as f:
            session = json.load(f)
            
        lead_id = session['lead_id']
        customer_id = session['customer_id']
        agent_id = 'user-27'
        pm_user = 'user-4'
        comm_task_id = 'task-21319'
        handover_task_id = 'task-21317'
        opp_id = session['opportunity_id']
        unit_id = session['unit_id']
        con_id = session['contract_id']
        con_no = session['contract_number']
        final_price = 1875000.00
        brokerage_fee = final_price * 0.025 # 46,875.00 SAR
        vat_brokerage = brokerage_fee * 0.15 # 7,031.25 SAR
        agent_rate = 30.00 # 30%
        comm_amount = brokerage_fee * (agent_rate / 100.0) # 14,062.50 SAR
        
        async with conn.transaction():
            # 1. Insert Commission record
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
                    'نسبة عمولة 30.0% من صافي سعي المكتب (46,875.00 ر.س) بعد استبعاد ضريبة القيمة المضافة والرسوم الحكومية.'
                )
            """, comm_id, con_id, agent_id, final_price, brokerage_fee, vat_brokerage, agent_rate, comm_amount)
            
            # 2. Issue Commission Settlement Document (document_type-20)
            doc_seq_comm = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id_comm = f"document-{doc_seq_comm}"
            doc_meta_comm = json.dumps({
                "commission_id": comm_id,
                "contract_id": con_id,
                "contract_number": con_no,
                "agent_name": "Shahad Alnemari",
                "commission_rate": "30%",
                "commission_amount": comm_amount,
                "status": "PAID"
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-20', $7, $8, $9,
                    1, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id_comm, customer_id, lead_id, opp_id, unit_id, con_id,
               f"مسير_مطابقة_واستحقاق_عمولة_الوسيط_{comm_id}_{agent_id}.pdf",
               f"hash-comm-{doc_id_comm}",
               f"s3://recrm-docs/commissions/{doc_id_comm}.pdf",
               f"مسير استحقاق وصرف عمولة الوسيطة شهد النمري بمبلغ {comm_amount:,.2f} ريال",
               doc_meta_comm)
            
            # 3. Issue Handover Document (document_type-12 / Handover Protocol)
            doc_seq_hnd = await conn.fetchval("SELECT nextval('seq_documents_id')")
            doc_id_hnd = f"document-{doc_seq_hnd}"
            doc_meta_hnd = json.dumps({
                "contract_number": con_no,
                "unit_number": "U-ST2-7bb87bca",
                "customer_name": "Fahad AboYazeed",
                "handover_status": "COMPLETED",
                "keys_delivered": True,
                "inspection_passed": True
            }, ensure_ascii=False)
            
            await conn.execute("""
                INSERT INTO documents (
                    document_id, organization_id, customer_id, lead_id, opportunity_id,
                    unit_id, contract_id, document_type_id, file_name, file_hash, storage_uri,
                    version_no, issued_at, status, notes, metadata, created_at
                ) VALUES (
                    $1, 'organization-1', $2, $3, $4,
                    $5, $6, 'document_type-12', $7, $8, $9,
                    1, CURRENT_DATE, 'ACTIVE', $10, $11, NOW()
                )
            """, doc_id_hnd, customer_id, lead_id, opp_id, unit_id, con_id,
               f"محضر_الفحص_الفني_والتسليم_النهائي_{con_no}_{unit_id}.pdf",
               f"hash-handover-{doc_id_hnd}",
               f"s3://recrm-docs/handover/{doc_id_hnd}.pdf",
               "محضر تسليم واستلام مفاتيح الفيلا والفحص الإنشائي الميداني النهائي",
               doc_meta_hnd)
            
            # 4. Complete tasks: task-21319 & task-21317
            await conn.execute("UPDATE tasks SET status = 'COMPLETED', completed_at = NOW() WHERE task_id = $1", comm_task_id)
            await conn.execute("UPDATE tasks SET status = 'COMPLETED', completed_at = NOW() WHERE task_id = $1", handover_task_id)
            
            # 5. Advance Opportunity stage to CLOSED_WON!
            await conn.execute("UPDATE opportunities SET stage = 'CLOSED_WON', updated_at = NOW() WHERE opportunity_id = $1", opp_id)
            
            # 6. Update Lead to CONVERTED
            await conn.execute("UPDATE leads SET status = 'CONVERTED' WHERE lead_id = $1", lead_id)
            
            # 7. Log activities for both tasks
            act_id_comm = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_COMMISSION_SETTLEMENT',
                    'المالية — صرف عمولة الوسيط وإقفال المستحقات',
                    'تم صرف عمولة الوسيطة شهد النمري بقيمة 14,062.50 ر.س (30% من سعي المكتب) بموجب المسير ' || $7,
                    'COMPLETED', 'COMMISSION_PAID', NOW(), NOW()
                )
            """, act_id_comm, agent_id, customer_id, lead_id, opp_id, comm_task_id, comm_id)
            
            act_id_hnd = await conn.fetchval("SELECT 'activity-' || nextval('seq_activities_id')")
            await conn.execute("""
                INSERT INTO activities (
                    activity_id, user_id, customer_id, lead_id, opportunity_id, task_id,
                    activity_type_id, template_id, subject, description,
                    status, outcome, completed_at, created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6,
                    'activity_type-2', 'TASK_CONTRACT_HANDOVER',
                    'العقد — إتمام الفحص الفني وتسليم مفاتيح العقار',
                    'تم توقيع محضر الاستلام النهائي وتسليم مفاتيح الفيلا U-ST2-7bb87bca للمشتري وإغلاق الصفقة رابحة CLOSED_WON',
                    'COMPLETED', 'HANDOVER_COMPLETED', NOW(), NOW()
                )
            """, act_id_hnd, pm_user, customer_id, lead_id, opp_id, handover_task_id)
            
        session['commission_id'] = comm_id
        session['commission_amount'] = comm_amount
        session['closed_won_at'] = datetime.now(timezone.utc).isoformat()
        snap32 = await take_entity_snapshot(conn, lead_id, customer_id)
        session['steps'].append({
            'step_no': 32,
            'title': 'الإغلاق النهائي — تدقيق وصرف عمولة الوسيط وتسليم العقار وإغلاق الصفقة (CLOSED_WON)',
            'task_id': f"{comm_task_id} & {handover_task_id}",
            'template_id': 'TASK_COMMISSION_SETTLEMENT & TASK_CONTRACT_HANDOVER',
            'chosen_outcome': 'CLOSED_WON',
            'action_desc': f'صرف عمولة الوسيطة شهد النمري بمبلغ 14,062.50 ر.س ({comm_id}) وتوثيق محضر التسليم ({doc_id_hnd}) وإغلاق الصفقة رابحة كـ CLOSED_WON وتحديث الطلب إلى CONVERTED',
            'snapshot': snap32
        })
        
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            
        print(f"STEP_32_COMPLETED: comm_id={comm_id}, opp_stage=CLOSED_WON, total_steps={len(session['steps'])}")
        return comm_id
    finally:
        await conn.close()

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else 'step2'
    if action == 'step2':
        asyncio.run(step2_assign())
    elif action == 'step3':
        asyncio.run(step3_unreachable())
    elif action == 'step4':
        asyncio.run(step4_callback())
    elif action == 'step5':
        asyncio.run(step5_qualify())
    elif action == 'step7':
        asyncio.run(step7_requalify())
    elif action == 'step8':
        asyncio.run(step8_match())
    elif action == 'step10':
        asyncio.run(step10_reschedule_confirm())
    elif action == 'step12':
        asyncio.run(step12_reschedule_confirm())
    elif action == 'step14':
        asyncio.run(step14_match_alternative())
    elif action == 'step15':
        asyncio.run(step15_schedule_alternative())
    elif action == 'step17':
        asyncio.run(step17_schedule_sunday())
    elif action == 'step18':
        asyncio.run(step18_viewing_report_interested())
    elif action == 'step19':
        asyncio.run(step19_submit_for_approval())
    elif action == 'step20':
        asyncio.run(step20_manager_approve())
    elif action == 'step21':
        asyncio.run(step21_owner_counter_offer())
    elif action == 'step23':
        asyncio.run(step23_prepare_second_offer())
    elif action == 'step24':
        asyncio.run(step24_manager_approve_second_offer())
    elif action == 'step25':
        asyncio.run(step25_offer_accepted())
    elif action == 'step26':
        asyncio.run(step26_verify_availability_lock())
    elif action == 'step27':
        asyncio.run(step27_deposit_verified())
    elif action == 'step28':
        asyncio.run(step28_draft_contract())
    elif action == 'step29':
        asyncio.run(step29_legal_approve_contract())
    elif action == 'step30':
        asyncio.run(step30_sign_contract_activate())
    elif action == 'step31':
        asyncio.run(step31_collect_saudi_fees())
    elif action == 'step32':
        asyncio.run(step32_commission_handover_closed_won())

