import io
import unittest
import asyncpg
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings


class TestUnitHistoryMediaAndListings(unittest.IsolatedAsyncioTestCase):
    async def test_unit_status_history_search_media_and_standalone_listing(self):
        """
        TASK-06 & TASK-07:
        1. Create project & standalone land/villa unit (no building).
        2. POST /units/{id}/status records unit_status_history with actor & reason.
        3. PUT /units/{id} changing status also records unit_status_history.
        4. GET /units/{id}/status-history returns chronological transitions.
        5. GET /units/search filters by q, min_area, and status.
        6. POST /units/{id}/media uploads binary PNG, enforces SHA-256 duplicate 409 check,
           surfaces media on /listings (with standalone project/city join), and deletes cleanly.
        """
        prj_id = None
        unit_id = None
        listing_id = None
        media_id = None

        try:
            with TestClient(app) as client:
                headers = {"X-User-ID": "user-51"}

                # 1. Create Project in Riyadh (city-1) & Standalone Unit
                p_res = client.post("/api/v1/projects", json={
                    "name_ar": "مشروع فلل النرجس المستقلة",
                    "name_en": "Narjis Standalone Villas",
                    "city_id": "city-1",
                    "status": "ACTIVE"
                }, headers=headers)
                self.assertEqual(p_res.status_code, 201, p_res.text)
                prj_id = p_res.json()["data"]["project_id"]

                u_res = client.post("/api/v1/units", json={
                    "project_id": prj_id,
                    "building_id": None,
                    "unit_number": "VILLA-HIST-01",
                    "area_sqm": 420.0,
                    "bedrooms": 5,
                    "asking_price": 2400000.0,
                    "listing_purpose": "SALE",
                    "status": "AVAILABLE"
                }, headers=headers)
                self.assertEqual(u_res.status_code, 201, u_res.text)
                unit_id = u_res.json()["data"]["unit_id"]

                # 2. POST /units/{id}/status
                st_res = client.post(f"/api/v1/units/{unit_id}/status", json={
                    "status": "MAINTENANCE",
                    "reason": "Pre-sale paint touchup"
                }, headers=headers)
                self.assertEqual(st_res.status_code, 200, st_res.text)
                self.assertEqual(st_res.json()["data"]["status"], "MAINTENANCE")

                # 3. PATCH /units/{id} back to AVAILABLE
                upd_res = client.patch(f"/api/v1/units/{unit_id}", json={"status": "AVAILABLE"}, headers=headers)
                self.assertEqual(upd_res.status_code, 200, upd_res.text)
                self.assertEqual(upd_res.json()["data"]["status"], "AVAILABLE")

                # 4. GET /units/{id}/status-history
                hist_res = client.get(f"/api/v1/units/{unit_id}/status-history")
                self.assertEqual(hist_res.status_code, 200)
                hist_rows = hist_res.json()["data"]
                self.assertEqual(len(hist_rows), 2)
                self.assertEqual(hist_rows[0]["new_status"], "AVAILABLE")
                self.assertEqual(hist_rows[1]["new_status"], "MAINTENANCE")
                self.assertEqual(hist_rows[1]["changed_by_user_id"], "user-51")

                # 5. GET /units/search
                srch_res = client.get(f"/api/v1/units/search?q=VILLA-HIST-01&min_area=400&status=AVAILABLE")
                self.assertEqual(srch_res.status_code, 200)
                self.assertTrue(any(x["unit_id"] == unit_id for x in srch_res.json()["data"]))

                # 6. Binary Media Upload + Duplicate Check
                fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR-recrm-test-media-bytes"
                m_res = client.post(
                    f"/api/v1/units/{unit_id}/media",
                    files={"file": ("facade.png", io.BytesIO(fake_png), "image/png")},
                    data={"media_type": "PHOTO"},
                    headers=headers,
                )
                self.assertEqual(m_res.status_code, 201, m_res.text)
                media_id = m_res.json()["data"]["media_id"]
                self.assertTrue(m_res.json()["data"]["storage_uri"].startswith(f"/ui/media/units/{unit_id}/"))

                dup_res = client.post(
                    f"/api/v1/units/{unit_id}/media",
                    files={"file": ("facade_copy.png", io.BytesIO(fake_png), "image/png")},
                    headers=headers,
                )
                self.assertEqual(dup_res.status_code, 409)

                # 7. Create Listing on standalone unit & verify project_name_en + media + expire
                l_res = client.post(f"/api/v1/units/{unit_id}/listings", json={
                    "unit_id": unit_id,
                    "listing_source": "WEBSITE",
                    "title_ar": "فيلا النرجس الفاخرة",
                    "title_en": "Luxury Narjis Villa"
                }, headers=headers)
                self.assertEqual(l_res.status_code, 201, l_res.text)
                l_data = l_res.json()["data"]
                listing_id = l_data["listing_id"]
                self.assertEqual(l_data["project_name_en"], "Narjis Standalone Villas")
                self.assertEqual(len(l_data["media"]), 1)

                exp_res = client.post(f"/api/v1/listings/{listing_id}/expire", headers=headers)
                self.assertEqual(exp_res.status_code, 200)
                self.assertEqual(exp_res.json()["data"]["status"], "EXPIRED")

                # 8. Delete media via API
                del_m = client.delete(f"/api/v1/units/{unit_id}/media/{media_id}", headers=headers)
                self.assertEqual(del_m.status_code, 200)
                media_id = None
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                if listing_id:
                    await conn.execute("DELETE FROM listings WHERE listing_id = $1", listing_id)
                if media_id:
                    await conn.execute("DELETE FROM property_media WHERE media_id = $1", media_id)
                if unit_id:
                    await conn.execute("DELETE FROM property_media WHERE unit_id = $1", unit_id)
                    await conn.execute("DELETE FROM unit_status_history WHERE unit_id = $1", unit_id)
                    await conn.execute("DELETE FROM units WHERE unit_id = $1", unit_id)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_id = $1", unit_id)
                if prj_id:
                    await conn.execute("DELETE FROM projects WHERE project_id = $1", prj_id)
            finally:
                await conn.close()
