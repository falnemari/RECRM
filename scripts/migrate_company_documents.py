import asyncio, asyncpg, json
from datetime import date, datetime, timezone

async def migrate_db(db_name):
    print(f'=== Migrating {db_name} ===')
    conn = await asyncpg.connect(f'postgresql://postgres:fAlnemari%401392@localhost:5432/{db_name}')
    
    # 1. Add columns to organizations if not present
    org_cols = [
        ('cr_number', 'VARCHAR(50)'),
        ('fal_license_number', 'VARCHAR(50)'),
        ('fal_license_expiry', 'DATE'),
        ('balady_license_number', 'VARCHAR(50)'),
        ('balady_license_expiry', 'VARCHAR(50)'),
        ('civil_defense_license_number', 'VARCHAR(50)'),
        ('civil_defense_expiry', 'VARCHAR(50)'),
        ('national_address', 'VARCHAR(255)'),
        ('city', 'VARCHAR(100)'),
        ('metadata', 'JSONB')
    ]
    for col_name, col_type in org_cols:
        exists = await conn.fetchval(
            "SELECT 1 FROM information_schema.columns WHERE table_name = 'organizations' AND column_name = $1", 
            col_name
        )
        if not exists:
            await conn.execute(f"ALTER TABLE organizations ADD COLUMN {col_name} {col_type};")
            print(f"  Added column {col_name} to organizations")
            
    # Update organizations data
    org_meta = {
        'cr_number': '7038078296',
        'fal_license_number': '1200050420',
        'fal_license_expiry': '2027-08-15',
        'balady_license_number': '480325607096',
        'balady_license_internal': '1081332916',
        'balady_license_expiry': '1449/03/12',
        'civil_defense_license_number': '101477667',
        'civil_defense_expiry': '1449/03/11',
        'national_address': 'العاصمة المقدسة - مكة المكرمة - حي العتيبية - شارع الحج',
        'city': 'مكة المكرمة',
        'activities': [
            {'code': '681010', 'name': 'شراء وبيع الاراضى والعقارات وتقسيمها وأنشطة البيع على الخارطة'},
            {'code': '682010', 'name': 'الوساطة العقارية'},
            {'code': '682020', 'name': 'إدارة الأملاك'},
            {'code': '682044', 'name': 'المزادات العقارية'},
            {'code': '682046', 'name': 'التسويق و الاعلان العقاري'},
            {'code': '781014', 'name': 'أنشطة الخدمات العامة'}
        ]
    }
    await conn.execute("""
        UPDATE organizations
        SET legal_name = 'مكتب معاذ خضر النمري للخدمات العقارية',
            trade_name = 'مكتب معاذ خضر النمري للخدمات العقارية',
            organization_code = 'NEMARI-RE',
            cr_number = '7038078296',
            fal_license_number = '1200050420',
            fal_license_expiry = '2027-08-15',
            balady_license_number = '480325607096',
            balady_license_expiry = '1449/03/12',
            civil_defense_license_number = '101477667',
            civil_defense_expiry = '1449/03/11',
            national_address = 'العاصمة المقدسة - مكة المكرمة - حي العتيبية - شارع الحج',
            city = 'مكة المكرمة',
            metadata = $1::jsonb,
            updated_at = NOW()
        WHERE organization_id = 'organization-1';
    """, json.dumps(org_meta))
    print('  Updated organizations row with official real data')
    
    # 2. Add Document Types
    doc_types = [
        ('COMMERCIAL_REGISTER', 'شهادة السجل التجاري والرقم الوطني الموحد', False),
        ('FAL_LICENSE', 'رخصة فال العقارية للوساطة والتسويق (الهيئة العامة للعقار)', True),
        ('MUNICIPAL_LICENSE', 'رخصة البلدية لممارسة النشاط التجاري (بلدي)', True),
        ('CIVIL_DEFENSE_LICENSE', 'شهادة سلامة وأدوات الوقاية من الحريق (الدفاع المدني)', True),
        ('COMMERCIAL_ACTIVITIES', 'شهادة وبيان أنشطة السجل التجاري المرخصة', False)
    ]
    
    for code, name, exp_req in doc_types:
        row = await conn.fetchrow("SELECT document_type_id FROM document_types WHERE code = $1", code)
        if not row:
            all_ids = await conn.fetch("SELECT document_type_id FROM document_types;")
            nums = [int(r['document_type_id'].split('-')[1]) for r in all_ids if r['document_type_id'].startswith('document_type-') and r['document_type_id'].split('-')[1].isdigit()]
            next_num = max(nums) + 1 if nums else 1
            dt_id = f'document_type-{next_num}'
            await conn.execute("""
                INSERT INTO document_types (document_type_id, code, name, expiry_required)
                VALUES ($1, $2, $3, $4)
            """, dt_id, code, name, exp_req)
            print(f'  Created document type: {code} -> {dt_id}')
        else:
            print(f'  Document type {code} already exists: {row["document_type_id"]}')

    # 3. Insert / Upsert Company Documents
    dt_map = {}
    for code, _, _ in doc_types:
        dt_map[code] = await conn.fetchval("SELECT document_type_id FROM document_types WHERE code = $1", code)
        
    company_docs_to_insert = [
        {
            'doc_id': 'doc-comp-cr',
            'type_code': 'COMMERCIAL_REGISTER',
            'file_name': 'السجل_التجاري_7038078296.pdf',
            'storage_uri': '/ui/company_docs/السجل التجاري.pdf',
            'issued_at': date(2024, 1, 23),
            'expires_at': None,
            'notes': 'شهادة السجل التجاري الرسمية الصادرة من وزارة التجارة برقم وطني موحد 7038078296 لمكتب معاذ خضر النمري للخدمات العقارية.',
            'meta': {
                'cr_number': '7038078296',
                'national_unified_number': '7038078296',
                'entity_type': 'مؤسسة فردية',
                'issuer': 'وزارة التجارة',
                'status': 'نشط',
                'legal_name': 'مكتب معاذ خضر النمري للخدمات العقارية'
            }
        },
        {
            'doc_id': 'doc-comp-fal',
            'type_code': 'FAL_LICENSE',
            'file_name': 'رخصة_فال_1200050420.pdf',
            'storage_uri': '/ui/company_docs/رخصة فال.pdf',
            'issued_at': date(2026, 8, 15),
            'expires_at': date(2027, 8, 15),
            'notes': 'ترخيص الهيئة العامة للعقار (فال للوساطة والتسويق) رقم 1200050420 ساري حتى 15/08/2027.',
            'meta': {
                'license_number': '1200050420',
                'license_type': 'فال للوساطة والتسويق',
                'issuer': 'الهيئة العامة للعقار (REGA)',
                'issue_date': '2026-08-15',
                'expiry_date': '2027-08-15',
                'licensed_entity': 'مكتب معاذ خضر النمري للخدمات العقارية'
            }
        },
        {
            'doc_id': 'doc-comp-balady',
            'type_code': 'MUNICIPAL_LICENSE',
            'file_name': 'رخصة_البلدية_480325607096.pdf',
            'storage_uri': '/ui/company_docs/1081332916_رخصة البلدية.pdf',
            'issued_at': date(2024, 1, 23),
            'expires_at': date(2027, 8, 14), # 1449/03/12 Hijri
            'notes': 'رخصة نشاط تجاري من منصة بلدي - أمانة العاصمة المقدسة - بلدية العتيبية الفرعية برقم موحد 480325607096 ورقم رخصة 1081332916 لنشاط الوساطة العقارية بمساحة 48 م² سارية حتى 1449/03/12 هـ.',
            'meta': {
                'license_number': '480325607096',
                'internal_license_no': '1081332916',
                'municipality': 'أمانة العاصمة المقدسة',
                'sub_municipality': 'بلدية العتيبية الفرعية',
                'district': 'حي العتيبية',
                'street': 'شارع الحج',
                'area_sqm': 48,
                'activity': 'الوساطة العقارية',
                'expiry_hijri': '1449/03/12',
                'expiry_date': '2027-08-14'
            }
        },
        {
            'doc_id': 'doc-comp-salamah',
            'type_code': 'CIVIL_DEFENSE_LICENSE',
            'file_name': 'شهادة_سلامة_الدفاع_المدني_101477667.pdf',
            'storage_uri': '/ui/company_docs/شهادة سلامة تركيب أدوات الوقاية والحماية من الحريق.pdf',
            'issued_at': date(2026, 8, 25), # 1448-03-11 Hijri
            'expires_at': date(2027, 8, 13), # 1449-03-11 Hijri
            'notes': 'شهادة تركيب أدوات الوقاية والحماية من الحريق (فاتورة سلامة) من المديرية العامة للدفاع المدني برقم 101477667 لمقر المنشأة بحي العتيبية.',
            'meta': {
                'certificate_number': '101477667',
                'issuer': 'المديرية العامة للدفاع المدني - منصة سلامة',
                'issue_date_hijri': '1448-03-11',
                'issue_date': '2026-08-25',
                'expiry_date': '2027-08-13',
                'expiry_date_hijri': '1449-03-11',
                'products': [{'type': 'كاشف دخان', 'qty': 2}, {'type': 'طفاية حريق', 'qty': 2}]
            }
        },
        {
            'doc_id': 'doc-comp-activities',
            'type_code': 'COMMERCIAL_ACTIVITIES',
            'file_name': 'أنشطة_السجل_التجاري.jpeg',
            'storage_uri': '/ui/company_docs/أنشطة السجل التجاري.jpeg',
            'issued_at': date(2024, 1, 23),
            'expires_at': None,
            'notes': 'بيان الأنشطة التجارية الستة المعتمدة في السجل التجاري لنشاط الوساطة العقارية وإدارة الأملاك والتسويق والمزادات والبيع على الخارطة والخدمات العامة.',
            'meta': {
                'activities': [
                    {'code': '681010', 'name': 'شراء وبيع الاراضى والعقارات وتقسيمها وأنشطة البيع على الخارطة'},
                    {'code': '682010', 'name': 'الوساطة العقارية'},
                    {'code': '682020', 'name': 'إدارة الأملاك'},
                    {'code': '682044', 'name': 'المزادات العقارية'},
                    {'code': '682046', 'name': 'التسويق و الاعلان العقاري'},
                    {'code': '781014', 'name': 'أنشطة الخدمات العامة'}
                ]
            }
        }
    ]

    import hashlib
    for d in company_docs_to_insert:
        await conn.execute("DELETE FROM document_access_log WHERE document_id = $1", d['doc_id'])
        await conn.execute("DELETE FROM documents WHERE document_id = $1", d['doc_id'])
        
        doc_hash = hashlib.sha256(f"{d['doc_id']}-{d['file_name']}".encode()).hexdigest()
        await conn.execute("""
            INSERT INTO documents (
                document_id, organization_id, document_type_id,
                file_name, storage_uri, file_hash, version_no,
                issued_at, expires_at, status, uploaded_by_user_id,
                notes, metadata, created_at
            ) VALUES (
                $1, 'organization-1', $2,
                $3, $4, $5, 1,
                $6, $7, 'ACTIVE', 'user-1',
                $8, $9::jsonb, NOW()
            );
        """, d['doc_id'], dt_map[d['type_code']], d['file_name'], d['storage_uri'], doc_hash, d['issued_at'], d['expires_at'], d['notes'], json.dumps(d['meta']))
        print(f"  Inserted company document: {d['file_name']}")

    await conn.close()
    print(f"=== Migration of {db_name} completed successfully ===\n")

async def main():
    for db in ['re_db', 'redb']:
        await migrate_db(db)

if __name__ == '__main__':
    asyncio.run(main())
