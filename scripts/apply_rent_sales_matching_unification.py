import asyncio
import json
import asyncpg

async def migrate_db(db_name: str):
    print(f"\n==================== Migrating Database: {db_name} ====================")
    conn = await asyncpg.connect(user="postgres", password="fAlnemari@1392", host="127.0.0.1", port=5432, database=db_name)

    # 1. Update TASK_RENT_LEAD_CONTACT_QUALIFY outcome_transitions to point to TASK_MATCH_PROPERTIES
    row = await conn.fetchrow("SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_RENT_LEAD_CONTACT_QUALIFY'")
    if row:
        tr = json.loads(row["outcome_transitions"]) if isinstance(row["outcome_transitions"], str) else dict(row["outcome_transitions"])
        if "CONTACTED_QUALIFIED" in tr:
            tr["CONTACTED_QUALIFIED"]["next_template_id"] = "TASK_MATCH_PROPERTIES"
        await conn.execute("""
            UPDATE workflow_templates 
            SET next_template_id = 'TASK_MATCH_PROPERTIES',
                outcome_transitions = $1::jsonb
            WHERE template_id = 'TASK_RENT_LEAD_CONTACT_QUALIFY'
        """, json.dumps(tr))
        print("✓ Updated TASK_RENT_LEAD_CONTACT_QUALIFY next_template_id -> TASK_MATCH_PROPERTIES")

    # 2. Update TASK_RENT_VIEWING_FOLLOW_UP outcome_transitions to point to TASK_MATCH_PROPERTIES for NEEDS_ANOTHER_UNIT
    row_v = await conn.fetchrow("SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_RENT_VIEWING_FOLLOW_UP'")
    if row_v:
        tr_v = json.loads(row_v["outcome_transitions"]) if isinstance(row_v["outcome_transitions"], str) else dict(row_v["outcome_transitions"])
        if "NEEDS_ANOTHER_UNIT" in tr_v:
            tr_v["NEEDS_ANOTHER_UNIT"]["next_template_id"] = "TASK_MATCH_PROPERTIES"
        await conn.execute("""
            UPDATE workflow_templates 
            SET outcome_transitions = $1::jsonb
            WHERE template_id = 'TASK_RENT_VIEWING_FOLLOW_UP'
        """, json.dumps(tr_v))
        print("✓ Updated TASK_RENT_VIEWING_FOLLOW_UP NEEDS_ANOTHER_UNIT -> TASK_MATCH_PROPERTIES")

    # 3. Upsert SOP guidance for TASK_MATCH_PROPERTIES
    sop_exists = await conn.fetchval("SELECT count(*) FROM workflow_sop_guidance WHERE template_id = 'TASK_MATCH_PROPERTIES'")
    if not sop_exists:
        ref_sop = await conn.fetchrow("SELECT * FROM workflow_sop_guidance WHERE template_id = 'TASK_OPPORTUNITY_MATCH_PROPERTIES'")
        if ref_sop:
            await conn.execute("""
                INSERT INTO workflow_sop_guidance (
                    guidance_id, stage_code, template_id, stage_name_ar, stage_name_en,
                    required_now_ar, required_now_en, next_action_ar, next_action_en,
                    step_goal_ar, step_goal_en, mandatory_conditions_ar, mandatory_conditions_en,
                    consequence_ar, consequence_en, display_order, is_active, entity_type,
                    procedure_code, responsible_role_code, execution_steps_ar, execution_steps_en,
                    sample_notes_ar, sample_notes_en, created_at, updated_at
                ) VALUES (
                    'sop-proc-match-properties', $1, 'TASK_MATCH_PROPERTIES', $2, $3,
                    $4, $5, $6, $7,
                    $8, $9, $10, $11,
                    $12, $13, 8, TRUE, $14,
                    'TASK_MATCH_PROPERTIES', $15, $16, $17,
                    $18, $19, NOW(), NOW()
                )
            """,
                ref_sop['stage_code'],
                'مطابقة وترشيح العقارات (بيع / إيجار)',
                'Match Properties (Sale / Rent)',
                ref_sop['required_now_ar'], ref_sop['required_now_en'],
                ref_sop['next_action_ar'], ref_sop['next_action_en'],
                ref_sop['step_goal_ar'], ref_sop['step_goal_en'],
                ref_sop['mandatory_conditions_ar'], ref_sop['mandatory_conditions_en'],
                ref_sop['consequence_ar'], ref_sop['consequence_en'],
                ref_sop['entity_type'], ref_sop['responsible_role_code'],
                ref_sop['execution_steps_ar'], ref_sop['execution_steps_en'],
                ref_sop['sample_notes_ar'], ref_sop['sample_notes_en']
            )
            print("✓ Upserted workflow_sop_guidance for TASK_MATCH_PROPERTIES")

    # 4. Migrate existing tasks
    m_count = await conn.execute("""
        UPDATE tasks 
        SET template_id = 'TASK_MATCH_PROPERTIES', 
            title = 'الفرصة — مطابقة وترشيح العقارات'
        WHERE template_id = 'TASK_RENT_MATCH_PROPERTIES'
    """)
    print(f"✓ Migrated tasks in {db_name}: {m_count}")

    # 5. Delete or deprecate TASK_RENT_MATCH_PROPERTIES
    await conn.execute("DELETE FROM workflow_templates WHERE template_id = 'TASK_RENT_MATCH_PROPERTIES'")
    print("✓ Deleted old template TASK_RENT_MATCH_PROPERTIES from workflow_templates")

    await conn.close()

async def main():
    for db in ['re_db', 'redb']:
        await migrate_db(db)

if __name__ == '__main__':
    asyncio.run(main())
