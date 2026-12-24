import time
from datetime import date, timedelta
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


def test_asset_specs_and_hierarchical_pmc_flow():
    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        # 1. Verify Jood Alnemari (customer-21) & Joud Tower 1 (building-200, 0 units) appear in owner-assets
        jood_assets_res = client.get("/api/v1/management/owner-assets/customer-21", headers=headers)
        assert jood_assets_res.status_code == 200, jood_assets_res.text
        jood_assets = jood_assets_res.json()["data"]
        joud_bld = next((b for b in jood_assets["buildings"] if b["building_id"] == "building-200"), None)
        assert joud_bld is not None, f"Expected building-200 in Jood's assets, got: {jood_assets['buildings']}"
        assert joud_bld["units_count"] == 0

        # 2. Pick a valid city and property_type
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

        # Create a test owner & tenant
        owner_res = client.post(
            "/api/v1/customers",
            json={
                "customer_type": "INDIVIDUAL",
                "first_name": "سارة",
                "last_name": f"المالك-{ts}",
                "mobile": f"+96655{ts % 10000000:07d}",
            },
            headers=headers,
        )
        assert owner_res.status_code == 201, owner_res.text
        owner_id = owner_res.json()["data"]["customer_id"]

        tenant_res = client.post(
            "/api/v1/customers",
            json={
                "customer_type": "INDIVIDUAL",
                "first_name": "خالد",
                "last_name": f"المستأجر-{ts}",
                "mobile": f"+96654{ts % 10000000:07d}",
            },
            headers=headers,
        )
        assert tenant_res.status_code == 201, tenant_res.text
        tenant_id = tenant_res.json()["data"]["customer_id"]

        # 3. Create a Project with rich decision-maker specifications
        prj_res = client.post(
            "/api/v1/projects",
            json={
                "name_ar": f"مشروع الواحة الاستثماري {ts}",
                "name_en": f"Oasis Investment Project {ts}",
                "project_code": f"OAS-{ts}",
                "project_type": "MIXED_USE",
                "city_id": city_id,
                "district_name": "النرجس",
                "status": "ACTIVE",
                "owner_customer_id": owner_id,
                "total_land_area_sqm": 6000.0,
                "total_built_up_area_sqm": 14500.0,
                "planned_buildings_count": 2,
                "planned_units_count": 20,
                "title_deed_number": f"DEED-P-{ts}",
                "wafi_license_number": f"WAFI-{ts}",
                "building_permit_number": f"PERMIT-P-{ts}",
                "estimated_budget_sar": 22000000.0,
                "expected_annual_yield_percent": 9.2,
                "facilities_amenities": "مواقف قبو، مصاعد ذكية، أمن 24 ساعة",
                "description_ar": "مشروع متعدد الاستخدامات في شمال الرياض",
            },
            headers=headers,
        )
        assert prj_res.status_code == 201, prj_res.text
        prj = prj_res.json()["data"]
        project_id = prj["project_id"]
        assert prj["project_type"] == "MIXED_USE"
        assert prj["planned_buildings_count"] == 2
        assert prj["wafi_license_number"] == f"WAFI-{ts}"
        assert prj["owner_customer_id"] == owner_id

        # 4. Sign a PROJECT-level Management Contract BEFORE adding buildings/units!
        pmc_proj_res = client.post(
            "/api/v1/management-contracts",
            json={
                "customer_id": owner_id,
                "start_date": date.today().isoformat(),
                "end_date": (date.today() + timedelta(days=365)).isoformat(),
                "fee_type": "PERCENT",
                "fee_rate": 10.0,
                "billing_cycle": "QUARTERLY",
                "auto_include_future_units": True,
                "project_ids": [project_id],
                "notes": "عقد إدارة مشروع شامل مع الضم التلقائي",
            },
            headers=headers,
        )
        assert pmc_proj_res.status_code == 201, pmc_proj_res.text
        pmc_proj = pmc_proj_res.json()["data"]
        pmc_proj_id = pmc_proj["management_contract_id"]
        assert pmc_proj["management_scope"] == "PROJECT"
        assert pmc_proj["managed_projects_count"] == 1
        assert pmc_proj["managed_buildings_count"] == 0
        assert pmc_proj["managed_units_count"] == 0

        # 5. Now add an EMPTY Building inside the managed Project (and verify specs + auto-adoption!)
        bld1_res = client.post(
            "/api/v1/buildings",
            json={
                "project_id": project_id,
                "building_code": f"BLD-{ts}-A",
                "name": f"عمارة الواحة أ {ts}",
                "building_type": "RESIDENTIAL",
                "status": "ACTIVE",
                "basements_count": 1,
                "has_ground_floor": True,
                "upper_floors_count": 3,
                "has_annex": False,
                "floors_count": 5,
                "land_area_sqm": 1200.0,
                "total_built_area_sqm": 3600.0,
                "leasable_area_sqm": 3100.0,
                "planned_units_count": 10,
                "elevators_count": 2,
                "parking_spaces_count": 14,
                "construction_year": 2025,
                "electricity_meters_count": 11,
                "water_meters_count": 2,
                "expected_annual_rent_sar": 450000.0,
                "annual_operating_expenses_sar": 40000.0,
            },
            headers=headers,
        )
        assert bld1_res.status_code == 201, bld1_res.text
        bld1 = bld1_res.json()["data"]
        building1_id = bld1["building_id"]
        assert bld1["owner_customer_id"] == owner_id
        assert bld1["elevators_count"] == 2
        assert bld1["leasable_area_sqm"] == 3100.0

        # Verify project-level PMC auto-adopted the new empty building
        pmc_det1 = client.get(f"/api/v1/management-contracts/{pmc_proj_id}", headers=headers).json()["data"]
        assert any(b["building_id"] == building1_id for b in pmc_det1["managed_buildings"])

        # 6. Sign a standalone BUILDING-level PMC on an empty building (0 units initially)
        empty_bld_res = client.post(
            "/api/v1/buildings",
            json={
                "city_id": city_id,
                "district_name": "الروضة",
                "owner_customer_id": owner_id,
                "building_code": f"EMP-{ts}",
                "name": f"عمارة الجود الاستثمارية {ts}",
                "building_type": "MIXED_USE",
                "floors_count": 4,
                "has_ground_floor": True,
                "upper_floors_count": 3,
                "expected_annual_rent_sar": 280000.0,
            },
            headers=headers,
        )
        assert empty_bld_res.status_code == 201, empty_bld_res.text
        empty_bld_id = empty_bld_res.json()["data"]["building_id"]

        pmc_empty_res = client.post(
            "/api/v1/management-contracts",
            json={
                "customer_id": owner_id,
                "start_date": date.today().isoformat(),
                "end_date": (date.today() + timedelta(days=365)).isoformat(),
                "fee_type": "FIXED",
                "fee_rate": 24000.0,
                "auto_include_future_units": True,
                "building_ids": [empty_bld_id],
            },
            headers=headers,
        )
        assert pmc_empty_res.status_code == 201, pmc_empty_res.text
        pmc_empty_id = pmc_empty_res.json()["data"]["management_contract_id"]
        assert pmc_empty_res.json()["data"]["managed_buildings_count"] == 1
        assert pmc_empty_res.json()["data"]["managed_units_count"] == 0

        # Add a Unit to BOTH buildings (unit_a under project->bld1, unit_b under standalone empty_bld)
        unit_a_res = client.post(
            "/api/v1/units",
            json={
                "building_id": building1_id,
                "unit_number": f"A-101-{ts}",
                "property_type_id": apt_type_id,
                "status": "AVAILABLE",
                "floor_no": 1,
                "area_sqm": 145.0,
                "rent_price": 48000.0,
                "electricity_meter_no": f"ELC-{ts}-1",
                "water_meter_no": f"WAT-{ts}-1",
                "title_deed_number": f"UDEED-{ts}-1",
                "furnishing_status": "SEMI_FURNISHED",
            },
            headers=headers,
        )
        assert unit_a_res.status_code == 201, unit_a_res.text
        unit_a_id = unit_a_res.json()["data"]["unit_id"]
        assert unit_a_res.json()["data"]["electricity_meter_no"] == f"ELC-{ts}-1"
        assert unit_a_res.json()["data"]["furnishing_status"] == "SEMI_FURNISHED"

        unit_b_res = client.post(
            "/api/v1/units",
            json={
                "building_id": empty_bld_id,
                "unit_number": f"J-101-{ts}",
                "property_type_id": apt_type_id,
                "status": "AVAILABLE",
                "floor_no": 1,
                "area_sqm": 120.0,
                "rent_price": 40000.0,
            },
            headers=headers,
        )
        assert unit_b_res.status_code == 201, unit_b_res.text
        unit_b_id = unit_b_res.json()["data"]["unit_id"]

        # Verify both PMCs auto-adopted the newly added units!
        pmc_det_proj_after = client.get(f"/api/v1/management-contracts/{pmc_proj_id}", headers=headers).json()["data"]
        assert any(u["unit_id"] == unit_a_id for u in pmc_det_proj_after["managed_units"])

        pmc_det_empty_after = client.get(f"/api/v1/management-contracts/{pmc_empty_id}", headers=headers).json()["data"]
        assert any(u["unit_id"] == unit_b_id for u in pmc_det_empty_after["managed_units"])

        # 7. Create a Tenancy on unit_a, collect 1st rent installment, & add a BUILDING-LEVEL common-area maintenance WO
        ten_res = client.post(
            "/api/v1/tenancies",
            json={
                "unit_id": unit_a_id,
                "tenant_customer_id": tenant_id,
                "contract_type": "RESIDENTIAL",
                "start_date": date.today().isoformat(),
                "end_date": (date.today() + timedelta(days=365)).isoformat(),
                "rent_amount": 48000.0,
                "deposit_amount": 3000.0,
                "payment_frequency": "SEMI_ANNUAL",
                "generate_installments": True,
                "installments_count": 2,
            },
            headers=headers,
        )
        assert ten_res.status_code == 201, ten_res.text
        tenancy_id = ten_res.json()["data"]["tenancy_id"]

        # Verify live Project & Building rollups updated (1 rented unit)
        prj_after = client.get(f"/api/v1/projects/{project_id}", headers=headers).json()["data"]
        assert prj_after["units_count"] == 1
        assert prj_after["rented_units_count"] == 1
        assert prj_after["registered_area_sqm"] == 145.0
        assert prj_after["occupancy_rate"] == 100.0

        rcs = client.get(f"/api/v1/rent-collections?tenancy_id={tenancy_id}", headers=headers).json()["data"]
        assert len(rcs) == 2
        rc1_id = rcs[0]["rent_collection_id"]
        rc1_due = float(rcs[0]["amount_due"])  # 24,000 SAR
        pay_res = client.post(
            f"/api/v1/rent-collections/{rc1_id}/record-payment",
            json={"amount_paid": rc1_due, "payment_method": "BANK_TRANSFER"},
            headers=headers,
        )
        assert pay_res.status_code == 200, pay_res.text

        # Create a Building-level Maintenance Ticket (unit_id is None, building_id is building1_id)
        tk_bld_res = client.post(
            "/api/v1/maintenance-tickets",
            json={
                "building_id": building1_id,
                "priority": "HIGH",
                "category": "ELEVATOR",
                "description": "صيانة دورية للمصعد الرئيسي بالمبنى",
            },
            headers=headers,
        )
        assert tk_bld_res.status_code == 201, tk_bld_res.text
        tk_bld = tk_bld_res.json()["data"]
        assert tk_bld["unit_id"] is None
        assert tk_bld["building_id"] == building1_id
        assert tk_bld["project_id"] == project_id

        v_res = client.post(
            "/api/v1/vendors",
            json={"vendor_name": f"مصاعد الخليج {ts}", "phone": "+966501234567", "tax_number": f"3{ts % 10**14:014d}"},
            headers=headers,
        )
        assert v_res.status_code == 201, v_res.text
        vendor_id = v_res.json()["data"]["vendor_id"]

        wo_res = client.post(
            f"/api/v1/maintenance-tickets/{tk_bld['ticket_id']}/work-orders",
            json={"ticket_id": tk_bld["ticket_id"], "vendor_id": vendor_id, "quoted_amount": 1000.0, "cost_bearer": "OWNER", "invoice_ref": f"INV-{ts}"},
            headers=headers,
        )
        assert wo_res.status_code == 201, wo_res.text
        wo_id = wo_res.json()["data"]["work_order_id"]

        # Approve & complete WO (actual_cost defaults/explicitly set so total with VAT = 1,150 SAR)
        wo_upd = client.patch(
            f"/api/v1/work-orders/{wo_id}",
            json={"status": "COMPLETED", "approval_status": "APPROVED", "actual_cost": 1000.0},
            headers=headers,
        )
        assert wo_upd.status_code == 200, wo_upd.text

        # 8. Verify Owner Yield Preview calculates 24,000 gross rent, 2,400 fee (10%), 1,150 building-level maint!
        prev_res = client.post(
            "/api/v1/owner-distributions/calculate",
            json={
                "management_contract_id": pmc_proj_id,
                "period_start": date.today().isoformat(),
                "period_end": (date.today() + timedelta(days=365)).isoformat(),
                "other_deductions": 0.0,
            },
            headers=headers,
        )
        assert prev_res.status_code == 200, prev_res.text
        prev = prev_res.json()["data"]
        assert prev["gross_rent_collected"] == 24000.0
        assert prev["management_fee_amount"] == 2400.0
        assert prev["management_fee_vat_amount"] == 360.0
        assert prev["maintenance_expenses_deducted"] == 1000.0
        assert prev["net_yield_amount"] == 20240.0

        # 9. Generate MANAGEMENT_CONTRACT document & confirm hierarchy renders in HTML
        doc_res = client.post(
            "/api/v1/documents/generate",
            json={
                "document_type_code": "MANAGEMENT_CONTRACT",
                "customer_id": owner_id,
                "custom_payload": {"management_contract_id": pmc_proj_id},
            },
            headers=headers,
        )
        assert doc_res.status_code == 201, doc_res.text
        doc_id = doc_res.json()["data"]["document_id"]
        html_res = client.get(f"/api/v1/documents/{doc_id}/html", headers=headers)
        assert html_res.status_code == 200
        assert f"مشروع الواحة الاستثماري {ts}" in html_res.text
        assert f"عمارة الواحة أ {ts}" in html_res.text
        assert f"A-101-{ts}" in html_res.text

        # 10. UI HTML smoke verification
        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "add-proj-planned-blds" in prop_html
        assert "add-bld-leasable-area" in prop_html
        assert "add-unit-elec" in prop_html

        mgmt_html = Path("/home/nemro/RECRM/src/ui/management.html").read_text(encoding="utf-8")
        assert "pmc-owner-assets-box" in mgmt_html
        assert "/api/v1/management/owner-assets/" in mgmt_html
        assert "mt-scope" in mgmt_html


