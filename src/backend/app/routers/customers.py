import hashlib
from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, status, Header
import asyncpg
from app.database import get_db
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, BaseMeta, current_actor_id
from app.schemas.customers import CustomerOut, CustomerCreate, CustomerUpdate, Customer360Out
from app.routers.auth import resolve_user_data_scope
from app.services.workflow_engine import WorkflowEngine
from app.services.audit_service import AuditService


router = APIRouter(prefix="/customers", tags=["Customers"])

CUSTOMER_SELECT_QUERY = """
    SELECT 
        customer_id,
        organization_id,
        customer_type,
        first_name,
        last_name,
        CASE
            WHEN customer_type = 'COMPANY' THEN COALESCE(
                NULLIF(TRIM(company_name), ''),
                NULLIF(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, ''))), ''),
                'Company'
            )
            ELSE COALESCE(
                NULLIF(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, ''))), ''),
                NULLIF(TRIM(company_name), ''),
                'Unknown'
            )
        END AS full_name,
        CASE
            WHEN customer_type = 'COMPANY'
                 AND LOWER(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, '')))) NOT IN ('', 'new customer')
            THEN NULLIF(TRIM(CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, ''))), '')
            ELSE NULL
        END AS authorized_person_name,
        company_name,
        nationality_code,
        preferred_language,
        mobile,
        email,
        national_id_hash,
        bank_name,
        bank_iban,
        status,
        created_at,
        updated_at
    FROM customers
"""

