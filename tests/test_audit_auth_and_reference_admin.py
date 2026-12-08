import unittest
import asyncpg
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.routers.auth import generate_totp_code


class TestAuditAuthAndReferenceAdmin(unittest.IsolatedAsyncioTestCase):
    async def test_auth_login_mfa_switch_logout_and_login_events(self):
        """
        TASK-04: Verify /auth/login (including MFA verification), Bearer token auth on /me,
        /auth/switch-user, /auth/logout, and persistence in login_events + audit_logs.
        """
        created_events = []
        try:
            with TestClient(app) as client:
                # 1. Failed login on unknown user records FAILED_LOGIN
                bad_res = client.post("/api/v1/auth/login", json={"user_id": "non-existent-user-999"})
                self.assertEqual(bad_res.status_code, 401)
                self.assertEqual(bad_res.json()["error"]["code"], "UNAUTHORIZED")

                # 2. MFA required with wrong code -> 401 MFA_FAILED
                bad_mfa = client.post("/api/v1/auth/login", json={
                    "user_id": "user-51",
                    "require_mfa": True,
                    "mfa_code": "000000"
                })
                self.assertEqual(bad_mfa.status_code, 401)

                # 3. Valid MFA login -> 200 + signed Bearer token
                valid_totp = generate_totp_code("user-51")
                login_res = client.post("/api/v1/auth/login", json={
                    "user_id": "user-51",
                    "require_mfa": True,
                    "mfa_code": valid_totp
                })
                self.assertEqual(login_res.status_code, 200, login_res.text)
                login_data = login_res.json()["data"]
                token = login_data["token"]
                created_events.append(login_data["login_event_id"])
                self.assertEqual(login_data["user"]["user_id"], "user-51")

                # 4. Call /api/v1/me using ONLY Authorization: Bearer <token> (no X-User-ID)
                client.cookies.clear()
                me_res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
                self.assertEqual(me_res.status_code, 200)
                self.assertEqual(me_res.json()["data"]["user_id"], "user-51")

                # 5. Switch user & Logout
                sw_res = client.post("/api/v1/auth/switch-user", json={"user_id": "user-19"})
                self.assertEqual(sw_res.status_code, 200)
                created_events.append(sw_res.json()["data"]["login_event_id"])

                out_res = client.post("/api/v1/auth/logout", headers={"X-User-ID": "user-19"})
                self.assertEqual(out_res.status_code, 200)
                created_events.append(out_res.json()["data"]["login_event_id"])

                # 6. Verify login_events endpoint lists them
                le_res = client.get("/api/v1/admin/login-events?user_id=user-51")
                self.assertEqual(le_res.status_code, 200)
                le_ids = [e["login_event_id"] for e in le_res.json()["data"]]
                self.assertIn(login_data["login_event_id"], le_ids)
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                await conn.execute(
                    "DELETE FROM login_events WHERE login_event_id = ANY($1::varchar[]) OR (user_id IS NULL AND event_type = 'FAILED_LOGIN')",
                    created_events
                )
                await conn.execute("DELETE FROM login_events WHERE user_id = 'user-51' AND event_type = 'MFA_FAILED'")
                await conn.execute("DELETE FROM audit_logs WHERE entity_type = 'SESSION'")
            finally:
                await conn.close()

    async def test_audit_logs_and_granular_rbac_and_reference_catalogs(self):
        """
        TASK-03 & TASK-05: Verify AuditService actor tracking, /permissions, /users/{id}/roles/{roleId},
        /roles/{id}/permissions/{permId}, /organizations, and /admin/reference/{catalog} CRUD.
        """
        created_perm_id = None
        created_role_id = None
        created_ls_id = None
        try:
            with TestClient(app) as client:
                headers = {"X-User-ID": "user-51"}

                # 1. Organizations alias routes (API.md §3)
                orgs_res = client.get("/api/v1/organizations")
                self.assertEqual(orgs_res.status_code, 200)
                org_id = orgs_res.json()["data"][0]["organization_id"]
                org_one = client.get(f"/api/v1/organizations/{org_id}")
                self.assertEqual(org_one.status_code, 200)

                # 2. Create & Patch Permission via API.md top-level alias
                p_res = client.post("/api/v1/permissions", json={
                    "code": "CUSTOM_PORTAL_SYNC",
                    "name": "Sync External Portals"
                }, headers=headers)
                self.assertEqual(p_res.status_code, 201, p_res.text)
                created_perm_id = p_res.json()["data"]["permission_id"]

                up_res = client.patch(f"/api/v1/permissions/{created_perm_id}", json={
                    "name": "Sync External Real Estate Portals"
                }, headers=headers)
                self.assertEqual(up_res.status_code, 200)
                self.assertEqual(up_res.json()["data"]["name"], "Sync External Real Estate Portals")

                # 3. Create Role, Grant/Revoke Permission, Assign/Remove User Role
                r_res = client.post("/api/v1/admin/roles", json={
                    "role_code": "PORTAL_COORDINATOR_TEST",
                    "name": "Portal Coordinator Test"
                }, headers=headers)
                self.assertEqual(r_res.status_code, 201, r_res.text)
                created_role_id = r_res.json()["data"]["role_id"]

                gr_res = client.post(f"/api/v1/roles/{created_role_id}/permissions/{created_perm_id}", headers=headers)
                self.assertEqual(gr_res.status_code, 201)

                ur_res = client.post(f"/api/v1/users/user-19/roles/{created_role_id}", headers=headers)
                self.assertEqual(ur_res.status_code, 201)

                del_ur = client.delete(f"/api/v1/users/user-19/roles/{created_role_id}", headers=headers)
                self.assertEqual(del_ur.status_code, 200)

                del_rp = client.delete(f"/api/v1/roles/{created_role_id}/permissions/{created_perm_id}", headers=headers)
                self.assertEqual(del_rp.status_code, 200)

                # 4. Reference Catalog Admin CRUD (lead-sources)
                ref_create = client.post("/api/v1/admin/reference/lead-sources", json={
                    "code": "EXPO_RIYADH_TEST",
                    "name": "معرض الرياض العقاري التجريبي",
                    "channel": "EVENT"
                }, headers=headers)
                self.assertEqual(ref_create.status_code, 201, ref_create.text)
                created_ls_id = ref_create.json()["data"]["lead_source_id"]

                ref_patch = client.patch(f"/api/v1/admin/reference/lead-sources/{created_ls_id}", json={
                    "channel": "EXHIBITION"
                }, headers=headers)
                self.assertEqual(ref_patch.status_code, 200)
                self.assertEqual(ref_patch.json()["data"]["channel"], "EXHIBITION")

                # 5. Verify Audit Logs captured user_id='user-51' and entity_id=created_ls_id
                aud_res = client.get(f"/api/v1/admin/audit-logs?entity_id={created_ls_id}&user_id=user-51", headers=headers)
                self.assertEqual(aud_res.status_code, 200)
                aud_items = aud_res.json()["data"]
                self.assertGreaterEqual(len(aud_items), 2)
                self.assertEqual(aud_items[0]["user_id"], "user-51")
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                if created_ls_id:
                    await conn.execute("DELETE FROM lead_sources WHERE lead_source_id = $1", created_ls_id)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_id = $1", created_ls_id)
                if created_role_id:
                    await conn.execute("DELETE FROM user_roles WHERE role_id = $1", created_role_id)
                    await conn.execute("DELETE FROM role_permissions WHERE role_id = $1", created_role_id)
                    await conn.execute("DELETE FROM roles WHERE role_id = $1", created_role_id)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_id LIKE $1", f"%{created_role_id}%")
                if created_perm_id:
                    await conn.execute("DELETE FROM role_permissions WHERE permission_id = $1", created_perm_id)
                    await conn.execute("DELETE FROM permissions WHERE permission_id = $1", created_perm_id)
                    await conn.execute("DELETE FROM audit_logs WHERE entity_id = $1", created_perm_id)
            finally:
                await conn.close()
