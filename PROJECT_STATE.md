# PROJECT_STATE.md — Master Architecture State & Completed Execution Record

**Platform:** Real Estate CRM & Property Management Platform (`RECRM`)  
**Last Updated:** 2026-12-07  
**Mode:** Full-Stack Implementation Completed & Verified (`301 passed` on `redb`)  
**Specification Baseline:** `Docs/REQUIREMENTS.md`, `Docs/ARCHITECTURE.md`, `Docs/DATABASE.md` (47-table baseline + 8 workflow/finance extensions = 55 tables), `Docs/API.md`, `Docs/UI.md`, and `AGENTS.md`

---

## 1. Current Architecture Summary

### 1.1 Technology Stack
- **Backend Runtime & Framework:** Python 3.12 / 3.14, FastAPI (`>=0.115`), Uvicorn ASGI server, Pydantic v2 (`>=2.8`), `pydantic-settings`.
- **Database & Driver:** PostgreSQL 16+ accessed directly via parameterized SQL over an asynchronous `asyncpg` connection pool (`min_size=2`, `max_size=20`, `command_timeout=60`), with `@retry_on_deadlock` retry protection and per-request `app.current_user_id` session context propagation.
- **Frontend Stack:** Zero-build, modular Vanilla JavaScript (ES6+), semantic HTML5, and CSS3 served statically at `/ui` by FastAPI (`StaticFiles`). Bilingual Arabic (`RTL`) / English (`LTR`) UI with locally bundled `Cairo` and `Tajawal` fonts (`src/ui/fonts/`), global cross-entity search omnibar, unified operational alert bell, 10-domain report & CSV hub, and `<768px` responsive mobile layout rules.
- **Automated Testing:** `pytest` + `pytest-asyncio` + FastAPI `TestClient` (**49 test files, 301 passing test cases, 0 failures**).

### 1.2 Folder & Module Conventions
```text
RECRM/
├── .env                              # Active runtime DB config (targets re_db; secrets excluded from VCS)
├── AGENTS.md                         # Mandatory DB isolation & field runbook governance rules
├── PROJECT_STATE.md                  # Master architecture state & completed vertical-slice record
├── Docs/                             # Core SRS & baseline specs (REQUIREMENTS, ARCHITECTURE, DATABASE, API, UI)
├── docs/                             # Detailed developer & code-review reference guides (00..17)
├── scripts/
│   ├── sync_test_database.py         # Clones re_db -> redb safely
│   ├── migrate_composite_indexes.py  # Idempotent composite index & numeric precision migration (re_db + redb)
│   └── backup_and_verify_dr.py       # PostgreSQL pg_dump schema & 55-table DR integrity verifier
├── src/
│   ├── backend/
│   │   ├── run.py                    # Uvicorn launcher
│   │   └── app/
│   │       ├── main.py               # FastAPI app, advisory-locked workers, rate limiter, ErrorEnvelope & routers
│   │       ├── config.py             # Pydantic Settings (DB, HMAC auth/webhook keys, CORS, rate limits)
│   │       ├── database.py           # asyncpg pool, get_db() actor propagation, get_next_id(), @retry_on_deadlock
│   │       ├── integrations/         # Pluggable external & Saudi regulatory adapters
│   │       │   ├── base.py           # Retry/backoff base, IdempotencyStore, HMAC verifier, WA/SMS/Email adapters
│   │       │   └── saudi.py          # ZATCA Phase 2 (UBL 2.1 XML + TLV QR), Ejar sync, REGA/Wathq FAL & deed
│   │       ├── routers/              # Domain & integration routers mounted under /api/v1
│   │       │   ├── auth.py, admin.py (incl. rbac_alias_router), reference.py, customers.py, leads.py,
│   │       │   ├── properties.py, listings.py, sales.py, finance.py, management.py,
│   │       │   ├── communications.py, documents.py, marketing.py, reports.py (incl. global_ux_router),
│   │       │   ├── calculations.py, investment.py, webhooks.py (incl. saudi_router)
│   │       ├── schemas/              # Pydantic v2 envelopes, stdlib multipart parser & domain models
│   │       └── services/
│   │           ├── audit_service.py        # Unified AuditService writing actor/IP/UA diffs to audit_logs
│   │           ├── calculation_service.py  # Weighted matching, Saudi RETT/VAT/brokerage & ROI math
│   │           ├── document_templates.py   # 27 printable A4 HTML legal/financial templates
│   │           ├── workflow_engine.py      # Metadata-driven state machine, SLA & reservation workers
│   │           └── workflow/               # Domain-focused facades (lead_intake, sales_lifecycle, leasing_pm, sla_governance)
│   └── ui/                           # 12 operational HTML portals + 2 shared JS controllers
│       ├── common.js                 # RECRM.api, Bearer/X-User-ID headers, global search/bell/reports omnibar & mobile CSS
│       ├── user_session.js           # Signed session login/switch/logout controller & RBAC navbar/page guard
│       └── index.html, customers.html, leads.html, properties.html, listings.html,
│           sales.html, finance.html, management.html, tasks.html, documents.html,
│           campaigns.html, admin.html
└── tests/
    ├── conftest.py                   # Hard safety gate blocking pytest unless DB_NAME == 'redb'
    └── test_*.py                     # 49 integration, security, regulatory & workflow test suites (301 passed)
```

