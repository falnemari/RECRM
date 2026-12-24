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
from app.services.deed_sync_service import sync_document_from_deed
from app.services.pmc_scope_service import (
    adopt_building_into_active_project_pmcs,
    adopt_unit_into_active_pmcs,
)
from app.schemas.properties import (
    ProjectOut, UnitOut, UnitStatusUpdate, UnitCreateIn, UnitUpdateIn,
    BuildingOut, ProjectCreateIn, BuildingCreateIn, ProjectUpdateIn, BuildingUpdateIn,
    UnitStatusHistoryOut, PropertyMediaOut,
    AssetOwnershipIn, AssetOwnershipOut, AssetDeedIn, AssetDeedOut,
)

router = APIRouter(tags=["Properties & Inventory"])

_AR_FLOOR_ORDINALS = {
    1: "الأول",
    2: "الثاني",
    3: "الثالث",
    4: "الرابع",
    5: "الخامس",
    6: "السادس",
    7: "السابع",
    8: "الثامن",
    9: "التاسع",
    10: "العاشر",
}
_EN_FLOOR_ORDINALS = {
    1: "1st",
    2: "2nd",
    3: "3rd",
}


def compute_floor_label(
    floor_no: Optional[int],
    basements_count: Optional[int] = 0,
    has_ground_floor: Optional[bool] = True,
    upper_floors_count: Optional[int] = None,
    has_annex: Optional[bool] = False,
) -> Optional[str]:
    if floor_no is None:
        return None
    fno = int(floor_no)
    b_cnt = int(basements_count or 0)
    if fno < 0:
        idx = abs(fno)
        if b_cnt <= 1 and idx == 1:
            return "البدروم / القبو (B1)"
        ord_ar = _AR_FLOOR_ORDINALS.get(idx, str(idx))
        return f"البدروم {ord_ar} (B{idx})"
    if fno == 0:
        return "الدور الأرضي (G)"
    if has_annex and upper_floors_count is not None and fno == int(upper_floors_count) + 1:
        return "الملحق العلوي (Annex)"
    ord_ar = _AR_FLOOR_ORDINALS.get(fno)
    return f"الدور {ord_ar} ({fno})" if ord_ar else f"الدور ({fno})"


def compute_floor_label_en(
    floor_no: Optional[int],
    basements_count: Optional[int] = 0,
    upper_floors_count: Optional[int] = None,
    has_annex: Optional[bool] = False,
) -> Optional[str]:
    if floor_no is None:
        return None
    fno = int(floor_no)
    if fno < 0:
        idx = abs(fno)
        return f"Basement {idx} (B{idx})" if int(basements_count or 0) > 1 else "Basement (B1)"
    if fno == 0:
        return "Ground Floor (G)"
    if has_annex and upper_floors_count is not None and fno == int(upper_floors_count) + 1:
        return "Roof Annex (R)"
    ord_en = _EN_FLOOR_ORDINALS.get(fno, f"{fno}th")
    return f"{ord_en} Floor ({fno})"


def compute_building_floor_options(
    floors_count: Optional[int],
    basements_count: Optional[int] = 0,
    has_ground_floor: Optional[bool] = True,
    upper_floors_count: Optional[int] = None,
    has_annex: Optional[bool] = False,
) -> List[Dict[str, Any]]:
    b_cnt = max(0, int(basements_count or 0))
    has_g = True if has_ground_floor is None else bool(has_ground_floor)
    has_r = bool(has_annex)

    if upper_floors_count is not None:
        u_cnt = max(0, int(upper_floors_count))
    elif floors_count is not None:
        rem = int(floors_count) - b_cnt - (1 if has_g else 0) - (1 if has_r else 0)
        u_cnt = max(0, rem)
    else:
        return []

    opts: List[Dict[str, Any]] = []
    for b_idx in range(b_cnt, 0, -1):
        fl = -b_idx
        opts.append({
            "floor_no": fl,
            "code": f"B{b_idx}",
            "label_ar": compute_floor_label(fl, b_cnt, has_g, u_cnt, has_r),
            "label_en": compute_floor_label_en(fl, b_cnt, u_cnt, has_r),
        })
    if has_g:
        opts.append({
            "floor_no": 0,
            "code": "G",
            "label_ar": "الدور الأرضي (G)",
            "label_en": "Ground Floor (G)",
        })
    for fno in range(1, u_cnt + 1):
        opts.append({
            "floor_no": fno,
            "code": str(fno),
            "label_ar": compute_floor_label(fno, b_cnt, has_g, u_cnt, has_r),
            "label_en": compute_floor_label_en(fno, b_cnt, u_cnt, has_r),
        })
    if has_r:
        annex_fl = u_cnt + 1
        opts.append({
            "floor_no": annex_fl,
            "code": "R",
            "label_ar": "الملحق العلوي (Annex)",
            "label_en": "Roof Annex (R)",
        })
    return opts


def _build_project_out(row: Any) -> ProjectOut:
    d = dict(row)
    u_cnt = int(d.get("units_count") or 0)
    occ_cnt = int(d.get("rented_units_count") or 0) + int(d.get("sold_units_count") or 0)
    d["occupancy_rate"] = round((occ_cnt / u_cnt) * 100.0, 1) if u_cnt > 0 else 0.0
    return ProjectOut(**d)


def _build_building_out(row: Any) -> BuildingOut:
    d = dict(row)
    d["floor_options"] = compute_building_floor_options(
        floors_count=d.get("floors_count"),
        basements_count=d.get("basements_count"),
        has_ground_floor=d.get("has_ground_floor"),
        upper_floors_count=d.get("upper_floors_count"),
        has_annex=d.get("has_annex"),
    )
    u_cnt = int(d.get("units_count") or 0)
    occ_cnt = int(d.get("rented_units_count") or 0) + int(d.get("sold_units_count") or 0)
    d["occupancy_rate"] = round((occ_cnt / u_cnt) * 100.0, 1) if u_cnt > 0 else 0.0
    return BuildingOut(**d)


def _build_unit_out(row: Any) -> UnitOut:
    d = dict(row)
    b_base = d.pop("_b_basements", 0)
    b_gnd = d.pop("_b_ground", True)
    b_up = d.pop("_b_upper", None)
    b_annex = d.pop("_b_annex", False)
    if not d.get("floor_label") and d.get("floor_no") is not None:
        d["floor_label"] = compute_floor_label(
            d["floor_no"],
            basements_count=b_base,
            has_ground_floor=b_gnd,
            upper_floors_count=b_up,
            has_annex=b_annex,
        )
    return UnitOut(**d)


def _cust_sql(alias: str) -> str:
    return (
        f"CASE WHEN {alias}.customer_type = 'COMPANY' AND COALESCE(TRIM({alias}.company_name), '') <> '' "
        f"THEN {alias}.company_name "
        f"ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE({alias}.first_name, ''), ' ', COALESCE({alias}.last_name, ''))), ''), {alias}.company_name) END"
    )


UNIT_SELECT_QUERY = f"""
    SELECT 
        u.unit_id,
        u.building_id,
        b.building_code,
        b.name AS building_name,
        COALESCE(u.project_id, b.project_id) AS project_id,
        COALESCE(p_direct.name_ar, p_bld.name_ar) AS project_name_ar,
        COALESCE(p_direct.name_en, p_bld.name_en) AS project_name_en,
        COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) AS city_id,
        c.name_ar AS city_name_ar,
        c.name_en AS city_name_en,
        COALESCE(c.name_ar, c.name_en) AS city_name,
        COALESCE(u.district_name, b.district_name, p_direct.district_name, p_bld.district_name) AS district_name,
        u.unit_number,
        u.unit_name,
        u.description,
        u.floor_no,
        u.floor_label,
        b.basements_count AS _b_basements,
        b.has_ground_floor AS _b_ground,
        b.upper_floors_count AS _b_upper,
        b.has_annex AS _b_annex,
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
        u.owner_customer_id AS direct_owner_customer_id,
        COALESCE(u.owner_customer_id, b.owner_customer_id, p_direct.owner_customer_id, p_bld.owner_customer_id, p_direct.developer_customer_id, p_bld.developer_customer_id) AS owner_customer_id,
        {_cust_sql('oc')} AS owner_name,
        oc.mobile AS owner_mobile,
        COALESCE(u.developer_customer_id, b.developer_customer_id, p_direct.developer_customer_id, p_bld.developer_customer_id) AS developer_customer_id,
        {_cust_sql('devc')} AS developer_name,
        u.electricity_meter_no,
        u.water_meter_no,
        u.title_deed_number,
        u.civil_defense_license_no,
        u.civil_defense_license_expiry,
        u.health_license_no,
        u.health_license_expiry,
        COALESCE(u.furnishing_status, 'UNFURNISHED') AS furnishing_status,
        u.assigned_user_id,
        usr.full_name AS assigned_user_name,
        u.created_at,
        u.updated_at
    FROM units u
    LEFT JOIN buildings b ON u.building_id = b.building_id
    LEFT JOIN projects p_bld ON b.project_id = p_bld.project_id
    LEFT JOIN projects p_direct ON u.project_id = p_direct.project_id
    LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
    LEFT JOIN customers oc ON COALESCE(u.owner_customer_id, b.owner_customer_id, p_direct.owner_customer_id, p_bld.owner_customer_id, p_direct.developer_customer_id, p_bld.developer_customer_id) = oc.customer_id
    LEFT JOIN customers devc ON COALESCE(u.developer_customer_id, b.developer_customer_id, p_direct.developer_customer_id, p_bld.developer_customer_id) = devc.customer_id
    LEFT JOIN users usr ON u.assigned_user_id = usr.user_id
    LEFT JOIN cities c ON COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = c.city_id
"""

