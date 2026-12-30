# 00. Project Overview: RECRM Platform
### نظرة عامة على النظام — مكتب معاذ خضر النمري للخدمات العقارية

---

## 1. What is RECRM?

**RECRM** is a specialized real estate software platform created for real estate brokerages, facility management firms, and property investment offices operating in the Kingdom of Saudi Arabia. 

In everyday terms, real estate companies have to keep track of hundreds of moving pieces:
- People calling in looking to rent an apartment or buy a villa.
- Property owners listing their buildings and commercial spaces.
- Viewing appointments where agents show properties to prospects.
- Reservation deposits (`عربون`) that must be held securely under strict government rules.
- Government-mandated taxes, such as the Real Estate Transaction Tax (**RETT** / ضريبة التصرفات العقارية) and Value Added Tax (**VAT**).
- Tenancy contracts registered according to the national **Ejar** (إيجار) framework.
- Ongoing property management: rent collection, plumbing/electrical maintenance tickets, and sending earnings to property owners.

Before RECRM, brokerages typically relied on Excel spreadsheets, paper forms, and WhatsApp messages. This led to lost leads, double-booked units, missed rent collections, and non-compliance with Saudi real estate laws. 

**RECRM solves this by giving every employee a single, unified digital office** where every action—from an incoming lead to the final bank deposit—is tracked, audited, and governed by automated business rules.

---

## 2. Who Uses RECRM?

RECRM is designed for several distinct job roles within a real estate office:

| Role | Title in Arabic | Primary Responsibilities in RECRM |
|---|---|---|
| **System Administrator** | مدير النظام التقني | Manages system configuration, creates user accounts, monitors audit logs, and handles data security. |
| **General Manager** | المدير العام | Reviews company-wide KPIs, overall sales performance, financial revenue, and branch-by-branch conversion rates. |
| **Branch Sales Manager** | مدير مبيعات الفرع | Oversees a team of agents in a specific city/branch, reassigns overdue tasks, and approves commercial offers. |
| **Sales Agent** | وسيط مبيعات | Manages purchase and investment inquiries, conducts property tours, negotiates offers, and locks unit reservations. |
| **Leasing Agent** | وسيط تأجير | Matches tenants with rental apartments/shops, drafts tenancy agreements, and coordinates move-in dates. |
| **Property & Facility Manager** | مدير الأملاك والمرافق | Oversees managed buildings, logs tenant maintenance tickets, assigns repair work orders to vendors, and tracks unit handovers. |
| **Accountant** | محاسب مالي | Issues official ZATCA tax invoices, tracks SADA/bank receipt vouchers, calculates broker commissions, and executes yield distributions. |
| **Document Controller** | مسؤول الأرشفة والوثائق | Audits electronic title deeds, verifies seller disclosure forms, reviews Taqeem valuation reports, and clears contracts. |
| **Marketing Specialist** | أخصائي تسويق | Launches property ad campaigns on social media and portals, monitors campaign ROI, and tracks lead acquisition channels. |
| **Auditor / Compliance Officer** | مراقب الامتثال والحوكمة | Has read-only global access to verify adherence to Saudi Real Estate General Authority (REGA) regulations and tax compliance. |

---

## 3. Existing Modules (The 12 Portals)

The application frontend is organized into 12 dedicated, single-page portals accessible from the unified top navigation bar:

```
[1. Dashboard]  [2. Customers 360]  [3. Leads]     [4. Properties]  [5. Sales Pipeline]  [6. Finance]
[7. Management] [8. Tasks & SOPs]   [9. Documents] [10. Campaigns]  [11. Listings]       [12. Admin]
```

