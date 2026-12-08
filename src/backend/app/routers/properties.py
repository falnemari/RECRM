import hashlib
import os
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from fastapi import APIRouter, Depends, Query, HTTPException, status, Header, Request
import asyncpg
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, BaseMeta, current_actor_id, parse_multipart_form_body
from app.routers.auth import check_user_scope_override
from app.services.audit_service import AuditService
from app.schemas.properties import (
    ProjectOut, UnitOut, UnitStatusUpdate, UnitCreateIn, UnitUpdateIn,
    BuildingOut, ProjectCreateIn, BuildingCreateIn, ProjectUpdateIn, BuildingUpdateIn,
    UnitStatusHistoryOut, PropertyMediaOut,
)

router = APIRouter(tags=["Properties & Inventory"])

UNIT_SELECT_QUERY = """
    SELECT 
        u.unit_id,
        u.building_id,
        b.building_code,
        b.name AS building_name,
        COALESCE(u.project_id, b.project_id) AS project_id,
        COALESCE(p_direct.name_ar, p_bld.name_ar) AS project_name_ar,
        COALESCE(p_direct.name_en, p_bld.name_en) AS project_name_en,
        COALESCE(p_direct.city_id, p_bld.city_id) AS city_id,
        c.name_ar AS city_name_ar,
        c.name_en AS city_name_en,
        COALESCE(c.name_ar, c.name_en) AS city_name,
        u.unit_number,
        u.floor_no,
        u.total_floors,
        b.floors_count AS building_floors_count,
        CAST(u.area_sqm AS FLOAT) AS area_sqm,
        u.bedrooms,
        u.bathrooms,
        u.parking_spaces,
        u.orientation,
        u.property_type_id,
        pt.name_en AS property_type_name,
        pt.name_en AS property_type_name_en,
        pt.name_ar AS property_type_name_ar,
        CAST(u.asking_price AS FLOAT) AS asking_price,
        CAST(u.rent_price AS FLOAT) AS rent_price,
        CAST(u.annual_operating_expenses AS FLOAT) AS annual_operating_expenses,
        CAST(u.annual_vacancy_rate AS FLOAT) AS annual_vacancy_rate,
        u.investment_notes,
        COALESCE(u.listing_purpose, 'ALL') AS listing_purpose,
        u.status,
        u.owner_customer_id,
        COALESCE(oc.first_name || ' ' || oc.last_name, oc.company_name) AS owner_name,
        oc.mobile AS owner_mobile,
        u.assigned_user_id,
        usr.full_name AS assigned_user_name,
        u.created_at,
        u.updated_at
    FROM units u
    LEFT JOIN buildings b ON u.building_id = b.building_id
    LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
    LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
    LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
    LEFT JOIN customers oc ON u.owner_customer_id = oc.customer_id
    LEFT JOIN users usr ON u.assigned_user_id = usr.user_id
    LEFT JOIN cities c ON COALESCE(p_direct.city_id, p_bld.city_id) = c.city_id
"""

SINGLE_PROJECT_QUERY = """
    SELECT 
        p.project_id,
        p.organization_id,
        p.name_ar,
        p.name_en,
        p.developer_customer_id,
        COALESCE(dev.first_name || ' ' || dev.last_name, dev.company_name) AS developer_name,
        c.name_en AS city_name,
        c.name_ar AS city_name_ar,
        p.status,
        p.start_date,
        p.completion_date,
        p.completion_date AS end_date,
        (SELECT COUNT(*) FROM buildings b WHERE b.project_id = p.project_id)::int AS buildings_count,
        (SELECT COUNT(*) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id))::int AS units_count
    FROM projects p
    LEFT JOIN cities c ON p.city_id = c.city_id
    LEFT JOIN customers dev ON p.developer_customer_id = dev.customer_id
    WHERE p.project_id = $1
"""

SINGLE_BUILDING_QUERY = """
    SELECT 
        b.building_id,
        b.project_id,
        p.name_ar AS project_name_ar,
        p.name_en AS project_name_en,
        b.building_code,
        b.name AS building_name,
        b.floors_count,
        (SELECT count(*) FROM units u WHERE u.building_id = b.building_id)::int AS units_count
    FROM buildings b
    LEFT JOIN projects p ON b.project_id = p.project_id
    WHERE b.building_id = $1
"""

async def verify_management_delete_permission(conn: asyncpg.Connection, x_user_id: Optional[str]):
    if not x_user_id:
        return
    roles = await conn.fetch(
        """
        SELECT r.role_code 
        FROM user_roles ur 
        JOIN roles r ON ur.role_id = r.role_id 
        WHERE ur.user_id = $1
        """,
        x_user_id
    )
    role_codes = set(r["role_code"].upper() for r in roles)
    allowed_roles = {"GENERAL_MANAGER", "SYS_ADMIN", "ADMIN", "BRANCH_MANAGER", "SALES_MANAGER"}
    if not (role_codes & allowed_roles):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="عملية الحذف محصورة بمدراء الفروع والمدير العام فقط. ليس لديك الصلاحية لحذف هذا السجل."
        )


