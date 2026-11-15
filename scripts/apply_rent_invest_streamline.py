import asyncio
import json
import asyncpg

RENT_CONTACT_QUALIFY = {
    "template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",
    "template_type": "TASK",
    "standard_title_ar": "طلب الإيجار — الاتصال الأولي واستكمال التأهيل",
    "standard_title_en": "Rental Lead — First Contact & Qualification",
    "standard_subject_ar": "الاتصال بالعميل واستيفاء معايير وتأهيل متطلبات الإيجار",
    "standard_subject_en": "First contact & rental qualification interview",
    "owner_role": "LEASING_AGENT",
    "default_sla_minutes": 30,
    "escalation_role": "BRANCH_MANAGER",
    "escalation_sla_minutes": 45,
    "next_template_id": "TASK_RENT_MATCH_PROPERTIES",
    "completion_criteria_ar": "الاتصال بالعميل واستيفاء معايير ميزانية الإيجار والمدينة ونوع العقار، أو تحديد موعد متابعة، أو استبعاد الطلب.",
    "completion_criteria_en": "Contact rental lead and record tenancy preferences (budget, city, property type), or schedule follow-up, or disqualify lead.",
    "outcome_transitions": {
        "CONTACTED_QUALIFIED": {
            "next_template_id": "TASK_RENT_MATCH_PROPERTIES",
            "label_ar": "📞 تم الاتصال واستكمال تأهيل الإيجار بنجاح",
            "label_en": "📞 Successfully Connected & Qualified",
            "description_ar": "تم التواصل مع العميل واستيفاء معايير ميزانية الإيجار والمدينة وترقية الطلب للمطابقة العقارية",
            "description_en": "Successfully connected with client, gathered rental qualification criteria, and promoted to property matching",
            "style": "success",
            "requires_fields": "qual",
            "sort_order": 1
        },
        "CALLBACK_REQUESTED": {
            "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
            "label_ar": "⏰ طلب معاودة الاتصال",
            "label_en": "⏰ Callback Requested",
            "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل",
            "description_en": "Specify date and time to follow up and qualify client",
            "style": "info",
            "requires_fields": "callback",
            "sort_order": 2
        },
        "UNREACHABLE": {
            "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
            "label_ar": "📵 تعذر الوصول / لا يوجد رد",
            "label_en": "📵 Unreachable / No Answer",
            "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
            "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
            "style": "info",
            "requires_fields": "callback",
            "sort_order": 3
        },
        "NOT_INTERESTED": {
            "next_template_id": None,
            "label_ar": "🚫 غير مهتم بالاستئجار",
            "label_en": "🚫 Not Interested in Renting",
            "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة العميل",
            "description_en": "Disqualify and close rental lead per client request",
            "style": "danger",
            "requires_fields": None,
            "sort_order": 4
        },
        "INVALID_CONTACT": {
            "next_template_id": None,
            "label_ar": "📵 رقم خاطئ / بيانات غير صالحة",
            "label_en": "📵 Invalid Number / Data",
            "description_ar": "استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً",
            "description_en": "Disqualify lead permanently due to invalid contact details",
            "style": "danger",
            "requires_fields": None,
            "sort_order": 5
        }
    }
}

