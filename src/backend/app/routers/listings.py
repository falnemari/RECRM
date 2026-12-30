from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException, status
import asyncpg
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope
from app.schemas.listings import (
    ListingsSummaryOut, ListingSourceMetric,
    ListingOut, ListingCreateIn, ListingUpdateIn,
    ListingMediaOut, ListingUnitBriefOut,
)
from app.routers.properties import compute_floor_label

router = APIRouter(tags=["Listings & Syndication"])

VALID_TARGET_SCOPES = {"UNIT", "MULTI_UNIT", "BUILDING", "PROJECT"}


def _ordered_unique(items: List[str]) -> List[str]:
    seen = set()
    out = []
    for x in items:
        s = (x or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


# ---------------------------------------------------------
# Summary / KPIs
# ---------------------------------------------------------
@router.get("/listings/summary", response_model=ResponseEnvelope[ListingsSummaryOut])
async def get_listings_summary(conn: asyncpg.Connection = Depends(get_db)):
    total = await conn.fetchval("SELECT count(*) FROM listings") or 0
    published = await conn.fetchval("SELECT count(*) FROM listings WHERE status = 'PUBLISHED'") or 0
    paused = await conn.fetchval("SELECT count(*) FROM listings WHERE status = 'PAUSED'") or 0
    expired = await conn.fetchval("""
        SELECT count(*) FROM listings 
        WHERE status = 'EXPIRED' OR (expires_at IS NOT NULL AND expires_at < CURRENT_TIMESTAMP)
    """) or 0
    portal = await conn.fetchval("SELECT count(*) FROM listings WHERE listing_source ILIKE 'PORTAL%'") or 0
    website = await conn.fetchval("SELECT count(*) FROM listings WHERE listing_source = 'WEBSITE'") or 0

    source_rows = await conn.fetch("""
        SELECT 
            listing_source,
            count(*) AS total_listings,
            count(CASE WHEN status = 'PUBLISHED' THEN 1 END) AS published_count
        FROM listings
        GROUP BY listing_source
        ORDER BY total_listings DESC
    """)

    sources = [
        ListingSourceMetric(
            source=r["listing_source"],
            total_listings=r["total_listings"],
            published_count=r["published_count"]
        )
        for r in source_rows
    ]

    return ResponseEnvelope(data=ListingsSummaryOut(
        total_listings=total,
        published_listings=published,
        paused_listings=paused,
        expired_listings=expired,
        portal_listings=portal,
        website_listings=website,
        sources=sources
    ))


# ---------------------------------------------------------
# Media & Multi-Target Hydration Helpers
# ---------------------------------------------------------
async def _fetch_media_for_listings(
    conn: asyncpg.Connection,
    contexts: List[Dict[str, Any]],
) -> Dict[str, List[ListingMediaOut]]:
    """
    Aggregates and deduplicates media across UNIT, MULTI_UNIT, BUILDING, and PROJECT scopes.
    Preserves priority order: direct asset media first, then Building, then Project.
    """
    result: Dict[str, List[ListingMediaOut]] = {c["listing_id"]: [] for c in contexts}
    if not contexts:
        return result

    all_unit_ids: List[str] = []
    all_building_ids: List[str] = []
    all_project_ids: List[str] = []
    for c in contexts:
        all_unit_ids.extend(c.get("unit_ids") or [])
        all_building_ids.extend(c.get("building_ids") or [])
        all_project_ids.extend(c.get("project_ids") or [])

    all_unit_ids = _ordered_unique(all_unit_ids)
    all_building_ids = _ordered_unique(all_building_ids)
    all_project_ids = _ordered_unique(all_project_ids)

    if not (all_unit_ids or all_building_ids or all_project_ids):
        return result

    rows = await conn.fetch(
        """
        SELECT pm.media_id, pm.unit_id, pm.building_id, pm.project_id,
               COALESCE(pm.asset_level, 'UNIT') AS asset_level,
               pm.storage_uri, pm.media_type, pm.sort_order,
               u.unit_number AS src_unit_number,
               b.name AS src_building_name,
               COALESCE(p.name_ar, p.name_en) AS src_project_name
        FROM property_media pm
        LEFT JOIN units u ON pm.unit_id = u.unit_id
        LEFT JOIN buildings b ON pm.building_id = b.building_id
        LEFT JOIN projects p ON pm.project_id = p.project_id
        WHERE (COALESCE(pm.asset_level, 'UNIT') = 'UNIT' AND pm.unit_id = ANY($1::varchar[]))
           OR (pm.asset_level = 'BUILDING' AND pm.building_id = ANY($2::varchar[]))
           OR (pm.asset_level = 'PROJECT' AND pm.project_id = ANY($3::varchar[]))
        ORDER BY pm.sort_order ASC, pm.created_at ASC
        """,
        all_unit_ids or ["__none__"],
        all_building_ids or ["__none__"],
        all_project_ids or ["__none__"],
    )

    unit_media: Dict[str, List[Any]] = {}
    bld_media: Dict[str, List[Any]] = {}
    prj_media: Dict[str, List[Any]] = {}
    for r in rows:
        lvl = r["asset_level"]
        if lvl == "UNIT" and r["unit_id"]:
            unit_media.setdefault(r["unit_id"], []).append(r)
        elif lvl == "BUILDING" and r["building_id"]:
            bld_media.setdefault(r["building_id"], []).append(r)
        elif lvl == "PROJECT" and r["project_id"]:
            prj_media.setdefault(r["project_id"], []).append(r)

    for ctx in contexts:
        lid = ctx["listing_id"]
        scope = ctx["target_scope"]
        seen_uris = set()
        seen_ids = set()
        items: List[ListingMediaOut] = []

        def _append_row(r: Any, is_inh: bool, label: str):
            mid = r["media_id"]
            uri = r["storage_uri"] or ""
            if mid in seen_ids or (uri and uri in seen_uris):
                return
            seen_ids.add(mid)
            if uri:
                seen_uris.add(uri)
            items.append(ListingMediaOut(
                media_id=mid,
                storage_uri=uri,
                media_type=r["media_type"],
                sort_order=len(items) + 1,
                asset_level=r["asset_level"],
                is_inherited=is_inh,
                source_label=label,
            ))

        if scope in ("UNIT", "MULTI_UNIT"):
            for uid in ctx.get("unit_ids") or []:
                for r in unit_media.get(uid, []):
                    lbl = f"مباشر للوحدة {r['src_unit_number']}" if r["src_unit_number"] else "مباشر للوحدة"
                    _append_row(r, False, lbl)
            for bid in ctx.get("building_ids") or []:
                for r in bld_media.get(bid, []):
                    lbl = f"موروث من المبنى ({r['src_building_name']})" if r["src_building_name"] else "موروث من المبنى"
                    _append_row(r, True, lbl)
            for pid in ctx.get("project_ids") or []:
                for r in prj_media.get(pid, []):
                    lbl = f"موروث من المشروع ({r['src_project_name']})" if r["src_project_name"] else "موروث من المشروع"
                    _append_row(r, True, lbl)
        elif scope == "BUILDING":
            for bid in ctx.get("building_ids") or []:
                for r in bld_media.get(bid, []):
                    lbl = f"مباشر للمبنى ({r['src_building_name']})" if r["src_building_name"] else "مباشر للمبنى"
                    _append_row(r, False, lbl)
            for pid in ctx.get("project_ids") or []:
                for r in prj_media.get(pid, []):
                    lbl = f"موروث من المشروع ({r['src_project_name']})" if r["src_project_name"] else "موروث من المشروع"
                    _append_row(r, True, lbl)
        elif scope == "PROJECT":
            for pid in ctx.get("project_ids") or []:
                for r in prj_media.get(pid, []):
                    lbl = f"مباشر للمشروع ({r['src_project_name']})" if r["src_project_name"] else "مباشر للمشروع"
                    _append_row(r, False, lbl)

        result[lid] = items

    return result


async def _fetch_effective_media_map(conn: asyncpg.Connection, unit_ids: List[str]) -> Dict[str, List[ListingMediaOut]]:
    """Backward-compatible single/multi-unit media helper keyed by unit_id."""
    if not unit_ids:
        return {}
    u_rows = await conn.fetch(
        """
        SELECT u.unit_id, u.building_id, COALESCE(u.project_id, b.project_id) AS project_id
        FROM units u
        LEFT JOIN buildings b ON u.building_id = b.building_id
        WHERE u.unit_id = ANY($1::varchar[])
        """,
        unit_ids,
    )
    contexts = [
        {
            "listing_id": r["unit_id"],
            "target_scope": "UNIT",
            "unit_ids": [r["unit_id"]],
            "building_ids": [r["building_id"]] if r["building_id"] else [],
            "project_ids": [r["project_id"]] if r["project_id"] else [],
        }
        for r in u_rows
    ]
    return await _fetch_media_for_listings(conn, contexts)


_LISTING_SELECT_BASE = """
    SELECT
        l.listing_id,
        COALESCE(l.target_scope, 'UNIT') AS target_scope,
        l.unit_id,
        l.building_id AS direct_building_id,
        l.project_id AS direct_project_id,
        l.campaign_id,
        camp.name AS campaign_name,
        camp.channel AS campaign_channel,
        l.price_override,
        l.listing_source,
        l.external_listing_id,
        l.title_ar,
        l.title_en,
        l.description_ar,
        l.description_en,
        l.published_at,
        l.expires_at,
        l.status,
        u.unit_number,
        u.asking_price,
        u.rent_price,
        u.status AS unit_status,
        u.bedrooms,
        u.bathrooms,
        u.area_sqm,
        u.floor_no,
        u.floor_label,
        COALESCE(l.building_id, u.building_id) AS eff_building_id,
        COALESCE(l.project_id, u.project_id, b.project_id) AS eff_project_id,
        b.basements_count AS _b_basements,
        b.has_ground_floor AS _b_ground,
        b.upper_floors_count AS _b_upper,
        b.has_annex AS _b_annex,
        b.total_built_area_sqm AS _b_built_area,
        b.asking_price_sar AS _b_asking_price,
        b.expected_annual_rent_sar AS _b_expected_rent,
        pt.name_en AS property_type_en,
        pt.name_ar AS property_type_ar,
        b.name AS building_name,
        p.name_en AS project_name_en,
        p.name_ar AS project_name_ar,
        c.name_en AS city_name_en,
        c.name_ar AS city_name_ar,
        COALESCE(u.district_name, b.district_name, p.district_name) AS district_name,
        CASE WHEN devc.customer_type = 'COMPANY' AND COALESCE(TRIM(devc.company_name), '') <> '' THEN devc.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(devc.first_name, ''), ' ', COALESCE(devc.last_name, ''))), ''), devc.company_name) END AS developer_name,
        CASE WHEN oc.customer_type = 'COMPANY' AND COALESCE(TRIM(oc.company_name), '') <> '' THEN oc.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(oc.first_name, ''), ' ', COALESCE(oc.last_name, ''))), ''), oc.company_name) END AS owner_name
    FROM listings l
    LEFT JOIN units u ON l.unit_id = u.unit_id
    LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
    LEFT JOIN buildings b ON COALESCE(l.building_id, u.building_id) = b.building_id
    LEFT JOIN projects p ON COALESCE(l.project_id, u.project_id, b.project_id) = p.project_id
    LEFT JOIN cities c ON COALESCE(u.city_id, b.city_id, p.city_id) = c.city_id
    LEFT JOIN campaigns camp ON l.campaign_id = camp.campaign_id
    LEFT JOIN customers devc ON COALESCE(u.developer_customer_id, b.developer_customer_id, p.developer_customer_id) = devc.customer_id
    LEFT JOIN customers oc ON COALESCE(u.owner_customer_id, b.owner_customer_id, p.developer_customer_id) = oc.customer_id
"""


async def _hydrate_listings(conn: asyncpg.Connection, rows: List[asyncpg.Record]) -> List[ListingOut]:
    if not rows:
        return []

    listing_ids = [r["listing_id"] for r in rows]
    building_ids = _ordered_unique([r["eff_building_id"] for r in rows if r["eff_building_id"]])
    project_ids = _ordered_unique([r["eff_project_id"] for r in rows if r["eff_project_id"]])

    # 1. Fetch explicit units linked via listing_units
    lu_rows = await conn.fetch(
        """
        SELECT lu.listing_id, u.unit_id, u.unit_number, u.floor_no, u.floor_label,
               u.area_sqm, u.asking_price, u.rent_price, u.status,
               u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
               b.name AS building_name,
               b.basements_count AS _b_basements, b.has_ground_floor AS _b_ground,
               b.upper_floors_count AS _b_upper, b.has_annex AS _b_annex,
               pt.name_ar AS property_type_ar, pt.name_en AS property_type_en
        FROM listing_units lu
        JOIN units u ON lu.unit_id = u.unit_id
        LEFT JOIN buildings b ON u.building_id = b.building_id
        LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
        WHERE lu.listing_id = ANY($1::varchar[])
        ORDER BY lu.sort_order ASC, u.unit_number ASC
        """,
        listing_ids,
    )
    lu_by_listing: Dict[str, List[asyncpg.Record]] = {}
    for ur in lu_rows:
        lu_by_listing.setdefault(ur["listing_id"], []).append(ur)

    # 2. Fetch building/project units for BUILDING and PROJECT scoped listings
    b_units_map: Dict[str, List[asyncpg.Record]] = {}
    if building_ids:
        b_u_rows = await conn.fetch(
            """
            SELECT u.unit_id, u.unit_number, u.floor_no, u.floor_label,
                   u.area_sqm, u.asking_price, u.rent_price, u.status,
                   u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
                   b.name AS building_name,
                   b.basements_count AS _b_basements, b.has_ground_floor AS _b_ground,
                   b.upper_floors_count AS _b_upper, b.has_annex AS _b_annex,
                   pt.name_ar AS property_type_ar, pt.name_en AS property_type_en
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
            WHERE u.building_id = ANY($1::varchar[])
            ORDER BY u.floor_no ASC NULLS LAST, u.unit_number ASC
            """,
            building_ids,
        )
        for ur in b_u_rows:
            if ur["building_id"]:
                b_units_map.setdefault(ur["building_id"], []).append(ur)

    p_units_map: Dict[str, List[asyncpg.Record]] = {}
    if project_ids:
        p_u_rows = await conn.fetch(
            """
            SELECT u.unit_id, u.unit_number, u.floor_no, u.floor_label,
                   u.area_sqm, u.asking_price, u.rent_price, u.status,
                   u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
                   b.name AS building_name,
                   b.basements_count AS _b_basements, b.has_ground_floor AS _b_ground,
                   b.upper_floors_count AS _b_upper, b.has_annex AS _b_annex,
                   pt.name_ar AS property_type_ar, pt.name_en AS property_type_en
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
            WHERE COALESCE(u.project_id, b.project_id) = ANY($1::varchar[])
            ORDER BY b.name ASC NULLS LAST, u.floor_no ASC NULLS LAST, u.unit_number ASC
            """,
            project_ids,
        )
        for ur in p_u_rows:
            if ur["project_id"]:
                p_units_map.setdefault(ur["project_id"], []).append(ur)

    # Fallback unit lookup if an older UNIT listing exists without listing_units row
    fallback_unit_ids = _ordered_unique([
        r["unit_id"] for r in rows
        if r["unit_id"] and r["listing_id"] not in lu_by_listing
    ])
    fallback_units_map: Dict[str, asyncpg.Record] = {}
    if fallback_unit_ids:
        fb_rows = await conn.fetch(
            """
            SELECT u.unit_id, u.unit_number, u.floor_no, u.floor_label,
                   u.area_sqm, u.asking_price, u.rent_price, u.status,
                   u.building_id, COALESCE(u.project_id, b.project_id) AS project_id,
                   b.name AS building_name,
                   b.basements_count AS _b_basements, b.has_ground_floor AS _b_ground,
                   b.upper_floors_count AS _b_upper, b.has_annex AS _b_annex,
                   pt.name_ar AS property_type_ar, pt.name_en AS property_type_en
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            LEFT JOIN property_types pt ON u.property_type_id = pt.property_type_id
            WHERE u.unit_id = ANY($1::varchar[])
            """,
            fallback_unit_ids,
        )
        fallback_units_map = {r["unit_id"]: r for r in fb_rows}

    def _to_brief(ur: asyncpg.Record) -> ListingUnitBriefOut:
        fl = ur["floor_label"]
        if not fl and ur["floor_no"] is not None:
            fl = compute_floor_label(ur["floor_no"], ur["_b_basements"] or 0, ur["_b_ground"], ur["_b_upper"], ur["_b_annex"])
        return ListingUnitBriefOut(
            unit_id=ur["unit_id"],
            unit_number=ur["unit_number"],
            floor_no=ur["floor_no"],
            floor_label=fl,
            area_sqm=float(ur["area_sqm"]) if ur["area_sqm"] is not None else None,
            asking_price=float(ur["asking_price"]) if ur["asking_price"] is not None else None,
            rent_price=float(ur["rent_price"]) if ur["rent_price"] is not None else None,
            status=ur["status"],
            property_type_ar=ur["property_type_ar"],
            property_type_en=ur["property_type_en"],
            building_name=ur["building_name"],
        )

    # 3. Build media contexts across all listings
    media_contexts: List[Dict[str, Any]] = []
    target_unit_records: Dict[str, List[asyncpg.Record]] = {}

    for r in rows:
        lid = r["listing_id"]
        scope = (r["target_scope"] or "UNIT").upper()
        if scope in ("UNIT", "MULTI_UNIT"):
            u_recs = lu_by_listing.get(lid) or ([fallback_units_map[r["unit_id"]]] if r["unit_id"] in fallback_units_map else [])
            target_unit_records[lid] = u_recs
            u_ids = [ur["unit_id"] for ur in u_recs]
            b_ids = _ordered_unique(([r["eff_building_id"]] if r["eff_building_id"] else []) + [ur["building_id"] for ur in u_recs if ur["building_id"]])
            p_ids = _ordered_unique(([r["eff_project_id"]] if r["eff_project_id"] else []) + [ur["project_id"] for ur in u_recs if ur["project_id"]])
            media_contexts.append({"listing_id": lid, "target_scope": scope, "unit_ids": u_ids, "building_ids": b_ids, "project_ids": p_ids})
        elif scope == "BUILDING":
            bid = r["eff_building_id"]
            u_recs = b_units_map.get(bid, []) if bid else []
            target_unit_records[lid] = u_recs
            media_contexts.append({
                "listing_id": lid,
                "target_scope": "BUILDING",
                "unit_ids": [],
                "building_ids": [bid] if bid else [],
                "project_ids": [r["eff_project_id"]] if r["eff_project_id"] else [],
            })
        else:  # PROJECT
            pid = r["eff_project_id"]
            u_recs = p_units_map.get(pid, []) if pid else []
            target_unit_records[lid] = u_recs
            media_contexts.append({
                "listing_id": lid,
                "target_scope": "PROJECT",
                "unit_ids": [],
                "building_ids": [],
                "project_ids": [pid] if pid else [],
            })

    media_map = await _fetch_media_for_listings(conn, media_contexts)

    # 4. Assemble final ListingOut list
    items: List[ListingOut] = []
    for r in rows:
        d = dict(r)
        lid = d["listing_id"]
        scope = (d.get("target_scope") or "UNIT").upper()
        d["target_scope"] = scope
        d["building_id"] = d.pop("eff_building_id", None) or d.pop("direct_building_id", None)
        d.pop("direct_building_id", None)
        d["project_id"] = d.pop("eff_project_id", None) or d.pop("direct_project_id", None)
        d.pop("direct_project_id", None)

        b_base = d.pop("_b_basements", 0)
        b_gnd = d.pop("_b_ground", True)
        b_up = d.pop("_b_upper", None)
        b_annex = d.pop("_b_annex", False)
        b_built_area = d.pop("_b_built_area", None)
        b_ask = d.pop("_b_asking_price", None)
        b_rent = d.pop("_b_expected_rent", None)

        raw_po = float(d["price_override"]) if d.get("price_override") is not None else None
        price_override = raw_po if (raw_po is not None and raw_po > 0) else None
        d["price_override"] = price_override

        u_recs = target_unit_records.get(lid, [])
        brief_units = [_to_brief(ur) for ur in u_recs]
        d["units"] = brief_units
        d["units_count"] = len(brief_units)
        avail_units = [u for u in brief_units if u.status == "AVAILABLE"]
        d["available_units_count"] = len(avail_units)

        areas = [u.area_sqm for u in brief_units if u.area_sqm is not None]
        asks = [u.asking_price for u in brief_units if u.asking_price is not None and u.asking_price > 0]
        rents = [u.rent_price for u in brief_units if u.rent_price is not None and u.rent_price > 0]

        avail_areas = [u.area_sqm for u in avail_units if u.area_sqm is not None]
        avail_asks = [u.asking_price for u in avail_units if u.asking_price is not None and u.asking_price > 0]
        avail_rents = [u.rent_price for u in avail_units if u.rent_price is not None and u.rent_price > 0]

        total_area = round(sum(areas), 2) if areas else None
        total_ask = round(sum(asks), 2) if asks else None
        total_rent = round(sum(rents), 2) if rents else None
        avail_area_sum = round(sum(avail_areas), 2) if avail_areas else (0.0 if brief_units else None)
        avail_ask_sum = round(sum(avail_asks), 2) if avail_asks else None
        avail_rent_sum = round(sum(avail_rents), 2) if avail_rents else None
        min_ask = min(avail_asks or asks) if (avail_asks or asks) else None
        min_rent = min(avail_rents or rents) if (avail_rents or rents) else None

        d["total_area_sqm"] = total_area
        d["total_asking_price"] = total_ask
        d["total_rent_price"] = total_rent
        d["available_area_sqm"] = avail_area_sum
        d["available_asking_price"] = avail_ask_sum
        d["available_rent_price"] = avail_rent_sum
        d["min_asking_price"] = min_ask
        d["min_rent_price"] = min_rent

        if scope == "UNIT":
            if not d.get("floor_label") and d.get("floor_no") is not None:
                d["floor_label"] = compute_floor_label(d["floor_no"], b_base or 0, b_gnd, b_up, b_annex)
            d["asking_price"] = price_override if price_override is not None else (float(d["asking_price"]) if d.get("asking_price") is not None else None)
            d["rent_price"] = price_override if price_override is not None else (float(d["rent_price"]) if d.get("rent_price") is not None else None)
            d["area_sqm"] = float(d["area_sqm"]) if d.get("area_sqm") is not None else None
        elif scope == "MULTI_UNIT":
            nums = [u.unit_number for u in brief_units]
            d["unit_number"] = ", ".join(nums[:3]) + (f" (+{len(nums) - 3})" if len(nums) > 3 else "") if nums else "--"
            d["area_sqm"] = total_area
            eff_multi_ask = avail_ask_sum if (0 < len(avail_units) < len(brief_units) and avail_ask_sum) else total_ask
            eff_multi_rent = avail_rent_sum if (0 < len(avail_units) < len(brief_units) and avail_rent_sum) else total_rent
            d["asking_price"] = price_override if price_override is not None else eff_multi_ask
            d["rent_price"] = price_override if price_override is not None else eff_multi_rent
            statuses = {u.status for u in brief_units if u.status}
            d["unit_status"] = list(statuses)[0] if len(statuses) == 1 else ("MIXED" if statuses else None)
            pt_ars = {u.property_type_ar for u in brief_units if u.property_type_ar}
            pt_ens = {u.property_type_en for u in brief_units if u.property_type_en}
            d["property_type_ar"] = list(pt_ars)[0] if len(pt_ars) == 1 else f"مجموعة ({len(brief_units)} وحدات)"
            d["property_type_en"] = list(pt_ens)[0] if len(pt_ens) == 1 else f"Bundle ({len(brief_units)} Units)"
            floors = {u.floor_label for u in brief_units if u.floor_label}
            d["floor_label"] = list(floors)[0] if len(floors) == 1 else ("عدة أدوار" if len(floors) > 1 else None)
        elif scope == "BUILDING":
            d["unit_number"] = d.get("building_name") or d["building_id"] or "مبنى كامل"
            d["property_type_ar"] = f"مبنى كامل ({len(brief_units)} وحدات)"
            d["property_type_en"] = f"Full Building ({len(brief_units)} Units)"
            d["area_sqm"] = float(b_built_area) if b_built_area is not None else total_area
            d["total_area_sqm"] = d["area_sqm"]
            d["asking_price"] = price_override if price_override is not None else (float(b_ask) if b_ask is not None else total_ask)
            d["rent_price"] = price_override if price_override is not None else (total_rent if total_rent is not None else (float(b_rent) if b_rent is not None else None))
            d["unit_status"] = "AVAILABLE" if d["available_units_count"] > 0 else ("MIXED" if brief_units else "ACTIVE")
        else:  # PROJECT
            d["unit_number"] = d.get("project_name_ar") or d.get("project_name_en") or d["project_id"] or "مشروع متكامل"
            d["property_type_ar"] = f"مشروع عقاري ({len(brief_units)} وحدات)"
            d["property_type_en"] = f"Real Estate Project ({len(brief_units)} Units)"
            d["area_sqm"] = total_area
            d["asking_price"] = price_override if price_override is not None else (min_ask or total_ask)
            d["rent_price"] = price_override if price_override is not None else (min_rent or total_rent)
            d["unit_status"] = "AVAILABLE" if d["available_units_count"] > 0 else ("MIXED" if brief_units else "ACTIVE")

        d["media"] = media_map.get(lid, [])
        items.append(ListingOut(**d))

    return items


async def _resolve_and_validate_target(
    conn: asyncpg.Connection,
    requested_scope: Optional[str],
    unit_id: Optional[str],
    unit_ids: Optional[List[str]],
    building_id: Optional[str],
    project_id: Optional[str],
    campaign_id: Optional[str],
) -> Tuple[str, Optional[str], List[str], Optional[str], Optional[str], Optional[str], str]:
    """
    Validates target scope (UNIT / MULTI_UNIT / BUILDING / PROJECT) and resolves unit_ids,
    building_id, project_id, campaign_id, and default auto title label.
    """
    eff_unit_ids = _ordered_unique((unit_ids or []) + ([unit_id] if unit_id and not unit_ids else []))
    eff_building_id = building_id.strip() if isinstance(building_id, str) and building_id.strip() else None
    eff_project_id = project_id.strip() if isinstance(project_id, str) and project_id.strip() else None
    eff_campaign_id = campaign_id.strip() if isinstance(campaign_id, str) and campaign_id.strip() else None

    if eff_campaign_id:
        c_ok = await conn.fetchval("SELECT 1 FROM campaigns WHERE campaign_id = $1", eff_campaign_id)
        if not c_ok:
            raise HTTPException(status_code=404, detail=f"Campaign {eff_campaign_id} not found.")

    if requested_scope:
        scope = requested_scope.upper().strip()
        if scope not in VALID_TARGET_SCOPES:
            raise HTTPException(status_code=400, detail=f"Invalid target_scope '{scope}'. Allowed: {sorted(VALID_TARGET_SCOPES)}")
    else:
        if len(eff_unit_ids) > 1:
            scope = "MULTI_UNIT"
        elif len(eff_unit_ids) == 1:
            scope = "UNIT"
        elif eff_building_id:
            scope = "BUILDING"
        elif eff_project_id:
            scope = "PROJECT"
        else:
            raise HTTPException(status_code=400, detail="Must specify unit_id, unit_ids, building_id, or project_id.")

    auto_label = ""
    primary_unit_id: Optional[str] = None

    if scope in ("UNIT", "MULTI_UNIT"):
        if scope == "UNIT" and len(eff_unit_ids) != 1:
            if len(eff_unit_ids) > 1:
                scope = "MULTI_UNIT"
            else:
                raise HTTPException(status_code=400, detail="UNIT listing requires exactly one unit_id.")
        if not eff_unit_ids:
            raise HTTPException(status_code=400, detail="At least one unit must be selected for UNIT/MULTI_UNIT listing.")

        u_rows = await conn.fetch(
            """
            SELECT u.unit_id, u.unit_number, u.building_id, COALESCE(u.project_id, b.project_id) AS project_id
            FROM units u
            LEFT JOIN buildings b ON u.building_id = b.building_id
            WHERE u.unit_id = ANY($1::varchar[])
            """,
            eff_unit_ids,
        )
        found_map = {r["unit_id"]: r for r in u_rows}
        missing = [uid for uid in eff_unit_ids if uid not in found_map]
        if missing:
            raise HTTPException(status_code=404, detail=f"Unit(s) not found: {', '.join(missing)}")

        primary_unit_id = eff_unit_ids[0]
        b_set = {found_map[uid]["building_id"] for uid in eff_unit_ids if found_map[uid]["building_id"]}
        p_set = {found_map[uid]["project_id"] for uid in eff_unit_ids if found_map[uid]["project_id"]}
        if not eff_building_id and len(b_set) == 1:
            eff_building_id = next(iter(b_set))
        if not eff_project_id and len(p_set) == 1:
            eff_project_id = next(iter(p_set))

        nums = [found_map[uid]["unit_number"] for uid in eff_unit_ids]
        auto_label = nums[0] if len(nums) == 1 else f"{len(nums)} وحدات ({', '.join(nums[:3])})"

    elif scope == "BUILDING":
        if not eff_building_id:
            raise HTTPException(status_code=400, detail="BUILDING listing requires building_id.")
        b_row = await conn.fetchrow("SELECT building_id, name, project_id FROM buildings WHERE building_id = $1", eff_building_id)
        if not b_row:
            raise HTTPException(status_code=404, detail=f"Building {eff_building_id} not found.")
        eff_unit_ids = []
        primary_unit_id = None
        if not eff_project_id:
            eff_project_id = b_row["project_id"]
        auto_label = b_row["name"] or eff_building_id

    else:  # PROJECT
        if not eff_project_id:
            raise HTTPException(status_code=400, detail="PROJECT listing requires project_id.")
        p_row = await conn.fetchrow("SELECT project_id, name_ar, name_en FROM projects WHERE project_id = $1", eff_project_id)
        if not p_row:
            raise HTTPException(status_code=404, detail=f"Project {eff_project_id} not found.")
        eff_unit_ids = []
        primary_unit_id = None
        eff_building_id = None
        auto_label = p_row["name_ar"] or p_row["name_en"] or eff_project_id

    return scope, primary_unit_id, eff_unit_ids, eff_building_id, eff_project_id, eff_campaign_id, auto_label


# ---------------------------------------------------------
# Listings Collection
# ---------------------------------------------------------
@router.get("/listings", response_model=CollectionEnvelope[ListingOut])
async def list_listings(
    source: Optional[str] = Query(None, description="Filter by listing channel (WEBSITE, PORTAL_A, PORTAL_B)"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (PUBLISHED, PAUSED, EXPIRED)"),
    target_scope: Optional[str] = Query(None, description="Filter by scope (UNIT, MULTI_UNIT, BUILDING, PROJECT)"),
    campaign_id: Optional[str] = Query(None, description="Filter by linked marketing campaign ID"),
    city_id: Optional[str] = Query(None, description="Filter by city"),
    property_type_id: Optional[str] = Query(None, description="Filter by property type"),
    search: Optional[str] = Query(None, description="Search title, unit number, building, project or campaign"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = []
    params = []

    if source:
        params.append(source.upper())
        conditions.append(f"UPPER(l.listing_source) = ${len(params)}")

    if status_filter:
        params.append(status_filter.upper())
        conditions.append(f"UPPER(l.status) = ${len(params)}")

    if target_scope:
        params.append(target_scope.upper())
        conditions.append(f"UPPER(COALESCE(l.target_scope, 'UNIT')) = ${len(params)}")

    if campaign_id:
        params.append(campaign_id.strip())
        conditions.append(f"l.campaign_id = ${len(params)}")

    if city_id:
        params.append(city_id)
        conditions.append(f"COALESCE(u.city_id, b.city_id, p.city_id) = ${len(params)}")

    if property_type_id:
        params.append(property_type_id)
        conditions.append(
            f"(u.property_type_id = ${len(params)} OR EXISTS ("
            f"SELECT 1 FROM listing_units lu JOIN units luu ON lu.unit_id = luu.unit_id "
            f"WHERE lu.listing_id = l.listing_id AND luu.property_type_id = ${len(params)}))"
        )

    if search:
        params.append(f"%{search.strip()}%")
        conditions.append(
            f"(l.listing_id ILIKE ${len(params)} OR l.title_en ILIKE ${len(params)} OR l.title_ar ILIKE ${len(params)} "
            f"OR u.unit_number ILIKE ${len(params)} OR b.name ILIKE ${len(params)} "
            f"OR p.name_en ILIKE ${len(params)} OR p.name_ar ILIKE ${len(params)} "
            f"OR camp.name ILIKE ${len(params)} "
            f"OR COALESCE(u.district_name, b.district_name, p.district_name, '') ILIKE ${len(params)} "
            f"OR EXISTS (SELECT 1 FROM listing_units lu JOIN units luu ON lu.unit_id = luu.unit_id "
            f"WHERE lu.listing_id = l.listing_id AND luu.unit_number ILIKE ${len(params)}))"
        )

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"""
        SELECT count(*) 
        FROM listings l
        LEFT JOIN units u ON l.unit_id = u.unit_id
        LEFT JOIN buildings b ON COALESCE(l.building_id, u.building_id) = b.building_id
        LEFT JOIN projects p ON COALESCE(l.project_id, u.project_id, b.project_id) = p.project_id
        LEFT JOIN campaigns camp ON l.campaign_id = camp.campaign_id
        {where_clause}
    """
    total = await conn.fetchval(count_query, *params) or 0

    query = f"""
        {_LISTING_SELECT_BASE}
        {where_clause}
        ORDER BY l.status = 'PUBLISHED' DESC, l.published_at DESC NULLS LAST, l.listing_id DESC
        LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
    """
    rows = await conn.fetch(query, *params, page_size, offset)
    items = await _hydrate_listings(conn, rows)

    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )


# ---------------------------------------------------------
# Single Listing Operations
# ---------------------------------------------------------
@router.get("/listings/{listing_id}", response_model=ResponseEnvelope[ListingOut])
async def get_listing(listing_id: str, conn: asyncpg.Connection = Depends(get_db)):
    row = await conn.fetchrow(
        f"{_LISTING_SELECT_BASE} WHERE l.listing_id = $1",
        listing_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found.")

    items = await _hydrate_listings(conn, [row])
    return ResponseEnvelope(data=items[0])


@router.post("/listings", response_model=ResponseEnvelope[ListingOut], status_code=status.HTTP_201_CREATED)
async def create_listing(payload: ListingCreateIn, conn: asyncpg.Connection = Depends(get_db)):
    scope, primary_unit_id, eff_unit_ids, eff_building_id, eff_project_id, eff_campaign_id, auto_label = (
        await _resolve_and_validate_target(
            conn,
            payload.target_scope,
            payload.unit_id,
            payload.unit_ids,
            payload.building_id,
            payload.project_id,
            payload.campaign_id,
        )
    )

    listing_id = await get_next_id(conn, "listings", "listing")
    ext_id = payload.external_listing_id or f"EXT-LIST-{listing_id}"
    status_str = payload.status.upper() if payload.status else "PUBLISHED"
    published_at = datetime.now(timezone.utc) if status_str == "PUBLISHED" else None

    title_en = payload.title_en or f"{auto_label} - Listing"
    title_ar = payload.title_ar or f"إعلان {auto_label}"

    clean_create_po = payload.price_override if (payload.price_override is not None and float(payload.price_override) > 0) else None
    async with conn.transaction():
        await conn.execute(
            """
            INSERT INTO listings (
                listing_id, target_scope, unit_id, building_id, project_id, campaign_id,
                price_override, listing_source, external_listing_id,
                title_ar, title_en, description_ar, description_en,
                published_at, expires_at, status
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """,
            listing_id, scope, primary_unit_id, eff_building_id, eff_project_id, eff_campaign_id,
            clean_create_po, payload.listing_source.upper(), ext_id,
            title_ar, title_en, payload.description_ar, payload.description_en,
            published_at, payload.expires_at, status_str,
        )
        for idx, uid in enumerate(eff_unit_ids, start=1):
            await conn.execute(
                "INSERT INTO listing_units (listing_id, unit_id, sort_order) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                listing_id, uid, idx,
            )

    return await get_listing(listing_id, conn)


@router.patch("/listings/{listing_id}", response_model=ResponseEnvelope[ListingOut])
async def update_listing(
    listing_id: str,
    payload: ListingUpdateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    existing = await conn.fetchrow("SELECT * FROM listings WHERE listing_id = $1", listing_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found.")

    fields_set = payload.model_fields_set
    target_touched = bool({"target_scope", "unit_id", "unit_ids", "building_id", "project_id"} & fields_set)

    update_fields: List[str] = []
    params: List[Any] = [listing_id]
    new_unit_ids: Optional[List[str]] = None

    if target_touched:
        cur_lu_rows = await conn.fetch("SELECT unit_id FROM listing_units WHERE listing_id = $1 ORDER BY sort_order ASC", listing_id)
        cur_unit_ids = [r["unit_id"] for r in cur_lu_rows]
        req_scope = payload.target_scope if "target_scope" in fields_set else existing.get("target_scope")
        req_uid = payload.unit_id if "unit_id" in fields_set else existing.get("unit_id")
        req_uids = payload.unit_ids if "unit_ids" in fields_set else (cur_unit_ids if req_scope in ("UNIT", "MULTI_UNIT") else None)
        req_bid = payload.building_id if "building_id" in fields_set else existing.get("building_id")
        req_pid = payload.project_id if "project_id" in fields_set else existing.get("project_id")
        req_cid = payload.campaign_id if "campaign_id" in fields_set else existing.get("campaign_id")

        scope, primary_unit_id, eff_unit_ids, eff_building_id, eff_project_id, eff_campaign_id, _ = (
            await _resolve_and_validate_target(conn, req_scope, req_uid, req_uids, req_bid, req_pid, req_cid)
        )
        new_unit_ids = eff_unit_ids
        for col, val in (
            ("target_scope", scope),
            ("unit_id", primary_unit_id),
            ("building_id", eff_building_id),
            ("project_id", eff_project_id),
        ):
            params.append(val)
            update_fields.append(f"{col} = ${len(params)}")
        if "campaign_id" in fields_set:
            params.append(eff_campaign_id)
            update_fields.append(f"campaign_id = ${len(params)}")
    elif "campaign_id" in fields_set:
        cid = payload.campaign_id.strip() if isinstance(payload.campaign_id, str) and payload.campaign_id.strip() else None
        if cid:
            c_ok = await conn.fetchval("SELECT 1 FROM campaigns WHERE campaign_id = $1", cid)
            if not c_ok:
                raise HTTPException(status_code=404, detail=f"Campaign {cid} not found.")
        params.append(cid)
        update_fields.append(f"campaign_id = ${len(params)}")

    if "price_override" in fields_set:
        clean_upd_po = payload.price_override if (payload.price_override is not None and float(payload.price_override) > 0) else None
        params.append(clean_upd_po)
        update_fields.append(f"price_override = ${len(params)}")

    if payload.title_ar is not None:
        params.append(payload.title_ar)
        update_fields.append(f"title_ar = ${len(params)}")

    if payload.title_en is not None:
        params.append(payload.title_en)
        update_fields.append(f"title_en = ${len(params)}")

    if payload.description_ar is not None:
        params.append(payload.description_ar)
        update_fields.append(f"description_ar = ${len(params)}")

    if payload.description_en is not None:
        params.append(payload.description_en)
        update_fields.append(f"description_en = ${len(params)}")

    if payload.listing_source is not None:
        params.append(payload.listing_source.upper())
        update_fields.append(f"listing_source = ${len(params)}")

    if "external_listing_id" in fields_set:
        params.append(payload.external_listing_id)
        update_fields.append(f"external_listing_id = ${len(params)}")

    if "expires_at" in fields_set:
        params.append(payload.expires_at)
        update_fields.append(f"expires_at = ${len(params)}")

    if payload.status is not None:
        st = payload.status.upper()
        params.append(st)
        update_fields.append(f"status = ${len(params)}")
        if st == "PUBLISHED" and not existing["published_at"]:
            update_fields.append("published_at = CURRENT_TIMESTAMP")

    async with conn.transaction():
        if update_fields:
            query = f"UPDATE listings SET {', '.join(update_fields)} WHERE listing_id = $1"
            await conn.execute(query, *params)
        if new_unit_ids is not None:
            await conn.execute("DELETE FROM listing_units WHERE listing_id = $1", listing_id)
            for idx, uid in enumerate(new_unit_ids, start=1):
                await conn.execute(
                    "INSERT INTO listing_units (listing_id, unit_id, sort_order) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                    listing_id, uid, idx,
                )

    return await get_listing(listing_id, conn)


# ---------------------------------------------------------
# Action Endpoints per API.md
# ---------------------------------------------------------
@router.post("/listings/{listing_id}/publish", response_model=ResponseEnvelope[ListingOut])
async def publish_listing(listing_id: str, conn: asyncpg.Connection = Depends(get_db)):
    l = await conn.fetchrow("SELECT listing_id FROM listings WHERE listing_id = $1", listing_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found.")

    await conn.execute("""
        UPDATE listings 
        SET status = 'PUBLISHED', published_at = CURRENT_TIMESTAMP 
        WHERE listing_id = $1
    """, listing_id)
    return await get_listing(listing_id, conn)


@router.post("/listings/{listing_id}/pause", response_model=ResponseEnvelope[ListingOut])
async def pause_listing(listing_id: str, conn: asyncpg.Connection = Depends(get_db)):
    l = await conn.fetchrow("SELECT listing_id FROM listings WHERE listing_id = $1", listing_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found.")

    await conn.execute("UPDATE listings SET status = 'PAUSED' WHERE listing_id = $1", listing_id)
    return await get_listing(listing_id, conn)


@router.post("/listings/{listing_id}/expire", response_model=ResponseEnvelope[ListingOut])
async def expire_listing(listing_id: str, conn: asyncpg.Connection = Depends(get_db)):
    l = await conn.fetchrow("SELECT listing_id FROM listings WHERE listing_id = $1", listing_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found.")

    await conn.execute("""
        UPDATE listings 
        SET status = 'EXPIRED', expires_at = CURRENT_TIMESTAMP 
        WHERE listing_id = $1
    """, listing_id)
    return await get_listing(listing_id, conn)


# ---------------------------------------------------------
# Unit Listings Endpoints per API.md: /units/{id}/listings
# ---------------------------------------------------------
@router.get("/units/{unit_id}/listings", response_model=CollectionEnvelope[ListingOut])
async def get_unit_listings(
    unit_id: str,
    include_parent: bool = Query(False, description="Also include parent building/project listings"),
    conn: asyncpg.Connection = Depends(get_db),
):
    u = await conn.fetchrow(
        "SELECT u.unit_id, u.building_id, COALESCE(u.project_id, b.project_id) AS project_id FROM units u LEFT JOIN buildings b ON u.building_id = b.building_id WHERE u.unit_id = $1",
        unit_id,
    )
    if not u:
        raise HTTPException(status_code=404, detail=f"Unit {unit_id} not found.")

    if include_parent:
        query = f"""
            {_LISTING_SELECT_BASE}
            WHERE l.unit_id = $1
               OR EXISTS (SELECT 1 FROM listing_units lu WHERE lu.listing_id = l.listing_id AND lu.unit_id = $1)
               OR (l.target_scope = 'BUILDING' AND $2::varchar IS NOT NULL AND l.building_id = $2::varchar)
               OR (l.target_scope = 'PROJECT' AND $3::varchar IS NOT NULL AND l.project_id = $3::varchar)
            ORDER BY l.published_at DESC NULLS LAST, l.listing_id DESC
        """
        rows = await conn.fetch(query, unit_id, u["building_id"], u["project_id"])
    else:
        query = f"""
            {_LISTING_SELECT_BASE}
            WHERE l.unit_id = $1
               OR EXISTS (SELECT 1 FROM listing_units lu WHERE lu.listing_id = l.listing_id AND lu.unit_id = $1)
            ORDER BY l.published_at DESC NULLS LAST, l.listing_id DESC
        """
        rows = await conn.fetch(query, unit_id)

    items = await _hydrate_listings(conn, rows)
    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=1, page_size=len(items), total=len(items))
    )


@router.post("/units/{unit_id}/listings", response_model=ResponseEnvelope[ListingOut], status_code=status.HTTP_201_CREATED)
async def create_unit_listing(
    unit_id: str,
    payload: ListingCreateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    payload.unit_id = unit_id
    if not payload.target_scope:
        payload.target_scope = "MULTI_UNIT" if payload.unit_ids and len(payload.unit_ids) > 1 else "UNIT"
    return await create_listing(payload, conn)
