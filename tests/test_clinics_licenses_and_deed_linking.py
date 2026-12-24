import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


def test_medical_clinics_licenses_and_building_deed_linking():
    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        # 1. Verify CLINICS / MEDICAL CENTERS property type & MINISTRY_OF_HEALTH_LICENSE document type exist
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        clinic_pt = next((p for p in ptypes if "CLINIC" in (p.get("code") or "").upper()), None)
        assert clinic_pt is not None, "CLINICS / MEDICAL CENTERS property type missing"
        assert "العيادات" in clinic_pt["name_ar"]

        bld_pt = next((p for p in ptypes if (p.get("code") or "").upper() == "BUILDING"), None)
        assert bld_pt is not None

        dtypes = client.get("/api/v1/document-types", headers=headers).json()["data"]
        dt_codes = {d["code"] for d in dtypes}
        assert "TITLE_DEED" in dt_codes
        assert "CIVIL_DEFENSE_LICENSE" in dt_codes
        assert "MINISTRY_OF_HEALTH_LICENSE" in dt_codes

        # 2. Verify high page_size=500 works without 422 (fixes edit-doc-unit empty dropdown bug)
        u_list_500 = client.get("/api/v1/units?page_size=500", headers=headers)
        assert u_list_500.status_code == 200, u_list_500.text

        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]

        # Create a Commercial Building + a Medical Clinic unit inside it + a BUILDING-type unit
        bld_res = client.post(
            "/api/v1/buildings",
            json={
                "city_id": city_id,
                "building_code": f"MED-BLD-{ts}",
                "name": f"برج العيادات والمكاتب {ts}",
                "building_type": "COMMERCIAL",
                "floors_count": 3,
                "has_ground_floor": True,
                "upper_floors_count": 2,
            },
            headers=headers,
        )
        assert bld_res.status_code == 201, bld_res.text
        bld_id = bld_res.json()["data"]["building_id"]

        clinic_res = client.post(
            "/api/v1/units",
            json={
                "building_id": bld_id,
                "unit_number": f"CLN-{ts}",
                "unit_name": "عيادة أسنان وتقويم — الدور الأرضي",
                "description": "عيادة مجهزة بغرفتي كشف وتعقيم ومدخل مستقل لذوي الإعاقة",
                "property_type_id": clinic_pt["property_type_id"],
                "floor_no": 0,
                "area_sqm": 100.0,
                "rent_price": 65000.0,
                "listing_purpose": "RENT",
                "civil_defense_license_no": f"CD-{ts}",
                "civil_defense_license_expiry": "2028-12-31",
                "health_license_no": f"MOH-{ts}",
                "health_license_expiry": "2028-06-30",
            },
            headers=headers,
        )
        assert clinic_res.status_code == 201, clinic_res.text
        clinic_u = clinic_res.json()["data"]
        assert clinic_u["unit_name"] == "عيادة أسنان وتقويم — الدور الأرضي"
        assert "غرفتي كشف" in clinic_u["description"]
        assert clinic_u["civil_defense_license_no"] == f"CD-{ts}"
        assert clinic_u["health_license_no"] == f"MOH-{ts}"

        # Standalone unit of type BUILDING ('عمارة')
        bld_unit_res = client.post(
            "/api/v1/units",
            json={
                "city_id": city_id,
                "unit_number": f"UBLD-{ts}",
                "unit_name": "عمارة تجارية مستقلة",
                "property_type_id": bld_pt["property_type_id"],
                "total_floors": 4,
                "area_sqm": 600.0,
            },
            headers=headers,
        )
        assert bld_unit_res.status_code == 201, bld_unit_res.text
        bld_unit_id = bld_unit_res.json()["data"]["unit_id"]

        # Search units by clinic name and health license number
        s_res = client.get(f"/api/v1/units?search=MOH-{ts}", headers=headers)
        assert s_res.status_code == 200
        assert any(u["unit_id"] == clinic_u["unit_id"] for u in s_res.json()["data"])

        created_doc_ids = []
        try:
            # 3. Attach TITLE_DEED to Building itself, BUILDING-type Unit, and Medical Clinic Unit
            d_bld = client.post(
                "/api/v1/documents",
                json={
                    "file_name": f"صك_ملكية_برج_{ts}.pdf",
                    "document_type_code": "TITLE_DEED",
                    "building_id": bld_id,
                },
                headers=headers,
            )
            assert d_bld.status_code == 201, d_bld.text
            d_bld_data = d_bld.json()["data"]
            created_doc_ids.append(d_bld_data["document_id"])
            assert d_bld_data["building_id"] == bld_id

            # Edit document to re-link to the BUILDING-type unit (verifying PUT resolves asset hierarchy)
            upd = client.put(
                f"/api/v1/documents/{d_bld_data['document_id']}",
                json={"unit_id": bld_unit_id, "building_id": None},
                headers=headers,
            )
            assert upd.status_code == 200, upd.text
            assert upd.json()["data"]["unit_id"] == bld_unit_id

            # Attach MINISTRY_OF_HEALTH_LICENSE & CIVIL_DEFENSE_LICENSE to Clinic unit
            d_moh = client.post(
                "/api/v1/documents",
                json={
                    "file_name": f"ترخيص_صحة_عيادة_{ts}.pdf",
                    "document_type_code": "MINISTRY_OF_HEALTH_LICENSE",
                    "unit_id": clinic_u["unit_id"],
                },
                headers=headers,
            )
            assert d_moh.status_code == 201, d_moh.text
            created_doc_ids.append(d_moh.json()["data"]["document_id"])
            assert d_moh.json()["data"]["unit_id"] == clinic_u["unit_id"]
            assert d_moh.json()["data"]["building_id"] == bld_id
        finally:
            for did in created_doc_ids:
                client.delete(f"/api/v1/documents/{did}", headers=headers)

        # 4. UI smoke checks
        doc_html = Path("/home/nemro/RECRM/src/ui/documents.html").read_text(encoding="utf-8")
        assert "edit-doc-building" in doc_html
        assert "onUploadBuildingChange" in doc_html
        assert "MINISTRY_OF_HEALTH_LICENSE" in doc_html
        assert "page_size=500" in doc_html

        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "add-unit-name" in prop_html
        assert "add-civil-defense-no" in prop_html
        assert "add-health-license-no" in prop_html
        assert prop_html.count("async function openInventoryLegalVaultModal") == 1


