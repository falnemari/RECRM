# Database Developer Guide

> **Audience**: Database administrators, backend engineers, and data engineers.  
> **Scope**: Schema architecture, **63 relational tables**, **47 sequences**, dual-database isolation (`re_db` vs `redb`), primary key conventions, concurrency control, and transactional maintenance scripts in PostgreSQL.

---

## 1. Database Architecture, Engine Overview & Dual-DB Isolation

RECRM uses **PostgreSQL 16+** as its primary relational store with a strict **Dual-Database Boundary (`AGENTS.md`)**:
- **`re_db` (Live Operational Database)**: Configured in `.env` (`DB_NAME=re_db`) exclusively for live browser UI operations. Automated tests are strictly prohibited from writing to `re_db`.
- **`redb` (Dedicated Test & Simulation Database)**: Enforced by `tests/conftest.py` for all `pytest` suites and automated scenario runs. Can be synchronized cleanly as an exact clone of `re_db` anytime via `.venv/bin/python3 scripts/sync_test_database.py`.

```
+-----------------------------------------------------------------------------------------+
|                          PostgreSQL Engine (re_db / test clone redb)                    |
|                                                                                         |
|   +-----------------------+    +-----------------------+    +-----------------------+   |
|   | 63 Base Tables        |    | 47 Primary Sequences  |    | Constraints & Indexes |   |
|   | - Pure Relational     |    | - seq_{table}_id      |    | - Foreign Keys (FK)   |   |
|   | - Normalized (3NF)    |    | - Human-readable IDs  |    | - Composite Indexes   |   |
|   | - Native JSON/JSONB   |    |   e.g. customer-101   |    | - Advisory Locks      |   |
|   +-----------------------+    +-----------------------+    +-----------------------+   |
+-----------------------------------------------------------------------------------------+
```

### Connection Configuration (`.env`)
```ini
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=********
DB_NAME=re_db
```

---

## 2. Complete Catalog of the 63 Tables

The **63 tables** in `re_db` are organized into 9 functional domains:

### Domain 1: System, Authentication & Organization (7 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `organizations` | `organization_id` | Top-level corporate brokerage entity. |
| `branches` | `branch_id` | Physical branches (Riyadh, Jeddah, Eastern/Dammam, Makkah, Madinah). |
| `users` | `user_id` | Staff accounts, email, phone, branch assignment, manager hierarchy, status. |
| `roles` | `role_id` | System roles (`SYS_ADMIN`, `GENERAL_MANAGER`, `BRANCH_MANAGER`, `SALES_AGENT`, `LEASING_AGENT`, `PROPERTY_MANAGER`, `ACCOUNTANT`, `MARKETING`, `LEGAL`, `AUDITOR`). |
| `permissions` | `permission_id` | Granular permission keys (`LEAD_WRITE`, `PAYMENT_APPROVE`, `PM_WRITE`, etc.). |
| `user_roles` | Composite (`user_id`, `role_id`) | Many-to-many junction mapping users to roles. |
| `role_permissions` | Composite (`role_id`, `permission_id`) | Many-to-many junction mapping roles to permissions. |

### Domain 2: Security, Auditing & Access Logs (4 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `audit_logs` | `audit_id` | Application security log tracking actor, IP, User-Agent, and before/after JSON diffs. |
| `database_audit_logs` | `db_audit_id` | Row-level PostgreSQL trigger audit ledger linked via `app.current_user_id`. |
| `login_events` | `login_id` | Records sign-in, user-switch, logout, and MFA events with timestamps & IP. |
| `document_access_log` | `access_id` | Compliance ledger tracking who uploaded, viewed, or downloaded confidential deeds/contracts. |

### Domain 3: Customers & Identification (1 Table)
| Table Name | Primary Key | Description |
|---|---|---|
| `customers` | `customer_id` | Individual & corporate (`COMPANY`) profiles, authorized signatory first/last name, National ID/Iqama/CR, `bank_name` & `bank_iban`, and AML risk tier. |

