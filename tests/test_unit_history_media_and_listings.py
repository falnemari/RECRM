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


def test_hierarchical_project_and_building_media_inheritance():
    """
    Verify:
      1. Uploading media on a Project inherits to child Buildings and child Units (+ Listings).
      2. Uploading media on a Building inherits to child Units (+ Listings).
      3. Unit media gallery shows direct unit media first, then building, then project, with is_inherited flags.
      4. Inherited media cannot be deleted via child unit's /media endpoint (404), only via parent asset.
      5. UI JS defines RECRM.showToast, openAssetMediaModal, and renders image thumbnails for FLOORPLAN images.
    """
    import time
    from pathlib import Path

    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        apt_pt = next((p["property_type_id"] for p in ptypes if "OFFICE" in (p.get("code") or "").upper()), ptypes[-1]["property_type_id"])

        prj_res = client.post(
            "/api/v1/projects",
            json={"name_ar": f"مشروع الصور {ts}", "name_en": f"Media Prj {ts}", "city_id": city_id},
            headers=headers,
        )
        assert prj_res.status_code == 201, prj_res.text
        prj_id = prj_res.json()["data"]["project_id"]

        bld_res = client.post(
            "/api/v1/buildings",
            json={"project_id": prj_id, "building_code": f"MB-{ts}", "name": f"مبنى الصور {ts}", "floors_count": 2},
            headers=headers,
        )
        assert bld_res.status_code == 201, bld_res.text
        bld_id = bld_res.json()["data"]["building_id"]

        u_res = client.post(
            "/api/v1/units",
            json={"building_id": bld_id, "unit_number": f"MU-{ts}", "property_type_id": apt_pt, "floor_no": 1, "area_sqm": 90.0},
            headers=headers,
        )
        assert u_res.status_code == 201, u_res.text
        unit_id = u_res.json()["data"]["unit_id"]

        p_media_id = b_media_id = u_media_id = listing_id = None
        try:
            # Upload Project master photo
            p_png = f"\x89PNG\r\n\x1a\nPRJ-{ts}".encode("latin-1")
            r_pm = client.post(
                f"/api/v1/projects/{prj_id}/media",
                files={"file": ("prj_master.png", io.BytesIO(p_png), "image/png")},
                data={"media_type": "PHOTO"},
                headers=headers,
            )
            assert r_pm.status_code == 201, r_pm.text
            p_media_id = r_pm.json()["data"]["media_id"]
            assert r_pm.json()["data"]["storage_uri"].startswith(f"/ui/media/projects/{prj_id}/")

            # Upload Building facade floorplan
            b_jpg = f"\xff\xd8\xff\xe0BLD-{ts}".encode("latin-1")
            r_bm = client.post(
                f"/api/v1/buildings/{bld_id}/media",
                files={"file": ("bld_plan.jpg", io.BytesIO(b_jpg), "image/jpeg")},
                data={"media_type": "FLOORPLAN"},
                headers=headers,
            )
            assert r_bm.status_code == 201, r_bm.text
            b_media_id = r_bm.json()["data"]["media_id"]
            assert r_bm.json()["data"]["storage_uri"].startswith(f"/ui/media/buildings/{bld_id}/")

            # Building gallery must contain its own + inherited Project photo
            bm_list = client.get(f"/api/v1/buildings/{bld_id}/media", headers=headers).json()["data"]
            assert [m["media_id"] for m in bm_list] == [b_media_id, p_media_id]
            assert bm_list[0]["is_inherited"] is False
            assert bm_list[1]["is_inherited"] is True

            # Upload direct Unit photo
            u_png = f"\x89PNG\r\n\x1a\nUNIT-{ts}".encode("latin-1")
            r_um = client.post(
                f"/api/v1/units/{unit_id}/media",
                files={"file": ("unit_inside.png", io.BytesIO(u_png), "image/png")},
                data={"media_type": "PHOTO"},
                headers=headers,
            )
            assert r_um.status_code == 201, r_um.text
            u_media_id = r_um.json()["data"]["media_id"]

            # Unit gallery must inherit Building + Project media cleanly in order UNIT -> BUILDING -> PROJECT
            um_list = client.get(f"/api/v1/units/{unit_id}/media", headers=headers).json()["data"]
            assert [m["media_id"] for m in um_list] == [u_media_id, b_media_id, p_media_id]
            assert um_list[0]["is_inherited"] is False
            assert um_list[1]["is_inherited"] is True
            assert um_list[2]["is_inherited"] is True

            # Deleting parent Building media via Unit endpoint must be rejected (404)
            bad_del = client.delete(f"/api/v1/units/{unit_id}/media/{b_media_id}", headers=headers)
            assert bad_del.status_code == 404

            # Listing on unit automatically surfaces all 3 inherited + direct media items
            l_res = client.post(
                f"/api/v1/units/{unit_id}/listings",
                json={"unit_id": unit_id, "listing_source": "WEBSITE", "title_ar": "مكتب مع صور موروثة"},
                headers=headers,
            )
            assert l_res.status_code == 201, l_res.text
            listing_id = l_res.json()["data"]["listing_id"]
            assert len(l_res.json()["data"]["media"]) == 3
        finally:
            if u_media_id:
                client.delete(f"/api/v1/units/{unit_id}/media/{u_media_id}", headers=headers)
            if b_media_id:
                client.delete(f"/api/v1/buildings/{bld_id}/media/{b_media_id}", headers=headers)
            if p_media_id:
                client.delete(f"/api/v1/projects/{prj_id}/media/{p_media_id}", headers=headers)

        common_js = Path("/home/nemro/RECRM/src/ui/common.js").read_text(encoding="utf-8")
        assert "showToast," in common_js
        prop_html = Path("/home/nemro/RECRM/src/ui/properties.html").read_text(encoding="utf-8")
        assert "openAssetMediaModal('BUILDING'" in prop_html
        assert "openAssetMediaModal('PROJECT'" in prop_html
        assert "isImageExt" in prop_html


