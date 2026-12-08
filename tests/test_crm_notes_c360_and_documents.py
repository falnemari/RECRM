import hashlib
import os
import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


VAULT_DIR = Path(__file__).resolve().parent.parent / "storage" / "documents"


def test_lead_notes_author_assign_dedup_c360_and_document_vault():
    with TestClient(app) as client:
        # 1. Pick an existing lead and two active users
        leads_res = client.get("/api/v1/leads?page=1&page_size=5", headers={"X-User-ID": "user-51"})
        assert leads_res.status_code == 200
        lead = leads_res.json()["data"][0]
        lead_id = lead["lead_id"]
        cust_id = lead["customer_id"]

        users_res = client.get("/api/v1/admin/users?page=1&page_size=10", headers={"X-User-ID": "user-51"})
        assert users_res.status_code == 200
        active_users = [u for u in users_res.json()["data"] if u["status"] == "ACTIVE"]
        actor_a = active_users[0]["user_id"]
        actor_b = active_users[1]["user_id"] if len(active_users) > 1 else actor_a

        # TASK-08: Lead notes author attribution matches X-User-ID (not LIMIT 1)
        note_res = client.post(
            f"/api/v1/leads/{lead_id}/notes",
            json={"note": f"Follow-up verification note by {actor_b}"},
            headers={"X-User-ID": actor_b},
        )
        assert note_res.status_code in (200, 201), note_res.text
        note_data = note_res.json()["data"]
        assert note_data["created_by_user_id"] == actor_b

        notes_list = client.get(f"/api/v1/leads/{lead_id}/notes", headers={"X-User-ID": "user-51"})
        assert notes_list.status_code == 200
        assert any(n["note_id"] == note_data["note_id"] for n in notes_list.json()["data"])

        # TASK-08: POST /api/v1/leads/{id}/assign
        orig_agent = lead.get("assigned_user_id") or actor_a
        assign_res = client.post(
            f"/api/v1/leads/{lead_id}/assign",
            json={"assigned_user_id": orig_agent, "notes": "Assigned via dedicated endpoint"},
            headers={"X-User-ID": "user-51"},
        )
        assert assign_res.status_code == 200, assign_res.text
        assert assign_res.json()["data"]["assigned_user_id"] == orig_agent

        # TASK-08: POST /api/v1/leads/deduplicate/check & /{id}/deduplicate/check
        cust_res = client.get(f"/api/v1/customers/{cust_id}", headers={"X-User-ID": "user-51"})
        assert cust_res.status_code == 200
        cust_mobile = cust_res.json()["data"].get("mobile") or "0500000000"

        dedup_new = client.post(
            "/api/v1/leads/deduplicate/check",
            json={"mobile": cust_mobile},
            headers={"X-User-ID": "user-51"},
        )
        assert dedup_new.status_code == 200, dedup_new.text
        assert dedup_new.json()["data"]["is_duplicate"] is True

        dedup_existing = client.post(
            f"/api/v1/leads/{lead_id}/deduplicate/check",
            json={},
            headers={"X-User-ID": "user-51"},
        )
        assert dedup_existing.status_code == 200

        # TASK-09: 10-Section Customer 360 + Role-Gated Audit History
        c360_res = client.get(f"/api/v1/customers/{cust_id}/360", headers={"X-User-ID": "user-51"})
        assert c360_res.status_code == 200, c360_res.text
        c360 = c360_res.json()["data"]
        expected_sections = [
            "profile", "leads", "opportunities", "viewings", "offers",
            "reservations", "contracts", "tenancies", "management_contracts",
            "owned_units", "payments", "rent_collections", "communications",
            "tasks", "activities", "documents", "tickets", "audit_history",
        ]
        for key in expected_sections:
            assert key in c360, f"Missing Customer 360 section: {key}"

        # TASK-10: Document upload-url, binary multipart upload, versioning, signed access-url & download
        up_url_res = client.post(
            "/api/v1/documents/upload-url?file_name=deed_v1.pdf",
            headers={"X-User-ID": "user-51"},
        )
        assert up_url_res.status_code == 200
        assert "token=" in up_url_res.json()["data"]["upload_url"]

        v1_bytes = b"%PDF-1.4 simulated binary title deed v1 content"
        expected_v1_hash = hashlib.sha256(v1_bytes).hexdigest()
        doc_create = client.post(
            "/api/v1/documents",
            data={
                "file_name": "test_deed_v1.pdf",
                "document_type_code": "TITLE_DEED",
                "customer_id": cust_id,
                "notes": "Initial v1 upload",
            },
            files={"file": ("test_deed_v1.pdf", v1_bytes, "application/pdf")},
            headers={"X-User-ID": "user-51"},
        )
        assert doc_create.status_code == 201, doc_create.text
        doc_v1 = doc_create.json()["data"]
        doc_id = doc_v1["document_id"]
        assert doc_v1["version_no"] == 1
        assert doc_v1["file_hash"] == expected_v1_hash

        try:
            # Upload Version 2
            v2_bytes = b"%PDF-1.4 simulated binary title deed v2 updated content"
            expected_v2_hash = hashlib.sha256(v2_bytes).hexdigest()
            ver_res = client.post(
                f"/api/v1/documents/{doc_id}/versions",
                data={"file_name": "test_deed_v2.pdf", "notes": "Updated v2"},
                files={"file": ("test_deed_v2.pdf", v2_bytes, "application/pdf")},
                headers={"X-User-ID": "user-51"},
            )
            assert ver_res.status_code == 200, ver_res.text
            doc_v2 = ver_res.json()["data"]
            assert doc_v2["version_no"] == 2
            assert doc_v2["file_hash"] == expected_v2_hash

            # Signed access URL + binary download verification
            acc_res = client.post(
                f"/api/v1/documents/{doc_id}/access-url",
                headers={"X-User-ID": "user-51"},
            )
            assert acc_res.status_code == 200
            access_url = acc_res.json()["data"]["access_url"]
            assert f"/api/v1/documents/{doc_id}/download?" in access_url

            dl_ok = client.get(access_url, headers={"X-User-ID": "user-51"})
            assert dl_ok.status_code == 200
            assert dl_ok.content == v2_bytes

            # Tampered & expired tokens must return 403 Forbidden
            dl_tampered = client.get(access_url + "tampered", headers={"X-User-ID": "user-51"})
            assert dl_tampered.status_code == 403

            dl_expired = client.get(
                f"/api/v1/documents/{doc_id}/download?expires={int(time.time()) - 100}&token=bad",
                headers={"X-User-ID": "user-51"},
            )
            assert dl_expired.status_code == 403
        finally:
            # Clean up created document record & files on disk
            client.delete(f"/api/v1/documents/{doc_id}", headers={"X-User-ID": "user-51"})
            if VAULT_DIR.exists():
                for f in VAULT_DIR.glob(f"{doc_id}_v*"):
                    try:
                        f.unlink()
                    except OSError:
                        pass