### Domain 4: Lead Intake & Discovery (6 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `leads` | `lead_id` | Inbound inquiries (`BUY`/`RENT`/`INVESTMENT`), project/building/unit target, budget, SLA timestamps. |
| `lead_sources` | `source_id` | Attribution channels (`Marketing Campaign`, Portal, WhatsApp, Walk-in, Referral). |
| `lead_notes` | `note_id` | Timestamped broker notes with authenticated actor attribution. |
| `lead_events` | `event_id` | Granular marketing & funnel interaction stream (ad click, call, viewing, offer, contract). |
| `lead_units` | Composite (`lead_id`, `unit_id`) | Single or multiple candidate inventory units linked to a lead. |
| `loss_reasons` | `loss_reason_id` | Structured taxonomy of why a lead or opportunity was lost/cancelled. |

### Domain 5: Property Portfolio, Multi-Deeds, Co-Ownership & Syndication Listings (11 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `cities` | `city_id` | Saudi municipalities linked to regional branches. |
| `projects` | `project_id` | Master developments distinguishing `developer_customer_id` from `owner_customer_id`, total areas & specs. |
| `buildings` | `building_id` | Towers/plazas/buildings (under a project or standalone) with inherited/explicit owner, floors & specs. |
| `units` | `unit_id` | Sellable/leasable units (inside a building, under a project, or standalone) with semantic `floor_no` (`-1` Basement, `0` Ground, `1..N`, Annex), `area_sqm`, `asking_price`, `rent_price`, and `status`. |
| `unit_status_history` | `history_id` | Full state transition audit trail (`AVAILABLE` -> `RESERVED` -> `RENTED` / `SOLD`). |
| `property_types` | `property_type_id` | Standardized categories (Apartments, Villas, Offices, Medical Clinics, Retail/Malls, Warehouses). |
| `property_media` | `media_id` | Photos & architectural floor plans at Project, Building, or Unit level with `SHA-256` deduplication and downward inheritance. |
| `asset_deeds` | `deed_id` | Multi-deed & RER registry deed records per Project/Building/Unit with statutory REGA disclosures (mortgages, liens, disputes, easements), unified with `documents`. |
| `asset_ownerships` | `ownership_id` | Co-ownership fractional shares (`ownership_share_percent`) and notarized Sharia Power of Attorney (`POA`) representatives per asset. |
| `listings` | `listing_id` | REGA-compliant ads supporting `UNIT`, `MULTI_UNIT`, `BUILDING`, or `PROJECT` scope, `campaign_id`, and `price_override`. |
| `listing_units` | Composite (`listing_id`, `unit_id`) | Junction table linking multi-unit bundle listings to their constituent inventory units for dynamic remaining-availability pricing. |

### Domain 6: Sales/Leasing Negotiations, Multi-Unit Viewings & Contracts (8 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `opportunities` | `opportunity_id` | Qualified deals tracking monetary value, pipeline stage, and assigned broker. |
| `opportunity_units` | Composite (`opportunity_id`, `unit_id`) | Units negotiated under a deal (automatically narrowed on post-viewing subset selection). |
| `viewings` | `viewing_id` | Scheduled site tour appointments with inspection outcomes and key/access notes. |
| `viewing_units` | Composite (`viewing_id`, `unit_id`) | Preserves the full set of units inspected during a multi-unit site visit. |
| `offers` | `offer_id` | Formal financial purchase/lease offers and counter-offers with validity dates. |
| `reservations` | `reservation_id` | 48-hour concurrency-locked reservations with earnest deposit (`Araboun <= 5%`) tracking. |
| `contracts` | `contract_id` | Executed `SALE` and `RENT` legal contracts with multi-installment schedule metadata. |
| `contract_units` | Composite (`contract_id`, `unit_id`) | Maps single or multiple units (`allocated_value`, `is_primary`) to a unified contract. |

### Domain 7: Financial Ledger, AP/AR Invoicing & Commissions (5 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `invoices` | `invoice_id` | ZATCA AR customer/owner tax invoices (`direction='AR'`) and Marketing Vendor payable invoices (`direction='AP'`, linked via `campaign_id` & `vendor_id`). |
| `payments` | `payment_id` | Scheduled sales contract installment milestones and verified receipt vouchers. |
| `commissions` | `commission_id` | Broker commission audit & disbursement ledger (`gross_deal_value`, `gross_brokerage_amount`, `net_commission_base`, `amount`, `status`). |
| `owner_yield_distributions` | `distribution_id` | Periodic landlord payout statements reconciling collected rent minus PMC fees (+15% VAT), maintenance deductions, and carried-forward deficits. |
| `rent_collections` | `rent_collection_id` | Periodic Ejar rent installment ledger tracking due dates, collections, and arrears. |

