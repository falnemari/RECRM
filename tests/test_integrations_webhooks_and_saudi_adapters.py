import base64
import json
import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.integrations.base import compute_webhook_signature
from app.services.workflow import (
    WorkflowEngine,
    LeadIntakeWorkflow,
    SalesLifecycleWorkflow,
    LeasingPropertyManagementWorkflow,
    SlaGovernanceWorkflow,
)
import asyncio
import importlib.util

_dr_spec = importlib.util.spec_from_file_location(
    "backup_and_verify_dr",
    Path(__file__).resolve().parent.parent / "scripts" / "backup_and_verify_dr.py",
)
_dr_mod = importlib.util.module_from_spec(_dr_spec)
_dr_spec.loader.exec_module(_dr_mod)
verify_database_integrity = _dr_mod.verify_database_integrity


def test_webhooks_hmac_replay_rate_limiting_saudi_adapters_and_dr(tmp_path: Path):
    # Verify modular workflow package exports
    assert LeadIntakeWorkflow.find_or_create_customer is WorkflowEngine.find_or_create_customer
    assert SalesLifecycleWorkflow.submit_commercial_offer is WorkflowEngine.submit_commercial_offer
    assert LeasingPropertyManagementWorkflow.execute_tenancy_agreement is WorkflowEngine.execute_tenancy_agreement
    assert SlaGovernanceWorkflow.evaluate_sla_escalations is WorkflowEngine.evaluate_sla_escalations

    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}

        # 1. Unsigned / Invalid HMAC webhook must return 401
        bad_wh = client.post("/api/v1/webhooks/leads", json={"first_name": "Attacker"})
        assert bad_wh.status_code == 401
        assert bad_wh.json()["error"]["code"] == "UNAUTHORIZED"

        # 2. Signed Inbound Leads Webhook + Replay Idempotency
        raw_lead_payload = json.dumps({
            "first_name": "Tariq",
            "last_name": "Webhook",
            "mobile": f"+96655{int(time.time()) % 10000000:07d}",
            "inquiry_type": "BUY",
            "source": "meta_lead_ads",
        }).encode("utf-8")
        sig = compute_webhook_signature(raw_lead_payload)
        event_id = f"evt-leads-{int(time.time() * 1000)}"

        wh1 = client.post(
            "/api/v1/webhooks/leads",
            content=raw_lead_payload,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": f"sha256={sig}", "X-Webhook-Id": event_id},
        )
        assert wh1.status_code == 200, wh1.text
        d1 = wh1.json()["data"]
        assert d1["idempotent_replay"] is False

        wh2 = client.post(
            "/api/v1/webhooks/leads",
            content=raw_lead_payload,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": sig, "X-Webhook-Id": event_id},
        )
        assert wh2.status_code == 200
        d2 = wh2.json()["data"]
        assert d2["idempotent_replay"] is True
        assert d2["lead_id"] == d1["lead_id"]

        # 3. Signed WhatsApp Inbound Webhook + Omnichannel Notification Dispatch
        disp = client.post(
            "/api/v1/integrations/notifications/dispatch",
            json={"channel": "WHATSAPP", "customer_id": d1["customer_id"], "lead_id": d1["lead_id"], "body": "Welcome from RECRM!"},
            headers=headers,
        )
        assert disp.status_code == 201, disp.text
        ext_msg_id = disp.json()["data"]["external_message_id"]

        wa_payload = json.dumps({"external_message_id": ext_msg_id, "delivery_status": "READ"}).encode("utf-8")
        wa_res = client.post(
            "/api/v1/webhooks/whatsapp",
            content=wa_payload,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": compute_webhook_signature(wa_payload)},
        )
        assert wa_res.status_code == 200
        assert wa_res.json()["data"]["updated_status"] == "READ"

        # 4. Configurable Rate-Limiting Middleware (429 RATE_LIMITED)
        rl_res = client.get(
            "/api/v1/search?q=cust",
            headers={"X-User-ID": "rate-limit-actor", "X-RateLimit-Cap": "0"},
        )
        assert rl_res.status_code == 429
        assert rl_res.json()["error"]["code"] == "RATE_LIMITED"

        # 5. Saudi Ecosystem Sandbox Adapters: ZATCA Phase 2, Ejar, REGA/Wathq
        invs = client.get("/api/v1/invoices?page=1&page_size=5", headers=headers).json()["data"]
        assert len(invs) >= 1
        inv_id = invs[0]["invoice_id"]
        zatca_res = client.post(f"/api/v1/integrations/saudi/zatca/invoices/{inv_id}/clearance", headers=headers)
        assert zatca_res.status_code == 200, zatca_res.text
        zd = zatca_res.json()["data"]
        assert zd["clearance_status"] == "CLEARED_SANDBOX"
        assert "<Invoice" in zd["ubl_xml"]
        raw_tlv = base64.b64decode(zd["qr_tlv_base64"])
        assert raw_tlv[0] == 1  # Tag 1 = Seller Name

        tens = client.get("/api/v1/tenancies?page=1&page_size=5", headers=headers).json()["data"]
        assert len(tens) >= 1
        ten_id = tens[0]["tenancy_id"]
        ejar_res = client.post(f"/api/v1/integrations/saudi/ejar/tenancies/{ten_id}/sync", headers=headers)
        assert ejar_res.status_code == 200, ejar_res.text
        assert ejar_res.json()["data"]["ejar_status"] == "REGISTERED"

        listings = client.get("/api/v1/listings?page=1&page_size=5", headers=headers).json()["data"]
        assert len(listings) >= 1
        listing_id = listings[0]["listing_id"]
        rega_res = client.post(f"/api/v1/integrations/saudi/rega/listings/{listing_id}/verify", json={}, headers=headers)
        assert rega_res.status_code == 200, rega_res.text
        assert rega_res.json()["data"]["rega_ad_permit_number"].startswith("7200")

    # 6. DR Backup & Integrity Verifier on 'redb'
    dr_manifest = asyncio.run(verify_database_integrity("redb", tmp_path))
    assert dr_manifest["database"] == "redb"
    assert dr_manifest["tables_verified"] >= 47