PROJECT_SELECT_BASE = f"""
    SELECT 
        p.project_id,
        p.organization_id,
        p.name_ar,
        p.name_en,
        p.project_code,
        COALESCE(p.project_type, 'MIXED_USE') AS project_type,
        p.owner_customer_id,
        {_cust_sql('own')} AS owner_name,
        p.city_id,
        p.district_name,
        p.developer_customer_id,
        {_cust_sql('dev')} AS developer_name,
        c.name_en AS city_name,
        c.name_ar AS city_name_ar,
        CAST(p.total_land_area_sqm AS FLOAT) AS total_land_area_sqm,
        CAST(p.total_built_up_area_sqm AS FLOAT) AS total_built_up_area_sqm,
        p.planned_buildings_count,
        p.planned_units_count,
        p.title_deed_number,
        p.wafi_license_number,
        p.building_permit_number,
        CAST(p.estimated_budget_sar AS FLOAT) AS estimated_budget_sar,
        CAST(p.expected_annual_yield_percent AS FLOAT) AS expected_annual_yield_percent,
        p.facilities_amenities,
        p.description_ar,
        p.status,
        p.start_date,
        p.completion_date,
        p.completion_date AS end_date,
        (SELECT COUNT(*) FROM buildings b WHERE b.project_id = p.project_id)::int AS buildings_count,
        (SELECT COUNT(*) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id))::int AS units_count,
        COALESCE((SELECT SUM(COALESCE(u.area_sqm, 0)) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id)), 0)::float AS registered_area_sqm,
        (SELECT COUNT(*) FROM units u WHERE (u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id)) AND u.status = 'AVAILABLE')::int AS available_units_count,
        (SELECT COUNT(*) FROM units u WHERE (u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id)) AND u.status = 'RENTED')::int AS rented_units_count,
        (SELECT COUNT(*) FROM units u WHERE (u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id)) AND u.status = 'SOLD')::int AS sold_units_count,
        COALESCE((SELECT SUM(COALESCE(u.rent_price, 0)) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b.building_id FROM buildings b WHERE b.project_id = p.project_id)), 0)::float AS expected_annual_rent_sar
    FROM projects p
    LEFT JOIN cities c ON p.city_id = c.city_id
    LEFT JOIN customers dev ON p.developer_customer_id = dev.customer_id
    LEFT JOIN customers own ON p.owner_customer_id = own.customer_id
"""

SINGLE_PROJECT_QUERY = f"""
    {PROJECT_SELECT_BASE}
    WHERE p.project_id = $1
"""

BUILDING_SELECT_BASE = f"""
    SELECT 
        b.building_id,
        b.project_id,
        p.name_ar AS project_name_ar,
        p.name_en AS project_name_en,
        COALESCE(b.city_id, p.city_id) AS city_id,
        c.name_en AS city_name,
        c.name_ar AS city_name_ar,
        COALESCE(b.district_name, p.district_name) AS district_name,
        COALESCE(b.owner_customer_id, p.owner_customer_id, p.developer_customer_id) AS owner_customer_id,
        {_cust_sql('own_c')} AS owner_name,
        COALESCE(b.developer_customer_id, p.developer_customer_id) AS developer_customer_id,
        {_cust_sql('dev_c')} AS developer_name,
        b.building_code,
        b.name AS building_name,
        COALESCE(b.building_type, 'MIXED_USE') AS building_type,
        COALESCE(b.status, 'ACTIVE') AS status,
        b.floors_count,
        COALESCE(b.basements_count, 0) AS basements_count,
        COALESCE(b.has_ground_floor, TRUE) AS has_ground_floor,
        b.upper_floors_count,
        COALESCE(b.has_annex, FALSE) AS has_annex,
        CAST(b.land_area_sqm AS FLOAT) AS land_area_sqm,
        CAST(b.total_built_area_sqm AS FLOAT) AS total_built_area_sqm,
        CAST(b.leasable_area_sqm AS FLOAT) AS leasable_area_sqm,
        b.planned_units_count,
        COALESCE(b.elevators_count, 0) AS elevators_count,
        COALESCE(b.parking_spaces_count, 0) AS parking_spaces_count,
        b.construction_year,
        COALESCE(b.electricity_meters_count, 0) AS electricity_meters_count,
        COALESCE(b.water_meters_count, 0) AS water_meters_count,
        b.title_deed_number,
        b.building_permit_number,
        CAST(b.asking_price_sar AS FLOAT) AS asking_price_sar,
        CAST(b.expected_annual_rent_sar AS FLOAT) AS expected_annual_rent_sar,
        CAST(COALESCE(b.annual_operating_expenses_sar, 0) AS FLOAT) AS annual_operating_expenses_sar,
        b.notes,
        (SELECT count(*) FROM units u WHERE u.building_id = b.building_id)::int AS units_count,
        COALESCE((SELECT SUM(COALESCE(u.area_sqm, 0)) FROM units u WHERE u.building_id = b.building_id), 0)::float AS registered_area_sqm,
        (SELECT count(*) FROM units u WHERE u.building_id = b.building_id AND u.status = 'AVAILABLE')::int AS available_units_count,
        (SELECT count(*) FROM units u WHERE u.building_id = b.building_id AND u.status = 'RENTED')::int AS rented_units_count,
        (SELECT count(*) FROM units u WHERE u.building_id = b.building_id AND u.status = 'SOLD')::int AS sold_units_count,
        COALESCE((SELECT SUM(COALESCE(u.rent_price, 0)) FROM units u WHERE u.building_id = b.building_id), 0)::float AS registered_rent_potential_sar
    FROM buildings b
    LEFT JOIN projects p ON b.project_id = p.project_id
    LEFT JOIN cities c ON COALESCE(b.city_id, p.city_id) = c.city_id
    LEFT JOIN customers own_c ON COALESCE(b.owner_customer_id, p.owner_customer_id, p.developer_customer_id) = own_c.customer_id
    LEFT JOIN customers dev_c ON COALESCE(b.developer_customer_id, p.developer_customer_id) = dev_c.customer_id
"""

SINGLE_BUILDING_QUERY = f"""
    {BUILDING_SELECT_BASE}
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
    page_size: int = Query(100, ge=1, le=500),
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
        conditions.append(
            f"(LOWER(p.name_ar) LIKE ${p_idx} OR LOWER(p.name_en) LIKE ${p_idx} OR LOWER(p.project_id) LIKE ${p_idx} "
            f"OR LOWER(COALESCE(p.project_code, '')) LIKE ${p_idx} OR LOWER(COALESCE(p.district_name, '')) LIKE ${p_idx} "
            f"OR LOWER(c.name_en) LIKE ${p_idx} OR LOWER(c.name_ar) LIKE ${p_idx})"
        )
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
        {PROJECT_SELECT_BASE}
        WHERE {where_clause}
        ORDER BY p.name_ar ASC, p.project_id ASC
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [_build_project_out(r) for r in rows]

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

    if payload.owner_customer_id:
        own_exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", payload.owner_customer_id)
        if not own_exists:
            raise HTTPException(status_code=400, detail="مالك المشروع المحدد غير موجود في قاعدة بيانات العملاء.")

    project_id = await get_next_id(conn, "projects", "project")
    completion_date = payload.completion_date or payload.end_date

    await conn.execute("""
        INSERT INTO projects (
            project_id, organization_id, name_ar, name_en, project_code, project_type,
            owner_customer_id, developer_customer_id, city_id, district_name, status,
            total_land_area_sqm, total_built_up_area_sqm, planned_buildings_count, planned_units_count,
            title_deed_number, wafi_license_number, building_permit_number,
            estimated_budget_sar, expected_annual_yield_percent, facilities_amenities, description_ar,
            start_date, completion_date
        ) VALUES (
            $1, $2, $3, $4, $5, $6,
            $7, $8, $9, $10, $11,
            $12, $13, $14, $15,
            $16, $17, $18,
            $19, $20, $21, $22,
            $23, $24
        )
    """, project_id, org_id, payload.name_ar.strip(), payload.name_en.strip(),
         payload.project_code, (payload.project_type or "MIXED_USE").upper(),
         payload.owner_customer_id, dev_id, payload.city_id, payload.district_name,
         (payload.status or "ACTIVE").upper(),
         payload.total_land_area_sqm, payload.total_built_up_area_sqm,
         payload.planned_buildings_count, payload.planned_units_count,
         payload.title_deed_number, payload.wafi_license_number, payload.building_permit_number,
         payload.estimated_budget_sar, payload.expected_annual_yield_percent,
         payload.facilities_amenities, payload.description_ar,
         payload.start_date, completion_date)

    row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
    return ResponseEnvelope(data=_build_project_out(row), meta=BaseMeta())

@router.get("/projects/{project_id}", response_model=ResponseEnvelope[ProjectOut])
async def get_project(project_id: str, conn: asyncpg.Connection = Depends(get_db)):
    row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    return ResponseEnvelope(data=_build_project_out(row), meta=BaseMeta())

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
        return ResponseEnvelope(data=_build_project_out(row), meta=BaseMeta())

    for fld, lbl in (("developer_customer_id", "المطور العقاري"), ("owner_customer_id", "مالك المشروع")):
        if fld in payload_dict and payload_dict[fld]:
            exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", payload_dict[fld])
            if not exists:
                raise HTTPException(status_code=400, detail=f"{lbl} المحدد غير موجود في قاعدة بيانات العملاء.")

    updates = []
    params = []
    p_idx = 1
    for k in (
        "name_ar", "name_en", "project_code", "project_type", "owner_customer_id",
        "city_id", "district_name", "status", "developer_customer_id",
        "total_land_area_sqm", "total_built_up_area_sqm", "planned_buildings_count", "planned_units_count",
        "title_deed_number", "wafi_license_number", "building_permit_number",
        "estimated_budget_sar", "expected_annual_yield_percent", "facilities_amenities", "description_ar",
        "start_date", "completion_date",
    ):
        if k in payload_dict:
            v = payload_dict[k]
            if k in ("status", "project_type") and isinstance(v, str):
                v = v.strip().upper()
            updates.append(f"{k} = ${p_idx}")
            params.append(v.strip() if isinstance(v, str) else v)
            p_idx += 1

    if updates:
        params.append(project_id)
        await conn.execute(f"UPDATE projects SET {', '.join(updates)} WHERE project_id = ${p_idx}", *params)

    row = await conn.fetchrow(SINGLE_PROJECT_QUERY, project_id)
    return ResponseEnvelope(data=_build_project_out(row), meta=BaseMeta())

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
    page_size: int = Query(50, ge=1, le=500),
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
        conditions.append(f"COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1
    elif city and city.strip():
        c_term = f"%{city.strip()}%"
        conditions.append(f"(COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = ${p_idx} OR c.name_ar ILIKE ${p_idx} OR c.name_en ILIKE ${p_idx} OR COALESCE(u.district_name, b.district_name, p_direct.district_name, p_bld.district_name) ILIKE ${p_idx})")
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
            COALESCE(u.unit_name, '') ILIKE ${p_idx} OR
            COALESCE(u.description, '') ILIKE ${p_idx} OR
            COALESCE(u.civil_defense_license_no, '') ILIKE ${p_idx} OR
            COALESCE(u.health_license_no, '') ILIKE ${p_idx} OR
            u.unit_id ILIKE ${p_idx} OR
            COALESCE(p_direct.name_en, p_bld.name_en) ILIKE ${p_idx} OR
            COALESCE(p_direct.name_ar, p_bld.name_ar) ILIKE ${p_idx} OR
            b.name ILIKE ${p_idx} OR
            b.building_code ILIKE ${p_idx} OR
            pt.name_ar ILIKE ${p_idx} OR
            pt.name_en ILIKE ${p_idx} OR
            pt.code ILIKE ${p_idx} OR
            c.name_ar ILIKE ${p_idx} OR
            c.name_en ILIKE ${p_idx} OR
            COALESCE(u.district_name, b.district_name, p_direct.district_name, p_bld.district_name, '') ILIKE ${p_idx} OR
            COALESCE(u.floor_label, '') ILIKE ${p_idx}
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
        LEFT JOIN cities c ON COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = c.city_id
        WHERE {where_clause}
    """
    total = await conn.fetchval(count_query, *params)

    query = f"""
        {UNIT_SELECT_QUERY}
        WHERE {where_clause}
        ORDER BY COALESCE(p_direct.name_en, p_bld.name_en, c.name_en), u.unit_number
        LIMIT ${p_idx} OFFSET ${p_idx + 1}
    """
    params.extend([page_size, offset])
    rows = await conn.fetch(query, *params)
    data = [_build_unit_out(r) for r in rows]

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
        conditions.append(f"COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1
    elif city and city.strip():
        conditions.append(f"(c.name_ar ILIKE ${p_idx} OR c.name_en ILIKE ${p_idx} OR COALESCE(u.district_name, b.district_name, p_direct.district_name, p_bld.district_name) ILIKE ${p_idx})")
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
            f"OR COALESCE(p_direct.name_en, p_bld.name_en) ILIKE ${p_idx} OR b.name ILIKE ${p_idx} "
            f"OR COALESCE(u.district_name, b.district_name, p_direct.district_name, p_bld.district_name, '') ILIKE ${p_idx})"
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
        LEFT JOIN cities c ON COALESCE(u.city_id, b.city_id, p_direct.city_id, p_bld.city_id) = c.city_id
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
        data=[_build_unit_out(r) for r in rows],
        meta=CollectionMeta(page=page, page_size=page_size, total=total or 0),
    )