INVEST_CONTACT_QUALIFY = {
    "template_id": "TASK_INVEST_LEAD_CONTACT_QUALIFY",
    "template_type": "TASK",
    "standard_title_ar": "طلب الاستثمار — الاتصال الأولي واستكمال التأهيل",
    "standard_title_en": "Investment Lead — First Contact & Qualification",
    "standard_subject_ar": "الاتصال بالمستثمر واستيفاء معايير التأهيل والملاءمة المالية",
    "standard_subject_en": "First contact & investor qualification interview",
    "owner_role": "INVESTMENT_ADVISOR",
    "default_sla_minutes": 30,
    "escalation_role": "BRANCH_MANAGER",
    "escalation_sla_minutes": 45,
    "next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES",
    "completion_criteria_ar": "الاتصال بالمستثمر واستيفاء معايير رأس المال المستهدف ونوع الأصول والموقع الجغرافي، أو تحديد موعد متابعة، أو استبعاد الطلب.",
    "completion_criteria_en": "Contact investor and capture investment criteria (capital, asset class, target yield), or schedule follow-up, or disqualify lead.",
    "outcome_transitions": {
        "CONTACTED_QUALIFIED": {
            "next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES",
            "label_ar": "📞 تم الاتصال وتأهيل المستثمر بنجاح",
            "label_en": "📞 Successfully Connected & Qualified",
            "description_ar": "تم التواصل مع المستثمر وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف والعائد",
            "description_en": "Successfully connected with investor, gathered capital readiness, and promoted to objectives session",
            "style": "success",
            "requires_fields": "qual",
            "sort_order": 1
        },
        "CALLBACK_REQUESTED": {
            "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
            "label_ar": "⏰ طلب معاودة الاتصال",
            "label_en": "⏰ Callback Requested",
            "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالمستثمر واستكمال التأهيل",
            "description_en": "Specify date and time to follow up and qualify investor",
            "style": "info",
            "requires_fields": "callback",
            "sort_order": 2
        },
        "UNREACHABLE": {
            "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
            "label_ar": "📵 تعذر الوصول / لا يوجد رد",
            "label_en": "📵 Unreachable / No Answer",
            "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
            "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
            "style": "info",
            "requires_fields": "callback",
            "sort_order": 3
        },
        "NOT_INTERESTED": {
            "next_template_id": None,
            "label_ar": "🚫 غير مهتم بالاستثمار",
            "label_en": "🚫 Not Interested in Investing",
            "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة المستثمر",
            "description_en": "Disqualify and close investment lead per client request",
            "style": "danger",
            "requires_fields": None,
            "sort_order": 4
        },
        "INVALID_CONTACT": {
            "next_template_id": None,
            "label_ar": "📵 رقم خاطئ / بيانات غير صالحة",
            "label_en": "📵 Invalid Number / Data",
            "description_ar": "استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً",
            "description_en": "Disqualify lead permanently due to invalid contact details",
            "style": "danger",
            "requires_fields": None,
            "sort_order": 5
        }
    }
}

