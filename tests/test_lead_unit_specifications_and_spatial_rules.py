import unittest
import asyncpg
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings

class TestLeadUnitSpecificationsAndSpatialRules(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.conn = await asyncpg.connect(settings.asyncpg_dsn)
        # Ensure clean state or lookup reference data
        self.city_id = await self.conn.fetchval("SELECT city_id FROM cities LIMIT 1") or "city-1"
        self.user_id = await self.conn.fetchval("SELECT user_id FROM users LIMIT 1") or "user-1"
        self.org_id = await self.conn.fetchval("SELECT organization_id FROM organizations LIMIT 1") or "org-1"
        
        # Land property type
        self.land_pt_id = await self.conn.fetchval(
            "SELECT property_type_id FROM property_types WHERE code = 'LAND' OR category ILIKE '%LAND%' LIMIT 1"
        ) or "property_type-10"
        
        # Apartment property type
        self.apt_pt_id = await self.conn.fetchval(
            "SELECT property_type_id FROM property_types WHERE code = 'APARTMENTS / FLATS' OR code ILIKE '%APARTMENT%' LIMIT 1"
        ) or "property_type-3"

        # Villa property type
        self.villa_pt_id = await self.conn.fetchval(
            "SELECT property_type_id FROM property_types WHERE code = 'VILLA' LIMIT 1"
        ) or "property_type-8"

        # Floor (دور) property type
        self.floor_pt_id = await self.conn.fetchval(
            "SELECT property_type_id FROM property_types WHERE code = 'FLOOR' LIMIT 1"
        ) or "property_type-64"

        # Create a test project and building with 5 floors
        self.test_proj_id = await self.conn.fetchval("""
            INSERT INTO projects (organization_id, name_ar, name_en, status, city_id)
            VALUES ($1, 'مشروع الاختبار الشامل', 'Comprehensive Test Project', 'ACTIVE', $2)
            RETURNING project_id
        """, self.org_id, self.city_id)

        self.test_bld_id = await self.conn.fetchval("""
            INSERT INTO buildings (project_id, building_code, name, floors_count)
            VALUES ($1, 'BLD-SPATIAL-TEST', 'برج الاختبار المكاني', 5)
            RETURNING building_id
        """, self.test_proj_id)

        # Create a test customer
        self.test_cust_id = await self.conn.fetchval("""
            INSERT INTO customers (organization_id, first_name, last_name, mobile, email, customer_type)
            VALUES ($1, 'عميل', 'المكاني', '0599998811', 'spatial_test@recrm.sa', 'INDIVIDUAL')
            RETURNING customer_id
        """, self.org_id)

        self.created_units = []
        self.created_leads = []

    async def asyncTearDown(self):
        try:
            if self.created_leads:
                await self.conn.execute("DELETE FROM activities WHERE lead_id = ANY($1::varchar[])", self.created_leads)
                await self.conn.execute("DELETE FROM tasks WHERE lead_id = ANY($1::varchar[])", self.created_leads)
                await self.conn.execute("DELETE FROM lead_units WHERE lead_id = ANY($1::varchar[])", self.created_leads)
                await self.conn.execute("DELETE FROM opportunity_units WHERE opportunity_id IN (SELECT opportunity_id FROM opportunities WHERE lead_id = ANY($1::varchar[]))", self.created_leads)
                await self.conn.execute("DELETE FROM tasks WHERE opportunity_id IN (SELECT opportunity_id FROM opportunities WHERE lead_id = ANY($1::varchar[]))", self.created_leads)
                await self.conn.execute("DELETE FROM opportunities WHERE lead_id = ANY($1::varchar[])", self.created_leads)
                await self.conn.execute("DELETE FROM leads WHERE lead_id = ANY($1::varchar[])", self.created_leads)
            if self.created_units:
                await self.conn.execute(
                    "DELETE FROM units WHERE unit_id = ANY($1::varchar[])",
                    self.created_units
                )
            if self.test_bld_id:
                await self.conn.execute("DELETE FROM buildings WHERE building_id = $1", self.test_bld_id)
            if self.test_proj_id:
                await self.conn.execute("DELETE FROM projects WHERE project_id = $1", self.test_proj_id)
            if self.test_cust_id:
                await self.conn.execute("DELETE FROM customers WHERE customer_id = $1", self.test_cust_id)
        finally:
            await self.conn.close()

    def test_01_unit_land_rule_no_floors_or_building(self):
        """Rule 1: Land has no floors, bedrooms, bathrooms, and cannot be linked to a building."""
        with TestClient(app) as client:
            payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.land_pt_id,
                "unit_number": "PLOT-TEST-01",
                "area_sqm": 600,
                "floor_no": 1,
                "total_floors": 1
            }
            res = client.post("/api/v1/units", json=payload)
            self.assertEqual(res.status_code, 400, "Land linked to a building must fail with 400")
            self.assertIn("أرض", res.text)

            # Valid Land directly under Project
            valid_payload = {
                "project_id": self.test_proj_id,
                "property_type_id": self.land_pt_id,
                "unit_number": "PLOT-TEST-VALID-01",
                "area_sqm": 750,
                "floor_no": 3, # Should be nullified
                "bedrooms": 4   # Should be nullified
            }
            res_valid = client.post("/api/v1/units", json=valid_payload)
            self.assertEqual(res_valid.status_code, 201, f"Valid Land should succeed: {res_valid.text}")
            u_data = res_valid.json()["data"]
            self.created_units.append(u_data["unit_id"])
            self.assertIsNone(u_data["floor_no"])
            self.assertIsNone(u_data["total_floors"])
            self.assertIsNone(u_data["bedrooms"])

    def test_02_unit_apartment_floor_exceeds_building_floors(self):
        """Rule 2: Apartment floor in building cannot exceed building's total floors."""
        with TestClient(app) as client:
            # Building has 5 floors. Floor 6 must fail.
            payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.apt_pt_id,
                "unit_number": "APT-EXCEED-01",
                "area_sqm": 120,
                "floor_no": 6,
                "bedrooms": 2,
                "bathrooms": 2
            }
            res = client.post("/api/v1/units", json=payload)
            self.assertEqual(res.status_code, 400)
            self.assertIn("يتجاوز", res.text)

            # Floor 4 must succeed
            valid_payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.apt_pt_id,
                "unit_number": "APT-VALID-04",
                "area_sqm": 120,
                "floor_no": 4,
                "bedrooms": 2,
                "bathrooms": 2
            }
            res_valid = client.post("/api/v1/units", json=valid_payload)
            self.assertEqual(res_valid.status_code, 201)
            self.created_units.append(res_valid.json()["data"]["unit_id"])

    def test_03_unit_villa_in_building_span_validation(self):
        """Rule 3: Villa in building starting floor + total_floors span validation."""
        with TestClient(app) as client:
            # Building has 5 floors. Villa starts at floor 4 with 3 floors span (4, 5, 6) -> exceeds 5
            payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.villa_pt_id,
                "unit_number": "VILLA-ROOF-EXCEED",
                "area_sqm": 350,
                "floor_no": 4,
                "total_floors": 3,
                "bedrooms": 5,
                "bathrooms": 4
            }
            res = client.post("/api/v1/units", json=payload)
            self.assertEqual(res.status_code, 400)
            self.assertIn("تتجاوز", res.text)

            # Villa starts at floor 4 with 2 floors (4, 5) -> span_end = 5 <= 5 -> Succeeds!
            valid_payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.villa_pt_id,
                "unit_number": "VILLA-ROOF-VALID",
                "area_sqm": 350,
                "floor_no": 4,
                "total_floors": 2,
                "bedrooms": 5,
                "bathrooms": 4
            }
            res_valid = client.post("/api/v1/units", json=valid_payload)
            self.assertEqual(res_valid.status_code, 201)
            u_data = res_valid.json()["data"]
            self.created_units.append(u_data["unit_id"])
            self.assertEqual(u_data["floor_no"], 4)
            self.assertEqual(u_data["total_floors"], 2)

    def test_04_exclusive_floor_rule_cannot_share_with_apartment(self):
        """Rule 4: 'دور' occupies the whole floor and cannot share with an apartment."""
        with TestClient(app) as client:
            # Step A: Create an apartment on Floor 2
            apt_payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.apt_pt_id,
                "unit_number": "APT-FLOOR2-A",
                "area_sqm": 140,
                "floor_no": 2,
                "bedrooms": 3,
                "bathrooms": 2
            }
            res_apt = client.post("/api/v1/units", json=apt_payload)
            self.assertEqual(res_apt.status_code, 201)
            self.created_units.append(res_apt.json()["data"]["unit_id"])

            # Step B: Attempt to add a 'دور' (Floor) on Floor 2 -> Must fail with 400
            floor_payload = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.floor_pt_id,
                "unit_number": "FLOOR-UNIT-02",
                "area_sqm": 300,
                "floor_no": 2,
                "bedrooms": 4,
                "bathrooms": 3
            }
            res_floor = client.post("/api/v1/units", json=floor_payload)
            self.assertEqual(res_floor.status_code, 400)
            self.assertIn("دور", res_floor.text)

            # Step C: Create a 'دور' on vacant Floor 1 -> Succeeds!
            floor_payload_f1 = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.floor_pt_id,
                "unit_number": "FLOOR-UNIT-01",
                "area_sqm": 300,
                "floor_no": 1,
                "bedrooms": 4,
                "bathrooms": 3
            }
            res_floor_f1 = client.post("/api/v1/units", json=floor_payload_f1)
            self.assertEqual(res_floor_f1.status_code, 201)
            self.created_units.append(res_floor_f1.json()["data"]["unit_id"])

            # Step D: Attempt to add an apartment on Floor 1 where 'دور' exists -> Must fail with 400!
            apt_on_floor1 = {
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "property_type_id": self.apt_pt_id,
                "unit_number": "APT-ON-FLOOR1",
                "area_sqm": 100,
                "floor_no": 1,
                "bedrooms": 2,
                "bathrooms": 1
            }
            res_apt_fail = client.post("/api/v1/units", json=apt_on_floor1)
            self.assertEqual(res_apt_fail.status_code, 400)
            self.assertIn("دور", res_apt_fail.text)

    def test_05_lead_creation_and_updating_with_unit_specifications(self):
        """Verify leads support unit specs, Land floor restrictions, and villa spans."""
        with TestClient(app) as client:
            # 1. Lead for Land: floors/bedrooms/bathrooms/building nullified
            land_lead_payload = {
                "customer_id": self.test_cust_id,
                "inquiry_type": "BUY",
                "priority": "HIGH",
                "preferred_city_id": self.city_id,
                "preferred_property_type_id": self.land_pt_id,
                "area_min_sqm": 500,
                "budget_min": 1000000,
                "budget_max": 1500000,
                "floor_no": 2,          # Should be nullified
                "total_floors": 2,      # Should be nullified
                "bedrooms_min": 4,      # Should be nullified
                "building_id": self.test_bld_id # Should be nullified
            }
            res_land_lead = client.post("/api/v1/leads", json=land_lead_payload)
            self.assertEqual(res_land_lead.status_code, 201)
            lead_data = res_land_lead.json()["data"]
            self.created_leads.append(lead_data["lead_id"])
            self.assertIsNone(lead_data["floor_no"])
            self.assertIsNone(lead_data["total_floors"])
            self.assertIsNone(lead_data["bedrooms_min"])
            self.assertIsNone(lead_data["building_id"])

            # 2. Lead for Villa in building exceeding building floors:
            villa_lead_fail = {
                "customer_id": self.test_cust_id,
                "inquiry_type": "BUY",
                "preferred_property_type_id": self.villa_pt_id,
                "building_id": self.test_bld_id,
                "floor_no": 4,
                "total_floors": 3 # 4 + 3 - 1 = 6 > 5 floors in test building
            }
            res_v_fail = client.post("/api/v1/leads", json=villa_lead_fail)
            self.assertEqual(res_v_fail.status_code, 400)
            self.assertIn("تتجاوز", res_v_fail.text)

            # 3. Lead for Apartment with all unit specifications:
            apt_lead_payload = {
                "customer_id": self.test_cust_id,
                "inquiry_type": "RENT",
                "priority": "HIGH",
                "preferred_city_id": self.city_id,
                "preferred_property_type_id": self.apt_pt_id,
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "floor_no": 3,
                "total_floors": 5,
                "bedrooms_min": 3,
                "bathrooms_min": 2,
                "parking_spaces": 1,
                "orientation": "NORTH",
                "budget_min": 60000,
                "budget_max": 80000,
                "area_min_sqm": 150
            }
            res_apt_lead = client.post("/api/v1/leads", json=apt_lead_payload)
            self.assertEqual(res_apt_lead.status_code, 201)
            apt_lead = res_apt_lead.json()["data"]
            self.created_leads.append(apt_lead["lead_id"])
            self.assertEqual(apt_lead["project_id"], self.test_proj_id)
            self.assertEqual(apt_lead["building_id"], self.test_bld_id)
            self.assertEqual(apt_lead["floor_no"], 3)
            self.assertEqual(apt_lead["bathrooms_min"], 2)
            self.assertEqual(apt_lead["parking_spaces"], 1)
            self.assertEqual(apt_lead["orientation"], "NORTH")

            # 4. Update Lead with new unit specifications
            update_payload = {
                "floor_no": 4,
                "bathrooms_min": 3,
                "orientation": "SOUTH_EAST",
                "parking_spaces": 2
            }
            res_update = client.patch(f"/api/v1/leads/{apt_lead['lead_id']}", json=update_payload)
            self.assertEqual(res_update.status_code, 200)
            updated_lead = res_update.json()["data"]
            self.assertEqual(updated_lead["floor_no"], 4)
            self.assertEqual(updated_lead["bathrooms_min"], 3)
            self.assertEqual(updated_lead["orientation"], "SOUTH_EAST")
            self.assertEqual(updated_lead["parking_spaces"], 2)

            # 5. Qualify Lead forwarding all unit specifications
            qual_payload = {
                "budget_min": 65000,
                "budget_max": 85000,
                "preferred_city_id": self.city_id,
                "preferred_property_type_id": self.apt_pt_id,
                "project_id": self.test_proj_id,
                "building_id": self.test_bld_id,
                "floor_no": 4,
                "total_floors": 5,
                "bathrooms_min": 3,
                "parking_spaces": 2,
                "orientation": "SOUTH_EAST",
                "notes": "تم استكمال كافة رغبات ومواصفات العميل العقارية بنجاح"
            }
            res_qual = client.post(f"/api/v1/leads/{apt_lead['lead_id']}/qualify", json=qual_payload)
            self.assertEqual(res_qual.status_code, 200)
            qualified_lead = res_qual.json()["data"]
            self.assertEqual(qualified_lead["status"], "QUALIFIED")
            self.assertEqual(qualified_lead["floor_no"], 4)
            self.assertEqual(qualified_lead["bathrooms_min"], 3)
            self.assertEqual(qualified_lead["parking_spaces"], 2)
            self.assertEqual(qualified_lead["orientation"], "SOUTH_EAST")
