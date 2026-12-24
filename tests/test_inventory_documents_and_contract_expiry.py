import time
from datetime import date, timedelta
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


def test_inventory_hierarchical_documents_and_contract_expiry_readiness():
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

        # Create owner and tenant
        owner_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "ناصر", "last_name": f"المالك-{ts}", "mobile": f"+96655{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]
        tenant_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "طارق", "last_name": f"المستأجر-{ts}", "mobile": f"+96653{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]

        # Create Project -> Building -> Unit
        prj_id = client.post(
            "/api/v1/projects",
            json={
                "name_ar": f"مشروع المستندات {ts}",
                "name_en": f"Docs Project {ts}",
                "city_id": city_id,
                "owner_customer_id": owner_id,
                "status": "ACTIVE",
            },
            headers=headers,
        ).json()["data"]["project_id"]

        bld_id = client.post(
            "/api/v1/buildings",
            json={
                "project_id": prj_id,
                "building_code": f"DOCB-{ts}",
                "name": f"مبنى الوثائق {ts}",
                "floors_count": 3,
                "has_ground_floor": True,
                "upper_floors_count": 2,
            },
            headers=headers,
        ).json()["data"]["building_id"]

        unit_res = client.post(
            "/api/v1/units",
            json={
                "building_id": bld_id,
                "unit_number": f"D-101-{ts}",
                "property_type_id": apt_type_id,
                "status": "AVAILABLE",
                "floor_no": 1,
                "area_sqm": 130.0,
                "rent_price": 36000.0,
            },
            headers=headers,
        )
        assert unit_res.status_code == 201, unit_res.text
        unit_id = unit_res.json()["data"]["unit_id"]

        # Upload documents at Project, Building, and Unit levels
        doc_proj = client.post(
            "/api/v1/documents",
            json={"file_name": f"Project_Master_Permit_{ts}.pdf", "document_type_code": "TITLE_DEED", "project_id": prj_id},
            headers=headers,
        )
        assert doc_proj.status_code == 201, doc_proj.text
        doc_proj_id = doc_proj.json()["data"]["document_id"]

        doc_bld = client.post(
            "/api/v1/documents",
            json={"file_name": f"Building_Structural_{ts}.pdf", "document_type_code": "TAQEEM_VALUATION", "building_id": bld_id},
            headers=headers,
        )
        assert doc_bld.status_code == 201, doc_bld.text
        doc_bld_id = doc_bld.json()["data"]["document_id"]

        doc_unit = client.post(
            "/api/v1/documents",
            json={"file_name": f"Unit_Title_Deed_{ts}.pdf", "document_type_code": "TITLE_DEED", "unit_id": unit_id, "customer_id": owner_id},
            headers=headers,
        )
        assert doc_unit.status_code == 201, doc_unit.text
        doc_unit_data = doc_unit.json()["data"]
        doc_unit_id = doc_unit_data["document_id"]
        assert doc_unit_data["building_id"] == bld_id
        assert doc_unit_data["project_id"] == prj_id

        # Create an expired-by-date PMC & Tenancy + LEASE contract + Lease Document
        yesterday = date.today() - timedelta(days=2)
        last_year = date.today() - timedelta(days=367)

        pmc_res = client.post(
            "/api/v1/management-contracts",
            json={
                "customer_id": owner_id,
                "start_date": last_year.isoformat(),
                "end_date": yesterday.isoformat(),
                "fee_type": "PERCENT",
                "fee_rate": 8.0,
                "project_ids": [prj_id],
            },
            headers=headers,
        )
        assert pmc_res.status_code == 201, pmc_res.text
        pmc_id = pmc_res.json()["data"]["management_contract_id"]

        doc_pmc = client.post(
            "/api/v1/documents/generate",
            json={"document_type_code": "MANAGEMENT_CONTRACT", "customer_id": owner_id, "custom_payload": {"management_contract_id": pmc_id}},
            headers=headers,
        )
        assert doc_pmc.status_code == 201, doc_pmc.text
        doc_pmc_id = doc_pmc.json()["data"]["document_id"]

        ten_res = client.post(
            "/api/v1/tenancies",
            json={
                "unit_id": unit_id,
                "tenant_customer_id": tenant_id,
                "contract_type": "RESIDENTIAL",
                "start_date": last_year.isoformat(),
                "end_date": yesterday.isoformat(),
                "rent_amount": 36000.0,
                "deposit_amount": 2000.0,
                "payment_frequency": "ANNUAL",
                "generate_installments": True,
                "installments_count": 1,
            },
            headers=headers,
        )
        assert ten_res.status_code == 201, ten_res.text
        tenancy = ten_res.json()["data"]
        tenancy_id = tenancy["tenancy_id"]

        # Verify unit became RENTED while tenancy is ACTIVE
        u_rented = client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]
        assert u_rented["status"] == "RENTED"

        # Verify POST /tenancies auto-created the synced contract row (or fetch it by contract_number)
        con_search = client.get(f"/api/v1/contracts?search={tenancy['contract_number']}", headers=headers)
        assert con_search.status_code == 200, con_search.text
        con_match = next((c for c in con_search.json()["data"] if c["contract_number"] == tenancy["contract_number"]), None)
        assert con_match is not None, f"Expected contract {tenancy['contract_number']} to exist"
        contract_id = con_match["contract_id"]

        doc_lease = client.post(
            "/api/v1/documents",
            json={
                "file_name": f"Lease_Agreement_{tenancy['contract_number']}.pdf",
                "document_type_code": "LEASE",
                "unit_id": unit_id,
                "contract_id": contract_id,
                "customer_id": tenant_id,
            },
            headers=headers,
        )
        assert doc_lease.status_code == 201, doc_lease.text
        doc_lease_id = doc_lease.json()["data"]["document_id"]

        # Verify hierarchical document filtering BEFORE expiration
        p_docs = client.get(f"/api/v1/documents?project_id={prj_id}&page_size=100", headers=headers).json()["data"]
        p_doc_ids = {d["document_id"] for d in p_docs}
        assert {doc_proj_id, doc_bld_id, doc_unit_id, doc_pmc_id, doc_lease_id}.issubset(p_doc_ids)

        b_docs = client.get(f"/api/v1/documents?building_id={bld_id}&page_size=100", headers=headers).json()["data"]
        b_doc_ids = {d["document_id"] for d in b_docs}
        assert {doc_bld_id, doc_unit_id, doc_pmc_id, doc_lease_id}.issubset(b_doc_ids)
        assert doc_proj_id not in b_doc_ids

        u_docs = client.get(f"/api/v1/documents?unit_id={unit_id}&page_size=100", headers=headers).json()["data"]
        u_doc_ids = {d["document_id"] for d in u_docs}
        assert {doc_unit_id, doc_pmc_id, doc_lease_id}.issubset(u_doc_ids)
        assert doc_proj_id not in u_doc_ids

        # Run contract expiration & brokerage-readiness sweep
        exp_res = client.post("/api/v1/contracts/process-expirations", headers=headers)
        assert exp_res.status_code == 200, exp_res.text
        exp_data = exp_res.json()["data"]
        assert tenancy_id in exp_data["expired_tenancies"]
        assert pmc_id in exp_data["expired_management_contracts"]
        assert unit_id in exp_data["released_units"]

        # Confirm Tenancy, Contract, and PMC became EXPIRED
        ten_after = client.get(f"/api/v1/tenancies/{tenancy_id}", headers=headers).json()["data"]["tenancy"]
        assert ten_after["status"] == "EXPIRED"
        con_after = client.get(f"/api/v1/contracts/{contract_id}", headers=headers).json()["data"]["contract"]
        assert con_after["status"] == "EXPIRED"
        pmc_after = client.get(f"/api/v1/management-contracts/{pmc_id}", headers=headers).json()["data"]
        assert pmc_after["status"] == "EXPIRED"

        # Confirm Unit reverted to AVAILABLE for future brokerage + logged unit_status_history
        u_after = client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]
        assert u_after["status"] == "AVAILABLE"
        hist_res = client.get(f"/api/v1/units/{unit_id}/status-history", headers=headers)
        assert hist_res.status_code == 200, hist_res.text
        hist_items = hist_res.json()["data"]
        assert any(h["old_status"] == "RENTED" and h["new_status"] == "AVAILABLE" for h in hist_items)

        # Confirm ALL documents (including expired lease & PMC) remain preserved & searchable in full vault!
        u_docs_after = client.get(f"/api/v1/documents?unit_id={unit_id}&page_size=100", headers=headers).json()["data"]
        u_doc_map = {d["document_id"]: d for d in u_docs_after}
        assert {doc_unit_id, doc_pmc_id, doc_lease_id}.issubset(u_doc_map.keys())
        assert u_doc_map[doc_lease_id]["is_expired"] is True
        assert u_doc_map[doc_pmc_id]["is_expired"] is True
        assert u_doc_map[doc_unit_id]["is_expired"] is False  # Title deed remains active!

        # Confirm active_only=true (used by Inventory Screen) HIDES expired contracts while keeping active docs!
        u_docs_active_only = client.get(f"/api/v1/documents?unit_id={unit_id}&active_only=true&page_size=100", headers=headers).json()["data"]
        u_active_ids = {d["document_id"] for d in u_docs_active_only}
        assert doc_unit_id in u_active_ids
        assert doc_lease_id not in u_active_ids
        assert doc_pmc_id not in u_active_ids

        # Verify manual termination via PATCH /tenancies/{tid}?status=TERMINATED also preserves docs & releases unit
        ten2_res = client.post(
            "/api/v1/tenancies",
            json={
                "unit_id": unit_id,
                "tenant_customer_id": tenant_id,
                "contract_type": "RESIDENTIAL",
                "start_date": date.today().isoformat(),
                "end_date": (date.today() + timedelta(days=365)).isoformat(),
                "rent_amount": 38000.0,
                "payment_frequency": "ANNUAL",
                "generate_installments": False,
            },
            headers=headers,
        )
        assert ten2_res.status_code == 201, ten2_res.text
        ten2_id = ten2_res.json()["data"]["tenancy_id"]
        assert client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]["status"] == "RENTED"

        term_res = client.patch(f"/api/v1/tenancies/{ten2_id}?status=TERMINATED", headers=headers)
        assert term_res.status_code == 200, term_res.text
        assert term_res.json()["data"]["unit_released"] is True
        assert client.get(f"/api/v1/units/{unit_id}", headers=headers).json()["data"]["status"] == "AVAILABLE"

        # Verify all 11 new Saudi inventory legal/engineering document types are registered
        dt_codes = {d["code"] for d in client.get("/api/v1/document-types", headers=headers).json()["data"]}
        expected_new_codes = {
            "SHARIA_POWER_OF_ATTORNEY", "REAL_ESTATE_REGISTRY_DEED", "BUILDING_PERMIT",
            "OCCUPANCY_CERTIFICATE", "ARCHITECTURAL_PLANS", "MEP_PLANS",
            "UNIT_SUBDIVISION_DOC", "SITE_SURVEY_SKETCH", "INSURANCE_POLICY",
            "SERVICE_MAINTENANCE_CONTRACT", "ENCUMBRANCE_LIEN_CERT",
        }
        assert expected_new_codes.issubset(dt_codes)

        # Verify Multi-Owner + POA Representative + Multi-Deed + REGA Statutory Disclosures + Brokerage Contract HTML
        co_owner_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "فهد", "last_name": f"الشريك-{ts}", "mobile": f"+96652{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]
        rep_id = client.post(
            "/api/v1/customers",
            json={"customer_type": "INDIVIDUAL", "first_name": "ماجد", "last_name": f"الوكيل-{ts}", "mobile": f"+96651{ts % 10000000:07d}"},
            headers=headers,
        ).json()["data"]["customer_id"]

        assert client.post(
            "/api/v1/assets/ownerships",
            json={"asset_level": "PROJECT", "project_id": prj_id, "customer_id": owner_id, "role_type": "CO_OWNER", "ownership_share_percent": 60.0, "is_primary": True},
            headers=headers,
        ).status_code == 201
        assert client.post(
            "/api/v1/assets/ownerships",
            json={"asset_level": "PROJECT", "project_id": prj_id, "customer_id": co_owner_id, "role_type": "CO_OWNER", "ownership_share_percent": 40.0},
            headers=headers,
        ).status_code == 201
        assert client.post(
            "/api/v1/assets/ownerships",
            json={
                "asset_level": "PROJECT", "project_id": prj_id, "customer_id": rep_id,
                "role_type": "AGENT_POA", "representative_for_customer_id": owner_id,
                "poa_number": f"450199{ts % 1000}", "poa_date": "2026-01-15",
                "poa_scope": "التسويق والتأجير والبيع والتوقيع واستلام العربون",
            },
            headers=headers,
        ).status_code == 201

        assert client.post(
            "/api/v1/assets/deeds",
            json={
                "asset_level": "PROJECT", "project_id": prj_id,
                "deed_number": f"DEED-A-{ts}", "deed_type": "ELECTRONIC_DEED",
                "deed_date": "2024-03-10", "area_sqm": 2500.0,
                "encumbrance_status": "MORTGAGED", "mortgage_holder": "بنك الراجحي للتمويل العقاري",
                "encumbrance_details": "رهن تمويلي من الدرجة الأولى بقيمة 2 مليون",
                "disputes_disclosure": "لا توجد أي نزاعات قضائية على الصك",
                "easements_rights": "حق مرور مشترك بواجهة 6 متر شمالاً",
                "utilities_services_status": "مياه وكهرباء وألياف بصرية متصلة",
                "material_facts_disclosure": "قريب من محطة مترو مستقبلية",
                "is_primary": True,
            },
            headers=headers,
        ).status_code == 201
        assert client.post(
            "/api/v1/assets/deeds",
            json={
                "asset_level": "PROJECT", "project_id": prj_id,
                "deed_number": f"RER-B-{ts}", "deed_type": "REAL_ESTATE_REGISTRY",
                "deed_date": "2025-02-20", "area_sqm": 1800.0, "encumbrance_status": "CLEAR",
            },
            headers=headers,
        ).status_code == 201

        brk_doc = client.post(
            "/api/v1/documents/generate",
            json={"document_type_code": "BROKERAGE_MARKETING_CONTRACT", "unit_id": unit_id, "customer_id": owner_id},
            headers=headers,
        )
        assert brk_doc.status_code == 201, brk_doc.text
        brk_html = client.get(f"/api/v1/documents/{brk_doc.json()['data']['document_id']}/html", headers=headers).text
        assert f"DEED-A-{ts}" in brk_html
        assert f"RER-B-{ts}" in brk_html
        assert f"450199{ts % 1000}" in brk_html
        assert f"الشريك-{ts}" in brk_html
        assert "بنك الراجحي للتمويل العقاري" in brk_html
        assert "لا توجد أي نزاعات قضائية على الصك" in brk_html
        assert "حق مرور مشترك بواجهة 6 متر شمالاً" in brk_html

        # Verify deed, ownership, and document inheritance down to Unit & Building
        unit_deeds = client.get(f"/api/v1/assets/deeds?unit_id={unit_id}", headers=headers).json()["data"]
        unit_deed_nums = {d["deed_number"] for d in unit_deeds}
        assert f"DEED-A-{ts}" in unit_deed_nums
        assert f"RER-B-{ts}" in unit_deed_nums
        assert all(d["is_inherited"] is True for d in unit_deeds if d["deed_number"] in (f"DEED-A-{ts}", f"RER-B-{ts}"))

        unit_owners = client.get(f"/api/v1/assets/ownerships?unit_id={unit_id}", headers=headers).json()["data"]
        assert len(unit_owners) >= 3
        assert all(o["is_inherited"] is True for o in unit_owners)

        u_docs_inh = client.get(
            f"/api/v1/documents?unit_id={unit_id}&active_only=true&include_inherited=true&page_size=100",
            headers=headers,
        ).json()["data"]
        u_inh_ids = {d["document_id"] for d in u_docs_inh}
        assert {doc_unit_id, doc_bld_id, doc_proj_id}.issubset(u_inh_ids)

        # UI link & modal verification
        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "openInventoryLegalVaultModal" in prop_html
        assert "active_only=true" in prop_html
        assert "include_inherited=true" in prop_html
        assert "resolveMediaUrl(" in prop_html
        assert "🔒" not in prop_html
        assert "det-docs-btn" in prop_html

        docs_html = Path("/home/nemro/RECRM/src/ui/documents.html").read_text(encoding="utf-8")
        assert "asset-scope-banner" in docs_html
        assert "activeAssetScope" in docs_html
        assert "SHARIA_POWER_OF_ATTORNEY" in docs_html
        assert "ENCUMBRANCE_LIEN_CERT" in docs_html
