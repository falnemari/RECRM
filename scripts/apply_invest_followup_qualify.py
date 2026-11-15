#!/usr/bin/env python3
"""
apply_invest_followup_qualify.py

Creates TASK_INVEST_FOLLOWUP_QUALIFY and updates TASK_INVEST_LEAD_CONTACT_QUALIFY
in both re_db (production/dev) and redb (test).
"""

import asyncio
import json
import asyncpg

DATABASES = ["re_db", "redb"]
PG_USER = "postgres"
PG_PASS = "fAlnemari@1392"
PG_HOST = "127.0.0.1"
PG_PORT = 5432

INVEST_FOLLOWUP_TEMPLATE = {
    "template_id": "TASK_INVEST_FOLLOWUP_QUALIFY",
    "template_type": "TASK",
    "standard_title_ar": "طلب الاستثمار — متابعة الاتصال والتأهيل",
    "standard_title_en": "Investment Lead — Follow-up & Qualification",
    "standard_subject_ar": "متابعة الاتصال بالمستثمر واستكمال التأهيل",
    "standard_subject_en": "Follow-up call to complete investor qualification",
    "owner_role": "INVESTMENT_ADVISOR",
    "default_sla_minutes": 180,
    "escalation_role": "BRANCH_MANAGER",
    "escalation_sla_minutes": 240,
    "next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES",
    "outcome_transitions": {
        "CONTACTED_QUALIFIED": {
            "next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES",
            "label_ar": "📞 تم الاتصال واستكمال التأهيل بنجاح",
            "label_en": "📞 Successfully Connected & Qualified",
            "description_ar": "تم التواصل في المتابعة واستيفاء معايير التأهيل وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف",
            "description_en": "Follow-up successful, gathered qualification criteria and promoted to objectives session",
            "style": "success",
            "requires_fields": "qual",
            "sort_order": 1
        },
        "CALLBACK_REQUESTED": {
            "next_template_id": "TASK_INVEST_FOLLOWUP_QUALIFY",
            "label_ar": "⏰ طلب معاودة الاتصال",
            "label_en": "⏰ Callback Requested",
            "description_ar": "تحديد موعد جديد لمعاودة الاتصال بالمستثمر",
            "description_en": "Specify new date and time to call investor back",
            "style": "info",
            "requires_fields": "callback",
            "sort_order": 2
        },
        "UNREACHABLE": {
            "next_template_id": "TASK_INVEST_FOLLOWUP_QUALIFY",
            "label_ar": "📵 تعذر الوصول / لا يوجد رد",
            "label_en": "📵 Unreachable / No Answer",
            "description_ar": "تسجيل محاولة متابعة (يغلق الطلب كغير مستجيب تلقائياً بعد 3 محاولات)",
            "description_en": "Record follow-up attempt (auto-closes after 3 unreached attempts)",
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
        }
    },
    "completion_criteria_ar": "معاودة الاتصال بالمستثمر واستكمال معايير التأهيل المالي للانتقال إلى جلسة تحديد الأهداف، أو جدولة موعد اتصال جديد، أو إغلاق الطلب.",
    "completion_criteria_en": "Follow up with investor to capture qualification criteria and advance to objectives session, or reschedule follow-up, or close lead."
}

