import base64
import hashlib
import hmac
import json
import time
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Depends, Query, Header, HTTPException, Request, Response, status
from pydantic import BaseModel
import asyncpg
from app.config import settings
from app.database import get_db, get_next_id
from app.schemas.common import ResponseEnvelope, BaseMeta, current_actor_id
from app.services.audit_service import AuditService

router = APIRouter(tags=["Authentication & Session"])


class AuthLoginIn(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    employee_no: Optional[str] = None
    mfa_code: Optional[str] = None
    require_mfa: bool = False


class AuthSwitchUserIn(BaseModel):
    user_id: str


def create_session_token(user_id: str, role_codes: Optional[List[str]] = None, ttl_seconds: Optional[int] = None) -> str:
    ttl = ttl_seconds or settings.SESSION_TTL_SECONDS
    payload = {
        "sub": user_id,
        "roles": role_codes or [],
        "iat": int(time.time()),
        "exp": int(time.time()) + int(ttl),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64_payload = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    sig = hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), b64_payload.encode("ascii"), hashlib.sha256).digest()
    b64_sig = base64.urlsafe_b64encode(sig).rstrip(b"=").decode("ascii")
    return f"{b64_payload}.{b64_sig}"


def verify_session_token(token: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        b64_payload, b64_sig = token.split(".", 1)
        expected_sig = hmac.new(
            settings.AUTH_SECRET_KEY.encode("utf-8"), b64_payload.encode("ascii"), hashlib.sha256
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).rstrip(b"=").decode("ascii")
        if not hmac.compare_digest(b64_sig, expected_b64):
            return None
        pad = "=" * (-len(b64_payload) % 4)
        payload = json.loads(base64.urlsafe_b64decode(b64_payload + pad).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def generate_totp_code(user_id: str, step_offset: int = 0) -> str:
    bucket = (int(time.time()) // 30) + step_offset
    msg = f"{user_id}:{bucket}".encode("utf-8")
    digest = hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).digest()
    code_int = int.from_bytes(digest[:4], "big") % 1000000
    return f"{code_int:06d}"


async def _record_login_event(
    conn: asyncpg.Connection,
    user_id: Optional[str],
    event_type: str,
    ip_address: str,
    success: bool,
) -> str:
    event_id = await get_next_id(conn, "login_events", "login_event")
    await conn.execute(
        """
        INSERT INTO login_events (login_event_id, user_id, event_type, ip_address, occurred_at, success)
        VALUES ($1, $2, $3, $4, now(), $5)
        """,
        event_id,
        user_id,
        event_type.upper(),
        ip_address,
        success,
    )
    return event_id

def resolve_user_data_scope(role_codes: List[str]) -> str:
    codes = set(r.upper() for r in role_codes)
    # 1. Executive and organization-wide governance roles have global visibility
    if any(r in codes for r in ("SYS_ADMIN", "ADMIN", "GENERAL_MANAGER", "AUDITOR", "VIEWER")):
        return "GLOBAL"
    # 2. Branch sales managers oversee their branch pipeline
    if any(r in codes for r in ("SALES_MANAGER", "BRANCH_MANAGER")):
        return "BRANCH"
    # 3. Organization-wide functional specialists (Marketing & Central Finance)
    if any(r in codes for r in ("MARKETING", "ACCOUNTANT")):
        return "GLOBAL"
    # 4. Regional / Team directors
    if "SALES_DIRECTOR" in codes:
        return "TEAM"
    # 5. Branch operations (Property Managers & Document Controllers)
    if any(r in codes for r in ("PROPERTY_MANAGER", "DOCUMENT_CONTROL")):
        return "BRANCH"
    # 6. Frontline individual agents (isolated to their own records)
    if any(r in codes for r in ("SALES_AGENT", "LEASING_AGENT")):
        return "OWN"
    return "GLOBAL"

async def resolve_data_scope_filter(
    conn: asyncpg.Connection,
    x_user_id: Optional[str],
    requested_user_id: Optional[str]
) -> Dict[str, Any]:
    """
    Resolves data scoping considering both the active authenticated user (x_user_id)
    and any requested target user filter (requested_user_id).
    
    Returns a dict with:
      - scope_type: 'GLOBAL' | 'BRANCH' | 'OWN' | 'ALL'
      - branch_id: Optional[str]
      - user_id: Optional[str]
      - organization_id: Optional[str]
    """
    active_row = None
    if x_user_id:
        active_row = await conn.fetchrow(
            """
            SELECT u.user_id, u.branch_id, u.organization_id, array_agg(r.role_code) as roles
            FROM users u
            LEFT JOIN user_roles ur ON u.user_id = ur.user_id
            LEFT JOIN roles r ON ur.role_id = r.role_id
            WHERE u.user_id = $1
            GROUP BY u.user_id, u.branch_id, u.organization_id
            """,
            x_user_id
        )

    target_row = None
    if requested_user_id and requested_user_id.strip():
        target_row = await conn.fetchrow(
            """
            SELECT u.user_id, u.branch_id, u.organization_id, array_agg(r.role_code) as roles
            FROM users u
            LEFT JOIN user_roles ur ON u.user_id = ur.user_id
            LEFT JOIN roles r ON ur.role_id = r.role_id
            WHERE u.user_id = $1
            GROUP BY u.user_id, u.branch_id, u.organization_id
            """,
            requested_user_id.strip()
        )

    # 1. If active user has 'OWN' scope (e.g. SALES_AGENT), they are strictly isolated to their own records
    if active_row:
        active_roles = [r for r in (active_row["roles"] or []) if r]
        active_scope = resolve_user_data_scope(active_roles)
        if active_scope == "OWN":
            return {
                "scope_type": "OWN",
                "user_id": x_user_id,
                "branch_id": active_row["branch_id"],
                "organization_id": active_row["organization_id"]
            }

    # 2. If a specific target user filter was requested:
    if target_row:
        target_roles = [r for r in (target_row["roles"] or []) if r]

        # General Manager / SysAdmin: encompasses the whole organization
        if any(r in ("SYS_ADMIN", "GENERAL_MANAGER", "ADMIN") for r in target_roles):
            return {
                "scope_type": "GLOBAL",
                "user_id": target_row["user_id"],
                "branch_id": target_row["branch_id"],
                "organization_id": target_row["organization_id"]
            }

        # Branch Manager: encompasses their entire branch
        if any(r in ("SALES_MANAGER", "BRANCH_MANAGER") for r in target_roles):
            return {
                "scope_type": "BRANCH",
                "user_id": target_row["user_id"],
                "branch_id": target_row["branch_id"],
                "organization_id": target_row["organization_id"]
            }

        # All other individual staff (agents, accountants, document control, etc.): isolated to that user
        return {
            "scope_type": "OWN",
            "user_id": target_row["user_id"],
            "branch_id": target_row["branch_id"],
            "organization_id": target_row["organization_id"]
        }

    # 3. If no target user filter was requested, respect the active user's scope:
    if active_row:
        active_roles = [r for r in (active_row["roles"] or []) if r]
        active_scope = resolve_user_data_scope(active_roles)

        if active_scope == "BRANCH":
            return {
                "scope_type": "BRANCH",
                "user_id": active_row["user_id"],
                "branch_id": active_row["branch_id"],
                "organization_id": active_row["organization_id"]
            }

        return {
            "scope_type": "GLOBAL",
            "user_id": active_row["user_id"],
            "branch_id": active_row["branch_id"],
            "organization_id": active_row["organization_id"]
        }

    # Default fallback: Unrestricted Global
    return {
        "scope_type": "ALL",
        "user_id": None,
        "branch_id": None,
        "organization_id": None
    }

async def check_user_scope_override(
    conn: asyncpg.Connection,
    x_user_id: Optional[str],
    requested_assigned_user_id: Optional[str]
) -> Optional[str]:
    """
    Evaluates role-based data scoping for the active user:
    - If user has 'OWN' scope (e.g. SALES_AGENT, LEASING_AGENT), force assigned_user_id = x_user_id
      so they can only access their own records and never see another user's data.
    - If user has 'GLOBAL' or manager scope, respect requested_assigned_user_id (allows filtering
      to a specific agent or viewing all records).
    """
    scope_info = await resolve_data_scope_filter(conn, x_user_id, requested_assigned_user_id)
    if scope_info["scope_type"] == "OWN":
        return scope_info["user_id"]
    return requested_assigned_user_id

async def _fetch_user_profile(conn: asyncpg.Connection, target_user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    # If a specific user ID was requested:
    if target_user_id:
        user = await conn.fetchrow(
            """
            SELECT 
                u.user_id,
                u.employee_no,
                u.full_name,
                u.email,
                u.mobile,
                u.status,
                u.branch_id,
                b.name AS branch_name,
                o.organization_id,
                o.organization_code,
                o.legal_name AS organization_name,
                o.currency_code,
                o.timezone
            FROM users u
            JOIN organizations o ON u.organization_id = o.organization_id
            LEFT JOIN branches b ON u.branch_id = b.branch_id
            WHERE u.user_id = $1 AND u.status = 'ACTIVE'
            """,
            target_user_id
        )
    else:
        # Default priority: user-51 (Fahad Kh. Alnemari)
        user = await conn.fetchrow(
            """
            SELECT 
                u.user_id,
                u.employee_no,
                u.full_name,
                u.email,
                u.mobile,
                u.status,
                u.branch_id,
                b.name AS branch_name,
                o.organization_id,
                o.organization_code,
                o.legal_name AS organization_name,
                o.currency_code,
                o.timezone
            FROM users u
            JOIN organizations o ON u.organization_id = o.organization_id
            LEFT JOIN branches b ON u.branch_id = b.branch_id
            WHERE u.user_id = 'user-51' AND u.status = 'ACTIVE'
            """
        )
        if not user:
            # Fallback to earliest active user
            user = await conn.fetchrow(
                """
                SELECT 
                    u.user_id,
                    u.employee_no,
                    u.full_name,
                    u.email,
                    u.mobile,
                    u.status,
                    u.branch_id,
                    b.name AS branch_name,
                    o.organization_id,
                    o.organization_code,
                    o.legal_name AS organization_name,
                    o.currency_code,
                    o.timezone
                FROM users u
                JOIN organizations o ON u.organization_id = o.organization_id
                LEFT JOIN branches b ON u.branch_id = b.branch_id
                WHERE u.status = 'ACTIVE'
                ORDER BY u.created_at
                LIMIT 1
                """
            )

    if not user:
        return None

    user_dict = dict(user)

    # Fetch roles
    roles = await conn.fetch(
        """
        SELECT r.role_id, r.role_code, r.name
        FROM user_roles ur
        JOIN roles r ON ur.role_id = r.role_id
        WHERE ur.user_id = $1
        ORDER BY r.name
        """,
        user["user_id"]
    )
    user_dict["roles"] = [dict(r) for r in roles]
    role_codes = [r["role_code"] for r in roles]
    user_dict["role_codes"] = role_codes

    # Fetch effective permissions
    permissions = await conn.fetch(
        """
        SELECT DISTINCT p.permission_id, p.code, p.name
        FROM user_roles ur
        JOIN role_permissions rp ON ur.role_id = rp.role_id
        JOIN permissions p ON rp.permission_id = p.permission_id
        WHERE ur.user_id = $1
        ORDER BY p.code
        """,
        user["user_id"]
    )
    user_dict["permissions"] = [dict(p) for p in permissions]
    user_dict["permission_codes"] = [p["code"] for p in permissions]

    # Effective data scope
    user_dict["effective_scope"] = resolve_user_data_scope(role_codes)

    return user_dict

@router.get("/me", response_model=ResponseEnvelope[Dict[str, Any]])
@router.get("/auth/me", response_model=ResponseEnvelope[Dict[str, Any]])
async def get_current_user_profile(
    user_id: Optional[str] = Query(None, description="Optional user ID to switch active context (default: user-51)"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db)
):
    target_id = user_id or current_actor_id.get() or x_user_id
    profile = await _fetch_user_profile(conn, target_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Active user profile not found")
    return ResponseEnvelope(data=profile, meta=BaseMeta())


@router.post("/auth/login", response_model=ResponseEnvelope[Dict[str, Any]])
async def login_session(
    payload: AuthLoginIn,
    request: Request,
    response: Response,
    conn: asyncpg.Connection = Depends(get_db),
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    user_row = None
    if payload.user_id:
        user_row = await conn.fetchrow("SELECT user_id, status FROM users WHERE user_id = $1", payload.user_id.strip())
    elif payload.email:
        user_row = await conn.fetchrow("SELECT user_id, status FROM users WHERE LOWER(email) = LOWER($1)", payload.email.strip())
    elif payload.employee_no:
        user_row = await conn.fetchrow("SELECT user_id, status FROM users WHERE LOWER(employee_no) = LOWER($1)", payload.employee_no.strip())

    if not user_row or user_row["status"] != "ACTIVE":
        uid_for_log = user_row["user_id"] if user_row else None
        await _record_login_event(conn, uid_for_log, "FAILED_LOGIN", client_ip, False)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials or inactive user account.")

    target_uid = user_row["user_id"]
    profile = await _fetch_user_profile(conn, target_uid)
    if not profile:
        await _record_login_event(conn, target_uid, "FAILED_LOGIN", client_ip, False)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Active user profile not found.")

    if payload.require_mfa or payload.mfa_code is not None:
        valid_codes = {generate_totp_code(target_uid, -1), generate_totp_code(target_uid, 0), generate_totp_code(target_uid, 1)}
        if not payload.mfa_code or payload.mfa_code.strip() not in valid_codes:
            await _record_login_event(conn, target_uid, "MFA_FAILED", client_ip, False)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired MFA verification code.")

    token = create_session_token(target_uid, profile.get("role_codes", []))
    event_id = await _record_login_event(conn, target_uid, "LOGIN", client_ip, True)
    await AuditService.record(
        conn, "SESSION", target_uid, "LOGIN", user_id=target_uid,
        new_val={"login_event_id": event_id, "mfa_verified": bool(payload.mfa_code)},
        ip_address=client_ip, user_agent=request.headers.get("User-Agent")
    )
    response.set_cookie(
        key="recrm_session",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.SESSION_TTL_SECONDS,
    )
    return ResponseEnvelope(
        data={
            "token": token,
            "token_type": "Bearer",
            "expires_in": settings.SESSION_TTL_SECONDS,
            "login_event_id": event_id,
            "user": profile,
        },
        meta=BaseMeta(),
    )


@router.post("/auth/switch-user", response_model=ResponseEnvelope[Dict[str, Any]])
async def switch_user_session(
    payload: AuthSwitchUserIn,
    request: Request,
    response: Response,
    conn: asyncpg.Connection = Depends(get_db),
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    profile = await _fetch_user_profile(conn, payload.user_id.strip())
    if not profile:
        await _record_login_event(conn, None, "FAILED_LOGIN", client_ip, False)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found or inactive.")

    target_uid = profile["user_id"]
    token = create_session_token(target_uid, profile.get("role_codes", []))
    event_id = await _record_login_event(conn, target_uid, "SWITCH_USER", client_ip, True)
    await AuditService.record(
        conn, "SESSION", target_uid, "SWITCH_USER", user_id=target_uid,
        new_val={"login_event_id": event_id}, ip_address=client_ip, user_agent=request.headers.get("User-Agent")
    )
    response.set_cookie(
        key="recrm_session",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.SESSION_TTL_SECONDS,
    )
    return ResponseEnvelope(
        data={
            "token": token,
            "token_type": "Bearer",
            "expires_in": settings.SESSION_TTL_SECONDS,
            "login_event_id": event_id,
            "user": profile,
        },
        meta=BaseMeta(),
    )


@router.post("/auth/logout", response_model=ResponseEnvelope[Dict[str, Any]])
async def logout_session(
    request: Request,
    response: Response,
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
    conn: asyncpg.Connection = Depends(get_db),
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    uid = current_actor_id.get() or x_user_id
    if uid == "GUEST":
        uid = None
    if uid:
        exists = await conn.fetchval("SELECT 1 FROM users WHERE user_id = $1", uid)
        if not exists:
            uid = None
    event_id = await _record_login_event(conn, uid, "LOGOUT", client_ip, True)
    if uid:
        await AuditService.record(
            conn, "SESSION", uid, "LOGOUT", user_id=uid,
            new_val={"login_event_id": event_id}, ip_address=client_ip, user_agent=request.headers.get("User-Agent")
        )
    response.delete_cookie("recrm_session")
    return ResponseEnvelope(
        data={"logged_out": True, "user_id": uid, "login_event_id": event_id},
        meta=BaseMeta(),
    )

@router.get("/auth/users", response_model=ResponseEnvelope[List[Dict[str, Any]]])
async def list_available_auth_users(conn: asyncpg.Connection = Depends(get_db)):
    rows = await conn.fetch(
        """
        SELECT 
            u.user_id,
            u.employee_no,
            u.full_name,
            u.email,
            u.mobile,
            u.status,
            u.branch_id,
            b.name AS branch_name,
            b.branch_code AS branch_code,
            array_remove(array_agg(DISTINCT r.name), NULL) as role_names,
            array_remove(array_agg(DISTINCT r.role_code), NULL) as roles
        FROM users u
        LEFT JOIN branches b ON u.branch_id = b.branch_id
        LEFT JOIN user_roles ur ON u.user_id = ur.user_id
        LEFT JOIN roles r ON ur.role_id = r.role_id
        WHERE u.status = 'ACTIVE'
        GROUP BY u.user_id, u.employee_no, u.full_name, u.email, u.mobile, u.status, u.branch_id, b.name, b.branch_code
        ORDER BY CASE WHEN u.user_id = 'user-51' THEN 0 ELSE 1 END, b.branch_code, u.full_name
        """
    )
    result = []
    for r in rows:
        d = dict(r)
        d["effective_scope"] = resolve_user_data_scope(d.get("roles") or [])
        result.append(d)
    return ResponseEnvelope(data=result, meta=BaseMeta())