def test_multi_unit_building_project_listings_and_media_aggregation():
    """
    Verify:
      1. Creating a MULTI_UNIT listing across 3 units links all units in listing_units,
         aggregates area & rent totals, binds campaign_id, and surfaces deduplicated
         Unit + inherited Building + inherited Project media with source labels.
      2. PATCHing a UNIT draft listing to MULTI_UNIT + campaign_id updates units & campaign cleanly.
      3. Creating BUILDING and PROJECT listings succeeds (unit_id NULL) and surfaces building/project media.
      4. GET /api/v1/units/{u2}/listings includes MULTI_UNIT listings, and include_parent=true includes BUILDING/PROJECT.
      5. FAL/Wathq verification uses the real building deed_number and handles non-unit listings cleanly.
    """
    import time
    from pathlib import Path

    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        pt_id = next((p["property_type_id"] for p in ptypes if "OFFICE" in (p.get("code") or "").upper()), ptypes[-1]["property_type_id"])

        camp_res = client.post(
            "/api/v1/campaigns",
            json={"name": f"حملة إعلانات متعددة {ts}", "channel": "AQAR", "budget": 4000, "status": "ACTIVE"},
            headers=headers,
        )
        assert camp_res.status_code == 201, camp_res.text
        camp_id = camp_res.json()["data"]["campaign_id"]

        prj_res = client.post(
            "/api/v1/projects",
            json={"name_ar": f"مشروع إعلانات {ts}", "name_en": f"Listings Prj {ts}", "city_id": city_id},
            headers=headers,
        )
        assert prj_res.status_code == 201, prj_res.text
        prj_id = prj_res.json()["data"]["project_id"]

        bld_res = client.post(
            "/api/v1/buildings",
            json={
                "project_id": prj_id,
                "building_code": f"LB-{ts}",
                "name": f"برج الإعلانات {ts}",
                "floors_count": 2,
                "title_deed_number": f"DEED-{ts}",
            },
            headers=headers,
        )
        assert bld_res.status_code == 201, bld_res.text
        bld_id = bld_res.json()["data"]["building_id"]

        unit_ids = []
        for idx in range(1, 4):
            u_res = client.post(
                "/api/v1/units",
                json={
                    "building_id": bld_id,
                    "unit_number": f"CLN-{ts}-{idx}",
                    "property_type_id": pt_id,
                    "floor_no": 0,
                    "area_sqm": 100.0,
                    "rent_price": 55500.0,
                    "listing_purpose": "RENT",
                    "status": "AVAILABLE",
                },
                headers=headers,
            )
            assert u_res.status_code == 201, u_res.text
            unit_ids.append(u_res.json()["data"]["unit_id"])

        p_media_id = b_media_id = u_media_id = None
        l_multi_id = l_bld_id = l_prj_id = None
        try:
            r_pm = client.post(
                f"/api/v1/projects/{prj_id}/media",
                files={"file": ("prj.png", io.BytesIO(f"\x89PNG\r\n\x1a\nLP-{ts}".encode("latin-1")), "image/png")},
                data={"media_type": "PHOTO"},
                headers=headers,
            )
            assert r_pm.status_code == 201
            p_media_id = r_pm.json()["data"]["media_id"]

            r_bm = client.post(
                f"/api/v1/buildings/{bld_id}/media",
                files={"file": ("bld.jpg", io.BytesIO(f"\xff\xd8\xff\xe0LB-{ts}".encode("latin-1")), "image/jpeg")},
                data={"media_type": "FLOORPLAN"},
                headers=headers,
            )
            assert r_bm.status_code == 201
            b_media_id = r_bm.json()["data"]["media_id"]

            r_um = client.post(
                f"/api/v1/units/{unit_ids[0]}/media",
                files={"file": ("u1.png", io.BytesIO(f"\x89PNG\r\n\x1a\nLU-{ts}".encode("latin-1")), "image/png")},
                data={"media_type": "PHOTO"},
                headers=headers,
            )
            assert r_um.status_code == 201
            u_media_id = r_um.json()["data"]["media_id"]

            # 1. Create single-unit draft listing, then PATCH to MULTI_UNIT + campaign_id
            l_draft = client.post(
                "/api/v1/listings",
                json={
                    "target_scope": "UNIT",
                    "unit_id": unit_ids[0],
                    "listing_source": "PORTAL_A",
                    "title_ar": "مسودة عيادة",
                    "title_en": "Draft Clinic",
                    "status": "PAUSED",
                },
                headers=headers,
            )
            assert l_draft.status_code == 201, l_draft.text
            l_multi_id = l_draft.json()["data"]["listing_id"]
            assert l_draft.json()["data"]["target_scope"] == "UNIT"

            l_patch = client.patch(
                f"/api/v1/listings/{l_multi_id}",
                json={
                    "target_scope": "MULTI_UNIT",
                    "unit_ids": unit_ids,
                    "campaign_id": camp_id,
                    "title_ar": "باقة 3 عيادات بالدور الأرضي",
                },
                headers=headers,
            )
            assert l_patch.status_code == 200, l_patch.text
            m_data = l_patch.json()["data"]
            assert m_data["target_scope"] == "MULTI_UNIT"
            assert m_data["campaign_id"] == camp_id
            assert m_data["units_count"] == 3
            assert m_data["available_units_count"] == 3
            assert m_data["total_area_sqm"] == 300.0
            assert m_data["total_rent_price"] == 166500.0
            assert m_data["min_rent_price"] == 55500.0
            assert [m["media_id"] for m in m_data["media"]] == [u_media_id, b_media_id, p_media_id]
            assert m_data["media"][0]["is_inherited"] is False
            assert m_data["media"][1]["is_inherited"] is True
            assert m_data["media"][2]["is_inherited"] is True

            # Verify FAL uses building deed number
            fal_res = client.post(f"/api/v1/integrations/saudi/rega/listings/{l_multi_id}/verify", json={}, headers=headers)
            assert fal_res.status_code == 200, fal_res.text
            assert fal_res.json()["data"]["wathq_deed_number"] == f"DEED-{ts}"

            # Verify unit #2 listings includes the MULTI_UNIT listing
            u2_listings = client.get(f"/api/v1/units/{unit_ids[1]}/listings", headers=headers).json()["data"]
            assert any(x["listing_id"] == l_multi_id for x in u2_listings)

            # Verify campaign listings_count incremented
            camp_get = client.get(f"/api/v1/campaigns/{camp_id}", headers=headers).json()["data"]
            assert camp_get["listings_count"] >= 1

            # 2. Building-level listing
            rb = client.post(
                "/api/v1/listings",
                json={
                    "target_scope": "BUILDING",
                    "building_id": bld_id,
                    "campaign_id": camp_id,
                    "listing_source": "WEBSITE",
                    "title_ar": "مبنى كامل للإيجار",
                    "title_en": "Whole Building For Rent",
                },
                headers=headers,
            )
            assert rb.status_code == 201, rb.text
            b_data = rb.json()["data"]
            l_bld_id = b_data["listing_id"]
            assert b_data["target_scope"] == "BUILDING"
            assert b_data["unit_id"] is None
            assert b_data["units_count"] == 3
            assert [m["media_id"] for m in b_data["media"]] == [b_media_id, p_media_id]
            assert b_data["media"][0]["is_inherited"] is False
            assert b_data["media"][1]["is_inherited"] is True

            # 3. Project-level listing
            rp = client.post(
                "/api/v1/listings",
                json={
                    "target_scope": "PROJECT",
                    "project_id": prj_id,
                    "listing_source": "PORTAL_B",
                    "title_ar": "مشروع كامل",
                    "title_en": "Full Project",
                    "price_override": 48000.0,
                },
                headers=headers,
            )
            assert rp.status_code == 201, rp.text
            p_data = rp.json()["data"]
            l_prj_id = p_data["listing_id"]
            assert p_data["target_scope"] == "PROJECT"
            assert p_data["price_override"] == 48000.0
            assert [m["media_id"] for m in p_data["media"]] == [p_media_id]

            # Unit with include_parent=true surfaces MULTI_UNIT + BUILDING + PROJECT
            u2_all = client.get(f"/api/v1/units/{unit_ids[1]}/listings?include_parent=true", headers=headers).json()["data"]
            got_ids = {x["listing_id"] for x in u2_all}
            assert {l_multi_id, l_bld_id, l_prj_id}.issubset(got_ids)
        finally:
            if u_media_id:
                client.delete(f"/api/v1/units/{unit_ids[0]}/media/{u_media_id}", headers=headers)
            if b_media_id:
                client.delete(f"/api/v1/buildings/{bld_id}/media/{b_media_id}", headers=headers)
            if p_media_id:
                client.delete(f"/api/v1/projects/{prj_id}/media/{p_media_id}", headers=headers)

        listings_html = Path("/home/nemro/RECRM/src/ui/listings.html").read_text(encoding="utf-8")
        assert "resolveMediaUrl(" in listings_html
        assert "openEditListingModal(" in listings_html
        assert "MULTI_UNIT" in listings_html
        campaigns_html = Path("/home/nemro/RECRM/src/ui/campaigns.html").read_text(encoding="utf-8")
        assert "json.data.full_url || json.data.tracking_url" in campaigns_html


