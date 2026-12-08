import json
from typing import Any, Optional
import asyncpg
from app.database import get_next_id
from app.schemas.common import current_actor_id, current_client_ip, current_user_agent


class AuditService:
    """
    Centralized application audit logger writing tamper-evident domain events
    to the baseline 'audit_logs' table with automatic actor, IP, and User-Agent capture.
    """

    @staticmethod
    async def record(
        conn: asyncpg.Connection,
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        user_id: Optional[str] = None,
        org_id: Optional[str] = None,
        old_val: Optional[Any] = None,
        new_val: Optional[Any] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Optional[str]:
        effective_org = org_id
        if not effective_org:
            effective_org = await conn.fetchval(
                "SELECT organization_id FROM organizations ORDER BY created_at ASC LIMIT 1"
            )

        effective_user = user_id or current_actor_id.get()
        if effective_user in ("", "GUEST"):
            effective_user = None
        if effective_user:
            exists = await conn.fetchval("SELECT 1 FROM users WHERE user_id = $1", effective_user)
            if not exists:
                effective_user = None

        effective_ip = ip_address or current_client_ip.get() or "127.0.0.1"
        effective_ua = user_agent or current_user_agent.get()

        try:
            old_json = json.dumps(old_val, default=str, ensure_ascii=False) if old_val is not None else None
        except Exception:
            old_json = json.dumps({"raw": str(old_val)}, ensure_ascii=False) if old_val is not None else None

        try:
            new_json = json.dumps(new_val, default=str, ensure_ascii=False) if new_val is not None else None
        except Exception:
            new_json = json.dumps({"raw": str(new_val)}, ensure_ascii=False) if new_val is not None else None

        audit_id = await get_next_id(conn, "audit_logs", "audit_log")
        await conn.execute(
            """
            INSERT INTO audit_logs (
                audit_log_id, organization_id, user_id, entity_type, entity_id,
                action, old_value_json, new_value_json, ip_address, user_agent, created_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9, $10, now())
            """,
            audit_id,
            effective_org,
            effective_user,
            entity_type.upper(),
            str(entity_id) if entity_id is not None else None,
            action.upper(),
            old_json,
            new_json,
            effective_ip,
            effective_ua,
        )
        return audit_id
