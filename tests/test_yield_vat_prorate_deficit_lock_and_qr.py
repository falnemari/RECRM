import time
from datetime import date, timedelta
from fastapi.testclient import TestClient

from app.main import app


def test_yield_prorate_vat_deficit_lock_and_qr_rendering():
    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        apt_type_id = next(
            (
                pt["property_type_id"]
                for pt in ptypes
                if any(k in f"{pt.get('code', '')} {pt.get('name_ar', '')} {pt.get('name_en', '')}".upper() for k in ("APT", "APARTMENT", "شقة"))
            ),
            ptypes[-1]["property_type_id"],
        )

        # Create Owner, Tenant, Building & Unit
        owner_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "ماهر", "last_name": f"المالك-{ts}", "mobile": f"+96655{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]
        tenant_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "سمير", "last_name": f"المستأجر-{ts}", "mobile": f"+96653{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]

        bld_id = client.post(
            "/api/v1/buildings",
            json={"city_id": city_id, "owner_customer_id": owner_id, "building_code": f"YLD-{ts}", "name": f"مبنى العوائد {ts}", "floors_count": 3, "has_ground_floor": True, "upper_floors_count": 2},
            headers=headers,
        ).json()["data"]["building_id"]

        unit_id = client.post(
            "/api/v1/units",
            json={"building_id": bld_id, "unit_number": f"Y-101-{ts}", "property_type_id": apt_type_id, "status": "AVAILABLE", "floor_no": 1, "area_sqm": 110.0, "rent_price": 44000.0},
            headers=headers,
        ).json()["data"]["unit_id"]

        # Sign a FIXED annual management contract: 24,000 SAR/year (quarterly = 6,000 SAR + 900 SAR VAT = 6,900 SAR)
        today = date.today()
        q1_start = today - timedelta(days=90)
        q1_end = today  # 91 days -> pro-rata 0.25 -> 6,000 SAR fee + 900 SAR VAT
        pmc_res = client.post(
            "/api/v1/management-contracts",
            json={
                "customer_id": owner_id,
                "start_date": (today - timedelta(days=120)).isoformat(),
                "end_date": (today + timedelta(days=365)).isoformat(),
                "fee_type": "FIXED",
                "fee_rate": 24000.0,
                "billing_cycle": "QUARTERLY",
                "building_ids": [bld_id],
            },
            headers=headers,
        )
        assert pmc_res.status_code == 201, pmc_res.text
        pmc_id = pmc_res.json()["data"]["management_contract_id"]

        # Create tenancy with 2 installments (22,000 each) & pay 1st ONLY partially (2,000 SAR) so maintenance creates a deficit!
        ten_res = client.post(
            "/api/v1/tenancies",
            json={
                "unit_id": unit_id,
                "tenant_customer_id": tenant_id,
                "contract_type": "RESIDENTIAL",
                "start_date": q1_start.isoformat(),
                "end_date": (today + timedelta(days=275)).isoformat(),
                "rent_amount": 44000.0,
                "payment_frequency": "SEMI_ANNUAL",
                "generate_installments": True,
                "installments_count": 2,
                "first_due_date": q1_start.isoformat(),
            },
            headers=headers,
        )
        assert ten_res.status_code == 201, ten_res.text
        ten_id = ten_res.json()["data"]["tenancy_id"]
        rcs = client.get(f"/api/v1/rent-collections?tenancy_id={ten_id}", headers=headers).json()["data"]
        assert len(rcs) == 2

        # Collect 1st installment completely (Wait: partial doesn't mark PAID, so create a smaller 1st installment of 2,000 or check PAID collections!)
        # Actually add an extra PAID 2,000 SAR rent_collection in Q1 OR pay the 1st installment (22,000) and record 30,000 maintenance!
        rc1_id = rcs[0]["rent_collection_id"]
        rc1_amt = float(rcs[0]["amount_due"])  # 22,000 SAR
        pay1 = client.post(
            f"/api/v1/rent-collections/{rc1_id}/record-payment",
            json={"amount_paid": rc1_amt, "payment_method": "BANK_TRANSFER"},
            headers=headers,
        )
        assert pay1.status_code == 200, pay1.text

        # Create a 30,000 SAR OWNER maintenance work order on the building -> creates a deficit!
        tk = client.post(
            "/api/v1/maintenance-tickets",
            json={"building_id": bld_id, "priority": "URGENT", "category": "STRUCTURAL", "description": "إصلاح وتجديد مضخات وعزل السطح"},
            headers=headers,
        ).json()["data"]
        vendor_id = client.post(
            "/api/v1/vendors",
            json={"vendor_name": f"مقاول صيانة {ts}", "phone": "+966501119999", "tax_number": f"3{ts % 10**14:014d}"},
            headers=headers,
        ).json()["data"]["vendor_id"]
        wo = client.post(
            f"/api/v1/maintenance-tickets/{tk['ticket_id']}/work-orders",
            json={"ticket_id": tk["ticket_id"], "vendor_id": vendor_id, "quoted_amount": 30000.0, "cost_bearer": "OWNER"},
            headers=headers,
        ).json()["data"]
        client.patch(
            f"/api/v1/work-orders/{wo['work_order_id']}",
            json={"status": "COMPLETED", "approval_status": "APPROVED", "actual_cost": 30000.0},
            headers=headers,
        )

        # Period 1 Distribution: gross=22,000 | fee=6,000 (0.25 * 24,000) | VAT=900 | maint=30,000 -> total charges=36,900 -> net=0, closing_deficit=14,900!
        d1_res = client.post(
            "/api/v1/owner-distributions",
            json={"management_contract_id": pmc_id, "period_start": q1_start.isoformat(), "period_end": q1_end.isoformat()},
            headers=headers,
        )
        assert d1_res.status_code == 201, d1_res.text
        d1 = d1_res.json()["data"]
        assert d1["gross_rent_collected"] == 22000.0
        assert d1["management_fee_amount"] == 6000.0
        assert d1["management_fee_vat_amount"] == 900.0
        assert d1["management_fee_total_with_vat"] == 6900.0
        assert d1["maintenance_expenses_deducted"] == 30000.0
        assert d1["net_yield_amount"] == 0.0
        assert d1["closing_deficit_balance"] == 14900.0
        assert d1["fee_invoice_id"] is not None

        # Verify Invoice HTML contains genuine crisp SVG QR code with ZATCA caption
        inv_html = client.get(f"/api/v1/invoices/{d1['fee_invoice_id']}/html", headers=headers)
        assert inv_html.status_code == 200
        assert "<svg xmlns=\"http://www.w3.org/2000/svg\"" in inv_html.text
        assert "QR فاتورة ZATCA" in inv_html.text

        # Verify calling preview AGAIN on the SAME Period 1 does NOT double-count rc1 or wo!
        recheck = client.post(
            "/api/v1/owner-distributions/calculate",
            json={"management_contract_id": pmc_id, "period_start": q1_start.isoformat(), "period_end": q1_end.isoformat()},
            headers=headers,
        ).json()["data"]
        assert recheck["gross_rent_collected"] == 0.0
        assert recheck["maintenance_expenses_deducted"] == 0.0
        assert recheck["carried_forward_deficit"] == 14900.0

        # Pay 2nd installment (22,000) in Period 2 -> settles 6,000 fee + 900 VAT + 14,900 prior deficit -> net = 22,000 - 6,900 - 14,900 = 200.0!
        rc2_id = rcs[1]["rent_collection_id"]
        rc2_amt = float(rcs[1]["amount_due"])
        pay2 = client.post(
            f"/api/v1/rent-collections/{rc2_id}/record-payment",
            json={"amount_paid": rc2_amt, "payment_method": "BANK_TRANSFER"},
            headers=headers,
        )
        assert pay2.status_code == 200, pay2.text

        d2_res = client.post(
            "/api/v1/owner-distributions",
            json={"management_contract_id": pmc_id, "period_start": q1_start.isoformat(), "period_end": q1_end.isoformat()},
            headers=headers,
        )
        assert d2_res.status_code == 201, d2_res.text
        d2 = d2_res.json()["data"]
        assert d2["gross_rent_collected"] == 22000.0
        assert d2["management_fee_amount"] == 6000.0
        assert d2["management_fee_vat_amount"] == 900.0
        assert d2["carried_forward_deficit"] == 14900.0
        assert d2["closing_deficit_balance"] == 0.0
        assert d2["net_yield_amount"] == 200.0

        # Verify Owner Statement HTML contains SVG QR + VAT + carried forward deficit line
        st_doc = client.post(
            "/api/v1/documents/generate",
            json={"document_type_code": "OWNER_STATEMENT", "customer_id": owner_id, "custom_payload": {"distribution_id": d2["distribution_id"]}},
            headers=headers,
        )
        assert st_doc.status_code == 201, st_doc.text
        st_html = client.get(f"/api/v1/documents/{st_doc.json()['data']['document_id']}/html", headers=headers).text
        assert "<svg xmlns=\"http://www.w3.org/2000/svg\"" in st_html
        assert "14,900.00" in st_html
        assert "900.00" in st_html

        # Verify backfilled historical contracts have linked documents (excluding con-172/con-501 whose synthetic test fixtures are cleaned up by earlier tests)
        backfilled_cids = [
            "con-0006", "con-10", "con-1020", "con-1021", "con-1022", "con-1023",
            "con-1024", "con-63", "con-64", "con-662", "con-713", "con-764",
            "con-815", "con-866", "con-917", "con-968",
        ]
        for cid in backfilled_cids:
            docs_resp = client.get(f"/api/v1/documents?contract_id={cid}", headers=headers)
            assert docs_resp.status_code == 200
            docs_data = docs_resp.json()["data"]
            assert len(docs_data) >= 1, f"Historical contract {cid} has no linked document!"
