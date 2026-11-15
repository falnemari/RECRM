import asyncio
import asyncpg
import json

async def migrate_db():
    for db in ['re_db', 'redb']:
        conn = await asyncpg.connect(f'postgresql://postgres:fAlnemari%401392@localhost:5432/{db}')
        print(f'=== Migrating {db} ===')
        
        # 1. Add ejar_contract_number to contracts
        await conn.execute('''
            ALTER TABLE contracts ADD COLUMN IF NOT EXISTS ejar_contract_number VARCHAR(100);
        ''')
        await conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_contracts_ejar_contract_number ON contracts(ejar_contract_number);
        ''')
        
        # 2. Backfill contracts.ejar_contract_number from tenancies
        updated = await conn.execute('''
            UPDATE contracts c
            SET ejar_contract_number = COALESCE(t.ejar_contract_number, t.contract_number)
            FROM tenancies t
            WHERE (c.contract_number = t.contract_number OR c.contract_id = t.contract_number)
              AND c.ejar_contract_number IS NULL
        ''')
        print(f'Backfilled contracts: {updated}')
        
        # 3. Update workflow_templates for TASK_RENT_PREPARE_TENANCY
        tmpl = await conn.fetchrow("SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_RENT_PREPARE_TENANCY'")
        if tmpl:
            transitions = json.loads(tmpl['outcome_transitions'])
            if 'AGREEMENT_EXECUTED' in transitions:
                transitions['AGREEMENT_EXECUTED']['requires_fields'] = 'tenancy_terms'
                transitions['AGREEMENT_EXECUTED']['description_ar'] = 'توثيق وتفعيل العقد في شبكة إيجار وتفنيد الدفعات والبنود وتوليد مسار التحصيل الدوري'
                transitions['AGREEMENT_EXECUTED']['description_en'] = 'Register and activate tenancy in Ejar network, breakdown installments, and spawn periodic rent collection monitoring'
            
            await conn.execute(
                "UPDATE workflow_templates SET outcome_transitions = $1 WHERE template_id = 'TASK_RENT_PREPARE_TENANCY'",
                json.dumps(transitions, ensure_ascii=False)
            )
            print(f'Successfully updated workflow_templates in {db}')
        
        # 4. Verify outcome_transitions
        row = await conn.fetchrow("SELECT outcome_transitions FROM workflow_templates WHERE template_id = 'TASK_RENT_PREPARE_TENANCY'")
        print(f'Verified {db}:', row['outcome_transitions'])
        await conn.close()

if __name__ == '__main__':
    asyncio.run(migrate_db())