@router.get("/projects", response_model=CollectionEnvelope[ProjectOut])
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    status_filter: Optional[str] = Query(None, alias="status"),
    city_id: Optional[str] = None,
    search: Optional[str] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1

    if status_filter and status_filter.upper() != "ALL":
        conditions.append(f"p.status = ${p_idx}")
        params.append(status_filter.upper())
        p_idx += 1

    if city_id and city_id.strip():
        conditions.append(f"p.city_id = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        conditions.append(f"(LOWER(p.name_ar) LIKE ${p_idx} OR LOWER(p.name_en) LIKE ${p_idx} OR LOWER(p.project_id) LIKE ${p_idx} OR LOWER(c.name_en) LIKE ${p_idx} OR LOWER(c.name_ar) LIKE ${p_idx})")
        params.append(term)
        p_idx += 1

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(f"""
        SELECT count(*) 
        FROM projects p 
        LEFT JOIN cities c ON p.city_id = c.city_id
        WHERE {where_clause}
    """, *params)

    query = f"""
        SELECT 
            p.project_id,
            p.organization_id,
            p.name_ar,
            p.name_en,
            p.developer_customer_id,
            COALESCE(dev.first_name || ' ' || dev.last_name, dev.company_name) AS developer_name,
            c.name_en AS city_name,
            c.name_ar AS city_name_ar,
            p.status,
            p.start_date,
            p.completion_date,
            p.completion_date AS end_date,
            (SELECT COUNT(*) FROM buildings b WHERE b.project_id = p.project_id)::int AS buildings_count,
            (SELECT COUNT(*) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id))::int AS units_count
        FROM projects p
        LEFT JOIN cities c ON p.city_id = c.city_id
        LEFT JOIN customers dev ON p.developer_customer_id = dev.customer_id
        WHERE {where_clause}
        ORDER BY p.name_ar ASC, p.project_id ASC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [ProjectOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.post("/projects", response_model=ResponseEnvelope[ProjectOut], status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreateIn, conn: asyncpg.Connection = Depends(get_db)):
    org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
    if not org_id:
        raise HTTPException(status_code=500, detail="No active organization found")

    dev_id = payload.developer_customer_id
    if dev_id:
        dev_exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", dev_id)
        if not dev_exists:
            raise HTTPException(status_code=400, detail="المطور العقاري المحدد غير موجود في قاعدة بيانات العملاء.")

    project_id = await get_next_id(conn, "projects", "project")
    completion_date = payload.completion_date or payload.end_date

    await conn.execute("""
        INSERT INTO projects (
            project_id, organization_id, name_ar, name_en, developer_customer_id,
            city_id, status, start_date, completion_date
        ) VALUES (
            $1, $2, $3, $4, $5,
            $6, $7, $8, $9
        )
    """, project_id, org_id, payload.name_ar.strip(), payload.name_en.strip(), dev_id,
         payload.city_id, (payload.status or "ACTIVE").upper(), payload.start_date, completion_date)

    row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
    return ResponseEnvelope(data=ProjectOut(**dict(row)), meta=BaseMeta())

@router.put("/projects/{project_id}", response_model=ResponseEnvelope[ProjectOut])
async def update_project(
    project_id: str,
    payload: ProjectUpdateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    current = await conn.fetchrow("SELECT * FROM projects WHERE project_id = $1", project_id)
    if not current:
        raise HTTPException(status_code=404, detail="Project not found")

    payload_dict = payload.model_dump(exclude_unset=True)
    if "end_date" in payload_dict and "completion_date" not in payload_dict:
        payload_dict["completion_date"] = payload_dict["end_date"]
    payload_dict.pop("end_date", None)

    if not payload_dict:
        row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
        return ResponseEnvelope(data=ProjectOut(**dict(row)), meta=BaseMeta())

    if "developer_customer_id" in payload_dict and payload_dict["developer_customer_id"]:
        dev_exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", payload_dict["developer_customer_id"])
        if not dev_exists:
            raise HTTPException(status_code=400, detail="المطور العقاري المحدد غير موجود في قاعدة بيانات العملاء.")

    updates = []
    params = []
    p_idx = 1
    for k in ("name_ar", "name_en", "city_id", "status", "developer_customer_id", "start_date", "completion_date"):
        if k in payload_dict:
            v = payload_dict[k]
            updates.append(f"{k} = ${p_idx}")
            params.append(v.strip() if isinstance(v, str) else v)
            p_idx += 1

    if updates:
        params.append(project_id)
        await conn.execute(f"UPDATE projects SET {', '.join(updates)} WHERE project_id = ${p_idx}", *params)

    row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
    return ResponseEnvelope(data=ProjectOut(**dict(row)), meta=BaseMeta())

@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_management_delete_permission(conn, x_user_id)

    current = await conn.fetchrow("SELECT project_id, name_ar, name_en FROM projects WHERE project_id = $1", project_id)
    if not current:
        raise HTTPException(status_code=404, detail="Project not found")

    bld_count = await conn.fetchval("SELECT count(*) FROM buildings WHERE project_id = $1", project_id) or 0
    unit_count = await conn.fetchval("SELECT count(*) FROM units WHERE project_id = $1", project_id) or 0
    camp_count = await conn.fetchval("SELECT count(*) FROM campaigns WHERE target_property_id = $1", project_id) or 0

    reasons = []
    if bld_count > 0:
        reasons.append(f"{bld_count} مبنى / عمارة تابعة")
    if unit_count > 0:
        reasons.append(f"{unit_count} وحدة عقارية مسجلة بالمشروع")
    if camp_count > 0:
        reasons.append(f"{camp_count} حملة تسويقية مرتبطة")

    if reasons:
        msg_ar = f"لا يمكن حذف المشروع العقاري '{current['name_ar'] or current['name_en']}' لارتباطه بالبيانات التالية: {', '.join(reasons)}. يرجى معالجة أو حذف السجلات التابعة أولاً."
        raise HTTPException(status_code=400, detail=msg_ar)

    await conn.execute("DELETE FROM projects WHERE project_id = $1", project_id)

@router.get("/units", response_model=CollectionEnvelope[UnitOut])
async def list_units(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    project_id: Optional[str] = None,
    building_id: Optional[str] = None,
    property_type_id: Optional[str] = None,
    property_type: Optional[str] = None,
    city_id: Optional[str] = None,
    city: Optional[str] = None,
    bedrooms: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    listing_purpose: Optional[str] = None,
    assigned_user_id: Optional[str] = None,
    search: Optional[str] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params = []
    p_idx = 1

    if assigned_user_id:
        conditions.append(f"u.assigned_user_id = ${p_idx}")
        params.append(assigned_user_id)
        p_idx += 1

    if status_filter:
        statuses = [s.strip().upper() for s in status_filter.split(",") if s.strip()]
        if len(statuses) == 1:
            conditions.append(f"u.status = ${p_idx}")
            params.append(statuses[0])
            p_idx += 1
        elif len(statuses) > 1:
            conditions.append(f"u.status = ANY(${p_idx}::varchar[])")
            params.append(statuses)
            p_idx += 1

    if project_id:
        conditions.append(f"COALESCE(u.project_id, b.project_id) = ${p_idx}")
        params.append(project_id)
        p_idx += 1

    if building_id:
        conditions.append(f"u.building_id = ${p_idx}")
        params.append(building_id)
        p_idx += 1

    if property_type_id and property_type_id.strip():
        conditions.append(f"u.property_type_id = ${p_idx}")
        params.append(property_type_id.strip())
        p_idx += 1
    elif property_type and property_type.strip():
        pt_term = f"%{property_type.strip()}%"
        conditions.append(f"(u.property_type_id = ${p_idx} OR pt.code ILIKE ${p_idx} OR pt.name_ar ILIKE ${p_idx} OR pt.name_en ILIKE ${p_idx})")
        params.append(pt_term)
        p_idx += 1

    if city_id and city_id.strip():
        conditions.append(f"COALESCE(p_direct.city_id, p_bld.city_id) = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1
    elif city and city.strip():
        c_term = f"%{city.strip()}%"
        conditions.append(f"(COALESCE(p_direct.city_id, p_bld.city_id) = ${p_idx} OR c.name_ar ILIKE ${p_idx} OR c.name_en ILIKE ${p_idx})")
        params.append(c_term)
        p_idx += 1

    if bedrooms is not None:
        conditions.append(f"u.bedrooms = ${p_idx}")
        params.append(bedrooms)
        p_idx += 1

    if min_price is not None:
        conditions.append(f"(u.asking_price >= ${p_idx} OR u.rent_price >= ${p_idx})")
        params.append(min_price)
        p_idx += 1

    if max_price is not None:
        conditions.append(f"(u.asking_price <= ${p_idx} OR u.rent_price <= ${p_idx})")
        params.append(max_price)
        p_idx += 1

    if listing_purpose:
        lp_val = listing_purpose.strip().upper()
        if lp_val != "ALL":
            conditions.append(f"(u.listing_purpose = ${p_idx} OR u.listing_purpose = 'ALL' OR u.listing_purpose IS NULL)")
            params.append(lp_val)
            p_idx += 1

    if search and search.strip():
        s_term = f"%{search.strip()}%"
        conditions.append(f"""(
            u.unit_number ILIKE ${p_idx} OR
            u.unit_id ILIKE ${p_idx} OR
            COALESCE(p_direct.name_en, p_bld.name_en) ILIKE ${p_idx} OR
            COALESCE(p_direct.name_ar, p_bld.name_ar) ILIKE ${p_idx} OR
            b.name ILIKE ${p_idx} OR
            b.building_code ILIKE ${p_idx} OR
            pt.name_ar ILIKE ${p_idx} OR
            pt.name_en ILIKE ${p_idx} OR
            pt.code ILIKE ${p_idx} OR
            c.name_ar ILIKE ${p_idx} OR
            c.name_en ILIKE ${p_idx}
        )""")
        params.append(s_term)
        p_idx += 1

    where_clause = " AND ".join(conditions)
    count_query = f"""
        SELECT count(*) 
        FROM units u 
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
        LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
        LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
        LEFT JOIN cities c ON COALESCE(p_direct.city_id, p_bld.city_id) = c.city_id
        WHERE {where_clause}
    """
    total = await conn.fetchval(count_query, *params)

    query = f"""
        {UNIT_SELECT_QUERY}
        WHERE {where_clause}
        ORDER BY COALESCE(p_direct.name_en, p_bld.name_en), u.unit_number
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [UnitOut(**dict(r)) for r in rows]

    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )

