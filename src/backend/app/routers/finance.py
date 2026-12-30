import uuid
import json
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, status, Header
from fastapi.responses import HTMLResponse
import asyncpg
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, BaseMeta
from app.schemas.contracts import (
    ContractOut, ContractCreate, ContractUpdateIn, ContractDetailOut, ConvertReservationIn, ContractDraftPreviewIn, AdvanceContractIn,
    PaymentOut, PaymentCreate, RecordPaymentIn,
    CommissionOut, CommissionCreate,
    FinanceSummary,
    InvoiceOut, CollectInvoiceIn, GenerateFeeInvoicesIn, EditReferenceIn
)
from app.services.workflow_engine import WorkflowEngine
from app.services.audit_service import AuditService
from app.services.calculation_service import CalculationService
from app.services.document_templates import render_invoice_document, render_commission_settlement, render_payment_receipt_document, get_base_html_wrapper
from app.integrations.saudi import _encode_zatca_tlv, ZatcaFatooraAdapter

router = APIRouter(tags=["Contracts, Payments & Commissions"])

async def verify_finance_summary_access(conn: asyncpg.Connection, x_user_id: Optional[str]) -> None:
    """Verifies that the requesting user has central executive financial summary access privileges."""
    if not x_user_id:
        return
    roles = await conn.fetch(
        """
        SELECT r.role_code FROM user_roles ur
        JOIN roles r ON ur.role_id = r.role_id
        WHERE ur.user_id = $1
        """,
        x_user_id
    )
    role_codes = set(r["role_code"].upper() for r in roles if r.get("role_code"))
    allowed_roles = {
        "SYS_ADMIN", "ADMIN", "ACCOUNTANT", "AUDITOR",
        "GENERAL_MANAGER", "BRANCH_MANAGER", "SALES_MANAGER",
        "SALES_DIRECTOR", "DOCUMENT_CONTROL"
    }
    if role_codes.intersection(allowed_roles):
        return

    permissions = await conn.fetch(
        """
        SELECT p.code FROM user_roles ur
        JOIN role_permissions rp ON ur.role_id = rp.role_id
        JOIN permissions p ON rp.permission_id = p.permission_id
        WHERE ur.user_id = $1
        """,
        x_user_id
    )
    perm_codes = set(p["code"].upper() for p in permissions if p.get("code"))
    allowed_perms = {"PAYMENT_READ", "PAYMENT_WRITE", "ADMIN"}
    if perm_codes.intersection(allowed_perms):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Forbidden: You do not have permission to access financial records."
    )

async def verify_finance_access(conn: asyncpg.Connection, x_user_id: Optional[str]) -> None:
    """Verifies that the requesting user has financial module access privileges."""
    if not x_user_id:
        return
    # Check assigned roles
    roles = await conn.fetch(
        """
        SELECT r.role_code FROM user_roles ur
        JOIN roles r ON ur.role_id = r.role_id
        WHERE ur.user_id = $1
        """,
        x_user_id
    )
    role_codes = set(r["role_code"].upper() for r in roles if r.get("role_code"))
    allowed_roles = {
        "SYS_ADMIN", "ADMIN", "ACCOUNTANT", "AUDITOR",
        "GENERAL_MANAGER", "BRANCH_MANAGER", "SALES_MANAGER",
        "SALES_DIRECTOR", "DOCUMENT_CONTROL", "SALES_AGENT", "LEASING_AGENT"
    }
    if role_codes.intersection(allowed_roles):
        return

    # Check effective permissions
    permissions = await conn.fetch(
        """
        SELECT p.code FROM user_roles ur
        JOIN role_permissions rp ON ur.role_id = rp.role_id
        JOIN permissions p ON rp.permission_id = p.permission_id
        WHERE ur.user_id = $1
        """,
        x_user_id
    )
    perm_codes = set(p["code"].upper() for p in permissions if p.get("code"))
    allowed_perms = {"PAYMENT_READ", "PAYMENT_WRITE", "ADMIN", "SALES_WRITE", "LEAD_READ"}
    if perm_codes.intersection(allowed_perms):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Forbidden: You do not have permission to access financial records."
    )

CONTRACT_SELECT_QUERY = """
    SELECT 
        c.contract_id,
        c.reservation_id,
        r.reservation_number,
        COALESCE(r.customer_id, ten.tenant_customer_id, opp_r.customer_id, dir_l.customer_id) AS customer_id,
        COALESCE(
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END,
            CASE WHEN ten_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(ten_cust.company_name), '') <> '' THEN ten_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(ten_cust.first_name, ''), ' ', COALESCE(ten_cust.last_name, ''))), ''), ten_cust.company_name) END,
            CASE WHEN opp_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(opp_cust.company_name), '') <> '' THEN opp_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(opp_cust.first_name, ''), ' ', COALESCE(opp_cust.last_name, ''))), ''), opp_cust.company_name) END,
            CASE WHEN dir_l_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(dir_l_cust.company_name), '') <> '' THEN dir_l_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(dir_l_cust.first_name, ''), ' ', COALESCE(dir_l_cust.last_name, ''))), ''), dir_l_cust.company_name) END
        ) AS customer_name,
        COALESCE(cust.mobile, ten_cust.mobile, opp_cust.mobile, dir_l_cust.mobile) AS customer_mobile,
        COALESCE(r.unit_id, ten.unit_id, opp_u.unit_id, dir_l_u.unit_id) AS unit_id,
        COALESCE(
            CASE
                WHEN (SELECT count(*) FROM contract_units cu WHERE cu.contract_id = c.contract_id) > 1 THEN
                    (SELECT string_agg(u2.unit_number, ' + ' ORDER BY cu.sort_order) || ' (' || count(*) || ' وحدات)'
                     FROM contract_units cu JOIN units u2 ON cu.unit_id = u2.unit_id
                     WHERE cu.contract_id = c.contract_id)
                ELSE NULL
            END,
            CASE
                WHEN ten.tenancy_id IS NOT NULL AND (SELECT count(*) FROM tenancy_units tu WHERE tu.tenancy_id = ten.tenancy_id) > 1 THEN
                    (SELECT string_agg(u2.unit_number, ' + ' ORDER BY tu.sort_order) || ' (' || count(*) || ' وحدات)'
                     FROM tenancy_units tu JOIN units u2 ON tu.unit_id = u2.unit_id
                     WHERE tu.tenancy_id = ten.tenancy_id)
                ELSE NULL
            END,
            u.unit_number, ten_u.unit_number, opp_u.unit_number, dir_l_u.unit_number
        ) AS unit_number,
        COALESCE(u.owner_customer_id, ten_u.owner_customer_id, opp_u.owner_customer_id, dir_l_u.owner_customer_id) AS owner_customer_id,
        COALESCE(
            CASE WHEN owner_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(owner_cust.company_name), '') <> '' THEN owner_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(owner_cust.first_name, ''), ' ', COALESCE(owner_cust.last_name, ''))), ''), owner_cust.company_name) END,
            CASE WHEN ten_owner.customer_type = 'COMPANY' AND COALESCE(TRIM(ten_owner.company_name), '') <> '' THEN ten_owner.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(ten_owner.first_name, ''), ' ', COALESCE(ten_owner.last_name, ''))), ''), ten_owner.company_name) END,
            CASE WHEN opp_owner.customer_type = 'COMPANY' AND COALESCE(TRIM(opp_owner.company_name), '') <> '' THEN opp_owner.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(opp_owner.first_name, ''), ' ', COALESCE(opp_owner.last_name, ''))), ''), opp_owner.company_name) END,
            CASE WHEN dir_l_owner.customer_type = 'COMPANY' AND COALESCE(TRIM(dir_l_owner.company_name), '') <> '' THEN dir_l_owner.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(dir_l_owner.first_name, ''), ' ', COALESCE(dir_l_owner.last_name, ''))), ''), dir_l_owner.company_name) END
        ) AS unit_owner_name,
        COALESCE(owner_cust.mobile, ten_owner.mobile, opp_owner.mobile, dir_l_owner.mobile) AS unit_owner_mobile,
        c.contract_number,
        c.contract_type,
        c.start_date,
        c.end_date,
        CAST(COALESCE(c.contract_value, 0) AS FLOAT) AS contract_value,
        c.signed_at,
        c.status,
        CAST(COALESCE((SELECT SUM(amount_paid) FROM payments WHERE contract_id = c.contract_id), (SELECT SUM(amount_paid) FROM rent_collections rc WHERE rc.tenancy_id = ten.tenancy_id), 0) AS FLOAT) AS total_paid,
        CAST(COALESCE(c.contract_value, 0) - COALESCE((SELECT SUM(amount_paid) FROM payments WHERE contract_id = c.contract_id), (SELECT SUM(amount_paid) FROM rent_collections rc WHERE rc.tenancy_id = ten.tenancy_id), 0) AS FLOAT) AS outstanding_balance,
        ten.payment_frequency,
        ten.bank_name,
        ten.bank_iban,
        ten.bank_beneficiary,
        ten.maintenance_terms,
        COALESCE(ten.notes, '') AS notes,
        COALESCE(ten.ejar_contract_number, c.contract_number) AS ejar_contract_number,
        COALESCE(c.opportunity_id, r.opportunity_id, ten.opportunity_id, (SELECT opportunity_id FROM tasks WHERE (title LIKE '%' || c.contract_number || '%' OR title LIKE '%' || c.contract_id || '%') AND opportunity_id IS NOT NULL LIMIT 1), (SELECT opportunity_id FROM opportunities WHERE customer_id = ten_cust.customer_id ORDER BY created_at DESC LIMIT 1)) AS opportunity_id,
        COALESCE(c.lead_id, opp_r.lead_id, ten.lead_id, dir_l.lead_id, (SELECT lead_id FROM tasks WHERE (title LIKE '%' || c.contract_number || '%' OR title LIKE '%' || c.contract_id || '%') AND lead_id IS NOT NULL LIMIT 1), (SELECT lead_id FROM leads WHERE customer_id = ten_cust.customer_id ORDER BY created_at DESC LIMIT 1)) AS lead_id
    FROM contracts c
    LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
    LEFT JOIN opportunities opp_r ON COALESCE(c.opportunity_id, r.opportunity_id) = opp_r.opportunity_id
    LEFT JOIN leads dir_l ON COALESCE(c.lead_id, opp_r.lead_id) = dir_l.lead_id
    LEFT JOIN customers cust ON r.customer_id = cust.customer_id
    LEFT JOIN units u ON r.unit_id = u.unit_id
    LEFT JOIN customers owner_cust ON u.owner_customer_id = owner_cust.customer_id
    LEFT JOIN tenancies ten ON (c.contract_number = ten.contract_number OR c.contract_id = ten.contract_number)
    LEFT JOIN customers ten_cust ON ten.tenant_customer_id = ten_cust.customer_id
    LEFT JOIN units ten_u ON ten.unit_id = ten_u.unit_id
    LEFT JOIN customers ten_owner ON ten_u.owner_customer_id = ten_owner.customer_id
    LEFT JOIN customers opp_cust ON opp_r.customer_id = opp_cust.customer_id
    LEFT JOIN units opp_u ON (SELECT unit_id FROM opportunity_units WHERE opportunity_id = opp_r.opportunity_id ORDER BY is_primary DESC LIMIT 1) = opp_u.unit_id
    LEFT JOIN customers opp_owner ON opp_u.owner_customer_id = opp_owner.customer_id
    LEFT JOIN customers dir_l_cust ON dir_l.customer_id = dir_l_cust.customer_id
    LEFT JOIN units dir_l_u ON dir_l.unit_id = dir_l_u.unit_id
    LEFT JOIN customers dir_l_owner ON dir_l_u.owner_customer_id = dir_l_owner.customer_id
"""