1. **Dashboard & Executive Intelligence (`index.html`)**: Live summary metrics, executive category switcher (Sales & Leasing, Property Management PMC, Marketing Campaigns & Listings P&L, Executive Managerial/Inventory/Financial P&L Analytics), geometric SVG gauges, multi-unit deal explorer, operational calendar, financial dues ledger, and 360° lead history without horizontal scrollbars.
2. **Customers 360 (`customers.html`)**: Complete buyer/tenant/landlord/developer profiles (individual & corporate with authorized signatory fields and customer bank/IBAN accounts), 10-tab 360° explorer, anti-duplication logic, and interaction timelines.
3. **Leads Management (`leads.html`)**: Tracks incoming prospective clients, campaign & listing attribution on intake, automatic branch-manager routing (`TASK_LEAD_ASSIGN` 15-min SLA) followed by initial contact SLA timers (30 minutes), and purpose-based qualifications.
4. **Properties & Inventory (`properties.html`)**: Hierarchical catalog of Projects, Buildings, and Units (including standalone units and semantic Basement/Ground/Floor/Annex numbering), automatic owner/media/legal-document inheritance, multi-deed (`asset_deeds`) & multi-owner/POA (`asset_ownerships`) registries, and active legal documents vault.
5. **Sales Pipeline & Deals (`sales.html`)**: Interactive Kanban board (Qualified ➔ Viewing ➔ Offer ➔ Reservation ➔ Contract ➔ Won / Lost) supporting single-unit and multi-unit deals, post-viewing unit subset selection, 48h reservation timers, and gated cancellation controls.
6. **Finance & Contracts (`finance.html`)**: Billing engine managing 2.5% brokerage fees, 15% VAT, 5% RETT notices, multi-installment contract payment schedules, marketing vendor AP & owner AR invoices, receipt vouchers, and audited agent commission payouts (`TASK_COMMISSION_SETTLEMENT`).
7. **Property & Facility Management (`management.html`)**: Hierarchical PMC contracts (`PROJECT`, `BUILDING`, or `UNITS` scope with `auto_include_future_units`), single- and multi-unit commercial/residential tenancies, automated installment schedules, maintenance tickets, contractor work orders, and periodic owner yield payouts.
8. **Tasks, Activities & SOPs (`tasks.html` + `src/ui/js/tasks/01..08.js`)**: Modular 8-script action center displaying assigned tasks across Brokerage, Investment, Property Management, and the 7-Stage Marketing Campaign workflow, with decision-support unit/document panels, smart reopen/undo, and communication logs.
9. **Documents & Files (`documents.html`)**: Binary & generated HTML/PDF document vault across 51 official Saudi document types (deeds, POA, PMC contracts, Ejar/sale contracts, handover protocols, advertising media contracts, REGA FAL authorizations, campaign execution orders) with SHA-256 hashes, versioning, and access audit logs.
10. **Marketing & Campaigns (`campaigns.html`)**: Full campaign lifecycle with 7-stage guided workflow (`TASK_MKT_*`), REGA FAL ad permit tracking, idempotent ad contracts, vendor AP & owner AR billing, lead/event attribution tabs, and True Agency Net Marketing P&L (Brokerage + PMC + Owner Ad Rev − Ad Spend − Broker Commissions).
11. **Property Listings (`listings.html`)**: Syndication portal supporting single-unit, multi-unit bundle (`MULTI_UNIT`), building, and project listings with inherited photo/floor-plan galleries, dynamic available-units pricing on partial leasing, and automatic pausing upon full lease/sale.
12. **Admin & Governance (`admin.html`)**: System user management, RBAC permissions matrix, 6 reference catalogs CRUD, branch configurations, and before/after JSON diff security audit log viewer.

---

## 4. Current Implementation Status

### A. Fully Implemented & Verified Capabilities (`IMPLEMENTED`)
- **Core Workflow Engine**: Metadata-driven state machine governing **110 workflow templates** (`64 TASK` blueprints + `46 ACTIVITY` templates), including Brokerage, Multi-Unit Leasing, Investment Due Diligence, Gated Cancellation, and the **7-Stage Guided Marketing Campaign & Finance Workflow (`TASK_MKT_DEFINE_SCOPE` 1/7 through `TASK_MKT_CLOSE_SETTLE` 7/7)**.
- **Hierarchical Property Management (PMC) & Multi-Unit Single-Contract Leasing**: Full support for managing entire projects (`managed_projects`), entire buildings (`managed_buildings`), or individual units (`managed_units`) with `auto_include_future_units`, multi-unit site viewings (`viewing_units`), post-viewing subset selection (`TASK_VIEWING_REPORT`), unified multi-unit tenancy contracts (`tenancy_units`, `contract_units`), automated broker handover (`TASK_CONTRACT_HANDOVER`), and audited broker commission disbursement (`TASK_COMMISSION_SETTLEMENT`).
- **Multi-Deed, Co-Ownership & Hierarchical Inheritance**: Support for multiple electronic deeds/RER registry deeds (`asset_deeds`), multiple owners & Sharia Powers of Attorney (`asset_ownerships`), and automatic inheritance of ownership, photos/floor plans (`property_media`), and active legal documents from Projects and Buildings down to Units, Listings, and Task execution modals.
- **Marketing True Agency P&L & AP/AR Billing Integration**: Idempotent Saudi advertising contracts (`ADVERTISING_MEDIA_CONTRACT`, `REGA_AD_AUTHORIZATION`, `CAMPAIGN_EXECUTION_ORDER`), vendor payable (`AP`) and owner receivable (`AR`) invoice generation, hard financial clearance gating before ad launch, multi-unit bundle listings with dynamic remaining-unit pricing, and net agency profit calculation across Brokerage + PMC + Ad funding.
- **Purpose-Based Qualification & Branch-Manager Routing**: Automatic routing of unassigned/city leads to the Branch Manager via `TASK_LEAD_ASSIGN` (15m SLA), then forking into **RENT**, **BUY**, or **INVESTMENT** pipelines.
- **Smart Reopen & Undo**: Capability to undo an accidentally completed task, safely rolling back untouched downstream viewings, subset selections, or child tasks.
- **Concurrency Locking & Advisory-Locked Background Workers**: Row-level locking (`SELECT ... FOR UPDATE`) on unit reservations plus PostgreSQL advisory locks (`pg_try_advisory_lock`) on reservation-expiry and SLA-escalation workers.
- **Gated Deal & Task Cancellation**: Structured cancellation workflow spawning `TASK_DEAL_FINANCIAL_SETTLEMENT` and `TASK_DEAL_INVENTORY_RELEASE` when liabilities exist.
- **Saudi Real Estate Math & Statutory Compliance**: Earnest deposit cap (`<= 5%`), brokerage fee cap (`<= 2.5%`), `15%` VAT, `5%` RETT on sales, gross/net yields, NOI, Cap Rate, Cash-on-Cash Return, and CapEx technical defect adjustments.
- **Bilingual & Modular Interface**: Native Arabic (RTL) and English (LTR) across all 12 portals with SVG brand identity (`favicon.svg`), zero-horizontal-scroll executive dashboard, and 8 modular task scripts (`src/ui/js/tasks/01..08.js`).
- **Strict Dual-Database Automated Verification**: **62 automated Pytest suites (320+ integration tests)** running exclusively on isolated test database `redb` while keeping live operational database `re_db` clean (`AGENTS.md`).

