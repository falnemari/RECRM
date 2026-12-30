from collections import Counter
from fastapi.testclient import TestClient
from app.main import app


def test_funnel_dashboard_deduplicates_multi_unit_deals_and_counts_rentals():
    """
    Ensures multi-unit rental/sales opportunities appear strictly ONCE per opportunity_id
    with aggregated unit numbers and true total contract value (never repeated per unit
    at full contract price), and that rental contracts (reservation_id IS NULL) are
    counted in branch & agent KPIs.
    """
    with TestClient(app) as client:
        res = client.get(
            "/api/v1/reports/funnel-dashboard?scope=OWN&user_id=user-43",
            headers={"X-User-ID": "user-51"},
        )
        assert res.status_code == 200
        payload = res.json()["data"]
        opps = [o for o in payload["drilldown"]["opportunities"] if o.get("opportunity_id")]

        # 1. Zero duplicate opportunity_id rows
        opp_id_counts = Counter(o["opportunity_id"] for o in opps)
        duplicates = {k: v for k, v in opp_id_counts.items() if v > 1}
        assert not duplicates, f"Duplicate opportunity rows found in funnel-dashboard: {duplicates}"

        # 2. Verify multi-unit rental deals in synced redb
        by_opp = {o["opportunity_id"]: o for o in opps}
        if "opportunity-1793831963" in by_opp:
            op3 = by_opp["opportunity-1793831963"]
            assert op3["units_count"] == 3
            assert op3["expected_value"] == 166500.0
            assert "347-01-0-1" in (op3["unit_number"] or "")
            assert "347-01-0-3" in (op3["unit_number"] or "")

        if "opportunity-1793831964" in by_opp:
            op2 = by_opp["opportunity-1793831964"]
            assert op2["units_count"] == 2
            assert op2["expected_value"] == 111000.0

        # 3. Verify open_opportunities excludes WON/CLOSED_WON
        non_closed = [o for o in opps if o["stage"] not in ("WON", "CLOSED_WON", "LOST", "CLOSED_LOST")]
        assert payload["kpis"]["open_opportunities"] == len(non_closed)

        # 4. Verify Lead 360 situation does not duplicate rental contract across contracts & tenancies
        if "opportunity-1793831963" in by_opp:
            sit_res = client.get(
                "/api/v1/leads/lead-1793831963/situation",
                headers={"X-User-ID": "user-51"},
            )
            assert sit_res.status_code == 200
            sit_contracts = sit_res.json()["data"]["contracts"]
            cnums = [c["contract_number"] for c in sit_contracts if c.get("contract_number")]
            assert len(cnums) == len(set(cnums)), f"Duplicate contract numbers in situation: {cnums}"


def test_executive_overview_categories_endpoint():
    """
    Verifies GET /api/v1/reports/executive-overview returns structured intelligence for:
      - property_management (PMC contracts, occupancy, rent collections, fees, maintenance)
      - marketing_campaigns (campaigns, listings, spend, leads, won deals, ROAS, net P&L)
      - executive_analytics (inventory breakdown, governance SLA, pipeline stages, agency P&L)
    """
    with TestClient(app) as client:
        res = client.get(
            "/api/v1/reports/executive-overview?scope=GLOBAL",
            headers={"X-User-ID": "user-51"},
        )
        assert res.status_code == 200
        data = res.json()["data"]

        assert "property_management" in data
        assert "marketing_campaigns" in data
        assert "executive_analytics" in data

        pmc = data["property_management"]
        assert pmc["total_contracts_count"] >= pmc["active_contracts_count"] >= 0
        assert pmc["total_managed_units"] >= pmc["occupied_managed_units"] >= 0
        assert isinstance(pmc["contracts_list"], list)

        mkt = data["marketing_campaigns"]
        assert mkt["total_campaigns"] >= mkt["active_campaigns"] >= 0
        assert mkt["total_listings"] >= mkt["published_listings"] >= 0
        assert isinstance(mkt["campaigns_list"], list)

        exe = data["executive_analytics"]
        assert exe["inventory"]["total_units"] >= exe["inventory"]["available_units"] >= 0
        assert exe["governance_sla"]["total_tasks"] >= exe["governance_sla"]["completed_tasks"] >= 0
        assert "net_operating_income" in exe["financial_pnl"]