### 1.3 Authentication, Session, Audit & RBAC Scoping Flow
- **Signed Stateless Session Tokens (`auth.py`, `main.py`):** `POST /api/v1/auth/login`, `POST /api/v1/auth/switch-user`, and `POST /api/v1/auth/logout` issue/invalidate HMAC-SHA256 stateless Bearer/cookie tokens (`AUTH_SECRET_KEY`), enforce optional TOTP MFA verification for privileged roles, and record `LOGIN`, `SWITCH_USER`, `LOGOUT`, `FAILED_LOGIN`, and `MFA_FAILED` in `login_events`. Backward-compatible `X-User-ID` support is preserved for internal scripts and tests.
- **Unified Governance & Audit Trail (`audit_service.py`):** `AuditService.record(...)` writes actor, organization, entity type/ID, before/after JSON diffs, client IP, and User-Agent into `audit_logs`, while `get_db()` sets `app.current_user_id` for PostgreSQL row-level audit triggers.
- **Data-Scope Isolation:** `GLOBAL`, `BRANCH`, `TEAM` (recursive `manager_user_id` CTE), and `OWN` scoping enforced across domain routers.

### 1.4 Database Connection, Advisory-Locked Workers & Strict Isolation
- **Multi-Worker Concurrency Safety (`main.py`):** `reservation_expiry_worker()` and `sla_escalation_worker()` acquire session-scoped `pg_try_advisory_lock(9048101 / 9048102)` before executing and release via `pg_advisory_unlock` in `finally:` blocks.
- **Dual-Database Boundary (`AGENTS.md` — STRICTLY ENFORCED):**
  - `re_db` (`.env` default): Live user operational UI database (untouched by automated test data).
  - `redb`: Dedicated automated test database enforced by `tests/conftest.py`.

---

## 2. Completed Prioritized Vertical-Slice Backlog (`TASK-00` – `TASK-18`)