@router.get("", response_model=CollectionEnvelope[CustomerOut])
async def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    customer_type: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    company_name: Optional[str] = None,
    customer_id: Optional[str] = None,
    mobile: Optional[str] = None,
    email: Optional[str] = None,
    national_id: Optional[str] = None,
    for_lookup: bool = Query(False),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1

    # Check if this query is an explicit customer search/lookup (e.g. searching by phone, national ID, name, or for lead creation)
    is_lookup_query = for_lookup or any(
        f and f.strip() for f in (search, mobile, email, national_id, customer_id, first_name, last_name, company_name)
    )

    # Role-based & multi-tenant data scoping enforcement
    if x_user_id:
        # 1. Fetch effective permissions granted to the requesting user
        perm_rows = await conn.fetch("""
            SELECT DISTINCT p.code
            FROM user_roles ur
            JOIN role_permissions rp ON ur.role_id = rp.role_id
            JOIN permissions p ON rp.permission_id = p.permission_id
            WHERE ur.user_id = $1
        """, x_user_id)
        user_perms = set(r["code"].upper() for r in perm_rows)

        # 2. Check if user is qualified by permission (CUSTOMER_READ, CUSTOMER_WRITE, ADMIN)
        has_customer_perm = any(p in user_perms for p in ("CUSTOMER_READ", "CUSTOMER_WRITE", "ADMIN"))

        # 3. If user has explicit customer read/write permissions or is performing a customer lookup,
        # they have full access to view/search customers across the organization.
        # If a user DOES NOT have customer read/write permissions and is not doing a lookup,
        # restrict their view to customers tied to their assigned operational records.
        if not has_customer_perm and not is_lookup_query:
            roles = await conn.fetch(
                "SELECT r.role_code FROM user_roles ur JOIN roles r ON ur.role_id = r.role_id WHERE ur.user_id = $1",
                x_user_id
            )
            role_codes = [r["role_code"] for r in roles]
            scope = resolve_user_data_scope(role_codes)
            if scope == "OWN":
                conditions.append(f"""
                    (EXISTS (SELECT 1 FROM leads l WHERE l.customer_id = customers.customer_id AND l.assigned_user_id = ${p_idx})
                     OR EXISTS (SELECT 1 FROM opportunities o WHERE o.customer_id = customers.customer_id AND o.assigned_user_id = ${p_idx})
                     OR EXISTS (SELECT 1 FROM tasks t WHERE t.customer_id = customers.customer_id AND t.assigned_user_id = ${p_idx})
                     OR EXISTS (SELECT 1 FROM units u WHERE u.owner_customer_id = customers.customer_id AND u.assigned_user_id = ${p_idx}))
                """)
                params.append(x_user_id)
                p_idx += 1
            elif scope == "BRANCH":
                u_branch = await conn.fetchval("SELECT branch_id FROM users WHERE user_id = $1", x_user_id)
                if u_branch:
                    conditions.append(f"""
                        (EXISTS (SELECT 1 FROM leads l WHERE l.customer_id = customers.customer_id AND l.branch_id = ${p_idx})
                         OR EXISTS (SELECT 1 FROM opportunities o JOIN users u_opp ON o.assigned_user_id = u_opp.user_id WHERE o.customer_id = customers.customer_id AND u_opp.branch_id = ${p_idx})
                         OR EXISTS (SELECT 1 FROM tasks t JOIN users u_tsk ON t.assigned_user_id = u_tsk.user_id WHERE t.customer_id = customers.customer_id AND u_tsk.branch_id = ${p_idx})
                         OR EXISTS (SELECT 1 FROM units un JOIN users u_un ON un.assigned_user_id = u_un.user_id WHERE un.owner_customer_id = customers.customer_id AND u_un.branch_id = ${p_idx}))
                    """)
                    params.append(u_branch)
                    p_idx += 1

    if customer_id and customer_id.strip():
        cid_val = customer_id.strip()
        conditions.append(f"CAST(customer_id AS TEXT) ILIKE ${p_idx}")
        params.append(f"%{cid_val}%")
        p_idx += 1

    if first_name and first_name.strip():
        conditions.append(f"first_name ILIKE ${p_idx}")
        params.append(f"%{first_name.strip()}%")
        p_idx += 1

    if last_name and last_name.strip():
        conditions.append(f"last_name ILIKE ${p_idx}")
        params.append(f"%{last_name.strip()}%")
        p_idx += 1

    if company_name and company_name.strip():
        conditions.append(f"company_name ILIKE ${p_idx}")
        params.append(f"%{company_name.strip()}%")
        p_idx += 1

    if mobile and mobile.strip():
        conditions.append(f"mobile ILIKE ${p_idx}")
        params.append(f"%{mobile.strip()}%")
        p_idx += 1

    if email and email.strip():
        conditions.append(f"email ILIKE ${p_idx}")
        params.append(f"%{email.strip()}%")
        p_idx += 1

    if national_id and national_id.strip():
        nid_val = national_id.strip()
        nid_hash = hashlib.sha256(nid_val.encode()).hexdigest()
        conditions.append(f"(national_id_hash ILIKE ${p_idx} OR national_id_hash = ${p_idx + 1})")
        params.extend([f"%{nid_val}%", nid_hash])
        p_idx += 2

    if customer_type:
        conditions.append(f"customer_type = ${p_idx}")
        params.append(customer_type.upper())
        p_idx += 1

    if search and search.strip():
        s = search.strip()
        s_hash = hashlib.sha256(s.encode()).hexdigest()
        conditions.append(
            f"(first_name ILIKE ${p_idx} OR last_name ILIKE ${p_idx} OR company_name ILIKE ${p_idx} "
            f"OR mobile ILIKE ${p_idx} OR email ILIKE ${p_idx} OR CAST(customer_id AS TEXT) ILIKE ${p_idx} "
            f"OR national_id_hash ILIKE ${p_idx} OR national_id_hash = ${p_idx + 1})"
        )
        params.extend([f"%{s}%", s_hash])
        p_idx += 2

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(f"SELECT count(*) FROM customers WHERE {where_clause}", *params)

    query = f"""
        {CUSTOMER_SELECT_QUERY}
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [CustomerOut(**dict(row)) for row in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.get("/{customer_id}", response_model=ResponseEnvelope[CustomerOut])
async def get_customer(customer_id: str, conn: asyncpg.Connection = Depends(get_db)):
    query = f"{CUSTOMER_SELECT_QUERY} WHERE customer_id = $1"
    row = await conn.fetchrow(query, customer_id)
    if not row:
        raise HTTPException(status_code=404, detail="Customer not found")
    return ResponseEnvelope(data=CustomerOut(**dict(row)), meta=BaseMeta())

@router.get("/{customer_id}/360", response_model=ResponseEnvelope[Customer360Out])
async def get_customer_360(
    customer_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    # 1. Profile
    c_row = await conn.fetchrow(f"{CUSTOMER_SELECT_QUERY} WHERE customer_id = $1", customer_id)
    if not c_row:
        raise HTTPException(status_code=404, detail="Customer not found")
    profile = CustomerOut(**dict(c_row))

    # 2. Leads
    leads_rows = await conn.fetch(
        "SELECT lead_id, status, priority, inquiry_type, budget_min, budget_max, created_at FROM leads WHERE customer_id = $1 ORDER BY created_at DESC",
        customer_id
    )
    leads = [dict(r) for r in leads_rows]

    # 3. Opportunities
    opp_rows = await conn.fetch(
        "SELECT opportunity_id, stage, expected_value, expected_close_date, created_at FROM opportunities WHERE customer_id = $1 ORDER BY created_at DESC",
        customer_id
    )
    opportunities = [dict(r) for r in opp_rows]

    # 4. Sales Progression: Viewings, Offers, Reservations, Contracts
    viewing_rows = await conn.fetch(
        """
        SELECT v.viewing_id, v.unit_id, u.unit_number, v.scheduled_start, v.status, v.outcome
        FROM viewings v LEFT JOIN units u ON v.unit_id = u.unit_id
        WHERE v.customer_id = $1 ORDER BY v.scheduled_start DESC
        """,
        customer_id,
    )
    offer_rows = await conn.fetch(
        """
        SELECT ofr.offer_id, ofr.opportunity_id, ofr.unit_id, u.unit_number, ofr.offer_amount, ofr.status, ofr.submitted_at AS created_at
        FROM offers ofr
        JOIN opportunities o ON ofr.opportunity_id = o.opportunity_id
        LEFT JOIN units u ON ofr.unit_id = u.unit_id
        WHERE o.customer_id = $1 ORDER BY ofr.submitted_at DESC NULLS LAST
        """,
        customer_id,
    )
    reservation_rows = await conn.fetch(
        """
        SELECT r.reservation_id, r.reservation_number, r.unit_id, u.unit_number, r.deposit_amount, r.status, r.reserved_at, r.expires_at
        FROM reservations r LEFT JOIN units u ON r.unit_id = u.unit_id
        WHERE r.customer_id = $1 ORDER BY r.reserved_at DESC
        """,
        customer_id,
    )
    contract_rows = await conn.fetch(
        """
        SELECT c.contract_id, c.contract_number, c.contract_type, c.contract_value, c.contract_value AS total_value, c.status, c.start_date, c.signed_at
        FROM contracts c
        LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
        LEFT JOIN opportunities o ON c.opportunity_id = o.opportunity_id
        LEFT JOIN leads l ON c.lead_id = l.lead_id
        WHERE COALESCE(r.customer_id, o.customer_id, l.customer_id) = $1
        ORDER BY c.signed_at DESC NULLS LAST, c.start_date DESC NULLS LAST
        """,
        customer_id,
    )

    # 5. Tenancies, Management Contracts & Owned Units
    tenancy_rows = await conn.fetch(
        "SELECT tenancy_id, unit_id, contract_number, start_date, end_date, rent_amount, status FROM tenancies WHERE tenant_customer_id = $1 ORDER BY start_date DESC",
        customer_id
    )
    pmc_rows = await conn.fetch(
        """
        SELECT mc.management_contract_id, mc.contract_number, mc.fee_type, mc.fee_rate, mc.start_date, mc.end_date, mc.status,
               COALESCE(mc.management_scope, 'MIXED') AS management_scope,
               COALESCE(mc.billing_cycle, 'ANNUAL') AS billing_cycle,
               COALESCE(mc.auto_include_future_units, TRUE) AS auto_include_future_units,
               (SELECT count(*) FROM managed_projects mp WHERE mp.management_contract_id = mc.management_contract_id)::int AS managed_projects_count,
               (SELECT count(*) FROM managed_buildings mb WHERE mb.management_contract_id = mc.management_contract_id)::int AS managed_buildings_count,
               (SELECT count(*) FROM managed_units mu WHERE mu.management_contract_id = mc.management_contract_id)::int AS managed_units_count
        FROM management_contracts mc
        WHERE mc.customer_id = $1 ORDER BY mc.start_date DESC
        """,
        customer_id,
    )
    unit_rows = await conn.fetch(
        """
        SELECT DISTINCT u.unit_id, u.unit_number, u.asking_price, u.rent_price, u.status
        FROM units u
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
        WHERE u.owner_customer_id = $1
           OR b.owner_customer_id = $1
           OR p.owner_customer_id = $1
           OR p.developer_customer_id = $1
           OR b.developer_customer_id = $1
           OR u.developer_customer_id = $1
        """,
        customer_id
    )

    # 6. Payments & Rent Collections
    payment_rows = await conn.fetch(
        """
        SELECT p.payment_id, p.payment_reference, p.contract_id, c.contract_number,
               p.amount_due, p.amount_paid, p.status, p.due_date, p.paid_at
        FROM payments p
        JOIN contracts c ON p.contract_id = c.contract_id
        LEFT JOIN reservations r ON c.reservation_id = r.reservation_id
        LEFT JOIN opportunities o ON c.opportunity_id = o.opportunity_id
        LEFT JOIN leads l ON c.lead_id = l.lead_id
        WHERE COALESCE(r.customer_id, o.customer_id, l.customer_id) = $1
        ORDER BY p.due_date DESC NULLS LAST
        """,
        customer_id,
    )
    rc_rows = await conn.fetch(
        """
        SELECT rc.rent_collection_id, rc.tenancy_id, t.contract_number, rc.amount_due, rc.amount_paid, rc.status, rc.due_date, rc.paid_at
        FROM rent_collections rc
        JOIN tenancies t ON rc.tenancy_id = t.tenancy_id
        WHERE t.tenant_customer_id = $1
        ORDER BY rc.due_date DESC
        """,
        customer_id,
    )

    # 7. Communications
    comm_rows = await conn.fetch(
        """
        SELECT communication_id, channel, direction, subject, body AS message_body, sent_at, delivery_status AS status
        FROM communications
        WHERE customer_id = $1
        ORDER BY COALESCE(sent_at, created_at) DESC NULLS LAST LIMIT 50
        """,
        customer_id,
    )

    # 8. Tasks & Activities
    task_rows = await conn.fetch(
        """
        SELECT task_id, title, status, priority, due_at, completed_at
        FROM tasks WHERE customer_id = $1
        ORDER BY created_at DESC LIMIT 50
        """,
        customer_id,
    )
    act_rows = await conn.fetch(
        """
        SELECT a.activity_id, at.name AS activity_type_name, a.subject, a.outcome,
               COALESCE(a.completed_at, a.scheduled_at, a.created_at) AS occurred_at
        FROM activities a
        LEFT JOIN activity_types at ON a.activity_type_id = at.activity_type_id
        WHERE a.customer_id = $1
        ORDER BY COALESCE(a.completed_at, a.scheduled_at, a.created_at) DESC NULLS LAST LIMIT 50
        """,
        customer_id,
    )

    # 9. Documents & Maintenance Tickets
    doc_rows = await conn.fetch(
        """
        SELECT d.document_id, d.file_name, dt.code AS document_type_code, d.version_no, d.status, d.expires_at, d.created_at
        FROM documents d
        LEFT JOIN document_types dt ON d.document_type_id = dt.document_type_id
        WHERE d.customer_id = $1
        ORDER BY d.created_at DESC
        """,
        customer_id,
    )
    ticket_rows = await conn.fetch(
        "SELECT ticket_id, unit_id, priority, category, description, status, opened_at FROM maintenance_tickets WHERE reported_by_customer_id = $1 ORDER BY opened_at DESC",
        customer_id
    )

    # 10. Audit-relevant history (restricted to authorized governance/audit/manager roles)
    actor = x_user_id or current_actor_id.get()
    audit_history: List[Any] = []
    can_view_audit = True
    if actor and actor != "GUEST":
        r_rows = await conn.fetch(
            "SELECT r.role_code FROM user_roles ur JOIN roles r ON ur.role_id = r.role_id WHERE ur.user_id = $1",
            actor,
        )
        rcodes = {r["role_code"].upper() for r in r_rows}
        if rcodes and not (rcodes & {"SYS_ADMIN", "ADMIN", "AUDITOR", "GENERAL_MANAGER", "BRANCH_MANAGER"}):
            can_view_audit = False
    if can_view_audit:
        aud_rows = await conn.fetch(
            """
            SELECT al.audit_log_id, al.entity_type, al.entity_id, al.action, u.full_name AS user_name, al.created_at
            FROM audit_logs al
            LEFT JOIN users u ON al.user_id = u.user_id
            WHERE (al.entity_type = 'CUSTOMER' AND al.entity_id = $1)
               OR (al.entity_type = 'LEAD' AND al.entity_id = ANY($2::varchar[]))
            ORDER BY al.created_at DESC LIMIT 30
            """,
            customer_id,
            [l["lead_id"] for l in leads],
        )
        audit_history = [dict(r) for r in aud_rows]

    c360 = Customer360Out(
        profile=profile,
        leads=leads,
        opportunities=opportunities,
        viewings=[dict(r) for r in viewing_rows],
        offers=[dict(r) for r in offer_rows],
        reservations=[dict(r) for r in reservation_rows],
        contracts=[dict(r) for r in contract_rows],
        tenancies=[dict(r) for r in tenancy_rows],
        management_contracts=[dict(r) for r in pmc_rows],
        owned_units=[dict(r) for r in unit_rows],
        payments=[dict(r) for r in payment_rows],
        rent_collections=[dict(r) for r in rc_rows],
        communications=[dict(r) for r in comm_rows],
        tasks=[dict(r) for r in task_rows],
        activities=[dict(r) for r in act_rows],
        documents=[dict(r) for r in doc_rows],
        tickets=[dict(r) for r in ticket_rows],
        audit_history=audit_history,
    )
    return ResponseEnvelope(data=c360, meta=BaseMeta())

@router.post("", response_model=ResponseEnvelope[CustomerOut], status_code=status.HTTP_201_CREATED)
async def create_customer(payload: CustomerCreate, conn: asyncpg.Connection = Depends(get_db)):
    org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
    if not org_id:
        raise HTTPException(status_code=500, detail="No active organization found")

    customer_id, is_duplicate, cust_info = await WorkflowEngine.find_or_create_customer(
        conn=conn,
        org_id=org_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        mobile=payload.mobile,
        email=payload.email,
        national_id=payload.national_id,
        company_name=payload.company_name,
        customer_type=payload.customer_type.upper() if payload.customer_type else "INDIVIDUAL",
        bank_name=payload.bank_name,
        bank_iban=payload.bank_iban
    )

    row = await conn.fetchrow(f"{CUSTOMER_SELECT_QUERY} WHERE customer_id = $1", customer_id)
    cust_out = CustomerOut(**dict(row))
    if not is_duplicate:
        await AuditService.record(conn, "CUSTOMER", customer_id, "CREATE", new_val=payload.model_dump(exclude_none=True))
    if is_duplicate:
        cust_out.is_duplicate = True
        matched_label = cust_info.get("matched_by") or "بيانات الاتصال"
        cust_out.duplicate_note = f"تم العثور على ملف عميل قائم مطابق عبر {matched_label} ({cust_info.get('full_name')}) وتم استرجاع ملفه بدلاً من تكراره."
    return ResponseEnvelope(data=cust_out, meta=BaseMeta())


@router.patch("/{customer_id}", response_model=ResponseEnvelope[CustomerOut])
async def update_customer(customer_id: str, payload: CustomerUpdate, conn: asyncpg.Connection = Depends(get_db)):
    existing = await conn.fetchrow("SELECT customer_id FROM customers WHERE customer_id = $1", customer_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Customer not found")

    updates = []
    params = []
    p_idx = 1

    fields_set = getattr(payload, "model_fields_set", set())

    if payload.customer_type is not None:
        updates.append(f"customer_type = ${p_idx}")
        params.append(payload.customer_type.upper())
        p_idx += 1

    if "first_name" in fields_set or payload.first_name is not None:
        clean_fn = payload.first_name.strip() if payload.first_name and payload.first_name.strip() else None
        updates.append(f"first_name = ${p_idx}")
        params.append(clean_fn)
        p_idx += 1

    if "last_name" in fields_set or payload.last_name is not None:
        clean_ln = payload.last_name.strip() if payload.last_name and payload.last_name.strip() else None
        updates.append(f"last_name = ${p_idx}")
        params.append(clean_ln)
        p_idx += 1

    if "company_name" in fields_set or payload.company_name is not None:
        clean_cn = payload.company_name.strip() if payload.company_name and payload.company_name.strip() else None
        updates.append(f"company_name = ${p_idx}")
        params.append(clean_cn)
        p_idx += 1

    if payload.nationality_code is not None:
        updates.append(f"nationality_code = ${p_idx}")
        params.append(payload.nationality_code.upper()[:2])
        p_idx += 1

    if payload.preferred_language is not None:
        updates.append(f"preferred_language = ${p_idx}")
        params.append(payload.preferred_language.lower())
        p_idx += 1

    if payload.mobile is not None:
        updates.append(f"mobile = ${p_idx}")
        params.append(payload.mobile)
        p_idx += 1

    if payload.email is not None:
        updates.append(f"email = ${p_idx}")
        params.append(payload.email)
        p_idx += 1

    if payload.national_id is not None:
        nid_hash = hashlib.sha256(payload.national_id.strip().encode()).hexdigest() if payload.national_id.strip() else None
        updates.append(f"national_id_hash = ${p_idx}")
        params.append(nid_hash)
        p_idx += 1

    if payload.status is not None:
        updates.append(f"status = ${p_idx}")
        params.append(payload.status.upper())
        p_idx += 1

    if payload.bank_name is not None:
        updates.append(f"bank_name = ${p_idx}")
        params.append(payload.bank_name.strip() if payload.bank_name else None)
        p_idx += 1

    if payload.bank_iban is not None:
        updates.append(f"bank_iban = ${p_idx}")
        params.append(payload.bank_iban.strip() if payload.bank_iban else None)
        p_idx += 1

    if updates:
        updates.append("updated_at = now()")
        params.append(customer_id)
        query = f"UPDATE customers SET {', '.join(updates)} WHERE customer_id = ${p_idx}"
        await conn.execute(query, *params)
        await AuditService.record(conn, "CUSTOMER", customer_id, "UPDATE", new_val=payload.model_dump(exclude_unset=True))

    row = await conn.fetchrow(f"{CUSTOMER_SELECT_QUERY} WHERE customer_id = $1", customer_id)
    return ResponseEnvelope(data=CustomerOut(**dict(row)), meta=BaseMeta())