### Domain 8: Hierarchical Property Management, Multi-Unit Tenancies & Facility Ops (10 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `management_contracts` | `management_contract_id` | PMC agreements with `management_scope` (`PROJECT`/`BUILDING`/`UNITS`), `fee_type` (`PERCENTAGE`/`FIXED`), `fee_rate`, `auto_include_future_units`, and `billing_cycle`. |
| `managed_projects` | Composite (`management_contract_id`, `project_id`) | Projects under active full-project PMC administration (`auto_include_children`). |
| `managed_buildings` | Composite (`management_contract_id`, `building_id`) | Buildings under active whole-building PMC administration (`auto_include_units`). |
| `managed_units` | Composite (`management_contract_id`, `unit_id`) | Individual or hierarchy-synced units under active PMC administration. |
| `tenancies` | `tenancy_id` | Active/expired residential & commercial lease agreements linked to `lead_id` & `opportunity_id`. |
| `tenancy_units` | Composite (`tenancy_id`, `unit_id`) | Maps multiple units (`unit_rent_amount`, `sort_order`) into a single unified tenancy contract. |
| `maintenance_tickets` | `ticket_id` | Maintenance requests scoped to Unit, Building, or Project with priority & SLA deadlines. |
| `maintenance_work_orders` | `work_order_id` | Vendor repair orders tracking `quoted_amount`, `approved_amount`, `vat_amount`, `total_amount`, `cost_bearer`, and `settlement_distribution_id`. |
| `vendors` | `vendor_id` | Approved maintenance contractors and advertising/media agencies/portals. |
| `investment_due_diligence_reports` | `report_id` | Technical & commercial investment inspection audits (9 subsystems CapEx, NOI, Cap Rate). |

### Domain 9: Tasks, 110 Workflow Templates, Document Vault & Marketing Campaigns (11 Tables)
| Table Name | Primary Key | Description |
|---|---|---|
| `activities` | `activity_id` | Immutable operational timeline logs across leads, opportunities, contracts, and campaigns. |
| `activity_types` | `activity_type_id` | Standardized activity catalog (`PHONE_CALL`, `VIEWING`, `CONTRACT_SIGNED`, etc.). |
| `communications` | `communication_id` | Inbound/outbound WhatsApp, SMS, email, and call logs. |
| `internal_task_pings` | `ping_id` | Non-destructive internal staff reminder pings with downward manager CC and proof archiving. |
| `tasks` | `task_id` | Operational tasks across deals and campaigns (`campaign_id`), SLA due dates, and completion payloads. |
| `workflow_templates` | `template_id` | **110 workflow blueprints** (`64 TASK` + `46 ACTIVITY`) with `outcome_transitions` JSON state machine (including `TASK_MKT_*` 1/7..7/7). |
| `workflow_sop_guidance` | `template_id` | Bilingual step-by-step SOP execution roadmaps, mandatory rules, and sample notes. |
| `documents` | `document_id` | Legal & financial document vault supporting project/building/unit/contract/campaign links, binary SHA-256 storage, and printable HTML/PDF templates. |
| `document_types` | `document_type_id` | **51 official Saudi document categories** (deeds, POA, PMC, Ejar, ZATCA invoices, handover protocols, ad contracts, REGA FAL permits). |
| `campaigns` | `campaign_id` | Marketing campaigns linked to owner/PMC/project/building/vendor, funding source (`AGENCY`/`OWNER`/`SHARED`), payment terms, REGA ad license, and `actual_spend`. |
| `campaign_leads` | Composite (`campaign_id`, `lead_id`) | Attribution ledger linking captured leads and `listing_id` conversions/deal values to campaigns. |

---

## 3. Sequence Mechanism & ID Conventions

RECRM uses 45 PostgreSQL sequences named `seq_{table_name}_id` to create clean, human-readable primary keys.

```sql
-- Sequence definition example
CREATE SEQUENCE IF NOT EXISTS seq_customers_id START WITH 100 INCREMENT BY 1;
CREATE SEQUENCE IF NOT EXISTS seq_leads_id START WITH 100 INCREMENT BY 1;
CREATE SEQUENCE IF NOT EXISTS seq_units_id START WITH 100 INCREMENT BY 1;
CREATE SEQUENCE IF NOT EXISTS seq_invoices_id START WITH 100 INCREMENT BY 1;
```