@router.get("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
async def get_unit(unit_id: str, conn: asyncpg.Connection = Depends(get_db)):
    query = f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1"
    row = await conn.fetchrow(query, unit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Unit not found")
    return ResponseEnvelope(data=_build_unit_out(row), meta=BaseMeta())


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
        if new_st in ("RENTED", "SOLD"):
            from app.services.workflow_engine import WorkflowEngine
            await WorkflowEngine.auto_pause_listings_for_unit(conn, unit_id)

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
    return ResponseEnvelope(data=_build_unit_out(row), meta=BaseMeta())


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
MEDIA_BASE_ROOT = MEDIA_STORAGE_ROOT.parent
ALLOWED_MEDIA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".pdf", ".mp4"}
MAX_MEDIA_BYTES = 15 * 1024 * 1024

_MEDIA_LEVEL_META = {
    "UNIT": ("units", "unit_id", "مباشر للوحدة"),
    "BUILDING": ("buildings", "building_id", "موروث من المبنى"),
    "PROJECT": ("projects", "project_id", "موروث من المشروع"),
}


async def _ensure_media_asset_exists(conn: asyncpg.Connection, asset_level: str, asset_id: str) -> Dict[str, Optional[str]]:
    lvl = asset_level.upper()
    if lvl == "UNIT":
        r = await conn.fetchrow(
            "SELECT u.unit_id, u.building_id, COALESCE(u.project_id, b.project_id) AS project_id FROM units u LEFT JOIN buildings b ON u.building_id = b.building_id WHERE u.unit_id = $1",
            asset_id,
        )
        if not r:
            raise HTTPException(status_code=404, detail="Unit not found")
        return {"unit_id": r["unit_id"], "building_id": r["building_id"], "project_id": r["project_id"]}
    if lvl == "BUILDING":
        r = await conn.fetchrow("SELECT building_id, project_id FROM buildings WHERE building_id = $1", asset_id)
        if not r:
            raise HTTPException(status_code=404, detail="Building not found")
        return {"unit_id": None, "building_id": r["building_id"], "project_id": r["project_id"]}
    if lvl == "PROJECT":
        ok = await conn.fetchval("SELECT 1 FROM projects WHERE project_id = $1", asset_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Project not found")
        return {"unit_id": None, "building_id": None, "project_id": asset_id}
    raise HTTPException(status_code=400, detail=f"Unsupported asset_level '{asset_level}'")


async def _list_asset_media(
    conn: asyncpg.Connection,
    asset_level: str,
    asset_id: str,
    include_inherited: bool = True,
) -> List[PropertyMediaOut]:
    lvl = asset_level.upper()
    hier = await _ensure_media_asset_exists(conn, lvl, asset_id)

    if lvl == "PROJECT" or not include_inherited:
        _, col_name, _ = _MEDIA_LEVEL_META[lvl]
        rows = await conn.fetch(
            f"""
            SELECT media_id, unit_id, building_id, project_id, COALESCE(asset_level, $2) AS asset_level,
                   media_type, storage_uri, file_hash, sort_order, created_at
            FROM property_media
            WHERE {col_name} = $1 AND COALESCE(asset_level, $2) = $2
            ORDER BY sort_order ASC, created_at ASC
            """,
            asset_id, lvl,
        )
        lbl = "مباشر للمشروع" if lvl == "PROJECT" else ("مباشر للمبنى" if lvl == "BUILDING" else "مباشر للوحدة")
        return [PropertyMediaOut(**dict(r), is_inherited=False, source_label=lbl) for r in rows]

    if lvl == "BUILDING":
        rows = await conn.fetch(
            """
            SELECT media_id, unit_id, building_id, project_id, COALESCE(asset_level, 'BUILDING') AS asset_level,
                   media_type, storage_uri, file_hash, sort_order, created_at
            FROM property_media
            WHERE (building_id = $1 AND COALESCE(asset_level, 'BUILDING') = 'BUILDING')
               OR ($2::varchar IS NOT NULL AND project_id = $2 AND asset_level = 'PROJECT')
            ORDER BY CASE WHEN COALESCE(asset_level, 'BUILDING') = 'BUILDING' THEN 0 ELSE 1 END,
                     sort_order ASC, created_at ASC
            """,
            asset_id, hier["project_id"],
        )
        out = []
        for r in rows:
            d = dict(r)
            inh = d["asset_level"] != "BUILDING"
            out.append(PropertyMediaOut(**d, is_inherited=inh, source_label="موروث من المشروع" if inh else "مباشر للمبنى"))
        return out

    rows = await conn.fetch(
        """
        SELECT media_id, unit_id, building_id, project_id, COALESCE(asset_level, 'UNIT') AS asset_level,
               media_type, storage_uri, file_hash, sort_order, created_at
        FROM property_media
        WHERE (unit_id = $1 AND COALESCE(asset_level, 'UNIT') = 'UNIT')
           OR ($2::varchar IS NOT NULL AND building_id = $2 AND asset_level = 'BUILDING')
           OR ($3::varchar IS NOT NULL AND project_id = $3 AND asset_level = 'PROJECT')
        ORDER BY CASE COALESCE(asset_level, 'UNIT') WHEN 'UNIT' THEN 0 WHEN 'BUILDING' THEN 1 ELSE 2 END,
                 sort_order ASC, created_at ASC
        """,
        asset_id, hier["building_id"], hier["project_id"],
    )
    out = []
    for r in rows:
        d = dict(r)
        r_lvl = d["asset_level"]
        inh = r_lvl != "UNIT"
        lbl = "مباشر للوحدة" if r_lvl == "UNIT" else ("موروث من المبنى" if r_lvl == "BUILDING" else "موروث من المشروع")
        out.append(PropertyMediaOut(**d, is_inherited=inh, source_label=lbl))
    return out


async def _upload_asset_media(
    conn: asyncpg.Connection,
    request: Request,
    asset_level: str,
    asset_id: str,
    x_user_id: Optional[str],
) -> PropertyMediaOut:
    lvl = asset_level.upper()
    hier = await _ensure_media_asset_exists(conn, lvl, asset_id)
    folder_sub, col_name, _ = _MEDIA_LEVEL_META[lvl]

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

        asset_dir = MEDIA_BASE_ROOT / folder_sub / asset_id
        asset_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{file_hash[:12]}{ext}"
        (asset_dir / safe_name).write_bytes(raw_bytes)
        resolved_uri = f"/ui/media/{folder_sub}/{asset_id}/{safe_name}"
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
        file_hash = hashlib.sha256(f"{lvl}:{asset_id}:{resolved_uri}".encode("utf-8")).hexdigest()
        dup = await conn.fetchval("SELECT media_id FROM property_media WHERE file_hash = $1", file_hash)
        if dup:
            raise HTTPException(status_code=409, detail=f"Media URI already attached ({dup}).")

    if sort_order is None:
        max_order = await conn.fetchval(
            f"SELECT COALESCE(MAX(sort_order), 0) FROM property_media WHERE {col_name} = $1 AND COALESCE(asset_level, $2) = $2",
            asset_id, lvl,
        )
        sort_order = int(max_order or 0) + 1

    media_id = await get_next_id(conn, "property_media", "media")
    await conn.execute(
        """
        INSERT INTO property_media (media_id, unit_id, building_id, project_id, asset_level, media_type, storage_uri, file_hash, sort_order, created_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, now())
        """,
        media_id,
        hier["unit_id"] if lvl == "UNIT" else None,
        hier["building_id"] if lvl == "BUILDING" else None,
        hier["project_id"] if lvl == "PROJECT" else None,
        lvl,
        resolved_type,
        resolved_uri,
        file_hash,
        int(sort_order),
    )
    row = await conn.fetchrow(
        "SELECT media_id, unit_id, building_id, project_id, asset_level, media_type, storage_uri, file_hash, sort_order, created_at FROM property_media WHERE media_id = $1",
        media_id,
    )
    await AuditService.record(conn, "PROPERTY_MEDIA", media_id, "CREATE", user_id=x_user_id, new_val=dict(row))
    lbl = "مباشر للوحدة" if lvl == "UNIT" else ("مباشر للمبنى" if lvl == "BUILDING" else "مباشر للمشروع")
    return PropertyMediaOut(**dict(row), is_inherited=False, source_label=lbl)


async def _delete_asset_media(
    conn: asyncpg.Connection,
    asset_level: str,
    asset_id: str,
    media_id: str,
    x_user_id: Optional[str],
) -> Dict[str, Any]:
    lvl = asset_level.upper()
    _, col_name, _ = _MEDIA_LEVEL_META[lvl]
    cur = await conn.fetchrow(
        f"SELECT * FROM property_media WHERE media_id = $1 AND {col_name} = $2 AND COALESCE(asset_level, $3) = $3",
        media_id, asset_id, lvl,
    )
    if not cur:
        raise HTTPException(status_code=404, detail="Media item not found for this asset")
    await conn.execute("DELETE FROM property_media WHERE media_id = $1", media_id)
    uri = cur["storage_uri"] or ""
    if uri.startswith("/ui/media/"):
        rel = uri[len("/ui/media/"):]
        fp = MEDIA_BASE_ROOT / rel
        if fp.is_file():
            try:
                fp.unlink()
            except Exception:
                pass
    await AuditService.record(conn, "PROPERTY_MEDIA", media_id, "DELETE", user_id=x_user_id, old_val=dict(cur))
    return {"media_id": media_id, "asset_level": lvl, "asset_id": asset_id, "unit_id": cur["unit_id"], "deleted": True}


@router.get("/units/{unit_id}/media", response_model=CollectionEnvelope[PropertyMediaOut])
async def list_unit_media(
    unit_id: str,
    include_inherited: bool = Query(True),
    conn: asyncpg.Connection = Depends(get_db),
):
    items = await _list_asset_media(conn, "UNIT", unit_id, include_inherited=include_inherited)
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=len(items), total=len(items)))


