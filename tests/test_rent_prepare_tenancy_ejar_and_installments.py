import pytest
import asyncpg
from datetime import date, timedelta
from app.services.workflow_engine import WorkflowEngine
from app.services.document_templates import render_contract_document


@pytest.mark.asyncio
async def test_contracts_table_has_ejar_column():
    """Verify contracts table has ejar_contract_number column."""
    conn = await asyncpg.connect(user="postgres", password="fAlnemari@1392", host="localhost", port=5432, database="re_db")
    try:
        col = await conn.fetchval("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'contracts' AND column_name = 'ejar_contract_number'
        """)
        assert col == 'ejar_contract_number', "Column ejar_contract_number should exist in contracts"
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_workflow_template_requires_tenancy_terms():
    """Verify workflow_templates has requires_fields tenancy_terms for TASK_RENT_PREPARE_TENANCY."""
    conn = await asyncpg.connect(user="postgres", password="fAlnemari@1392", host="localhost", port=5432, database="re_db")
    try:
        transitions_json = await conn.fetchval("""
            SELECT outcome_transitions FROM workflow_templates 
            WHERE template_id = 'TASK_RENT_PREPARE_TENANCY'
        """)
        import json
        t_data = json.loads(transitions_json) if isinstance(transitions_json, str) else transitions_json
        assert "AGREEMENT_EXECUTED" in t_data
        assert t_data["AGREEMENT_EXECUTED"].get("requires_fields") == "tenancy_terms"
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_execute_tenancy_agreement_with_ejar_and_custom_installments():
    """
    Test executing tenancy agreement with dual-mechanism Ejar contract number,
    custom installments breakdown, utilities, and party pre-approval.
    """
    conn = await asyncpg.connect(user="postgres", password="fAlnemari@1392", host="localhost", port=5432, database="re_db")
    try:
        # Find or create a test unit
        test_unit = await conn.fetchrow("""
            SELECT unit_id, rent_price, status, owner_customer_id FROM units 
            WHERE listing_purpose IN ('RENT', 'BOTH') AND status = 'AVAILABLE' 
            LIMIT 1
        """)
        if not test_unit:
            test_unit = await conn.fetchrow("""
                SELECT unit_id, rent_price, status, owner_customer_id FROM units LIMIT 1
            """)
            await conn.execute("UPDATE units SET status = 'AVAILABLE' WHERE unit_id = $1", test_unit["unit_id"])

        unit_id = test_unit["unit_id"]
        cust = await conn.fetchrow("SELECT customer_id FROM customers LIMIT 1")
        customer_id = cust["customer_id"] if cust else "cust-1"
        import uuid
        test_ejar_num = f"202611{uuid.uuid4().hex[:6]}"
        annual_rent = 50000.0
        custom_installments = [
            {"due_date": "2026-11-15", "amount": 25000.0},
            {"due_date": "2027-05-15", "amount": 25000.0}
        ]

        res = await WorkflowEngine.execute_tenancy_agreement(
            conn=conn,
            unit_id=unit_id,
            tenant_customer_id=customer_id,
            start_date=date(2026, 11, 15),
            end_date=date(2027, 11, 14),
            rent_amount=annual_rent,
            payment_frequency="SEMI_ANNUAL",
            deposit_amount=2500.0,
            contract_number=None,
            ejar_contract_number=test_ejar_num,
            contract_type="RESIDENTIAL",
            custom_installments=custom_installments,
            utility_terms="الكهرباء والمياه مستقلة على المستأجر، ورسوم النظافة على المؤجر.",
            maintenance_terms="الصيانة التشغيلية على المستأجر والهيكلية على المؤجر.",
            special_conditions="سكن عائلي فقط ولا يجوز التأجير من الباطن.",
            pre_approval_status="APPROVED_BY_BOTH",
            pre_approval_channel="WHATSAPP"
        )

        assert res["status"] == "SUCCESS"
        tenancy_id = res["tenancy_id"]
        assert tenancy_id is not None

        # 1. Verify tenancies table
        t_row = await conn.fetchrow("SELECT * FROM tenancies WHERE tenancy_id = $1", tenancy_id)
        assert t_row is not None
        assert t_row["ejar_contract_number"] == test_ejar_num
        assert t_row["contract_type"] == "RESIDENTIAL"
        assert float(t_row["rent_amount"]) == annual_rent
        assert t_row["status"] == "ACTIVE"

        # 2. Verify contracts table
        c_row = await conn.fetchrow("""
            SELECT * FROM contracts 
            WHERE ejar_contract_number = $1 OR contract_number = $1
        """, test_ejar_num)
        assert c_row is not None
        assert c_row["ejar_contract_number"] == test_ejar_num
        assert float(c_row["contract_value"]) == annual_rent
        assert c_row["status"] == "ACTIVE"

        # 3. Verify rent_collections installments
        rc_rows = await conn.fetch("""
            SELECT * FROM rent_collections WHERE tenancy_id = $1 ORDER BY due_date ASC
        """, tenancy_id)
        assert len(rc_rows) == 2
        assert float(rc_rows[0]["amount_due"]) == 25000.0
        assert float(rc_rows[1]["amount_due"]) == 25000.0

        # 4. Verify unit status updated to RENTED
        unit_st = await conn.fetchval("SELECT status FROM units WHERE unit_id = $1", unit_id)
        assert unit_st == "RENTED"

        # 5. Verify documents vault record and rendering
        doc_row = await conn.fetchrow("""
            SELECT * FROM documents 
            WHERE file_name LIKE $1
            ORDER BY created_at DESC LIMIT 1
        """, f"%{test_ejar_num}%")
        assert doc_row is not None
        import json
        meta = json.loads(doc_row["metadata"]) if isinstance(doc_row["metadata"], str) else doc_row["metadata"]
        assert meta["ejar_contract_number"] == test_ejar_num
        assert meta["pre_approval_status"] == "APPROVED_BY_BOTH"

        # Render document and check HTML
        rendered_html = render_contract_document(dict(doc_row), meta)
        assert "شبكة إيجار الموحدة" in rendered_html
        assert test_ejar_num in rendered_html
        assert "جدول دفعات وأقساط العقد المعتمد" in rendered_html
        assert "25,000.00" in rendered_html
        assert "الكهرباء والمياه مستقلة" in rendered_html
    finally:
        try:
            # Full cleanup of test entities to prevent test pollution in user inbox
            pattern = f"%{test_ejar_num}%"
            await conn.execute("DELETE FROM tasks WHERE title LIKE $1", pattern)
            c_ids = [r['contract_id'] for r in await conn.fetch("SELECT contract_id FROM contracts WHERE contract_number LIKE $1 OR ejar_contract_number LIKE $1", pattern)]
            t_ids = [r['tenancy_id'] for r in await conn.fetch("SELECT tenancy_id FROM tenancies WHERE contract_number LIKE $1 OR ejar_contract_number LIKE $1", pattern)]
            if c_ids:
                await conn.execute("DELETE FROM commissions WHERE contract_id = ANY($1::varchar[])", c_ids)
                await conn.execute("DELETE FROM invoices WHERE contract_id = ANY($1::varchar[])", c_ids)
            if t_ids:
                await conn.execute("DELETE FROM rent_collections WHERE tenancy_id = ANY($1::varchar[])", t_ids)
            await conn.execute("DELETE FROM documents WHERE file_name LIKE $1", pattern)
            await conn.execute("DELETE FROM activities WHERE description LIKE $1", pattern)
            await conn.execute("DELETE FROM unit_status_history WHERE reason LIKE $1", pattern)
            if c_ids:
                await conn.execute("DELETE FROM contracts WHERE contract_id = ANY($1::varchar[])", c_ids)
            if t_ids:
                await conn.execute("DELETE FROM tenancies WHERE tenancy_id = ANY($1::varchar[])", t_ids)
            if unit_id:
                await conn.execute("UPDATE units SET status = 'AVAILABLE' WHERE unit_id = $1", unit_id)
        except Exception:
            pass
        await conn.close()