| Task ID | Vertical Slice | Status | Verification Suite |
| :--- | :--- | :---: | :--- |
| **TASK-00** | Customer `bank_name` & `bank_iban` CRUD, receipt & owner-payout auto-fill | ✅ **DONE** | `tests/test_customer_bank_accounts.py` |
| **TASK-01** | Standardized `ErrorEnvelope` (`code`, `message`, `request_id`, `fields`) & `X-Request-ID` | ✅ **DONE** | `tests/test_health_and_security.py` |
| **TASK-02** | 6 composite performance indexes, `NUMERIC(14,4)` fixed PMC fee width & `@retry_on_deadlock` | ✅ **DONE** | `tests/test_health_and_security.py` |
| **TASK-03** | Unified `AuditService` (`audit_logs`) + Admin filters & JSON Before/After Diff modal | ✅ **DONE** | `tests/test_audit_auth_and_reference_admin.py` |
| **TASK-04** | Signed HMAC session tokens, TOTP MFA check, logout & `login_events` persistence | ✅ **DONE** | `tests/test_audit_auth_and_reference_admin.py` |
| **TASK-05** | Granular RBAC sub-routes & 6 Reference Catalogs CRUD + Tab 7 in `admin.html` | ✅ **DONE** | `tests/test_audit_auth_and_reference_admin.py` |
| **TASK-06** | Fixed `unit_status_history` columns, `PUT/PATCH` status audit, `/units/search` & timeline UI | ✅ **DONE** | `tests/test_unit_history_media_and_listings.py` |
| **TASK-07** | Multipart `property_media` upload/SHA-256 dedup/delete, standalone listing join fix & gallery UI | ✅ **DONE** | `tests/test_unit_history_media_and_listings.py` |
| **TASK-08** | Accurate `lead_notes` actor attribution, `/leads/{id}/assign`, `/deduplicate/check` & Notes modal | ✅ **DONE** | `tests/test_crm_notes_c360_and_documents.py` |
| **TASK-09** | Full 10-section `Customer360Out` API + role-gated audit history & 10-tab explorer in `customers.html` | ✅ **DONE** | `tests/test_crm_notes_c360_and_documents.py` |
| **TASK-10** | Real binary vault uploads, SHA-256 hashes, `/documents/{id}/versions` & HMAC-signed downloads | ✅ **DONE** | `tests/test_crm_notes_c360_and_documents.py` |
| **TASK-11** | Vendor `PATCH`, Work Order `PATCH`/approve/complete auto-ticket resolution & `management.html` UI | ✅ **DONE** | `tests/test_pm_portfolio_workorders_and_contracts.py` |
| **TASK-12** | PMC detail/`PATCH`, individual unit & whole-building portfolio link/unlink APIs & modal | ✅ **DONE** | `tests/test_pm_portfolio_workorders_and_contracts.py` |
| **TASK-13** | Atomic `POST /reservations/{id}/release`, `PATCH /contracts/{id}` & idempotent payment/commission sub-routes | ✅ **DONE** | `tests/test_pm_portfolio_workorders_and_contracts.py` |
| **TASK-14** | All 10 filtered domain report endpoints (`/reports/*`) with JSON & UTF-8 CSV export | ✅ **DONE** | `tests/test_reports_search_and_alerts.py` |
| **TASK-15** | Global `/api/v1/search`, `/api/v1/notifications/alerts` omnibar & `<768px` mobile responsive rules | ✅ **DONE** | `tests/test_reports_search_and_alerts.py` |
| **TASK-16** | Retry/idempotency adapter base, `429` rate limiter, WA/SMS/Email dispatchers & HMAC `/webhooks/*` | ✅ **DONE** | `tests/test_integrations_webhooks_and_saudi_adapters.py` |
| **TASK-17** | Saudi sandbox adapters: ZATCA Phase 2 (UBL 2.1 XML + TLV QR), Ejar sync & REGA/Wathq FAL verify + UI | ✅ **DONE** | `tests/test_integrations_webhooks_and_saudi_adapters.py` |
| **TASK-18** | PostgreSQL advisory locks on workers, modular `services/workflow/` facades & `backup_and_verify_dr.py` | ✅ **DONE** | Full suite (`301 passed`) |

---

## 3. Coding Rules for This Repo

1. **Database Isolation (`AGENTS.md` Rule #1 — STRICT):**
   - `re_db` is exclusively for live user UI operations. **Never** run `pytest` or synthetic test inserts against `re_db`.
   - All automated tests run exclusively against `redb` (`DB_NAME=redb .venv/bin/pytest tests/ -q`), enforced by `tests/conftest.py`.
2. **Schema Fidelity & Multipart Handling:**
   - Preserve sequential `VARCHAR` IDs via `await get_next_id(conn, "<table_name>", "<prefix>")`.
   - Use `parse_multipart_form_body` from `app.schemas.common` for multipart file uploads rather than FastAPI `UploadFile`/`Form` so zero extra runtime dependencies are required.
3. **Concurrency, Audit & Security:**
   - Wrap multi-table mutations in `async with conn.transaction():`, lock contested rows with `SELECT ... FOR UPDATE`, record `unit_status_history` on every unit status transition, and log mutations via `AuditService.record(...)`.
4. **Saudi Real Estate Regulatory Compliance (`AGENTS.md` Rule #2):**
   - Preserve statutory caps: Earnest deposit `<= 5%` in sales (Art. 15), brokerage commission `<= 2.5%` (Art. 19), `15%` VAT on brokerage fees, and `5%` RETT on sales (exempt on leases).
