import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import asyncpg
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel

from app.database import get_db, get_next_id
from app.schemas.common import BaseMeta, ResponseEnvelope
from app.services.workflow_engine import WorkflowEngine
from app.services.audit_service import AuditService
from app.integrations.base import (
    WEBHOOK_IDEMPOTENCY,
    verify_webhook_signature,
    WhatsAppBusinessAdapter,
    SmsGatewayAdapter,
    EmailProviderAdapter,
)
from app.integrations.saudi import (
    ZatcaFatooraAdapter,
    EjarPlatformAdapter,
    RegaWathqAdapter,
)

router = APIRouter(prefix="/webhooks", tags=["Inbound Webhooks"])
saudi_router = APIRouter(prefix="/integrations", tags=["Saudi Ecosystem & Messaging Adapters"])


async def _validate_webhook_and_idempotency(
    request: Request,
    channel: str,
    x_webhook_signature: Optional[str],
    x_webhook_id: Optional[str],
) -> tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
    raw = await request.body()
    if not verify_webhook_signature(raw, x_webhook_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-Webhook-Signature HMAC.")
    try:
        body = json.loads(raw.decode("utf-8")) if raw else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed JSON webhook payload.")

    event_id = x_webhook_id or body.get("event_id") or body.get("id")
    if event_id:
        cache_key = f"{channel}:{event_id}"
        cached = WEBHOOK_IDEMPOTENCY.get(cache_key)
        if cached is not None:
            return cached, body, cache_key
        return None, body, cache_key
    return None, body, ""


@router.post("/leads", response_model=ResponseEnvelope[Dict[str, Any]])
async def inbound_leads_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
    x_webhook_id: Optional[str] = Header(None, alias="X-Webhook-Id"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cached, body, cache_key = await _validate_webhook_and_idempotency(request, "leads", x_webhook_signature, x_webhook_id)
    if cached is not None:
        return ResponseEnvelope(data={**cached, "idempotent_replay": True}, meta=BaseMeta())

    org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
    first_name = body.get("first_name") or body.get("name") or "Web Lead"
    mobile = body.get("mobile") or body.get("phone") or "+966500000001"
    inquiry_type = (body.get("inquiry_type") or "BUY").upper()
    campaign_id = body.get("campaign_id")
    listing_id = body.get("listing_id")

    async with conn.transaction():
        cust_id, is_dup, _ = await WorkflowEngine.find_or_create_customer(
            conn=conn,
            org_id=org_id,
            first_name=first_name,
            last_name=body.get("last_name"),
            mobile=mobile,
            email=body.get("email"),
        )
        if listing_id and not campaign_id:
            campaign_id = await conn.fetchval("SELECT campaign_id FROM listings WHERE listing_id = $1", listing_id)
        lead_id = await get_next_id(conn, "leads", "lead")
        await conn.execute(
            """
            INSERT INTO leads (lead_id, organization_id, customer_id, inquiry_type, status, priority, campaign_id, listing_id, created_at, updated_at)
            VALUES ($1, $2, $3, $4, 'NEW', 'HIGH', $5, $6, now(), now())
            """,
            lead_id, org_id, cust_id, inquiry_type, campaign_id, listing_id,
        )
        await WorkflowEngine.record_lead_event(
            conn, lead_id=lead_id, event_type="CREATED",
            metadata={"source": body.get("source", "webhook"), "campaign_id": campaign_id, "listing_id": listing_id},
        )
        if campaign_id:
            await WorkflowEngine.sync_lead_campaign_attribution(
                conn, lead_id=lead_id, campaign_id=campaign_id, listing_id=listing_id,
                utm_source=body.get("utm_source"), utm_medium=body.get("utm_medium"), conversion_stage="NEW",
            )
        await AuditService.record(conn, "LEAD", lead_id, "WEBHOOK_INGEST", new_val={"source": body.get("source", "webhook"), "customer_id": cust_id, "campaign_id": campaign_id})

    result = {"lead_id": lead_id, "customer_id": cust_id, "deduplicated_customer": is_dup, "idempotent_replay": False}
    if cache_key:
        WEBHOOK_IDEMPOTENCY.put(cache_key, result)
    return ResponseEnvelope(data=result, meta=BaseMeta())


@router.post("/whatsapp", response_model=ResponseEnvelope[Dict[str, Any]])
async def inbound_whatsapp_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
    x_webhook_id: Optional[str] = Header(None, alias="X-Webhook-Id"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cached, body, cache_key = await _validate_webhook_and_idempotency(request, "whatsapp", x_webhook_signature, x_webhook_id)
    if cached is not None:
        return ResponseEnvelope(data={**cached, "idempotent_replay": True}, meta=BaseMeta())

    ext_msg_id = body.get("external_message_id") or body.get("wamid") or f"wamid-{int(datetime.now().timestamp())}"
    delivery_status = (body.get("delivery_status") or "").upper()
    if delivery_status and body.get("external_message_id"):
        await conn.execute(
            "UPDATE communications SET delivery_status = $1 WHERE external_message_id = $2",
            delivery_status, ext_msg_id,
        )
        result = {"external_message_id": ext_msg_id, "updated_status": delivery_status, "idempotent_replay": False}
    else:
        comm_id = await get_next_id(conn, "communications", "comm")
        await conn.execute(
            """
            INSERT INTO communications (
                communication_id, customer_id, lead_id, channel, direction,
                external_message_id, subject, body, sent_at, delivery_status, created_at
            ) VALUES ($1, $2, $3, 'WHATSAPP', 'INBOUND', $4, 'WhatsApp Inbound', $5, now(), 'DELIVERED', now())
            """,
            comm_id, body.get("customer_id"), body.get("lead_id"), ext_msg_id, body.get("message") or body.get("body") or "",
        )
        result = {"communication_id": comm_id, "external_message_id": ext_msg_id, "idempotent_replay": False}

    if cache_key:
        WEBHOOK_IDEMPOTENCY.put(cache_key, result)
    return ResponseEnvelope(data=result, meta=BaseMeta())


@router.post("/payments", response_model=ResponseEnvelope[Dict[str, Any]])
async def inbound_payments_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
    x_webhook_id: Optional[str] = Header(None, alias="X-Webhook-Id"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cached, body, cache_key = await _validate_webhook_and_idempotency(request, "payments", x_webhook_signature, x_webhook_id)
    if cached is not None:
        return ResponseEnvelope(data={**cached, "idempotent_replay": True}, meta=BaseMeta())

    invoice_id = body.get("invoice_id")
    payment_id = body.get("payment_id")
    ref = body.get("payment_reference") or "SADAD-WEBHOOK"

    updated_entity = None
    async with conn.transaction():
        if invoice_id:
            inv = await conn.fetchrow("SELECT invoice_id, total_amount FROM invoices WHERE invoice_id = $1", invoice_id)
            if inv:
                await conn.execute(
                    "UPDATE invoices SET status = 'PAID', amount_paid = total_amount, paid_at = COALESCE(paid_at, now()), payment_reference = $1 WHERE invoice_id = $2",
                    ref, invoice_id,
                )
                updated_entity = f"invoice:{invoice_id}"
        elif payment_id:
            pay = await conn.fetchrow("SELECT payment_id, amount_due FROM payments WHERE payment_id = $1", payment_id)
            if pay:
                await conn.execute(
                    "UPDATE payments SET status = 'PAID', amount_paid = amount_due, paid_at = COALESCE(paid_at, now()), method = 'SADAD' WHERE payment_id = $1",
                    payment_id,
                )
                updated_entity = f"payment:{payment_id}"

    result = {"reconciled": bool(updated_entity), "target": updated_entity, "payment_reference": ref, "idempotent_replay": False}
    if cache_key:
        WEBHOOK_IDEMPOTENCY.put(cache_key, result)
    return ResponseEnvelope(data=result, meta=BaseMeta())


@router.post("/portals", response_model=ResponseEnvelope[Dict[str, Any]])
async def inbound_portals_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
    x_webhook_id: Optional[str] = Header(None, alias="X-Webhook-Id"),
    conn: asyncpg.Connection = Depends(get_db),
):
    cached, body, cache_key = await _validate_webhook_and_idempotency(request, "portals", x_webhook_signature, x_webhook_id)
    if cached is not None:
        return ResponseEnvelope(data={**cached, "idempotent_replay": True}, meta=BaseMeta())

    portal = (body.get("portal") or "AQAR").upper()
    org_id = await conn.fetchval("SELECT organization_id FROM organizations LIMIT 1")
    campaign_id = body.get("campaign_id")
    listing_id = body.get("listing_id")
    async with conn.transaction():
        cust_id, _, _ = await WorkflowEngine.find_or_create_customer(
            conn=conn,
            org_id=org_id,
            first_name=body.get("inquirer_name") or f"{portal} Prospect",
            mobile=body.get("mobile") or "+966500000002",
        )
        if listing_id and not campaign_id:
            campaign_id = await conn.fetchval("SELECT campaign_id FROM listings WHERE listing_id = $1", listing_id)
        lead_id = await get_next_id(conn, "leads", "lead")
        await conn.execute(
            """
            INSERT INTO leads (lead_id, organization_id, customer_id, unit_id, inquiry_type, status, priority, campaign_id, listing_id, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, 'NEW', 'HIGH', $6, $7, now(), now())
            """,
            lead_id, org_id, cust_id, body.get("unit_id"), (body.get("inquiry_type") or "BUY").upper(), campaign_id, listing_id,
        )
        await WorkflowEngine.record_lead_event(
            conn, lead_id=lead_id, event_type="CREATED",
            metadata={"portal": portal, "campaign_id": campaign_id, "listing_id": listing_id},
        )
        if campaign_id:
            await WorkflowEngine.sync_lead_campaign_attribution(
                conn, lead_id=lead_id, campaign_id=campaign_id, listing_id=listing_id,
                utm_source=portal.lower(), utm_medium="portal", conversion_stage="NEW",
            )

    result = {"portal": portal, "lead_id": lead_id, "customer_id": cust_id, "idempotent_replay": False}
    if cache_key:
        WEBHOOK_IDEMPOTENCY.put(cache_key, result)
    return ResponseEnvelope(data=result, meta=BaseMeta())


# =====================================================================
# SAUDI ECOSYSTEM SANDBOX & MESSAGING DISPATCH ROUTES (TASK-16 & TASK-17)
# =====================================================================
class NotificationDispatchIn(BaseModel):
    channel: str = "WHATSAPP"
    customer_id: Optional[str] = None
    lead_id: Optional[str] = None
    subject: Optional[str] = None
    body: str


class RegaVerifyIn(BaseModel):
    fal_license: Optional[str] = None
    deed_number: Optional[str] = None


@saudi_router.post("/notifications/dispatch", response_model=ResponseEnvelope[Dict[str, Any]], status_code=status.HTTP_201_CREATED)
async def dispatch_omnichannel_notification(
    payload: NotificationDispatchIn,
    conn: asyncpg.Connection = Depends(get_db),
):
    ch = payload.channel.upper()
    if ch == "SMS":
        adapter = SmsGatewayAdapter()
    elif ch == "EMAIL":
        adapter = EmailProviderAdapter()
    else:
        adapter = WhatsAppBusinessAdapter()
    res = await adapter.dispatch(conn, payload.customer_id, payload.lead_id, payload.subject, payload.body)
    return ResponseEnvelope(data=res, meta=BaseMeta())


@saudi_router.post("/saudi/zatca/invoices/{invoice_id}/clearance", response_model=ResponseEnvelope[Dict[str, Any]])
async def zatca_invoice_clearance(
    invoice_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    adapter = ZatcaFatooraAdapter()
    try:
        res = await adapter.generate_clearance_payload(conn, invoice_id, actor_id=x_user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ResponseEnvelope(data=res, meta=BaseMeta())


@saudi_router.post("/saudi/ejar/tenancies/{tenancy_id}/sync", response_model=ResponseEnvelope[Dict[str, Any]])
async def ejar_tenancy_sync(
    tenancy_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    adapter = EjarPlatformAdapter()
    try:
        res = await adapter.sync_tenancy(conn, tenancy_id, actor_id=x_user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ResponseEnvelope(data=res, meta=BaseMeta())


@saudi_router.post("/saudi/rega/listings/{listing_id}/verify", response_model=ResponseEnvelope[Dict[str, Any]])
async def rega_wathq_listing_verify(
    listing_id: str,
    payload: Optional[RegaVerifyIn] = None,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    adapter = RegaWathqAdapter()
    try:
        res = await adapter.verify_listing_compliance(
            conn,
            listing_id,
            fal_license=payload.fal_license if payload else None,
            deed_number=payload.deed_number if payload else None,
            actor_id=x_user_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ResponseEnvelope(data=res, meta=BaseMeta())
