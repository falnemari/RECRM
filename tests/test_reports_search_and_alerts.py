from fastapi.testclient import TestClient

from app.main import app


REPORT_DOMAINS = [
    "leads",
    "pipeline",
    "inventory",
    "sales",
    "maintenance",
    "collections",
    "commissions",
    "marketing",
    "security",
    "integrations/health",
]


def test_ten_domain_reports_json_csv_global_search_and_alerts():
    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}

        # TASK-14: Verify all 10 domain reports in JSON and CSV export modes
        for dom in REPORT_DOMAINS:
            r_json = client.get(f"/api/v1/reports/{dom}", headers=headers)
            assert r_json.status_code == 200, f"{dom} JSON failed: {r_json.text}"
            body = r_json.json()["data"]
            assert "summary" in body
            assert "rows" in body

            r_csv = client.get(f"/api/v1/reports/{dom}?format=csv", headers=headers)
            assert r_csv.status_code == 200, f"{dom} CSV failed: {r_csv.text}"
            assert "text/csv" in r_csv.headers.get("content-type", "")
            assert "attachment;" in r_csv.headers.get("content-disposition", "")
            assert len(r_csv.text) > 0

        # TASK-15: Global Cross-Entity Search
        cust = client.get("/api/v1/customers?page=1&page_size=1", headers=headers).json()["data"][0]
        q_term = cust["customer_id"]
        s_res = client.get(f"/api/v1/search?q={q_term}", headers=headers)
        assert s_res.status_code == 200, s_res.text
        s_data = s_res.json()["data"]
        assert s_data["total_matches"] >= 1
        assert any(it["entity"] == "CUSTOMER" and it["id"] == q_term for it in s_data["results"])

        # TASK-15: Unified Operational Notification Alerts
        a_res = client.get("/api/v1/notifications/alerts", headers=headers)
        assert a_res.status_code == 200, a_res.text
        a_data = a_res.json()["data"]
        assert "unread_count" in a_data
        assert isinstance(a_data["alerts"], list)
