"""
Applies workflow update for TASK_MATCH_PROPERTIES and TASK_OPPORTUNITY_MATCH_PROPERTIES:
1. REVISE_CRITERIA -> next_template_id: 'TASK_LEAD_FOLLOWUP_QUALIFY' (Follow-up & Re-qualification)
2. NONE_FOUND -> Waitlist with 48h recurring reminders for agent and manager
Applied across both re_db and redb.
"""
import asyncio
import json
import asyncpg

DATABASES = ["re_db", "redb"]
PG_USER = "postgres"
PG_PASS = "fAlnemari@1392"
PG_HOST = "127.0.0.1"
PG_PORT = 5432

MATCH_PROPERTIES_OUTCOMES = {
    "MATCHED": {
        "next_template_id": "TASK_VIEWING_SCHEDULE",
        "label_ar": "🏢 ترشيح الوحدات بنجاح",
        "label_en": "🏢 Properties Matched & Presented",
        "description_ar": "توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية",
        "description_en": "Record sent property recommendations and spawn site visit scheduling task",
        "style": "success",
        "requires_fields": "match",
        "sort_order": 1
    },
    "REVISE_CRITERIA": {
        "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
        "label_ar": "🔄 تعديل الشروط والمتابعة مع العميل",
        "label_en": "🔄 Revise Criteria & Follow-up",
        "description_ar": "تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل",
        "description_en": "Update search criteria and spawn follow-up & qualification task with client",
        "style": "info",
        "requires_fields": None,
        "sort_order": 2
    },
    "NONE_FOUND": {
        "next_template_id": None,
        "label_ar": "🔍 لا توجد وحدات مطابقة (قائمة الانتظار وتذكير دوري)",
        "label_en": "🔍 No Units Found (Waitlist & 48h Reminder)",
        "description_ar": "إبقاء الطلب مفتوحاً في قائمة الانتظار مع تفعيل تذكيرات دورية كل 48 ساعة للوسيط ومديره لمتابعة جديد المخزون",
        "description_en": "Keep deal open on waitlist with recurring 48-hour system reminders for agent and manager to check new inventory",
        "style": "warning",
        "requires_fields": None,
        "sort_order": 3
    }
}

async def update_database(db_name: str):
    conn = await asyncpg.connect(
        user=PG_USER,
        password=PG_PASS,
        database=db_name,
        host=PG_HOST,
        port=PG_PORT
    )
    try:
        outcomes_json = json.dumps(MATCH_PROPERTIES_OUTCOMES, ensure_ascii=False)
        for tmpl_id in ("TASK_MATCH_PROPERTIES", "TASK_OPPORTUNITY_MATCH_PROPERTIES"):
            row = await conn.fetchrow("SELECT template_id FROM workflow_templates WHERE template_id = $1", tmpl_id)
            if row:
                await conn.execute("""
                    UPDATE workflow_templates
                    SET outcome_transitions = $1::json
                    WHERE template_id = $2
                """, outcomes_json, tmpl_id)
                print(f"[{db_name}] ✓ Updated {tmpl_id} outcome_transitions successfully.")
            else:
                print(f"[{db_name}] - {tmpl_id} not found in workflow_templates.")
    finally:
        await conn.close()

async def main():
    for db in DATABASES:
        print(f"Updating database: {db}...")
        await update_database(db)
    print("✓ All databases updated.")

if __name__ == "__main__":
    asyncio.run(main())
