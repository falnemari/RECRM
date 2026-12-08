import time
from datetime import date, timedelta
from fastapi.testclient import TestClient

from app.main import app


def test_work_orders_pmc_portfolio_reservation_release_and_contract_routes():
    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}

        # Pick an existing customer, unit, and contract
        custs = client.get("/api/v1/customers?page=1&page_size=5", headers=headers).json()["data"]
        cust_id = custs[0]["customer_id"]

        units = client.get("/api/v1/units?status=AVAILABLE&page=1&page_size=5", headers=headers).json()["data"]
        assert len(units) >= 1
        avail_unit = units[0]
        unit_id = avail_unit["unit_id"]

        # --- TASK-11: Vendor PATCH + Work Order PATCH/Approve/Complete ---
        unique_tax = f"3{int(time.time() * 1000) % 10**14:014d}"
        v_res = client.post(
            "/api/v1/vendors",
            json={"vendor_name": "Test Facility Contractors Co", "phone": "+966501112233", "tax_number": unique_tax},
            headers=headers,
        )
        assert v_res.status_code == 201, v_res.text
        vendor_id = v_res.json()["data"]["vendor_id"]

        v_dup = client.post(
            "/api/v1/vendors",
            json={"vendor_name": "Duplicate Tax Co", "tax_number": unique_tax},
            headers=headers,
        )
        assert v_dup.status_code == 409

        v_patch = client.patch(
            f"/api/v1/vendors/{vendor_id}",
            json={"phone": "+966509998877", "email": "ops@testcontractors.sa"},
            headers=headers,
        )
        assert v_patch.status_code == 200, v_patch.text
        assert v_patch.json()["data"]["phone"] == "+966509998877"

        tk_res = client.post(
            "/api/v1/maintenance-tickets",
            json={"unit_id": unit_id, "reported_by_customer_id": cust_id, "priority": "HIGH", "category": "HVAC", "description": "AC compressor check"},
            headers=headers,
        )
        assert tk_res.status_code == 201, tk_res.text
        ticket_id = tk_res.json()["data"]["ticket_id"]

        wo_res = client.post(
            f"/api/v1/maintenance-tickets/{ticket_id}/work-orders",
            json={"ticket_id": ticket_id, "vendor_id": vendor_id, "cost_bearer": "OWNER", "quoted_amount": 1000.0},
            headers=headers,
        )
        assert wo_res.status_code == 201, wo_res.text
        wo_id = wo_res.json()["data"]["work_order_id"]

        wo_patch = client.patch(
            f"/api/v1/work-orders/{wo_id}",
            json={"notes": "Parts inspected", "approved_amount": 900.0},
            headers=headers,
        )
        assert wo_patch.status_code == 200, wo_patch.text
        assert wo_patch.json()["data"]["vat_amount"] == 135.0
        assert wo_patch.json()["data"]["total_amount"] == 1035.0

        wo_app = client.post(f"/api/v1/work-orders/{wo_id}/approve?approved_amount=900", headers=headers)
        assert wo_app.status_code == 200

        wo_comp = client.post(f"/api/v1/work-orders/{wo_id}/complete", headers=headers)
        assert wo_comp.status_code == 200
        assert wo_comp.json()["data"]["status"] == "COMPLETED"

        # --- TASK-12: PMC Detail, PATCH, Link Unit & Unlink Unit ---
        today = date.today()
        pmc_res = client.post(
            "/api/v1/management-contracts",
            json={
                "customer_id": cust_id,
                "start_date": today.isoformat(),
                "end_date": (today + timedelta(days=365)).isoformat(),
                "fee_type": "PERCENT",
                "fee_rate": 5.0,
                "unit_ids": [],
            },
            headers=headers,
        )
        assert pmc_res.status_code == 201, pmc_res.text
        mc_id = pmc_res.json()["data"]["management_contract_id"]

        pmc_patch = client.patch(
            f"/api/v1/management-contracts/{mc_id}",
            json={"fee_type": "FIXED", "fee_rate": 24000.0},
            headers=headers,
        )
        assert pmc_patch.status_code == 200, pmc_patch.text
        assert pmc_patch.json()["data"]["fee_type"] == "FIXED"
        assert pmc_patch.json()["data"]["fee_rate"] == 24000.0

        link_res = client.post(f"/api/v1/management-contracts/{mc_id}/units/{unit_id}", headers=headers)
        assert link_res.status_code == 201, link_res.text
        assert link_res.json()["data"]["managed_units_count"] == 1

        det_res = client.get(f"/api/v1/management-contracts/{mc_id}", headers=headers)
        assert det_res.status_code == 200
        assert len(det_res.json()["data"]["managed_units"]) == 1

        unlink_res = client.delete(f"/api/v1/management-contracts/{mc_id}/units/{unit_id}", headers=headers)
        assert unlink_res.status_code == 200
        assert unlink_res.json()["data"]["managed_units_count"] == 0

        # --- TASK-13: Reservation Release + Contract PATCH, Payments & Commissions ---
        opps = client.get("/api/v1/opportunities?page=1&page_size=10", headers=headers).json()["data"]
        opp_id = opps[0]["opportunity_id"]
        asking = float(avail_unit.get("asking_price") or 1000000.0)
        safe_deposit = round(min(asking * 0.02, 25000.0), 2) if asking > 0 else 5000.0

        res_create = client.post(
            "/api/v1/reservations",
            json={
                "opportunity_id": opp_id,
                "unit_id": unit_id,
                "customer_id": cust_id,
                "deposit_amount": max(1000.0, safe_deposit),
                "expiry_hours": 48,
                "notes": "Test reservation for atomic release",
            },
            headers=headers,
        )
        assert res_create.status_code == 201, res_create.text
        res_id = res_create.json()["data"]["reservation_id"]

        u_during = client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]
        assert u_during["status"] == "RESERVED"

        rel_res = client.post(
            f"/api/v1/reservations/{res_id}/release",
            json={"reason": "Buyer switched unit during test"},
            headers=headers,
        )
        assert rel_res.status_code == 200, rel_res.text
        assert rel_res.json()["data"]["status"] == "CANCELLED"

        u_after = client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]
        assert u_after["status"] == "AVAILABLE"

        hist = client.get(f"/api/v1/units/{unit_id}/status-history", headers=headers).json()["data"]
        assert any(h["new_status"] == "AVAILABLE" and "Buyer switched unit" in (h.get("reason") or "") for h in hist)

        # Contract PATCH + Contract-Scoped Payments (Idempotent) + Commissions (2.5% Cap)
        contracts = client.get("/api/v1/contracts?page=1&page_size=5", headers=headers).json()["data"]
        assert len(contracts) >= 1
        con_id = contracts[0]["contract_id"]

        con_patch = client.patch(
            f"/api/v1/contracts/{con_id}",
            json={"ejar_contract_number": "EJAR-TEST-9988"},
            headers=headers,
        )
        assert con_patch.status_code == 200, con_patch.text

        idem_headers = {**headers, "Idempotency-Key": f"idem-step5-{con_id}"}
        p1 = client.post(
            f"/api/v1/contracts/{con_id}/payments",
            json={"amount_due": 15000.0, "due_date": today.isoformat()},
            headers=idem_headers,
        )
        assert p1.status_code in (200, 201), p1.text
        p2 = client.post(
            f"/api/v1/contracts/{con_id}/payments",
            json={"amount_due": 15000.0, "due_date": today.isoformat()},
            headers=idem_headers,
        )
        assert p2.status_code in (200, 201)
        assert p1.json()["data"]["payment_id"] == p2.json()["data"]["payment_id"]

        plist = client.get(f"/api/v1/contracts/{con_id}/payments", headers=headers)
        assert plist.status_code == 200
        assert any(p["payment_id"] == p1.json()["data"]["payment_id"] for p in plist.json()["data"])

        # Statutory 2.5% brokerage cap check (Article 19)
        bad_comm = client.post(
            f"/api/v1/contracts/{con_id}/commissions",
            json={"user_id": "user-51", "commission_type": "SALES", "rate": 4.0, "amount": 40000.0},
            headers=headers,
        )
        assert bad_comm.status_code == 400

        ok_comm = client.post(
            f"/api/v1/contracts/{con_id}/commissions",
            json={"user_id": "user-51", "commission_type": "SALES", "rate": 2.5, "amount": 12500.0},
            headers=headers,
        )
        assert ok_comm.status_code == 201, ok_comm.text

        clist = client.get(f"/api/v1/contracts/{con_id}/commissions", headers=headers)
        assert clist.status_code == 200
        assert any(c["commission_id"] == ok_comm.json()["data"]["commission_id"] for c in clist.json()["data"])
