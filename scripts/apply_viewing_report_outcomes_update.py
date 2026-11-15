"""
Migration Script: Apply Ordered TASK_VIEWING_REPORT & TASK_RENT_VIEWING_FOLLOW_UP Outcomes
========================================================================================
Order requested by user:
1. INTERESTED (sort_order: 1)
2. NEEDS_ANOTHER_UNIT (sort_order: 2)
3. REQUESTS_ANOTHER_VIEWING (sort_order: 3)
4. NO_SHOW (sort_order: 4)
5. NOT_INTERESTED (sort_order: 5)
6. CANCELLED (sort_order: 6)
"""
import asyncio
import asyncpg
import json

DATABASES = ["re_db", "redb"]

VIEWING_REPORT_TRANSITIONS = {
    "INTERESTED": {
        "next_template_id": "TASK_OFFER_SUBMIT",
        "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
        "label_en": "⭐ Interested — Ready to Submit Offer",
        "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
        "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
        "style": "success",
        "requires_fields": "offer",
        "sort_order": 1
    },
    "NEEDS_ANOTHER_UNIT": {
        "next_template_id": "TASK_MATCH_PROPERTIES",
        "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
        "label_en": "🔄 Needs Alternative Unit",
        "description_ar": "العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل",
        "description_en": "Return to available inventory to match and recommend an alternative unit",
        "style": "info",
        "requires_fields": None,
        "sort_order": 2
    },
    "REQUESTS_ANOTHER_VIEWING": {
        "next_template_id": "TASK_VIEWING_RESCHEDULE",
        "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
        "label_en": "👁️ Requests Additional Viewing",
        "description_ar": "جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل",
        "description_en": "Schedule additional visit for the same property",
        "style": "info",
        "requires_fields": None,
        "sort_order": 3
    },
    "NO_SHOW": {
        "next_template_id": "TASK_VIEWING_RESCHEDULE",
        "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
        "label_en": "❌ Client No-Show",
        "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
        "description_en": "Log no-show and generate follow-up task to reschedule once",
        "style": "warning",
        "requires_fields": None,
        "sort_order": 4
    },
    "NOT_INTERESTED": {
        "next_template_id": None,
        "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
        "label_en": "🚫 Not Interested in Property",
        "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
        "description_en": "Record rejection reasons and update visit logs",
        "style": "danger",
        "requires_fields": None,
        "sort_order": 5
    },
    "CANCELLED": {
        "next_template_id": None,
        "label_ar": "🚫 اعتذار وإلغاء الزيارة",
        "label_en": "🚫 Visit Cancelled",
        "description_ar": "إلغاء المعاينة",
        "description_en": "Cancel viewing appointment",
        "style": "danger",
        "requires_fields": None,
        "sort_order": 6
    }
}

async def update_database(db_name: str):
    print(f"\n==================== UPDATING {db_name} ====================")
    try:
        conn = await asyncpg.connect(
            user="postgres",
            password="fAlnemari@1392",
            host="localhost",
            port=5432,
            database=db_name
        )
    except Exception as e:
        print(f"Failed to connect to {db_name}: {e}")
        return

    try:
        # 1. Update TASK_VIEWING_REPORT
        await conn.execute(
            """
            UPDATE workflow_templates
            SET outcome_transitions = $1::jsonb
            WHERE template_id = 'TASK_VIEWING_REPORT'
            """,
            json.dumps(VIEWING_REPORT_TRANSITIONS, ensure_ascii=False)
        )
        print("Updated TASK_VIEWING_REPORT outcome_transitions with sort_order successfully.")

        # 2. Update TASK_RENT_VIEWING_FOLLOW_UP if exists
        rent_row = await conn.fetchrow(
            "SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_RENT_VIEWING_FOLLOW_UP'"
        )
        if rent_row and rent_row["outcome_transitions"]:
            rot = rent_row["outcome_transitions"]
            if isinstance(rot, str):
                rot = json.loads(rot)
            
            # Align sort orders
            order_map = {
                "INTERESTED": 1,
                "NEEDS_ANOTHER_UNIT": 2,
                "REQUESTS_ANOTHER_VIEWING": 3,
                "NO_SHOW": 4,
                "NOT_INTERESTED": 5,
                "CANCELLED": 6
            }
            for k, val in rot.items():
                if isinstance(val, dict) and k in order_map:
                    val["sort_order"] = order_map[k]
                if k == "REQUESTS_ANOTHER_VIEWING":
                    val["next_template_id"] = "TASK_VIEWING_RESCHEDULE"
                if k == "NEEDS_ANOTHER_UNIT":
                    val["next_template_id"] = "TASK_MATCH_PROPERTIES"

            await conn.execute(
                """
                UPDATE workflow_templates
                SET outcome_transitions = $1::jsonb
                WHERE template_id = 'TASK_RENT_VIEWING_FOLLOW_UP'
                """,
                json.dumps(rot, ensure_ascii=False)
            )
            print("Updated TASK_RENT_VIEWING_FOLLOW_UP outcome_transitions with sort_order successfully.")

    finally:
        await conn.close()

async def main():
    for db in DATABASES:
        await update_database(db)

if __name__ == "__main__":
    asyncio.run(main())
