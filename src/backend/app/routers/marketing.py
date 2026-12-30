from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4
from datetime import datetime, timezone
import json
import urllib.parse
from fastapi import APIRouter, Depends, Query, HTTPException, Header, status, Request
import asyncpg
from app.database import get_db, get_next_id
from app.schemas.common import CollectionEnvelope, CollectionMeta, ResponseEnvelope, format_customer_display_name
from app.schemas.marketing import (
    MarketingSummaryOut, ChannelMetric,
    CampaignOut, CampaignCreateIn, CampaignUpdateIn,
    CampaignBillingGenerateIn,
    CampaignLeadOut, CampaignLeadAttachIn,
    LeadEventOut, LeadEventCreateIn,
    CampaignTrackingUrlGenerateIn, CampaignTrackingUrlOut
)

router = APIRouter(tags=["Marketing & Campaigns"])


async def compute_campaigns_pnl_rows(
    conn: asyncpg.Connection,
    channel: Optional[str] = None,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    campaign_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[CampaignOut]:
    """
    Canonical Campaign & True Agency Marketing P&L Query Engine:
    Aggregates per-campaign attribution, CTR/CPC/CPQL, workflow state, and Agency Net Profit/Loss
    across Brokerage (Sale/Rent/Investment), Property Management (PMC), and Owner Ad Contracts.
    """
    conditions: List[str] = []
    params: List[Any] = []

    if campaign_id:
        params.append(campaign_id)
        conditions.append(f"c.campaign_id = ${len(params)}")
    if channel:
        params.append(channel.upper())
        conditions.append(f"UPPER(c.channel) = ${len(params)}")
    if status_filter:
        params.append(status_filter.upper())
        conditions.append(f"UPPER(c.status) = ${len(params)}")
    if search:
        params.append(f"%{search.strip()}%")
        conditions.append(f"(c.name ILIKE ${len(params)} OR c.campaign_id ILIKE ${len(params)})")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT
            c.campaign_id,
            c.organization_id,
            c.name,
            c.channel,
            c.utm_source,
            c.utm_medium,
            c.utm_campaign,
            c.target_property_id,
            c.target_city_id,
            c.owner_customer_id,
            CASE WHEN own.customer_type = 'COMPANY' AND COALESCE(TRIM(own.company_name), '') <> ''
                 THEN own.company_name
                 ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(own.first_name, ''), ' ', COALESCE(own.last_name, ''))), ''), own.company_name)
            END AS owner_name,
            c.management_contract_id,
            mc.contract_number AS management_contract_number,
            c.project_id,
            COALESCE(prj.name_ar, prj.name_en) AS project_name,
            c.building_id,
            bld.name AS building_name,
            c.vendor_id,
            ven.vendor_name,
            COALESCE(c.funding_source, 'AGENCY') AS funding_source,
            COALESCE(c.owner_share_percent, 0) AS owner_share_percent,
            COALESCE(c.payment_terms, 'PREPAID') AS payment_terms,
            c.payment_terms_notes,
            COALESCE(c.actual_spend, 0) AS actual_spend,
            c.rega_ad_license_number,
            c.start_date,
            c.end_date,
            COALESCE(c.budget, 0) AS budget,
            c.status,
            COALESCE(c.impressions_count, 0) AS impressions_count,
            COALESCE(c.clicks_count, 0) AS clicks_count,
            (SELECT count(DISTINCT cl.lead_id) FROM campaign_leads cl WHERE cl.campaign_id = c.campaign_id)::int AS leads_count,
            (
                SELECT count(DISTINCT cl.lead_id)
                FROM campaign_leads cl
                JOIN leads l ON cl.lead_id = l.lead_id
                WHERE cl.campaign_id = c.campaign_id
                  AND (
                      l.status IN ('QUALIFIED', 'CONVERTED', 'WON', 'CLOSED_WON')
                      OR COALESCE(cl.conversion_stage, '') IN ('QUALIFIED', 'OFFER_REQUESTED', 'WON', 'CLOSED_WON')
                      OR EXISTS (SELECT 1 FROM opportunities oq WHERE oq.lead_id = l.lead_id)
                  )
            )::int AS qualified_leads_count,
            (SELECT count(DISTINCT cl.lead_id) FROM campaign_leads cl JOIN leads l ON cl.lead_id = l.lead_id WHERE cl.campaign_id = c.campaign_id AND l.status IN ('LOST', 'DISQUALIFIED'))::int AS lost_leads_count,
            (
                SELECT count(DISTINCT o.opportunity_id)
                FROM campaign_leads cl
                JOIN opportunities o ON o.lead_id = cl.lead_id
                WHERE cl.campaign_id = c.campaign_id
                  AND (
                      o.stage IN ('WON', 'CLOSED_WON')
                      OR EXISTS (SELECT 1 FROM contracts cw WHERE cw.status != 'CANCELLED' AND (cw.opportunity_id = o.opportunity_id OR cw.lead_id = cl.lead_id))
                      OR EXISTS (SELECT 1 FROM tenancies tw WHERE tw.status != 'CANCELLED' AND (tw.opportunity_id = o.opportunity_id OR tw.lead_id = cl.lead_id))
                  )
            )::int AS won_deals_count,
            (
                SELECT COALESCE(SUM(w.deal_val), 0)
                FROM (
                    SELECT DISTINCT ON (o2.opportunity_id)
                        o2.opportunity_id,
                        COALESCE(
                            (SELECT SUM(cw2.contract_value) FROM contracts cw2 WHERE cw2.status != 'CANCELLED' AND (cw2.opportunity_id = o2.opportunity_id OR (cw2.opportunity_id IS NULL AND cw2.lead_id = cl2.lead_id))),
                            (SELECT SUM(tw2.rent_amount) FROM tenancies tw2 WHERE tw2.status != 'CANCELLED' AND (tw2.opportunity_id = o2.opportunity_id OR (tw2.opportunity_id IS NULL AND tw2.lead_id = cl2.lead_id))),
                            NULLIF(cl2.deal_value, 0),
                            o2.expected_value,
                            0
                        ) AS deal_val
                    FROM campaign_leads cl2
                    JOIN opportunities o2 ON o2.lead_id = cl2.lead_id
                    WHERE cl2.campaign_id = c.campaign_id
                      AND (
                          o2.stage IN ('WON', 'CLOSED_WON')
                          OR EXISTS (SELECT 1 FROM contracts cw3 WHERE cw3.status != 'CANCELLED' AND (cw3.opportunity_id = o2.opportunity_id OR cw3.lead_id = cl2.lead_id))
                          OR EXISTS (SELECT 1 FROM tenancies tw3 WHERE tw3.status != 'CANCELLED' AND (tw3.opportunity_id = o2.opportunity_id OR tw3.lead_id = cl2.lead_id))
                      )
                    ORDER BY o2.opportunity_id
                ) w
            )::float AS won_deals_value,
            (SELECT count(*) FROM listings lst WHERE lst.campaign_id = c.campaign_id)::int AS listings_count,
            (SELECT count(*) FROM tasks t WHERE t.campaign_id = c.campaign_id AND t.status IN ('OPEN', 'PENDING', 'IN_PROGRESS'))::int AS open_tasks_count,
            (SELECT t.task_id FROM tasks t WHERE t.campaign_id = c.campaign_id AND t.status IN ('OPEN', 'PENDING', 'IN_PROGRESS') ORDER BY t.created_at ASC LIMIT 1) AS current_task_id,
            (SELECT t.title FROM tasks t WHERE t.campaign_id = c.campaign_id AND t.status IN ('OPEN', 'PENDING', 'IN_PROGRESS') ORDER BY t.created_at ASC LIMIT 1) AS current_task_title,
            -- 1. Agency Brokerage Revenue (Exact pre-VAT brokerage without VAT rounding drift or refundable deposit inflation)
            (
                COALESCE((
                    SELECT ROUND(SUM(
                        CASE
                            WHEN cm_b.gross_brokerage_amount IS NOT NULL AND cm_b.gross_brokerage_amount > 0 THEN cm_b.gross_brokerage_amount
                            WHEN con_b.contract_value IS NOT NULL AND inv.vat_amount > 0 AND ABS(ROUND(con_b.contract_value * 0.025 * 0.15, 2) - inv.vat_amount) <= 0.05
                                THEN ROUND(con_b.contract_value * 0.025, 2)
                            WHEN inv.vat_amount > 0 THEN ROUND(inv.vat_amount / 0.15, 2)
                            WHEN inv.payer_type = 'CUSTOMER' AND COALESCE(inv.transaction_type, 'SALE') != 'RENT' THEN inv.subtotal
                            ELSE 0
                        END
                    ), 2)
                    FROM invoices inv
                    LEFT JOIN contracts con_b ON inv.contract_id = con_b.contract_id
                    LEFT JOIN LATERAL (
                        SELECT cm_i.gross_brokerage_amount
                        FROM commissions cm_i
                        WHERE cm_i.status != 'CANCELLED'
                          AND inv.contract_id IS NOT NULL
                          AND (cm_i.contract_id = inv.contract_id OR cm_i.contract_id = con_b.contract_number)
                        ORDER BY cm_i.commission_id ASC
                        LIMIT 1
                    ) cm_b ON (inv.payer_type = 'CUSTOMER')
                    WHERE inv.status != 'CANCELLED'
                      AND COALESCE(inv.direction, 'AR') = 'AR'
                      AND COALESCE(inv.transaction_type, 'SALE') != 'MARKETING'
                      AND inv.payer_type = 'CUSTOMER'
                      AND (
                          inv.lead_id IN (SELECT cl3.lead_id FROM campaign_leads cl3 WHERE cl3.campaign_id = c.campaign_id)
                          OR inv.opportunity_id IN (
                              SELECT o3.opportunity_id FROM opportunities o3
                              JOIN campaign_leads cl4 ON o3.lead_id = cl4.lead_id
                              WHERE cl4.campaign_id = c.campaign_id
                          )
                      )
                ), 0)
                +
                COALESCE((
                    SELECT ROUND(SUM(
                        COALESCE(
                            (SELECT cw4.contract_value FROM contracts cw4 WHERE cw4.status != 'CANCELLED' AND (cw4.opportunity_id = o4.opportunity_id OR cw4.lead_id = o4.lead_id) ORDER BY cw4.signed_at DESC NULLS LAST LIMIT 1),
                            o4.expected_value,
                            0
                        ) * 0.025
                    ), 2)
                    FROM opportunities o4
                    WHERE o4.stage IN ('WON', 'CLOSED_WON')
                      AND o4.lead_id IN (SELECT cl5.lead_id FROM campaign_leads cl5 WHERE cl5.campaign_id = c.campaign_id)
                      AND NOT EXISTS (
                          SELECT 1 FROM invoices inv2
                          WHERE inv2.status != 'CANCELLED'
                            AND COALESCE(inv2.direction, 'AR') = 'AR'
                            AND inv2.payer_type = 'CUSTOMER'
                            AND (inv2.opportunity_id = o4.opportunity_id OR inv2.lead_id = o4.lead_id)
                      )
                ), 0)
            )::float AS agency_brokerage_revenue,
            -- 2. Agency Property Management (PMC) Fee Revenue on attributed tenancies
            COALESCE((
                SELECT ROUND(SUM(
                    CASE
                        WHEN UPPER(mc_t.fee_type) IN ('PERCENT', 'PERCENTAGE') THEN COALESCE(ten.rent_amount, 0) * (COALESCE(mc_t.fee_rate, 0) / 100.0)
                        WHEN mc_t.fee_type IS NOT NULL THEN COALESCE(mc_t.fee_rate, 0) / GREATEST(
                            (SELECT count(*) FROM units u_cnt
                             WHERE (c.building_id IS NOT NULL AND u_cnt.building_id = c.building_id)
                                OR (c.building_id IS NULL AND c.project_id IS NOT NULL AND u_cnt.project_id = c.project_id)
                            ), 1
                        )
                        ELSE 0
                    END
                ), 2)
                FROM tenancies ten
                LEFT JOIN units tu ON ten.unit_id = tu.unit_id
                LEFT JOIN management_contracts mc_t ON mc_t.status = 'ACTIVE' AND (
                    mc_t.management_contract_id = c.management_contract_id
                    OR EXISTS (SELECT 1 FROM managed_units mu WHERE mu.management_contract_id = mc_t.management_contract_id AND mu.unit_id = ten.unit_id)
                    OR EXISTS (SELECT 1 FROM managed_buildings mb WHERE mb.management_contract_id = mc_t.management_contract_id AND mb.building_id = tu.building_id)
                    OR EXISTS (SELECT 1 FROM managed_projects mp WHERE mp.management_contract_id = mc_t.management_contract_id AND mp.project_id = tu.project_id)
                )
                WHERE ten.status = 'ACTIVE'
                  AND (
                      ten.lead_id IN (SELECT cl6.lead_id FROM campaign_leads cl6 WHERE cl6.campaign_id = c.campaign_id)
                      OR ten.opportunity_id IN (
                          SELECT o6.opportunity_id FROM opportunities o6
                          JOIN campaign_leads cl7 ON o6.lead_id = cl7.lead_id
                          WHERE cl7.campaign_id = c.campaign_id
                      )
                  )
            ), 0)::float AS agency_pmc_revenue,
            -- 3. Owner-funded Ad Contract Revenue (Pre-VAT AR marketing invoices)
            COALESCE((
                SELECT ROUND(SUM(inv_ar.subtotal), 2)
                FROM invoices inv_ar
                WHERE inv_ar.campaign_id = c.campaign_id
                  AND COALESCE(inv_ar.direction, 'AR') = 'AR'
                  AND inv_ar.status != 'CANCELLED'
            ), 0)::float AS owner_ad_revenue,
            -- 4. Internal Broker Commissions Cost on attributed deals
            COALESCE((
                SELECT ROUND(SUM(cm.amount), 2)
                FROM commissions cm
                LEFT JOIN contracts con ON (cm.contract_id = con.contract_id OR cm.contract_id = con.contract_number)
                LEFT JOIN reservations res ON con.reservation_id = res.reservation_id
                LEFT JOIN tenancies ten2 ON (cm.contract_id = ten2.tenancy_id OR cm.contract_id = ten2.contract_number OR con.contract_number = ten2.contract_number)
                WHERE cm.status != 'CANCELLED'
                  AND (
                      con.lead_id IN (SELECT cl8.lead_id FROM campaign_leads cl8 WHERE cl8.campaign_id = c.campaign_id)
                      OR ten2.lead_id IN (SELECT cl9.lead_id FROM campaign_leads cl9 WHERE cl9.campaign_id = c.campaign_id)
                      OR COALESCE(con.opportunity_id, res.opportunity_id, ten2.opportunity_id) IN (
                          SELECT o8.opportunity_id FROM opportunities o8
                          JOIN campaign_leads cl10 ON o8.lead_id = cl10.lead_id
                          WHERE cl10.campaign_id = c.campaign_id
                      )
                  )
            ), 0)::float AS broker_commissions_cost
        FROM campaigns c
        LEFT JOIN customers own ON c.owner_customer_id = own.customer_id
        LEFT JOIN management_contracts mc ON c.management_contract_id = mc.management_contract_id
        LEFT JOIN projects prj ON c.project_id = prj.project_id
        LEFT JOIN buildings bld ON c.building_id = bld.building_id
        LEFT JOIN vendors ven ON c.vendor_id = ven.vendor_id
        {where_clause}
        ORDER BY c.status = 'ACTIVE' DESC, c.start_date DESC NULLS LAST, c.campaign_id DESC
        LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
    """
    rows = await conn.fetch(query, *params, limit, offset)

    items: List[CampaignOut] = []
    for r in rows:
        budget = round(float(r["budget"] or 0.0), 2)
        actual_spend = round(float(r["actual_spend"] or 0.0), 2)
        effective_ad_cost = actual_spend if actual_spend > 0 else budget

        impressions = int(r["impressions_count"] or 0)
        clicks = int(r["clicks_count"] or 0)
        leads_cnt = int(r["leads_count"] or 0)
        qual_cnt = int(r["qualified_leads_count"] or 0)
        lost_cnt = int(r["lost_leads_count"] or 0)
        won_cnt = int(r["won_deals_count"] or 0)
        won_val = round(float(r["won_deals_value"] or 0.0), 2)

        ctr_pct = round((clicks / impressions * 100.0), 2) if impressions > 0 else 0.0
        cpc = round((effective_ad_cost / clicks), 2) if clicks > 0 and effective_ad_cost > 0 else None
        cpl = round((effective_ad_cost / leads_cnt), 2) if leads_cnt > 0 else None
        cpql = round((effective_ad_cost / qual_cnt), 2) if qual_cnt > 0 else None
        conv_rate = round((qual_cnt / leads_cnt * 100.0), 2) if leads_cnt > 0 else 0.0
        roas = round((won_val / effective_ad_cost * 100.0), 2) if effective_ad_cost > 0 else 0.0

        brok_rev = round(float(r["agency_brokerage_revenue"] or 0.0), 2)
        pmc_rev = round(float(r["agency_pmc_revenue"] or 0.0), 2)
        own_ad_rev = round(float(r["owner_ad_revenue"] or 0.0), 2)
        tot_ag_rev = round(brok_rev + pmc_rev + own_ad_rev, 2)
        comm_cost = round(float(r["broker_commissions_cost"] or 0.0), 2)
        net_profit = round(tot_ag_rev - effective_ad_cost - comm_cost, 2)
        net_roi = round((net_profit / effective_ad_cost * 100.0), 2) if effective_ad_cost > 0 else 0.0

        src = r["utm_source"] or (r["channel"] or "portal").lower()
        med = r["utm_medium"] or "cpc"
        cmp = r["utm_campaign"] or r["campaign_id"]
        trk = f"https://recrm.sa/landing?utm_source={src}&utm_medium={med}&utm_campaign={cmp}"

        items.append(CampaignOut(
            campaign_id=r["campaign_id"],
            organization_id=r["organization_id"],
            name=r["name"],
            channel=r["channel"],
            utm_source=r["utm_source"],
            utm_medium=r["utm_medium"],
            utm_campaign=r["utm_campaign"],
            target_property_id=r["target_property_id"],
            target_city_id=r["target_city_id"],
            owner_customer_id=r["owner_customer_id"],
            owner_name=r["owner_name"],
            management_contract_id=r["management_contract_id"],
            management_contract_number=r["management_contract_number"],
            project_id=r["project_id"],
            project_name=r["project_name"],
            building_id=r["building_id"],
            building_name=r["building_name"],
            vendor_id=r["vendor_id"],
            vendor_name=r["vendor_name"],
            funding_source=r["funding_source"] or "AGENCY",
            owner_share_percent=float(r["owner_share_percent"] or 0.0),
            payment_terms=r["payment_terms"] or "PREPAID",
            payment_terms_notes=r["payment_terms_notes"],
            actual_spend=actual_spend,
            rega_ad_license_number=r["rega_ad_license_number"],
            start_date=r["start_date"],
            end_date=r["end_date"],
            budget=budget,
            status=r["status"],
            impressions_count=impressions,
            clicks_count=clicks,
            ctr_pct=ctr_pct,
            cpc=cpc,
            cpql=cpql,
            leads_count=leads_cnt,
            qualified_leads_count=qual_cnt,
            lost_leads_count=lost_cnt,
            won_deals_count=won_cnt,
            won_deals_value=won_val,
            listings_count=int(r["listings_count"] or 0),
            open_tasks_count=int(r["open_tasks_count"] or 0),
            current_task_id=r["current_task_id"],
            current_task_title=r["current_task_title"],
            agency_brokerage_revenue=brok_rev,
            agency_pmc_revenue=pmc_rev,
            owner_ad_revenue=own_ad_rev,
            total_agency_revenue=tot_ag_rev,
            effective_ad_cost=effective_ad_cost,
            broker_commissions_cost=comm_cost,
            net_agency_profit=net_profit,
            net_agency_roi_pct=net_roi,
            roas=roas,
            conversion_rate=conv_rate,
            cost_per_lead=cpl,
            tracking_url=trk,
        ))
    return items


# ---------------------------------------------------------
# Marketing Summary, Vendors & True Agency P&L KPIs
# ---------------------------------------------------------
@router.get("/marketing/vendors", response_model=ResponseEnvelope[List[Dict[str, Any]]])
async def list_marketing_vendors(conn: asyncpg.Connection = Depends(get_db)):
    rows = await conn.fetch(
        "SELECT vendor_id, vendor_name, phone, email, tax_number, status FROM vendors WHERE status = 'ACTIVE' ORDER BY vendor_id LIKE 'ven-mkt-%' DESC, vendor_name ASC"
    )
    return ResponseEnvelope(data=[dict(r) for r in rows])


@router.get("/marketing/form-catalogs", response_model=ResponseEnvelope[Dict[str, Any]])
async def get_marketing_form_catalogs(conn: asyncpg.Connection = Depends(get_db)):
    """
    Unified, pagination-safe catalog endpoint for Campaign Create/Edit & Guided Workflow modals:
    Returns all projects, buildings, property owners/customers, management contracts, and active vendors.
    """
    proj_rows = await conn.fetch(
        """
        SELECT p.project_id, p.name_ar, p.name_en,
               COALESCE(p.name_ar, p.name_en, p.project_id) AS display_name,
               p.owner_customer_id, p.developer_customer_id, p.city_id, p.title_deed_number
        FROM projects p
        ORDER BY COALESCE(p.name_ar, p.name_en) ASC
        """
    )
    bld_rows = await conn.fetch(
        """
        SELECT b.building_id, b.name AS building_name, b.name, b.building_code,
               b.project_id, COALESCE(p.name_ar, p.name_en) AS project_name,
               COALESCE(b.owner_customer_id, p.owner_customer_id, p.developer_customer_id) AS owner_customer_id,
               b.title_deed_number
        FROM buildings b
        LEFT JOIN projects p ON b.project_id = p.project_id
        ORDER BY b.name ASC
        """
    )
    # Prioritize all actual asset/PMC/campaign owners first, plus companies and active customers
    owner_rows = await conn.fetch(
        """
        WITH asset_owner_ids AS (
            SELECT owner_customer_id AS cid FROM projects WHERE owner_customer_id IS NOT NULL
            UNION SELECT developer_customer_id FROM projects WHERE developer_customer_id IS NOT NULL
            UNION SELECT owner_customer_id FROM buildings WHERE owner_customer_id IS NOT NULL
            UNION SELECT owner_customer_id FROM units WHERE owner_customer_id IS NOT NULL
            UNION SELECT customer_id FROM management_contracts WHERE customer_id IS NOT NULL
            UNION SELECT owner_customer_id FROM campaigns WHERE owner_customer_id IS NOT NULL
        )
        SELECT c.customer_id, c.customer_type, c.first_name, c.last_name, c.company_name, c.mobile,
               (c.customer_id IN (SELECT cid FROM asset_owner_ids)) AS is_asset_owner
        FROM customers c
        WHERE c.status = 'ACTIVE'
          AND (c.customer_id IN (SELECT cid FROM asset_owner_ids) OR c.customer_type = 'COMPANY' OR c.created_at >= NOW() - INTERVAL '365 days')
        ORDER BY (c.customer_id IN (SELECT cid FROM asset_owner_ids)) DESC,
                 c.customer_type = 'COMPANY' DESC,
                 c.updated_at DESC NULLS LAST
        LIMIT 500
        """
    )
    owners_out = []
    for r in owner_rows:
        rd = dict(r)
        rd["display_name"] = format_customer_display_name(rd, fallback=rd["customer_id"])
        owners_out.append(rd)

    pmc_rows = await conn.fetch(
        """
        SELECT mc.management_contract_id, mc.contract_number, mc.customer_id, mc.status,
               mc.management_scope, mc.fee_type, CAST(COALESCE(mc.fee_rate, 0) AS FLOAT) AS fee_rate,
               CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> ''
                    THEN c.company_name
                    ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name)
               END AS owner_name,
               ARRAY(SELECT mb.building_id FROM managed_buildings mb WHERE mb.management_contract_id = mc.management_contract_id) AS building_ids,
               ARRAY(SELECT mp.project_id FROM managed_projects mp WHERE mp.management_contract_id = mc.management_contract_id) AS project_ids
        FROM management_contracts mc
        LEFT JOIN customers c ON mc.customer_id = c.customer_id
        ORDER BY mc.status = 'ACTIVE' DESC, mc.start_date DESC NULLS LAST
        """
    )
    vendor_rows = await conn.fetch(
        "SELECT vendor_id, vendor_name, phone, email, tax_number, status FROM vendors WHERE status = 'ACTIVE' ORDER BY vendor_id LIKE 'ven-mkt-%' DESC, vendor_name ASC"
    )

    return ResponseEnvelope(data={
        "projects": [dict(r) for r in proj_rows],
        "buildings": [dict(r) for r in bld_rows],
        "owners": owners_out,
        "management_contracts": [dict(r) for r in pmc_rows],
        "vendors": [dict(r) for r in vendor_rows],
    })


@router.get("/marketing/summary", response_model=ResponseEnvelope[MarketingSummaryOut])
async def get_marketing_summary(conn: asyncpg.Connection = Depends(get_db)):
    all_camps = await compute_campaigns_pnl_rows(conn, limit=5000, offset=0)
    total_campaigns = len(all_camps)
    active_campaigns = sum(1 for c in all_camps if c.status == "ACTIVE")
    total_budget = round(sum(float(c.budget or 0.0) for c in all_camps), 2)
    total_actual_spend = round(sum(float(c.actual_spend or 0.0) for c in all_camps), 2)
    total_eff_cost = round(sum(float(c.effective_ad_cost or 0.0) for c in all_camps), 2)

    total_leads_captured = await conn.fetchval("SELECT count(DISTINCT lead_id) FROM campaign_leads") or 0
    qualified_leads = await conn.fetchval("""
        SELECT count(DISTINCT cl.lead_id)
        FROM campaign_leads cl
        JOIN leads l ON cl.lead_id = l.lead_id
        WHERE l.status IN ('QUALIFIED', 'CONVERTED', 'WON', 'CLOSED_WON')
           OR COALESCE(cl.conversion_stage, '') IN ('QUALIFIED', 'OFFER_REQUESTED', 'WON', 'CLOSED_WON')
           OR EXISTS (SELECT 1 FROM opportunities oq WHERE oq.lead_id = l.lead_id)
    """) or 0

    conversion_rate = round((float(qualified_leads) / float(total_leads_captured) * 100.0), 2) if total_leads_captured > 0 else 0.0
    total_won_val = round(sum(float(c.won_deals_value or 0.0) for c in all_camps), 2)
    overall_roas = round((total_won_val / float(total_eff_cost) * 100.0), 2) if total_eff_cost > 0 else 0.0

    total_ag_rev = round(sum(c.total_agency_revenue for c in all_camps), 2)
    total_comm = round(sum(c.broker_commissions_cost for c in all_camps), 2)
    net_profit = round(sum(c.net_agency_profit for c in all_camps), 2)
    net_roi = round((net_profit / total_eff_cost * 100.0), 2) if total_eff_cost > 0 else 0.0

    pending_ap = float(await conn.fetchval(
        "SELECT COALESCE(SUM(total_amount - amount_paid), 0) FROM invoices WHERE campaign_id IS NOT NULL AND direction = 'AP' AND status = 'PENDING'"
    ) or 0.0)
    pending_ar = float(await conn.fetchval(
        "SELECT COALESCE(SUM(total_amount - amount_paid), 0) FROM invoices WHERE campaign_id IS NOT NULL AND COALESCE(direction, 'AR') = 'AR' AND status = 'PENDING'"
    ) or 0.0)

    chan_map: Dict[str, Dict[str, Any]] = {}
    for c in all_camps:
        ch = c.channel or "OTHER"
        agg = chan_map.setdefault(ch, {
            "channel": ch,
            "campaigns_count": 0,
            "total_budget": 0.0,
            "actual_spend": 0.0,
            "eff_cost": 0.0,
            "total_leads": 0,
            "qualified_leads": 0,
            "agency_net_profit": 0.0,
        })
        agg["campaigns_count"] += 1
        agg["total_budget"] += float(c.budget or 0.0)
        agg["actual_spend"] += float(c.actual_spend or 0.0)
        agg["eff_cost"] += float(c.effective_ad_cost or 0.0)
        agg["total_leads"] += int(c.leads_count or 0)
        agg["qualified_leads"] += int(c.qualified_leads_count or 0)
        agg["agency_net_profit"] += float(c.net_agency_profit or 0.0)

    breakdown = []
    for agg in sorted(chan_map.values(), key=lambda x: (x["total_leads"], x["total_budget"]), reverse=True):
        ec = agg["eff_cost"]
        np = round(agg["agency_net_profit"], 2)
        breakdown.append(ChannelMetric(
            channel=agg["channel"],
            campaigns_count=agg["campaigns_count"],
            total_budget=round(agg["total_budget"], 2),
            actual_spend=round(agg["actual_spend"], 2),
            total_leads=agg["total_leads"],
            qualified_leads=agg["qualified_leads"],
            agency_net_profit=np,
            net_agency_roi_pct=round((np / ec * 100.0), 2) if ec > 0 else 0.0,
        ))

    return ResponseEnvelope(data=MarketingSummaryOut(
        total_campaigns=total_campaigns,
        active_campaigns=active_campaigns,
        total_budget=total_budget,
        total_actual_spend=total_actual_spend,
        total_leads_captured=total_leads_captured,
        qualified_leads_count=qualified_leads,
        overall_conversion_rate=conversion_rate,
        total_won_deals_value=total_won_val,
        overall_roas=overall_roas,
        total_agency_revenue=total_ag_rev,
        total_broker_commissions=total_comm,
        net_agency_profit=net_profit,
        net_agency_roi_pct=net_roi,
        pending_vendor_payables=round(pending_ap, 2),
        pending_owner_receivables=round(pending_ar, 2),
        channel_breakdown=breakdown,
    ))


@router.get("/marketing/pnl", response_model=ResponseEnvelope[Dict[str, Any]])
async def get_marketing_agency_pnl(conn: asyncpg.Connection = Depends(get_db)):
    summary_env = await get_marketing_summary(conn)
    campaigns = await compute_campaigns_pnl_rows(conn, limit=500, offset=0)
    return ResponseEnvelope(data={
        "summary": summary_env.data,
        "campaigns": campaigns,
    })


# ---------------------------------------------------------
# Campaigns CRUD
# ---------------------------------------------------------
@router.get("/campaigns", response_model=CollectionEnvelope[CampaignOut])
async def list_campaigns(
    channel: Optional[str] = Query(None, description="Filter by marketing channel (AQAR, BAYUT, SNAPCHAT_ADS, TIKTOK_ADS, GOOGLE_SEARCH, META_INSTAGRAM)"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE, COMPLETED, PAUSED)"),
    search: Optional[str] = Query(None, description="Search campaign name"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = []
    params = []

    if channel:
        params.append(channel.upper())
        conditions.append(f"UPPER(c.channel) = ${len(params)}")
    if status_filter:
        params.append(status_filter.upper())
        conditions.append(f"UPPER(c.status) = ${len(params)}")
    if search:
        params.append(f"%{search.strip()}%")
        conditions.append(f"(c.name ILIKE ${len(params)} OR c.campaign_id ILIKE ${len(params)})")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    total = await conn.fetchval(f"SELECT count(*) FROM campaigns c {where_clause}", *params) or 0
    items = await compute_campaigns_pnl_rows(
        conn, channel=channel, status_filter=status_filter, search=search, limit=page_size, offset=offset
    )

    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )


@router.post("/campaigns", response_model=ResponseEnvelope[CampaignOut], status_code=status.HTTP_201_CREATED)
async def create_campaign(
    payload: CampaignCreateIn,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    org_id = await conn.fetchval("SELECT organization_id FROM organizations ORDER BY created_at ASC LIMIT 1")
    if not org_id:
        raise HTTPException(status_code=500, detail="No active organization found in system.")

    campaign_id = await get_next_id(conn, "campaigns", "campaign")
    channel = payload.channel.upper() if payload.channel else "AQAR"
    campaign_status = payload.status.upper() if payload.status else "ACTIVE"
    funding = (payload.funding_source or "AGENCY").upper()
    if funding not in ("AGENCY", "OWNER", "SHARED"):
        funding = "AGENCY"
    pay_terms = (payload.payment_terms or "PREPAID").upper()
    if pay_terms not in ("PREPAID", "POSTPAID", "WALLET"):
        pay_terms = "PREPAID"
    owner_pct = float(payload.owner_share_percent or (100.0 if funding == "OWNER" else 0.0))
    if funding == "OWNER":
        owner_pct = 100.0
    elif funding == "AGENCY":
        owner_pct = 0.0

    src = payload.utm_source or channel.lower()
    med = payload.utm_medium or "cpc"
    cmp = payload.name.lower().replace(" ", "_")

    # Auto-resolve owner/project from building or PMC if omitted
    own_id = payload.owner_customer_id
    prj_id = payload.project_id
    bld_id = payload.building_id
    pmc_id = payload.management_contract_id
    if bld_id and (not prj_id or not own_id):
        b_row = await conn.fetchrow("SELECT project_id, owner_customer_id FROM buildings WHERE building_id = $1", bld_id)
        if b_row:
            prj_id = prj_id or b_row["project_id"]
            own_id = own_id or b_row["owner_customer_id"]
    if prj_id and not own_id:
        own_id = await conn.fetchval("SELECT COALESCE(owner_customer_id, developer_customer_id) FROM projects WHERE project_id = $1", prj_id)
    if pmc_id and not own_id:
        own_id = await conn.fetchval("SELECT customer_id FROM management_contracts WHERE management_contract_id = $1", pmc_id)

    vendor_id = payload.vendor_id
    if not vendor_id:
        ch_map = {
            "AQAR": "ven-mkt-aqar",
            "BAYUT": "ven-mkt-bayut",
            "SAHEM": "ven-mkt-sahem",
            "META_INSTAGRAM": "ven-mkt-meta",
            "WHATSAPP_CAMPAIGN": "ven-mkt-whatsapp",
            "GOOGLE_SEARCH": "ven-mkt-google",
            "SNAPCHAT_ADS": "ven-mkt-snapchat",
            "TIKTOK_ADS": "ven-mkt-tiktok",
        }
        cand_v = ch_map.get(channel)
        if cand_v and await conn.fetchval("SELECT 1 FROM vendors WHERE vendor_id = $1", cand_v):
            vendor_id = cand_v

    await conn.execute("""
        INSERT INTO campaigns (
            campaign_id, organization_id, name, channel, start_date, end_date, budget, status,
            utm_source, utm_medium, utm_campaign, target_property_id, target_city_id,
            owner_customer_id, management_contract_id, project_id, building_id, vendor_id,
            funding_source, owner_share_percent, payment_terms, payment_terms_notes, actual_spend, rega_ad_license_number
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8,
            $9, $10, $11, $12, $13,
            $14, $15, $16, $17, $18,
            $19, $20, $21, $22, $23, $24
        )
    """,
        campaign_id, org_id, payload.name, channel, payload.start_date, payload.end_date, payload.budget or 0.0, campaign_status,
        src, med, cmp, payload.target_property_id, payload.target_city_id,
        own_id, pmc_id, prj_id, bld_id, vendor_id,
        funding, owner_pct, pay_terms, payload.payment_terms_notes, payload.actual_spend or 0.0, payload.rega_ad_license_number,
    )

    if payload.start_guided_workflow:
        from app.services.workflow_engine import WorkflowEngine
        await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MKT_DEFINE_SCOPE",
            customer_id=own_id,
            assigned_user_id=x_user_id,
            campaign_id=campaign_id,
        )

    return await get_campaign(campaign_id, conn)


@router.get("/campaigns/{campaign_id}", response_model=ResponseEnvelope[CampaignOut])
async def get_campaign(campaign_id: str, conn: asyncpg.Connection = Depends(get_db)):
    items = await compute_campaigns_pnl_rows(conn, campaign_id=campaign_id, limit=1, offset=0)
    if not items:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")
    return ResponseEnvelope(data=items[0])


@router.post("/campaigns/{campaign_id}/generate-tracking-url", response_model=ResponseEnvelope[CampaignTrackingUrlOut])
async def generate_campaign_tracking_url(
    campaign_id: str,
    payload: Optional[CampaignTrackingUrlGenerateIn] = None,
    conn: asyncpg.Connection = Depends(get_db)
):
    """Generates official UTM marketing tracking URL for real estate digital channels."""
    camp = await conn.fetchrow("SELECT * FROM campaigns WHERE campaign_id = $1", campaign_id)
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found")

    base_url = (payload.base_url if payload and payload.base_url else "https://recrm.sa/landing").rstrip("/")
    src = camp["utm_source"] or (camp["channel"] or "aqar").lower()
    med = camp["utm_medium"] or "cpc"
    cmp = camp["utm_campaign"] or camp["name"].lower().replace(" ", "_")
    content = payload.custom_utm_content if payload and payload.custom_utm_content else None

    params = {
        "utm_source": src,
        "utm_medium": med,
        "utm_campaign": cmp,
    }
    if content:
        params["utm_content"] = content
    if payload and payload.unit_id:
        params["unit_id"] = payload.unit_id

    query_str = urllib.parse.urlencode(params)
    full_url = f"{base_url}?{query_str}"

    out = CampaignTrackingUrlOut(
        campaign_id=campaign_id,
        channel=camp["channel"] or "AQAR",
        full_url=full_url,
        utm_source=src,
        utm_medium=med,
        utm_campaign=cmp,
        utm_content=content
    )
    return ResponseEnvelope(data=out)


@router.patch("/campaigns/{campaign_id}", response_model=ResponseEnvelope[CampaignOut])
async def update_campaign(
    campaign_id: str,
    payload: CampaignUpdateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    existing = await conn.fetchrow("SELECT * FROM campaigns WHERE campaign_id = $1", campaign_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    update_fields = []
    params = [campaign_id]

    if payload.name is not None:
        params.append(payload.name)
        update_fields.append(f"name = ${len(params)}")

    if payload.channel is not None:
        params.append(payload.channel.upper())
        update_fields.append(f"channel = ${len(params)}")

    if payload.start_date is not None:
        params.append(payload.start_date)
        update_fields.append(f"start_date = ${len(params)}")

    if payload.end_date is not None:
        params.append(payload.end_date)
        update_fields.append(f"end_date = ${len(params)}")

    if payload.budget is not None:
        params.append(payload.budget)
        update_fields.append(f"budget = ${len(params)}")

    if payload.status is not None:
        params.append(payload.status.upper())
        update_fields.append(f"status = ${len(params)}")

    if payload.utm_source is not None:
        params.append(payload.utm_source)
        update_fields.append(f"utm_source = ${len(params)}")

    if payload.utm_medium is not None:
        params.append(payload.utm_medium)
        update_fields.append(f"utm_medium = ${len(params)}")

    if payload.target_property_id is not None:
        params.append(payload.target_property_id)
        update_fields.append(f"target_property_id = ${len(params)}")

    if payload.target_city_id is not None:
        params.append(payload.target_city_id)
        update_fields.append(f"target_city_id = ${len(params)}")

    if payload.impressions_count is not None:
        params.append(payload.impressions_count)
        update_fields.append(f"impressions_count = ${len(params)}")

    if payload.clicks_count is not None:
        params.append(payload.clicks_count)
        update_fields.append(f"clicks_count = ${len(params)}")

    for str_col in ("owner_customer_id", "management_contract_id", "project_id", "building_id", "vendor_id", "rega_ad_license_number"):
        val = getattr(payload, str_col, None)
        if val is not None:
            clean_v = val.strip() if isinstance(val, str) and val.strip() != "" else None
            params.append(clean_v)
            update_fields.append(f"{str_col} = ${len(params)}")

    if payload.funding_source is not None:
        fs = payload.funding_source.strip().upper()
        if fs in ("AGENCY", "OWNER", "SHARED"):
            params.append(fs)
            update_fields.append(f"funding_source = ${len(params)}")
            if fs == "OWNER" and payload.owner_share_percent is None:
                params.append(100.0)
                update_fields.append(f"owner_share_percent = ${len(params)}")
            elif fs == "AGENCY" and payload.owner_share_percent is None:
                params.append(0.0)
                update_fields.append(f"owner_share_percent = ${len(params)}")

    if payload.owner_share_percent is not None:
        params.append(float(payload.owner_share_percent))
        update_fields.append(f"owner_share_percent = ${len(params)}")

    if payload.payment_terms is not None:
        pt = payload.payment_terms.strip().upper()
        if pt in ("PREPAID", "POSTPAID", "WALLET"):
            params.append(pt)
            update_fields.append(f"payment_terms = ${len(params)}")

    if payload.payment_terms_notes is not None:
        params.append(payload.payment_terms_notes.strip() or None)
        update_fields.append(f"payment_terms_notes = ${len(params)}")

    if payload.actual_spend is not None:
        params.append(float(payload.actual_spend))
        update_fields.append(f"actual_spend = ${len(params)}")

    if update_fields:
        query = f"UPDATE campaigns SET {', '.join(update_fields)} WHERE campaign_id = $1"
        await conn.execute(query, *params)

    return await get_campaign(campaign_id, conn)


@router.post("/campaigns/{campaign_id}/start-workflow", response_model=ResponseEnvelope[Dict[str, Any]])
async def start_campaign_guided_workflow(
    campaign_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    """Spawns or returns the current active guided workflow task for a marketing campaign."""
    camp = await conn.fetchrow("SELECT * FROM campaigns WHERE campaign_id = $1", campaign_id)
    if not camp:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    open_task = await conn.fetchrow(
        """
        SELECT * FROM tasks
        WHERE campaign_id = $1 AND status IN ('OPEN', 'PENDING', 'IN_PROGRESS')
        ORDER BY created_at ASC LIMIT 1
        """,
        campaign_id,
    )
    if open_task:
        return ResponseEnvelope(data={"campaign_id": campaign_id, "already_active": True, "task": dict(open_task)})

    from app.services.workflow_engine import WorkflowEngine
    async with conn.transaction():
        task_dict, is_new = await WorkflowEngine.spawn_task_from_template(
            conn=conn,
            template_id="TASK_MKT_DEFINE_SCOPE",
            customer_id=camp.get("owner_customer_id"),
            assigned_user_id=x_user_id,
            campaign_id=campaign_id,
        )
    return ResponseEnvelope(data={"campaign_id": campaign_id, "already_active": not is_new, "task": task_dict})


@router.post("/campaigns/{campaign_id}/generate-invoices", response_model=ResponseEnvelope[Dict[str, Any]])
async def generate_campaign_invoices_endpoint(
    campaign_id: str,
    payload: Optional[CampaignBillingGenerateIn] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    """Idempotently generates/updates AR Owner Marketing Invoice and AP Vendor Payable Voucher for a campaign."""
    from app.services.workflow_engine import WorkflowEngine
    try:
        async with conn.transaction():
            res = await WorkflowEngine.generate_campaign_billing_invoices(
                conn=conn,
                campaign_id=campaign_id,
                user_id=x_user_id,
                notes=payload.notes if payload else None,
                force_regenerate=bool(payload.force_regenerate) if payload else False,
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ResponseEnvelope(data=res)


@router.get("/campaigns/{campaign_id}/financials", response_model=ResponseEnvelope[Dict[str, Any]])
async def get_campaign_financials_and_workflow(
    campaign_id: str,
    conn: asyncpg.Connection = Depends(get_db),
):
    """Returns campaign P&L, linked AR/AP invoices, official documents, and guided workflow tasks."""
    camp_env = await get_campaign(campaign_id, conn)
    inv_rows = await conn.fetch(
        """
        SELECT inv.invoice_id, inv.invoice_number, inv.invoice_type, COALESCE(inv.direction, 'AR') AS direction,
               inv.payer_type, inv.payer_customer_id, inv.vendor_id, v.vendor_name,
               CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> ''
                    THEN c.company_name
                    ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name)
               END AS customer_name,
               CAST(COALESCE(inv.subtotal, 0) AS FLOAT) AS subtotal,
               CAST(COALESCE(inv.vat_amount, 0) AS FLOAT) AS vat_amount,
               CAST(COALESCE(inv.total_amount, 0) AS FLOAT) AS total_amount,
               CAST(COALESCE(inv.amount_paid, 0) AS FLOAT) AS amount_paid,
               inv.status, inv.due_date, inv.paid_at, inv.payment_reference, inv.notes
        FROM invoices inv
        LEFT JOIN vendors v ON inv.vendor_id = v.vendor_id
        LEFT JOIN customers c ON inv.payer_customer_id = c.customer_id
        WHERE inv.campaign_id = $1 AND inv.status != 'CANCELLED'
        ORDER BY inv.direction ASC, inv.created_at DESC
        """,
        campaign_id,
    )
    task_rows = await conn.fetch(
        """
        SELECT t.task_id, t.template_id, t.title, t.status, t.priority, t.due_at, t.completed_at,
               t.assigned_user_id, u.full_name AS assigned_user_name, t.completion_payload,
               wt.outcome_transitions, wt.completion_criteria_ar, wt.completion_criteria_en, wt.owner_role
        FROM tasks t
        LEFT JOIN users u ON t.assigned_user_id = u.user_id
        LEFT JOIN workflow_templates wt ON t.template_id = wt.template_id
        WHERE t.campaign_id = $1
        ORDER BY t.created_at ASC, t.task_id ASC
        """,
        campaign_id,
    )
    doc_rows = await conn.fetch(
        """
        SELECT d.document_id, dt.code AS document_type_code, dt.name AS document_type_name,
               d.file_name, d.version_no, d.status, d.issued_at, d.created_at
        FROM documents d
        JOIN document_types dt ON d.document_type_id = dt.document_type_id
        WHERE d.metadata->>'campaign_id' = $1 AND d.status = 'ACTIVE'
        ORDER BY d.created_at DESC
        """,
        campaign_id,
    )
    tasks_out = []
    for tr in task_rows:
        td = dict(tr)
        for j_col in ("outcome_transitions", "completion_payload"):
            if isinstance(td.get(j_col), str):
                try:
                    td[j_col] = json.loads(td[j_col])
                except Exception:
                    pass
        tasks_out.append(td)

    return ResponseEnvelope(data={
        "campaign": camp_env.data,
        "invoices": [dict(r) for r in inv_rows],
        "tasks": tasks_out,
        "documents": [dict(r) for r in doc_rows],
    })


# ---------------------------------------------------------
# Campaign Leads Attribution
# ---------------------------------------------------------
_CAMPAIGN_LEADS_SELECT_SQL = """
    SELECT
        cl.campaign_id,
        c.name AS campaign_name,
        c.channel AS campaign_channel,
        cl.lead_id,
        cl.captured_at,
        cl.conversion_stage,
        l.customer_id,
        COALESCE(
            CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> ''
                 THEN cust.company_name
                 ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name)
            END,
            'Unknown Customer'
        ) AS customer_name,
        cust.mobile AS customer_mobile,
        cust.email AS customer_email,
        l.status AS lead_status,
        l.priority AS lead_priority,
        l.inquiry_type,
        l.listing_id,
        COALESCE(lst.title_ar, lst.title_en) AS listing_title,
        u.full_name AS assigned_agent_name,
        opp_l.stage AS opportunity_stage,
        CAST(COALESCE(con_l.contract_value, ten_l.rent_amount, NULLIF(cl.deal_value, 0), opp_l.expected_value) AS FLOAT) AS deal_value,
        COALESCE(con_l.contract_number, ten_l.contract_number) AS contract_number
    FROM campaign_leads cl
    JOIN campaigns c ON cl.campaign_id = c.campaign_id
    JOIN leads l ON cl.lead_id = l.lead_id
    LEFT JOIN customers cust ON l.customer_id = cust.customer_id
    LEFT JOIN users u ON l.assigned_user_id = u.user_id
    LEFT JOIN listings lst ON l.listing_id = lst.listing_id
    LEFT JOIN LATERAL (
        SELECT o_i.opportunity_id, o_i.stage, o_i.expected_value
        FROM opportunities o_i
        WHERE o_i.lead_id = l.lead_id
        ORDER BY o_i.created_at DESC
        LIMIT 1
    ) opp_l ON TRUE
    LEFT JOIN LATERAL (
        SELECT cw_i.contract_number, cw_i.contract_value
        FROM contracts cw_i
        WHERE cw_i.status != 'CANCELLED'
          AND (cw_i.lead_id = l.lead_id OR (opp_l.opportunity_id IS NOT NULL AND cw_i.opportunity_id = opp_l.opportunity_id))
        ORDER BY cw_i.signed_at DESC NULLS LAST
        LIMIT 1
    ) con_l ON TRUE
    LEFT JOIN LATERAL (
        SELECT tw_i.contract_number, tw_i.rent_amount
        FROM tenancies tw_i
        WHERE tw_i.status != 'CANCELLED'
          AND (tw_i.lead_id = l.lead_id OR (opp_l.opportunity_id IS NOT NULL AND tw_i.opportunity_id = opp_l.opportunity_id))
        ORDER BY tw_i.start_date DESC NULLS LAST
        LIMIT 1
    ) ten_l ON TRUE