def test_bidirectional_sync_between_documents_and_asset_deeds():
    """
    Verify:
      1. Uploading TITLE_DEED via POST /api/v1/documents with deed metadata auto-creates a linked `asset_deeds` row
         and updates `title_deed_number` on the Building/Unit when `is_primary=True`.
      2. Creating a deed via POST /api/v1/assets/deeds (multipart with file AND JSON without file) auto-creates
         a linked `documents` record and populates `asset_deeds.document_id`.
    """
    import json

    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000) + 99

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        apt_pt = next((p["property_type_id"] for p in ptypes if "CLINIC" in (p.get("code") or "").upper()), ptypes[-1]["property_type_id"])

        bld = client.post(
            "/api/v1/buildings",
            json={"city_id": city_id, "building_code": f"SYNC-B-{ts}", "name": f"مبنى التزامن {ts}", "floors_count": 2},
            headers=headers,
        ).json()["data"]
        bld_id = bld["building_id"]

        unit = client.post(
            "/api/v1/units",
            json={"building_id": bld_id, "unit_number": f"SYNC-U-{ts}", "property_type_id": apt_pt, "floor_no": 0, "area_sqm": 120.0},
            headers=headers,
        ).json()["data"]
        unit_id = unit["unit_id"]

        created_doc_ids = []
        created_deed_ids = []
        try:
            # Direction A: Upload from Documents screen (multipart + metadata) -> must populate asset_deeds + building.title_deed_number
            deed_num_a = f"31099{ts % 1000000}"
            deed_meta = {
                "deed_number": deed_num_a,
                "deed_type": "ELECTRONIC_DEED",
                "deed_date": "2026-03-01",
                "area_sqm": 750.0,
                "issuing_authority": "البورصة العقارية",
                "encumbrance_status": "MORTGAGED",
                "mortgage_holder": "البنك الأهلي السعودي",
                "disputes_disclosure": "خالي من أي نزاعات قضائية",
                "easements_rights": "واجهة تجارية 12 متر",
                "utilities_services_status": "كهرباء ومياه متصلة",
                "is_primary": True,
            }
            doc_bytes = b"%PDF-1.4 sample deed upload bytes"
            r_doc = client.post(
                "/api/v1/documents",
                data={
                    "file_name": f"صك_مبنى_{deed_num_a}.pdf",
                    "document_type_code": "TITLE_DEED",
                    "building_id": bld_id,
                    "issued_at": "2026-03-01",
                    "metadata": json.dumps(deed_meta),
                },
                files={"file": (f"deed_{deed_num_a}.pdf", doc_bytes, "application/pdf")},
                headers=headers,
            )
            assert r_doc.status_code == 201, r_doc.text
            doc_a = r_doc.json()["data"]
            created_doc_ids.append(doc_a["document_id"])
            assert doc_a["metadata"] and doc_a["metadata"].get("deed_id")

            deeds_bld = client.get(f"/api/v1/assets/deeds?building_id={bld_id}", headers=headers).json()["data"]
            synced_deed = next((d for d in deeds_bld if d["deed_number"] == deed_num_a), None)
            assert synced_deed is not None
            created_deed_ids.append(synced_deed["deed_id"])
            assert synced_deed["document_id"] == doc_a["document_id"]
            assert synced_deed["encumbrance_status"] == "MORTGAGED"
            assert synced_deed["mortgage_holder"] == "البنك الأهلي السعودي"

            bld_refreshed = client.get(f"/api/v1/buildings/{bld_id}", headers=headers).json()["data"]
            assert bld_refreshed["title_deed_number"] == deed_num_a

            # Direction B1: Create Deed via Inventory Deeds tab (multipart with file) -> must auto-create document in `documents`
            deed_num_b = f"41088{ts % 1000000}"
            unit_pdf_bytes = b"%PDF-1.4 binary unit deed from inventory tab"
            r_deed_file = client.post(
                "/api/v1/assets/deeds",
                data={
                    "asset_level": "UNIT",
                    "unit_id": unit_id,
                    "deed_number": deed_num_b,
                    "deed_type": "REAL_ESTATE_REGISTRY",
                    "deed_date": "2026-04-10",
                    "area_sqm": "120.0",
                    "issuing_authority": "السجل العقاري RER",
                    "encumbrance_status": "CLEAR",
                    "disputes_disclosure": "سجل عيني موثق بلا قيود",
                    "is_primary": "true",
                },
                files={"file": (f"rer_{deed_num_b}.pdf", unit_pdf_bytes, "application/pdf")},
                headers=headers,
            )
            assert r_deed_file.status_code == 201, r_deed_file.text
            deed_b = r_deed_file.json()["data"]
            created_deed_ids.append(deed_b["deed_id"])
            assert deed_b["document_id"] is not None
            created_doc_ids.append(deed_b["document_id"])

            pdf_dl = client.get(f"/api/v1/documents/{deed_b['document_id']}/pdf", headers=headers)
            assert pdf_dl.status_code == 200
            assert pdf_dl.content == unit_pdf_bytes

            # Direction B2: Create Deed via JSON (no binary file) -> still creates document & renders dynamic HTML/PDF
            deed_num_c = f"51077{ts % 1000000}"
            r_deed_json = client.post(
                "/api/v1/assets/deeds",
                json={
                    "asset_level": "UNIT",
                    "unit_id": unit_id,
                    "deed_number": deed_num_c,
                    "deed_type": "SUBDIVISION_DEED",
                    "deed_date": "2026-05-01",
                    "issuing_authority": "فرز وزارة البلديات والإسكان",
                    "encumbrance_status": "RESTRICTED",
                    "disputes_disclosure": "ارتفاق ممر طوارئ مشترك",
                    "is_primary": False,
                },
                headers=headers,
            )
            assert r_deed_json.status_code == 201, r_deed_json.text
            deed_c = r_deed_json.json()["data"]
            created_deed_ids.append(deed_c["deed_id"])
            assert deed_c["document_id"] is not None
            created_doc_ids.append(deed_c["document_id"])

            html_c = client.get(f"/api/v1/documents/{deed_c['document_id']}/html", headers=headers).text
            assert deed_num_c in html_c
            assert "ارتفاق ممر طوارئ مشترك" in html_c
        finally:
            for did in created_deed_ids:
                client.delete(f"/api/v1/assets/deeds/{did}", headers=headers)
            for doc_id in created_doc_ids:
                client.delete(f"/api/v1/documents/{doc_id}", headers=headers)

        # Confirm UI files expose unified deed & disclosure controls
        doc_html = Path("/home/nemro/RECRM/src/ui/documents.html").read_text(encoding="utf-8")
        assert "up-deed-fields-box" in doc_html
        assert "toggleUploadDeedFields" in doc_html
        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "ilv-deed-file" in prop_html
        assert "ilv-doc-deed-box" in prop_html
