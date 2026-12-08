import unittest
import asyncpg
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.database import retry_on_deadlock


class TestHealthAndSecurity(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_check_returns_200(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertEqual(json_data["status"], "healthy")
        self.assertEqual(json_data["service"], "recrm-api")

    def test_security_headers_present(self):
        response = self.client.get("/health")
        headers = response.headers
        self.assertIn("x-request-id", headers)
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("x-frame-options"), "SAMEORIGIN")
        self.assertEqual(headers.get("referrer-policy"), "strict-origin-when-cross-origin")

    def test_root_redirects_to_docs(self):
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers.get("location"), "/docs")

    def test_standardized_error_envelope_and_request_id_propagation(self):
        custom_req_id = "req-audit-test-999"
        with TestClient(app) as client:
            res_ok = client.get("/api/v1/cities", headers={"X-Request-ID": custom_req_id})
            self.assertEqual(res_ok.status_code, 200)
            self.assertEqual(res_ok.headers.get("x-request-id"), custom_req_id)
            self.assertEqual(res_ok.json()["meta"]["request_id"], custom_req_id)

            res_404 = client.get("/api/v1/units/non-existent-unit-999999", headers={"X-Request-ID": custom_req_id})
            self.assertEqual(res_404.status_code, 404)
            body_404 = res_404.json()
            self.assertIn("error", body_404)
            self.assertEqual(body_404["error"]["code"], "NOT_FOUND")
            self.assertEqual(body_404["error"]["request_id"], custom_req_id)
            self.assertIn("detail", body_404)

    async def test_composite_indexes_and_deadlock_retry(self):
        conn = await asyncpg.connect(settings.asyncpg_dsn)
        try:
            rows = await conn.fetch(
                """
                SELECT indexname FROM pg_indexes
                WHERE schemaname = 'public'
                  AND indexname IN (
                      'idx_tasks_user_status',
                      'idx_tasks_lead_status',
                      'idx_lead_events_lead_created',
                      'idx_audit_logs_entity_created',
                      'idx_unit_status_history_unit_changed'
                  )
                """
            )
            found = {r["indexname"] for r in rows}
            self.assertEqual(len(found), 5, f"Expected 5 composite indexes, found: {found}")
        finally:
            await conn.close()

        attempts = {"count": 0}

        @retry_on_deadlock(max_attempts=3, base_delay=0.01)
        async def flaky_tx():
            attempts["count"] += 1
            if attempts["count"] < 2:
                raise asyncpg.DeadlockDetectedError("simulated deadlock")
            return "committed"

        result = await flaky_tx()
        self.assertEqual(result, "committed")
        self.assertEqual(attempts["count"], 2)


if __name__ == "__main__":
    unittest.main()