@router.post("/units/{unit_id}/media", response_model=ResponseEnvelope[PropertyMediaOut], status_code=status.HTTP_201_CREATED)
async def upload_unit_media(
    unit_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    out = await _upload_asset_media(conn, request, "UNIT", unit_id, x_user_id)
    return ResponseEnvelope(data=out, meta=BaseMeta())


@router.delete("/units/{unit_id}/media/{media_id}", response_model=ResponseEnvelope[Dict[str, Any]])
async def delete_unit_media(
    unit_id: str,
    media_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    res = await _delete_asset_media(conn, "UNIT", unit_id, media_id, x_user_id)
    return ResponseEnvelope(data=res, meta=BaseMeta())


@router.get("/buildings/{building_id}/media", response_model=CollectionEnvelope[PropertyMediaOut])
async def list_building_media(
    building_id: str,
    include_inherited: bool = Query(True),
    conn: asyncpg.Connection = Depends(get_db),
):
    items = await _list_asset_media(conn, "BUILDING", building_id, include_inherited=include_inherited)
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=len(items), total=len(items)))


@router.post("/buildings/{building_id}/media", response_model=ResponseEnvelope[PropertyMediaOut], status_code=status.HTTP_201_CREATED)
async def upload_building_media(
    building_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    out = await _upload_asset_media(conn, request, "BUILDING", building_id, x_user_id)
    return ResponseEnvelope(data=out, meta=BaseMeta())


@router.delete("/buildings/{building_id}/media/{media_id}", response_model=ResponseEnvelope[Dict[str, Any]])
async def delete_building_media(
    building_id: str,
    media_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    res = await _delete_asset_media(conn, "BUILDING", building_id, media_id, x_user_id)
    return ResponseEnvelope(data=res, meta=BaseMeta())


@router.get("/projects/{project_id}/media", response_model=CollectionEnvelope[PropertyMediaOut])
async def list_project_media(project_id: str, conn: asyncpg.Connection = Depends(get_db)):
    items = await _list_asset_media(conn, "PROJECT", project_id, include_inherited=False)
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=len(items), total=len(items)))


