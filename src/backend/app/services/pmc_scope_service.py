"""
Hierarchical Property Management Contract (PMC) Scope & Auto-Adoption Service.

Enables property management contracts at three levels:
  - PROJECT level (`managed_projects`) -> automatically adopts child buildings & all project units.
  - BUILDING level (`managed_buildings`) -> works even if a building has 0 units at signing,
    and automatically adopts every unit added to that building later.
  - UNIT level (`managed_units`) -> supports standalone villas/apartments/shops or selected units.
"""

from typing import Any, Dict, List, Optional
import asyncpg


async def adopt_building_into_active_project_pmcs(
    conn: asyncpg.Connection,
    building_id: str,
    project_id: Optional[str],
) -> List[str]:
    """Link a newly created/reassigned building to any active PMC managing its parent project."""
    if not project_id or not building_id:
        return []

    pmcs = await conn.fetch(
        """
        SELECT mc.management_contract_id, mc.start_date, mc.end_date
        FROM managed_projects mp
        JOIN management_contracts mc ON mp.management_contract_id = mc.management_contract_id
        WHERE mp.project_id = $1
          AND COALESCE(mp.auto_include_children, TRUE) = TRUE
          AND COALESCE(mc.auto_include_future_units, TRUE) = TRUE
          AND mc.status = 'ACTIVE'
        """,
        project_id,
    )
    adopted: List[str] = []
    for mc in pmcs:
        mc_id = mc["management_contract_id"]
        await conn.execute(
            """
            INSERT INTO managed_buildings (management_contract_id, building_id, management_start, management_end, auto_include_units)
            VALUES ($1, $2, $3, $4, TRUE)
            ON CONFLICT (management_contract_id, building_id) DO NOTHING
            """,
            mc_id, building_id, mc["start_date"], mc["end_date"],
        )
        # Also adopt any units already inside this building
        await conn.execute(
            """
            INSERT INTO managed_units (management_contract_id, unit_id, management_start, management_end)
            SELECT $1, u.unit_id, $3, $4
            FROM units u
            WHERE u.building_id = $2
            ON CONFLICT (management_contract_id, unit_id) DO NOTHING
            """,
            mc_id, building_id, mc["start_date"], mc["end_date"],
        )
        adopted.append(mc_id)
    return adopted


async def adopt_unit_into_active_pmcs(
    conn: asyncpg.Connection,
    unit_id: str,
    building_id: Optional[str],
    project_id: Optional[str],
) -> List[str]:
    """Link a newly created/reassigned unit to any active PMC managing its building or project."""
    if not unit_id or (not building_id and not project_id):
        return []

    pmcs = await conn.fetch(
        """
        SELECT DISTINCT mc.management_contract_id, mc.start_date, mc.end_date
        FROM management_contracts mc
        WHERE mc.status = 'ACTIVE'
          AND COALESCE(mc.auto_include_future_units, TRUE) = TRUE
          AND (
              ($1::varchar IS NOT NULL AND EXISTS (
                  SELECT 1 FROM managed_buildings mb
                  WHERE mb.management_contract_id = mc.management_contract_id
                    AND mb.building_id = $1
                    AND COALESCE(mb.auto_include_units, TRUE) = TRUE
              ))
              OR
              ($2::varchar IS NOT NULL AND EXISTS (
                  SELECT 1 FROM managed_projects mp
                  WHERE mp.management_contract_id = mc.management_contract_id
                    AND mp.project_id = $2
                    AND COALESCE(mp.auto_include_children, TRUE) = TRUE
              ))
          )
        """,
        building_id,
        project_id,
    )
    adopted: List[str] = []
    for mc in pmcs:
        mc_id = mc["management_contract_id"]
        await conn.execute(
            """
            INSERT INTO managed_units (management_contract_id, unit_id, management_start, management_end)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (management_contract_id, unit_id) DO NOTHING
            """,
            mc_id, unit_id, mc["start_date"], mc["end_date"],
        )
        adopted.append(mc_id)
    return adopted


