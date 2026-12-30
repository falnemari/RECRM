import hashlib
import re
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query, HTTPException, status, Header
import asyncpg
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, BaseMeta, current_actor_id
from app.schemas.leads import (
    LeadOut, LeadCreate, LeadUpdate, LeadNoteOut, LeadNoteCreate, LeadUnitItem,
    LeadQualifyIn, LeadContactIn
)
from app.routers.auth import check_user_scope_override, resolve_user_data_scope, resolve_data_scope_filter
from app.services.workflow_engine import WorkflowEngine
from app.services.audit_service import AuditService


class LeadAssignIn(BaseModel):
    assigned_user_id: str
    branch_id: Optional[str] = None
    notes: Optional[str] = None


class LeadDeduplicateCheckIn(BaseModel):
    mobile: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None

router = APIRouter(prefix="/leads", tags=["Leads"])

async def fetch_lead_units(conn: asyncpg.Connection, lead_id: str) -> List[LeadUnitItem]:
    rows = await conn.fetch("""
        SELECT 
            lu.unit_id,
            un.unit_number,
            un.owner_customer_id,
            CASE WHEN owner_c.customer_type = 'COMPANY' AND COALESCE(TRIM(owner_c.company_name), '') <> '' THEN owner_c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(owner_c.first_name, ''), ' ', COALESCE(owner_c.last_name, ''))), ''), owner_c.company_name) END AS unit_owner_name,
            owner_c.mobile AS unit_owner_mobile,
            b.name AS building_name,
            p.name_en AS project_name,
            CAST(COALESCE(un.asking_price, un.rent_price) AS FLOAT) AS unit_price,
            un.bedrooms,
            lu.is_primary
        FROM lead_units lu
        JOIN units un ON lu.unit_id = un.unit_id
        LEFT JOIN customers owner_c ON un.owner_customer_id = owner_c.customer_id
        LEFT JOIN buildings b ON un.building_id = b.building_id
        LEFT JOIN projects p ON b.project_id = p.project_id
        WHERE lu.lead_id = $1
        ORDER BY lu.is_primary DESC, lu.created_at ASC
    """, lead_id)
    return [LeadUnitItem(**dict(r)) for r in rows]

LEAD_SELECT_QUERY = """
    SELECT 
        l.lead_id,
        l.organization_id,
        l.customer_id,
        COALESCE(CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END, 'Unknown Customer') AS customer_name,
        c.mobile AS customer_mobile,
        c.email AS customer_email,
        l.lead_source_id,
        ls.name AS lead_source_name,
        l.campaign_id,
        camp.name AS campaign_name,
        camp.channel AS campaign_channel,
        l.listing_id,
        lst.title_ar AS listing_title_ar,
        lst.title_en AS listing_title_en,
        l.assigned_user_id,
        u.full_name AS assigned_user_name,
        l.branch_id,
        l.status,
        l.priority,
        l.inquiry_type,
        CAST(l.budget_min AS FLOAT) AS budget_min,
        CAST(l.budget_max AS FLOAT) AS budget_max,
        l.preferred_city_id,
        ci.name_en AS preferred_city_name,
        ci.name_ar AS preferred_city_name_ar,
        l.preferred_property_type_id,
        pt.name_en AS preferred_property_type_name,
        pt.name_ar AS preferred_property_type_name_ar,
        l.bedrooms_min,
        CAST(l.area_min_sqm AS FLOAT) AS area_min_sqm,
        l.project_id,
        l.building_id,
        l.floor_no,
        l.total_floors,
        l.bathrooms_min,
        l.parking_spaces,
        l.orientation,
        CAST(l.annual_operating_expenses AS FLOAT) AS annual_operating_expenses,
        CAST(l.annual_vacancy_rate AS FLOAT) AS annual_vacancy_rate,
        l.investment_notes,
        l.unit_id,
        un.unit_number,
        COALESCE(b_lead.name, b.name) AS building_name,
        COALESCE(p_lead.name_en, p.name_en) AS project_name,
        COALESCE(p_lead.name_ar, p.name_ar) AS project_name_ar,
        b_lead.building_code,
        CAST(COALESCE(un.asking_price, un.rent_price) AS FLOAT) AS unit_price,
        l.first_contact_due_at,
        l.first_contact_at,
        l.created_at,
        l.updated_at
    FROM leads l
    LEFT JOIN customers c ON l.customer_id = c.customer_id
    LEFT JOIN lead_sources ls ON l.lead_source_id = ls.lead_source_id
    LEFT JOIN campaigns camp ON l.campaign_id = camp.campaign_id
    LEFT JOIN listings lst ON l.listing_id = lst.listing_id
    LEFT JOIN users u ON l.assigned_user_id = u.user_id
    LEFT JOIN cities ci ON l.preferred_city_id = ci.city_id
    LEFT JOIN property_types pt ON l.preferred_property_type_id = pt.property_type_id
    LEFT JOIN units un ON l.unit_id = un.unit_id
    LEFT JOIN buildings b ON un.building_id = b.building_id
    LEFT JOIN projects p ON b.project_id = p.project_id
    LEFT JOIN buildings b_lead ON l.building_id = b_lead.building_id
    LEFT JOIN projects p_lead ON COALESCE(l.project_id, b_lead.project_id) = p_lead.project_id
"""