def test_project_owner_inheritance_to_buildings_and_units():
    """
    Verify that when a Project has distinct owner_customer_id and developer_customer_id,
    adding a Building under it or adding a Unit (under Building or directly under Project)
    inherits owner_customer_id from Project Owner (not Developer), both in API & UI handlers.
    """
    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000) + 77

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        apt_pt = next(
            (
                p["property_type_id"]
                for p in ptypes
                if any(k in f"{p.get('code', '')} {p.get('name_ar', '')} {p.get('name_en', '')}".upper() for k in ("APT", "APARTMENT", "شقة"))
            ),
            ptypes[-1]["property_type_id"],
        )

        own_res = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "سعود", "last_name": f"المالك-{ts}", "mobile": f"+96656{ts % 10000000:07d}"},
            headers=headers,
        )
        assert own_res.status_code == 201, own_res.text
        proj_owner_id = own_res.json()["data"]["customer_id"]

        dev_res = client.post(
            "/api/v1/customers",
            json={"customer_type": "COMPANY", "company_name": f"شركة التطوير {ts}", "authorized_first_name": "طلال", "authorized_last_name": "المطور", "mobile": f"+96657{ts % 10000000:07d}"},
            headers=headers,
        )
        assert dev_res.status_code == 201, dev_res.text
        proj_dev_id = dev_res.json()["data"]["customer_id"]

        # Create Project with distinct Owner and Developer
        prj_res = client.post(
            "/api/v1/projects",
            json={
                "name_ar": f"مشروع وراثة الملكية {ts}",
                "name_en": f"Owner Inheritance Project {ts}",
                "city_id": city_id,
                "owner_customer_id": proj_owner_id,
                "developer_customer_id": proj_dev_id,
            },
            headers=headers,
        )
        assert prj_res.status_code == 201, prj_res.text
        prj_id = prj_res.json()["data"]["project_id"]
        assert prj_res.json()["data"]["owner_customer_id"] == proj_owner_id
        assert prj_res.json()["data"]["developer_customer_id"] == proj_dev_id

        # 1. Create Building under Project WITHOUT explicit owner -> must inherit Project Owner (not Developer)
        bld_res = client.post(
            "/api/v1/buildings",
            json={"project_id": prj_id, "building_code": f"INH-B-{ts}", "name": f"برج الوراثة {ts}", "floors_count": 3},
            headers=headers,
        )
        assert bld_res.status_code == 201, bld_res.text
        bld = bld_res.json()["data"]
        assert bld["owner_customer_id"] == proj_owner_id
        assert bld["developer_customer_id"] == proj_dev_id

        # 2. Create Unit under Building WITHOUT explicit owner -> must inherit Project Owner
        u1_res = client.post(
            "/api/v1/units",
            json={"building_id": bld["building_id"], "unit_number": f"U-BLD-{ts}", "property_type_id": apt_pt, "status": "AVAILABLE", "floor_no": 1, "area_sqm": 100.0},
            headers=headers,
        )
        assert u1_res.status_code == 201, u1_res.text
        u1 = u1_res.json()["data"]
        assert u1["owner_customer_id"] == proj_owner_id
        assert u1["developer_customer_id"] == proj_dev_id

        # 3. Create Unit directly under Project WITHOUT building or explicit owner -> must inherit Project Owner
        u2_res = client.post(
            "/api/v1/units",
            json={"project_id": prj_id, "unit_number": f"U-PRJ-{ts}", "property_type_id": apt_pt, "status": "AVAILABLE", "area_sqm": 250.0},
            headers=headers,
        )
        assert u2_res.status_code == 201, u2_res.text
        u2 = u2_res.json()["data"]
        assert u2["owner_customer_id"] == proj_owner_id
        assert u2["developer_customer_id"] == proj_dev_id

        # Verify UI JS inheritance prefers project owner_customer_id before developer_customer_id
        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "prj.owner_customer_id || prj.developer_customer_id" in prop_html