async def migrate_db(dbname):
    print(f"\n--- Migrating {dbname} ---")
    conn = await asyncpg.connect(user='postgres', password='fAlnemari@1392', host='localhost', port=5432, database=dbname)

    # 1. Upsert TASK_RENT_LEAD_CONTACT_QUALIFY
    await conn.execute("""
        INSERT INTO workflow_templates (
            template_id, template_type, standard_title_ar, standard_title_en,
            standard_subject_ar, standard_subject_en, owner_role, default_sla_minutes,
            escalation_role, escalation_sla_minutes, next_template_id, outcome_transitions,
            completion_criteria_ar, completion_criteria_en, created_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, NOW())
        ON CONFLICT (template_id) DO UPDATE SET
            template_type = EXCLUDED.template_type,
            standard_title_ar = EXCLUDED.standard_title_ar,
            standard_title_en = EXCLUDED.standard_title_en,
            standard_subject_ar = EXCLUDED.standard_subject_ar,
            standard_subject_en = EXCLUDED.standard_subject_en,
            owner_role = EXCLUDED.owner_role,
            default_sla_minutes = EXCLUDED.default_sla_minutes,
            escalation_role = EXCLUDED.escalation_role,
            escalation_sla_minutes = EXCLUDED.escalation_sla_minutes,
            next_template_id = EXCLUDED.next_template_id,
            outcome_transitions = EXCLUDED.outcome_transitions,
            completion_criteria_ar = EXCLUDED.completion_criteria_ar,
            completion_criteria_en = EXCLUDED.completion_criteria_en
    """,
        RENT_CONTACT_QUALIFY["template_id"],
        RENT_CONTACT_QUALIFY["template_type"],
        RENT_CONTACT_QUALIFY["standard_title_ar"],
        RENT_CONTACT_QUALIFY["standard_title_en"],
        RENT_CONTACT_QUALIFY["standard_subject_ar"],
        RENT_CONTACT_QUALIFY["standard_subject_en"],
        RENT_CONTACT_QUALIFY["owner_role"],
        RENT_CONTACT_QUALIFY["default_sla_minutes"],
        RENT_CONTACT_QUALIFY["escalation_role"],
        RENT_CONTACT_QUALIFY["escalation_sla_minutes"],
        RENT_CONTACT_QUALIFY["next_template_id"],
        json.dumps(RENT_CONTACT_QUALIFY["outcome_transitions"], ensure_ascii=False),
        RENT_CONTACT_QUALIFY["completion_criteria_ar"],
        RENT_CONTACT_QUALIFY["completion_criteria_en"]
    )
    print("✓ Upserted TASK_RENT_LEAD_CONTACT_QUALIFY")

    # 2. Upsert TASK_INVEST_LEAD_CONTACT_QUALIFY
    await conn.execute("""
        INSERT INTO workflow_templates (
            template_id, template_type, standard_title_ar, standard_title_en,
            standard_subject_ar, standard_subject_en, owner_role, default_sla_minutes,
            escalation_role, escalation_sla_minutes, next_template_id, outcome_transitions,
            completion_criteria_ar, completion_criteria_en, created_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, NOW())
        ON CONFLICT (template_id) DO UPDATE SET
            template_type = EXCLUDED.template_type,
            standard_title_ar = EXCLUDED.standard_title_ar,
            standard_title_en = EXCLUDED.standard_title_en,
            standard_subject_ar = EXCLUDED.standard_subject_ar,
            standard_subject_en = EXCLUDED.standard_subject_en,
            owner_role = EXCLUDED.owner_role,
            default_sla_minutes = EXCLUDED.default_sla_minutes,
            escalation_role = EXCLUDED.escalation_role,
            escalation_sla_minutes = EXCLUDED.escalation_sla_minutes,
            next_template_id = EXCLUDED.next_template_id,
            outcome_transitions = EXCLUDED.outcome_transitions,
            completion_criteria_ar = EXCLUDED.completion_criteria_ar,
            completion_criteria_en = EXCLUDED.completion_criteria_en
    """,
        INVEST_CONTACT_QUALIFY["template_id"],
        INVEST_CONTACT_QUALIFY["template_type"],
        INVEST_CONTACT_QUALIFY["standard_title_ar"],
        INVEST_CONTACT_QUALIFY["standard_title_en"],
        INVEST_CONTACT_QUALIFY["standard_subject_ar"],
        INVEST_CONTACT_QUALIFY["standard_subject_en"],
        INVEST_CONTACT_QUALIFY["owner_role"],
        INVEST_CONTACT_QUALIFY["default_sla_minutes"],
        INVEST_CONTACT_QUALIFY["escalation_role"],
        INVEST_CONTACT_QUALIFY["escalation_sla_minutes"],
        INVEST_CONTACT_QUALIFY["next_template_id"],
        json.dumps(INVEST_CONTACT_QUALIFY["outcome_transitions"], ensure_ascii=False),
        INVEST_CONTACT_QUALIFY["completion_criteria_ar"],
        INVEST_CONTACT_QUALIFY["completion_criteria_en"]
    )
    print("✓ Upserted TASK_INVEST_LEAD_CONTACT_QUALIFY")

    # 3. Update TASK_LEAD_ASSIGN outcome_transitions
    assign_row = await conn.fetchrow("SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_LEAD_ASSIGN'")
    if assign_row:
        assign_trans = json.loads(assign_row["outcome_transitions"]) if isinstance(assign_row["outcome_transitions"], str) else assign_row["outcome_transitions"]
        if "RENT" in assign_trans:
            assign_trans["RENT"]["next_template_id"] = "TASK_RENT_LEAD_CONTACT_QUALIFY"
            assign_trans["RENT"]["description_ar"] = "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة"
            assign_trans["RENT"]["description_en"] = "Complete assignment and spawn first contact & qualification SLA task for leasing agent"
        if "INVESTMENT" in assign_trans:
            assign_trans["INVESTMENT"]["next_template_id"] = "TASK_INVEST_LEAD_CONTACT_QUALIFY"
            assign_trans["INVESTMENT"]["description_ar"] = "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمستشار الاستثمار بمهلة 30 دقيقة"
            assign_trans["INVESTMENT"]["description_en"] = "Complete assignment and spawn first contact & qualification SLA task for investment advisor"
        
        await conn.execute("UPDATE workflow_templates SET outcome_transitions = $1 WHERE template_id = 'TASK_LEAD_ASSIGN'", json.dumps(assign_trans, ensure_ascii=False))
        print("✓ Updated TASK_LEAD_ASSIGN outcome_transitions (RENT & INVESTMENT)")

    # 4. Update workflow_sop_guidance
    await conn.execute("""
        UPDATE workflow_sop_guidance
        SET template_id = 'TASK_RENT_LEAD_CONTACT_QUALIFY',
            procedure_code = 'TASK_RENT_LEAD_CONTACT_QUALIFY',
            stage_name_ar = 'طلب الإيجار — الاتصال الأولي واستكمال التأهيل',
            stage_name_en = 'Rental Lead — First Contact & Qualification'
        WHERE template_id = 'TASK_RENT_LEAD_FIRST_CONTACT' OR procedure_code = 'TASK_RENT_LEAD_FIRST_CONTACT'
    """)
    await conn.execute("""
        UPDATE workflow_sop_guidance
        SET template_id = 'TASK_INVEST_LEAD_CONTACT_QUALIFY',
            procedure_code = 'TASK_INVEST_LEAD_CONTACT_QUALIFY',
            stage_name_ar = 'طلب الاستثمار — الاتصال الأولي واستكمال التأهيل',
            stage_name_en = 'Investment Lead — First Contact & Qualification'
        WHERE template_id = 'TASK_INVEST_LEAD_FIRST_CONTACT' OR procedure_code = 'TASK_INVEST_LEAD_FIRST_CONTACT'
    """)
    print("✓ Updated workflow_sop_guidance")

    # 5. Migrate existing tasks
    r_count = await conn.execute("""
        UPDATE tasks 
        SET template_id = 'TASK_RENT_LEAD_CONTACT_QUALIFY', 
            title = 'طلب الإيجار — الاتصال الأولي واستكمال التأهيل'
        WHERE template_id = 'TASK_RENT_LEAD_FIRST_CONTACT'
    """)
    i_count = await conn.execute("""
        UPDATE tasks 
        SET template_id = 'TASK_INVEST_LEAD_CONTACT_QUALIFY', 
            title = 'طلب الاستثمار — الاتصال الأولي واستكمال التأهيل'
        WHERE template_id = 'TASK_INVEST_LEAD_FIRST_CONTACT'
    """)
    print(f"✓ Migrated tasks in DB: {r_count}, {i_count}")

    # 6. Delete old workflow templates
    await conn.execute("DELETE FROM workflow_templates WHERE template_id IN ('TASK_RENT_LEAD_FIRST_CONTACT', 'TASK_INVEST_LEAD_FIRST_CONTACT')")
    print("✓ Deleted old templates TASK_RENT_LEAD_FIRST_CONTACT and TASK_INVEST_LEAD_FIRST_CONTACT")

    await conn.close()

async def main():
    for db in ['re_db', 'redb']:
        await migrate_db(db)

if __name__ == '__main__':
    asyncio.run(main())