@router.post("/projects/{project_id}/media", response_model=ResponseEnvelope[PropertyMediaOut], status_code=status.HTTP_201_CREATED)
async def upload_project_media(
    project_id: str,
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    out = await _upload_asset_media(conn, request, "PROJECT", project_id, x_user_id)
    return ResponseEnvelope(data=out, meta=BaseMeta())


@router.delete("/projects/{project_id}/media/{media_id}", response_model=ResponseEnvelope[Dict[str, Any]])
async def delete_project_media(
    project_id: str,
    media_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    res = await _delete_asset_media(conn, "PROJECT", project_id, media_id, x_user_id)
    return ResponseEnvelope(data=res, meta=BaseMeta())

@router.get("/buildings", response_model=CollectionEnvelope[BuildingOut])
async def list_buildings(
    project_id: Optional[str] = None,
    city_id: Optional[str] = None,
    search: Optional[str] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    conditions = ["1=1"]
    params = []
    p_idx = 1

    if project_id and project_id.strip():
        if project_id.strip().upper() == "__STANDALONE__":
            conditions.append("b.project_id IS NULL")
        else:
            conditions.append(f"b.project_id = ${p_idx}")
            params.append(project_id.strip())
            p_idx += 1

    if city_id and city_id.strip():
        conditions.append(f"COALESCE(b.city_id, p.city_id) = ${p_idx}")
        params.append(city_id.strip())
        p_idx += 1

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        conditions.append(
            f"(LOWER(b.building_code) LIKE ${p_idx} OR LOWER(COALESCE(b.name, '')) LIKE ${p_idx} "
            f"OR LOWER(b.building_id) LIKE ${p_idx} OR LOWER(COALESCE(p.name_ar, '')) LIKE ${p_idx} "
            f"OR LOWER(COALESCE(p.name_en, '')) LIKE ${p_idx} OR LOWER(COALESCE(b.district_name, p.district_name, '')) LIKE ${p_idx})"
        )
        params.append(term)
        p_idx += 1

    where_clause = " AND ".join(conditions)

    query = f"""
        {BUILDING_SELECT_BASE}
        WHERE {where_clause}
        ORDER BY b.building_code ASC
    """
    rows = await conn.fetch(query, *params)
    data = [_build_building_out(r) for r in rows]
    return CollectionEnvelope(
        data=data,
        meta=CollectionMeta(page=1, page_size=len(data), total=len(data))
    )

@router.post("/buildings", response_model=ResponseEnvelope[BuildingOut], status_code=status.HTTP_201_CREATED)
async def create_building(payload: BuildingCreateIn, conn: asyncpg.Connection = Depends(get_db)):
    prj = None
    if payload.project_id:
        prj = await conn.fetchrow(
            "SELECT project_id, city_id, district_name, owner_customer_id, developer_customer_id FROM projects WHERE project_id = $1",
            payload.project_id
        )
        if not prj:
            raise HTTPException(status_code=400, detail="Invalid project_id: project does not exist.")
    elif not payload.city_id:
        raise HTTPException(status_code=400, detail="يرجى تحديد المدينة للمبنى المستقل في حال عدم ربطه بمشروع عقاري.")

    eff_city_id = payload.city_id or (prj["city_id"] if prj else None)
    eff_district = payload.district_name or (prj["district_name"] if prj else None)
    eff_dev_id = payload.developer_customer_id or (prj["developer_customer_id"] if prj else None)
    eff_owner_id = payload.owner_customer_id or (prj["owner_customer_id"] if prj and prj["owner_customer_id"] else (prj["developer_customer_id"] if prj else None))

    for cid, label in ((eff_owner_id, "مالك المبنى"), (eff_dev_id, "المطور العقاري")):
        if cid:
            exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", cid)
            if not exists:
                raise HTTPException(status_code=400, detail=f"{label} المحدد ({cid}) غير موجود في سجل العملاء.")

    # Duplicate building_code check (within project, or among standalone buildings in the same city)
    if payload.project_id:
        existing = await conn.fetchval(
            "SELECT building_id FROM buildings WHERE project_id = $1 AND LOWER(TRIM(building_code)) = LOWER(TRIM($2))",
            payload.project_id, payload.building_code
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Building code '{payload.building_code}' already exists in this project.")
    else:
        existing = await conn.fetchval(
            "SELECT building_id FROM buildings WHERE project_id IS NULL AND COALESCE(city_id, '') = COALESCE($1, '') AND LOWER(TRIM(building_code)) = LOWER(TRIM($2))",
            eff_city_id, payload.building_code
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رمز المبنى '{payload.building_code}' مسجل مسبقاً كمبنى مستقل في هذه المدينة.")

    b_cnt = max(0, int(payload.basements_count or 0))
    has_g = True if payload.has_ground_floor is None else bool(payload.has_ground_floor)
    has_r = False if payload.has_annex is None else bool(payload.has_annex)
    u_cnt = payload.upper_floors_count

    if u_cnt is not None:
        u_cnt = max(0, int(u_cnt))
        eff_floors_count = b_cnt + (1 if has_g else 0) + u_cnt + (1 if has_r else 0)
    else:
        eff_floors_count = payload.floors_count

    building_id = await get_next_id(conn, "buildings", "building")
    await conn.execute("""
        INSERT INTO buildings (
            building_id, project_id, city_id, district_name, owner_customer_id, developer_customer_id,
            building_code, name, building_type, status,
            floors_count, basements_count, has_ground_floor, upper_floors_count, has_annex,
            land_area_sqm, total_built_area_sqm, leasable_area_sqm, planned_units_count,
            elevators_count, parking_spaces_count, construction_year, electricity_meters_count, water_meters_count,
            title_deed_number, building_permit_number, asking_price_sar, expected_annual_rent_sar,
            annual_operating_expenses_sar, notes
        ) VALUES (
            $1, $2, $3, $4, $5, $6,
            $7, $8, $9, $10,
            $11, $12, $13, $14, $15,
            $16, $17, $18, $19,
            $20, $21, $22, $23, $24,
            $25, $26, $27, $28,
            $29, $30
        )
    """, building_id, payload.project_id, eff_city_id, eff_district, eff_owner_id, eff_dev_id,
         payload.building_code.strip(), payload.name.strip() if payload.name else None,
         (payload.building_type or "MIXED_USE").upper(), (payload.status or "ACTIVE").upper(),
         eff_floors_count, b_cnt, has_g, u_cnt, has_r,
         payload.land_area_sqm, payload.total_built_area_sqm, payload.leasable_area_sqm, payload.planned_units_count,
         payload.elevators_count or 0, payload.parking_spaces_count or 0, payload.construction_year,
         payload.electricity_meters_count or 0, payload.water_meters_count or 0,
         payload.title_deed_number, payload.building_permit_number, payload.asking_price_sar,
         payload.expected_annual_rent_sar, payload.annual_operating_expenses_sar or 0.0, payload.notes)

    if payload.project_id:
        await adopt_building_into_active_project_pmcs(conn, building_id, payload.project_id)

    row = await conn.fetchrow(SINGLE_BUILDING_QUERY, building_id)
    return ResponseEnvelope(data=_build_building_out(row), meta=BaseMeta())

@router.get("/buildings/{building_id}", response_model=ResponseEnvelope[BuildingOut])
async def get_building(building_id: str, conn: asyncpg.Connection = Depends(get_db)):
    row = await conn.fetchrow(SINGLE_BUILDING_QUERY, building_id)
    if not row:
        raise HTTPException(status_code=404, detail="Building not found")
    return ResponseEnvelope(data=_build_building_out(row), meta=BaseMeta())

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

    prj = None
    if target_prj_id:
        prj = await conn.fetchrow(
            "SELECT project_id, city_id, district_name, owner_customer_id, developer_customer_id FROM projects WHERE project_id = $1",
            target_prj_id
        )
        if not prj:
            raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")
        if "owner_customer_id" not in payload_dict and not current["owner_customer_id"]:
            inh_owner = prj["owner_customer_id"] or prj["developer_customer_id"]
            if inh_owner:
                payload_dict["owner_customer_id"] = inh_owner

    target_city_id = payload.city_id if "city_id" in payload_dict else (current["city_id"] or (prj["city_id"] if prj else None))
    if not target_prj_id and not target_city_id:
        raise HTTPException(status_code=400, detail="يرجى تحديد المدينة للمبنى المستقل في حال عدم ربطه بمشروع عقاري.")

    # Duplicate code check
    if target_prj_id:
        existing = await conn.fetchval(
            "SELECT building_id FROM buildings WHERE project_id = $1 AND LOWER(TRIM(building_code)) = LOWER(TRIM($2)) AND building_id != $3",
            target_prj_id, target_code, building_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Building code '{target_code}' already exists in this project.")
    else:
        existing = await conn.fetchval(
            "SELECT building_id FROM buildings WHERE project_id IS NULL AND COALESCE(city_id, '') = COALESCE($1, '') AND LOWER(TRIM(building_code)) = LOWER(TRIM($2)) AND building_id != $3",
            target_city_id, target_code, building_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رمز المبنى '{target_code}' مسجل مسبقاً كمبنى مستقل في هذه المدينة.")

    for fld, lbl in (("owner_customer_id", "مالك المبنى"), ("developer_customer_id", "المطور العقاري")):
        if fld in payload_dict and payload_dict[fld]:
            exists = await conn.fetchval("SELECT customer_id FROM customers WHERE customer_id = $1", payload_dict[fld])
            if not exists:
                raise HTTPException(status_code=400, detail=f"{lbl} المحدد غير موجود في سجل العملاء.")

    breakdown_touched = any(k in payload_dict for k in ("basements_count", "has_ground_floor", "upper_floors_count", "has_annex"))
    eff_b_cnt = payload.basements_count if "basements_count" in payload_dict else (current["basements_count"] or 0)
    eff_has_g = payload.has_ground_floor if "has_ground_floor" in payload_dict else (True if current["has_ground_floor"] is None else current["has_ground_floor"])
    eff_u_cnt = payload.upper_floors_count if "upper_floors_count" in payload_dict else current["upper_floors_count"]
    eff_has_r = payload.has_annex if "has_annex" in payload_dict else (current["has_annex"] or False)

    if breakdown_touched and eff_u_cnt is not None and "floors_count" not in payload_dict:
        payload_dict["floors_count"] = max(0, int(eff_b_cnt or 0)) + (1 if eff_has_g else 0) + max(0, int(eff_u_cnt)) + (1 if eff_has_r else 0)

    updates = []
    params = []
    p_idx = 1
    for k in (
        "project_id", "city_id", "district_name", "owner_customer_id", "developer_customer_id",
        "building_code", "name", "building_type", "status",
        "floors_count", "basements_count", "has_ground_floor", "upper_floors_count", "has_annex",
        "land_area_sqm", "total_built_area_sqm", "leasable_area_sqm", "planned_units_count",
        "elevators_count", "parking_spaces_count", "construction_year",
        "electricity_meters_count", "water_meters_count",
        "title_deed_number", "building_permit_number",
        "asking_price_sar", "expected_annual_rent_sar", "annual_operating_expenses_sar", "notes",
    ):
        if k in payload_dict:
            v = payload_dict[k]
            if k in ("building_type", "status") and isinstance(v, str):
                v = v.strip().upper()
            updates.append(f"{k} = ${p_idx}")
            params.append(v.strip() if isinstance(v, str) else v)
            p_idx += 1

    if updates:
        params.append(building_id)
        await conn.execute(f"UPDATE buildings SET {', '.join(updates)} WHERE building_id = ${p_idx}", *params)

    if target_prj_id:
        await adopt_building_into_active_project_pmcs(conn, building_id, target_prj_id)

    # If floors_count changed, sync units belonging to this building
    new_fc = payload_dict.get("floors_count")
    if new_fc is not None:
        await conn.execute("UPDATE units SET total_floors = $1 WHERE building_id = $2", new_fc, building_id)

    row = await conn.fetchrow(SINGLE_BUILDING_QUERY, building_id)
    return ResponseEnvelope(data=_build_building_out(row), meta=BaseMeta())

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
        bld = await conn.fetchrow(
            "SELECT building_id, floors_count, basements_count, has_ground_floor, upper_floors_count, has_annex FROM buildings WHERE building_id = $1",
            building_id
        )
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        
        bld_floors = bld["floors_count"]
        b_cnt = int(bld["basements_count"] or 0)
        has_g = True if bld["has_ground_floor"] is None else bool(bld["has_ground_floor"])
        u_cnt = bld["upper_floors_count"]
        has_r = bool(bld["has_annex"])

        if u_cnt is not None:
            min_allowed_floor = -b_cnt
            max_allowed_floor = int(u_cnt) + (1 if has_r else 0)
        else:
            min_allowed_floor = -max(b_cnt, 3)
            max_allowed_floor = bld_floors

        if eff_floor_no is not None:
            if eff_floor_no < min_allowed_floor:
                raise HTTPException(
                    status_code=400,
                    detail=f"رقم طابق البدروم ({eff_floor_no}) لا يمكن أن يتجاوز أدوار البدروم المعتمدة في المبنى ({b_cnt})."
                )
            if u_cnt is not None and not has_g and eff_floor_no == 0:
                raise HTTPException(
                    status_code=400,
                    detail="المبنى المحدد لا يتضمن دوراً أرضياً (0)."
                )

        is_villa_in_bld = (code == "VILLA" or "فيلا" in name_ar or "فلة" in name_ar or code == "DUPLEX" or "دوبلكس" in name_ar) and bool(building_id)
        if is_villa_in_bld:
            # Villa in building: multiple floors starting at floor_no
            eff_total_floors = total_floors or 1
            if eff_floor_no is not None and max_allowed_floor is not None:
                span_end = eff_floor_no + eff_total_floors - 1
                if span_end > max_allowed_floor:
                    raise HTTPException(
                        status_code=400,
                        detail=f"طوابق الفيلا/الدوبلكس في العمارة (تبدأ من الطابق {eff_floor_no} لتمتد {eff_total_floors} طوابق حتى الطابق {span_end}) لا يمكن أن تتجاوز أعلى طابق في المبنى ({max_allowed_floor})."
                    )
        else:
            if bld_floors is not None:
                eff_total_floors = bld_floors
                if eff_floor_no is not None and max_allowed_floor is not None and eff_floor_no > max_allowed_floor:
                    raise HTTPException(
                        status_code=400,
                        detail=f"رقم الطابق ({eff_floor_no}) لا يمكن أن يتجاوز أعلى طابق معتمد في المبنى ({max_allowed_floor})."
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
    effective_city_id = payload.city_id
    effective_district = payload.district_name
    effective_owner_id = payload.owner_customer_id
    effective_dev_id = payload.developer_customer_id

    bld = None
    prj = None

    # 1. If building provided, verify it exists and inherit project/city/district/owner/developer
    if effective_building_id:
        bld = await conn.fetchrow(
            """
            SELECT building_id, project_id, city_id, district_name, owner_customer_id, developer_customer_id,
                   floors_count, basements_count, has_ground_floor, upper_floors_count, has_annex
            FROM buildings WHERE building_id = $1
            """,
            effective_building_id
        )
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        if not effective_project_id:
            effective_project_id = bld["project_id"]
        if effective_project_id:
            prj = await conn.fetchrow(
                "SELECT project_id, city_id, district_name, owner_customer_id, developer_customer_id FROM projects WHERE project_id = $1",
                effective_project_id
            )

        effective_city_id = effective_city_id or bld["city_id"] or (prj["city_id"] if prj else None)
        effective_district = effective_district or bld["district_name"] or (prj["district_name"] if prj else None)
        effective_owner_id = effective_owner_id or bld["owner_customer_id"] or (prj["owner_customer_id"] if prj else None) or (prj["developer_customer_id"] if prj else None)
        effective_dev_id = effective_dev_id or bld["developer_customer_id"] or (prj["developer_customer_id"] if prj else None)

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

        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE building_id = $1 AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2))",
            effective_building_id, payload.unit_number
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Unit number '{payload.unit_number}' already exists in this building.")
    else:
        # 2. Unit without Building (either directly under a Project, or a Standalone Unit in a City & District)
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

        if effective_project_id:
            prj = await conn.fetchrow(
                "SELECT project_id, city_id, district_name, owner_customer_id, developer_customer_id FROM projects WHERE project_id = $1",
                effective_project_id
            )
            if not prj:
                raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")
            effective_city_id = effective_city_id or prj["city_id"]
            effective_district = effective_district or prj["district_name"]
            effective_owner_id = effective_owner_id or prj["owner_customer_id"] or prj["developer_customer_id"]
            effective_dev_id = effective_dev_id or prj["developer_customer_id"]

            existing = await conn.fetchval(
                "SELECT unit_id FROM units WHERE project_id = $1 AND building_id IS NULL AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2))",
                effective_project_id, payload.unit_number
            )
            if existing:
                raise HTTPException(status_code=409, detail=f"رقم الوحدة/القطعة '{payload.unit_number}' مسجل مسبقاً في هذا المشروع.")
        else:
            # Pure Standalone Unit (no Project and no Building) -> require City
            if not effective_city_id:
                raise HTTPException(
                    status_code=400,
                    detail="يرجى تحديد المدينة للوحدة العقارية المستقلة في حال عدم ربطها بمشروع أو مبنى."
                )
            city_ok = await conn.fetchval("SELECT city_id FROM cities WHERE city_id = $1", effective_city_id)
            if not city_ok:
                raise HTTPException(status_code=400, detail=f"المدينة المحددة '{effective_city_id}' غير موجودة.")

            existing = await conn.fetchval(
                """
                SELECT unit_id FROM units
                WHERE project_id IS NULL AND building_id IS NULL
                  AND city_id = $1
                  AND COALESCE(LOWER(TRIM(district_name)), '') = COALESCE(LOWER(TRIM($2)), '')
                  AND LOWER(TRIM(unit_number)) = LOWER(TRIM($3))
                """,
                effective_city_id, effective_district, payload.unit_number
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=f"رقم الوحدة العقارية المستقلة '{payload.unit_number}' مسجل مسبقاً في نفس المدينة والحي."
                )

    for cid, label in ((effective_owner_id, "المالك"), (effective_dev_id, "المطور العقاري")):
        if cid:
            cust = await conn.fetchrow("SELECT customer_id FROM customers WHERE customer_id = $1", cid)
            if not cust:
                raise HTTPException(status_code=400, detail=f"Customer '{cid}' ({label}) not found.")

    if payload.assigned_user_id:
        u = await conn.fetchrow("SELECT user_id FROM users WHERE user_id = $1", payload.assigned_user_id)
        if not u:
            raise HTTPException(status_code=400, detail=f"User '{payload.assigned_user_id}' not found.")

    effective_floor_label = payload.floor_label or compute_floor_label(
        effective_floor_no,
        basements_count=bld["basements_count"] if bld else 0,
        has_ground_floor=bld["has_ground_floor"] if bld else True,
        upper_floors_count=bld["upper_floors_count"] if bld else None,
        has_annex=bld["has_annex"] if bld else False,
    )

    unit_id = await get_next_id(conn, "units", "unit")
    st = (payload.status or "AVAILABLE").upper()
    lp = (payload.listing_purpose or "ALL").upper()

    await conn.execute("""
        INSERT INTO units (
            unit_id, project_id, building_id, city_id, district_name, unit_number, unit_name, description, property_type_id,
            floor_no, floor_label, total_floors,
            area_sqm, bedrooms, bathrooms, parking_spaces, orientation,
            asking_price, rent_price, annual_operating_expenses, annual_vacancy_rate, investment_notes,
            listing_purpose, status, owner_customer_id, developer_customer_id, assigned_user_id,
            electricity_meter_no, water_meter_no, title_deed_number,
            civil_defense_license_no, civil_defense_license_expiry, health_license_no, health_license_expiry,
            furnishing_status
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9,
            $10, $11, $12,
            $13, $14, $15, $16, $17,
            $18, $19, $20, $21, $22,
            $23, $24, $25, $26, $27,
            $28, $29, $30,
            $31, $32, $33, $34,
            $35
        )
    """, unit_id, effective_project_id, effective_building_id, effective_city_id, effective_district,
         payload.unit_number.strip(), payload.unit_name, payload.description, payload.property_type_id,
         effective_floor_no, effective_floor_label, effective_total_floors,
         payload.area_sqm, effective_bedrooms, effective_bathrooms, payload.parking_spaces, payload.orientation,
         payload.asking_price, payload.rent_price, payload.annual_operating_expenses, payload.annual_vacancy_rate, payload.investment_notes,
         lp, st, effective_owner_id, effective_dev_id, payload.assigned_user_id,
         payload.electricity_meter_no, payload.water_meter_no, payload.title_deed_number,
         payload.civil_defense_license_no, payload.civil_defense_license_expiry,
         payload.health_license_no, payload.health_license_expiry,
         (payload.furnishing_status or "UNFURNISHED").upper()
    )

    if effective_building_id or effective_project_id:
        await adopt_unit_into_active_pmcs(conn, unit_id, effective_building_id, effective_project_id)

    row = await conn.fetchrow(f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1", unit_id)
    return ResponseEnvelope(data=_build_unit_out(row), meta=BaseMeta())

@router.put("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
@router.patch("/units/{unit_id}", response_model=ResponseEnvelope[UnitOut])
async def update_unit(
    unit_id: str,
    payload: UnitUpdateIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    current = await conn.fetchrow(
        "SELECT unit_id, building_id, project_id, city_id, district_name, unit_number, property_type_id, floor_no, floor_label, total_floors, bedrooms, bathrooms, status FROM units WHERE unit_id = $1",
        unit_id
    )
    if not current:
        raise HTTPException(status_code=404, detail="Unit not found")

    payload_dict = payload.model_dump(exclude_unset=True)

    target_bld_id = payload.building_id if "building_id" in payload_dict else current["building_id"]
    target_prj_id = payload.project_id if "project_id" in payload_dict else current["project_id"]
    target_city_id = payload.city_id if "city_id" in payload_dict else current["city_id"]
    target_district = payload.district_name if "district_name" in payload_dict else current["district_name"]

    bld = None
    prj = None
    if target_bld_id:
        bld = await conn.fetchrow(
            """
            SELECT building_id, project_id, city_id, district_name, floors_count,
                   basements_count, has_ground_floor, upper_floors_count, has_annex
            FROM buildings WHERE building_id = $1
            """,
            target_bld_id
        )
        if not bld:
            raise HTTPException(status_code=400, detail="Invalid building_id: building does not exist.")
        if not target_prj_id and "project_id" not in payload_dict:
            target_prj_id = bld["project_id"]
        elif not target_prj_id and bld["project_id"]:
            target_prj_id = bld["project_id"]
        if target_prj_id:
            prj = await conn.fetchrow("SELECT project_id, city_id, district_name FROM projects WHERE project_id = $1", target_prj_id)
        if not target_city_id:
            target_city_id = bld["city_id"] or (prj["city_id"] if prj else None)
    elif target_prj_id:
        prj = await conn.fetchrow("SELECT project_id, city_id, district_name FROM projects WHERE project_id = $1", target_prj_id)
        if not prj:
            raise HTTPException(status_code=400, detail="المشروع المحدد غير موجود.")
        if not target_city_id:
            target_city_id = prj["city_id"]
    else:
        if not target_city_id:
            raise HTTPException(status_code=400, detail="يرجى تحديد المدينة للوحدة العقارية المستقلة في حال عدم ربطها بمشروع أو مبنى.")
        city_ok = await conn.fetchval("SELECT city_id FROM cities WHERE city_id = $1", target_city_id)
        if not city_ok:
            raise HTTPException(status_code=400, detail=f"المدينة المحددة '{target_city_id}' غير موجودة.")

    check_num = payload.unit_number.strip() if payload.unit_number else current["unit_number"]
    if target_bld_id:
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE building_id = $1 AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2)) AND unit_id != $3",
            target_bld_id, check_num, unit_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"Unit number '{check_num}' already exists in this building.")
    elif target_prj_id:
        existing = await conn.fetchval(
            "SELECT unit_id FROM units WHERE project_id = $1 AND building_id IS NULL AND LOWER(TRIM(unit_number)) = LOWER(TRIM($2)) AND unit_id != $3",
            target_prj_id, check_num, unit_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رقم الوحدة/القطعة '{check_num}' مسجل مسبقاً في هذا المشروع.")
    else:
        existing = await conn.fetchval(
            """
            SELECT unit_id FROM units
            WHERE project_id IS NULL AND building_id IS NULL
              AND city_id = $1
              AND COALESCE(LOWER(TRIM(district_name)), '') = COALESCE(LOWER(TRIM($2)), '')
              AND LOWER(TRIM(unit_number)) = LOWER(TRIM($3))
              AND unit_id != $4
            """,
            target_city_id, target_district, check_num, unit_id
        )
        if existing:
            raise HTTPException(status_code=409, detail=f"رقم الوحدة العقارية المستقلة '{check_num}' مسجل مسبقاً في نفس المدينة والحي.")

    for cid in (payload.owner_customer_id, payload.developer_customer_id):
        if cid:
            cust = await conn.fetchrow("SELECT customer_id FROM customers WHERE customer_id = $1", cid)
            if not cust:
                raise HTTPException(status_code=400, detail=f"Customer '{cid}' not found.")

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

    eff_flabel = payload.floor_label if ("floor_label" in payload_dict and payload.floor_label) else compute_floor_label(
        eff_fno,
        basements_count=bld["basements_count"] if bld else 0,
        has_ground_floor=bld["has_ground_floor"] if bld else True,
        upper_floors_count=bld["upper_floors_count"] if bld else None,
        has_annex=bld["has_annex"] if bld else False,
    )

    updates = []
    params = []
    p_idx = 1

    field_map = {
        "project_id": target_prj_id,
        "building_id": target_bld_id,
        "city_id": target_city_id,
        "district_name": target_district,
        "unit_number": payload.unit_number.strip() if payload.unit_number else None,
        "unit_name": payload.unit_name,
        "description": payload.description,
        "property_type_id": target_pt_id,
        "floor_no": eff_fno,
        "floor_label": eff_flabel,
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
        "developer_customer_id": payload.developer_customer_id,
        "assigned_user_id": payload.assigned_user_id,
        "electricity_meter_no": payload.electricity_meter_no,
        "water_meter_no": payload.water_meter_no,
        "title_deed_number": payload.title_deed_number,
        "civil_defense_license_no": payload.civil_defense_license_no,
        "civil_defense_license_expiry": payload.civil_defense_license_expiry,
        "health_license_no": payload.health_license_no,
        "health_license_expiry": payload.health_license_expiry,
        "furnishing_status": payload.furnishing_status.upper() if payload.furnishing_status else None,
    }

    if "floor_no" in payload_dict or eff_fno != current["floor_no"]:
        payload_dict["floor_no"] = eff_fno
        payload_dict["floor_label"] = eff_flabel
    if "total_floors" in payload_dict or eff_tot_f != current["total_floors"]:
        payload_dict["total_floors"] = eff_tot_f
    if "bedrooms" in payload_dict or eff_beds != current["bedrooms"]:
        payload_dict["bedrooms"] = eff_beds
    if "bathrooms" in payload_dict or eff_baths != current["bathrooms"]:
        payload_dict["bathrooms"] = eff_baths

    # Ensure project_id / city_id are always synced
    if "project_id" in payload_dict or ("building_id" in payload_dict and target_prj_id != current["project_id"]):
        payload_dict["project_id"] = target_prj_id
    if target_city_id != current["city_id"]:
        payload_dict["city_id"] = target_city_id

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
                if new_status in ("RENTED", "SOLD"):
                    from app.services.workflow_engine import WorkflowEngine
                    await WorkflowEngine.auto_pause_listings_for_unit(conn, unit_id)
            await AuditService.record(
                conn, "UNIT", unit_id, "UPDATE", user_id=actor_id,
                old_val=dict(current), new_val=payload_dict
            )
            if target_bld_id or target_prj_id:
                await adopt_unit_into_active_pmcs(conn, unit_id, target_bld_id, target_prj_id)

    row = await conn.fetchrow(f"{UNIT_SELECT_QUERY} WHERE u.unit_id = $1", unit_id)
    return ResponseEnvelope(data=_build_unit_out(row), meta=BaseMeta())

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
    listings_cnt = await conn.fetchval(
        "SELECT count(DISTINCT l.listing_id) FROM listings l LEFT JOIN listing_units lu ON l.listing_id = lu.listing_id WHERE l.unit_id = $1 OR lu.unit_id = $1",
        unit_id,
    ) or 0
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


# =========================================================
# Multi-Owner / Legal Representatives & Multi-Deed Registry
# =========================================================

_ROLE_LABELS_AR = {
    "OWNER": "مالك أصيل",
    "CO_OWNER": "مالك شريك",
    "LEGAL_REPRESENTATIVE": "ممثل نظامي / مفوض",
    "AGENT_POA": "وكيل شرعي",
    "HEIR": "وريث مستحق",
    "TRUSTEE": "وصي / ناظر",
}


def _resolve_asset_scope_filter(project_id: Optional[str], building_id: Optional[str], unit_id: Optional[str]):
    if unit_id:
        return "unit_id", unit_id
    if building_id:
        return "building_id", building_id
    if project_id:
        return "project_id", project_id
    return None, None


async def _build_hierarchical_asset_where(
    conn: asyncpg.Connection,
    alias: str,
    project_id: Optional[str],
    building_id: Optional[str],
    unit_id: Optional[str],
    include_inherited: bool,
) -> tuple[str, list, Optional[str], Optional[str]]:
    """Builds SQL WHERE + ordering for direct and inherited asset deeds/ownerships."""
    pfx = f"{alias}." if alias else ""
    if unit_id:
        if include_inherited:
            u_parents = await conn.fetchrow(
                "SELECT u.building_id, COALESCE(u.project_id, b.project_id) AS eff_project_id FROM units u LEFT JOIN buildings b ON u.building_id = b.building_id WHERE u.unit_id = $1",
                unit_id,
            )
            bld_id = u_parents["building_id"] if u_parents else None
            prj_id = u_parents["eff_project_id"] if u_parents else None
            parts = [f"{pfx}unit_id = $1"]
            args = [unit_id]
            if bld_id:
                args.append(bld_id)
                parts.append(f"({pfx}building_id = ${len(args)} AND {pfx}unit_id IS NULL)")
            if prj_id:
                args.append(prj_id)
                parts.append(f"({pfx}project_id = ${len(args)} AND {pfx}building_id IS NULL AND {pfx}unit_id IS NULL)")
            return "(" + " OR ".join(parts) + ")", args, bld_id, prj_id
        return f"{pfx}unit_id = $1", [unit_id], None, None
    if building_id:
        if include_inherited:
            prj_id = await conn.fetchval("SELECT project_id FROM buildings WHERE building_id = $1", building_id)
            parts = [f"{pfx}building_id = $1"]
            args = [building_id]
            if prj_id:
                args.append(prj_id)
                parts.append(f"({pfx}project_id = ${len(args)} AND {pfx}building_id IS NULL AND {pfx}unit_id IS NULL)")
            return "(" + " OR ".join(parts) + ")", args, building_id, prj_id
        return f"{pfx}building_id = $1", [building_id], building_id, None
    if project_id:
        return f"{pfx}project_id = $1", [project_id], None, project_id
    return "1=1", [], None, None


def _annotate_asset_inheritance(d: dict, project_id: Optional[str], building_id: Optional[str], unit_id: Optional[str], parent_bld_id: Optional[str], parent_prj_id: Optional[str]) -> None:
    lvl = (d.get("asset_level") or "UNIT").upper()
    if unit_id:
        if d.get("unit_id") == unit_id:
            d["is_inherited"] = False
            d["source_label"] = "مباشر للوحدة"
        elif parent_bld_id and d.get("building_id") == parent_bld_id and not d.get("unit_id"):
            d["is_inherited"] = True
            d["source_label"] = "موروث من المبنى"
        elif parent_prj_id and d.get("project_id") == parent_prj_id and not d.get("building_id") and not d.get("unit_id"):
            d["is_inherited"] = True
            d["source_label"] = "موروث من المشروع"
        else:
            d["is_inherited"] = False
            d["source_label"] = "مباشر"
    elif building_id:
        if d.get("building_id") == building_id:
            d["is_inherited"] = False
            d["source_label"] = "مباشر للمبنى"
        elif parent_prj_id and d.get("project_id") == parent_prj_id and not d.get("building_id") and not d.get("unit_id"):
            d["is_inherited"] = True
            d["source_label"] = "موروث من المشروع"
        else:
            d["is_inherited"] = False
            d["source_label"] = "مباشر"
    else:
        d["is_inherited"] = False
        d["source_label"] = "مباشر للمشروع" if lvl == "PROJECT" else ("مباشر للمبنى" if lvl == "BUILDING" else "مباشر للوحدة")


@router.get("/assets/ownerships", response_model=CollectionEnvelope[AssetOwnershipOut])
async def list_asset_ownerships(
    project_id: Optional[str] = None,
    building_id: Optional[str] = None,
    unit_id: Optional[str] = None,
    include_inherited: bool = Query(True),
    conn: asyncpg.Connection = Depends(get_db),
):
    where, args, p_bld, p_prj = await _build_hierarchical_asset_where(
        conn, "ao", project_id, building_id, unit_id, include_inherited
    )
    rows = await conn.fetch(
        f"""
        SELECT ao.*,
               {_cust_sql('c')} AS customer_name,
               {_cust_sql('rep')} AS representative_for_name
        FROM asset_ownerships ao
        LEFT JOIN customers c ON ao.customer_id = c.customer_id
        LEFT JOIN customers rep ON ao.representative_for_customer_id = rep.customer_id
        WHERE {where}
        ORDER BY
            CASE ao.asset_level WHEN 'UNIT' THEN 0 WHEN 'BUILDING' THEN 1 ELSE 2 END ASC,
            ao.is_primary DESC,
            ao.ownership_share_percent DESC NULLS LAST,
            ao.created_at ASC
        """,
        *args,
    )
    items = []
    for r in rows:
        d = dict(r)
        d["ownership_share_percent"] = float(d["ownership_share_percent"]) if d.get("ownership_share_percent") is not None else 100.0
        d["role_label"] = _ROLE_LABELS_AR.get((d.get("role_type") or "").upper(), d.get("role_type"))
        _annotate_asset_inheritance(d, project_id, building_id, unit_id, p_bld, p_prj)
        items.append(AssetOwnershipOut(**d))
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=max(1, len(items)), total=len(items)))


@router.post("/assets/ownerships", response_model=ResponseEnvelope[AssetOwnershipOut], status_code=status.HTTP_201_CREATED)
async def create_asset_ownership(
    payload: AssetOwnershipIn,
    conn: asyncpg.Connection = Depends(get_db),
):
    lvl = payload.asset_level.upper()
    if lvl == "PROJECT" and not payload.project_id:
        raise HTTPException(status_code=400, detail="project_id is required when asset_level is PROJECT")
    if lvl == "BUILDING" and not payload.building_id:
        raise HTTPException(status_code=400, detail="building_id is required when asset_level is BUILDING")
    if lvl == "UNIT" and not payload.unit_id:
        raise HTTPException(status_code=400, detail="unit_id is required when asset_level is UNIT")

    ownership_id = await get_next_id(conn, "asset_ownerships", "ownership")
    role_clean = (payload.role_type or "OWNER").upper()

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO asset_ownerships (
                ownership_id, asset_level, project_id, building_id, unit_id,
                customer_id, role_type, ownership_share_percent, representative_for_customer_id,
                poa_number, poa_date, poa_expiry_date, poa_scope,
                id_document_id, poa_document_id, is_primary, status, notes
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,'ACTIVE',$17)
            """,
            ownership_id, lvl, payload.project_id, payload.building_id, payload.unit_id,
            payload.customer_id, role_clean, payload.ownership_share_percent, payload.representative_for_customer_id,
            payload.poa_number, payload.poa_date, payload.poa_expiry_date, payload.poa_scope,
            payload.id_document_id, payload.poa_document_id, payload.is_primary, payload.notes,
        )
        if payload.is_primary and role_clean in ("OWNER", "CO_OWNER"):
            if lvl == "UNIT" and payload.unit_id:
                await conn.execute("UPDATE units SET owner_customer_id = $1 WHERE unit_id = $2", payload.customer_id, payload.unit_id)
            elif lvl == "BUILDING" and payload.building_id:
                await conn.execute("UPDATE buildings SET owner_customer_id = $1 WHERE building_id = $2", payload.customer_id, payload.building_id)
            elif lvl == "PROJECT" and payload.project_id:
                await conn.execute("UPDATE projects SET owner_customer_id = $1 WHERE project_id = $2", payload.customer_id, payload.project_id)

    r = await conn.fetchrow(
        f"""
        SELECT ao.*, {_cust_sql('c')} AS customer_name, {_cust_sql('rep')} AS representative_for_name
        FROM asset_ownerships ao
        LEFT JOIN customers c ON ao.customer_id = c.customer_id
        LEFT JOIN customers rep ON ao.representative_for_customer_id = rep.customer_id
        WHERE ao.ownership_id = $1
        """,
        ownership_id,
    )
    d = dict(r)
    d["ownership_share_percent"] = float(d["ownership_share_percent"]) if d.get("ownership_share_percent") is not None else 100.0
    d["role_label"] = _ROLE_LABELS_AR.get(role_clean, role_clean)
    return ResponseEnvelope(data=AssetOwnershipOut(**d), meta=BaseMeta())


@router.delete("/assets/ownerships/{ownership_id}", response_model=ResponseEnvelope[dict])
async def delete_asset_ownership(ownership_id: str, conn: asyncpg.Connection = Depends(get_db)):
    res = await conn.execute("DELETE FROM asset_ownerships WHERE ownership_id = $1", ownership_id)
    if res.endswith("0"):
        raise HTTPException(status_code=404, detail="Ownership record not found")
    return ResponseEnvelope(data={"deleted": True, "ownership_id": ownership_id}, meta=BaseMeta())


@router.get("/assets/deeds", response_model=CollectionEnvelope[AssetDeedOut])
async def list_asset_deeds(
    project_id: Optional[str] = None,
    building_id: Optional[str] = None,
    unit_id: Optional[str] = None,
    include_inherited: bool = Query(True),
    conn: asyncpg.Connection = Depends(get_db),
):
    where, args, p_bld, p_prj = await _build_hierarchical_asset_where(
        conn, "", project_id, building_id, unit_id, include_inherited
    )
    rows = await conn.fetch(
        f"""
        SELECT * FROM asset_deeds
        WHERE {where}
        ORDER BY
            CASE asset_level WHEN 'UNIT' THEN 0 WHEN 'BUILDING' THEN 1 ELSE 2 END ASC,
            is_primary DESC,
            created_at ASC
        """,
        *args,
    )
    items = []
    for r in rows:
        d = dict(r)
        d["area_sqm"] = float(d["area_sqm"]) if d.get("area_sqm") is not None else None
        _annotate_asset_inheritance(d, project_id, building_id, unit_id, p_bld, p_prj)
        items.append(AssetDeedOut(**d))
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=1, page_size=max(1, len(items)), total=len(items)))


@router.post("/assets/deeds", response_model=ResponseEnvelope[AssetDeedOut], status_code=status.HTTP_201_CREATED)
async def create_asset_deed(
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    ct = request.headers.get("content-type", "")
    raw_file_bytes: Optional[bytes] = None
    uploaded_file_name: Optional[str] = None
    linked_customer_id: Optional[str] = None

    if "multipart/form-data" in ct:
        fields, files = parse_multipart_form_body(ct, await request.body())
        if "file" in files:
            uploaded_file_name, raw_file_bytes, _ = files["file"]
        elif files:
            uploaded_file_name, raw_file_bytes, _ = next(iter(files.values()))
        uploaded_file_name = fields.get("file_name") or uploaded_file_name
        linked_customer_id = fields.get("customer_id") or None
        payload = AssetDeedIn(
            asset_level=(fields.get("asset_level") or "UNIT").upper(),
            project_id=fields.get("project_id") or None,
            building_id=fields.get("building_id") or None,
            unit_id=fields.get("unit_id") or None,
            deed_number=fields.get("deed_number") or "",
            deed_type=fields.get("deed_type") or "ELECTRONIC_DEED",
            deed_date=fields["deed_date"][:10] if fields.get("deed_date") else None,
            issuing_authority=fields.get("issuing_authority") or None,
            area_sqm=float(fields["area_sqm"]) if fields.get("area_sqm") else None,
            encumbrance_status=fields.get("encumbrance_status") or "CLEAR",
            mortgage_holder=fields.get("mortgage_holder") or None,
            encumbrance_details=fields.get("encumbrance_details") or None,
            disputes_disclosure=fields.get("disputes_disclosure") or None,
            easements_rights=fields.get("easements_rights") or None,
            utilities_services_status=fields.get("utilities_services_status") or None,
            material_facts_disclosure=fields.get("material_facts_disclosure") or None,
            document_id=fields.get("document_id") or None,
            is_primary=str(fields.get("is_primary") or "").strip().lower() in ("1", "true", "yes", "on"),
        )
    else:
        body = await request.json()
        linked_customer_id = body.pop("customer_id", None) if isinstance(body, dict) else None
        payload = AssetDeedIn(**body)

    lvl = payload.asset_level.upper()
    if lvl == "PROJECT" and not payload.project_id:
        raise HTTPException(status_code=400, detail="project_id is required when asset_level is PROJECT")
    if lvl == "BUILDING" and not payload.building_id:
        raise HTTPException(status_code=400, detail="building_id is required when asset_level is BUILDING")
    if lvl == "UNIT" and not payload.unit_id:
        raise HTTPException(status_code=400, detail="unit_id is required when asset_level is UNIT")

    deed_id = await get_next_id(conn, "asset_deeds", "deed")
    org_id = await conn.fetchval("SELECT organization_id FROM organizations WHERE status = 'ACTIVE' LIMIT 1")
    if not org_id:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "organization-1"
    actor_id = await _resolve_valid_actor_id(conn, x_user_id)
    client_ip = request.client.host if (request and request.client) else "127.0.0.1"

    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO asset_deeds (
                deed_id, asset_level, project_id, building_id, unit_id,
                deed_number, deed_type, deed_date, issuing_authority, area_sqm,
                encumbrance_status, mortgage_holder, encumbrance_details,
                disputes_disclosure, easements_rights, utilities_services_status,
                material_facts_disclosure, document_id, is_primary, status
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,'ACTIVE')
            """,
            deed_id, lvl, payload.project_id, payload.building_id, payload.unit_id,
            payload.deed_number.strip(), (payload.deed_type or "ELECTRONIC_DEED").upper(),
            payload.deed_date, payload.issuing_authority, payload.area_sqm,
            (payload.encumbrance_status or "CLEAR").upper(), payload.mortgage_holder, payload.encumbrance_details,
            payload.disputes_disclosure, payload.easements_rights, payload.utilities_services_status,
            payload.material_facts_disclosure, payload.document_id, payload.is_primary,
        )
        if payload.is_primary:
            if lvl == "UNIT" and payload.unit_id:
                await conn.execute("UPDATE units SET title_deed_number = $1 WHERE unit_id = $2", payload.deed_number.strip(), payload.unit_id)
            elif lvl == "BUILDING" and payload.building_id:
                await conn.execute("UPDATE buildings SET title_deed_number = $1 WHERE building_id = $2", payload.deed_number.strip(), payload.building_id)
            elif lvl == "PROJECT" and payload.project_id:
                await conn.execute("UPDATE projects SET title_deed_number = $1 WHERE project_id = $2", payload.deed_number.strip(), payload.project_id)

        if not payload.document_id:
            deed_row_dict = {
                "deed_id": deed_id,
                "asset_level": lvl,
                "project_id": payload.project_id,
                "building_id": payload.building_id,
                "unit_id": payload.unit_id,
                "deed_number": payload.deed_number.strip(),
                "deed_type": (payload.deed_type or "ELECTRONIC_DEED").upper(),
                "deed_date": payload.deed_date,
                "issuing_authority": payload.issuing_authority,
                "area_sqm": payload.area_sqm,
                "encumbrance_status": (payload.encumbrance_status or "CLEAR").upper(),
                "mortgage_holder": payload.mortgage_holder,
                "encumbrance_details": payload.encumbrance_details,
                "disputes_disclosure": payload.disputes_disclosure,
                "easements_rights": payload.easements_rights,
                "utilities_services_status": payload.utilities_services_status,
                "material_facts_disclosure": payload.material_facts_disclosure,
                "is_primary": payload.is_primary,
            }
            await sync_document_from_deed(
                conn=conn,
                deed_row=deed_row_dict,
                org_id=org_id,
                customer_id=linked_customer_id,
                file_name=uploaded_file_name,
                raw_file_bytes=raw_file_bytes,
                user_id=actor_id,
                client_ip=client_ip,
            )

    r = await conn.fetchrow("SELECT * FROM asset_deeds WHERE deed_id = $1", deed_id)
    d = dict(r)
    d["area_sqm"] = float(d["area_sqm"]) if d.get("area_sqm") is not None else None
    return ResponseEnvelope(data=AssetDeedOut(**d), meta=BaseMeta())


@router.delete("/assets/deeds/{deed_id}", response_model=ResponseEnvelope[dict])
async def delete_asset_deed(deed_id: str, conn: asyncpg.Connection = Depends(get_db)):
    res = await conn.execute("DELETE FROM asset_deeds WHERE deed_id = $1", deed_id)
    if res.endswith("0"):
        raise HTTPException(status_code=404, detail="Deed record not found")
    return ResponseEnvelope(data={"deleted": True, "deed_id": deed_id}, meta=BaseMeta())