INVEST_SOP_GUIDANCE = {
    "guidance_id": "sop-proc-invest-followup-qualify",
    "stage_code": "NEW",
    "template_id": "TASK_INVEST_FOLLOWUP_QUALIFY",
    "procedure_code": "TASK_INVEST_FOLLOWUP_QUALIFY",
    "entity_type": "TASK",
    "stage_name_ar": "طلب الاستثمار — متابعة الاتصال والتأهيل",
    "stage_name_en": "Investment Lead — Follow-up & Qualification",
    "responsible_role_code": "INVESTMENT_ADVISOR",
    "step_goal_ar": "معاودة الاتصال بالمستثمر واستكمال معايير التأهيل المالي والمحفظة للانتقال إلى جلسة تحديد الأهداف.",
    "step_goal_en": "Follow up with investor to finalize financial and portfolio criteria and advance to objectives session.",
    "required_now_ar": "معاودة الاتصال بالمستثمر في الموعد المحدد ومناقشة تفضيلات الاستثمار وحجم رأس المال.",
    "required_now_en": "Call investor back at scheduled time and discuss asset preferences and investment budget.",
    "next_action_ar": "ترقية الطلب وجدولة جلسة تحديد الأهداف والعائد الاستثماري (IRR).",
    "next_action_en": "Promote lead and schedule session to confirm investment objectives and target IRR.",
    "mandatory_conditions_ar": "الالتزام بجدول المتابعة، والحد الأقصى 3 محاولات اتصال قبل إغلاق الطلب.",
    "mandatory_conditions_en": "Adhere to follow-up schedule, maximum 3 contact attempts before closing lead.",
    "consequence_ar": "ترقية الطلب الاستثماري لمرحلة التأهيل وجدولة جلسة الأهداف.",
    "consequence_en": "Advances investment lead to qualification and triggers investment objectives confirmation.",
    "display_order": 31,
    "is_active": True
}