def test_lead_campaign_listing_attribution_and_auto_events():
    """
    Verify:
      1. Creating a Lead with listing_id auto-inherits campaign_id, project_id, building_id,
         syncs campaign_leads, and auto-emits CREATED, VIEWED_LISTING, CAMPAIGN_ATTRIBUTED into lead_events.
      2. Contacting and qualifying the lead auto-emits CONTACTED and STATUS_CHANGED (QUALIFIED)
         and updates campaign_leads.conversion_stage.
      3. PATCHing a lead to change campaign_id updates both leads and campaign_leads.
      4. UI leads.html includes smart Marketing Campaign & Listing attribution with auto-fill.
    """
    import time
    from pathlib import Path

    headers = {"X-User-ID": "user-51"}
    ts = int(time.time() * 1000)

    with TestClient(app) as client:
        cities = client.get("/api/v1/cities", headers=headers).json()["data"]
        city_id = cities[0]["city_id"]
        ptypes = client.get("/api/v1/property-types", headers=headers).json()["data"]
        pt_id = next((p["property_type_id"] for p in ptypes if "OFFICE" in (p.get("code") or "").upper()), ptypes[-1]["property_type_id"])

        camp1 = client.post(
            "/api/v1/campaigns",
            json={"name": f"حملة جذب مباشر {ts}", "channel": "WHATSAPP_CAMPAIGN", "budget": 3000, "status": "ACTIVE"},
            headers=headers,
        ).json()["data"]["campaign_id"]
        camp2 = client.post(
            "/api/v1/campaigns",
            json={"name": f"حملة بديلة {ts}", "channel": "AQAR", "budget": 5000, "status": "ACTIVE"},
            headers=headers,
        ).json()["data"]["campaign_id"]

        prj_id = client.post(
            "/api/v1/projects",
            json={"name_ar": f"مشروع طلبات {ts}", "name_en": f"Lead Prj {ts}", "city_id": city_id},
            headers=headers,
        ).json()["data"]["project_id"]
        bld_id = client.post(
            "/api/v1/buildings",
            json={"project_id": prj_id, "building_code": f"LB-{ts}", "name": f"مبنى طلبات {ts}", "floors_count": 3},
            headers=headers,
        ).json()["data"]["building_id"]
        unit_id = client.post(
            "/api/v1/units",
            json={
                "building_id": bld_id,
                "unit_number": f"LU-{ts}",
                "property_type_id": pt_id,
                "floor_no": 0,
                "area_sqm": 100.0,
                "rent_price": 55500.0,
                "listing_purpose": "RENT",
                "status": "AVAILABLE",
            },
            headers=headers,
        ).json()["data"]["unit_id"]

        listing_id = client.post(
            "/api/v1/listings",
            json={
                "target_scope": "UNIT",
                "unit_id": unit_id,
                "campaign_id": camp1,
                "listing_source": "PORTAL_A",
                "title_ar": "عيادة جذب تلقائي",
                "status": "PUBLISHED",
            },
            headers=headers,
        ).json()["data"]["listing_id"]

        # Create lead specifying ONLY listing_id (campaign_id, project_id, building_id should auto-inherit)
        lead_res = client.post(
            "/api/v1/leads",
            json={
                "first_name": "مجمع",
                "last_name": f"الشفا {ts}",
                "mobile": f"+96655{str(ts)[-7:]}",
                "inquiry_type": "RENT",
                "priority": "HIGH",
                "preferred_city_id": city_id,
                "preferred_property_type_id": pt_id,
                "listing_id": listing_id,
                "budget_max": 55500.0,
            },
            headers=headers,
        )
        assert lead_res.status_code == 201, lead_res.text
        lead_data = lead_res.json()["data"]
        lead_id = lead_data["lead_id"]
        assert lead_data["listing_id"] == listing_id
        assert lead_data["campaign_id"] == camp1
        assert lead_data["project_id"] == prj_id
        assert lead_data["building_id"] == bld_id

        # Attributed lead appears automatically in campaign_leads
        c1_leads = client.get(f"/api/v1/campaigns/{camp1}/leads", headers=headers).json()["data"]
        assert any(x["lead_id"] == lead_id for x in c1_leads)

        # Auto-emitted lead_events
        ev_types = [e["event_type"] for e in client.get(f"/api/v1/leads/{lead_id}/events", headers=headers).json()["data"]]
        assert {"CREATED", "VIEWED_LISTING", "CAMPAIGN_ATTRIBUTED"}.issubset(set(ev_types))

        # Contact -> Qualify -> Verify events
        c_res = client.post(f"/api/v1/leads/{lead_id}/contact", json={"outcome": "CONNECTED"}, headers=headers)
        assert c_res.status_code == 200, c_res.text
        q_res = client.post(f"/api/v1/leads/{lead_id}/qualify", json={}, headers=headers)
        assert q_res.status_code == 200, q_res.text

        ev_types_after = [e["event_type"] for e in client.get(f"/api/v1/leads/{lead_id}/events", headers=headers).json()["data"]]
        assert "CONTACTED" in ev_types_after
        assert "STATUS_CHANGED" in ev_types_after

        # PATCH campaign_id to camp2
        upd = client.patch(f"/api/v1/leads/{lead_id}", json={"campaign_id": camp2}, headers=headers)
        assert upd.status_code == 200, upd.text
        assert upd.json()["data"]["campaign_id"] == camp2
        c2_leads = client.get(f"/api/v1/campaigns/{camp2}/leads", headers=headers).json()["data"]
        assert any(x["lead_id"] == lead_id for x in c2_leads)

    leads_html = Path("/home/nemro/RECRM/src/ui/leads.html").read_text(encoding="utf-8")
    assert "onLeadSourceChange(" in leads_html
    assert "onLeadListingChange(" in leads_html
    assert 'id="lead-campaign"' in leads_html
    assert 'id="lead-listing"' in leads_html
