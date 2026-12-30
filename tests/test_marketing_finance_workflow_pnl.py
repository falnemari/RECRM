import os
import sys
import pytest
import asyncpg
from httpx import AsyncClient, ASGITransport

os.environ["DB_NAME"] = "redb"
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))

from app.config import settings
settings.DB_NAME = "redb"
from app.main import app
from app.database import init_db_pool, close_db_pool


@pytest.mark.asyncio
async def test_marketing_contracts_billing_workflow_pnl_and_autopaused_listings():
    assert settings.DB_NAME == "redb"

    created_doc_ids = []
    created_camp_ids = []
    created_listing_ids = []
    created_unit_ids = []
    created_lead_ids = []
    created_opp_ids = []
    created_inv_ids = []
    created_comm_ids = []
    created_con_ids = []
    created_prj_id = None
    created_bld_id = None
    created_cust_id = None

    await init_db_pool()
    conn = await asyncpg.connect(settings.asyncpg_dsn)
    try:
        org_id = await conn.fetchval("SELECT organization_id FROM organizations ORDER BY created_at ASC LIMIT 1")
        city_id = await conn.fetchval("SELECT city_id FROM cities LIMIT 1")
        pt_id = await conn.fetchval("SELECT property_type_id FROM property_types LIMIT 1")
        admin_id = await conn.fetchval(
            """
            SELECT u.user_id FROM users u
            JOIN user_roles ur ON u.user_id = ur.user_id
            JOIN roles r ON ur.role_id = r.role_id
            WHERE r.role_code IN ('SYS_ADMIN', 'FINANCE', 'ACCOUNTANT') AND u.status = 'ACTIVE'
            ORDER BY r.role_code = 'SYS_ADMIN' DESC LIMIT 1
            """
        ) or "user-51"
        headers = {"X-User-ID": admin_id}

        # Seed dedicated test owner, project, & building with real title deed
        created_cust_id = "test-mkt-owner-9901"
        created_prj_id = "test-mkt-prj-9901"
        created_bld_id = "test-mkt-bld-9901"
        await conn.execute(
            """
            INSERT INTO customers (customer_id, organization_id, customer_type, first_name, last_name, mobile, status, created_at, updated_at)
            VALUES ($1, $2, 'INDIVIDUAL', 'سلمان', 'العقيل', '+966509911223', 'ACTIVE', NOW(), NOW())
            ON CONFLICT (customer_id) DO NOTHING
            """,
            created_cust_id, org_id,
        )
        await conn.execute(
            """
            INSERT INTO projects (project_id, organization_id, name_ar, name_en, owner_customer_id, city_id, title_deed_number, status)
            VALUES ($1, $2, 'مشروع المجمع الطبي الحديث', 'Modern Medical Park', $3, $4, '1000998877', 'ACTIVE')
            ON CONFLICT (project_id) DO UPDATE SET title_deed_number = EXCLUDED.title_deed_number
            """,
            created_prj_id, org_id, created_cust_id, city_id,
        )
        await conn.execute(
            """
            INSERT INTO buildings (building_id, project_id, building_code, name, city_id, owner_customer_id, title_deed_number, floors_count)
            VALUES ($1, $2, 'BLD-MKT-9901', 'برج العيادات الطبية النموذجي', $3, $4, '3409988771', 4)
            ON CONFLICT (building_id) DO UPDATE SET project_id = EXCLUDED.project_id, owner_customer_id = EXCLUDED.owner_customer_id, title_deed_number = EXCLUDED.title_deed_number
            """,
            created_bld_id, created_prj_id, city_id, created_cust_id,
        )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Verify /api/v1/marketing/form-catalogs returns projects, buildings, owners, management_contracts, vendors without 422
            cat_res = await client.get("/api/v1/marketing/form-catalogs", headers=headers)
            assert cat_res.status_code == 200, cat_res.text
            cats = cat_res.json()["data"]
            assert any(b["building_id"] == created_bld_id and b["building_name"] == "برج العيادات الطبية النموذجي" for b in cats["buildings"])
            assert any(o["customer_id"] == created_cust_id for o in cats["owners"])
            assert len(cats["vendors"]) > 0
            # ------------------------------------------------------------------
            # 1. Campaign Creation + Document Anti-Duplication & Real Hydration
            # ------------------------------------------------------------------
            c_res = await client.post(
                "/api/v1/campaigns",
                headers=headers,
                json={
                    "name": "حملة اختبار حوكمة الدعاية والفوترة",
                    "channel": "AQAR",
                    "building_id": created_bld_id,
                    "funding_source": "SHARED",
                    "owner_share_percent": 50.0,
                    "budget": 4000.0,
                    "rega_ad_license_number": "7200887766",
                    "status": "PAUSED",
                    "start_guided_workflow": False,
                },
            )
            assert c_res.status_code == 201, c_res.text
            camp1 = c_res.json()["data"]
            camp1_id = camp1["campaign_id"]
            created_camp_ids.append(camp1_id)
            assert camp1["owner_customer_id"] == created_cust_id
            assert camp1["vendor_id"] == "ven-mkt-aqar"

            # Click "عقد دعاية" twice -> MUST return exact same document_id (no duplicates!)
            d1_res = await client.post(
                "/api/v1/documents/generate",
                headers=headers,
                json={
                    "document_type_code": "ADVERTISING_MEDIA_CONTRACT",
                    "custom_payload": {"campaign_id": camp1_id},
                },
            )
            assert d1_res.status_code == 201, d1_res.text
            doc1 = d1_res.json()["data"]
            created_doc_ids.append(doc1["document_id"])

            d2_res = await client.post(
                "/api/v1/documents/generate",
                headers=headers,
                json={
                    "document_type_code": "ADVERTISING_MEDIA_CONTRACT",
                    "custom_payload": {"campaign_id": camp1_id},
                },
            )
            assert d2_res.status_code == 201, d2_res.text
            doc2 = d2_res.json()["data"]
            assert doc2["document_id"] == doc1["document_id"], "Duplicate campaign ad contract should NOT be created!"
            assert "سلمان العقيل" in (doc2.get("customer_name") or "")
            assert doc2["metadata"].get("deed_number") == "3409988771"
            assert doc2["metadata"].get("property_name") != "العقار الاستثماري"

            # Verify REGA_AD_AUTHORIZATION & CAMPAIGN_EXECUTION_ORDER also generate cleanly on project-linked campaign
            for extra_code in ("REGA_AD_AUTHORIZATION", "CAMPAIGN_EXECUTION_ORDER"):
                ex_res = await client.post(
                    "/api/v1/documents/generate",
                    headers=headers,
                    json={"document_type_code": extra_code, "custom_payload": {"campaign_id": camp1_id}},
                )
                assert ex_res.status_code == 201, ex_res.text
                created_doc_ids.append(ex_res.json()["data"]["document_id"])

            # Force new version -> archives v1 and creates v2
            d3_res = await client.post(
                "/api/v1/documents/generate",
                headers=headers,
                json={
                    "document_type_code": "ADVERTISING_MEDIA_CONTRACT",
                    "custom_payload": {"campaign_id": camp1_id, "force_new_version": True},
                },
            )
            assert d3_res.status_code == 201, d3_res.text
            doc3 = d3_res.json()["data"]
            created_doc_ids.append(doc3["document_id"])
            assert doc3["document_id"] != doc1["document_id"]
            assert doc3["version_no"] == 2
            old_st = await conn.fetchval("SELECT status FROM documents WHERE document_id = $1", doc1["document_id"])
            assert old_st == "ARCHIVED"

            # ------------------------------------------------------------------
            # 2. Financial & Accounting Integration (AR Owner + AP Vendor + Cash Inflow Guard)
            # ------------------------------------------------------------------
            fin_before = (await client.get("/api/v1/reports/finance-dashboard", headers=headers)).json()["data"]
            inflow_before = float(fin_before["kpis"]["actual_collected_cash"])

            inv_gen_res = await client.post(f"/api/v1/campaigns/{camp1_id}/generate-invoices", headers=headers, json={})
            assert inv_gen_res.status_code == 200, inv_gen_res.text
            gen_invs = inv_gen_res.json()["data"]["invoices"]
            assert len(gen_invs) == 2
            for gi in gen_invs:
                created_inv_ids.append(gi["invoice_id"])

            ar_inv = next(i for i in gen_invs if i["direction"] == "AR")
            ap_inv = next(i for i in gen_invs if i["direction"] == "AP")
            assert ar_inv["subtotal"] == 2000.0 and ar_inv["total_amount"] == 2300.0  # 50% owner share + 15% VAT
            assert ap_inv["subtotal"] == 4000.0 and ap_inv["total_amount"] == 4600.0  # Full vendor media spend + 15% VAT

            # Idempotency check: second call does NOT duplicate AR or AP invoices
            inv_gen_res2 = await client.post(f"/api/v1/campaigns/{camp1_id}/generate-invoices", headers=headers, json={})
            assert inv_gen_res2.status_code == 200
            gen_invs2 = inv_gen_res2.json()["data"]["invoices"]
            assert {i["invoice_id"] for i in gen_invs2} == {ar_inv["invoice_id"], ap_inv["invoice_id"]}

            # Verify visible in GET /api/v1/invoices with direction filter
            list_ap = await client.get(f"/api/v1/invoices?campaign_id={camp1_id}&direction=AP", headers=headers)
            assert list_ap.status_code == 200
            assert len(list_ap.json()["data"]) == 1
            assert list_ap.json()["data"][0]["invoice_id"] == ap_inv["invoice_id"]

            # Pay AP vendor voucher -> updates campaigns.actual_spend to 4000.0 WITHOUT inflating AR cash inflow!
            pay_ap = await client.post(
                f"/api/v1/invoices/{ap_inv['invoice_id']}/collect",
                headers=headers,
                json={"payment_method": "BANK_TRANSFER", "payment_reference": "AP-VCH-9901"},
            )
            assert pay_ap.status_code == 200, pay_ap.text

            camp1_after_pay = (await client.get(f"/api/v1/campaigns/{camp1_id}", headers=headers)).json()["data"]
            assert camp1_after_pay["actual_spend"] == 4000.0

            fin_after_ap = (await client.get("/api/v1/reports/finance-dashboard", headers=headers)).json()["data"]
            assert round(float(fin_after_ap["kpis"]["actual_collected_cash"]), 2) == round(inflow_before, 2), (
                "Paying an AP vendor payable must NOT inflate AR actual_collected_cash!"
            )

            # ------------------------------------------------------------------
            # 3. Guided Sequential 6-Step Campaign Workflow + REGA Auto-Pause
            # ------------------------------------------------------------------
            u1_id = "test-mkt-unit-9901"
            u2_id = "test-mkt-unit-9902"
            created_unit_ids.extend([u1_id, u2_id])
            for idx, uid in enumerate((u1_id, u2_id), start=1):
                await conn.execute(
                    """
                    INSERT INTO units (unit_id, building_id, property_type_id, city_id, owner_customer_id, unit_number, status, rent_price, area_sqm)
                    VALUES ($1, $2, $3, $4, $5, $6, 'AVAILABLE', 60000, 110)
                    ON CONFLICT (unit_id) DO UPDATE SET status = 'AVAILABLE'
                    """,
                    uid, created_bld_id, pt_id, city_id, created_cust_id, f"CLN-990{idx}",
                )

            c2_res = await client.post(
                "/api/v1/campaigns",
                headers=headers,
                json={
                    "name": "حملة مسار العمل المتسلسل والربحية",
                    "channel": "META_INSTAGRAM",
                    "funding_source": "AGENCY",
                    "budget": 5000.0,
                    "status": "PAUSED",
                    "start_guided_workflow": True,
                },
            )
            assert c2_res.status_code == 201, c2_res.text
            camp2 = c2_res.json()["data"]
            camp2_id = camp2["campaign_id"]
            created_camp_ids.append(camp2_id)
            assert camp2["open_tasks_count"] == 1
            t1_id = camp2["current_task_id"]

            # Create a DRAFT listing attached to camp2
            lst_draft_res = await client.post(
                "/api/v1/listings",
                headers=headers,
                json={
                    "target_scope": "UNIT",
                    "unit_id": u1_id,
                    "campaign_id": camp2_id,
                    "listing_source": "PORTAL",
                    "title_ar": "إعلان عيادة طبية تجريبي",
                    "status": "DRAFT",
                },
            )
            assert lst_draft_res.status_code == 201, lst_draft_res.text
            draft_lst_id = lst_draft_res.json()["data"]["listing_id"]
            created_listing_ids.append(draft_lst_id)

            # Step 1/6: TASK_MKT_DEFINE_SCOPE -> TASK_MKT_OWNER_AD_AUTH
            s1 = await client.post(
                f"/api/v1/tasks/{t1_id}/complete",
                headers=headers,
                json={"outcome": "SCOPE_DEFINED", "building_id": created_bld_id, "owner_customer_id": created_cust_id},
            )
            assert s1.status_code == 200, s1.text
            t2 = s1.json()["data"]["business_transition"]["next_task"]
            assert t2["template_id"] == "TASK_MKT_OWNER_AD_AUTH"

            # Step 2/6: TASK_MKT_OWNER_AD_AUTH -> generates REGA_AD_AUTHORIZATION & spawns TASK_MKT_BUDGET_APPROVAL
            s2 = await client.post(
                f"/api/v1/tasks/{t2['task_id']}/complete",
                headers=headers,
                json={"outcome": "AUTHORIZED", "rega_ad_license_number": "7200554433"},
            )
            assert s2.status_code == 200, s2.text
            bt2 = s2.json()["data"]["business_transition"]
            assert len(bt2["generated_documents"]) == 1
            created_doc_ids.extend(bt2["generated_documents"])
            t3 = bt2["next_task"]
            assert t3["template_id"] == "TASK_MKT_BUDGET_APPROVAL"

            # Step 3/7: TASK_MKT_BUDGET_APPROVAL (PREPAID) -> generates Ad Contract + Exec Order + AP invoice & spawns TASK_MKT_FINANCE_SETTLEMENT
            s3 = await client.post(
                f"/api/v1/tasks/{t3['task_id']}/complete",
                headers=headers,
                json={"outcome": "BUDGET_APPROVED", "funding_source": "AGENCY", "payment_terms": "PREPAID", "budget": 5000.0, "vendor_id": "ven-mkt-meta"},
            )
            assert s3.status_code == 200, s3.text
            bt3 = s3.json()["data"]["business_transition"]
            assert len(bt3["generated_documents"]) == 2
            created_doc_ids.extend(bt3["generated_documents"])
            assert len(bt3["generated_invoices"]) == 1
            created_inv_ids.extend([i["invoice_id"] for i in bt3["generated_invoices"]])
            camp2_ap_inv_id = bt3["generated_invoices"][0]["invoice_id"]
            t_fin = bt3["next_task"]
            assert t_fin["template_id"] == "TASK_MKT_FINANCE_SETTLEMENT"

            # Trying to confirm Finance settlement BEFORE paying invoice MUST fail (400)
            s_fin_block = await client.post(
                f"/api/v1/tasks/{t_fin['task_id']}/complete",
                headers=headers,
                json={"outcome": "PAYMENT_CONFIRMED"},
            )
            assert s_fin_block.status_code == 400

            # Paying the AP invoice via Finance auto-updates actual_spend, completes TASK_MKT_FINANCE_SETTLEMENT, and unlocks TASK_MKT_LAUNCH_LISTINGS!
            pay_camp2 = await client.post(
                f"/api/v1/invoices/{camp2_ap_inv_id}/collect",
                headers=headers,
                json={"payment_method": "BANK_TRANSFER", "payment_reference": "AP-VCH-CAMP2"},
            )
            assert pay_camp2.status_code == 200, pay_camp2.text
            fin_st = await conn.fetchval("SELECT status FROM tasks WHERE task_id = $1", t_fin["task_id"])
            assert fin_st == "COMPLETED"
            t4 = await conn.fetchrow(
                "SELECT * FROM tasks WHERE campaign_id = $1 AND template_id = 'TASK_MKT_LAUNCH_LISTINGS' AND status = 'PENDING' LIMIT 1",
                camp2_id,
            )
            assert t4 is not None

            # Also verify Pre-Launch Payment Gate directly on TASK_MKT_LAUNCH_LISTINGS when an unpaid invoice is introduced under PREPAID:
            extra_unpaid_inv = "test-mkt-unpaid-gate"
            created_inv_ids.append(extra_unpaid_inv)
            await conn.execute(
                """
                INSERT INTO invoices (
                    invoice_id, invoice_number, invoice_type, direction, payer_type,
                    vendor_id, campaign_id, transaction_type, subtotal, vat_rate, vat_amount, total_amount, amount_paid, status
                ) VALUES ($1, 'VCH-TEST-GATE-9901', 'VENDOR_PAYABLE', 'AP', 'AGENCY', 'ven-mkt-meta', $2, 'MARKETING', 100, 15, 15, 115, 0, 'PENDING')
                """,
                extra_unpaid_inv, camp2_id,
            )
            s4_blocked = await client.post(
                f"/api/v1/tasks/{t4['task_id']}/complete",
                headers=headers,
                json={"outcome": "LAUNCHED"},
            )
            assert s4_blocked.status_code == 400
            assert "VCH-TEST-GATE-9901" in s4_blocked.text

            # Cancel extra dummy unpaid gate invoice and proceed with clean Step 5/7 launch
            await conn.execute("UPDATE invoices SET status = 'CANCELLED' WHERE invoice_id = $1", extra_unpaid_inv)

            # Step 5/7: TASK_MKT_LAUNCH_LISTINGS -> activates campaign, publishes draft listing & spawns TASK_MKT_MID_REVIEW
            s4 = await client.post(
                f"/api/v1/tasks/{t4['task_id']}/complete",
                headers=headers,
                json={"outcome": "LAUNCHED"},
            )
            assert s4.status_code == 200, s4.text
            bt4 = s4.json()["data"]["business_transition"]
            assert draft_lst_id in bt4["published_listings"]
            t5 = bt4["next_task"]
            assert t5["template_id"] == "TASK_MKT_MID_REVIEW"

            # Step 6/7: TASK_MKT_MID_REVIEW -> logs impressions & clicks, computes CTR/CPC & spawns TASK_MKT_CLOSE_SETTLE
            s5 = await client.post(
                f"/api/v1/tasks/{t5['task_id']}/complete",
                headers=headers,
                json={"outcome": "PERFORMANCE_LOGGED", "impressions_count": 10000, "clicks_count": 250},
            )
            assert s5.status_code == 200, s5.text
            t6 = s5.json()["data"]["business_transition"]["next_task"]
            assert t6["template_id"] == "TASK_MKT_CLOSE_SETTLE"

            camp2_mid = (await client.get(f"/api/v1/campaigns/{camp2_id}", headers=headers)).json()["data"]
            assert camp2_mid["status"] == "ACTIVE"
            assert camp2_mid["ctr_pct"] == 2.5
            assert camp2_mid["cpc"] == 20.0
            # Before any deals close, Agency Net P&L is a loss of -5,000 SAR!
            assert camp2_mid["net_agency_profit"] == -5000.0

            # ------------------------------------------------------------------
            # 4. True Agency Marketing P&L (Profit vs Loss Verification + Reports)
            # ------------------------------------------------------------------
            lead_id = "test-mkt-lead-9901"
            opp_id = "test-mkt-opp-9901"
            con_id = "test-mkt-con-9901"
            brok_inv_id = "test-mkt-inv-9901"
            comm_id = "test-mkt-comm-9901"
            created_lead_ids.append(lead_id)
            created_opp_ids.append(opp_id)
            created_con_ids.append(con_id)
            created_inv_ids.append(brok_inv_id)
            created_comm_ids.append(comm_id)

            await conn.execute(
                "INSERT INTO leads (lead_id, organization_id, customer_id, campaign_id, status, priority, inquiry_type, created_at, updated_at) VALUES ($1, $2, $3, $4, 'QUALIFIED', 'HIGH', 'BUY', NOW(), NOW())",
                lead_id, org_id, created_cust_id, camp2_id,
            )
            await conn.execute(
                "INSERT INTO campaign_leads (campaign_id, lead_id, captured_at, conversion_stage, deal_value) VALUES ($1, $2, NOW(), 'CLOSED_WON', 480000)",
                camp2_id, lead_id,
            )
            await conn.execute(
                "INSERT INTO opportunities (opportunity_id, lead_id, customer_id, stage, expected_value, created_at, updated_at) VALUES ($1, $2, $3, 'CLOSED_WON', 480000, NOW(), NOW())",
                opp_id, lead_id, created_cust_id,
            )
            # Brokerage invoice: 12,000 SAR pre-VAT + 1,800 VAT = 13,800 SAR
            await conn.execute(
                """
                INSERT INTO invoices (
                    invoice_id, invoice_number, invoice_type, direction, payer_type, payer_customer_id,
                    opportunity_id, lead_id, transaction_type, subtotal, vat_rate, vat_amount, total_amount, amount_paid, status
                ) VALUES ($1, 'INV-TEST-BROK-9901', 'TAX_INVOICE', 'AR', 'CUSTOMER', $2, $3, $4, 'SALE', 12000, 15, 1800, 13800, 13800, 'PAID')
                """,
                brok_inv_id, created_cust_id, opp_id, lead_id,
            )
            await conn.execute(
                """
                INSERT INTO contracts (contract_id, contract_number, contract_type, opportunity_id, lead_id, contract_value, status)
                VALUES ($1, 'CON-TEST-MKT-9901', 'SALE', $2, $3, 480000, 'ACTIVE')
                """,
                con_id, opp_id, lead_id,
            )
            # Internal broker commission: 3,000 SAR
            await conn.execute(
                """
                INSERT INTO commissions (commission_id, contract_id, user_id, commission_type, rate, amount, status)
                VALUES ($1, $2, $3, 'BROKER', 25.0, 3000.0, 'APPROVED')
                """,
                comm_id, con_id, admin_id,
            )

            camp2_profit = (await client.get(f"/api/v1/campaigns/{camp2_id}", headers=headers)).json()["data"]
            assert camp2_profit["agency_brokerage_revenue"] == 12000.0
            assert camp2_profit["broker_commissions_cost"] == 3000.0
            assert camp2_profit["effective_ad_cost"] == 5000.0
            assert camp2_profit["net_agency_profit"] == 4000.0  # 12,000 - 5,000 - 3,000 = +4,000 SAR!
            assert camp2_profit["net_agency_roi_pct"] == 80.0
            assert camp2_profit["cpql"] == 5000.0

            # Verify P&L endpoint & Marketing Reports (JSON + XLSX)
            pnl_res = await client.get("/api/v1/marketing/pnl", headers=headers)
            assert pnl_res.status_code == 200
            rep_json = await client.get("/api/v1/reports/marketing?format=json", headers=headers)
            assert rep_json.status_code == 200
            assert "net_agency_profit_sar" in rep_json.json()["data"]["summary"]
            rep_xlsx = await client.get("/api/v1/reports/marketing?format=xlsx", headers=headers)
            assert rep_xlsx.status_code == 200

            # Step 6/6: TASK_MKT_CLOSE_SETTLE -> completes campaign & pauses published campaign listings
            s6 = await client.post(
                f"/api/v1/tasks/{t6['task_id']}/complete",
                headers=headers,
                json={"outcome": "CLOSED_SETTLED", "impressions_count": 20000, "clicks_count": 500},
            )
            assert s6.status_code == 200, s6.text
            bt6 = s6.json()["data"]["business_transition"]
            assert bt6["next_task"] is None
            assert draft_lst_id in bt6["paused_listings"]
            camp2_closed = (await client.get(f"/api/v1/campaigns/{camp2_id}", headers=headers)).json()["data"]
            assert camp2_closed["status"] == "COMPLETED"

            # ------------------------------------------------------------------
            # 5. REGA Auto-Pause Listings when Units become RENTED or SOLD
            # ------------------------------------------------------------------
            single_lst_res = await client.post(
                "/api/v1/listings",
                headers=headers,
                json={
                    "target_scope": "UNIT",
                    "unit_id": u1_id,
                    "listing_source": "PORTAL",
                    "title_ar": "إعلان وحدة منفردة للاختبار",
                    "status": "PUBLISHED",
                },
            )
            assert single_lst_res.status_code == 201
            single_lst_id = single_lst_res.json()["data"]["listing_id"]
            created_listing_ids.append(single_lst_id)

            bundle_lst_res = await client.post(
                "/api/v1/listings",
                headers=headers,
                json={
                    "target_scope": "MULTI_UNIT",
                    "unit_ids": [u1_id, u2_id],
                    "listing_source": "PORTAL",
                    "title_ar": "إعلان باقة عيادتين للاختبار",
                    "status": "PUBLISHED",
                },
            )
            assert bundle_lst_res.status_code == 201
            bundle_lst_id = bundle_lst_res.json()["data"]["listing_id"]
            created_listing_ids.append(bundle_lst_id)

            # Rent U1 -> single listing on U1 pauses immediately; bundle stays PUBLISHED because U2 is AVAILABLE
            st1 = await client.post(f"/api/v1/units/{u1_id}/status", headers=headers, json={"status": "RENTED", "reason": "Rented u1"})
            assert st1.status_code == 200
            assert await conn.fetchval("SELECT status FROM listings WHERE listing_id = $1", single_lst_id) == "PAUSED"
            assert await conn.fetchval("SELECT status FROM listings WHERE listing_id = $1", bundle_lst_id) == "PUBLISHED"

            # Rent U2 -> 0 AVAILABLE units remain in bundle -> bundle listing auto-pauses!
            st2 = await client.post(f"/api/v1/units/{u2_id}/status", headers=headers, json={"status": "RENTED", "reason": "Rented u2"})
            assert st2.status_code == 200
            assert await conn.fetchval("SELECT status FROM listings WHERE listing_id = $1", bundle_lst_id) == "PAUSED"

            # ------------------------------------------------------------------
            # 6. Regression Test: Concurrent Marketing Workflows for SAME Owner (customer_id)
            # Ensures idx_prevent_duplicate_open_task partitions by campaign_id so two
            # campaigns owned by the same landlord never collide on TASK_MKT_MID_REVIEW.
            # ------------------------------------------------------------------
            ca_res = await client.post(
                "/api/v1/campaigns",
                headers=headers,
                json={
                    "name": "حملة متزامنة أ لنفس المالك",
                    "channel": "AQAR",
                    "owner_customer_id": created_cust_id,
                    "budget": 1000.0,
                    "payment_terms": "POSTPAID",
                    "start_guided_workflow": True,
                },
            )
            assert ca_res.status_code == 201, ca_res.text
            ca_id = ca_res.json()["data"]["campaign_id"]
            created_camp_ids.append(ca_id)

            cb_res = await client.post(
                "/api/v1/campaigns",
                headers=headers,
                json={
                    "name": "حملة متزامنة ب لنفس المالك",
                    "channel": "WHATSAPP_CAMPAIGN",
                    "owner_customer_id": created_cust_id,
                    "budget": 1000.0,
                    "payment_terms": "POSTPAID",
                    "start_guided_workflow": True,
                },
            )
            assert cb_res.status_code == 201, cb_res.text
            cb_id = cb_res.json()["data"]["campaign_id"]
            created_camp_ids.append(cb_id)

            # Advance both campaigns for the SAME owner concurrently to TASK_MKT_MID_REVIEW
            for cid_iter in (ca_id, cb_id):
                await conn.execute(
                    "UPDATE campaigns SET owner_customer_id = $1, payment_terms = 'POSTPAID', status = 'ACTIVE' WHERE campaign_id = $2",
                    created_cust_id, cid_iter,
                )
                cur_t = await conn.fetchrow(
                    "SELECT task_id FROM tasks WHERE campaign_id = $1 AND status IN ('PENDING', 'OPEN') LIMIT 1",
                    cid_iter,
                )
                assert cur_t is not None
                # Jump directly by spawning TASK_MKT_MID_REVIEW after clearing step 1..5 via WorkflowEngine
                r_launch = await client.post(
                    f"/api/v1/tasks/{cur_t['task_id']}/complete",
                    headers=headers,
                    json={"outcome": "SCOPE_DEFINED", "owner_customer_id": created_cust_id},
                )
                assert r_launch.status_code == 200
                t_auth = r_launch.json()["data"]["business_transition"]["next_task"]["task_id"]
                r_auth = await client.post(
                    f"/api/v1/tasks/{t_auth}/complete",
                    headers=headers,
                    json={"outcome": "AUTHORIZED", "rega_ad_license_number": "7200999888"},
                )
                assert r_auth.status_code == 200
                created_doc_ids.extend(r_auth.json()["data"]["business_transition"].get("generated_documents", []))
                t_bdg = r_auth.json()["data"]["business_transition"]["next_task"]["task_id"]
                r_bdg = await client.post(
                    f"/api/v1/tasks/{t_bdg}/complete",
                    headers=headers,
                    json={"outcome": "BUDGET_APPROVED", "funding_source": "AGENCY", "payment_terms": "POSTPAID", "budget": 1000.0, "vendor_id": "ven-mkt-aqar"},
                )
                assert r_bdg.status_code == 200
                bt_bdg = r_bdg.json()["data"]["business_transition"]
                created_doc_ids.extend(bt_bdg.get("generated_documents", []))
                created_inv_ids.extend([i["invoice_id"] for i in bt_bdg.get("generated_invoices", [])])
                # Because payment_terms=POSTPAID, workflow skips TASK_MKT_FINANCE_SETTLEMENT directly to TASK_MKT_LAUNCH_LISTINGS
                t_pub = bt_bdg["next_task"]["task_id"]
                assert bt_bdg["next_task"]["template_id"] == "TASK_MKT_LAUNCH_LISTINGS"
                r_pub = await client.post(
                    f"/api/v1/tasks/{t_pub}/complete",
                    headers=headers,
                    json={"outcome": "LAUNCHED"},
                )
                assert r_pub.status_code == 200, r_pub.text
                assert r_pub.json()["data"]["business_transition"]["next_task"]["template_id"] == "TASK_MKT_MID_REVIEW"

            open_mid_cnt = await conn.fetchval(
                "SELECT count(*) FROM tasks WHERE campaign_id = ANY($1::text[]) AND template_id = 'TASK_MKT_MID_REVIEW' AND status = 'PENDING'",
                [ca_id, cb_id],
            )
            assert open_mid_cnt == 2

    finally:
        # Clean up test records & generated vault PDFs on disk
        if created_doc_ids:
            uris = await conn.fetch("SELECT storage_uri FROM documents WHERE document_id = ANY($1::text[])", created_doc_ids)
            for r in uris:
                uri = r["storage_uri"] or ""
                if uri.startswith("vault://documents/"):
                    fname = uri.replace("vault://documents/", "")
                    fpath = os.path.join(os.path.dirname(__file__), "..", "storage", "documents", fname)
                    if os.path.exists(fpath):
                        os.remove(fpath)
            await conn.execute("DELETE FROM document_access_log WHERE document_id = ANY($1::text[])", created_doc_ids)
            await conn.execute("DELETE FROM documents WHERE document_id = ANY($1::text[])", created_doc_ids)

        if created_comm_ids:
            await conn.execute("DELETE FROM commissions WHERE commission_id = ANY($1::text[])", created_comm_ids)
        if created_inv_ids:
            await conn.execute("DELETE FROM invoices WHERE invoice_id = ANY($1::text[])", created_inv_ids)
        if created_con_ids:
            await conn.execute("DELETE FROM contracts WHERE contract_id = ANY($1::text[])", created_con_ids)
        if created_camp_ids:
            await conn.execute("DELETE FROM activities WHERE campaign_id = ANY($1::text[])", created_camp_ids)
            await conn.execute("DELETE FROM tasks WHERE campaign_id = ANY($1::text[])", created_camp_ids)
            await conn.execute("DELETE FROM campaign_leads WHERE campaign_id = ANY($1::text[])", created_camp_ids)
        if created_opp_ids:
            await conn.execute("DELETE FROM opportunities WHERE opportunity_id = ANY($1::text[])", created_opp_ids)
        if created_lead_ids:
            await conn.execute("DELETE FROM lead_events WHERE lead_id = ANY($1::text[])", created_lead_ids)
            await conn.execute("DELETE FROM leads WHERE lead_id = ANY($1::text[])", created_lead_ids)
        if created_listing_ids:
            await conn.execute("DELETE FROM listing_units WHERE listing_id = ANY($1::text[])", created_listing_ids)
            await conn.execute("DELETE FROM listings WHERE listing_id = ANY($1::text[])", created_listing_ids)
        if created_camp_ids:
            await conn.execute("DELETE FROM campaigns WHERE campaign_id = ANY($1::text[])", created_camp_ids)
        if created_unit_ids:
            await conn.execute("DELETE FROM unit_status_history WHERE unit_id = ANY($1::text[])", created_unit_ids)
            await conn.execute("DELETE FROM units WHERE unit_id = ANY($1::text[])", created_unit_ids)
        if created_bld_id:
            await conn.execute("DELETE FROM buildings WHERE building_id = $1", created_bld_id)
        if created_prj_id:
            await conn.execute("DELETE FROM projects WHERE project_id = $1", created_prj_id)
        if created_cust_id:
            await conn.execute("DELETE FROM customers WHERE customer_id = $1", created_cust_id)
        await conn.close()
        await close_db_pool()
