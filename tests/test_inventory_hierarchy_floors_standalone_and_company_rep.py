import os
import unittest
from pathlib import Path
import asyncpg
from fastapi.testclient import TestClient

from app.main import app
from app.config import settings


class TestInventoryHierarchyFloorsStandaloneAndCompanyRep(unittest.IsolatedAsyncioTestCase):
    """
    End-to-end verification of:
      1. COMPANY customer creation & editing without 'New Customer' placeholder,
         plus optional Authorized Representative (first_name / last_name) while preserving company_name priority.
      2. 3-Tier Asset Ownership & Marketing Hierarchy (Project Developer -> Building Owner -> Unit Owner).
      3. Architectural 5-Level Floor Breakdown (Basement B1, Ground G, 1st, 2nd, Roof Annex) matching Joud Tower (9 units).
      4. Standalone Units & Standalone Buildings in a City & District without requiring a Project or Building.
    """

    async def test_01_company_customer_without_and_with_authorized_rep(self):
        created_customer_ids = []
        created_project_ids = []
        try:
            with TestClient(app) as client:
                # A. Verify live synced records customer-1850 & project-346 & building-199 if present
                c1850_res = client.get("/api/v1/customers/customer-1850")
                if c1850_res.status_code == 200:
                    c1850 = c1850_res.json()["data"]
                    self.assertEqual(c1850["customer_type"], "COMPANY")
                    self.assertEqual(c1850["company_name"], "شركة العقارات السيبرانية")
                    self.assertEqual(c1850["full_name"], "شركة العقارات السيبرانية")
                    self.assertIsNone(c1850["first_name"])
                    self.assertIsNone(c1850["last_name"])
                    self.assertIsNone(c1850["authorized_person_name"])

                p346_res = client.get("/api/v1/projects?search=project-346")
                if p346_res.status_code == 200:
                    p_items = p346_res.json()["data"]
                    p346 = next((p for p in p_items if p["project_id"] == "project-346"), None)
                    if p346:
                        self.assertTrue(p346["developer_name"])
                        self.assertNotIn("New Customer", p346["developer_name"])

                b199_res = client.get("/api/v1/buildings?search=TOWER_MK_346_01")
                if b199_res.status_code == 200:
                    b_items = b199_res.json()["data"]
                    b199 = next((b for b in b_items if b["building_id"] == "building-199"), None)
                    if b199:
                        self.assertEqual(b199["floors_count"], 5)
                        self.assertEqual(b199["basements_count"], 1)
                        self.assertTrue(b199["has_ground_floor"])
                        self.assertEqual(b199["upper_floors_count"], 2)
                        self.assertTrue(b199["has_annex"])
                        self.assertEqual(b199["owner_name"], "شركة العقارات السيبرانية")
                        self.assertTrue(b199["developer_name"])
                        self.assertNotIn("New Customer", b199["developer_name"])
                        codes = [fo["floor_no"] for fo in (b199["floor_options"] or [])]
                        self.assertEqual(codes, [-1, 0, 1, 2, 3])

                # B. Create COMPANY customer WITHOUT authorized rep
                res_no_rep = client.post("/api/v1/customers", json={
                    "customer_type": "COMPANY",
                    "company_name": "شركة الإعمار المكي الحديث",
                    "mobile": "+966591112233",
                    "email": "info@makkah-modern-dev.test",
                })
                self.assertEqual(res_no_rep.status_code, 201, res_no_rep.text)
                comp1 = res_no_rep.json()["data"]
                created_customer_ids.append(comp1["customer_id"])
                self.assertIsNone(comp1["first_name"])
                self.assertIsNone(comp1["last_name"])
                self.assertEqual(comp1["full_name"], "شركة الإعمار المكي الحديث")
                self.assertIsNone(comp1["authorized_person_name"])

                # C. Update COMPANY customer to ADD an authorized representative
                patch_rep = client.patch(f"/api/v1/customers/{comp1['customer_id']}", json={
                    "first_name": "معاذ",
                    "last_name": "النمري",
                })
                self.assertEqual(patch_rep.status_code, 200, patch_rep.text)
                comp1_upd = patch_rep.json()["data"]
                self.assertEqual(comp1_upd["first_name"], "معاذ")
                self.assertEqual(comp1_upd["last_name"], "النمري")
                self.assertEqual(comp1_upd["authorized_person_name"], "معاذ النمري")
                # Primary legal display name MUST remain company_name!
                self.assertEqual(comp1_upd["full_name"], "شركة الإعمار المكي الحديث")

                # D. Link COMPANY with authorized rep as Project Developer -> developer_name MUST still be company_name!
                prj_res = client.post("/api/v1/projects", json={
                    "name_ar": "مشروع بوابة البيعة",
                    "name_en": "Albaiyh Gate Project",
                    "city_id": "city-10",
                    "district_name": "حي البيعة",
                    "developer_customer_id": comp1["customer_id"],
                    "status": "ACTIVE",
                })
                self.assertEqual(prj_res.status_code, 201, prj_res.text)
                prj = prj_res.json()["data"]
                created_project_ids.append(prj["project_id"])
                self.assertEqual(prj["developer_name"], "شركة الإعمار المكي الحديث")
                self.assertEqual(prj["district_name"], "حي البيعة")
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                for pid in created_project_ids:
                    await conn.execute("DELETE FROM projects WHERE project_id = $1", pid)
                for cid in created_customer_ids:
                    await conn.execute("DELETE FROM audit_logs WHERE entity_type = 'CUSTOMER' AND entity_id = $1", cid)
                    await conn.execute("DELETE FROM customers WHERE customer_id = $1", cid)
            finally:
                await conn.close()

    async def test_02_three_tier_ownership_and_5_level_joud_tower_9_units(self):
        created_unit_ids = []
        created_building_ids = []
        created_project_ids = []
        created_customer_ids = []

        try:
            with TestClient(app) as client:
                # 1. Create 3 distinct stakeholders:
                #    - Developer Co (Project Developer)
                #    - Investor Building Owner Co (Building Owner)
                #    - Individual Unit Buyer (Owner of 1 sold apartment)
                dev_res = client.post("/api/v1/customers", json={
                    "customer_type": "COMPANY",
                    "company_name": "شركة تطوير الأبراج السيبرانية",
                    "first_name": "خالد",
                    "last_name": "المفوض",
                    "mobile": "+966592220001",
                })
                bld_owner_res = client.post("/api/v1/customers", json={
                    "customer_type": "COMPANY",
                    "company_name": "صندوق جود لإدارة الأصول العقارية",
                    "mobile": "+966592220002",
                })
                unit_buyer_res = client.post("/api/v1/customers", json={
                    "customer_type": "INDIVIDUAL",
                    "first_name": "عبدالله",
                    "last_name": "الحربي",
                    "mobile": "+966592220003",
                })
                dev_id = dev_res.json()["data"]["customer_id"]
                bld_owner_id = bld_owner_res.json()["data"]["customer_id"]
                unit_buyer_id = unit_buyer_res.json()["data"]["customer_id"]
                created_customer_ids.extend([dev_id, bld_owner_id, unit_buyer_id])

                # 2. Create Project with Developer Co
                p_res = client.post("/api/v1/projects", json={
                    "name_ar": "مشروع حي البيعة النموذجي",
                    "name_en": "Model Albaiyh Project",
                    "city_id": "city-10",
                    "district_name": "حي البيعة",
                    "developer_customer_id": dev_id,
                })
                self.assertEqual(p_res.status_code, 201, p_res.text)
                project_id = p_res.json()["data"]["project_id"]
                created_project_ids.append(project_id)

                # 3. Create Building initially inheriting Project Developer, then override Building Owner to Fund
                b_res = client.post("/api/v1/buildings", json={
                    "project_id": project_id,
                    "building_code": "TWR-JOUD-TEST-01",
                    "name": "Joud Tower Test",
                    "basements_count": 1,
                    "has_ground_floor": True,
                    "upper_floors_count": 2,
                    "has_annex": True,
                })
                self.assertEqual(b_res.status_code, 201, b_res.text)
                bld = b_res.json()["data"]
                building_id = bld["building_id"]
                created_building_ids.append(building_id)

                # Auto-calculated 1 + 1 + 2 + 1 = 5 architectural levels & inherited owner = dev_id
                self.assertEqual(bld["floors_count"], 5)
                self.assertEqual(bld["owner_customer_id"], dev_id)
                self.assertEqual(bld["developer_customer_id"], dev_id)
                self.assertEqual(bld["city_id"], "city-10")
                self.assertEqual(bld["district_name"], "حي البيعة")
                self.assertEqual([o["floor_no"] for o in bld["floor_options"]], [-1, 0, 1, 2, 3])

                # Update Building Owner to Investor Fund (while Marketing Developer stays Developer Co)
                b_upd = client.put(f"/api/v1/buildings/{building_id}", json={
                    "owner_customer_id": bld_owner_id,
                })
                self.assertEqual(b_upd.status_code, 200, b_upd.text)
                self.assertEqual(b_upd.json()["data"]["owner_name"], "صندوق جود لإدارة الأصول العقارية")
                self.assertEqual(b_upd.json()["data"]["developer_name"], "شركة تطوير الأبراج السيبرانية")

                # 4. Find commercial & apartment property types
                pts = client.get("/api/v1/property-types").json()["data"]
                comm_pt = next((t["property_type_id"] for t in pts if "محلات" in (t.get("name_ar") or "") or "COMMERCIAL" in (t.get("code") or "").upper()), pts[0]["property_type_id"])
                apt_pt = next((t["property_type_id"] for t in pts if "شقق" in (t.get("name_ar") or "") or "شقة" in (t.get("name_ar") or "") or "APART" in (t.get("code") or "").upper()), pts[0]["property_type_id"])

                # 5. Create all 9 units of Joud Tower across the 5 architectural levels
                units_blueprint = [
                    ("B1-WAREHOUSE", comm_pt, -1, "البدروم / القبو (B1)", None),
                    ("G-SHOP-01", comm_pt, 0, "الدور الأرضي (G)", None),
                    ("G-SHOP-02", comm_pt, 0, "الدور الأرضي (G)", None),
                    ("G-APT-BACK", apt_pt, 0, "الدور الأرضي (G)", None),
                    ("F1-APT-101", apt_pt, 1, "الدور الأول (1)", None),
                    ("F1-APT-102", apt_pt, 1, "الدور الأول (1)", unit_buyer_id),  # Individually owned unit!
                    ("F2-APT-201", apt_pt, 2, "الدور الثاني (2)", None),
                    ("F2-APT-202", apt_pt, 2, "الدور الثاني (2)", None),
                    ("R-ANNEX-01", apt_pt, 3, "الملحق العلوي (Annex)", None),
                ]

                for u_num, pt_id, fl_no, expected_label, custom_owner in units_blueprint:
                    u_res = client.post("/api/v1/units", json={
                        "building_id": building_id,
                        "unit_number": u_num,
                        "property_type_id": pt_id,
                        "floor_no": fl_no,
                        "area_sqm": 120.0,
                        "rent_price": 45000.0,
                        "listing_purpose": "RENT",
                        "owner_customer_id": custom_owner,
                    })
                    self.assertEqual(u_res.status_code, 201, f"Failed for {u_num}: {u_res.text}")
                    u = u_res.json()["data"]
                    created_unit_ids.append(u["unit_id"])
                    self.assertEqual(u["floor_no"], fl_no)
                    self.assertEqual(u["floor_label"], expected_label)
                    self.assertEqual(u["total_floors"], 5)
                    self.assertEqual(u["city_id"], "city-10")
                    self.assertEqual(u["district_name"], "حي البيعة")
                    # Marketing Developer is always preserved!
                    self.assertEqual(u["developer_name"], "شركة تطوير الأبراج السيبرانية")
                    if custom_owner:
                        self.assertEqual(u["owner_name"], "عبدالله الحربي")
                    else:
                        self.assertEqual(u["owner_name"], "صندوق جود لإدارة الأصول العقارية")

                # 6. Out-of-bounds floor validation: -2 (only 1 basement) and 4 (above Roof Annex 3) -> HTTP 400
                bad_b2 = client.post("/api/v1/units", json={
                    "building_id": building_id,
                    "unit_number": "BAD-B2",
                    "property_type_id": comm_pt,
                    "floor_no": -2,
                })
                self.assertEqual(bad_b2.status_code, 400)

                bad_f4 = client.post("/api/v1/units", json={
                    "building_id": building_id,
                    "unit_number": "BAD-F4",
                    "property_type_id": apt_pt,
                    "floor_no": 4,
                })
                self.assertEqual(bad_f4.status_code, 400)
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                for uid in created_unit_ids:
                    await conn.execute("DELETE FROM unit_status_history WHERE unit_id = $1", uid)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_type = 'UNIT' AND entity_id = $1", uid)
                    await conn.execute("DELETE FROM units WHERE unit_id = $1", uid)
                for bid in created_building_ids:
                    await conn.execute("DELETE FROM buildings WHERE building_id = $1", bid)
                for pid in created_project_ids:
                    await conn.execute("DELETE FROM projects WHERE project_id = $1", pid)
                for cid in created_customer_ids:
                    await conn.execute("DELETE FROM audit_logs WHERE entity_type = 'CUSTOMER' AND entity_id = $1", cid)
                    await conn.execute("DELETE FROM customers WHERE customer_id = $1", cid)
            finally:
                await conn.close()

    async def test_03_standalone_unit_and_standalone_building_in_city_and_district(self):
        created_unit_ids = []
        created_building_ids = []
        try:
            with TestClient(app) as client:
                # 1. Standalone unit WITHOUT city_id -> 400 validation error
                missing_city = client.post("/api/v1/units", json={
                    "project_id": None,
                    "building_id": None,
                    "unit_number": "STANDALONE-NO-CITY-01",
                    "asking_price": 1400000.0,
                })
                self.assertEqual(missing_city.status_code, 400)

                # 2. Standalone unit WITH city_id & district_name (no Project, no Building) -> 201 Created!
                ok_standalone = client.post("/api/v1/units", json={
                    "project_id": None,
                    "building_id": None,
                    "city_id": "city-10",
                    "district_name": "حي الشوقية",
                    "unit_number": "VILLA-SHAWQIYAH-77",
                    "property_type_id": "property_type-8",
                    "total_floors": 2,
                    "area_sqm": 380.0,
                    "bedrooms": 5,
                    "bathrooms": 4,
                    "asking_price": 1850000.0,
                    "listing_purpose": "SALE",
                })
                self.assertEqual(ok_standalone.status_code, 201, ok_standalone.text)
                su = ok_standalone.json()["data"]
                created_unit_ids.append(su["unit_id"])
                self.assertIsNone(su["project_id"])
                self.assertIsNone(su["building_id"])
                self.assertEqual(su["city_id"], "city-10")
                self.assertEqual(su["city_name_ar"], "مكة المكرمة")
                self.assertEqual(su["district_name"], "حي الشوقية")

                # Search & filter by city_id and district text
                by_city = client.get("/api/v1/units?city_id=city-10&search=الشوقية")
                self.assertEqual(by_city.status_code, 200)
                self.assertTrue(any(x["unit_id"] == su["unit_id"] for x in by_city.json()["data"]))

                # 3. Standalone Building in a City & District without a Project -> 201 Created!
                sb_res = client.post("/api/v1/buildings", json={
                    "project_id": None,
                    "city_id": "city-10",
                    "district_name": "حي الرصيفة",
                    "building_code": "STANDALONE-BLD-RSF-01",
                    "name": "عمارة الرصيفة المستقلة",
                    "basements_count": 0,
                    "has_ground_floor": True,
                    "upper_floors_count": 3,
                    "has_annex": True,
                })
                self.assertEqual(sb_res.status_code, 201, sb_res.text)
                sb = sb_res.json()["data"]
                created_building_ids.append(sb["building_id"])
                self.assertIsNone(sb["project_id"])
                self.assertEqual(sb["city_id"], "city-10")
                self.assertEqual(sb["district_name"], "حي الرصيفة")
                self.assertEqual(sb["floors_count"], 5)  # Ground + 3 Upper + Annex
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                for uid in created_unit_ids:
                    await conn.execute("DELETE FROM unit_status_history WHERE unit_id = $1", uid)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_type = 'UNIT' AND entity_id = $1", uid)
                    await conn.execute("DELETE FROM units WHERE unit_id = $1", uid)
                for bid in created_building_ids:
                    await conn.execute("DELETE FROM buildings WHERE building_id = $1", bid)
            finally:
                await conn.close()

    def test_04_ui_html_authorized_rep_and_floor_controls_present(self):
        root = Path(__file__).resolve().parent.parent / "src" / "ui"
        cust_html = (root / "customers.html").read_text(encoding="utf-8")
        leads_html = (root / "leads.html").read_text(encoding="utf-8")
        props_html = (root / "properties.html").read_text(encoding="utf-8")

        # Authorized representative labels & non-hiding logic in customers.html and leads.html
        self.assertIn("form_rep_first_name", cust_html)
        self.assertIn("add-auth-rep-hint", cust_html)
        self.assertIn("indRow.style.display = 'grid';", cust_html)
        self.assertIn("qc-auth-rep-hint", leads_html)

        # Architectural floor breakdown, smart floor selector, developer/owner hierarchy, and standalone city/district in properties.html
        self.assertIn("add-bld-basements", props_html)
        self.assertIn("add-bld-upper-floors", props_html)
        self.assertIn("add-bld-has-annex", props_html)
        self.assertIn("add-floor-select", props_html)
        self.assertIn("add-unit-city", props_html)
        self.assertIn("add-unit-district", props_html)
        self.assertIn("add-developer-id", props_html)