@router.get("/units/search", response_model=CollectionEnvelope[UnitOut])
async def search_units_endpoint(
    q: Optional[str] = None,
    city_id: Optional[str] = None,
    city: Optional[str] = None,
    property_type_id: Optional[str] = None,
    property_type: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    bedrooms: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    listing_purpose: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    offset = (page - 1) * page_size
    conditions = ["1=1"]
    params: List[Any] = []
    p_idx = 1

    if status_filter:
        statuses = [s.strip().upper() for s in status_filter.split(",") if s.strip()]
        if len(statuses) == 1:
            conditions.append(f"u.status = ${p_idx}")
            params.append(statuses[0])
            p_idx += 1
        elif len(statuses) > 1:
            conditions.append(f"u.status = ANY(${p_idx}::varchar[])")
            params.append(statuses)
            p_idx += 1

    if city_id and city_id.strip():
        conditions.append(f"COALESCE(p_direct.city_id, p_bld.city_id) = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1
    elif city and city.strip():
        conditions.append(f"(c.name_ar ILIKE ${p_idx} OR c.name_en ILIKE ${p_idx})")
        params.append(f"%{city.strip()}%")
        p_idx += 1

    if property_type_id and property_type_id.strip():
        conditions.append(f"u.property_type_id = ${p_idx}")
        params.append(property_type_id.strip())
        p_idx += 1
    elif property_type and property_type.strip():
        conditions.append(f"(pt.code ILIKE ${p_idx} OR pt.name_ar ILIKE ${p_idx} OR pt.name_en ILIKE ${p_idx})")
        params.append(f"%{property_type.strip()}%")
        p_idx += 1

    if bedrooms is not None:
        conditions.append(f"u.bedrooms >= ${p_idx}")
        params.append(bedrooms)
        p_idx += 1

    if min_price is not None:
        conditions.append(f"(u.asking_price >= ${p_idx} OR u.rent_price >= ${p_idx})")
        params.append(min_price)
        p_idx += 1

    if max_price is not None:
        conditions.append(f"(u.asking_price <= ${p_idx} OR u.rent_price <= ${p_idx})")
        params.append(max_price)
        p_idx += 1

    if min_area is not None:
        conditions.append(f"u.area_sqm >= ${p_idx}")
        params.append(min_area)
        p_idx += 1

    if max_area is not None:
        conditions.append(f"u.area_sqm <= ${p_idx}")
        params.append(max_area)
        p_idx += 1

    if listing_purpose and listing_purpose.strip().upper() != "ALL":
        conditions.append(f"(u.listing_purpose = ${p_idx} OR u.listing_purpose = 'ALL' OR u.listing_purpose IS NULL)")
        params.append(listing_purpose.strip().upper())
        p_idx += 1

    if q and q.strip():
        conditions.append(
            f"(u.unit_number ILIKE ${p_idx} OR COALESCE(p_direct.name_ar, p_bld.name_ar) ILIKE ${p_idx} "
            f"OR COALESCE(p_direct.name_en, p_bld.name_en) ILIKE ${p_idx} OR b.name ILIKE ${p_idx})"
        )
        params.append(f"%{q.strip()}%")
        p_idx += 1

    where_clause = " AND ".join(conditions)
    total = await conn.fetchval(
        f"""
        SELECT count(*)
        FROM units u
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
        LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
        LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
        LEFT JOIN cities c ON COALESCE(p_direct.city_id, p_bld.city_id) = c.city_id
        WHERE {where_clause}
        """,
        *params,
    )
    rows = await conn.fetch(
        f"{UNIT_SELECT_QUERY} WHERE {where_clause} ORDER BY u.created_at DESC LIMIT ${p_idx} OFFSET ${p_idx + 1}",
        *params,
        page_size,
        offset,
    )
    return CollectionEnvelope(
        data=[UnitOut(**dict(r)) for r in rows],
        meta=CollectionMeta(page=page, page_size=page_size, total=total or 0),
    )


@router.get("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
async def get_unit(unit_id: str, conn: asyncpg.Connection = Depends(get_db)):
    query = f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1"
    row = await conn.fetchrow(query, unit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Unit not found")
    return ResponseEnvelope(data=UnitOut(**dict(row)), meta=BaseMeta())


async def _resolve_valid_actor_id(conn: asyncpg.Connection, x_user_id: Optional[str]) -> Optional[str]:
    cand = x_user_id or current_actor_id.get()
    if cand and cand != "GUEST":
        ok = await conn.fetchval("SELECT user_id FROM users WHERE user_id = $1", cand)
        if ok:
            return ok
    return await conn.fetchval("SELECT user_id FROM users WHERE status = 'ACTIVE' ORDER BY created_at ASC LIMIT 1")


@router.post("/units/{unit_id}/status", response_model=ResponseEnvelope[UnitOut])
async def update_unit_status(
    unit_id: str,
    payload: UnitStatusUpdate,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    new_st = payload.status.strip().upper()
    async with conn.transaction():
        old_status = await conn.fetchval("SELECT status FROM units WHERE unit_id = $1 FOR UPDATE", unit_id)
        if not old_status:
            raise HTTPException(status_code=404, detail="Unit not found")

        await conn.execute("UPDATE units SET status = $1, updated_at = now() WHERE unit_id = $2", new_st, unit_id)

        actor_id = await _resolve_valid_actor_id(conn, x_user_id)
        hist_id = await get_next_id(conn, "unit_status_history", "ush")
        await conn.execute(
            """
            INSERT INTO unit_status_history (
                unit_status_history_id, unit_id, old_status, new_status,
                changed_by_user_id, changed_at, reason
            ) VALUES ($1, $2, $3, $4, $5, now(), $6)
            """,
            hist_id, unit_id, old_status, new_st, actor_id, payload.reason or "Status updated via API"
        )
        await AuditService.record(
            conn, "UNIT", unit_id, "STATUS_CHANGE", user_id=actor_id,
            old_val={"status": old_status}, new_val={"status": new_st, "reason": payload.reason}
        )

    query = f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1"
    row = await conn.fetchrow(query, unit_id)
    return ResponseEnvelope(data=UnitOut(**dict(row)), meta=BaseMeta())


@router.get("/units/{unit_id}/status-history", response_model=CollectionEnvelope[UnitStatusHistoryOut])
async def list_unit_status_history(
    unit_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    conn: asyncpg.Connection = Depends(get_db),
):
    exists = await conn.fetchval("SELECT 1 FROM units WHERE unit_id = $1", unit_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Unit not found")
    offset = (page - 1) * page_size
    total = await conn.fetchval("SELECT count(*) FROM unit_status_history WHERE unit_id = $1", unit_id) or 0
    rows = await conn.fetch(
        """
        SELECT
            h.unit_status_history_id,
            h.unit_id,
            h.old_status,
            h.new_status,
            h.changed_by_user_id,
            u.full_name AS changed_by_user_name,
            h.changed_at,
            h.reason
        FROM unit_status_history h
        LEFT JOIN users u ON h.changed_by_user_id = u.user_id
        WHERE h.unit_id = $1
        ORDER BY h.changed_at DESC, h.unit_status_history_id DESC
        LIMIT $2 OFFSET $3
        """,
        unit_id, page_size, offset,
    )
    return CollectionEnvelope(
        data=[UnitStatusHistoryOut(**dict(r)) for r in rows],
        meta=CollectionMeta(page=page, page_size=page_size, total=total),
    )


MEDIA_STORAGE_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ui" / "media" / "units"
ALLOWED_MEDIA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".pdf", ".mp4"}
MAX_MEDIA_BYTES = 15 * 1024 * 1024


@router.get("/units/{unit_id}/media", response_model=CollectionEnvelope[PropertyMediaOut])
async def list_unit_media(unit_id: str, conn: asyncpg.Connection = Depends(get_db)):
    exists = await conn.fetchval("SELECT 1 FROM units WHERE unit_id = $1", unit_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Unit not found")
    rows = await conn.fetch(
        """
        SELECT media_id, unit_id, media_type, storage_uri, file_hash, sort_order, created_at
        FROM property_media
        WHERE unit_id = $1
        ORDER BY sort_order ASC, created_at ASC
        """,
        unit_id,
    )
    items = [PropertyMediaOut(**dict(r)) for r in rows]
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=len(items), total=len(items)))


@router.post("/units/{unit_id}/media", response_model=ResponseEnvelope[PropertyMediaOut], status_code=status.HTTP_201_CREATED)
async def upload_unit_media(
    unit_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    exists = await conn.fetchval("SELECT 1 FROM units WHERE unit_id = $1", unit_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Unit not found")

    media_type: Optional[str] = None
    storage_uri: Optional[str] = None
    sort_order: Optional[int] = None
    uploaded_filename: Optional[str] = None
    raw_bytes: Optional[bytes] = None

    ct = request.headers.get("content-type", "")
    if "multipart/form-data" in ct:
        body_bytes = await request.body()
        fields, files = parse_multipart_form_body(ct, body_bytes)
        media_type = fields.get("media_type")
        storage_uri = fields.get("storage_uri")
        if fields.get("sort_order"):
            sort_order = int(fields["sort_order"])
        if "file" in files:
            uploaded_filename, raw_bytes, _ = files["file"]
        elif files:
            uploaded_filename, raw_bytes, _ = next(iter(files.values()))
    else:
        try:
            body = await request.json()
        except Exception:
            body = {}
        media_type = body.get("media_type")
        storage_uri = body.get("storage_uri")
        sort_order = body.get("sort_order")

    file_hash: Optional[str] = None
    resolved_uri: Optional[str] = storage_uri
    resolved_type = (media_type or "PHOTO").strip().upper()

    if uploaded_filename and raw_bytes is not None:
        ext = os.path.splitext(uploaded_filename)[1].lower()
        if ext not in ALLOWED_MEDIA_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"Unsupported media file type '{ext}'.")
        if len(raw_bytes) == 0:
            raise HTTPException(status_code=400, detail="Uploaded media file is empty.")
        if len(raw_bytes) > MAX_MEDIA_BYTES:
            raise HTTPException(status_code=400, detail="Uploaded media file exceeds 15MB limit.")
        file_hash = hashlib.sha256(raw_bytes).hexdigest()
        dup = await conn.fetchval("SELECT media_id FROM property_media WHERE file_hash = $1", file_hash)
        if dup:
            raise HTTPException(status_code=409, detail=f"Duplicate media file already exists ({dup}).")

        unit_dir = MEDIA_STORAGE_ROOT / unit_id
        unit_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{file_hash[:12]}{ext}"
        dest = unit_dir / safe_name
        dest.write_bytes(raw_bytes)
        resolved_uri = f"/ui/media/units/{unit_id}/{safe_name}"
        if not media_type:
            if ext == ".pdf":
                resolved_type = "FLOORPLAN"
            elif ext == ".mp4":
                resolved_type = "VIDEO"
            else:
                resolved_type = "PHOTO"
    else:
        if not resolved_uri or not resolved_uri.strip():
            raise HTTPException(status_code=400, detail="Either a binary file upload or storage_uri is required.")
        resolved_uri = resolved_uri.strip()
        file_hash = hashlib.sha256(f"{unit_id}:{resolved_uri}".encode("utf-8")).hexdigest()
        dup = await conn.fetchval("SELECT media_id FROM property_media WHERE file_hash = $1", file_hash)
        if dup:
            raise HTTPException(status_code=409, detail=f"Media URI already attached ({dup}).")

    if sort_order is None:
        max_order = await conn.fetchval("SELECT COALESCE(MAX(sort_order), 0) FROM property_media WHERE unit_id = $1", unit_id)
        sort_order = int(max_order or 0) + 1

    media_id = await get_next_id(conn, "property_media", "media")
    await conn.execute(
        """
        INSERT INTO property_media (media_id, unit_id, media_type, storage_uri, file_hash, sort_order, created_at)
        VALUES ($1, $2, $3, $4, $5, $6, now())
        """,
        media_id, unit_id, resolved_type, resolved_uri, file_hash, int(sort_order),
    )
    row = await conn.fetchrow(
        "SELECT media_id, unit_id, media_type, storage_uri, file_hash, sort_order, created_at FROM property_media WHERE media_id = $1",
        media_id,
    )
    await AuditService.record(conn, "PROPERTY_MEDIA", media_id, "CREATE", user_id=x_user_id, new_val=dict(row))
    return ResponseEnvelope(data=PropertyMediaOut(**dict(row)), meta=BaseMeta())


@router.delete("/units/{unit_id}/media/{media_id}", response_model=ResponseEnvelope[Dict[str, Any]])
async def delete_unit_media(
    unit_id: str,
    media_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cur = await conn.fetchrow("SELECT * FROM property_media WHERE media_id = $1 AND unit_id = $2", media_id, unit_id)
    if not cur:
        raise HTTPException(status_code=404, detail="Media item not found for this unit")
    await conn.execute("DELETE FROM property_media WHERE media_id = $1", media_id)
    uri = cur["storage_uri"] or ""
    if uri.startswith("/ui/media/units/"):
        rel = uri[len("/ui/media/units/"):]
        fp = MEDIA_STORAGE_ROOT / rel
        if fp.is_file():
            try:
                fp.unlink()
            except Exception:
                pass
    await AuditService.record(conn, "PROPERTY_MEDIA", media_id, "DELETE", user_id=x_user_id, old_val=dict(cur))
    return ResponseEnvelope(data={"media_id": media_id, "unit_id": unit_id, "deleted": True}, meta=BaseMeta())

@router.get("/buildings", response_model=CollectionEnvelope[BuildingOut])
async def list_buildings(
    project_id: Optional[str] = None,
    search: Optional[str] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    conditions = ["1=1"]
    params = []
    p_idx = 1

    if project_id and project_id.strip():
        conditions.append(f"b.project_id = ${p_idx}")
        params.append(project_id.strip())
        p_idx += 1

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        conditions.append(f"(LOWER(b.building_code) LIKE ${p_idx} OR LOWER(COALESCE(b.name, '')) LIKE ${p_idx} OR LOWER(b.building_id) LIKE ${p_idx} OR LOWER(COALESCE(p.name_ar, '')) LIKE ${p_idx} OR LOWER(COALESCE(p.name_en, '')) LIKE ${p_idx})")
        params.append(term)
        p_idx += 1

    where_clause = " AND ".join(conditions)

    query = f"""
        SELECT 
            b.building_id,
            b.project_id,
            p.name_ar AS project_name_ar,
            p.name_en AS project_name_en,
            b.building_code,
            b.name AS building_name,
            b.floors_count,
            (SELECT COUNT(*) FROM units u WHERE u.building_id = b.building_id)::int AS units_count
        FROM buildings b
        LEFT JOIN projects p ON b.project_id = p.project_id
        WHERE {where_clause}
        ORDER BY b.building_code ASC
    """
    rows = await conn.fetch(query, *params)
    data = [BuildingOut(**dict(r)) for r in rows]
    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=1, page_size=len(data), total=len(data))
    )

@router.post("/buildings", response_model=ResponseEnvelope[BuildingOut], status_code=status.HTTP_201_CREATED)
async def create_building(payload: BuildingCreateIn, conn: asyncpg.Connection = Depends(get_db)):
    # Verify project exists
    prj = await conn.fetchrow("SELECT project_id FROM projects WHERE project_id = $1", payload.project_id)
    if not prj:
        raise HTTPException(status_code=400, detail="Invalid project_id: project does not exist.")

    # Check if building_code already exists in this project
    existing = await conn.fetchval(
        "SELECT building_id FROM buildings WHERE project_id = $1 AND LOWER(TRIM(building_code)) = LOWER(TRIM($2))",
        payload.project_id, payload.building_code
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Building code '{payload.building_code}' already exists in this project.")

    building_id = await get_next_id(conn, "buildings", "building")
    await conn.execute("""
        INSERT INTO buildings (
            building_id, project_id, building_code, name, floors_count
        ) VALUES (
            $1, $2, $3, $4, $5
        )
    """, building_id, payload.project_id, payload.building_code.strip(), payload.name.strip() if payload.name else None, payload.floors_count)

    row = await conn.fetchrow("""
        SELECT 
            b.building_id,
            b.project_id,
            p.name_ar AS project_name_ar,
            p.name_en AS project_name_en,
            b.building_code,
            b.name AS building_name,
            b.floors_count,
            (SELECT count(*) FROM units u WHERE u.building_id = b.building_id)::int AS units_count
        FROM buildings b
        LEFT JOIN projects p ON b.project_id = p.project_id
        WHERE b.building_id = $1
    """, building_id)
    return ResponseEnvelope(data=BuildingOut(**dict(row)), meta=BaseMeta())

@router.put("/buildings/{building_id}", response_model=ResponseEnvelope[BuildingOut])
async def update_building(
    building_id: str,
    payload: BuildingUpdateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    current = await conn.fetchrow("SELECT * FROM buildings WHERE building_id = $1", building_id)
    if not current:
        raise HTTPException(status_code=404, detail="Building not found")

    payload_dict = payload.model_dump(exclude_unset=True)
    target_prj_id = payload.project_id if "project_id" in payload_dict else current["project_id"]
    target_code = payload.building_code.strip() if payload.building_code else current["building_code"]

    if "project_id" in payload_dict:
        prj = await conn.fetchrow("SELECT project_id FROM projects WHERE project_id = $1", target_prj_id)
        if not prj:
            raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")

    # Duplicate code check within the project
    existing = await conn.fetchval(
        "SELECT building_id FROM buildings WHERE project_id = $1 AND LOWER(TRIM(building_code)) = LOWER(TRIM($2)) AND building_id != $3",
        target_prj_id, target_code, building_id
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Building code '{target_code}' already exists in this project.")

    updates = []
    params = []
    p_idx = 1
    for k in ("project_id", "building_code", "name", "floors_count"):
        if k in payload_dict:
            v = payload_dict[k]
            updates.append(f"{k} = ${p_idx}")
            params.append(v.strip() if isinstance(v, str) else v)
            p_idx += 1

    if updates:
        params.append(building_id)
        await conn.execute(f"UPDATE buildings SET {', '.join(updates)} WHERE building_id = ${p_idx}", *params)

    # If floors_count changed, sync units belonging to this building
    if "floors_count" in payload_dict and payload.floors_count is not None:
        await conn.execute("UPDATE units SET total_floors = $1 WHERE building_id = $2", payload.floors_count, building_id)

    row = await conn.fetchrow(SINGLE_BUILDING_QUERY, building_id)
    return ResponseEnvelope(data=BuildingOut(**dict(row)), meta=BaseMeta())

@router.delete("/buildings/{building_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_building(
    building_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_management_delete_permission(conn, x_user_id)

    current = await conn.fetchrow("SELECT building_id, building_code, name FROM buildings WHERE building_id = $1", building_id)
    if not current:
        raise HTTPException(status_code=404, detail="Building not found")

    unit_count = await conn.fetchval("SELECT count(*) FROM units WHERE building_id = $1", building_id) or 0
    camp_count = await conn.fetchval("SELECT count(*) FROM campaigns WHERE target_property_id = $1", building_id) or 0

    reasons = []
    if unit_count > 0:
        reasons.append(f"{unit_count} وحدة عقارية مسجلة تابعة للمبنى")
    if camp_count > 0:
        reasons.append(f"{camp_count} حملة تسويقية مرتبطة بالمبنى")

    if reasons:
        msg_ar = f"لا يمكن حذف المبنى '{current['building_code']}' لارتباطه بالبيانات التالية: {', '.join(reasons)}. يرجى معالجة أو نقل أو حذف الوحدات التابعة أولاً."
        raise HTTPException(status_code=400, detail=msg_ar)

    await conn.execute("DELETE FROM buildings WHERE building_id = $1", building_id)

async def validate_unit_property_and_floors(
    conn: asyncpg.Connection,
    property_type_id: Optional[str],
    building_id: Optional[str],
    floor_no: Optional[int],
    total_floors: Optional[int],
    bedrooms: Optional[int],
    bathrooms: Optional[int],
    current_unit_id: Optional[str] = None
) -> Tuple[Optional[int], Optional[int], Optional[int], Optional[int]]:
    """
    Validates unit property type, floors and spatial consistency rules:
      1. Land has no floors: floor_no=None, total_floors=None, bedrooms=None, bathrooms=None, building_id=None.
      2. Apartment in building: floor_no <= building.floors_count.
      3. Villa in building (فلة في عمارة): total_floors is villa's floors, floor_no is starting floor,
         span_end = floor_no + total_floors - 1 <= building.floors_count.
      4. Exclusive Floor rule:
         - A unit of type 'دور' (Floor) cannot share a floor with another apartment/unit in the building.
         - No unit can be placed on a floor occupied by a unit defined as 'دور'.
    """
    eff_floor_no = floor_no
    eff_total_floors = total_floors
    eff_bedrooms = bedrooms
    eff_bathrooms = bathrooms

    if not property_type_id:
        return eff_floor_no, eff_total_floors, eff_bedrooms, eff_bathrooms

    pt_row = await conn.fetchrow(
        "SELECT property_type_id, code, category, name_ar, name_en FROM property_types WHERE property_type_id = $1",
        property_type_id
    )
    if not pt_row:
        return eff_floor_no, eff_total_floors, eff_bedrooms, eff_bathrooms

    code = (pt_row["code"] or "").upper()
    cat = (pt_row["category"] or "").upper()
    name_ar = pt_row["name_ar"] or ""
    name_en = (pt_row["name_en"] or "").upper()
    text = f"{code} {cat} {name_en} {name_ar}".upper()

    is_land = "LAND" in text or "أرض" in name_ar
    is_floor_full = (code == "FLOOR" or "دور" in name_ar or "FLOOR" in name_en)
    is_villa_like = any(k in text for k in ["VILLA", "DUPLEX", "PENTHOUSE", "TOWNHOUSE"]) or any(k in name_ar for k in ["فيلا", "دوبلكس", "بنتهاوس", "تاون"])

    if is_land:
        if building_id:
            raise HTTPException(status_code=400, detail="نوع العقار (أرض) لا يمكن ربطه بمبنى/عمارة، الأرض عقار مستقل غير مبني.")
        eff_floor_no = None
        eff_total_floors = None
        eff_bedrooms = None
        eff_bathrooms = None
        return eff_floor_no, eff_total_floors, eff_bedrooms, eff_bathrooms

    if building_id:
        bld = await conn.fetchrow("SELECT building_id, floors_count FROM buildings WHERE building_id = $1", building_id)
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        
        bld_floors = bld["floors_count"]
        is_villa_in_bld = (code == "VILLA" or "فيلا" in name_ar or "فلة" in name_ar or code == "DUPLEX" or "دوبلكس" in name_ar) and bool(building_id)
        if is_villa_in_bld:
            # Villa in building: multiple floors starting at floor_no
            eff_total_floors = total_floors or 1
            if eff_floor_no is not None and bld_floors is not None:
                span_end = eff_floor_no + eff_total_floors - 1
                if span_end > bld_floors:
                    raise HTTPException(
                        status_code=400,
                        detail=f"طوابق الفيلا/الدوبلكس في العمارة (تبدأ من الطابق {eff_floor_no} لتمتد {eff_total_floors} طوابق حتى الطابق {span_end}) تتجاوز إجمالي عدد طوابق المبنى ({bld_floors})."
                    )
        else:
            if bld_floors is not None:
                eff_total_floors = bld_floors
                if eff_floor_no is not None and eff_floor_no > bld_floors:
                    raise HTTPException(
                        status_code=400,
                        detail=f"رقم الطابق ({eff_floor_no}) لا يمكن أن يتجاوز إجمالي عدد طوابق المبنى ({bld_floors})."
                    )

        # Floor occupancy and 'دور' exclusive floor rule check
        if eff_floor_no is not None:
            span_len = eff_total_floors if (is_villa_like and eff_total_floors) else 1
            target_floors = set(range(eff_floor_no, eff_floor_no + span_len))

            other_units = await conn.fetch("""
                SELECT u.unit_id, u.unit_number, u.floor_no, u.total_floors, pt.code, pt.name_ar, pt.name_en
                FROM units u
                LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
                WHERE u.building_id = $1 AND ($2::text IS NULL OR u.unit_id != $2)
                  AND u.floor_no IS NOT NULL
            """, building_id, current_unit_id)

            for ou in other_units:
                ou_code = (ou["code"] or "").upper()
                ou_name = ou["name_ar"] or ou["name_en"] or ""
                ou_is_floor = (ou_code == "FLOOR" or "دور" in ou_name or "FLOOR" in (ou["name_en"] or "").upper())
                ou_is_villa = any(k in (ou_code + " " + ou_name).upper() for k in ["VILLA", "DUPLEX", "PENTHOUSE", "TOWNHOUSE", "فيلا", "دوبلكس", "بنتهاوس"])
                ou_span = ou["total_floors"] if (ou_is_villa and ou["total_floors"]) else 1
                ou_floors = set(range(ou["floor_no"], ou["floor_no"] + ou_span))
                overlap = target_floors.intersection(ou_floors)

                if overlap:
                    overlap_fl = sorted(list(overlap))[0]
                    if is_floor_full:
                        raise HTTPException(
                            status_code=400,
                            detail=f"لا يمكن تعريف نوع الوحدة السكنية كـ 'دور' كامل في الطابق ({overlap_fl}) لوجود وحدة سكنية/شقة أخرى ({ou['unit_number']} - {ou_name}) تشغل أو تشارك نفس هذا الطابق."
                        )
                    elif ou_is_floor:
                        raise HTTPException(
                            status_code=400,
                            detail=f"لا يمكن إضافة أو نقل الوحدة إلى الطابق ({overlap_fl}) لوجود وحدة سكنية سابقة ({ou['unit_number']}) معرفة كـ 'دور' كامل تشغل هذا الطابق بأكمله ولا يمكن مشاركتها بشقة سكنية في نفس الطابق."
                        )

    return eff_floor_no, eff_total_floors, eff_bedrooms, eff_bathrooms

@router.post("/units", response_model=ResponseEnvelope[UnitOut], status_code=status.HTTP_201_CREATED)
async def create_unit(
    payload: UnitCreateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    effective_project_id = payload.project_id
    effective_building_id = payload.building_id
    effective_total_floors = payload.total_floors

    # If building provided, verify it exists and inherit its project_id
    if effective_building_id:
        bld = await conn.fetchrow("SELECT building_id, project_id, floors_count FROM buildings WHERE building_id = $1", effective_building_id)
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        if not effective_project_id:
            effective_project_id = bld["project_id"]

        # Validate property type, floors, and exclusive 'دور' rule
        eff_fno, eff_tot_f, eff_beds, eff_baths = await validate_unit_property_and_floors(
            conn=conn,
            property_type_id=payload.property_type_id,
            building_id=effective_building_id,
            floor_no=payload.floor_no,
            total_floors=effective_total_floors,
            bedrooms=payload.bedrooms,
            bathrooms=payload.bathrooms,
            current_unit_id=None
        )
        effective_floor_no = eff_fno
        effective_total_floors = eff_tot_f
        effective_bedrooms = eff_beds
        effective_bathrooms = eff_baths

        # Check if unit_number already exists in this building
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE building_id = $1 AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2))",
            effective_building_id, payload.unit_number
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Unit number '{payload.unit_number}' already exists in this building.")
    else:
        # Standalone property / Land without building
        eff_fno, eff_tot_f, eff_beds, eff_baths = await validate_unit_property_and_floors(
            conn=conn,
            property_type_id=payload.property_type_id,
            building_id=None,
            floor_no=payload.floor_no,
            total_floors=effective_total_floors,
            bedrooms=payload.bedrooms,
            bathrooms=payload.bathrooms,
            current_unit_id=None
        )
        effective_floor_no = eff_fno
        effective_total_floors = eff_tot_f
        effective_bedrooms = eff_beds
        effective_bathrooms = eff_baths
        if not effective_project_id:
            raise HTTPException(status_code=400, detail="يجب تحديد المشروع أو المبنى التابع له الوحدة العقارية.")

        prj = await conn.fetchrow("SELECT project_id FROM projects WHERE project_id = $1", effective_project_id)
        if not prj:
            raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")

        # Check if unit_number already exists in this project without building
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE project_id = $1 AND building_id IS NULL AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2))",
            effective_project_id, payload.unit_number
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رقم الوحدة/القطعة '{payload.unit_number}' مسجل مسبقاً في هذا المشروع.")

    # If owner customer passed, verify customer exists
    if payload.owner_customer_id:
        cust = await conn.fetchrow("SELECT customer_id FROM customers WHERE customer_id = $1", payload.owner_customer_id)
        if not cust:
            raise HTTPException(status_code=400, detail=f"Customer '{payload.owner_customer_id}' not found.")

    # If assigned user passed, verify user exists
    if payload.assigned_user_id:
        u = await conn.fetchrow("SELECT user_id FROM users WHERE user_id = $1", payload.assigned_user_id)
        if not u:
            raise HTTPException(status_code=400, detail=f"User '{payload.assigned_user_id}' not found.")

    unit_id = await get_next_id(conn, "units", "unit")
    st = (payload.status or "AVAILABLE").upper()
    lp = (payload.listing_purpose or "ALL").upper()

    await conn.execute("""
        INSERT INTO units (
            unit_id, project_id, building_id, unit_number, property_type_id, floor_no, total_floors,
            area_sqm, bedrooms, bathrooms, parking_spaces, orientation,
            asking_price, rent_price, annual_operating_expenses, annual_vacancy_rate, investment_notes,
            listing_purpose, status, owner_customer_id, assigned_user_id
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7,
            $8, $9, $10, $11, $12,
            $13, $14, $15, $16, $17,
            $18, $19, $20, $21
        )
    """, unit_id, effective_project_id, effective_building_id, payload.unit_number.strip(), payload.property_type_id, effective_floor_no, effective_total_floors,
         payload.area_sqm, effective_bedrooms, effective_bathrooms, payload.parking_spaces, payload.orientation,
         payload.asking_price, payload.rent_price, payload.annual_operating_expenses, payload.annual_vacancy_rate, payload.investment_notes,
         lp, st, payload.owner_customer_id, payload.assigned_user_id
    )

    row = await conn.fetchrow(f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1", unit_id)
    return ResponseEnvelope(data=UnitOut(**dict(row)), meta=BaseMeta())

@router.put("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
@router.patch("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
async def update_unit(
    unit_id: str,
    payload: UnitUpdateIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    current = await conn.fetchrow("SELECT unit_id, building_id, project_id, unit_number, property_type_id, floor_no, total_floors, bedrooms, bathrooms, status FROM units WHERE unit_id = $1", unit_id)
    if not current:
        raise HTTPException(status_code=404, detail="Unit not found")

    payload_dict = payload.model_dump(exclude_unset=True)

    target_bld_id = payload.building_id if "building_id" in payload_dict else current["building_id"]
    target_prj_id = payload.project_id if "project_id" in payload_dict else current["project_id"]

    if target_bld_id:
        bld = await conn.fetchrow("SELECT building_id, project_id, floors_count FROM buildings WHERE building_id = $1", target_bld_id)
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        if not target_prj_id:
            target_prj_id = bld["project_id"]
    else:
        if not target_prj_id:
            raise HTTPException(status_code=400, detail="يجب تحديد المشروع للوحدة العقارية غير المرتبطة بمبنى.")
        prj = await conn.fetchrow("SELECT project_id FROM projects WHERE project_id = $1", target_prj_id)
        if not prj:
            raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")

    check_num = payload.unit_number.strip() if payload.unit_number else current["unit_number"]
    if target_bld_id:
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE building_id = $1 AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2)) AND unit_id != $3",
            target_bld_id, check_num, unit_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Unit number '{check_num}' already exists in this building.")
    else:
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE project_id = $1 AND building_id IS NULL AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2)) AND unit_id != $3",
            target_prj_id, check_num, unit_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رقم الوحدة/القطعة '{check_num}' مسجل مسبقاً في هذا المشروع.")

    if payload.owner_customer_id:
        cust = await conn.fetchrow("SELECT customer_id FROM customers WHERE customer_id = $1", payload.owner_customer_id)
        if not cust:
            raise HTTPException(status_code=400, detail=f"Customer '{payload.owner_customer_id}' not found.")

    if payload.assigned_user_id:
        u = await conn.fetchrow("SELECT user_id FROM users WHERE user_id = $1", payload.assigned_user_id)
        if not u:
            raise HTTPException(status_code=400, detail=f"User '{payload.assigned_user_id}' not found.")

    # Validate property type, floors and exclusive 'دور' occupancy rule
    target_pt_id = payload.property_type_id if "property_type_id" in payload_dict else current["property_type_id"]
    target_fno = payload.floor_no if "floor_no" in payload_dict else current["floor_no"]
    target_tot_f = payload.total_floors if "total_floors" in payload_dict else current["total_floors"]
    target_beds = payload.bedrooms if "bedrooms" in payload_dict else current["bedrooms"]
    target_baths = payload.bathrooms if "bathrooms" in payload_dict else current["bathrooms"]

    eff_fno, eff_tot_f, eff_beds, eff_baths = await validate_unit_property_and_floors(
        conn=conn,
        property_type_id=target_pt_id,
        building_id=target_bld_id,
        floor_no=target_fno,
        total_floors=target_tot_f,
        bedrooms=target_beds,
        bathrooms=target_baths,
        current_unit_id=unit_id
    )

    updates = []
    params = []
    p_idx = 1

    field_map = {
        "project_id": target_prj_id,
        "building_id": payload.building_id if "building_id" in payload_dict else current["building_id"],
        "unit_number": payload.unit_number.strip() if payload.unit_number else None,
        "property_type_id": target_pt_id,
        "floor_no": eff_fno,
        "total_floors": eff_tot_f,
        "area_sqm": payload.area_sqm,
        "bedrooms": eff_beds,
        "bathrooms": eff_baths,
        "parking_spaces": payload.parking_spaces,
        "orientation": payload.orientation,
        "asking_price": payload.asking_price,
        "rent_price": payload.rent_price,
        "annual_operating_expenses": payload.annual_operating_expenses,
        "annual_vacancy_rate": payload.annual_vacancy_rate,
        "investment_notes": payload.investment_notes,
        "listing_purpose": payload.listing_purpose.upper() if payload.listing_purpose else None,
        "status": payload.status.upper() if payload.status else None,
        "owner_customer_id": payload.owner_customer_id,
        "assigned_user_id": payload.assigned_user_id,
    }

    if "floor_no" in payload_dict or eff_fno != current["floor_no"]:
        payload_dict["floor_no"] = eff_fno
    if "total_floors" in payload_dict or eff_tot_f != current["total_floors"]:
        payload_dict["total_floors"] = eff_tot_f
    if "bedrooms" in payload_dict or eff_beds != current["bedrooms"]:
        payload_dict["bedrooms"] = eff_beds
    if "bathrooms" in payload_dict or eff_baths != current["bathrooms"]:
        payload_dict["bathrooms"] = eff_baths

    # Ensure project_id is always synced
    if "project_id" in payload_dict or ("building_id" in payload_dict and target_prj_id != current["project_id"]):
        payload_dict["project_id"] = target_prj_id

    for k in payload_dict.keys():
        if k in field_map:
            val = field_map[k]
            updates.append(f"{k} = ${p_idx}")
            params.append(val)
            p_idx += 1

    if updates:
        updates.append("updated_at = now()")
        params.append(unit_id)
        update_query = f"UPDATE units SET {', '.join(updates)} WHERE unit_id = ${p_idx}"
        async with conn.transaction():
            await conn.execute(update_query, *params)
            actor_id = await _resolve_valid_actor_id(conn, x_user_id)
            new_status = field_map.get("status")
            if new_status and new_status != current["status"]:
                hist_id = await get_next_id(conn, "unit_status_history", "ush")
                await conn.execute(
                    """
                    INSERT INTO unit_status_history (
                        unit_status_history_id, unit_id, old_status, new_status,
                        changed_by_user_id, changed_at, reason
                    ) VALUES ($1, $2, $3, $4, $5, now(), $6)
                    """,
                    hist_id, unit_id, current["status"], new_status, actor_id, "Updated via Unit Edit"
                )
            await AuditService.record(
                conn, "UNIT", unit_id, "UPDATE", user_id=actor_id,
                old_val=dict(current), new_val=payload_dict
            )

    row = await conn.fetchrow(f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1", unit_id)
    return ResponseEnvelope(data=UnitOut(**dict(row)), meta=BaseMeta())

@router.delete("/units/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_unit(
    unit_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    await verify_management_delete_permission(conn, x_user_id)

    current = await conn.fetchrow("SELECT unit_id, unit_number FROM units WHERE unit_id = $1", unit_id)
    if not current:
        raise HTTPException(status_code=404, detail="Unit not found")

    reasons = []

    # 1. طلبات (Leads & Inquiries)
    leads_count = await conn.fetchval("SELECT count(*) FROM leads WHERE unit_id = $1", unit_id) or 0
    lead_units_count = await conn.fetchval("SELECT count(*) FROM lead_units WHERE unit_id = $1", unit_id) or 0
    total_leads = leads_count + lead_units_count
    if total_leads > 0:
        reasons.append(f"{total_leads} طلب عميل مرتبط")

    # 2. فرص بيعية وصفقات (Opportunities, Offers, Reservations, Invoices)
    opp_units = await conn.fetchval("SELECT count(*) FROM opportunity_units WHERE unit_id = $1", unit_id) or 0
    offers_cnt = await conn.fetchval("SELECT count(*) FROM offers WHERE unit_id = $1", unit_id) or 0
    res_cnt = await conn.fetchval("SELECT count(*) FROM reservations WHERE unit_id = $1", unit_id) or 0
    inv_cnt = await conn.fetchval("SELECT count(*) FROM invoices WHERE unit_id = $1", unit_id) or 0
    deals_total = opp_units + offers_cnt + res_cnt + inv_cnt
    if deals_total > 0:
        reasons.append(f"{deals_total} صفقة/عرض/حجز بيعي مرتبط")

    # 3. إدارة أصول وعقود تشغيلية وصيانة (Tenancies, Maintenance, Managed Units)
    tenancies_cnt = await conn.fetchval("SELECT count(*) FROM tenancies WHERE unit_id = $1", unit_id) or 0
    tickets_cnt = await conn.fetchval("SELECT count(*) FROM maintenance_tickets WHERE unit_id = $1", unit_id) or 0
    managed_cnt = await conn.fetchval("SELECT count(*) FROM managed_units WHERE unit_id = $1", unit_id) or 0
    pm_total = tenancies_cnt + tickets_cnt + managed_cnt
    if pm_total > 0:
        reasons.append(f"{pm_total} سجل إدارة أصول (عقود إيجار/بلاغات صيانة)")

    # 4. حملات دعائية وإعلانية (Campaigns & Listings)
    listings_cnt = await conn.fetchval("SELECT count(*) FROM listings WHERE unit_id = $1", unit_id) or 0
    camps_cnt = await conn.fetchval("SELECT count(*) FROM campaigns WHERE target_property_id = $1", unit_id) or 0
    mkt_total = listings_cnt + camps_cnt
    if mkt_total > 0:
        reasons.append(f"{mkt_total} إعلان/حملة تسويقية نشطة")

    # 5. مستندات وفحوصات رسمية مرتبطة
    docs_cnt = await conn.fetchval("SELECT count(*) FROM documents WHERE unit_id = $1", unit_id) or 0
    if docs_cnt > 0:
        reasons.append(f"{docs_cnt} وثيقة مؤرشفة")

    if reasons:
        msg_ar = f"لا يمكن حذف الوحدة العقارية '{current['unit_number']}' لأنها مرتبطة بالعمليات التالية: {', '.join(reasons)}. يرجى فك الارتباط أو إنهاء المعاملات قبل الحذف."
        raise HTTPException(status_code=400, detail=msg_ar)

    # Safe deletion: remove auxiliary history/media records
    await conn.execute("DELETE FROM property_media WHERE unit_id = $1", unit_id)
    await conn.execute("DELETE FROM unit_status_history WHERE unit_id = $1", unit_id)
    await conn.execute("DELETE FROM units WHERE unit_id = $1", unit_id)