@router.get("/finance/summary", response_model=ResponseEnvelope[FinanceSummary])
async def get_finance_summary(
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_summary_access(conn, x_user_id)
    total_contracts = await conn.fetchval("SELECT count(*) FROM contracts WHERE status NOT IN ('CANCELLED', 'TERMINATED')")
    total_contract_value = await conn.fetchval("SELECT COALESCE(SUM(contract_value), 0) FROM contracts WHERE status NOT IN ('CANCELLED', 'TERMINATED')")
    
    total_payments_due = await conn.fetchval("SELECT COALESCE(SUM(amount_due), 0) FROM payments WHERE status != 'CANCELLED'")
    total_payments_collected = await conn.fetchval("SELECT COALESCE(SUM(amount_paid), 0) FROM payments WHERE status != 'CANCELLED'")
    outstanding_receivables = float(total_payments_due) - float(total_payments_collected)

    total_commissions_amount = await conn.fetchval("SELECT COALESCE(SUM(amount), 0) FROM commissions WHERE status != 'CANCELLED'")
    paid_commissions_amount = await conn.fetchval("SELECT COALESCE(SUM(amount), 0) FROM commissions WHERE status = 'PAID'")
    pending_commissions_amount = float(total_commissions_amount) - float(paid_commissions_amount)

    summary = FinanceSummary(
        total_contracts=total_contracts,
        total_contract_value=float(total_contract_value),
        total_payments_collected=float(total_payments_collected),
        total_payments_due=float(total_payments_due),
        outstanding_receivables=max(0.0, outstanding_receivables),
        total_commissions_amount=float(total_commissions_amount),
        paid_commissions_amount=float(paid_commissions_amount),
        pending_commissions_amount=max(0.0, pending_commissions_amount)
    )
    return ResponseEnvelope(data=summary, meta=BaseMeta())

@router.get("/contracts", response_model=CollectionEnvelope[ContractOut])
async def list_contracts(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    status_filter: Optional[str] = Query(None, alias="status"),
    contract_type: Optional[str] = None,
    lead_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    search: Optional[str] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    offset = (page - 1) * page_size
    conditions = ["1=1", "(c.lead_id IS NOT NULL OR c.opportunity_id IS NOT NULL OR r.opportunity_id IS NOT NULL OR ten.lead_id IS NOT NULL OR ten.opportunity_id IS NOT NULL OR ten_cust.customer_id IS NOT NULL)"]
    params = []
    p_idx = 1

    if status_filter:
        conditions.append(f"c.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if contract_type:
        conditions.append(f"c.contract_type = ${p_idx}")
        params.append(contract_type.upper())
        p_idx += 1

    if lead_id:
        conditions.append(f"(c.lead_id = ${p_idx} OR opp_r.lead_id = ${p_idx} OR ten.lead_id = ${p_idx} OR dir_l.lead_id = ${p_idx})")
        params.append(lead_id)
        p_idx += 1

    if opportunity_id:
        conditions.append(f"(c.opportunity_id = ${p_idx} OR r.opportunity_id = ${p_idx} OR ten.opportunity_id = ${p_idx})")
        params.append(opportunity_id)
        p_idx += 1

    if search:
        conditions.append(f"""(
            c.contract_number ILIKE ${p_idx} 
            OR c.contract_id ILIKE ${p_idx}
            OR c.lead_id ILIKE ${p_idx}
            OR c.opportunity_id ILIKE ${p_idx}
            OR r.opportunity_id ILIKE ${p_idx}
            OR opp_r.lead_id ILIKE ${p_idx}
            OR ten.lead_id ILIKE ${p_idx}
            OR ten.opportunity_id ILIKE ${p_idx}
            OR dir_l.lead_id ILIKE ${p_idx}
            OR cust.first_name ILIKE ${p_idx} 
            OR cust.last_name ILIKE ${p_idx} 
            OR cust.company_name ILIKE ${p_idx} 
            OR ten_cust.first_name ILIKE ${p_idx} 
            OR ten_cust.last_name ILIKE ${p_idx} 
            OR ten_cust.company_name ILIKE ${p_idx} 
            OR opp_cust.first_name ILIKE ${p_idx}
            OR opp_cust.last_name ILIKE ${p_idx}
            OR opp_cust.company_name ILIKE ${p_idx}
            OR u.unit_number ILIKE ${p_idx}
            OR ten_u.unit_number ILIKE ${p_idx}
            OR opp_u.unit_number ILIKE ${p_idx}
        )""")
        params.append(f"%{search}%")
        p_idx += 1

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(
        f"""
        SELECT count(*) 
        FROM contracts c 
        LEFT JOIN reservations r ON c.reservation_id = r.reservation_id 
        LEFT JOIN opportunities opp_r ON COALESCE(c.opportunity_id, r.opportunity_id) = opp_r.opportunity_id
        LEFT JOIN leads dir_l ON COALESCE(c.lead_id, opp_r.lead_id) = dir_l.lead_id
        LEFT JOIN customers cust ON r.customer_id = cust.customer_id 
        LEFT JOIN units u ON r.unit_id = u.unit_id 
        LEFT JOIN tenancies ten ON (c.contract_number = ten.contract_number OR c.contract_id = ten.contract_number)
        LEFT JOIN customers ten_cust ON ten.tenant_customer_id = ten_cust.customer_id
        LEFT JOIN units ten_u ON ten.unit_id = ten_u.unit_id
        LEFT JOIN customers opp_cust ON opp_r.customer_id = opp_cust.customer_id
        LEFT JOIN units opp_u ON (SELECT unit_id FROM opportunity_units WHERE opportunity_id = opp_r.opportunity_id ORDER BY is_primary DESC LIMIT 1) = opp_u.unit_id
        WHERE {where_clause}
        """,
        *params
    )

    query = f"""
        {CONTRACT_SELECT_QUERY}
        WHERE {where_clause}
        ORDER BY CAST(substring(c.contract_id from '[0-9]+') AS INTEGER) DESC, c.signed_at DESC NULLS LAST
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [ContractOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.get("/contracts/draft-context", response_model=ResponseEnvelope[dict])
async def get_contract_draft_context(
    opportunity_id: Optional[str] = Query(None),
    lead_id: Optional[str] = Query(None),
    reservation_id: Optional[str] = Query(None),
    conn: asyncpg.Connection = Depends(get_db),
):
    """Returns pre-populated contract drafting parameters, party info, and installments schedule for TASK_CONTRACT_DRAFT."""
    res_row = None
    if reservation_id:
        res_row = await conn.fetchrow("SELECT * FROM reservations WHERE reservation_id = $1", reservation_id)
    if not res_row and opportunity_id:
        res_row = await conn.fetchrow(
            "SELECT * FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC LIMIT 1",
            opportunity_id,
        )
    if not res_row and lead_id:
        opp_from_lead = await conn.fetchval(
            "SELECT opportunity_id FROM opportunities WHERE lead_id = $1 ORDER BY created_at DESC LIMIT 1",
            lead_id,
        )
        if opp_from_lead:
            opportunity_id = opp_from_lead
            res_row = await conn.fetchrow(
                "SELECT * FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC LIMIT 1",
                opportunity_id,
            )

    eff_opp_id = opportunity_id or (res_row["opportunity_id"] if res_row else None)
    eff_lead_id = lead_id
    if not eff_lead_id and eff_opp_id:
        eff_lead_id = await conn.fetchval("SELECT lead_id FROM opportunities WHERE opportunity_id = $1", eff_opp_id)

    inq_type = "BUY"
    if eff_lead_id:
        inq_val = await conn.fetchval("SELECT inquiry_type FROM leads WHERE lead_id = $1", eff_lead_id)
        if inq_val:
            inq_type = str(inq_val).upper()

    c_type = "LEASE" if inq_type == "RENT" else "SALE"
    unit_id = res_row["unit_id"] if res_row else None
    customer_id = res_row["customer_id"] if res_row else None
    deposit_amt = float(res_row["deposit_amount"] or 0.0) if res_row else 0.0
    dep_method = (res_row["payment_method"] or "BANK_DEPOSIT") if res_row else "BANK_DEPOSIT"

    offer_row = None
    if eff_opp_id:
        offer_row = await conn.fetchrow(
            "SELECT * FROM offers WHERE opportunity_id = $1 ORDER BY (status = 'ACCEPTED') DESC, submitted_at DESC LIMIT 1",
            eff_opp_id,
        )

    unit_row = None
    if unit_id:
        unit_row = await conn.fetchrow(
            """
            SELECT u.unit_id, u.unit_number, u.asking_price, u.rent_price,
                   b.name AS building_name, COALESCE(p.name_ar, p.name_en) AS project_name,
                   CASE WHEN own.customer_type = 'COMPANY' AND COALESCE(TRIM(own.company_name), '') <> '' THEN own.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(own.first_name, ''), ' ', COALESCE(own.last_name, ''))), ''), own.company_name) END AS owner_name
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
            LEFT JOIN customers own ON u.owner_customer_id = own.customer_id
            WHERE u.unit_id = $1
            """,
            unit_id,
        )

    cust_name = None
    if customer_id:
        c_row = await conn.fetchrow(
            "SELECT CASE WHEN customer_type = 'COMPANY' AND COALESCE(TRIM(company_name), '') <> '' THEN company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, ''))), ''), company_name) END AS full_name FROM customers WHERE customer_id = $1",
            customer_id,
        )
        if c_row:
            cust_name = c_row["full_name"]

    contract_val = 0.0
    if offer_row and offer_row["offer_amount"]:
        contract_val = float(offer_row["offer_amount"])
    elif eff_opp_id:
        exp_val = await conn.fetchval("SELECT expected_value FROM opportunities WHERE opportunity_id = $1", eff_opp_id)
        if exp_val:
            contract_val = float(exp_val)
    if contract_val <= 0 and unit_row:
        contract_val = float((unit_row["rent_price"] if c_type == "LEASE" else unit_row["asking_price"]) or unit_row["asking_price"] or 0.0)

    sched = await WorkflowEngine._resolve_deal_installments_schedule(
        conn=conn,
        opportunity_id=eff_opp_id,
        lead_id=eff_lead_id,
    )
    if not sched and contract_val > 0:
        if deposit_amt > 0 and deposit_amt < contract_val:
            sched = [
                {
                    "seq": 1,
                    "name": "العربون المبدئي (تثبيت الحجز)",
                    "type": "DEPOSIT",
                    "method": dep_method,
                    "timing_type": "IMMEDIATE",
                    "timing_desc": "مسدد ومثبت بموجب سند الحجز",
                    "amount": round(deposit_amt, 2),
                },
                {
                    "seq": 2,
                    "name": "باقي ثمن العقار لدى مجلس الإفراغ العقاري" if c_type == "SALE" else "الدفعة التعاقدية المتبقية",
                    "type": "CONVEYANCE_CHECK",
                    "method": "CASHIER_CHECK",
                    "timing_type": "AT_CONVEYANCE",
                    "days_after": 0,
                    "timing_desc": "لدى مجلس الإفراغ العقاري (يوم الإفراغ)",
                    "amount": round(contract_val - deposit_amt, 2),
                },
            ]
        else:
            sched = [
                {
                    "seq": 1,
                    "name": "إجمالي قيمة العقد لدى الإفراغ والتوثيق",
                    "type": "CONVEYANCE_CHECK",
                    "method": "CASHIER_CHECK",
                    "timing_type": "AT_CONVEYANCE",
                    "days_after": 0,
                    "timing_desc": "لدى مجلس الإفراغ العقاري",
                    "amount": round(contract_val, 2),
                }
            ]

    default_conditions = ""
    if offer_row and offer_row.get("concessions_details"):
        default_conditions = str(offer_row["concessions_details"])

    return ResponseEnvelope(
        data={
            "reservation_id": res_row["reservation_id"] if res_row else None,
            "reservation_number": res_row["reservation_number"] if res_row else None,
            "opportunity_id": eff_opp_id,
            "lead_id": eff_lead_id,
            "unit_id": unit_id,
            "unit_number": unit_row["unit_number"] if unit_row else None,
            "property_name": (
                f"{unit_row['project_name'] or unit_row['building_name'] or 'العقار'} - وحدة {unit_row['unit_number']}"
                if unit_row else None
            ),
            "owner_name": unit_row["owner_name"] if unit_row else None,
            "customer_id": customer_id,
            "customer_name": cust_name,
            "contract_type": c_type,
            "contract_value": contract_val,
            "deposit_amount": deposit_amt,
            "deposit_payment_method": dep_method,
            "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=365 if c_type == "LEASE" else 30)).isoformat(),
            "installments_schedule": sched or [],
            "special_conditions": default_conditions,
        },
        meta=BaseMeta(),
    )


@router.post("/contracts/draft-preview-html", response_class=HTMLResponse)
async def preview_contract_draft_html(
    payload: ContractDraftPreviewIn,
    conn: asyncpg.Connection = Depends(get_db),
):
    """
    Renders a live, non-mutating HTML preview of the official contract draft (Sale or Lease)
    with full DB party/unit hydration and the drafter's live clauses & installment schedule
    so the executor can review and verify the contract before submitting for legal approval.
    """
    from app.routers.documents import hydrate_document_metadata
    from app.services.document_templates import render_document_html

    res_row = None
    if payload.reservation_id:
        res_row = await conn.fetchrow("SELECT * FROM reservations WHERE reservation_id = $1", payload.reservation_id)
    elif payload.opportunity_id:
        res_row = await conn.fetchrow(
            "SELECT * FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC LIMIT 1",
            payload.opportunity_id,
        )

    eff_opp_id = payload.opportunity_id or (res_row["opportunity_id"] if res_row else None)
    eff_lead_id = payload.lead_id
    if not eff_lead_id and eff_opp_id:
        eff_lead_id = await conn.fetchval("SELECT lead_id FROM opportunities WHERE opportunity_id = $1", eff_opp_id)
    eff_unit_id = payload.unit_id or (res_row["unit_id"] if res_row else None)
    eff_cust_id = payload.customer_id or (res_row["customer_id"] if res_row else None)

    c_type = (payload.contract_type or "SALE").upper()
    doc_type_code = "LEASE" if c_type == "LEASE" else "SALE_CONTRACT"
    doc_type_name = (
        "مسودة عقد إيجار موحد — للمراجعة قبل الاعتماد القانوني"
        if c_type == "LEASE"
        else "مسودة عقد بيع وتمليك عقاري رسمي — للمراجعة قبل الاعتماد القانوني"
    )
    c_count = await conn.fetchval("SELECT count(*) + 1 FROM contracts")
    preview_c_num = f"DRAFT-CON-{int(c_count or 1):06d}"

    synthetic_doc: Dict[str, Any] = {
        "document_id": preview_c_num,
        "document_type_code": doc_type_code,
        "document_type_name": doc_type_name,
        "customer_id": eff_cust_id,
        "unit_id": eff_unit_id,
        "lead_id": eff_lead_id,
        "opportunity_id": eff_opp_id,
        "contract_number": preview_c_num,
        "issued_at": payload.start_date or date.today().isoformat(),
        "status": "DRAFT",
        "notes": payload.special_conditions,
        "metadata": {},
    }
    hydrated_meta = await hydrate_document_metadata(conn, synthetic_doc)
    hydrated_meta["contract_number"] = preview_c_num
    hydrated_meta["contract_status"] = "DRAFT"
    hydrated_meta["is_draft_preview"] = True
    hydrated_meta["inquiry_type"] = "RENT" if c_type == "LEASE" else "BUY"
    if payload.contract_value is not None and payload.contract_value > 0:
        hydrated_meta["contract_amount"] = float(payload.contract_value)
        hydrated_meta["offer_amount"] = float(payload.contract_value)
    if payload.start_date:
        hydrated_meta["start_date"] = payload.start_date
    if payload.end_date:
        hydrated_meta["end_date"] = payload.end_date
    if payload.installments_schedule:
        hydrated_meta["installments_schedule"] = payload.installments_schedule
    if payload.special_conditions is not None:
        hydrated_meta["special_conditions"] = payload.special_conditions
    if payload.bank_name:
        hydrated_meta["bank_name"] = payload.bank_name
    if payload.bank_iban:
        hydrated_meta["bank_iban"] = payload.bank_iban
    if payload.bank_beneficiary:
        hydrated_meta["bank_beneficiary"] = payload.bank_beneficiary

    synthetic_doc["metadata"] = hydrated_meta
    html_out = render_document_html(synthetic_doc)
    draft_banner = """
    <div style="background:#fffbeb; border:2px dashed #f59e0b; color:#92400e; padding:10px 16px; margin:12px auto; max-width:900px; border-radius:8px; font-family:'Cairo','Tajawal',sans-serif; font-weight:700; text-align:center; direction:rtl;">
        📝 معاينة مسودة العقد الرسمي قبل الإرسال للمراجعة القانونية والاعتماد الداخلي — (نسخة مسودة غير نهائية قابلة للتعديل قبل الاعتماد)
    </div>
    """
    html_out = html_out.replace("<body>", f"<body>{draft_banner}", 1)
    return HTMLResponse(content=html_out)


@router.get("/contracts/{contract_id}", response_model=ResponseEnvelope[ContractDetailOut])
async def get_contract_detail(
    contract_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    c_row = await conn.fetchrow(f"{CONTRACT_SELECT_QUERY} WHERE c.contract_id = $1", contract_id)
    if not c_row:
        raise HTTPException(status_code=404, detail="Contract not found")
    contract = ContractOut(**dict(c_row))

    # Payments
    pay_rows = await conn.fetch(
        """
        SELECT 
            payment_id, contract_id, payment_reference, due_date,
            CAST(amount_due AS FLOAT) AS amount_due,
            CAST(amount_paid AS FLOAT) AS amount_paid,
            CAST(amount_due - amount_paid AS FLOAT) AS remaining_balance,
            paid_at, method, status, notes
        FROM payments
        WHERE contract_id = $1
        ORDER BY due_date ASC, payment_id ASC
        """,
        contract_id
    )
    if not pay_rows and c_row and c_row["contract_number"]:
        rc_rows = await conn.fetch(
            """
            SELECT 
                rc.rent_collection_id AS payment_id,
                $1 AS contract_id,
                rc.rent_collection_id AS payment_reference,
                rc.due_date,
                CAST(rc.amount_due AS FLOAT) AS amount_due,
                CAST(rc.amount_paid AS FLOAT) AS amount_paid,
                CAST(rc.amount_due - rc.amount_paid AS FLOAT) AS remaining_balance,
                rc.paid_at,
                'RENT_INSTALLMENT' AS method,
                rc.status
            FROM rent_collections rc
            JOIN tenancies ten ON rc.tenancy_id = ten.tenancy_id
            WHERE ten.contract_number = $2 OR ten.tenancy_id = $2
            ORDER BY rc.due_date ASC
            """,
            contract_id, c_row["contract_number"]
        )
        payments = [PaymentOut(**dict(r)) for r in rc_rows]
    else:
        payments = [PaymentOut(**dict(r)) for r in pay_rows]

    # Commissions
    comm_rows = await conn.fetch(
        """
        SELECT 
            c.commission_id, c.contract_id, c.user_id,
            u.full_name AS user_name,
            c.commission_type,
            CAST(c.rate AS FLOAT) AS rate,
            CAST(c.amount AS FLOAT) AS amount,
            c.status, c.approved_at, c.paid_at,
            c.compensation_type,
            CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
            CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
            CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
            CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
            c.calculation_notes
        FROM commissions c
        LEFT JOIN users u ON c.user_id = u.user_id
        WHERE c.contract_id = $1
        ORDER BY c.amount DESC
        """,
        contract_id
    )
    commissions = [CommissionOut(**dict(r)) for r in comm_rows]

    return ResponseEnvelope(
        data=ContractDetailOut(contract=contract, payments=payments, commissions=commissions),
        meta=BaseMeta()
    )

@router.post("/contracts", response_model=ResponseEnvelope[ContractOut], status_code=status.HTTP_201_CREATED)
async def create_contract(payload: ContractCreate, conn: asyncpg.Connection = Depends(get_db)):
    res_lead = None
    res_opp = None
    if payload.reservation_id:
        r_info = await conn.fetchrow("SELECT r.opportunity_id, o.lead_id FROM reservations r LEFT JOIN opportunities o ON r.opportunity_id = o.opportunity_id WHERE r.reservation_id = $1", payload.reservation_id)
        if r_info:
            res_opp = r_info["opportunity_id"]
            res_lead = r_info["lead_id"]

    contract_id = await conn.fetchval(
        """
        INSERT INTO contracts (
            reservation_id, contract_number, contract_type,
            start_date, end_date, contract_value, signed_at, status,
            lead_id, opportunity_id
        ) VALUES (
            $1, $2, $3, $4, $5, $6, now(), $7, $8, $9
        ) RETURNING contract_id
        """,
        payload.reservation_id, payload.contract_number, payload.contract_type.upper(),
        payload.start_date, payload.end_date, payload.contract_value, payload.status.upper(),
        res_lead, res_opp
    )

    row = await conn.fetchrow(f"{CONTRACT_SELECT_QUERY} WHERE c.contract_id = $1", contract_id)
    return ResponseEnvelope(data=ContractOut(**dict(row)), meta=BaseMeta())


@router.patch("/contracts/{contract_id}", response_model=ResponseEnvelope[ContractOut])
async def update_contract(
    contract_id: str,
    payload: ContractUpdateIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    await verify_finance_access(conn, x_user_id)
    existing = await conn.fetchrow("SELECT * FROM contracts WHERE contract_id = $1", contract_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Contract not found")

    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"]:
        data["status"] = data["status"].upper()
    if data:
        sets = []
        params = []
        for idx, (col, val) in enumerate(data.items(), start=1):
            sets.append(f"{col} = ${idx}")
            params.append(val)
        params.append(contract_id)
        async with conn.transaction():
            await conn.execute(f"UPDATE contracts SET {', '.join(sets)} WHERE contract_id = ${len(params)}", *params)
            if data.get("status") in ("EXPIRED", "TERMINATED", "CANCELLED") and (existing.get("contract_type") or "").upper() != "SALE":
                if existing.get("contract_number"):
                    await conn.execute(
                        "UPDATE tenancies SET status = $1 WHERE (contract_number = $2 OR tenancy_id = $2) AND status = 'ACTIVE'",
                        data["status"], existing["contract_number"],
                    )
                unit_ids = set()
                cu_rows = await conn.fetch("SELECT unit_id FROM contract_units WHERE contract_id = $1", contract_id)
                for cu in cu_rows:
                    if cu["unit_id"]:
                        unit_ids.add(cu["unit_id"])
                if existing.get("contract_number"):
                    t_units = await conn.fetch(
                        """
                        SELECT unit_id FROM tenancies WHERE contract_number = $1 OR tenancy_id = $1
                        UNION
                        SELECT tu.unit_id FROM tenancy_units tu JOIN tenancies t ON tu.tenancy_id = t.tenancy_id
                        WHERE t.contract_number = $1 OR t.tenancy_id = $1
                        """,
                        existing["contract_number"],
                    )
                    for tu in t_units:
                        if tu["unit_id"]:
                            unit_ids.add(tu["unit_id"])
                if existing.get("reservation_id"):
                    r_uid = await conn.fetchval("SELECT unit_id FROM reservations WHERE reservation_id = $1", existing["reservation_id"])
                    if r_uid:
                        unit_ids.add(r_uid)
                if existing.get("opportunity_id"):
                    o_uids = await conn.fetch("SELECT unit_id FROM opportunity_units WHERE opportunity_id = $1", existing["opportunity_id"])
                    for ou in o_uids:
                        unit_ids.add(ou["unit_id"])
                for uid in unit_ids:
                    await WorkflowEngine.release_unit_for_brokerage_readiness(
                        conn, uid,
                        f"انتهاء/إنهاء العقد {existing.get('contract_number') or contract_id} ({data['status']}) مع حفظ الوثائق وتهيئة الوحدة للوساطة",
                        changed_by_user_id=x_user_id,
                    )
            await AuditService.record(conn, "CONTRACT", contract_id, "UPDATE", user_id=x_user_id, old_val=dict(existing), new_val=data)

    row = await conn.fetchrow(f"{CONTRACT_SELECT_QUERY} WHERE c.contract_id = $1", contract_id)
    return ResponseEnvelope(data=ContractOut(**dict(row)), meta=BaseMeta())


@router.post("/contracts/process-expirations", response_model=ResponseEnvelope[Dict[str, Any]])
async def trigger_contract_expirations(
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    """Runs contract expiration check: marks expired non-SALE contracts & tenancies EXPIRED, preserves documents, and returns units to AVAILABLE."""
    await verify_finance_access(conn, x_user_id)
    result = await WorkflowEngine.process_expired_contracts(conn)
    return ResponseEnvelope(data=result, meta=BaseMeta())


@router.get("/contracts/{contract_id}/payments", response_model=CollectionEnvelope[PaymentOut])
async def list_contract_payments(
    contract_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    await verify_finance_access(conn, x_user_id)
    exists = await conn.fetchval("SELECT 1 FROM contracts WHERE contract_id = $1", contract_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Contract not found")
    rows = await conn.fetch(
        """
        SELECT payment_id, contract_id, payment_reference, due_date,
               CAST(amount_due AS FLOAT) AS amount_due,
               CAST(amount_paid AS FLOAT) AS amount_paid,
               CAST(amount_due - amount_paid AS FLOAT) AS remaining_balance,
               paid_at, method, status, notes
        FROM payments WHERE contract_id = $1 ORDER BY due_date ASC NULLS LAST
        """,
        contract_id,
    )
    items = [PaymentOut(**dict(r)) for r in rows]
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=max(1, len(items)), total=len(items)))


@router.post("/contracts/{contract_id}/payments", response_model=ResponseEnvelope[PaymentOut], status_code=status.HTTP_201_CREATED)
async def create_contract_payment(
    contract_id: str,
    payload: PaymentCreate,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    await verify_finance_access(conn, x_user_id)
    con = await conn.fetchrow("SELECT contract_id, contract_number FROM contracts WHERE contract_id = $1", contract_id)
    if not con:
        raise HTTPException(status_code=404, detail="Contract not found")

    pay_ref = payload.payment_reference or (f"IDEM-{idempotency_key}" if idempotency_key else None)
    if pay_ref:
        dup = await conn.fetchrow(
            """
            SELECT payment_id, contract_id, payment_reference, due_date,
                   CAST(amount_due AS FLOAT) AS amount_due, CAST(amount_paid AS FLOAT) AS amount_paid,
                   CAST(amount_due - amount_paid AS FLOAT) AS remaining_balance, paid_at, method, status, notes
            FROM payments WHERE contract_id = $1 AND payment_reference = $2
            """,
            contract_id, pay_ref,
        )
        if dup:
            return ResponseEnvelope(data=PaymentOut(**dict(dup)), meta=BaseMeta())

    pay_id = await get_next_id(conn, "payments", "payment")
    if not pay_ref:
        pay_ref = f"PAY-{pay_id.split('-')[-1].zfill(6)}"
    due_dt = payload.due_date or date.today()

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO payments (payment_id, contract_id, payment_reference, due_date, amount_due, amount_paid, status)
            VALUES ($1, $2, $3, $4, $5, 0, 'DUE')
            """,
            pay_id, contract_id, pay_ref, due_dt, payload.amount_due,
        )
        await AuditService.record(
            conn, "PAYMENT", pay_id, "CREATE", user_id=x_user_id,
            new_val={"contract_id": contract_id, "payment_reference": pay_ref, "amount_due": payload.amount_due},
        )

    row = await conn.fetchrow(
        """
        SELECT payment_id, contract_id, payment_reference, due_date,
               CAST(amount_due AS FLOAT) AS amount_due, CAST(amount_paid AS FLOAT) AS amount_paid,
               CAST(amount_due - amount_paid AS FLOAT) AS remaining_balance, paid_at, method, status, notes
        FROM payments WHERE payment_id = $1
        """,
        pay_id,
    )
    return ResponseEnvelope(data=PaymentOut(**dict(row)), meta=BaseMeta())