### Prefix Convention Matrix:
| Entity | Sequence Name | Generated ID Format | Example |
|---|---|---|---|
| Customer | `seq_customers_id` | `cust-{val}` | `cust-102` |
| Lead | `seq_leads_id` | `lead-{val}` | `lead-184` |
| Unit | `seq_units_id` | `unit-{val}` | `unit-502` |
| Opportunity | `seq_opportunities_id` | `opp-{val}` | `opp-31` |
| Reservation | `seq_reservations_id` | `res-{val}` | `res-15` |
| Contract | `seq_contracts_id` | `cnt-{val}` | `cnt-8` |
| Invoice | `seq_invoices_id` | `inv-{val}` | `inv-44` |
| Payment | `seq_payments_id` | `pay-{val}` | `pay-91` |
| Task | `seq_tasks_id` | `task-{val}` | `task-612` |
| Maintenance Ticket | `seq_maintenance_tickets_id` | `tkt-{val}` | `tkt-27` |

---

## 4. Concurrency Control & Row Locking

### The Double-Booking Prevention Pattern
To prevent two agents from reserving the same unit simultaneously:

```sql
-- Step 1: Open Transaction
BEGIN;

-- Step 2: Lock the exact row against concurrent modification
SELECT unit_id, status, price 
FROM units 
WHERE unit_id = 'unit-105' 
FOR UPDATE;

-- Step 3: Validate unit availability inside the lock
-- If status != 'AVAILABLE', ROLLBACK and reject request with HTTP 409 Conflict.

-- Step 4: Update status atomically
UPDATE units 
SET status = 'RESERVED', updated_at = NOW() 
WHERE unit_id = 'unit-105';

-- Step 5: Insert reservation record
INSERT INTO reservations (reservation_id, unit_id, lead_id, expires_at, status)
VALUES ('res-12', 'unit-105', 'lead-40', NOW() + INTERVAL '48 hours', 'ACTIVE');

-- Step 6: Commit and release lock
COMMIT;
```

---

## 5. Core Entity-Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ LEADS : creates
    CUSTOMERS ||--o{ OPPORTUNITIES : engages_in
    CUSTOMERS ||--o{ INVOICES : billed_to
    
    LEADS ||--o| OPPORTUNITIES : qualifies_into
    LEADS ||--o{ TASKS : spawns
    
    UNITS ||--o{ OPPORTUNITY_UNITS : selected_in
    OPPORTUNITIES ||--o{ OPPORTUNITY_UNITS : includes
    
    OPPORTUNITIES ||--o| RESERVATIONS : locks_unit_with
    RESERVATIONS ||--o| CONTRACTS : finalizes_into
    CONTRACTS ||--o{ INVOICES : generates
    
    INVOICES ||--o{ PAYMENTS : pays
    INVOICES ||--o{ COMMISSIONS : triggers
    
    UNITS ||--o{ TENANCIES : leased_under
    TENANCIES ||--o{ MAINTENANCE_TICKETS : reports
    MAINTENANCE_TICKETS ||--o{ MAINTENANCE_WORK_ORDERS : resolves_with
```

---

## 6. Database Reset & Maintenance Scripts

### Reset Database Script
To rebuild the entire database and reseed initial reference data, users, and properties:

```bash
# Set PYTHONPATH and execute reset script
PYTHONPATH=src/backend .venv/bin/python src/backend/scripts/reset_database.py
```

> [!CAUTION]
> Running `reset_database.py` drops and recreates all 54 tables. **All transactional data, leads, deals, and audit records will be permanently erased.** Run only in development or test environments.

### Checking Table Integrity via CLI
```bash
# Run quick verification test
PYTHONPATH=src/backend .venv/bin/python -c "
import asyncio, asyncpg
from app.config import settings

async def check():
    conn = await asyncpg.connect(
        host=settings.DB_HOST, port=settings.DB_PORT,
        user=settings.DB_USER, password=settings.DB_PASSWORD,
        database=settings.DB_NAME
    )
    count = await conn.fetchval('SELECT count(*) FROM information_schema.tables WHERE table_schema = \'public\'')
    print(f'Verified: {count} tables present in re_db.')
    await conn.close()

asyncio.run(check())
"
```