"""


@router.get("/campaign-leads", response_model=CollectionEnvelope[CampaignLeadOut])
async def list_all_campaign_leads(
    campaign_id: Optional[str] = Query(None, description="Optional campaign_id filter"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    if campaign_id and campaign_id.strip() and campaign_id.strip().upper() != "ALL":
        cid = campaign_id.strip()
        total = await conn.fetchval("SELECT count(*) FROM campaign_leads WHERE campaign_id = $1", cid) or 0
        rows = await conn.fetch(
            f"{_CAMPAIGN_LEADS_SELECT_SQL} WHERE cl.campaign_id = $1 ORDER BY cl.captured_at DESC LIMIT $2 OFFSET $3",
            cid, page_size, offset,
        )
    else:
        total = await conn.fetchval("SELECT count(*) FROM campaign_leads") or 0
        rows = await conn.fetch(
            f"{_CAMPAIGN_LEADS_SELECT_SQL} ORDER BY cl.captured_at DESC LIMIT $1 OFFSET $2",
            page_size, offset,
        )
    items = [CampaignLeadOut(**dict(r)) for r in rows]
    return CollectionEnvelope(data=items, meta=CollectionMeta(page=page, page_size=page_size, total=total))


@router.get("/campaigns/{campaign_id}/leads", response_model=CollectionEnvelope[CampaignLeadOut])
async def get_campaign_leads(
    campaign_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    conn: asyncpg.Connection = Depends(get_db)
):
    if campaign_id.strip().upper() == "ALL":
        return await list_all_campaign_leads(campaign_id=None, page=page, page_size=page_size, conn=conn)

    # Verify campaign exists
    camp = await conn.fetchrow("SELECT name, channel FROM campaigns WHERE campaign_id = $1", campaign_id)
    if not camp:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    offset = (page - 1) * page_size
    total = await conn.fetchval("SELECT count(*) FROM campaign_leads WHERE campaign_id = $1", campaign_id) or 0

    rows = await conn.fetch(
        f"{_CAMPAIGN_LEADS_SELECT_SQL} WHERE cl.campaign_id = $1 ORDER BY cl.captured_at DESC LIMIT $2 OFFSET $3",
        campaign_id, page_size, offset,
    )

    items = [CampaignLeadOut(**dict(r)) for r in rows]
    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )


@router.post("/campaigns/{campaign_id}/leads/{lead_id}", response_model=ResponseEnvelope[CampaignLeadOut], status_code=status.HTTP_201_CREATED)
async def attach_lead_to_campaign_path(
    campaign_id: str,
    lead_id: str,
    conn: asyncpg.Connection = Depends(get_db)
):
    # Check campaign and lead exist
    c = await conn.fetchrow("SELECT name, channel FROM campaigns WHERE campaign_id = $1", campaign_id)
    if not c:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")
    l = await conn.fetchrow("SELECT * FROM leads WHERE lead_id = $1", lead_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Lead {lead_id} not found.")

    captured_at = datetime.now(timezone.utc)
    # Insert or ignore if already attached
    await conn.execute("""
        INSERT INTO campaign_leads (campaign_id, lead_id, captured_at)
        VALUES ($1, $2, $3)
        ON CONFLICT (campaign_id, lead_id) DO UPDATE SET captured_at = EXCLUDED.captured_at
    """, campaign_id, lead_id, captured_at)

    # Automatically add a lead event to lead_events
    lead_event_id = await get_next_id(conn, "lead_events", "lead_event")
    meta_json = json.dumps({"campaign_id": str(campaign_id), "campaign_name": c["name"], "channel": c["channel"]})
    await conn.execute("""
        INSERT INTO lead_events (lead_event_id, lead_id, event_type, event_at, metadata_json)
        VALUES ($1, $2, 'CAMPAIGN_ATTRIBUTED', $3, $4::jsonb)
    """, lead_event_id, lead_id, captured_at, meta_json)

    # Fetch and return complete lead info
    row = await conn.fetchrow("""
        SELECT 
            cl.campaign_id,
            c.name AS campaign_name,
            c.channel AS campaign_channel,
            cl.lead_id,
            cl.captured_at,
            l.customer_id,
            COALESCE(CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END, 'Unknown Customer') AS customer_name,
            cust.mobile AS customer_mobile,
            cust.email AS customer_email,
            l.status AS lead_status,
            l.priority AS lead_priority,
            l.inquiry_type,
            u.full_name AS assigned_agent_name
        FROM campaign_leads cl
        JOIN campaigns c ON cl.campaign_id = c.campaign_id
        JOIN leads l ON cl.lead_id = l.lead_id
        LEFT JOIN customers cust ON l.customer_id = cust.customer_id
        LEFT JOIN users u ON l.assigned_user_id = u.user_id
        WHERE cl.campaign_id = $1 AND cl.lead_id = $2
    """, campaign_id, lead_id)

    return ResponseEnvelope(data=CampaignLeadOut(**dict(row)))


@router.post("/campaigns/{campaign_id}/leads", response_model=ResponseEnvelope[CampaignLeadOut], status_code=status.HTTP_201_CREATED)
async def attach_lead_to_campaign_body(
    campaign_id: str,
    payload: CampaignLeadAttachIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    return await attach_lead_to_campaign_path(campaign_id, payload.lead_id, conn)


# ---------------------------------------------------------
# Lead Events Stream & Timeline
# ---------------------------------------------------------
@router.get("/lead-events", response_model=CollectionEnvelope[LeadEventOut])
async def list_lead_events(
    lead_id: Optional[str] = Query(None, description="Filter by specific lead ID"),
    campaign_id: Optional[str] = Query(None, description="Filter by marketing campaign ID"),
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    conn: asyncpg.Connection = Depends(get_db)
):
    offset = (page - 1) * page_size
    conditions = []
    params = []

    if lead_id:
        params.append(lead_id)
        conditions.append(f"le.lead_id = ${len(params)}")

    if campaign_id:
        params.append(campaign_id.strip())
        conditions.append(f"COALESCE(cl.campaign_id, l.campaign_id, le.metadata_json->>'campaign_id') = ${len(params)}")

    if event_type:
        params.append(event_type.upper())
        conditions.append(f"UPPER(le.event_type) = ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"""
        SELECT count(*)
        FROM lead_events le
        JOIN leads l ON le.lead_id = l.lead_id
        LEFT JOIN campaign_leads cl ON l.lead_id = cl.lead_id
        {where_clause}
    """
    total = await conn.fetchval(count_query, *params) or 0

    query = f"""
        SELECT 
            le.lead_event_id,
            le.lead_id,
            le.event_type,
            le.event_at,
            le.metadata_json,
            COALESCE(CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END, 'Unknown') AS customer_name,
            cust.mobile AS customer_mobile,
            l.status AS lead_status,
            COALESCE(c.campaign_id, l.campaign_id, le.metadata_json->>'campaign_id') AS campaign_id,
            c.name AS campaign_name
        FROM lead_events le
        JOIN leads l ON le.lead_id = l.lead_id
        LEFT JOIN customers cust ON l.customer_id = cust.customer_id
        LEFT JOIN campaign_leads cl ON l.lead_id = cl.lead_id
        LEFT JOIN campaigns c ON COALESCE(cl.campaign_id, l.campaign_id) = c.campaign_id
        {where_clause}
        ORDER BY le.event_at DESC
        LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
    """
    rows = await conn.fetch(query, *params, page_size, offset)

    items = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("metadata_json"), str):
            try:
                d["metadata_json"] = json.loads(d["metadata_json"])
            except Exception:
                pass
        items.append(LeadEventOut(**d))

    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=page, page_size=page_size, total=total)
    )


@router.post("/lead-events", response_model=ResponseEnvelope[LeadEventOut], status_code=status.HTTP_201_CREATED)
async def record_lead_event(
    payload: LeadEventCreateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    if not payload.lead_id:
        raise HTTPException(status_code=400, detail="lead_id is required.")

    # Check lead exists
    l = await conn.fetchrow("SELECT lead_id FROM leads WHERE lead_id = $1", payload.lead_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Lead {payload.lead_id} not found.")

    event_id = await get_next_id(conn, "lead_events", "lead_event")
    event_at = payload.event_at or datetime.now(timezone.utc)
    meta_json = json.dumps(payload.metadata_json or {})

    await conn.execute("""
        INSERT INTO lead_events (lead_event_id, lead_id, event_type, event_at, metadata_json)
        VALUES ($1, $2, $3, $4, $5::jsonb)
    """, event_id, payload.lead_id, payload.event_type.upper(), event_at, meta_json)

    row = await conn.fetchrow("""
        SELECT 
            le.lead_event_id,
            le.lead_id,
            le.event_type,
            le.event_at,
            le.metadata_json,
            COALESCE(CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END, 'Unknown') AS customer_name,
            cust.mobile AS customer_mobile,
            l.status AS lead_status,
            c.name AS campaign_name
        FROM lead_events le
        JOIN leads l ON le.lead_id = l.lead_id
        LEFT JOIN customers cust ON l.customer_id = cust.customer_id
        LEFT JOIN campaign_leads cl ON l.lead_id = cl.lead_id
        LEFT JOIN campaigns c ON cl.campaign_id = c.campaign_id
        WHERE le.lead_event_id = $1
    """, event_id)

    d = dict(row)
    if isinstance(d.get("metadata_json"), str):
        try:
            d["metadata_json"] = json.loads(d["metadata_json"])
        except Exception:
            pass

    return ResponseEnvelope(data=LeadEventOut(**d))


@router.get("/leads/{lead_id}/events", response_model=CollectionEnvelope[LeadEventOut])
async def get_lead_events_timeline(
    lead_id: str,
    conn: asyncpg.Connection = Depends(get_db)
):
    l = await conn.fetchrow("SELECT lead_id FROM leads WHERE lead_id = $1", lead_id)
    if not l:
        raise HTTPException(status_code=404, detail=f"Lead {lead_id} not found.")

    rows = await conn.fetch("""
        SELECT 
            le.lead_event_id,
            le.lead_id,
            le.event_type,
            le.event_at,
            le.metadata_json,
            COALESCE(CASE WHEN cust.customer_type = 'COMPANY' AND COALESCE(TRIM(cust.company_name), '') <> '' THEN cust.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(cust.first_name, ''), ' ', COALESCE(cust.last_name, ''))), ''), cust.company_name) END, 'Unknown') AS customer_name,
            cust.mobile AS customer_mobile,
            l.status AS lead_status,
            c.name AS campaign_name
        FROM lead_events le
        JOIN leads l ON le.lead_id = l.lead_id
        LEFT JOIN customers cust ON l.customer_id = cust.customer_id
        LEFT JOIN campaign_leads cl ON l.lead_id = cl.lead_id
        LEFT JOIN campaigns c ON cl.campaign_id = c.campaign_id
        WHERE le.lead_id = $1
        ORDER BY le.event_at ASC
    """, lead_id)

    items = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("metadata_json"), str):
            try:
                d["metadata_json"] = json.loads(d["metadata_json"])
            except Exception:
                pass
        items.append(LeadEventOut(**d))

    return CollectionEnvelope(
        data=items,
        meta=CollectionMeta(page=1, page_size=len(items), total=len(items))
    )


@router.post("/leads/{lead_id}/events", response_model=ResponseEnvelope[LeadEventOut], status_code=status.HTTP_201_CREATED)
async def create_event_for_lead(
    lead_id: str,
    payload: LeadEventCreateIn,
    conn: asyncpg.Connection = Depends(get_db)
):
    payload.lead_id = lead_id
    return await record_lead_event(payload, conn)