async def migrate_database(dbname: str):
    print(f"=== Migrating database: {dbname} ===")
    conn = await asyncpg.connect(
        user=PG_USER,
        password=PG_PASS,
        host=PG_HOST,
        port=PG_PORT,
        database=dbname
    )
    try:
        # 1. Upsert TASK_INVEST_FOLLOWUP_QUALIFY
        await conn.execute(
            """
            INSERT INTO workflow_templates (
                template_id, template_type, standard_title_ar, standard_title_en,
                standard_subject_ar, standard_subject_en, owner_role,
                default_sla_minutes, escalation_role, escalation_sla_minutes,
                next_template_id, outcome_transitions,
                completion_criteria_ar, completion_criteria_en, created_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::jsonb, $13, $14, NOW()
            )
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
            INVEST_FOLLOWUP_TEMPLATE["template_id"],
            INVEST_FOLLOWUP_TEMPLATE["template_type"],
            INVEST_FOLLOWUP_TEMPLATE["standard_title_ar"],
            INVEST_FOLLOWUP_TEMPLATE["standard_title_en"],
            INVEST_FOLLOWUP_TEMPLATE["standard_subject_ar"],
            INVEST_FOLLOWUP_TEMPLATE["standard_subject_en"],
            INVEST_FOLLOWUP_TEMPLATE["owner_role"],
            INVEST_FOLLOWUP_TEMPLATE["default_sla_minutes"],
            INVEST_FOLLOWUP_TEMPLATE["escalation_role"],
            INVEST_FOLLOWUP_TEMPLATE["escalation_sla_minutes"],
            INVEST_FOLLOWUP_TEMPLATE["next_template_id"],
            json.dumps(INVEST_FOLLOWUP_TEMPLATE["outcome_transitions"]),
            INVEST_FOLLOWUP_TEMPLATE["completion_criteria_ar"],
            INVEST_FOLLOWUP_TEMPLATE["completion_criteria_en"]
        )
        print("  ✓ Upserted TASK_INVEST_FOLLOWUP_QUALIFY")

        # 2. Update TASK_INVEST_LEAD_CONTACT_QUALIFY outcome transitions to point to TASK_INVEST_FOLLOWUP_QUALIFY
        row = await conn.fetchrow(
            "SELECT outcome_transitions FROM workflow_templates WHERE template_id = $1",
            "TASK_INVEST_LEAD_CONTACT_QUALIFY"
        )
        if row:
            transitions = json.loads(row["outcome_transitions"]) if isinstance(row["outcome_transitions"], str) else dict(row["outcome_transitions"])
            updated = False
            if "CALLBACK_REQUESTED" in transitions:
                transitions["CALLBACK_REQUESTED"]["next_template_id"] = "TASK_INVEST_FOLLOWUP_QUALIFY"
                updated = True
            if "UNREACHABLE" in transitions:
                transitions["UNREACHABLE"]["next_template_id"] = "TASK_INVEST_FOLLOWUP_QUALIFY"
                updated = True

            if updated:
                await conn.execute(
                    "UPDATE workflow_templates SET outcome_transitions = $1::jsonb WHERE template_id = $2",
                    json.dumps(transitions), "TASK_INVEST_LEAD_CONTACT_QUALIFY"
                )
                print("  ✓ Updated TASK_INVEST_LEAD_CONTACT_QUALIFY outcome transitions (CALLBACK_REQUESTED & UNREACHABLE -> TASK_INVEST_FOLLOWUP_QUALIFY)")

        # 3. Upsert SOP guidance
        await conn.execute(
            """
            INSERT INTO workflow_sop_guidance (
                guidance_id, stage_code, template_id, procedure_code, entity_type,
                stage_name_ar, stage_name_en, responsible_role_code,
                step_goal_ar, step_goal_en, required_now_ar, required_now_en,
                next_action_ar, next_action_en, mandatory_conditions_ar, mandatory_conditions_en,
                consequence_ar, consequence_en, display_order, is_active, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, NOW(), NOW()
            )
            ON CONFLICT (guidance_id) DO UPDATE SET
                stage_code = EXCLUDED.stage_code,
                template_id = EXCLUDED.template_id,
                procedure_code = EXCLUDED.procedure_code,
                entity_type = EXCLUDED.entity_type,
                stage_name_ar = EXCLUDED.stage_name_ar,
                stage_name_en = EXCLUDED.stage_name_en,
                responsible_role_code = EXCLUDED.responsible_role_code,
                step_goal_ar = EXCLUDED.step_goal_ar,
                step_goal_en = EXCLUDED.step_goal_en,
                required_now_ar = EXCLUDED.required_now_ar,
                required_now_en = EXCLUDED.required_now_en,
                next_action_ar = EXCLUDED.next_action_ar,
                next_action_en = EXCLUDED.next_action_en,
                mandatory_conditions_ar = EXCLUDED.mandatory_conditions_ar,
                mandatory_conditions_en = EXCLUDED.mandatory_conditions_en,
                consequence_ar = EXCLUDED.consequence_ar,
                consequence_en = EXCLUDED.consequence_en,
                display_order = EXCLUDED.display_order,
                is_active = EXCLUDED.is_active,
                updated_at = NOW()
            """,
            INVEST_SOP_GUIDANCE["guidance_id"],
            INVEST_SOP_GUIDANCE["stage_code"],
            INVEST_SOP_GUIDANCE["template_id"],
            INVEST_SOP_GUIDANCE["procedure_code"],
            INVEST_SOP_GUIDANCE["entity_type"],
            INVEST_SOP_GUIDANCE["stage_name_ar"],
            INVEST_SOP_GUIDANCE["stage_name_en"],
            INVEST_SOP_GUIDANCE["responsible_role_code"],
            INVEST_SOP_GUIDANCE["step_goal_ar"],
            INVEST_SOP_GUIDANCE["step_goal_en"],
            INVEST_SOP_GUIDANCE["required_now_ar"],
            INVEST_SOP_GUIDANCE["required_now_en"],
            INVEST_SOP_GUIDANCE["next_action_ar"],
            INVEST_SOP_GUIDANCE["next_action_en"],
            INVEST_SOP_GUIDANCE["mandatory_conditions_ar"],
            INVEST_SOP_GUIDANCE["mandatory_conditions_en"],
            INVEST_SOP_GUIDANCE["consequence_ar"],
            INVEST_SOP_GUIDANCE["consequence_en"],
            INVEST_SOP_GUIDANCE["display_order"],
            INVEST_SOP_GUIDANCE["is_active"]
        )
        print("  ✓ Upserted SOP guidance for TASK_INVEST_FOLLOWUP_QUALIFY")

    finally:
        await conn.close()


async def main():
    for db in DATABASES:
        await migrate_database(db)
    print("\nAll database migrations completed successfully!")

if __name__ == "__main__":
    asyncio.run(main())