### B. Partially Implemented Capabilities (`PARTIALLY IMPLEMENTED`)
- **ZATCA E-Invoicing**: Generates standard ZATCA-compliant tax invoice layouts, line items, and QR codes; however, direct API integration with the ZATCA Fatoora Phase 2 portal is currently simulated locally.
- **Ejar Platform Integration**: Tenancy agreements, payment frequencies, and unit terms conform to Ejar standards, but contract pushing is handled via internal workflows rather than a live government REST webhook.
- **Communications Feed**: In-app telephone, WhatsApp, and email interactions are logged and tracked internally; live telephony gateway integration (e.g. Twilio/Unifonic) is not yet wired to live telecoms.

### C. Missing Capabilities Identified During Review (`NOT IMPLEMENTED`)
- **Native Mobile Application**: The system is fully responsive for mobile browsers, but there is no dedicated iOS or Android Swift/Kotlin app.
- **Direct Online Card Checkout**: The system issues invoices and records bank transfers, cash receipts, and SADA references, but does not yet integrate an embedded card checkout widget (Mada/Visa/ApplePay) for end-customers.
- **Automated Property Portal Syndication**: Property listings can be prepared and exported, but automatic bidirectional API syndication with third-party portals (Aqar, Bayut) is not yet active.

---

## 5. Main Technologies at a Glance

```text
[ Client Browser ]
        │  Pure HTML5 / CSS3 / Vanilla JS (Cairo & Tajawal Fonts)
        │  Fetch API with JSON Envelopes & X-User-ID Session Headers
        ▼
[ FastAPI Application (Python 3.14 / 3.12) ]
        │  Uvicorn ASGI Server (Port 8000)
        │  Pydantic Schemas & Request Validation
        │  WorkflowEngine & CalculationService
        ▼
[ asyncpg Native Driver ]
        │  Async Connection Pool (2 to 20 connections)
        ▼
[ PostgreSQL Database (re_db / isolated test clone redb) ]
        63 Relational Tables & 47 Sequences | 319 API Operations
```

---

## 6. High-Level Architecture

RECRM follows an **Asynchronous Monolithic Service Architecture**:
1. **Frontend Layer**: Built without heavyweight frameworks (zero React/Vue/Node.js dependencies). Each of the 12 portals is an independent HTML file that loads shared styles and libraries (`common.js`, `user_session.js`). This ensures zero build time, instantaneous loading, and effortless debugging.
2. **API & Business Layer**: Built with **FastAPI**. Requests are validated using **Pydantic** schemas, authenticated using an **RBAC session resolver**, and processed by dedicated domain services (`WorkflowEngine`, `CalculationService`, `DocumentTemplates`).
3. **Data Layer**: Powered by **PostgreSQL** accessed directly via **asyncpg**. RECRM avoids traditional ORM overhead (like Django ORM or Hibernate) in favor of high-performance parameterized SQL queries, explicit transaction boundaries, and PostgreSQL-level sequences.

---

## 7. Important Limitations for Beginners to Know

1. **Authentication Mechanism**: Currently, user authentication is managed via an `X-User-ID` HTTP header passed by the frontend rather than encrypted JWT tokens or HTTP-only cookies. While ideal for local office intranet development and testing, production public deployment will require adding JWT/OAuth2 tokens.
2. **Document Storage**: Generated documents (invoices, reports, contracts) are generated on the fly as clean, printable HTML and logged in database tables (`documents`, `document_access_log`). They are not currently uploaded to external cloud object storage (such as AWS S3).
3. **Background Tasks**: Scheduled jobs (such as the 60-second reservation expiry worker) run as an in-process `asyncio.create_task` inside the FastAPI lifespan rather than a separate distributed queue like Celery or Redis. This makes deployment simple on a single server, but requires a single instance of the background worker.