async def sync_contract_hierarchy_units(
    conn: asyncpg.Connection,
    mc_id: str,
) -> int:
    """
    Reconcile all buildings & units belonging to managed_projects and managed_buildings
    into `managed_buildings` and `managed_units` for contract `mc_id`.
    Returns total count of linked units after sync.
    """
    mc = await conn.fetchrow(
        "SELECT management_contract_id, start_date, end_date FROM management_contracts WHERE management_contract_id = $1",
        mc_id,
    )
    if not mc:
        return 0

    # 1. Link all buildings inside managed_projects
    await conn.execute(
        """
        INSERT INTO managed_buildings (management_contract_id, building_id, management_start, management_end, auto_include_units)
        SELECT mp.management_contract_id, b.building_id, COALESCE(mp.management_start, $2), COALESCE(mp.management_end, $3), TRUE
        FROM managed_projects mp
        JOIN buildings b ON b.project_id = mp.project_id
        WHERE mp.management_contract_id = $1
          AND COALESCE(mp.auto_include_children, TRUE) = TRUE
        ON CONFLICT (management_contract_id, building_id) DO NOTHING
        """,
        mc_id, mc["start_date"], mc["end_date"],
    )

    # 2. Link all units inside managed_buildings
    await conn.execute(
        """
        INSERT INTO managed_units (management_contract_id, unit_id, management_start, management_end)
        SELECT mb.management_contract_id, u.unit_id, COALESCE(mb.management_start, $2), COALESCE(mb.management_end, $3)
        FROM managed_buildings mb
        JOIN units u ON u.building_id = mb.building_id
        WHERE mb.management_contract_id = $1
          AND COALESCE(mb.auto_include_units, TRUE) = TRUE
        ON CONFLICT (management_contract_id, unit_id) DO NOTHING
        """,
        mc_id, mc["start_date"], mc["end_date"],
    )

    # 3. Link all direct/nested units inside managed_projects
    await conn.execute(
        """
        INSERT INTO managed_units (management_contract_id, unit_id, management_start, management_end)
        SELECT mp.management_contract_id, u.unit_id, COALESCE(mp.management_start, $2), COALESCE(mp.management_end, $3)
        FROM managed_projects mp
        LEFT JOIN buildings b ON b.project_id = mp.project_id
        JOIN units u ON u.project_id = mp.project_id OR (b.building_id IS NOT NULL AND u.building_id = b.building_id)
        WHERE mp.management_contract_id = $1
          AND COALESCE(mp.auto_include_children, TRUE) = TRUE
        ON CONFLICT (management_contract_id, unit_id) DO NOTHING
        """,
        mc_id, mc["start_date"], mc["end_date"],
    )

    cnt = await conn.fetchval(
        "SELECT count(*) FROM managed_units WHERE management_contract_id = $1",
        mc_id,
    )
    return int(cnt or 0)


async def recompute_contract_scope(conn: asyncpg.Connection, mc_id: str) -> str:
    p_cnt = await conn.fetchval("SELECT count(*) FROM managed_projects WHERE management_contract_id = $1", mc_id) or 0
    b_cnt = await conn.fetchval("SELECT count(*) FROM managed_buildings WHERE management_contract_id = $1", mc_id) or 0
    u_cnt = await conn.fetchval("SELECT count(*) FROM managed_units WHERE management_contract_id = $1", mc_id) or 0

    if p_cnt > 0 and b_cnt == 0:
        scope = "PROJECT"
    elif p_cnt > 0 and b_cnt > 0:
        # Check if all buildings come from managed_projects only
        extra_b = await conn.fetchval(
            """
            SELECT count(*) FROM managed_buildings mb
            JOIN buildings b ON mb.building_id = b.building_id
            WHERE mb.management_contract_id = $1
              AND NOT EXISTS (
                  SELECT 1 FROM managed_projects mp
                  WHERE mp.management_contract_id = $1 AND mp.project_id = b.project_id
              )
            """,
            mc_id,
        ) or 0
        scope = "MIXED" if extra_b > 0 else "PROJECT"
    elif b_cnt > 0:
        extra_u = await conn.fetchval(
            """
            SELECT count(*) FROM managed_units mu
            JOIN units u ON mu.unit_id = u.unit_id
            WHERE mu.management_contract_id = $1
              AND NOT EXISTS (
                  SELECT 1 FROM managed_buildings mb
                  WHERE mb.management_contract_id = $1 AND mb.building_id = u.building_id
              )
            """,
            mc_id,
        ) or 0
        scope = "MIXED" if extra_u > 0 else "BUILDING"
    else:
        scope = "UNITS"

    await conn.execute(
        "UPDATE management_contracts SET management_scope = $1 WHERE management_contract_id = $2",
        scope, mc_id,
    )
    return scope


