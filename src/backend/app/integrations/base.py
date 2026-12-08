import asyncio
import hashlib
import hmac
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

import asyncpg
from app.config import settings
from app.database import get_next_id


class IdempotencyStore:
    """In-memory bounded idempotency & replay guard for inbound webhooks and outbound dispatches."""

    def __init__(self, max_entries: int = 5000, ttl_seconds: int = 86400):
        self._seen: Dict[str, tuple[float, Any]] = {}
        self._max = max_entries
        self._ttl = ttl_seconds

    def get(self, key: str) -> Optional[Any]:
        rec = self._seen.get(key)
        if not rec:
            return None
        ts, val = rec
        if time.time() - ts > self._ttl:
            self._seen.pop(key, None)
            return None
        return val

    def put(self, key: str, value: Any) -> None:
        if len(self._seen) >= self._max:
            oldest = next(iter(self._seen))
            self._seen.pop(oldest, None)
        self._seen[key] = (time.time(), value)


WEBHOOK_IDEMPOTENCY = IdempotencyStore()


def compute_webhook_signature(raw_body: bytes, secret: Optional[str] = None) -> str:
    key = (secret or settings.WEBHOOK_SECRET_KEY).encode("utf-8")
    return hmac.new(key, raw_body, hashlib.sha256).hexdigest()


def verify_webhook_signature(raw_body: bytes, provided_sig: Optional[str], secret: Optional[str] = None) -> bool:
    if not provided_sig:
        return False
    clean = provided_sig.strip()
    if clean.startswith("sha256="):
        clean = clean[7:]
    expected = compute_webhook_signature(raw_body, secret=secret)
    return hmac.compare_digest(expected, clean)


class IntegrationAdapter:
    """Base integration adapter with exponential-backoff retry and health telemetry."""

    adapter_name: str = "base_adapter"

    def __init__(self, max_retries: int = 3, base_delay: float = 0.05):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.last_success_at: Optional[str] = None
        self.error_count: int = 0

    async def execute_with_retry(self, fn: Callable[[], Any]) -> Any:
        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                res = await fn()
                self.last_success_at = datetime.now(timezone.utc).isoformat()
                return res
            except Exception as exc:
                last_err = exc
                self.error_count += 1
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.base_delay * (2 ** attempt))
        raise last_err  # type: ignore[misc]


class OmnichannelMessagingAdapter(IntegrationAdapter):
    channel: str = "WHATSAPP"

    async def dispatch(
        self,
        conn: asyncpg.Connection,
        customer_id: Optional[str],
        lead_id: Optional[str],
        subject: Optional[str],
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        async def _send():
            comm_id = await get_next_id(conn, "communications", "comm")
            ext_id = f"{self.channel.lower()}-sandbox-{uuid.uuid4().hex[:12]}"
            now = datetime.now(timezone.utc)
            await conn.execute(
                """
                INSERT INTO communications (
                    communication_id, customer_id, lead_id, channel, direction,
                    external_message_id, subject, body, sent_at, delivery_status, template_id, created_at
                ) VALUES ($1, $2, $3, $4, 'OUTBOUND', $5, $6, $7, $8, 'SENT', $9, $8)
                """,
                comm_id, customer_id, lead_id, self.channel, ext_id, subject, body, now, template_id,
            )
            return {
                "communication_id": comm_id,
                "external_message_id": ext_id,
                "channel": self.channel,
                "delivery_status": "SENT",
                "sent_at": now.isoformat(),
            }

        return await self.execute_with_retry(_send)


class WhatsAppBusinessAdapter(OmnichannelMessagingAdapter):
    adapter_name = "whatsapp_business_cloud"
    channel = "WHATSAPP"


class SmsGatewayAdapter(OmnichannelMessagingAdapter):
    adapter_name = "saudi_sms_gateway"
    channel = "SMS"


class EmailProviderAdapter(OmnichannelMessagingAdapter):
    adapter_name = "transactional_email"
    channel = "EMAIL"