@router.get("", response_model=CollectionEnvelope[LeadOut])
async def list_leads(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = None,
    inquiry_type: Optional[str] = None,
    assigned_user_id: Optional[str] = None,
    branch_id: Optional[str] = None,
    customer_id: Optional[str] = None,
    campaign_id: Optional[str] = None,
    listing_id: Optional[str] = None,
    search: Optional[str] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    scope_info = await resolve_data_scope_filter(conn, x_user_id, assigned_user_id)
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1

    if status_filter:
        conditions.append(f"l.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if priority:
        pri = priority.upper()
        if pri in ("MEDIUM", "NORMAL"):
            conditions.append("l.priority IN ('MEDIUM', 'NORMAL')")
        else:
            conditions.append(f"l.priority = ${p_idx}")
            params.append(pri)
            p_idx += 1

    if inquiry_type:
        inq = inquiry_type.upper()
        if inq in ("INVEST", "INVESTMENT"):
            conditions.append("l.inquiry_type IN ('INVEST', 'INVESTMENT')")
        else:
            conditions.append(f"l.inquiry_type = ${p_idx}")
            params.append(inq)
            p_idx += 1

    if scope_info["scope_type"] == "OWN":
        conditions.append(f"l.assigned_user_id = ${p_idx}")
        params.append(scope_info["user_id"])
        p_idx += 1
    elif scope_info["scope_type"] == "BRANCH":
        conditions.append(
            f"(l.branch_id = ${p_idx} OR l.assigned_user_id IN (SELECT user_id FROM users WHERE branch_id = ${p_idx}) OR l.assigned_user_id = ${p_idx + 1})"
        )
        params.append(scope_info["branch_id"])
        params.append(scope_info.get("user_id") or "")
        p_idx += 2
    elif scope_info["scope_type"] == "GLOBAL" and scope_info.get("organization_id"):
        conditions.append(f"l.organization_id = ${p_idx}")
        params.append(scope_info["organization_id"])
        p_idx += 1

    if scope_info["scope_type"] == "GLOBAL" and branch_id and branch_id.strip():
        conditions.append(f"(l.branch_id = ${p_idx} OR l.assigned_user_id IN (SELECT user_id FROM users WHERE branch_id = ${p_idx}))")
        params.append(branch_id.strip())
        p_idx += 1

    if customer_id and customer_id.strip():
        conditions.append(f"CAST(l.customer_id AS TEXT) ILIKE ${p_idx}")
        params.append(f"%{customer_id.strip()}%")
        p_idx += 1

    if campaign_id and campaign_id.strip():
        conditions.append(f"l.campaign_id = ${p_idx}")
        params.append(campaign_id.strip())
        p_idx += 1

    if listing_id and listing_id.strip():
        conditions.append(f"l.listing_id = ${p_idx}")
        params.append(listing_id.strip())
        p_idx += 1

    if search and search.strip():
        s = search.strip()
        clean_digits = "".join(filter(str.isdigit, s))
        core_digits = clean_digits
        if core_digits.startswith("966"):
            core_digits = core_digits[3:]
        core_digits = core_digits.lstrip("0")

        if len(core_digits) >= 4:
            conditions.append(
                f"(c.first_name ILIKE ${p_idx} OR c.last_name ILIKE ${p_idx} OR c.company_name ILIKE ${p_idx} "
                f"OR c.mobile ILIKE ${p_idx} "
                f"OR regexp_replace(COALESCE(c.mobile, ''), '\\D', '', 'g') ILIKE ${p_idx + 1} "
                f"OR c.email ILIKE ${p_idx} "
                f"OR CAST(l.lead_id AS TEXT) ILIKE ${p_idx} OR CAST(l.customer_id AS TEXT) ILIKE ${p_idx})"
            )
            params.append(f"%{s}%")
            params.append(f"%{core_digits}%")
            p_idx += 2
        else:
            conditions.append(
                f"(c.first_name ILIKE ${p_idx} OR c.last_name ILIKE ${p_idx} OR c.company_name ILIKE ${p_idx} "
                f"OR c.mobile ILIKE ${p_idx} OR c.email ILIKE ${p_idx} "
                f"OR CAST(l.lead_id AS TEXT) ILIKE ${p_idx} OR CAST(l.customer_id AS TEXT) ILIKE ${p_idx})"
            )
            params.append(f"%{s}%")
            p_idx += 1

    where_clause = " AND ".join(conditions)

    count_query = f"SELECT count(*) FROM leads l LEFT JOIN customers c ON l.customer_id = c.customer_id WHERE {where_clause}"
    total = await conn.fetchval(count_query, *params)

    query = f"""
        {LEAD_SELECT_QUERY}
        WHERE {where_clause}
        ORDER BY l.created_at DESC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    
    lead_ids = [r["lead_id"] for r in rows]
    units_by_lead = {}
    if lead_ids:
        u_rows = await conn.fetch("""
            SELECT 
                lu.lead_id,
                lu.unit_id,
                un.unit_number,
                b.name AS building_name,
                p.name_en AS project_name,
                CAST(COALESCE(un.asking_price, un.rent_price) AS FLOAT) AS unit_price,
                un.bedrooms,
                lu.is_primary
            FROM lead_units lu
            JOIN units un ON lu.unit_id = un.unit_id
            LEFT JOIN buildings b ON un.building_id = b.building_id
            LEFT JOIN projects p ON b.project_id = p.project_id
            WHERE lu.lead_id = ANY($1)
            ORDER BY lu.is_primary DESC, lu.created_at ASC
        """, lead_ids)
        for ur in u_rows:
            d = dict(ur)
            lid = d.pop("lead_id")
            units_by_lead.setdefault(lid, []).append(LeadUnitItem(**d))

    data = [LeadOut(**dict(row), units=units_by_lead.get(row["lead_id"], [])) for row in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.get("/{lead_id}", response_model=ResponseEnvelope[LeadOut])
async def get_lead(
    lead_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    query = f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1"
    row = await conn.fetchrow(query, lead_id)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    if x_user_id:
        roles = await conn.fetch(
            "SELECT r.role_code FROM user_roles ur JOIN roles r ON ur.role_id = r.role_id WHERE ur.user_id = $1",
            x_user_id
        )
        scope = resolve_user_data_scope([r["role_code"] for r in roles])
        if scope == "OWN" and row["assigned_user_id"] != x_user_id:
            raise HTTPException(status_code=403, detail="Access denied: Lead belongs to another agent")
        if scope == "BRANCH":
            u_branch = await conn.fetchval("SELECT branch_id FROM users WHERE user_id = $1", x_user_id)
            if u_branch:
                ag_branch = await conn.fetchval("SELECT branch_id FROM users WHERE user_id = $1", row["assigned_user_id"])
                if row["branch_id"] != u_branch and ag_branch != u_branch:
                    raise HTTPException(status_code=403, detail="Access denied: Lead belongs to another branch")
    units = await fetch_lead_units(conn, lead_id)
    return ResponseEnvelope(data=LeadOut(**dict(row), units=units), meta=BaseMeta())

class LeadUnblockIn(BaseModel):
    action: str
    notes: Optional[str] = None

@router.get("/{lead_id}/situation", response_model=ResponseEnvelope[dict])
async def get_lead_situation_endpoint(
    lead_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    360-Degree Operational Situation & Next Action Engine for a Lead:
    Compiles complete milestone timeline, bottleneck/stalling status, and recommended actions.
    """
    if x_user_id:
        lead_agent = await conn.fetchval("SELECT assigned_user_id FROM leads WHERE lead_id = $1", lead_id)
        if lead_agent:
            roles = await conn.fetch(
                "SELECT r.role_code FROM user_roles ur JOIN roles r ON ur.role_id = r.role_id WHERE ur.user_id = $1",
                x_user_id
            )
            scope = resolve_user_data_scope([r["role_code"] for r in roles])
            if scope == "OWN" and lead_agent != x_user_id:
                raise HTTPException(status_code=403, detail="Access denied: Lead belongs to another agent")
    try:
        data = await WorkflowEngine.get_entity_situation(conn=conn, lead_id=lead_id)
        return ResponseEnvelope(data=data, meta=BaseMeta())
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/{lead_id}/unblock", response_model=ResponseEnvelope[dict])
async def unblock_lead_endpoint(
    lead_id: str,
    payload: LeadUnblockIn,
    conn: asyncpg.Connection = Depends(get_db),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID")
):
    """
    Executes a 1-click unblock action on any stalled lead.
    """
    try:
        async with conn.transaction():
            data = await WorkflowEngine.unblock_entity_situation(
                conn=conn,
                action=payload.action,
                lead_id=lead_id,
                user_id=x_user_id,
                notes=payload.notes
            )
        return ResponseEnvelope(data=data, meta=BaseMeta())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("", response_model=ResponseEnvelope[LeadOut], status_code=status.HTTP_201_CREATED)
async def create_lead(payload: LeadCreate, conn: asyncpg.Connection = Depends(get_db)):
    org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
    if not org_id:
        raise HTTPException(status_code=500, detail="No active organization found")

    async with conn.transaction():
        # 1. Customer Deduplication & Resolution
        customer_id = payload.customer_id
        is_duplicate_customer = False
        duplicate_note = None

        if not customer_id and (payload.first_name or payload.mobile or payload.email or payload.national_id):
            customer_id, is_duplicate_customer, cust_info = await WorkflowEngine.find_or_create_customer(
                conn=conn,
                org_id=org_id,
                first_name=payload.first_name,
                last_name=payload.last_name,
                mobile=payload.mobile,
                email=payload.email,
                national_id=payload.national_id,
                customer_type="INDIVIDUAL"
            )
            if is_duplicate_customer:
                matched_label = cust_info.get("matched_by") or "بيانات الاتصال"
                duplicate_note = f"تم العثور على ملف عميل قائم مطابق عبر {matched_label} ({cust_info.get('full_name')} - {customer_id}) وتم ربط الطلب بملفه بدلاً من تكراره."

        # 2. Determine Branch and Default Manager Assignment
        # Rule: If assigned_user_id is not explicitly specified, default to the Branch Manager
        # of preferred_city_id, or the General Manager when preferred_city_id is omitted.
        assigned_user_id = payload.assigned_user_id
        branch_id = None
        branch_manager_id = None
        explicit_user_provided = bool(assigned_user_id)

        if assigned_user_id:
            branch_id = await conn.fetchval("SELECT branch_id FROM users WHERE user_id = $1", assigned_user_id)
        else:
            branch_id, branch_manager_id = await WorkflowEngine.find_branch_and_manager_for_city(
                conn=conn,
                city_id=payload.preferred_city_id
            )
            assigned_user_id = branch_manager_id

        # If no explicit broker was selected, or if the selected user is a Branch/Sales/General Manager
        # rather than an operational broker, route via TASK_LEAD_ASSIGN so the manager assigns an agent.
        manager_routing_roles = {"BRANCH_MANAGER", "SALES_MANAGER", "GENERAL_MANAGER", "SALES_DIRECTOR", "SYS_ADMIN"}
        operational_broker_roles = {"SALES_AGENT", "LEASING_AGENT", "INVESTMENT_ADVISOR", "PROPERTY_MANAGER"}
        assignee_roles = set()
        if assigned_user_id:
            role_rows = await conn.fetch(
                "SELECT r.role_code FROM user_roles ur JOIN roles r ON ur.role_id = r.role_id WHERE ur.user_id = $1",
                assigned_user_id,
            )
            assignee_roles = {str(r["role_code"]).upper() for r in role_rows if r.get("role_code")}

        needs_broker_assignment = (
            not explicit_user_provided
            or (bool(assignee_roles & manager_routing_roles) and not bool(assignee_roles & operational_broker_roles))
        )

        # 3. SLA Deadlines
        now_dt = datetime.now(timezone.utc)
        first_contact_due_at = (now_dt + timedelta(minutes=30)) if assigned_user_id else None

        # Unit Specifications consistency & business rules
        eff_bedrooms_min = payload.bedrooms_min
        eff_area_min_sqm = payload.area_min_sqm
        eff_bathrooms_min = payload.bathrooms_min
        eff_parking_spaces = payload.parking_spaces
        eff_orientation = payload.orientation
        eff_floor_no = payload.floor_no
        eff_total_floors = payload.total_floors
        eff_project_id = payload.project_id
        eff_building_id = payload.building_id
        eff_annual_operating_expenses = payload.annual_operating_expenses
        eff_annual_vacancy_rate = payload.annual_vacancy_rate
        eff_investment_notes = payload.investment_notes

        if payload.preferred_property_type_id:
            pt_info = await conn.fetchrow(
                "SELECT code, category, name_en, name_ar FROM property_types WHERE property_type_id = $1",
                payload.preferred_property_type_id
            )
            if pt_info:
                pt_text = f"{pt_info['code'] or ''} {pt_info['category'] or ''} {pt_info['name_en'] or ''} {pt_info['name_ar'] or ''}".upper()
                is_land = "LAND" in pt_text or "أرض" in (pt_info['name_ar'] or "")
                if is_land:
                    # Rule: Land has no floors or building, and no bedrooms/bathrooms
                    if eff_bedrooms_min and not eff_area_min_sqm:
                        eff_area_min_sqm = float(eff_bedrooms_min)
                    eff_bedrooms_min = None
                    eff_bathrooms_min = None
                    eff_floor_no = None
                    eff_total_floors = None
                    eff_building_id = None
                else:
                    if eff_building_id:
                        bld = await conn.fetchrow("SELECT building_id, project_id, floors_count FROM buildings WHERE building_id = $1", eff_building_id)
                        if bld:
                            if not eff_project_id:
                                eff_project_id = bld["project_id"]
                            is_villa = any(k in pt_text for k in ["VILLA", "DUPLEX", "PENTHOUSE", "TOWNHOUSE"]) or any(k in (pt_info['name_ar'] or "") for k in ["فيلا", "دوبلكس", "بنتهاوس"])
                            if is_villa:
                                if eff_floor_no is not None and bld["floors_count"] is not None:
                                    span_end = eff_floor_no + (eff_total_floors or 1) - 1
                                    if span_end > bld["floors_count"]:
                                        raise HTTPException(
                                            status_code=400,
                                            detail=f"طوابق الفيلا/الدوبلكس في العمارة (تبدأ من الطابق {eff_floor_no} لتمتد {eff_total_floors or 1} طوابق حتى {span_end}) تتجاوز إجمالي عدد طوابق المبنى ({bld['floors_count']})."
                                        )
                            else:
                                if eff_floor_no is not None and bld["floors_count"] is not None and eff_floor_no > bld["floors_count"]:
                                    raise HTTPException(
                                        status_code=400,
                                        detail=f"رقم طابق الشقة ({eff_floor_no}) لا يمكن أن يتجاوز إجمالي عدد طوابق المبنى ({bld['floors_count']})."
                                    )

        # 4. Generate Sequential Lead ID & validate Marketing Attribution (Campaign / Listing)
        eff_listing_id = (payload.listing_id or "").strip() or None
        eff_campaign_id = (payload.campaign_id or "").strip() or None
        if eff_listing_id:
            lst_row = await conn.fetchrow(
                "SELECT listing_id, campaign_id, building_id, project_id, unit_id FROM listings WHERE listing_id = $1",
                eff_listing_id,
            )
            if not lst_row:
                raise HTTPException(status_code=404, detail=f"Listing {eff_listing_id} not found.")
            if not eff_campaign_id and lst_row["campaign_id"]:
                eff_campaign_id = lst_row["campaign_id"]
            if not eff_project_id and lst_row["project_id"]:
                eff_project_id = lst_row["project_id"]
            if not eff_building_id and lst_row["building_id"]:
                eff_building_id = lst_row["building_id"]
        if eff_campaign_id:
            camp_ok = await conn.fetchval("SELECT 1 FROM campaigns WHERE campaign_id = $1", eff_campaign_id)
            if not camp_ok:
                raise HTTPException(status_code=404, detail=f"Campaign {eff_campaign_id} not found.")

        lead_id = await get_next_id(conn, "leads", "lead")

        # 5. Insert Lead in 'NEW' status with all unit specifications
        await conn.execute(
            """
            INSERT INTO leads (
                lead_id, organization_id, customer_id, lead_source_id, campaign_id, listing_id,
                assigned_user_id, branch_id, unit_id, status, priority, inquiry_type, budget_min, budget_max,
                bedrooms_min, area_min_sqm, preferred_city_id, preferred_property_type_id,
                project_id, building_id, floor_no, total_floors, bathrooms_min, parking_spaces,
                orientation, annual_operating_expenses, annual_vacancy_rate, investment_notes,
                first_contact_due_at, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                $7, $8, $9, 'NEW', $10::text, $11, $12, $13, $14, $15, $16, $17,
                $18, $19, $20, $21, $22, $23, $24, $25, $26, $27,
                $28, NOW(), NOW()
            )
            """,
            lead_id, org_id, customer_id, payload.lead_source_id, eff_campaign_id, eff_listing_id,
            assigned_user_id, branch_id, payload.unit_id or None, payload.priority, payload.inquiry_type,
            payload.budget_min, payload.budget_max, eff_bedrooms_min, eff_area_min_sqm,
            payload.preferred_city_id, payload.preferred_property_type_id,
            eff_project_id, eff_building_id, eff_floor_no, eff_total_floors, eff_bathrooms_min, eff_parking_spaces,
            eff_orientation, eff_annual_operating_expenses, eff_annual_vacancy_rate, eff_investment_notes,
            first_contact_due_at
        )

        # Record automatic Lead Creation & Attribution events in Marketing stream
        await WorkflowEngine.record_lead_event(
            conn,
            lead_id=lead_id,
            event_type="CREATED",
            metadata={
                "inquiry_type": payload.inquiry_type,
                "priority": payload.priority,
                "lead_source_id": payload.lead_source_id,
                "campaign_id": eff_campaign_id,
                "listing_id": eff_listing_id,
            },
        )
        if eff_listing_id:
            await WorkflowEngine.record_lead_event(
                conn,
                lead_id=lead_id,
                event_type="VIEWED_LISTING",
                metadata={"listing_id": eff_listing_id, "campaign_id": eff_campaign_id, "source": "lead_creation"},
            )
        if eff_campaign_id:
            await WorkflowEngine.sync_lead_campaign_attribution(
                conn,
                lead_id=lead_id,
                campaign_id=eff_campaign_id,
                listing_id=eff_listing_id,
                conversion_stage="NEW",
            )

        # 6. Insert Unit Associations
        primary_unit = payload.unit_id or (payload.unit_ids[0] if payload.unit_ids else None)
        if payload.unit_ids:
            for idx, uid in enumerate(payload.unit_ids):
                is_prim = (uid == primary_unit) or (primary_unit is None and idx == 0)
                await conn.execute("""
                    INSERT INTO lead_units (lead_id, unit_id, is_primary)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (lead_id, unit_id) DO NOTHING
                """, lead_id, uid, is_prim)
        elif payload.unit_id:
            await conn.execute("""
                INSERT INTO lead_units (lead_id, unit_id, is_primary)
                VALUES ($1, $2, TRUE)
                ON CONFLICT (lead_id, unit_id) DO NOTHING
            """, lead_id, payload.unit_id)

        # 7. Workflow Engine: Task Spawning & Routing
        if assigned_user_id and not needs_broker_assignment:
            inq = (payload.inquiry_type or "").upper()
            if inq == "RENT":
                contact_tmpl = "TASK_RENT_LEAD_CONTACT_QUALIFY"
            elif inq in ("INVEST", "INVESTMENT"):
                contact_tmpl = "TASK_INVEST_LEAD_CONTACT_QUALIFY"
            else:
                contact_tmpl = "TASK_SALES_LEAD_CONTACT_QUALIFY"
            await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id=contact_tmpl,
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=assigned_user_id,
                priority=payload.priority or "NORMAL",
                custom_due_at=first_contact_due_at
            )

            # 8. Workflow Engine: Record Lead Creation Activity
            activity_notes = "تم استلام وتعيين الطلب بنجاح للوسيط. مهلة الاتصال بالعميل: 30 دقيقة."
            if duplicate_note:
                activity_notes += f"\n{duplicate_note}"

            await WorkflowEngine.record_activity_from_template(
                conn=conn,
                template_id="ACT_LEAD_CREATED",
                user_id=assigned_user_id,
                customer_id=customer_id,
                lead_id=lead_id,
                outcome="CREATED",
                notes=activity_notes
            )
        else:
            # Unassigned or routed to Branch/General Manager: spawn TASK_LEAD_ASSIGN (15m SLA)
            routing_manager_id = assigned_user_id or branch_manager_id
            assign_due_at = now_dt + timedelta(minutes=15)
            assign_task, _ = await WorkflowEngine.spawn_task_from_template(
                conn=conn,
                template_id="TASK_LEAD_ASSIGN",
                lead_id=lead_id,
                customer_id=customer_id,
                assigned_user_id=routing_manager_id,
                priority="HIGH",
                custom_due_at=assign_due_at
            )

            # 8. Workflow Engine: Record Lead Routing Activity
            activity_notes = "طلب جديد وارد بانتظار التعيين. تم توجيهه تلقائياً إلى مدير الفرع المعني لتعيين وسيط خلال 15 دقيقة."
            if duplicate_note:
                activity_notes += f"\n{duplicate_note}"

            await WorkflowEngine.record_activity_from_template(
                conn=conn,
                template_id="ACT_LEAD_ROUTED",
                user_id=routing_manager_id,
                customer_id=customer_id,
                lead_id=lead_id,
                task_id=assign_task["task_id"] if assign_task else None,
                outcome="ROUTED",
                notes=activity_notes
            )


    # 9. Return Created Lead with Duplication Indicators
    query = f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1"
    row = await conn.fetchrow(query, lead_id)
    units = await fetch_lead_units(conn, lead_id)
    lead_dict = dict(row)
    lead_dict["is_duplicate_customer"] = is_duplicate_customer
    lead_dict["duplicate_customer_note"] = duplicate_note

    return ResponseEnvelope(data=LeadOut(**lead_dict, units=units), meta=BaseMeta())

@router.patch("/{lead_id}", response_model=ResponseEnvelope[LeadOut])
async def update_lead(
    lead_id: str,
    payload: LeadUpdate,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):

    current_lead = await conn.fetchrow(
        "SELECT assigned_user_id, status, campaign_id, listing_id, preferred_property_type_id, bedrooms_min, area_min_sqm, building_id, floor_no, total_floors, project_id, bathrooms_min, parking_spaces, orientation FROM leads WHERE lead_id = $1",
        lead_id
    )
    if not current_lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    old_assigned_user_id = current_lead["assigned_user_id"]
    old_campaign_id = current_lead["campaign_id"]
    old_status = current_lead["status"]

    updates = []
    params = []
    p_idx = 1

    fields_set = payload.model_fields_set

    if "customer_id" in fields_set:
        updates.append(f"customer_id = ${p_idx}")
        params.append(payload.customer_id)
        p_idx += 1

    if "lead_source_id" in fields_set:
        updates.append(f"lead_source_id = ${p_idx}")
        params.append(payload.lead_source_id)
        p_idx += 1

    new_campaign_val = old_campaign_id
    new_listing_val = current_lead["listing_id"]
    if "listing_id" in fields_set:
        new_listing_val = (payload.listing_id or "").strip() or None
        if new_listing_val:
            if not await conn.fetchval("SELECT 1 FROM listings WHERE listing_id = $1", new_listing_val):
                raise HTTPException(status_code=404, detail=f"Listing {new_listing_val} not found.")
        updates.append(f"listing_id = ${p_idx}")
        params.append(new_listing_val)
        p_idx += 1

    if "campaign_id" in fields_set:
        new_campaign_val = (payload.campaign_id or "").strip() or None
        if new_campaign_val:
            if not await conn.fetchval("SELECT 1 FROM campaigns WHERE campaign_id = $1", new_campaign_val):
                raise HTTPException(status_code=404, detail=f"Campaign {new_campaign_val} not found.")
        updates.append(f"campaign_id = ${p_idx}")
        params.append(new_campaign_val)
        p_idx += 1

    if payload.status is not None:
        st_upper = payload.status.upper()
        updates.append(f"status = ${p_idx}")
        params.append(st_upper)
        p_idx += 1
        if st_upper == 'CONTACTED' and payload.first_contact_at is None:
            updates.append("first_contact_at = COALESCE(first_contact_at, now())")

    if payload.priority is not None:
        updates.append(f"priority = ${p_idx}")
        params.append(payload.priority.upper())
        p_idx += 1

    if payload.inquiry_type is not None:
        updates.append(f"inquiry_type = ${p_idx}")
        params.append(payload.inquiry_type.upper())
        p_idx += 1

    if "assigned_user_id" in fields_set:
        updates.append(f"assigned_user_id = ${p_idx}")
        params.append(payload.assigned_user_id)
        p_idx += 1

    if "budget_min" in fields_set:
        updates.append(f"budget_min = ${p_idx}")
        params.append(payload.budget_min)
        p_idx += 1

    if "budget_max" in fields_set:
        updates.append(f"budget_max = ${p_idx}")
        params.append(payload.budget_max)
        p_idx += 1

    if "preferred_city_id" in fields_set:
        updates.append(f"preferred_city_id = ${p_idx}")
        params.append(payload.preferred_city_id)
        p_idx += 1

    if "preferred_property_type_id" in fields_set:
        updates.append(f"preferred_property_type_id = ${p_idx}")
        params.append(payload.preferred_property_type_id)
        p_idx += 1

    # Check if effective preferred property type is Land
    eff_prop_type_id = payload.preferred_property_type_id if "preferred_property_type_id" in fields_set else current_lead["preferred_property_type_id"]
    is_land_type = False
    if eff_prop_type_id:
        pt_row = await conn.fetchrow(
            "SELECT code, category, name_en, name_ar FROM property_types WHERE property_type_id = $1",
            eff_prop_type_id
        )
        if pt_row:
            pt_text = f"{pt_row['code'] or ''} {pt_row['category'] or ''} {pt_row['name_en'] or ''} {pt_row['name_ar'] or ''}".upper()
            if "LAND" in pt_text or "أرض" in (pt_row["name_ar"] or ""):
                is_land_type = True

    if "bedrooms_min" in fields_set:
        target_beds = None if is_land_type else payload.bedrooms_min
        updates.append(f"bedrooms_min = ${p_idx}")
        params.append(target_beds)
        p_idx += 1
    elif is_land_type and current_lead["bedrooms_min"] is not None:
        updates.append("bedrooms_min = NULL")

    if is_land_type:
        updates.append("bathrooms_min = NULL")
        updates.append("floor_no = NULL")
        updates.append("total_floors = NULL")
        updates.append("building_id = NULL")
    else:
        eff_bld_id = payload.building_id if "building_id" in fields_set else current_lead["building_id"]
        eff_f_no = payload.floor_no if "floor_no" in fields_set else current_lead["floor_no"]
        eff_tot_f = payload.total_floors if "total_floors" in fields_set else current_lead["total_floors"]
        if eff_bld_id and eff_f_no is not None:
            bld = await conn.fetchrow("SELECT building_id, floors_count FROM buildings WHERE building_id = $1", eff_bld_id)
            if bld and bld["floors_count"] is not None:
                is_villa = any(k in pt_text for k in ["VILLA", "DUPLEX", "PENTHOUSE", "TOWNHOUSE"]) or any(k in ((pt_row and pt_row['name_ar']) or "") for k in ["فيلا", "دوبلكس", "بنتهاوس"]) if eff_prop_type_id else False
                if is_villa:
                    span_end = eff_f_no + (eff_tot_f or 1) - 1
                    if span_end > bld["floors_count"]:
                        raise HTTPException(
                            status_code=400,
                            detail=f"طوابق الفيلا/الدوبلكس في العمارة (تبدأ من الطابق {eff_f_no} لتمتد {eff_tot_f or 1} طوابق حتى {span_end}) تتجاوز إجمالي عدد طوابق المبنى ({bld['floors_count']})."
                        )
                else:
                    if eff_f_no > bld["floors_count"]:
                        raise HTTPException(
                            status_code=400,
                            detail=f"رقم الطابق المطلوب للشقة ({eff_f_no}) يتجاوز إجمالي عدد طوابق المبنى ({bld['floors_count']})."
                        )

        if "bathrooms_min" in fields_set:
            updates.append(f"bathrooms_min = ${p_idx}")
            params.append(payload.bathrooms_min)
            p_idx += 1

        if "building_id" in fields_set:
            updates.append(f"building_id = ${p_idx}")
            params.append(payload.building_id)
            p_idx += 1

        if "floor_no" in fields_set:
            updates.append(f"floor_no = ${p_idx}")
            params.append(payload.floor_no)
            p_idx += 1

        if "total_floors" in fields_set:
            updates.append(f"total_floors = ${p_idx}")
            params.append(payload.total_floors)
            p_idx += 1

    if "parking_spaces" in fields_set:
        updates.append(f"parking_spaces = ${p_idx}")
        params.append(payload.parking_spaces)
        p_idx += 1

    if "orientation" in fields_set:
        updates.append(f"orientation = ${p_idx}")
        params.append(payload.orientation)
        p_idx += 1

    if "project_id" in fields_set:
        updates.append(f"project_id = ${p_idx}")
        params.append(payload.project_id)
        p_idx += 1

    if "annual_operating_expenses" in fields_set:
        updates.append(f"annual_operating_expenses = ${p_idx}")
        params.append(payload.annual_operating_expenses)
        p_idx += 1

    if "annual_vacancy_rate" in fields_set:
        updates.append(f"annual_vacancy_rate = ${p_idx}")
        params.append(payload.annual_vacancy_rate)
        p_idx += 1

    if "investment_notes" in fields_set:
        updates.append(f"investment_notes = ${p_idx}")
        params.append(payload.investment_notes)
        p_idx += 1

    if "area_min_sqm" in fields_set:
        updates.append(f"area_min_sqm = ${p_idx}")
        params.append(payload.area_min_sqm)
        p_idx += 1

    if payload.unit_ids is not None:
        await conn.execute("DELETE FROM lead_units WHERE lead_id = $1", lead_id)
        primary_unit = payload.unit_id or (payload.unit_ids[0] if payload.unit_ids else None)
        for idx, uid in enumerate(payload.unit_ids):
            is_prim = (uid == primary_unit) or (primary_unit is None and idx == 0)
            await conn.execute("""
                INSERT INTO lead_units (lead_id, unit_id, is_primary)
                VALUES ($1, $2, $3)
                ON CONFLICT (lead_id, unit_id) DO UPDATE SET is_primary = $3
            """, lead_id, uid, is_prim)
        updates.append(f"unit_id = ${p_idx}")
        params.append(primary_unit)
        p_idx += 1
    elif payload.unit_id is not None:
        if payload.unit_id == "" or payload.unit_id.lower() == "null":
            await conn.execute("DELETE FROM lead_units WHERE lead_id = $1", lead_id)
            updates.append("unit_id = NULL")
        else:
            await conn.execute("""
                INSERT INTO lead_units (lead_id, unit_id, is_primary)
                VALUES ($1, $2, TRUE)
                ON CONFLICT (lead_id, unit_id) DO UPDATE SET is_primary = TRUE
            """, lead_id, payload.unit_id)
            updates.append(f"unit_id = ${p_idx}")
            params.append(payload.unit_id)
            p_idx += 1

    if payload.first_contact_at is not None:
        updates.append(f"first_contact_at = ${p_idx}")
        params.append(payload.first_contact_at)
        p_idx += 1

    if updates:
        updates.append("updated_at = now()")
        params.append(lead_id)
        update_query = f"UPDATE leads SET {', '.join(updates)} WHERE lead_id = ${p_idx}"
        await conn.execute(update_query, *params)

        # Sync priority to all active tasks associated with this lead and its opportunities
        if payload.priority is not None:
            new_pri = payload.priority.upper()
            await conn.execute("""
                UPDATE tasks
                SET priority = $1
                WHERE (lead_id = $2 OR opportunity_id IN (SELECT opportunity_id FROM opportunities WHERE lead_id = $2))
                  AND status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
            """, new_pri, lead_id)


        # Trigger workflow lead assignment handler ONLY IF assigned_user_id actually changed
        if payload.assigned_user_id and payload.assigned_user_id != old_assigned_user_id:
            await WorkflowEngine.on_lead_assigned(
                conn=conn,
                lead_id=lead_id,
                assigned_user_id=payload.assigned_user_id,
                assigner_user_id=x_user_id
            )


        # Trigger campaign attribution sync if campaign_id changed
        if "campaign_id" in fields_set:
            if new_campaign_val:
                await WorkflowEngine.sync_lead_campaign_attribution(
                    conn,
                    lead_id=lead_id,
                    campaign_id=new_campaign_val,
                    listing_id=new_listing_val,
                    conversion_stage=(payload.status.upper() if payload.status else old_status),
                )
            elif old_campaign_id:
                await conn.execute(
                    "DELETE FROM campaign_leads WHERE lead_id = $1 AND campaign_id = $2",
                    lead_id, old_campaign_id,
                )

        # Sync with Sales Pipeline opportunities if status changed
        if payload.status is not None:
            st = payload.status.upper()
            if st in ("QUALIFIED", "CONVERTED"):
                await WorkflowEngine.on_lead_qualified(
                    conn=conn,
                    lead_id=lead_id,
                    user_id=x_user_id,
                    budget_min=payload.budget_min,
                    budget_max=payload.budget_max,
                    preferred_property_type_id=payload.preferred_property_type_id,
                    preferred_city_id=payload.preferred_city_id,
                    inquiry_type=payload.inquiry_type,
                    priority=payload.priority,
                    bedrooms_min=payload.bedrooms_min,
                    area_min_sqm=payload.area_min_sqm,
                    project_id=payload.project_id,
                    building_id=payload.building_id,
                    floor_no=payload.floor_no,
                    total_floors=payload.total_floors,
                    bathrooms_min=payload.bathrooms_min,
                    parking_spaces=payload.parking_spaces,
                    orientation=payload.orientation
                )
            elif st in ("LOST", "DISQUALIFIED"):
                await conn.execute("UPDATE opportunities SET stage = 'LOST', updated_at = now() WHERE lead_id = $1 AND stage NOT IN ('WON', 'LOST')", lead_id)
                if st != old_status:
                    await WorkflowEngine.sync_lead_stage_to_marketing(
                        conn, lead_id=lead_id, new_stage=st, event_type="STATUS_CHANGED",
                        metadata={"from_status": old_status, "to_status": st},
                    )
            elif st != old_status:
                await WorkflowEngine.sync_lead_stage_to_marketing(
                    conn, lead_id=lead_id, new_stage=st,
                    event_type="CONTACTED" if st == "CONTACTED" else "STATUS_CHANGED",
                    metadata={"from_status": old_status, "to_status": st},
                )

    query = f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1"
    row = await conn.fetchrow(query, lead_id)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    units = await fetch_lead_units(conn, lead_id)
    return ResponseEnvelope(data=LeadOut(**dict(row), units=units), meta=BaseMeta())

@router.post("/{lead_id}/contact", response_model=ResponseEnvelope[LeadOut])
async def mark_lead_contacted(
    lead_id: str,
    payload: Optional[LeadContactIn] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    outcome = (payload.outcome if payload and payload.outcome else "CONNECTED").upper()
    notes = payload.notes if payload else None

    async with conn.transaction():
        lead_row = await conn.fetchrow("SELECT lead_id, customer_id, assigned_user_id, status FROM leads WHERE lead_id = $1", lead_id)
        if not lead_row:
            raise HTTPException(status_code=404, detail="Lead not found")

        user_id = x_user_id or lead_row["assigned_user_id"] or "user-51"

        # Look for open first contact or followup task
        open_task = await conn.fetchrow(
            """
            SELECT task_id FROM tasks 
            WHERE lead_id = $1 AND template_id IN ('TASK_LEAD_FIRST_CONTACT', 'TASK_RENT_LEAD_FIRST_CONTACT', 'TASK_INVEST_LEAD_FIRST_CONTACT', 'TASK_SALES_LEAD_CONTACT_QUALIFY', 'TASK_RENT_LEAD_CONTACT_QUALIFY', 'TASK_INVEST_LEAD_CONTACT_QUALIFY', 'TASK_LEAD_FOLLOWUP', 'TASK_LEAD_FOLLOWUP_QUALIFY', 'TASK_INVEST_FOLLOWUP_QUALIFY')
              AND status IN ('PENDING', 'OPEN', 'IN_PROGRESS')
            LIMIT 1
            """,
            lead_id
        )

        if open_task:
            await WorkflowEngine.complete_task_with_outcome(
                conn=conn,
                task_id=open_task["task_id"],
                user_id=user_id,
                outcome=outcome,
                notes=notes or "تم تسجيل محاولة التواصل مع العميل."
            )
            if outcome in ("CONNECTED", "CONTACTED", "CONTACTED_QUALIFIED"):
                await WorkflowEngine.sync_lead_stage_to_marketing(
                    conn, lead_id=lead_id, new_stage="CONTACTED", event_type="CONTACTED",
                    metadata={"outcome": outcome, "task_id": open_task["task_id"], "notes": notes},
                )
            elif outcome in ("DISQUALIFIED", "NOT_INTERESTED"):
                await WorkflowEngine.sync_lead_stage_to_marketing(
                    conn, lead_id=lead_id, new_stage="DISQUALIFIED", event_type="STATUS_CHANGED",
                    metadata={"to_status": "DISQUALIFIED", "task_id": open_task["task_id"], "notes": notes},
                )
        else:
            now_dt = datetime.now(timezone.utc)
            if outcome == "CONNECTED":
                await conn.execute("""
                    UPDATE leads 
                    SET status = 'CONTACTED',
                        first_contact_at = COALESCE(first_contact_at, now()),
                        updated_at = now()
                    WHERE lead_id = $1
                """, lead_id)

                await WorkflowEngine.record_activity_from_template(
                    conn=conn,
                    template_id="ACT_LEAD_FIRST_CONTACT",
                    user_id=user_id,
                    customer_id=lead_row["customer_id"],
                    lead_id=lead_id,
                    outcome="CONNECTED",
                    notes=notes or "تم التواصل مع العميل وتحديث الحالة إلى متصل (CONTACTED)."
                )

                await WorkflowEngine.spawn_task_from_template(
                    conn=conn,
                    template_id="TASK_LEAD_QUALIFY",
                    lead_id=lead_id,
                    customer_id=lead_row["customer_id"],
                    assigned_user_id=lead_row["assigned_user_id"] or user_id,
                    priority="HIGH"
                )
                await WorkflowEngine.sync_lead_stage_to_marketing(
                    conn, lead_id=lead_id, new_stage="CONTACTED", event_type="CONTACTED",
                    metadata={"outcome": outcome, "notes": notes},
                )
            elif outcome in ("NO_ANSWER", "BUSY", "UNREACHABLE"):
                await WorkflowEngine.record_activity_from_template(
                    conn=conn,
                    template_id="ACT_LEAD_FOLLOWUP",
                    user_id=user_id,
                    customer_id=lead_row["customer_id"],
                    lead_id=lead_id,
                    outcome=outcome,
                    notes=notes or "محاولة اتصال لم يتم الرد عليها.",
                    completed_at=now_dt
                )
                followup_due = now_dt + timedelta(hours=3)
                await WorkflowEngine.spawn_task_from_template(
                    conn=conn,
                    template_id="TASK_LEAD_FOLLOWUP",
                    lead_id=lead_id,
                    customer_id=lead_row["customer_id"],
                    assigned_user_id=lead_row["assigned_user_id"] or user_id,
                    custom_due_at=followup_due,
                    priority="NORMAL"
                )
            elif outcome in ("DISQUALIFIED", "NOT_INTERESTED"):
                await conn.execute("""
                    UPDATE leads 
                    SET status = 'DISQUALIFIED',
                        updated_at = now()
                    WHERE lead_id = $1
                """, lead_id)
                await WorkflowEngine.record_activity_from_template(
                    conn=conn,
                    template_id="ACT_LEAD_FIRST_CONTACT",
                    user_id=user_id,
                    customer_id=lead_row["customer_id"],
                    lead_id=lead_id,
                    outcome="DISQUALIFIED",
                    notes=notes or "العميل غير مهتم بالعرض.",
                    completed_at=now_dt
                )
                await WorkflowEngine.sync_lead_stage_to_marketing(
                    conn, lead_id=lead_id, new_stage="DISQUALIFIED", event_type="STATUS_CHANGED",
                    metadata={"to_status": "DISQUALIFIED", "notes": notes},
                )

    query = f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1"
    row = await conn.fetchrow(query, lead_id)
    units = await fetch_lead_units(conn, lead_id)
    return ResponseEnvelope(data=LeadOut(**dict(row), units=units), meta=BaseMeta())

@router.post("/{lead_id}/qualify", response_model=ResponseEnvelope[LeadOut])
async def qualify_lead(
    lead_id: str,
    payload: Optional[LeadQualifyIn] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    async with conn.transaction():
        await WorkflowEngine.on_lead_qualified(
            conn=conn,
            lead_id=lead_id,
            user_id=x_user_id,
            budget_min=payload.budget_min if payload else None,
            budget_max=payload.budget_max if payload else None,
            preferred_property_type_id=payload.preferred_property_type_id if payload else None,
            preferred_city_id=payload.preferred_city_id if payload else None,
            inquiry_type=payload.inquiry_type if payload else None,
            priority=payload.priority if payload else None,
            bedrooms_min=payload.bedrooms_min if payload else None,
            area_min_sqm=payload.area_min_sqm if payload else None,
            project_id=payload.project_id if payload else None,
            building_id=payload.building_id if payload else None,
            floor_no=payload.floor_no if payload else None,
            total_floors=payload.total_floors if payload else None,
            bathrooms_min=payload.bathrooms_min if payload else None,
            parking_spaces=payload.parking_spaces if payload else None,
            orientation=payload.orientation if payload else None,
            notes=payload.notes if payload else None
        )

    query = f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1"
    row = await conn.fetchrow(query, lead_id)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    units = await fetch_lead_units(conn, lead_id)
    return ResponseEnvelope(data=LeadOut(**dict(row), units=units), meta=BaseMeta())


@router.get("/{lead_id}/notes", response_model=CollectionEnvelope[LeadNoteOut])
async def list_lead_notes(lead_id: str, conn: asyncpg.Connection = Depends(get_db)):
    query = """
        SELECT 
            ln.note_id,
            ln.lead_id,
            ln.user_id AS created_by_user_id,
            u.full_name AS created_by_user_name,
            ln.note_text AS note,
            ln.created_at
        FROM lead_notes ln
        LEFT JOIN users u ON ln.user_id = u.user_id
        WHERE ln.lead_id = $1
        ORDER BY ln.created_at DESC
    """
    rows = await conn.fetch(query, lead_id)
    data = [LeadNoteOut(**dict(row)) for row in rows]
    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=1, page_size=len(data), total=len(data))
    )

@router.post("/{lead_id}/notes", response_model=ResponseEnvelope[LeadNoteOut], status_code=status.HTTP_201_CREATED)
async def add_lead_note(
    lead_id: str,
    payload: LeadNoteCreate,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    exists = await conn.fetchval("SELECT 1 FROM leads WHERE lead_id = $1", lead_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Lead not found")

    cand = x_user_id or current_actor_id.get()
    user_id = None
    if cand and cand != "GUEST":
        user_id = await conn.fetchval("SELECT user_id FROM users WHERE user_id = $1", cand)
    if not user_id:
        user_id = await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at ASC LIMIT 1")

    note_id = await conn.fetchval(
        """
        INSERT INTO lead_notes (lead_id, user_id, note_text, created_at)
        VALUES ($1, $2, $3, now())
        RETURNING note_id
        """,
        lead_id, user_id, payload.note
    )
    await AuditService.record(conn, "LEAD_NOTE", note_id, "CREATE", user_id=user_id, new_val={"lead_id": lead_id, "note": payload.note})
    query = """
        SELECT 
            ln.note_id,
            ln.lead_id,
            ln.user_id AS created_by_user_id,
            u.full_name AS created_by_user_name,
            ln.note_text AS note,
            ln.created_at
        FROM lead_notes ln
        LEFT JOIN users u ON ln.user_id = u.user_id
        WHERE ln.note_id = $1
    """
    row = await conn.fetchrow(query, note_id)
    return ResponseEnvelope(data=LeadNoteOut(**dict(row)), meta=BaseMeta())


@router.post("/{lead_id}/assign", response_model=ResponseEnvelope[LeadOut])
async def assign_lead_endpoint(
    lead_id: str,
    payload: LeadAssignIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cur = await conn.fetchrow("SELECT lead_id, customer_id, status, assigned_user_id, branch_id, first_contact_due_at FROM leads WHERE lead_id = $1", lead_id)
    if not cur:
        raise HTTPException(status_code=404, detail="Lead not found")
    agent = await conn.fetchrow("SELECT user_id, branch_id FROM users WHERE user_id = $1 AND status = 'ACTIVE'", payload.assigned_user_id)
    if not agent:
        raise HTTPException(status_code=400, detail="Target assigned user not found or inactive.")

    eff_branch = payload.branch_id or agent["branch_id"] or cur["branch_id"]
    due_at = cur["first_contact_due_at"] or (datetime.now(timezone.utc) + timedelta(minutes=30))
    async with conn.transaction():
        await conn.execute(
            """
            UPDATE leads
            SET assigned_user_id = $1,
                branch_id = COALESCE($2, branch_id),
                first_contact_due_at = $3,
                updated_at = now()
            WHERE lead_id = $4
            """,
            payload.assigned_user_id, eff_branch, due_at, lead_id,
        )
        await AuditService.record(
            conn, "LEAD", lead_id, "ASSIGN", user_id=x_user_id,
            old_val={"assigned_user_id": cur["assigned_user_id"]},
            new_val={"assigned_user_id": payload.assigned_user_id, "branch_id": eff_branch, "notes": payload.notes},
        )
    row = await conn.fetchrow(f"{LEAD_SELECT_QUERY} WHERE l.lead_id = $1", lead_id)
    units = await fetch_lead_units(conn, lead_id)
    return ResponseEnvelope(data=LeadOut(**dict(row), units=units), meta=BaseMeta())


async def _run_lead_deduplicate_check(
    conn: asyncpg.Connection,
    mobile: Optional[str],
    email: Optional[str],
    national_id: Optional[str],
    exclude_lead_id: Optional[str] = None,
) -> Dict[str, Any]:
    raw_digits = re.sub(r"\D", "", mobile or "")
    tail_9 = raw_digits[-9:] if len(raw_digits) >= 9 else None
    clean_email = email.strip().lower() if (email and email.strip()) else None
    clean_nid = re.sub(r"[\s\-_]", "", national_id.strip()) if (national_id and national_id.strip()) else None
    nid_hash = hashlib.sha256(clean_nid.encode()).hexdigest() if clean_nid else None

    conds = []
    params: List[Any] = []
    if tail_9:
        params.append(tail_9)
        conds.append(f"RIGHT(REGEXP_REPLACE(COALESCE(c.mobile, ''), '[^0-9]', '', 'g'), 9) = ${len(params)}")
    if clean_email:
        params.append(clean_email)
        conds.append(f"LOWER(TRIM(COALESCE(c.email, ''))) = ${len(params)}")
    if nid_hash and clean_nid:
        params.extend([clean_nid, nid_hash])
        conds.append(f"(c.national_id_hash = ${len(params)-1} OR c.national_id_hash = ${len(params)})")

    if not conds:
        return {"is_duplicate": False, "matched_customers": [], "matched_leads": []}

    cust_rows = await conn.fetch(
        f"""
        SELECT c.customer_id, c.customer_type, c.first_name, c.last_name, c.company_name, c.mobile, c.email, c.status
        FROM customers c
        WHERE {' OR '.join(conds)}
        ORDER BY c.created_at ASC
        LIMIT 20
        """,
        *params,
    )
    cust_ids = [r["customer_id"] for r in cust_rows]
    lead_rows = []
    if cust_ids:
        if exclude_lead_id:
            lead_rows = await conn.fetch(
                "SELECT lead_id, customer_id, status, inquiry_type, assigned_user_id, created_at FROM leads WHERE customer_id = ANY($1::varchar[]) AND lead_id != $2 ORDER BY created_at DESC LIMIT 20",
                cust_ids, exclude_lead_id
            )
        else:
            lead_rows = await conn.fetch(
                "SELECT lead_id, customer_id, status, inquiry_type, assigned_user_id, created_at FROM leads WHERE customer_id = ANY($1::varchar[]) ORDER BY created_at DESC LIMIT 20",
                cust_ids
            )
    return {
        "is_duplicate": len(cust_rows) > 0 or len(lead_rows) > 0,
        "matched_customers": [dict(r) for r in cust_rows],
        "matched_leads": [dict(r) for r in lead_rows],
    }


@router.post("/deduplicate/check", response_model=ResponseEnvelope[Dict[str, Any]])
async def check_new_lead_deduplicate(payload: LeadDeduplicateCheckIn, conn: asyncpg.Connection = Depends(get_db)):
    data = await _run_lead_deduplicate_check(conn, payload.mobile, payload.email, payload.national_id)
    return ResponseEnvelope(data=data, meta=BaseMeta())


@router.post("/{lead_id}/deduplicate/check", response_model=ResponseEnvelope[Dict[str, Any]])
async def check_existing_lead_deduplicate(
    lead_id: str,
    payload: Optional[LeadDeduplicateCheckIn] = None,
    conn: asyncpg.Connection = Depends(get_db),
):
    l_row = await conn.fetchrow(
        """
        SELECT l.lead_id, c.mobile, c.email, c.national_id_hash
        FROM leads l JOIN customers c ON l.customer_id = c.customer_id
        WHERE l.lead_id = $1
        """,
        lead_id,
    )
    if not l_row:
        raise HTTPException(status_code=404, detail="Lead not found")
    mob = (payload.mobile if payload and payload.mobile else None) or l_row["mobile"]
    em = (payload.email if payload and payload.email else None) or l_row["email"]
    nid = payload.national_id if payload and payload.national_id else None
    data = await _run_lead_deduplicate_check(conn, mob, em, nid, exclude_lead_id=lead_id)
    return ResponseEnvelope(data=data, meta=BaseMeta())


@router.get("/{lead_id}/inventory", response_model=ResponseEnvelope[dict])
async def get_lead_inventory(
    lead_id: str,
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Get a complete traceability inventory of everything created or linked in the system for this lead:
    Tasks, Activities, Communications, Viewings, Documents, Shortlisted Units, Notes, Events, Opportunities, Invoices.
    """
    lead = await conn.fetchrow(
        """
        SELECT l.lead_id, l.status, l.customer_id,
               COALESCE(CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END, 'Unknown Customer') AS customer_name,
               c.mobile AS customer_mobile
        FROM leads l
        LEFT JOIN customers c ON l.customer_id = c.customer_id
        WHERE l.lead_id = $1
        """,
        lead_id
    )
    if not lead:
        raise HTTPException(status_code=404, detail="الطلب غير موجود (Lead not found)")

    def _serialize(row):
        d = dict(row)
        for k, v in d.items():
            if hasattr(v, "isoformat"):
                d[k] = v.isoformat()
            elif hasattr(v, "__float__") and not isinstance(v, (int, float)):
                d[k] = float(v)
        return d

    tasks = await conn.fetch(
        "SELECT task_id, title, status, priority, due_at, created_at FROM tasks WHERE lead_id = $1 ORDER BY created_at DESC",
        lead_id
    )
    activities = await conn.fetch(
        "SELECT activity_id, activity_type_id, subject, status, scheduled_at, completed_at, created_at FROM activities WHERE lead_id = $1 ORDER BY created_at DESC",
        lead_id
    )
    comms = await conn.fetch(
        "SELECT communication_id, channel, direction, delivery_status, created_at FROM communications WHERE lead_id = $1 ORDER BY created_at DESC",
        lead_id
    )
    viewings = await conn.fetch(
        "SELECT viewing_id, unit_id, status, scheduled_start FROM viewings WHERE lead_id = $1 ORDER BY scheduled_start DESC",
        lead_id
    )
    docs = await conn.fetch(
        "SELECT document_id, file_name, document_type_id, status, created_at FROM documents WHERE lead_id = $1 ORDER BY created_at DESC",
        lead_id
    )
    units = await conn.fetch(
        """
        SELECT lu.unit_id, lu.is_primary, u.unit_number, CAST(u.asking_price AS FLOAT) AS asking_price
        FROM lead_units lu
        LEFT JOIN units u ON lu.unit_id = u.unit_id
        WHERE lu.lead_id = $1
        """,
        lead_id
    )
    opps = await conn.fetch(
        "SELECT opportunity_id, stage, CAST(expected_value AS FLOAT) AS expected_value FROM opportunities WHERE lead_id = $1",
        lead_id
    )
    invoices = await conn.fetch(
        "SELECT invoice_id, invoice_number, CAST(total_amount AS FLOAT) AS total_amount, status FROM invoices WHERE lead_id = $1",
        lead_id
    )
    events_count = await conn.fetchval("SELECT count(*) FROM lead_events WHERE lead_id = $1", lead_id) or 0
    notes_count = await conn.fetchval("SELECT count(*) FROM lead_notes WHERE lead_id = $1", lead_id) or 0

    return ResponseEnvelope(
        data={
            "lead_id": lead_id,
            "status": lead["status"],
            "customer": {
                "customer_id": lead["customer_id"],
                "name": lead["customer_name"],
                "mobile": lead["customer_mobile"]
            },
            "summary_counts": {
                "tasks_count": len(tasks),
                "activities_count": len(activities),
                "communications_count": len(comms),
                "viewings_count": len(viewings),
                "documents_count": len(docs),
                "shortlisted_units_count": len(units),
                "journey_events_count": events_count,
                "notes_count": notes_count,
                "opportunities_count": len(opps),
                "invoices_count": len(invoices)
            },
            "tasks": [_serialize(t) for t in tasks],
            "activities": [_serialize(a) for a in activities],
            "communications": [_serialize(c) for c in comms],
            "viewings": [_serialize(v) for v in viewings],
            "documents": [_serialize(d) for d in docs],
            "shortlisted_units": [_serialize(u) for u in units],
            "opportunities": [_serialize(o) for o in opps],
            "invoices": [_serialize(i) for i in invoices],
            "can_delete": len(opps) == 0 and len(invoices) == 0
        },
        message="تم استخراج حصر شامل لكافة السجلات المرتبطة بالطلب بنجاح"
    )


@router.delete("/{lead_id}", response_model=ResponseEnvelope[dict])
async def delete_lead(
    lead_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    """
    Delete a lead and its dependent records (activities, tasks, lead_events, communications, lead_units, lead_notes, viewings, documents).
    Permissions:
    - GENERAL_MANAGER, SYS_ADMIN, ADMIN: can delete any lead.
    - BRANCH_MANAGER, SALES_MANAGER: can delete leads belonging to their branch.
    - Other roles: 403 Forbidden.
    """
    lead = await conn.fetchrow(
        "SELECT lead_id, branch_id, status FROM leads WHERE lead_id = $1",
        lead_id
    )
    if not lead:
        raise HTTPException(status_code=404, detail="الطلب غير موجود (Lead not found)")

    target_user_id = x_user_id
    if not target_user_id:
        target_user = await conn.fetchrow("SELECT user_id FROM users WHERE user_id = 'user-51' AND status = 'ACTIVE' LIMIT 1")
        if not target_user:
            target_user = await conn.fetchrow("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at LIMIT 1")
        target_user_id = target_user["user_id"] if target_user else None

    if not target_user_id:
        raise HTTPException(status_code=401, detail="المستخدم غير معرّف")

    user_row = await conn.fetchrow(
        """
        SELECT u.user_id, u.branch_id,
               COALESCE(array_agg(r.role_code) FILTER (WHERE r.role_code IS NOT NULL), ARRAY[]::varchar[]) AS roles
        FROM users u
        LEFT JOIN user_roles ur ON u.user_id = ur.user_id
        LEFT JOIN roles r ON ur.role_id = r.role_id
        WHERE u.user_id = $1
        GROUP BY u.user_id, u.branch_id
        """,
        target_user_id
    )
    if not user_row:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")

    roles = set(r.upper() for r in user_row["roles"])
    is_gm_or_admin = bool(roles & {"GENERAL_MANAGER", "SYS_ADMIN", "ADMIN"})
    is_branch_mgr = bool(roles & {"BRANCH_MANAGER", "SALES_MANAGER"})

    if not is_gm_or_admin and not is_branch_mgr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="عملية حذف الطلبات محصورة بمدراء الفروع والمدير العام فقط."
        )

    if is_branch_mgr and not is_gm_or_admin:
        if lead["branch_id"] and user_row["branch_id"] and lead["branch_id"] != user_row["branch_id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="لا تملك صلاحية حذف هذا الطلب، الحذف متاح فقط لطلبات فرعك."
            )

    opp_count = await conn.fetchval("SELECT count(*) FROM opportunities WHERE lead_id = $1", lead_id) or 0
    inv_count = await conn.fetchval("SELECT count(*) FROM invoices WHERE lead_id = $1", lead_id) or 0
    if opp_count > 0 or inv_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="لا يمكن حذف الطلب لوجود صفقات بيعية أو فواتير مالية مرتبطة به. يرجى إلغاء أو معالجة السجلات المرتبطة أولاً."
        )

    # Tally records to be deleted for audit feedback
    tasks_count = await conn.fetchval("SELECT count(*) FROM tasks WHERE lead_id = $1", lead_id) or 0
    activities_count = await conn.fetchval("SELECT count(*) FROM activities WHERE lead_id = $1", lead_id) or 0
    comms_count = await conn.fetchval("SELECT count(*) FROM communications WHERE lead_id = $1", lead_id) or 0
    viewings_count = await conn.fetchval("SELECT count(*) FROM viewings WHERE lead_id = $1", lead_id) or 0
    docs_count = await conn.fetchval("SELECT count(*) FROM documents WHERE lead_id = $1", lead_id) or 0
    notes_count = await conn.fetchval("SELECT count(*) FROM lead_notes WHERE lead_id = $1", lead_id) or 0
    events_count = await conn.fetchval("SELECT count(*) FROM lead_events WHERE lead_id = $1", lead_id) or 0
    units_count = await conn.fetchval("SELECT count(*) FROM lead_units WHERE lead_id = $1", lead_id) or 0

    async with conn.transaction():
        await conn.execute("DELETE FROM lead_events WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM lead_notes WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM lead_units WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM campaign_leads WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM communications WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM activities WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM tasks WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM viewings WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM documents WHERE lead_id = $1", lead_id)
        await conn.execute("DELETE FROM leads WHERE lead_id = $1", lead_id)

    return ResponseEnvelope(
        data={
            "deleted": True,
            "lead_id": lead_id,
            "purged": {
                "tasks": tasks_count,
                "activities": activities_count,
                "communications": comms_count,
                "viewings": viewings_count,
                "documents": docs_count,
                "notes": notes_count,
                "events": events_count,
                "units": units_count
            }
        },
        message="تم حذف الطلب وكافة متعلقاته بنجاح"
    )