def _serialize_row(row: asyncpg.Record) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in dict(row).items():
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


async def get_contract_scope_assets(conn: asyncpg.Connection, mc_id: str) -> Dict[str, Any]:
    """Fetch managed projects, buildings, and units for contract details & document rendering."""
    projects = await conn.fetch(
        """
        SELECT mp.project_id, p.name_ar, p.name_en, p.project_code, p.project_type, p.district_name,
               CAST(p.total_land_area_sqm AS FLOAT) AS total_land_area_sqm,
               CAST(p.total_built_up_area_sqm AS FLOAT) AS total_built_up_area_sqm,
               c.name_ar AS city_name_ar,
               (SELECT count(*) FROM buildings b WHERE b.project_id = p.project_id)::int AS buildings_count,
               (SELECT count(*) FROM units u WHERE u.project_id = p.project_id OR u.building_id IN (SELECT b2.building_id FROM buildings b2 WHERE b2.project_id = p.project_id))::int AS units_count,
               mp.auto_include_children
        FROM managed_projects mp
        JOIN projects p ON mp.project_id = p.project_id
        LEFT JOIN cities c ON p.city_id = c.city_id
        WHERE mp.management_contract_id = $1
        ORDER BY p.name_ar ASC
        """,
        mc_id,
    )
    buildings = await conn.fetch(
        """
        SELECT mb.building_id, b.building_code, b.name, b.name AS building_name, b.floors_count,
               b.building_type, b.planned_units_count, b.district_name,
               CAST(b.expected_annual_rent_sar AS FLOAT) AS expected_annual_rent_sar,
               COALESCE(p.name_ar, p.name_en) AS project_name,
               c.name_ar AS city_name_ar,
               (SELECT count(*) FROM units u WHERE u.building_id = b.building_id)::int AS units_count,
               mb.auto_include_units
        FROM managed_buildings mb
        JOIN buildings b ON mb.building_id = b.building_id
        LEFT JOIN projects p ON b.project_id = p.project_id
        LEFT JOIN cities c ON COALESCE(b.city_id, p.city_id) = c.city_id
        WHERE mb.management_contract_id = $1
        ORDER BY b.building_code ASC
        """,
        mc_id,
    )
    units = await conn.fetch(
        """
        SELECT mu.unit_id, u.unit_number, u.status, CAST(u.rent_price AS FLOAT) AS rent_price,
               CAST(u.area_sqm AS FLOAT) AS area_sqm, u.floor_no, u.floor_label,
               u.building_id, b.name AS building_name, b.building_code,
               COALESCE(u.project_id, b.project_id) AS project_id,
               COALESCE(p.name_ar, p.name_en) AS project_name,
               mu.management_start, mu.management_end
        FROM managed_units mu
        JOIN units u ON mu.unit_id = u.unit_id
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN projects p ON COALESCE(u.project_id, b.project_id) = p.project_id
        WHERE mu.management_contract_id = $1
        ORDER BY COALESCE(b.building_code, ''), u.unit_number ASC
        """,
        mc_id,
    )
    return {
        "managed_projects": [_serialize_row(r) for r in projects],
        "managed_buildings": [_serialize_row(r) for r in buildings],
        "managed_units": [_serialize_row(r) for r in units],
    }