@router.get("/contracts/{contract_id}/commissions", response_model=CollectionEnvelope[CommissionOut])
async def list_contract_commissions(
    contract_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    await verify_finance_access(conn, x_user_id)
    exists = await conn.fetchval("SELECT 1 FROM contracts WHERE contract_id = $1", contract_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Contract not found")
    rows = await conn.fetch(
        """
        SELECT c.commission_id, c.contract_id, c.user_id, u.full_name AS user_name,
               c.commission_type, CAST(c.rate AS FLOAT) AS rate, CAST(c.amount AS FLOAT) AS amount,
               c.status, c.approved_at, c.paid_at, c.compensation_type,
               CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
               CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
               CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
               CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
               c.calculation_notes
        FROM commissions c LEFT JOIN users u ON c.user_id = u.user_id
        WHERE c.contract_id = $1 ORDER BY c.commission_id DESC
        """,
        contract_id,
    )
    items = [CommissionOut(**dict(r)) for r in rows]
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=max(1, len(items)), total=len(items)))


@router.post("/contracts/{contract_id}/commissions", response_model=ResponseEnvelope[CommissionOut], status_code=status.HTTP_201_CREATED)
async def create_contract_commission(
    contract_id: str,
    payload: CommissionCreate,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    await verify_finance_access(conn, x_user_id)
    con = await conn.fetchrow("SELECT contract_id, contract_value FROM contracts WHERE contract_id = $1", contract_id)
    if not con:
        raise HTTPException(status_code=404, detail="Contract not found")
    if payload.rate is not None and payload.rate > 2.5:
        raise HTTPException(status_code=400, detail="Brokerage commission rate cannot exceed statutory 2.5% ceiling (Article 19).")

    comm_id = await conn.fetchval("SELECT ('comm-' || nextval('seq_commissions_id'))")
    deal_val = float(con["contract_value"] or 0.0)
    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO commissions (
                commission_id, contract_id, user_id, commission_type, rate, amount, status,
                compensation_type, gross_deal_value, gross_brokerage_amount, gov_fees_deducted, net_commission_base
            ) VALUES ($1, $2, $3, $4, $5, $6, 'PENDING', 'COMMISSION', $7, $6, 0, $6)
            """,
            comm_id, contract_id, payload.user_id, payload.commission_type.upper(),
            payload.rate or 2.5, payload.amount, deal_val,
        )
        await AuditService.record(
            conn, "COMMISSION", comm_id, "CREATE", user_id=x_user_id,
            new_val={"contract_id": contract_id, "user_id": payload.user_id, "rate": payload.rate, "amount": payload.amount},
        )

    row = await conn.fetchrow(
        """
        SELECT c.commission_id, c.contract_id, c.user_id, u.full_name AS user_name,
               c.commission_type, CAST(c.rate AS FLOAT) AS rate, CAST(c.amount AS FLOAT) AS amount,
               c.status, c.approved_at, c.paid_at, c.compensation_type,
               CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
               CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
               CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
               CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
               c.calculation_notes
        FROM commissions c LEFT JOIN users u ON c.user_id = u.user_id
        WHERE c.commission_id = $1
        """,
        comm_id,
    )
    return ResponseEnvelope(data=CommissionOut(**dict(row)), meta=BaseMeta())

@router.post("/reservations/{reservation_id}/initiate-contract", response_model=ResponseEnvelope[ContractOut], status_code=status.HTTP_201_CREATED)
async def initiate_contract(
    reservation_id: str,
    payload: ConvertReservationIn,
    conn: asyncpg.Connection = Depends(get_db),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    try:
        async with conn.transaction():
            res = await WorkflowEngine.initiate_contract_draft(
                conn=conn,
                reservation_id=reservation_id,
                contract_type=payload.contract_type or "SALE",
                contract_value=payload.contract_value,
                start_date=payload.start_date,
                end_date=payload.end_date,
                user_id=x_user_id,
                installments_schedule=payload.installments_schedule,
                special_conditions=payload.special_conditions,
            )
            contract_id = res["contract_id"]
            row = await conn.fetchrow(f"{CONTRACT_SELECT_QUERY} WHERE c.contract_id = $1", contract_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return ResponseEnvelope(data=ContractOut(**dict(row)), meta=BaseMeta())

@router.post("/contracts/{contract_id}/advance", response_model=ResponseEnvelope[dict])
async def advance_contract(
    contract_id: str,
    payload: AdvanceContractIn,
    conn: asyncpg.Connection = Depends(get_db),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    try:
        async with conn.transaction():
            res = await WorkflowEngine.advance_contract_lifecycle(
                conn=conn,
                contract_id=contract_id,
                action=payload.action,
                payload={"notes": payload.notes} if payload.notes else None,
                user_id=x_user_id
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return ResponseEnvelope(data=res, meta=BaseMeta())

@router.post("/reservations/{reservation_id}/convert-to-contract", response_model=ResponseEnvelope[ContractOut], status_code=status.HTTP_201_CREATED)
async def convert_reservation_to_contract(
    reservation_id: str,
    payload: ConvertReservationIn,
    conn: asyncpg.Connection = Depends(get_db),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    async with conn.transaction():
        # 1. Fetch reservation
        res = await conn.fetchrow(
            """
            SELECT reservation_id, opportunity_id, unit_id, customer_id, deposit_amount, payment_method, status
            FROM reservations
            WHERE reservation_id = $1
            """,
            reservation_id
        )
        if not res:
            raise HTTPException(status_code=404, detail="Reservation not found")
        if res["status"] == "CONVERTED":
            raise HTTPException(status_code=400, detail="Reservation has already been converted to a contract")

        # Guard against duplicate contracts for the same reservation
        existing_contract = await conn.fetchrow(
            """
            SELECT contract_id, contract_number, status 
            FROM contracts 
            WHERE reservation_id = $1 AND status NOT IN ('CANCELLED', 'TERMINATED')
            ORDER BY contract_id DESC LIMIT 1
            """,
            reservation_id
        )
        if existing_contract:
            raise HTTPException(
                status_code=400,
                detail=f"يوجد عقد مرتبط بهذا الحجز مسبقاً برقم {existing_contract['contract_number']} بحالة ({existing_contract['status']}). لا يمكن إنشاء عقد مكرر لنفس الحجز."
            )

        # 2. Get accepted offer price, opportunity expected_value, or unit asking price
        if payload.contract_value:
            contract_val = payload.contract_value
        else:
            offer_val = await conn.fetchval(
                "SELECT offer_amount FROM offers WHERE opportunity_id = $1 AND status = 'ACCEPTED' ORDER BY submitted_at DESC LIMIT 1",
                res["opportunity_id"]
            ) if res["opportunity_id"] else None
            if not offer_val and res["opportunity_id"]:
                offer_val = await conn.fetchval("SELECT expected_value FROM opportunities WHERE opportunity_id = $1", res["opportunity_id"])
            unit_price = await conn.fetchval("SELECT asking_price FROM units WHERE unit_id = $1", res["unit_id"])
            contract_val = float(offer_val) if offer_val else (float(unit_price) if unit_price else 500000.0)

        # 3. Generate contract number
        next_num = await conn.fetchval("SELECT count(*) + 1 FROM contracts")
        contract_number = payload.contract_number or f"CON-{next_num:06d}"

        res_lead_id = await conn.fetchval("SELECT lead_id FROM opportunities WHERE opportunity_id = $1", res["opportunity_id"]) if res["opportunity_id"] else None
        sched_data = await WorkflowEngine._resolve_deal_installments_schedule(
            conn=conn,
            opportunity_id=res["opportunity_id"],
            lead_id=res_lead_id,
            explicit_schedule=payload.installments_schedule,
        )
        sched_json = json.dumps(sched_data, ensure_ascii=False) if sched_data else None

        # 4. Insert contract
        contract_id = await conn.fetchval(
            """
            INSERT INTO contracts (
                reservation_id, contract_number, contract_type,
                start_date, end_date, contract_value, signed_at, status,
                lead_id, opportunity_id, installments_schedule
            ) VALUES (
                $1, $2, $3, $4, $5, $6, now(), 'SIGNED', $7, $8, $9::jsonb
            ) RETURNING contract_id
            """,
            reservation_id, contract_number, payload.contract_type.upper(),
            payload.start_date or date.today(), payload.end_date, contract_val,
            res_lead_id, res["opportunity_id"], sched_json
        )

        # 5. Mark reservation as CONVERTED
        await conn.execute("UPDATE reservations SET status = 'CONVERTED' WHERE reservation_id = $1", reservation_id)

        # 6. Update Unit status to SOLD with unit_status_history
        await conn.execute("UPDATE units SET status = 'SOLD', updated_at = now() WHERE unit_id = $1", res["unit_id"])
        hist_id = await conn.fetchval("SELECT 'ush-' || nextval('seq_unit_status_history_id')")
        await conn.execute(
            """
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, changed_at, reason
            ) VALUES ($1, $2, 'RESERVED', 'SOLD', $3, now(), $4)
            """,
            hist_id, res["unit_id"], x_user_id, f"تم تحويل الحجز إلى عقد بيع نافذ {contract_number}"
        )

        # 7. Create payment schedule (multi-installment if defined, otherwise deposit + remaining)
        deposit = float(res["deposit_amount"] or 0)
        res_dep_method = res.get("payment_method") or "BANK_DEPOSIT"
        pay_idx = await conn.fetchval("SELECT count(*) + 1 FROM payments")
        if sched_data and isinstance(sched_data, list) and len(sched_data) > 0:
            for inst in sched_data:
                inst_amt = float(inst.get("amount") or 0)
                if inst_amt <= 0:
                    continue
                inst_type = (inst.get("type") or "").upper()
                inst_method = inst.get("method") or (res_dep_method if inst_type == "DEPOSIT" else "CASHIER_CHECK")
                inst_name = inst.get("name") or ("العربون المبدئي (تثبيت الحجز)" if inst_type == "DEPOSIT" else "دفعة مجدولة")
                if inst_type == "DEPOSIT":
                    await conn.execute(
                        """
                        INSERT INTO payments (contract_id, payment_reference, due_date, amount_due, amount_paid, paid_at, method, status, notes)
                        VALUES ($1, $2, CURRENT_DATE, $3, $3, now(), $4, 'PAID', $5)
                        """,
                        contract_id, f"PAY-{pay_idx:06d}", inst_amt, inst_method, inst_name
                    )
                else:
                    days_after = int(inst.get("days_after") or 0)
                    timing_type = (inst.get("timing_type") or "").upper()
                    if timing_type == "DATE" and inst.get("due_date"):
                        due_dt = WorkflowEngine._coerce_date_value(inst.get("due_date"), default_val=date.today())
                    elif timing_type == "DAYS_AFTER" and days_after > 0:
                        due_dt = date.today() + timedelta(days=days_after)
                    else:
                        due_dt = date.today()
                    await conn.execute(
                        """
                        INSERT INTO payments (contract_id, payment_reference, due_date, amount_due, amount_paid, method, status, notes)
                        VALUES ($1, $2, $3, $4, $5, 0, $6, 'DUE', $7)
                        """,
                        contract_id, f"PAY-{pay_idx:06d}", due_dt, inst_amt, inst_method, inst_name
                    )
                pay_idx += 1
        elif deposit > 0:
            await conn.execute(
                """
                INSERT INTO payments (contract_id, payment_reference, due_date, amount_due, amount_paid, paid_at, method, status, notes)
                VALUES ($1, $2, CURRENT_DATE, $3, $3, now(), $4, 'PAID', 'العربون المبدئي (تثبيت الحجز)')
                """,
                contract_id, f"PAY-{pay_idx:06d}", deposit, res_dep_method
            )
            pay_idx += 1
            remaining = max(0.0, contract_val - deposit)
            if remaining > 0:
                await conn.execute(
                    """
                    INSERT INTO payments (contract_id, payment_reference, due_date, amount_due, amount_paid, status, notes)
                    VALUES ($1, $2, CURRENT_DATE + 30, $3, 0, 'DUE', 'باقي قيمة العقد')
                    """,
                    contract_id, f"PAY-{pay_idx:06d}", remaining
                )
        else:
            await conn.execute(
                """
                INSERT INTO payments (contract_id, payment_reference, due_date, amount_due, amount_paid, status, notes)
                VALUES ($1, $2, CURRENT_DATE + 14, $3, 0, 'DUE', 'إجمالي قيمة العقد')
                """,
                contract_id, f"PAY-{pay_idx:06d}", contract_val
            )

        # 8. Calculate and assign broker commission based on agent compensation profile
        agent_id = await conn.fetchval("SELECT assigned_user_id FROM units WHERE unit_id = $1", res["unit_id"])
        if not agent_id:
            agent_id = await conn.fetchval("SELECT user_id FROM users LIMIT 1")
        if agent_id:
            agent_profile = await conn.fetchrow("""
                SELECT user_id, full_name, compensation_type, 
                       CAST(base_salary AS FLOAT) AS base_salary,
                       CAST(sales_commission_rate AS FLOAT) AS sales_commission_rate,
                       CAST(rent_commission_rate AS FLOAT) AS rent_commission_rate,
                       CAST(sales_fixed_cut AS FLOAT) AS sales_fixed_cut,
                       CAST(rent_fixed_cut AS FLOAT) AS rent_fixed_cut
                FROM users WHERE user_id = $1
            """, agent_id)

            calc = CalculationService.calculate_agent_commission(
                transaction_type="SALE",
                deal_value=contract_val,
                agent_profile=dict(agent_profile) if agent_profile else None
            )

            comm_id = await conn.fetchval("SELECT ('comm-' || nextval('seq_commissions_id'))")
            await conn.execute(
                """
                INSERT INTO commissions (
                    commission_id, contract_id, user_id, commission_type, rate, amount, status,
                    compensation_type, gross_deal_value, gross_brokerage_amount,
                    gov_fees_deducted, net_commission_base, calculation_notes
                )
                VALUES ($1, $2, $3, 'SALES', $4, $5, $6, $7, $8, $9, $10, $11, $12)
                """,
                comm_id, contract_id, agent_id, calc["rate"], calc["amount"], calc["status"],
                calc["compensation_type"], calc["gross_deal_value"], calc["gross_brokerage_amount"],
                calc["gov_fees_deducted"], calc["net_commission_base"], calc["calculation_notes"]
            )

        # 9. Register Activity ACT_CONTRACT_SIGNED
        opp_id = await conn.fetchval("SELECT opportunity_id FROM reservations WHERE reservation_id = $1", reservation_id)
        if opp_id:
            await conn.execute("UPDATE opportunities SET stage = 'CLOSED_WON', updated_at = NOW() WHERE opportunity_id = $1", opp_id)

        await WorkflowEngine.record_activity_from_template(
            conn=conn,
            template_id="ACT_CONTRACT_SIGNED",
            user_id=x_user_id or agent_id,
            customer_id=res["customer_id"],
            opportunity_id=opp_id,
            outcome="SIGNED",
            notes=f"تم توقيع العقد {contract_number} وإغلاق الصفقة بنجاح.",
            completed_at=datetime.now(timezone.utc)
        )

    row = await conn.fetchrow(f"{CONTRACT_SELECT_QUERY} WHERE c.contract_id = $1", contract_id)
    return ResponseEnvelope(data=ContractOut(**dict(row)), meta=BaseMeta())

@router.get("/payments", response_model=CollectionEnvelope[PaymentOut])
async def list_payments(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    status_filter: Optional[str] = Query(None, alias="status"),
    contract_id: Optional[str] = None,
    lead_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    search: Optional[str] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    offset = (page - 1) * page_size
    conditions = ["1=1", "(p.lead_id IS NOT NULL OR p.opportunity_id IS NOT NULL)"]
    params = []
    p_idx = 1

    if status_filter:
        conditions.append(f"p.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if contract_id:
        conditions.append(f"(p.contract_id = ${p_idx} OR p.contract_number = ${p_idx})")
        params.append(contract_id)
        p_idx += 1

    if lead_id and opportunity_id:
        conditions.append(f"(p.lead_id = ${p_idx} OR p.opportunity_id = ${p_idx + 1})")
        params.extend([lead_id, opportunity_id])
        p_idx += 2
    elif lead_id:
        conditions.append(f"p.lead_id = ${p_idx}")
        params.append(lead_id)
        p_idx += 1
    elif opportunity_id:
        conditions.append(f"p.opportunity_id = ${p_idx}")
        params.append(opportunity_id)
        p_idx += 1

    if search and search.strip():
        s_term = f"%{search.strip()}%"
        conditions.append(f"""(
            p.payment_reference ILIKE ${p_idx} OR
            p.payment_id ILIKE ${p_idx} OR
            p.contract_number ILIKE ${p_idx} OR
            p.customer_name ILIKE ${p_idx} OR
            p.unit_number ILIKE ${p_idx} OR
            p.lead_id ILIKE ${p_idx} OR
            p.opportunity_id ILIKE ${p_idx}
        )""")
        params.append(s_term)
        p_idx += 1

    where_clause = " AND ".join(conditions)

    unified_from = """
        FROM (
            SELECT 
                p.payment_id, p.contract_id, p.payment_reference, p.due_date,
                CAST(p.amount_due AS FLOAT) AS amount_due,
                CAST(p.amount_paid AS FLOAT) AS amount_paid,
                CAST(p.amount_due - p.amount_paid AS FLOAT) AS remaining_balance,
                p.paid_at, p.method, p.status, p.notes,
                c.contract_number,
                c.status AS contract_status,
                CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
                u.unit_number,
                c.lead_id,
                c.opportunity_id
            FROM payments p
            LEFT JOIN contracts c ON p.contract_id = c.contract_id
            LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
            LEFT JOIN customers cust ON r.customer_id = cust.customer_id
            LEFT JOIN units u ON r.unit_id = u.unit_id

            UNION ALL

            SELECT 
                rc.rent_collection_id AS payment_id,
                COALESCE(con.contract_id, ten.tenancy_id, rc.tenancy_id) AS contract_id,
                rc.rent_collection_id AS payment_reference,
                rc.due_date,
                CAST(rc.amount_due AS FLOAT) AS amount_due,
                CAST(rc.amount_paid AS FLOAT) AS amount_paid,
                CAST(rc.amount_due - rc.amount_paid AS FLOAT) AS remaining_balance,
                rc.paid_at,
                'RENT_INSTALLMENT' AS method,
                rc.status,
                CAST(NULL AS text) AS notes,
                ten.contract_number,
                ten.status AS contract_status,
                CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
                u.unit_number,
                COALESCE(con.lead_id, ten.lead_id) AS lead_id,
                COALESCE(con.opportunity_id, ten.opportunity_id) AS opportunity_id
            FROM rent_collections rc
            JOIN tenancies ten ON rc.tenancy_id = ten.tenancy_id
            LEFT JOIN contracts con ON (ten.contract_number = con.contract_number OR ten.tenancy_id = con.contract_number)
            LEFT JOIN customers cust ON ten.tenant_customer_id = cust.customer_id
            LEFT JOIN units u ON ten.unit_id = u.unit_id
        ) p
    """

    total = await conn.fetchval(
        f"SELECT count(*) {unified_from} WHERE {where_clause}",
        *params
    )

    query = f"""
        SELECT 
            p.payment_id, p.contract_id, p.payment_reference, p.due_date,
            p.amount_due, p.amount_paid, p.remaining_balance,
            p.paid_at, p.method, p.status, p.notes,
            p.contract_number, p.contract_status,
            p.customer_name, p.unit_number,
            p.lead_id, p.opportunity_id
        {unified_from}
        WHERE {where_clause}
        ORDER BY CAST(substring(p.payment_id from '[0-9]+') AS INTEGER) DESC, p.due_date DESC NULLS LAST
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [PaymentOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.post("/payments/{payment_id}/record-payment", response_model=ResponseEnvelope[PaymentOut])
async def record_payment(payment_id: str, payload: RecordPaymentIn, conn: asyncpg.Connection = Depends(get_db)):
    pay = await conn.fetchrow("SELECT amount_due, amount_paid FROM payments WHERE payment_id = $1", payment_id)
    if not pay:
        rc = await conn.fetchrow("SELECT amount_due, amount_paid, tenancy_id FROM rent_collections WHERE rent_collection_id = $1", payment_id)
        if not rc:
            raise HTTPException(status_code=404, detail="Payment record not found")
        amount_due = float(rc["amount_due"])
        current_paid = float(rc["amount_paid"] or 0)
        new_paid = current_paid + payload.amount
        if new_paid > amount_due:
            raise HTTPException(status_code=400, detail=f"Amount exceeds remaining balance. Max allowed: {amount_due - current_paid}")
        new_status = "PAID" if new_paid >= amount_due else "PARTIAL"
        now_dt = datetime.now(timezone.utc)
        await conn.execute(
            """
            UPDATE rent_collections
            SET amount_paid = $1, status = $2, paid_at = $3
            WHERE rent_collection_id = $4
            """,
            new_paid, new_status, now_dt, payment_id
        )
        row = await conn.fetchrow(
            """
            SELECT 
                rc.rent_collection_id AS payment_id,
                con.contract_id,
                rc.rent_collection_id AS payment_reference,
                rc.due_date,
                CAST(rc.amount_due AS FLOAT) AS amount_due,
                CAST(rc.amount_paid AS FLOAT) AS amount_paid,
                CAST(rc.amount_due - rc.amount_paid AS FLOAT) AS remaining_balance,
                rc.paid_at,
                'RENT_INSTALLMENT' AS method,
                rc.status,
                ten.contract_number,
                ten.status AS contract_status,
                CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
                u.unit_number
            FROM rent_collections rc
            JOIN tenancies ten ON rc.tenancy_id = ten.tenancy_id
            LEFT JOIN contracts con ON (ten.contract_number = con.contract_number OR ten.tenancy_id = con.contract_number)
            LEFT JOIN customers cust ON ten.tenant_customer_id = cust.customer_id
            LEFT JOIN units u ON ten.unit_id = u.unit_id
            WHERE rc.rent_collection_id = $1
            """,
            payment_id
        )
        return ResponseEnvelope(data=PaymentOut(**dict(row)), meta=BaseMeta())

    amount_due = float(pay["amount_due"])
    current_paid = float(pay["amount_paid"])
    new_paid = current_paid + payload.amount

    if new_paid > amount_due:
        raise HTTPException(
            status_code=422,
            detail=f"Amount exceeds outstanding balance. Outstanding: {amount_due - current_paid} SAR"
        )

    new_status = "PAID" if new_paid >= amount_due else "PARTIAL"
    await conn.execute(
        """
        UPDATE payments
        SET amount_paid = $1, status = $2, method = $3, paid_at = now()
        WHERE payment_id = $4
        """,
        new_paid, new_status, payload.method.upper(), payment_id
    )

    updated = await conn.fetchrow(
        """
        SELECT 
            p.payment_id, p.contract_id, p.payment_reference, p.due_date,
            CAST(p.amount_due AS FLOAT) AS amount_due,
            CAST(p.amount_paid AS FLOAT) AS amount_paid,
            CAST(p.amount_due - p.amount_paid AS FLOAT) AS remaining_balance,
            p.paid_at, p.method, p.status,
            c.contract_number,
            c.status AS contract_status,
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
            u.unit_number
        FROM payments p
        LEFT JOIN contracts c ON p.contract_id = c.contract_id
        LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
        LEFT JOIN customers cust ON r.customer_id = cust.customer_id
        LEFT JOIN units u ON r.unit_id = u.unit_id
        WHERE p.payment_id = $1
        """,
        payment_id
    )
    return ResponseEnvelope(data=PaymentOut(**dict(updated)), meta=BaseMeta())

@router.get("/payments/{payment_id}/html", response_class=HTMLResponse)
async def get_payment_html(
    payment_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    # Check payments table first
    row = await conn.fetchrow(
        """
        SELECT 
            p.payment_id,
            p.payment_reference,
            CAST(p.amount_due AS FLOAT) AS amount_due,
            CAST(p.amount_paid AS FLOAT) AS amount_paid,
            CAST(p.amount_due - p.amount_paid AS FLOAT) AS remaining_balance,
            p.due_date,
            p.paid_at,
            p.status,
            p.method,
            c.contract_number,
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
            u.unit_number,
            COALESCE(cust.bank_name, 'مصرف الراجحي') AS bank_name,
            COALESCE(cust.bank_iban, 'SA0380000000608010167890') AS bank_iban,
            COALESCE(p.notes, 'دفعة تعاقدية مبيعات') AS installment_label
        FROM payments p
        LEFT JOIN contracts c ON p.contract_id = c.contract_id
        LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
        LEFT JOIN opportunities opp ON (r.opportunity_id = opp.opportunity_id OR c.opportunity_id = opp.opportunity_id)
        LEFT JOIN leads l ON (c.lead_id = l.lead_id OR opp.lead_id = l.lead_id)
        LEFT JOIN customers cust ON cust.customer_id = COALESCE(r.customer_id, opp.customer_id, l.customer_id)
        LEFT JOIN units u ON u.unit_id = COALESCE(r.unit_id, l.unit_id)
        WHERE p.payment_id = $1 OR p.payment_reference = $1
        """,
        payment_id
    )

    # If not found, check rent_collections
    if not row:
        row = await conn.fetchrow(
            """
            SELECT 
                rc.rent_collection_id AS payment_id,
                rc.rent_collection_id AS payment_reference,
                CAST(rc.amount_due AS FLOAT) AS amount_due,
                CAST(rc.amount_paid AS FLOAT) AS amount_paid,
                CAST(rc.amount_due - rc.amount_paid AS FLOAT) AS remaining_balance,
                rc.due_date,
                rc.paid_at,
                rc.status,
                'EJAR_ONLINE' AS method,
                ten.contract_number,
                CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
                u.unit_number,
                COALESCE(ten.bank_name, cust.bank_name, 'مصرف الراجحي') AS bank_name,
                COALESCE(ten.bank_iban, cust.bank_iban, 'SA0380000000608010167890') AS bank_iban,
                'دفعة إيجار تعاقدية' AS installment_label
            FROM rent_collections rc
            JOIN tenancies ten ON rc.tenancy_id = ten.tenancy_id
            LEFT JOIN customers cust ON ten.tenant_customer_id = cust.customer_id
            LEFT JOIN units u ON ten.unit_id = u.unit_id
            WHERE rc.rent_collection_id = $1
            """,
            payment_id
        )

    if not row:
        raise HTTPException(status_code=404, detail="Payment receipt record not found")

    pay_dict = dict(row)
    rec_num = pay_dict.get("payment_reference") or pay_dict.get("payment_id")
    meta_dict = {
        "receipt_number": f"REC-{rec_num}",
        "payment_date": str((pay_dict.get("paid_at") or pay_dict.get("due_date") or date.today()))[:10],
        "amount_paid": float(pay_dict.get("amount_paid") or pay_dict.get("amount_due") or 0.0),
        "amount_due": float(pay_dict.get("amount_due") or 0.0),
        "remaining_balance": float(pay_dict.get("remaining_balance") or 0.0),
        "customer_name": pay_dict.get("customer_name") or "العميل",
        "contract_number": pay_dict.get("contract_number") or "--",
        "unit_number": pay_dict.get("unit_number") or "--",
        "payment_method": pay_dict.get("method") or "BANK_TRANSFER",
        "bank_name": pay_dict.get("bank_name") or "مصرف الراجحي",
        "bank_iban": pay_dict.get("bank_iban") or "SA0380000000608010167890",
        "installment_label": pay_dict.get("installment_label") or "دفعة تعاقدية",
        "notes": f"سداد الدفعة المتعلقة بالعقد {pay_dict.get('contract_number', '')} وقيد السداد في النظام المحاسبي."
    }

    html_content = render_payment_receipt_document(pay_dict, meta=meta_dict)
    full_html = get_base_html_wrapper(
        title=f"سند قبض مالي - {meta_dict['receipt_number']}",
        content=html_content,
        doc_ref=meta_dict["receipt_number"],
        doc_date=meta_dict["payment_date"]
    )
    return HTMLResponse(content=full_html)

@router.get("/commissions", response_model=CollectionEnvelope[CommissionOut])
async def list_commissions(
    page: int = Query(1, ge=1),
    page_size: int = Query(200, ge=1, le=500),
    status_filter: Optional[str] = Query(None, alias="status"),
    user_id: Optional[str] = None,
    lead_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    search: Optional[str] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    offset = (page - 1) * page_size
    conditions = ["1=1", "(con.lead_id IS NOT NULL OR con.opportunity_id IS NOT NULL OR r.opportunity_id IS NOT NULL OR ten.lead_id IS NOT NULL OR ten.opportunity_id IS NOT NULL OR cust.customer_id IS NOT NULL)"]
    params = []
    p_idx = 1

    if status_filter:
        conditions.append(f"c.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if user_id:
        conditions.append(f"c.user_id = ${p_idx}")
        params.append(user_id)
        p_idx += 1

    if lead_id:
        conditions.append(f"(con.lead_id = ${p_idx} OR opp_con.lead_id = ${p_idx} OR ten.lead_id = ${p_idx})")
        params.append(lead_id)
        p_idx += 1

    if opportunity_id:
        conditions.append(f"(con.opportunity_id = ${p_idx} OR r.opportunity_id = ${p_idx} OR ten.opportunity_id = ${p_idx})")
        params.append(opportunity_id)
        p_idx += 1

    if search and search.strip():
        s_term = f"%{search.strip()}%"
        conditions.append(f"""(
            c.commission_id ILIKE ${p_idx} OR
            u.full_name ILIKE ${p_idx} OR
            con.contract_number ILIKE ${p_idx} OR
            con.lead_id ILIKE ${p_idx} OR
            con.opportunity_id ILIKE ${p_idx} OR
            r.opportunity_id ILIKE ${p_idx} OR
            opp_con.lead_id ILIKE ${p_idx} OR
            ten.lead_id ILIKE ${p_idx} OR
            ten.opportunity_id ILIKE ${p_idx} OR
            cust.first_name ILIKE ${p_idx} OR
            cust.last_name ILIKE ${p_idx} OR
            cust.company_name ILIKE ${p_idx} OR
            un.unit_number ILIKE ${p_idx}
        )""")
        params.append(s_term)
        p_idx += 1

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(
        f"""
        SELECT count(*) 
        FROM commissions c 
        LEFT JOIN users u ON c.user_id = u.user_id
        LEFT JOIN contracts con ON c.contract_id = con.contract_id
        LEFT JOIN reservations r ON con.reservation_id = r.reservation_id
        LEFT JOIN opportunities opp_con ON COALESCE(con.opportunity_id, r.opportunity_id) = opp_con.opportunity_id
        LEFT JOIN tenancies ten ON (con.contract_number = ten.contract_number OR con.contract_id = ten.contract_number)
        LEFT JOIN customers cust ON COALESCE(r.customer_id, ten.tenant_customer_id) = cust.customer_id
        LEFT JOIN units un ON COALESCE(r.unit_id, ten.unit_id) = un.unit_id
        WHERE {where_clause}
        """,
        *params
    )

    query = f"""
        SELECT 
            c.commission_id, c.contract_id, c.user_id,
            u.full_name AS user_name,
            c.commission_type,
            CAST(c.rate AS FLOAT) AS rate,
            CAST(c.amount AS FLOAT) AS amount,
            c.status, c.approved_at, c.paid_at,
            c.compensation_type,
            CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
            CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
            CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
            CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
            c.calculation_notes,
            con.contract_number,
            con.status AS contract_status,
            COALESCE(
                CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END,
                CASE WHEN opp_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(opp_cust.company_name), '') <> '' THEN opp_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(opp_cust.first_name, ''), ' ', COALESCE(opp_cust.last_name, ''))), ''), opp_cust.company_name) END,
                CASE WHEN dir_l_cust.customer_type = 'COMPANY' AND COALESCE(TRIM(dir_l_cust.company_name), '') <> '' THEN dir_l_cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(dir_l_cust.first_name, ''), ' ', COALESCE(dir_l_cust.last_name, ''))), ''), dir_l_cust.company_name) END
            ) AS customer_name,
            COALESCE(
                CASE
                    WHEN (SELECT count(*) FROM contract_units cu WHERE cu.contract_id = con.contract_id) > 1 THEN
                        (SELECT string_agg(u2.unit_number, ' + ' ORDER BY cu.sort_order) || ' (' || count(*) || ' وحدات)'
                         FROM contract_units cu JOIN units u2 ON cu.unit_id = u2.unit_id
                         WHERE cu.contract_id = con.contract_id)
                    ELSE NULL
                END,
                un.unit_number, opp_u.unit_number, dir_l_u.unit_number
            ) AS unit_number,
            COALESCE(con.lead_id, opp_con.lead_id, ten.lead_id, dir_l.lead_id, (SELECT lead_id FROM tasks WHERE (title LIKE '%' || con.contract_number || '%' OR title LIKE '%' || con.contract_id || '%') AND lead_id IS NOT NULL LIMIT 1), (SELECT lead_id FROM leads WHERE customer_id = cust.customer_id ORDER BY created_at DESC LIMIT 1)) AS lead_id,
            COALESCE(con.opportunity_id, r.opportunity_id, ten.opportunity_id, (SELECT opportunity_id FROM tasks WHERE (title LIKE '%' || con.contract_number || '%' OR title LIKE '%' || con.contract_id || '%') AND opportunity_id IS NOT NULL LIMIT 1), (SELECT opportunity_id FROM opportunities WHERE customer_id = cust.customer_id ORDER BY created_at DESC LIMIT 1)) AS opportunity_id
        FROM commissions c
        LEFT JOIN users u ON c.user_id = u.user_id
        LEFT JOIN contracts con ON c.contract_id = con.contract_id
        LEFT JOIN reservations r ON con.reservation_id = r.reservation_id
        LEFT JOIN opportunities opp_con ON COALESCE(con.opportunity_id, r.opportunity_id) = opp_con.opportunity_id
        LEFT JOIN leads dir_l ON COALESCE(con.lead_id, opp_con.lead_id) = dir_l.lead_id
        LEFT JOIN tenancies ten ON (con.contract_number = ten.contract_number OR con.contract_id = ten.contract_number)
        LEFT JOIN customers cust ON COALESCE(r.customer_id, ten.tenant_customer_id) = cust.customer_id
        LEFT JOIN customers opp_cust ON opp_con.customer_id = opp_cust.customer_id
        LEFT JOIN customers dir_l_cust ON dir_l.customer_id = dir_l_cust.customer_id
        LEFT JOIN units un ON COALESCE(r.unit_id, ten.unit_id) = un.unit_id
        LEFT JOIN units opp_u ON (SELECT unit_id FROM opportunity_units WHERE opportunity_id = opp_con.opportunity_id ORDER BY is_primary DESC LIMIT 1) = opp_u.unit_id
        LEFT JOIN units dir_l_u ON dir_l.unit_id = dir_l_u.unit_id
        WHERE {where_clause}
        ORDER BY CAST(substring(c.commission_id from '[0-9]+') AS INTEGER) DESC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [CommissionOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.post("/commissions/{commission_id}/approve", response_model=ResponseEnvelope[CommissionOut])
async def approve_commission(commission_id: str, conn: asyncpg.Connection = Depends(get_db)):
    await conn.execute("UPDATE commissions SET status = 'APPROVED', approved_at = now() WHERE commission_id = $1", commission_id)
    row = await conn.fetchrow(
        """
        SELECT 
            c.commission_id, c.contract_id, c.user_id,
            u.full_name AS user_name, c.commission_type,
            CAST(c.rate AS FLOAT) AS rate, CAST(c.amount AS FLOAT) AS amount,
            c.status, c.approved_at, c.paid_at,
            c.compensation_type,
            CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
            CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
            CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
            CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
            c.calculation_notes,
            con.contract_number,
            con.status AS contract_status,
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
            un.unit_number
        FROM commissions c
        LEFT JOIN users u ON c.user_id = u.user_id
        LEFT JOIN contracts con ON c.contract_id = con.contract_id
        LEFT JOIN reservations r ON con.reservation_id = r.reservation_id
        LEFT JOIN customers cust ON r.customer_id = cust.customer_id
        LEFT JOIN units un ON r.unit_id = un.unit_id
        WHERE c.commission_id = $1
        """,
        commission_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Commission not found")
    return ResponseEnvelope(data=CommissionOut(**dict(row)), meta=BaseMeta())

@router.get("/commissions/{commission_id}/html", response_class=HTMLResponse)
async def get_commission_html(
    commission_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    row = await conn.fetchrow(
        """
        SELECT 
            c.commission_id, c.contract_id, c.user_id,
            u.full_name AS user_name, c.commission_type,
            CAST(c.rate AS FLOAT) AS rate, CAST(c.amount AS FLOAT) AS amount,
            c.status, c.approved_at, c.paid_at,
            c.compensation_type,
            CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
            CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
            CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
            CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
            c.calculation_notes,
            COALESCE(con.contract_number, ten.contract_number, c.contract_id) AS contract_number,
            COALESCE(con.status, ten.status) AS contract_status,
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
            COALESCE(un.unit_number, un2.unit_number) AS unit_number
        FROM commissions c
        LEFT JOIN users u ON c.user_id = u.user_id
        LEFT JOIN contracts con ON (c.contract_id = con.contract_id OR c.contract_id = con.contract_number)
        LEFT JOIN reservations r ON con.reservation_id = r.reservation_id
        LEFT JOIN tenancies ten ON (con.contract_number = ten.contract_number OR c.contract_id = ten.tenancy_id OR c.contract_id = ten.contract_number)
        LEFT JOIN customers cust ON COALESCE(r.customer_id, ten.tenant_customer_id) = cust.customer_id
        LEFT JOIN units un ON COALESCE(con.contract_id, ten.unit_id) = un.unit_id
        LEFT JOIN units un2 ON c.contract_id = un2.unit_id
        WHERE c.commission_id = $1
        """,
        commission_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Commission not found")

    comm_dict = dict(row)
    html_content = render_commission_settlement(comm_dict, meta=comm_dict)
    full_html = get_base_html_wrapper(
        title=f"سند صرف عمولة - {commission_id}",
        content=html_content,
        doc_ref=comm_dict.get("commission_id", commission_id),
        doc_date=str((comm_dict.get("paid_at") or comm_dict.get("approved_at") or date.today()))[:10]
    )
    return HTMLResponse(content=full_html)

@router.post("/commissions/{commission_id}/payout", response_model=ResponseEnvelope[CommissionOut])
async def payout_commission(commission_id: str, conn: asyncpg.Connection = Depends(get_db)):
    await conn.execute("UPDATE commissions SET status = 'PAID', paid_at = now() WHERE commission_id = $1", commission_id)
    con_ref = await conn.fetchval("SELECT contract_id FROM commissions WHERE commission_id = $1", commission_id)
    task_id = None
    if con_ref:
        task_row = await conn.fetchrow(
            """
            SELECT task_id FROM tasks
            WHERE template_id = 'TASK_COMMISSION_SETTLEMENT'
              AND (
                  opportunity_id IN (
                      SELECT opportunity_id FROM contracts WHERE contract_id = $1 OR contract_number = $1
                      UNION
                      SELECT r.opportunity_id FROM reservations r JOIN contracts c ON r.reservation_id = c.reservation_id WHERE c.contract_id = $1 OR c.contract_number = $1
                  )
                  OR lead_id IN (
                      SELECT l.lead_id FROM leads l
                      JOIN tenancies t ON l.customer_id = t.tenant_customer_id
                      WHERE t.tenancy_id = $1 OR t.contract_number = $1
                  )
                  OR customer_id IN (
                      SELECT tenant_customer_id FROM tenancies WHERE tenancy_id = $1 OR contract_number = $1
                  )
              )
            ORDER BY task_id DESC LIMIT 1
            """,
            con_ref
        )
        if task_row:
            task_id = task_row["task_id"]

        await conn.execute(
            """
            UPDATE tasks
            SET status = 'COMPLETED', completed_at = now()
            WHERE template_id = 'TASK_COMMISSION_SETTLEMENT'
              AND status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
              AND (
                  opportunity_id IN (
                      SELECT opportunity_id FROM contracts WHERE contract_id = $1 OR contract_number = $1
                      UNION
                      SELECT r.opportunity_id FROM reservations r JOIN contracts c ON r.reservation_id = c.reservation_id WHERE c.contract_id = $1 OR c.contract_number = $1
                  )
                  OR lead_id IN (
                      SELECT l.lead_id FROM leads l
                      JOIN tenancies t ON l.customer_id = t.tenant_customer_id
                      WHERE t.tenancy_id = $1 OR t.contract_number = $1
                  )
                  OR customer_id IN (
                      SELECT tenant_customer_id FROM tenancies WHERE tenancy_id = $1 OR contract_number = $1
                  )
              )
            """,
            con_ref
        )
    row = await conn.fetchrow(
        """
        SELECT 
            c.commission_id, c.contract_id, c.user_id,
            u.full_name AS user_name, c.commission_type,
            CAST(c.rate AS FLOAT) AS rate, CAST(c.amount AS FLOAT) AS amount,
            c.status, c.approved_at, c.paid_at,
            c.compensation_type,
            CAST(c.gross_deal_value AS FLOAT) AS gross_deal_value,
            CAST(c.gross_brokerage_amount AS FLOAT) AS gross_brokerage_amount,
            CAST(c.gov_fees_deducted AS FLOAT) AS gov_fees_deducted,
            CAST(c.net_commission_base AS FLOAT) AS net_commission_base,
            c.calculation_notes,
            COALESCE(con.contract_number, ten.contract_number, c.contract_id) AS contract_number,
            COALESCE(con.status, ten.status) AS contract_status,
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS customer_name,
            COALESCE(un.unit_number, un2.unit_number) AS unit_number,
            COALESCE(con.opportunity_id, r.opportunity_id) AS opp_id,
            COALESCE(con.lead_id, cust.customer_id) AS lead_or_cust_id,
            COALESCE(r.customer_id, ten.tenant_customer_id) AS cust_id,
            COALESCE(con.contract_id, ten.unit_id) AS u_id
        FROM commissions c
        LEFT JOIN users u ON c.user_id = u.user_id
        LEFT JOIN contracts con ON (c.contract_id = con.contract_id OR c.contract_id = con.contract_number)
        LEFT JOIN reservations r ON con.reservation_id = r.reservation_id
        LEFT JOIN tenancies ten ON (con.contract_number = ten.contract_number OR c.contract_id = ten.tenancy_id OR c.contract_id = ten.contract_number)
        LEFT JOIN customers cust ON COALESCE(r.customer_id, ten.tenant_customer_id) = cust.customer_id
        LEFT JOIN units un ON COALESCE(con.contract_id, ten.unit_id) = un.unit_id
        LEFT JOIN units un2 ON c.contract_id = un2.unit_id
        WHERE c.commission_id = $1
        """,
        commission_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Commission not found")

    comm_dict = dict(row)
    # Archive official Commission Settlement Document
    await WorkflowEngine.archive_workflow_document(
        conn=conn,
        doc_type_code="COMMISSION_SETTLEMENT",
        file_name=f"سند_صرف_عمولة_وسيط_{commission_id}.pdf",
        lead_id=comm_dict.get("lead_or_cust_id") if str(comm_dict.get("lead_or_cust_id", "")).startswith("lead-") else None,
        opportunity_id=comm_dict.get("opp_id"),
        task_id=task_id,
        customer_id=comm_dict.get("cust_id"),
        unit_id=comm_dict.get("u_id"),
        contract_id=con_ref,
        notes=f"سند اعتماد وصرف عمولة الوسيط المرخص فال بقيمة {float(comm_dict['amount']):,.2f} ريال سعودي.",
        metadata={
            "commission_id": commission_id,
            "contract_id": con_ref,
            "contract_number": comm_dict.get("contract_number"),
            "unit_number": comm_dict.get("unit_number"),
            "user_name": comm_dict.get("user_name"),
            "broker_name": comm_dict.get("user_name"),
            "user_id": comm_dict.get("user_id"),
            "commission_amount": float(comm_dict["amount"]),
            "gross_deal_value": float(comm_dict.get("gross_deal_value") or 0.0),
            "gross_brokerage_amount": float(comm_dict.get("gross_brokerage_amount") or 0.0),
            "gov_fees_deducted": float(comm_dict.get("gov_fees_deducted") or 0.0),
            "net_commission_base": float(comm_dict.get("net_commission_base") or 0.0),
            "rate": float(comm_dict.get("rate") or 0.0),
            "compensation_type": comm_dict.get("compensation_type"),
            "fal_license_number": "1200018890",
            "iban": "SA0380000000608010167519",
            "status": "PAID",
            "paid_at": datetime.now(timezone.utc).isoformat(),
            "calculation_notes": comm_dict.get("calculation_notes")
        }
    )

    return ResponseEnvelope(data=CommissionOut(**comm_dict), meta=BaseMeta())


# =====================================================================
# Statutory Saudi Fees & Invoices Engine (Tax Invoices for Customer & Owner)
# =====================================================================

INVOICE_SELECT_QUERY = """
    SELECT 
        inv.invoice_id,
        inv.invoice_number,
        inv.invoice_type,
        COALESCE(inv.direction, 'AR') AS direction,
        inv.payer_type,
        inv.payer_customer_id,
        CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END AS payer_customer_name,
        cust.mobile AS payer_customer_mobile,
        inv.vendor_id,
        v.vendor_name,
        inv.campaign_id,
        camp.name AS campaign_name,
        inv.opportunity_id,
        inv.lead_id,
        inv.contract_id,
        inv.unit_id,
        u.unit_number,
        inv.transaction_type,
        CAST(COALESCE(inv.subtotal, 0) AS FLOAT) AS subtotal,
        CAST(COALESCE(inv.vat_rate, 0) AS FLOAT) AS vat_rate,
        CAST(COALESCE(inv.vat_amount, 0) AS FLOAT) AS vat_amount,
        CAST(COALESCE(inv.total_amount, 0) AS FLOAT) AS total_amount,
        CAST(COALESCE(inv.amount_paid, 0) AS FLOAT) AS amount_paid,
        inv.status,
        inv.line_items,
        inv.due_date,
        inv.paid_at,
        inv.payment_method,
        inv.payment_reference,
        inv.notes,
        inv.created_at
    FROM invoices inv
    LEFT JOIN customers cust ON inv.payer_customer_id = cust.customer_id
    LEFT JOIN vendors v ON inv.vendor_id = v.vendor_id
    LEFT JOIN campaigns camp ON inv.campaign_id = camp.campaign_id
    LEFT JOIN units u ON inv.unit_id = u.unit_id
"""

def parse_invoice_line_items(row_dict: dict) -> dict:
    items = row_dict.get("line_items")
    if isinstance(items, str):
        try:
            row_dict["line_items"] = json.loads(items)
        except Exception:
            row_dict["line_items"] = []
    elif not isinstance(items, list):
        row_dict["line_items"] = []
    if (row_dict.get("direction") or "AR").upper() == "AP" and row_dict.get("vendor_name"):
        row_dict["payer_name"] = row_dict.get("vendor_name")
        row_dict["payer_customer_name"] = row_dict.get("payer_customer_name") or row_dict.get("vendor_name")
    else:
        row_dict["payer_name"] = row_dict.get("payer_customer_name")
    row_dict["payer_mobile"] = row_dict.get("payer_customer_mobile")
    return row_dict

@router.get("/invoices", response_model=CollectionEnvelope[InvoiceOut])
async def list_invoices(
    payer_type: Optional[str] = None,
    direction: Optional[str] = None,
    status: Optional[str] = None,
    opportunity_id: Optional[str] = None,
    lead_id: Optional[str] = None,
    campaign_id: Optional[str] = None,
    vendor_id: Optional[str] = None,
    unit_id: Optional[str] = None,
    contract_id: Optional[str] = None,
    tenancy_id: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    page_size: Optional[int] = None,
    offset: int = 0,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    effective_limit = page_size if page_size is not None else limit
    conditions = ["(inv.lead_id IS NOT NULL OR inv.opportunity_id IS NOT NULL OR inv.campaign_id IS NOT NULL)"]
    params = []
    p_idx = 1

    if payer_type:
        conditions.append(f"inv.payer_type = ${p_idx}")
        params.append(payer_type.upper())
        p_idx += 1

    if direction:
        conditions.append(f"COALESCE(inv.direction, 'AR') = ${p_idx}")
        params.append(direction.upper())
        p_idx += 1

    if campaign_id:
        conditions.append(f"inv.campaign_id = ${p_idx}")
        params.append(campaign_id)
        p_idx += 1

    if vendor_id:
        conditions.append(f"inv.vendor_id = ${p_idx}")
        params.append(vendor_id)
        p_idx += 1

    if status:
        conditions.append(f"inv.status = ${p_idx}")
        params.append(status.upper())
        p_idx += 1

    if opportunity_id:
        conditions.append(f"""(
            inv.opportunity_id = ${p_idx} OR
            inv.unit_id IN (SELECT unit_id FROM opportunity_units WHERE opportunity_id = ${p_idx})
        )""")
        params.append(opportunity_id)
        p_idx += 1

    if lead_id:
        conditions.append(f"""(
            inv.lead_id = ${p_idx} OR
            inv.unit_id IN (SELECT unit_id FROM lead_units WHERE lead_id = ${p_idx} UNION SELECT unit_id FROM leads WHERE lead_id = ${p_idx} AND unit_id IS NOT NULL)
        )""")
        params.append(lead_id)
        p_idx += 1

    if unit_id:
        conditions.append(f"inv.unit_id = ${p_idx}")
        params.append(unit_id)
        p_idx += 1

    if contract_id:
        conditions.append(f"inv.contract_id = ${p_idx}")
        params.append(contract_id)
        p_idx += 1

    if tenancy_id:
        conditions.append(f"""(
            inv.contract_id = ${p_idx} OR
            inv.contract_id IN (SELECT contract_number FROM tenancies WHERE tenancy_id = ${p_idx}) OR
            inv.unit_id IN (SELECT unit_id FROM tenancies WHERE tenancy_id = ${p_idx})
        )""")
        params.append(tenancy_id)
        p_idx += 1

    if search and search.strip():
        s_term = f"%{search.strip()}%"
        conditions.append(f"""(
            inv.invoice_number ILIKE ${p_idx} OR
            inv.invoice_id ILIKE ${p_idx} OR
            cust.first_name ILIKE ${p_idx} OR
            cust.last_name ILIKE ${p_idx} OR
            cust.company_name ILIKE ${p_idx} OR
            cust.mobile ILIKE ${p_idx} OR
            u.unit_number ILIKE ${p_idx} OR
            inv.unit_id ILIKE ${p_idx} OR
            inv.opportunity_id ILIKE ${p_idx} OR
            inv.lead_id ILIKE ${p_idx} OR
            inv.campaign_id ILIKE ${p_idx} OR
            camp.name ILIKE ${p_idx} OR
            v.vendor_name ILIKE ${p_idx} OR
            inv.contract_id ILIKE ${p_idx} OR
            inv.notes ILIKE ${p_idx}
        )""")
        params.append(s_term)
        p_idx += 1

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"SELECT count(*) FROM invoices inv LEFT JOIN customers cust ON inv.payer_customer_id = cust.customer_id LEFT JOIN vendors v ON inv.vendor_id = v.vendor_id LEFT JOIN campaigns camp ON inv.campaign_id = camp.campaign_id LEFT JOIN units u ON inv.unit_id = u.unit_id {where_clause}"
    total = await conn.fetchval(count_query, *params)

    query = f"{INVOICE_SELECT_QUERY} {where_clause} ORDER BY CAST(substring(inv.invoice_id from '[0-9]+') AS INTEGER) DESC, inv.created_at DESC LIMIT ${p_idx} OFFSET ${p_idx + 1}"
    rows = await conn.fetch(query, *params, effective_limit, offset)

    items = [InvoiceOut(**parse_invoice_line_items(dict(r))) for r in rows]
    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(total=total, limit=effective_limit, offset=offset)
    )

@router.get("/invoices/{invoice_id}", response_model=ResponseEnvelope[InvoiceOut])
async def get_invoice(
    invoice_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    row = await conn.fetchrow(f"{INVOICE_SELECT_QUERY} WHERE inv.invoice_id = $1", invoice_id)
    if not row:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return ResponseEnvelope(data=InvoiceOut(**parse_invoice_line_items(dict(row))), meta=BaseMeta())

@router.get("/invoices/{invoice_id}/html", response_class=HTMLResponse)
async def get_invoice_html(
    invoice_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    row = await conn.fetchrow(f"{INVOICE_SELECT_QUERY} WHERE inv.invoice_id = $1", invoice_id)
    if not row:
        raise HTTPException(status_code=404, detail="Invoice not found")

    inv_dict = parse_invoice_line_items(dict(row))
    html_content = render_invoice_document(inv_dict, meta=inv_dict)
    doc_dt_str = str(inv_dict.get("due_date") or date.today())[:10]
    zatca_qr = _encode_zatca_tlv(
        seller_name=ZatcaFatooraAdapter.SELLER_NAME,
        vat_no=ZatcaFatooraAdapter.SELLER_VAT_NO,
        timestamp_iso=f"{doc_dt_str}T12:00:00Z",
        total_with_vat=f"{float(inv_dict.get('total_amount') or 0.0):.2f}",
        vat_total=f"{float(inv_dict.get('vat_amount') or 0.0):.2f}",
    )
    full_html = get_base_html_wrapper(
        title=f"فاتورة ضريبية - {inv_dict.get('invoice_number', invoice_id)}",
        content=html_content,
        doc_ref=inv_dict.get("invoice_number", invoice_id),
        doc_date=doc_dt_str,
        qr_payload=zatca_qr,
        qr_caption="QR فاتورة ZATCA",
    )
    return HTMLResponse(content=full_html)


@router.get("/invoices/{invoice_id}/pdf")
async def get_invoice_pdf(
    invoice_id: str,
    download: bool = Query(False),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    from fastapi.responses import Response
    from app.services.pdf_service import async_render_html_to_pdf_bytes, safe_content_disposition

    html_resp = await get_invoice_html(invoice_id=invoice_id, x_user_id=x_user_id, conn=conn)
    html_str = html_resp.body.decode("utf-8") if isinstance(html_resp.body, (bytes, bytearray)) else str(html_resp.body)
    pdf_bytes = await async_render_html_to_pdf_bytes(html_str)
    if not pdf_bytes:
        return html_resp
    disp = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": safe_content_disposition(disp, f"{invoice_id}.pdf", f"{invoice_id}.pdf")},
    )

@router.post("/invoices/{invoice_id}/collect", response_model=ResponseEnvelope[InvoiceOut])
async def collect_invoice(
    invoice_id: str,
    payload: CollectInvoiceIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    try:
        res = await WorkflowEngine.collect_fee_invoice(
            conn=conn,
            invoice_id=invoice_id,
            payment_method=payload.payment_method,
            payment_reference=payload.payment_reference,
            amount=payload.amount,
            user_id=x_user_id,
            notes=payload.notes
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    row = await conn.fetchrow(f"{INVOICE_SELECT_QUERY} WHERE inv.invoice_id = $1", invoice_id)
    return ResponseEnvelope(data=InvoiceOut(**parse_invoice_line_items(dict(row))), meta=BaseMeta())

@router.post("/opportunities/{opp_id}/generate-fee-invoices")
async def generate_opportunity_fee_invoices(
    opp_id: str,
    payload: GenerateFeeInvoicesIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    try:
        res = await WorkflowEngine.generate_saudi_fee_invoices(
            conn=conn,
            opportunity_id=opp_id,
            rett_exempt=payload.rett_exempt,
            rett_notes=payload.rett_notes,
            security_deposit=payload.security_deposit or 0.0,
            buyer_brokerage_percent=payload.buyer_brokerage_percent or 2.5,
            seller_brokerage_percent=payload.seller_brokerage_percent or 0.0,
            user_id=x_user_id,
            notes=payload.notes
        )
        return ResponseEnvelope(data=res, meta=BaseMeta())
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

@router.post("/leads/{lead_id}/generate-fee-invoices")
async def generate_lead_fee_invoices(
    lead_id: str,
    payload: GenerateFeeInvoicesIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_finance_access(conn, x_user_id)
    try:
        res = await WorkflowEngine.generate_saudi_fee_invoices(
            conn=conn,
            lead_id=lead_id,
            rett_exempt=payload.rett_exempt,
            rett_notes=payload.rett_notes,
            security_deposit=payload.security_deposit or 0.0,
            buyer_brokerage_percent=payload.buyer_brokerage_percent or 2.5,
            seller_brokerage_percent=payload.seller_brokerage_percent or 0.0,
            user_id=x_user_id,
            notes=payload.notes
        )
        return ResponseEnvelope(data=res, meta=BaseMeta())
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

@router.patch("/finance/reference/{entity_type}/{entity_id}", response_model=ResponseEnvelope[dict])
async def update_reference_number(
    entity_type: str,
    entity_id: str,
    payload: EditReferenceIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Allows editing reference numbers, secondary references, payment methods, and notes
    across pending and executed transactions (payments, invoices, contracts, commissions, reservations).
    """
    await verify_finance_access(conn, x_user_id)
    entity_type = entity_type.lower().strip()
    updated_fields = {}

    if entity_type == "payment":
        sets = []
        params = []
        p_idx = 1
        if payload.reference_number is not None:
            sets.append(f"payment_reference = ${p_idx}")
            params.append(payload.reference_number.strip())
            updated_fields["payment_reference"] = payload.reference_number.strip()
            p_idx += 1
        if payload.payment_method is not None:
            sets.append(f"method = ${p_idx}")
            params.append(payload.payment_method.strip())
            updated_fields["method"] = payload.payment_method.strip()
            p_idx += 1
        if sets:
            params.append(entity_id)
            await conn.execute(f"UPDATE payments SET {', '.join(sets)} WHERE payment_id = ${p_idx}", *params)

    elif entity_type == "invoice":
        sets = ["updated_at = NOW()"]
        params = []
        p_idx = 1
        if payload.reference_number is not None:
            sets.append(f"invoice_number = ${p_idx}")
            params.append(payload.reference_number.strip())
            updated_fields["invoice_number"] = payload.reference_number.strip()
            p_idx += 1
        if payload.secondary_reference is not None:
            sets.append(f"payment_reference = ${p_idx}")
            params.append(payload.secondary_reference.strip())
            updated_fields["payment_reference"] = payload.secondary_reference.strip()
            p_idx += 1
        if payload.payment_method is not None:
            sets.append(f"payment_method = ${p_idx}")
            params.append(payload.payment_method.strip())
            updated_fields["payment_method"] = payload.payment_method.strip()
            p_idx += 1
        if payload.notes is not None:
            sets.append(f"notes = ${p_idx}")
            params.append(payload.notes.strip())
            updated_fields["notes"] = payload.notes.strip()
            p_idx += 1
        params.append(entity_id)
        await conn.execute(f"UPDATE invoices SET {', '.join(sets)} WHERE invoice_id = ${p_idx}", *params)

    elif entity_type == "contract":
        sets = []
        params = []
        p_idx = 1
        if payload.reference_number is not None:
            sets.append(f"contract_number = ${p_idx}")
            params.append(payload.reference_number.strip())
            updated_fields["contract_number"] = payload.reference_number.strip()
            p_idx += 1
        if sets:
            params.append(entity_id)
            await conn.execute(f"UPDATE contracts SET {', '.join(sets)} WHERE contract_id = ${p_idx}", *params)

    elif entity_type == "commission":
        sets = []
        params = []
        p_idx = 1
        if payload.notes is not None:
            sets.append(f"calculation_notes = ${p_idx}")
            params.append(payload.notes.strip())
            updated_fields["calculation_notes"] = payload.notes.strip()
            p_idx += 1
        if sets:
            params.append(entity_id)
            await conn.execute(f"UPDATE commissions SET {', '.join(sets)} WHERE commission_id = ${p_idx}", *params)

    elif entity_type == "reservation":
        sets = []
        params = []
        p_idx = 1
        if payload.reference_number is not None:
            sets.append(f"reservation_number = ${p_idx}")
            params.append(payload.reference_number.strip())
            updated_fields["reservation_number"] = payload.reference_number.strip()
            p_idx += 1
        if payload.secondary_reference is not None:
            sets.append(f"payment_ref = ${p_idx}")
            params.append(payload.secondary_reference.strip())
            updated_fields["payment_ref"] = payload.secondary_reference.strip()
            p_idx += 1
        if payload.notes is not None:
            sets.append(f"receipt_number = ${p_idx}")
            params.append(payload.notes.strip())
            updated_fields["receipt_number"] = payload.notes.strip()
            p_idx += 1
        if payload.payment_method is not None:
            sets.append(f"payment_method = ${p_idx}")
            params.append(payload.payment_method.strip())
            updated_fields["payment_method"] = payload.payment_method.strip()
            p_idx += 1
        if sets:
            params.append(entity_id)
            await conn.execute(f"UPDATE reservations SET {', '.join(sets)} WHERE reservation_id = ${p_idx}", *params)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported entity type '{entity_type}'")

    return ResponseEnvelope(
        data={"entity_type": entity_type, "entity_id": entity_id, "updated": updated_fields},
        meta=BaseMeta()
    )



