# PROJECT_STATE.md — Master Architecture State & Completed Execution Record

**Platform:** Real Estate CRM & Property Management Platform (`RECRM`)  
**Last Updated:** 2026-12-27  
**Mode:** Full-Stack Implementation Completed & Verified (**62 test suites / 320+ passing tests** on isolated `redb`)  
**Specification Baseline:** `Docs/REQUIREMENTS.md`, `Docs/ARCHITECTURE.md`, `Docs/DATABASE.md` (**63 relational tables & 47 sequences**), `Docs/API.md` (**319 API operations across 242 REST paths**), `Docs/UI.md`, and `AGENTS.md`

---

## 1. Current Architecture Summary

### 1.1 Technology Stack
- **Backend Runtime & Framework:** Python 3.12 / 3.14, FastAPI (`>=0.115`), Uvicorn ASGI server, Pydantic v2 (`>=2.8`), `pydantic-settings`.
- **Database & Driver:** PostgreSQL 16+ accessed directly via parameterized SQL over an asynchronous `asyncpg` connection pool (`min_size=2`, `max_size=20`, `command_timeout=60`), with `@retry_on_deadlock` retry protection and per-request `app.current_user_id` session context propagation.
- **Frontend Stack:** Zero-build, modular Vanilla JavaScript (ES6+), semantic HTML5, and CSS3 served statically at `/ui` by FastAPI (`StaticFiles`). Bilingual Arabic (`RTL`) / English (`LTR`) UI with locally bundled `Cairo` and `Tajawal` fonts (`src/ui/fonts/`), global cross-entity search omnibar, unified operational alert bell, 10-domain report & CSV hub, and `<768px` responsive mobile layout rules.
- **Automated Testing:** `pytest` + `pytest-asyncio` + FastAPI `TestClient` (**62 test files, 320+ passing test cases, 0 failures**).

### 1.2 Folder & Module Conventions
```text
RECRM/
├── .env                              # Active runtime DB config (targets re_db; secrets excluded from VCS)
├── AGENTS.md                         # Mandatory DB isolation & field runbook governance rules
├── PROJECT_STATE.md                  # Master architecture state & completed vertical-slice record
├── Docs/                             # Core SRS & baseline specs (REQUIREMENTS, ARCHITECTURE, DATABASE, API, UI)
├── docs/                             # Detailed developer, dashboard, PMC & marketing reference guides (00..19)
├── scripts/
│   ├── sync_test_database.py         # Clones re_db -> redb safely
│   ├── verify_tasks_ui_modules.py    # Guards modular JS integrity across src/ui/js/tasks/01..08.js
│   ├── migrate_composite_indexes.py  # Idempotent composite index & numeric precision migration (re_db + redb)
│   └── backup_and_verify_dr.py       # PostgreSQL pg_dump schema & DR integrity verifier
├── src/
│   ├── backend/
│   │   ├── run.py                    # Uvicorn launcher
│   │   └── app/
│   │       ├── main.py               # FastAPI app, advisory-locked workers, favicon routes, rate limiter & routers
│   │       ├── config.py             # Pydantic Settings (DB, HMAC auth/webhook keys, CORS, rate limits)
│   │       ├── database.py           # asyncpg pool, get_db() actor propagation, get_next_id(), @retry_on_deadlock
│   │       ├── integrations/         # Pluggable external & Saudi regulatory adapters (ZATCA, Ejar, REGA/Wathq)
│   │       ├── routers/              # Domain & integration routers mounted under /api/v1 (319 operations)
│   │       ├── schemas/              # Pydantic v2 envelopes, stdlib multipart parser & domain models
│   │       └── services/
│   │           ├── audit_service.py        # Unified AuditService writing actor/IP/UA diffs to audit_logs
│   │           ├── calculation_service.py  # Weighted matching, Saudi RETT/VAT/brokerage & ROI math
│   │           ├── document_templates.py   # Printable A4 HTML/PDF legal, PMC, handover & marketing templates (51 doc types)
│   │           ├── pmc_scope_service.py    # Hierarchical PMC Project/Building/Unit scope & auto-inclusion engine
│   │           ├── workflow_engine.py      # Metadata-driven state machine (110 templates incl. 7-stage TASK_MKT_*)
│   │           ├── xlsx_service.py         # Native Excel (.xlsx) & CSV domain report exporter
│   │           └── workflow/               # Domain-focused facades (lead_intake, sales_lifecycle, leasing_pm, sla_governance)
│   └── ui/                           # 12 operational HTML portals + SVG brand logo + shared & modular JS
│       ├── favicon.svg               # Official RE CRM vector brand emblem across browser tabs & 12 portal headers
│       ├── common.js                 # RECRM.api, Bearer/X-User-ID headers, global search/bell/reports omnibar
│       ├── user_session.js           # Signed session login/switch/logout controller & RBAC navbar/page guard
│       ├── js/tasks/01..08.js        # 8 isolated JS modules powering tasks.html (table, SOP, matching, docs, marketing, DD, completion, modals)
│       └── index.html, customers.html, leads.html, properties.html, listings.html,
│           sales.html, finance.html, management.html, tasks.html, documents.html,
│           campaigns.html, admin.html
└── tests/
    ├── conftest.py                   # Hard safety gate blocking pytest unless DB_NAME == 'redb'
    └── test_*.py                     # 62 integration, security, regulatory, PMC, marketing & multi-unit test suites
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
| **TASK-19** | Hierarchical PMC scope (`PROJECT`/`BUILDING`/`UNITS` + `auto_include_future_units`), semantic floors & owner inheritance | ✅ **DONE** | `tests/test_pmc_hierarchy_and_inheritance.py` |
| **TASK-20** | Multi-Deed (`asset_deeds`) & Co-Ownership/POA (`asset_ownerships`) registries + active legal docs & media inheritance | ✅ **DONE** | `tests/test_asset_deeds_ownerships_and_docs.py` |
| **TASK-21** | Multi-Unit Bundle Listings (`listing_units`), dynamic remaining-units pricing & Campaign-linked Lead Intake | ✅ **DONE** | `tests/test_multi_unit_listings_and_campaign_leads.py` |
| **TASK-22** | 7-Stage Marketing Campaign & Finance Workflow (`TASK_MKT_*` 1/7..7/7), idempotent ad contracts, AP/AR billing & True Agency Net P&L | ✅ **DONE** | `tests/test_marketing_workflow_and_pnl.py` |
| **TASK-23** | Modularized `tasks.html` into 8 isolated JS modules (`src/ui/js/tasks/01..08.js`) + vector RE CRM brand logo (`favicon.svg`) | ✅ **DONE** | `scripts/verify_tasks_ui_modules.py` |
| **TASK-24** | Manager-routed `TASK_LEAD_ASSIGN` fix, Multi-Unit Single-Contract Tenancy, Post-Viewing Subset Selection (`TASK_VIEWING_REPORT`), `TASK_CONTRACT_HANDOVER` & `TASK_COMMISSION_SETTLEMENT` | ✅ **DONE** | `tests/test_multi_unit_single_contract_tenancy.py` |
| **TASK-25** | Non-campaign unit/building/project legal & PMC document inheritance in task execution modal | ✅ **DONE** | `tests/test_workflow_documents_and_decision_support.py` |
| **TASK-26** | Executive Dashboard multi-unit deduplication, 5 category views (`PMC`, `Marketing`, `Executive P&L/Inventory`), SVG gauges & zero horizontal scroll + Guides (`docs/18`, `docs/19`) | ✅ **DONE** | `tests/test_dashboard_executive_and_multiunit_dedup.py` |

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
