# Bellad Accounts V3 — Vehicle Billing Application (System Design)

Production full-stack architecture and engineering specification for migrating **Bellad Accounts V3** from Google AppSheet (`Bellad Accounts V3_Schema_Full_2026-12-02.json`: **29 tables**, **125 automations** — 87 active, 38 disabled) into a high-concurrency, production web platform built with **Next.js**, **FastAPI**, and **Supabase PostgreSQL**.

> **Visual Diagrams:** Open [docs/system-design.drawio](./docs/system-design.drawio) in [app.diagrams.net](https://app.diagrams.net/) or the VS Code Draw.io extension for interactive multi-tab diagrams (**Architecture**, **VIN-to-Billing Lifecycle Flow**, and **Normalized Database ERD**).  
> **Agent & Developer Rules:** See [AGENTS.md](./AGENTS.md) for strict coding, database, transaction, and security conventions.

---

## Table of Contents
1. [Why Migrate from AppSheet?](#1-why-migrate-from-appsheet)
2. [Production Tech Stack](#2-production-tech-stack)
3. [System Architecture & Flow Structure](#3-system-architecture--flow-structure)
4. [How It Works (Core Mechanics)](#4-how-it-works-core-mechanics)
5. [Functionality & Features](#5-functionality--features)
6. [Database Design (Supabase PostgreSQL)](#6-database-design-supabase-postgresql)
7. [REST API Specification (FastAPI)](#7-rest-api-specification-fastapi)
8. [Automation Migration (125 Bots → Transactions & Python Workers)](#8-automation-migration-125-bots--transactions--python-workers)
9. [Security, Auditability & Production Readiness](#9-security-auditability--production-readiness)
10. [Repository Structure & Getting Started](#10-repository-structure--getting-started)

---

## 1. Why Migrate from AppSheet?

Analysis of `Bellad Accounts V3_Schema_Full_2026-12-02.json` reveals the exact root causes of loading and performance bottlenecks:
- **Client-side full-table syncs:** AppSheet syncs all **29 tables** to the browser/device, including 11 UI/navigation/filter/sync sheets (`Home Page`, `Welcome`, `Welcome Menu`, `Sub Menu`, `Filter`, `Filter Revinue`, `Stock Filter`, `Sales Dashboard`, `Revinue Dashboard`, `Sync`, `_Per User Settings`).
- **Massive monolithic sheets:** `VIN order form` has **199 columns** and `Tally Billing Master` has **185 columns**, forcing AppSheet to recalculate heavy virtual columns and formulas on every sync.
- **Chained bot latency:** **125 automations** (122 Change-triggered, 3 Scheduled) execute sequential cross-sheet updates, rollups, and external webhooks (`WhatsApp API`, `Ather Realbooks`, `BG/BT APIs`), causing race conditions, sync delays, and UI freezes.

---

## 2. Production Tech Stack

| Layer | Technology | Production Rationale |
| :--- | :--- | :--- |
| **Frontend** | **Next.js (App Router) + React + TypeScript + Tailwind CSS** | Server-side rendering, fast route transitions, strict typing, role-based UI views, and zero full-table client syncs. |
| **Client State & Tables** | **TanStack Query + TanStack Table + Zod** | Server-state caching, paginated/virtualized grids, URL-synced filters (replaces `Filter*` sheets), and client-side form validation. |
| **Backend API** | **Python 3.12+ / FastAPI + Pydantic v2** | High-performance async REST API, strict request/response schema validation, explicit state-machine enforcement, RBAC middleware, and auto-generated OpenAPI/Swagger (`/docs`). |
| **ORM & Migrations** | **SQLAlchemy 2.0 (Async) + `asyncpg` + Alembic** | Explicit async ACID transactions, row-level locking (`SELECT ... FOR UPDATE`), and version-controlled PostgreSQL migrations. |
| **Primary Database** | **Supabase PostgreSQL 16** (with Supavisor Pooling) | Managed PostgreSQL with ACID transactions, strict foreign keys, composite indexes, materialized views for dashboards, and connection pooling. |
| **Cache & Job Queue** | **Redis + ARQ / Celery** (Python Async Workers) | Replaces AppSheet bots with reliable background workers, exponential backoff retries, dead-letter queues (DLQ), repeatable cron jobs, and dashboard caching. |
| **Auth & Security** | **PyJWT + Argon2id (`pwdlib` / `passlib`)** | Salted Argon2id password hashes, short-lived JWT access tokens + HttpOnly refresh cookies, and Firm/Brand/Branch RBAC. |
| **Realtime Updates** | **FastAPI WebSockets / SSE** via **Redis Pub/Sub** | Powers live `Audit Chat`, `Tally Billing Chat`, bulk import progress streams, and instant billing status updates without manual sync. |
| **File & Document Storage** | **Supabase Storage** (Private Buckets + Signed URLs) | Stores `Order form Supporting Documents`, Aadhar/BH Passing docs, DMS Gate Passes, and purchase invoice scans via short-lived signed URLs (never stored as blobs in PostgreSQL). |
| **Observability** | **structlog + OpenTelemetry + Sentry + Prometheus/Grafana** | JSON structured logging with request/trace IDs, slow-query monitoring, worker failure alerting, and API latency metrics. |

---

## 3. System Architecture & Flow Structure

### High-Level Architecture

```mermaid
flowchart LR
    U[Staff / Accounts / Sales / Admins] --> FE[Next.js Web App<br/>App Router + TS + TanStack Query]
    FE -->|HTTPS / JWT + REST / WS| API[FastAPI Backend<br/>RBAC + Pydantic v2 + State Machine]

    subgraph Core Domain Routers
        API --> S1[Purchases & Inventory]
        API --> S2[VIN Orders & KYC]
        API --> S3[Tally Billing & Receipts]
        API --> S4[Audit, Unfreeze & Chat]
        API --> S5[Analytics & Dashboards]
    end

    S1 & S2 & S3 & S4 -->|Async ACID + Supavisor| DB[(Supabase PostgreSQL 16)]
    S5 -->|Materialized Views| DB
    S5 <-->|Cache / PubSub| RD[(Redis)]
    S1 & S2 -->|Signed Upload/Download URLs| ST[(Supabase Storage<br/>Private Buckets)]

    S1 & S3 -->|Transactional Outbox| RD
    RD -->|ARQ / Celery| W1[Bulk Import Worker<br/>CSV / Excel Streaming]
    RD -->|ARQ / Celery| W2[WhatsApp Worker<br/>Delivery & Insu Alerts]
    RD -->|ARQ / Celery| W3[ERP Sync Worker<br/>Realbooks / Tally / BG / BT]
    RD -->|Cron Schedule| W4[Scheduled Worker<br/>Targets, Aging & Audit]
```

### End-to-End VIN-to-Billing Flow Structure

```mermaid
stateDiagram-v2
    [*] --> IN_STOCK : Purchase Master + Invoice Child Records (or Mass Upload)
    IN_STOCK --> STOCK_TRANSFER : Stock Transfer Requisition (Branch/Yard Move)
    STOCK_TRANSFER --> IN_STOCK : Received at Destination Branch
    IN_STOCK --> ORDER_DRAFT : VIN order form created + Docs + Offers/Packages
    ORDER_DRAFT --> ORDER_VERIFIED : BM/BH Verified + Supporting Docs Complete
    ORDER_VERIFIED --> SENT_FOR_BILLING : Send for Billing (Record Frozen + Logged)
    SENT_FOR_BILLING --> CORRECTION_REQUESTED : Order for Correction / Unfreeze Approved
    CORRECTION_REQUESTED --> SENT_FOR_BILLING : Re-submitted after Edit
    SENT_FOR_BILLING --> BILLED : Tally Billing Master + Acc Approval
    BILLED --> RECEIPT_POSTED : Tally Receipt + Atomic Credited Rollups
    RECEIPT_POSTED --> DELIVERED : PR Done -> Async WhatsApp + ERP Sync
    ORDER_DRAFT --> CANCELLED : VIN Cancelled -> VIN Released to Stock
    ORDER_VERIFIED --> CANCELLED : VIN Cancelled -> VIN Released to Stock
```

---

## 4. How It Works (Core Mechanics)

1. **Zero Full-Table Syncs (Paginated Server Queries):**
   - Next.js fetches only the active page (`25–50` rows) filtered by `branch`, `brand`, `status`, or `vin_number` via indexed PostgreSQL queries.
   - Replaces AppSheet's `Home Page`, `Sub Menu`, `Filter`, `Filter Revinue`, and `Stock Filter` sheets with Next.js App Router routes and URL query parameters.
2. **Atomic State Machine in FastAPI (No Broken Statuses):**
   - When a user clicks **Send for Billing**, FastAPI executes a single ACID PostgreSQL transaction (`async with session.begin():`) with `SELECT ... FOR UPDATE` row locking that:
     1. Validates required KYC/docs (`order_documents`, `bm_bh_verified = true`).
     2. Updates `vin_orders.billing_status` and locks the record (`is_frozen = true`).
     3. Creates/links the `tally_billings` entry.
     4. Writes an immutable entry to `log_masters` / `log_histories`.
     5. Inserts an event into `outbox_events` for downstream worker dispatch.
3. **Freeze & Unfreeze Governance:**
   - Once `is_frozen = true`, FastAPI rejects direct edits to locked order/pricing fields with `403 Forbidden` / `409 Conflict`.
   - Staff submit an `unfreeze_requests` record specifying `columns_name`, `purpose`, and `remarks`. Only authorized Accounts/Admin roles can approve, temporarily unlocking only the requested fields and recording `processed_by` + `processed_at`.
4. **Transactional Outbox for External Integrations:**
   - Slow third-party calls (`WhatsApp Business API`, `Ather Realbooks`, `BG API`, `BT API`, `Propack Bot`, `EBW Bot`) never run inside FastAPI HTTP handlers.
   - Python workers (ARQ/Celery) consume committed `outbox_events` via Redis, execute with deterministic idempotency keys (`order_id:event_type:version`), and retry with exponential backoff + Dead Letter Queue (DLQ).
5. **Pre-Computed Dashboards:**
   - `Sales Dashboard` and `Revinue Dashboard` query PostgreSQL views / materialized views cached in Redis (TTL 60s or invalidated on billing/receipt commit), rendering in **< 100ms**.

---

## 5. Functionality & Features

### Module Breakdown

| Module | Legacy AppSheet Tables | Production Features |
| :--- | :--- | :--- |
| **Purchase & Inwarding** | `Purchase Master`, `Invoice Child Records` | Vendor invoice entry, bulk Excel/CSV import (`Vin Purchase invoice import`, `Mass Upload`), VIN/Chassis/Engine/Motor/Battery/Charger/CNG cylinder tracking, tax breakup (`CGST`, `IGST`, `CESS`, `FAME`), hard-copy tracking, stock aging alerts. |
| **Inventory & Stock Transfer** | `Stock Transfer Requisition` | Inter-branch/yard VIN transfers (`From` → `Branch`), multi-VIN selection, DMS Gate Pass & DMS Invoice uploads (Supabase Storage), TCS copy tracking, branch & accounts approval workflow. |
| **VIN Orders & KYC** | `VIN order form`, `Order form Supporting Documents`, `Offer lists`, `Package lists` | Multi-step order creation, customer KYC (`Aadhar`, `BH Passing?`), financing & insurance tracking, add-ons/accessories, consumer offers & packages with credited-amount tracking, BM/BH verification. |
| **Tally Billing & Accounts** | `Tally Billing Master`, `Unfreeze` | Billing queue assignment (`Assign To`, `Assigned By`), accounts verification & approval (`Acc Approved By`), `Booking ID` / `Bulk PR ID`, freeze/unfreeze column-level control, billing status sync. |
| **Receipts & Reconciliation** | `Tally Receipt` | Multi-mode payment receipt capture (`Mode of payment`, `Receipt No`, `Amount`), automatic atomic rollup of `Total Amount Credited` across orders, offers, and packages, `Audit Recovery` flagging. |
| **Collaboration & Audit** | `Audit Chat`, `Tally Billing Chat`, `LOG Master`, `LOG History` | Real-time threaded comments per order/billing record via WebSockets/SSE, immutable field-level audit trail (`Who`, `What`, `When`, `Old -> New`). |
| **Targets & Analytics** | `Sales Target`, `Sales Dashboard`, `Revinue Dashboard` | Brand/Branch/OEM/Budget target tracking (`Availed`, `DMS Invoice Done`, `High Priority Balance`), real-time revenue, pending billing, and aging dashboards. |
| **Admin & Master Data** | `Users`, `Dropdown Source`, `Ops Source` | Multi-firm/brand/branch RBAC, role-based permissions (`Designation`, `Department`, `Control`), centralized dynamic dropdown management. |

### Role-Based Access Control (RBAC)
Enforced in FastAPI dependency middleware (`Firm`, `Brand`, `Branch`, `Sub Branch`, `Department`, `Designation`, `Control`):
- **Sales Executive / Branch User:** Create `VIN order form`, upload supporting docs, add offers/packages, request `Unfreeze`, view branch stock.
- **Branch Manager / Business Head (`BM/BH`):** Verify orders (`bm_bh_verified`), approve stock transfers, track branch `Sales Target`.
- **Accounts / Billing Executive:** Process `Tally Billing Master`, record `Tally Receipt`, approve purchase/transfer accounting, chat via `Tally Billing Chat`.
- **Auditor:** Review `Audit Chat`, `Audit Recovery`, `LOG Master` / `LOG History`, flag discrepancies.
- **Super Admin / Tech Head:** Manage `Users`, `Dropdown Source`, `Ops Source`, approve `Unfreeze`, monitor DLQ/webhook health.

---

## 6. Database Design (Supabase PostgreSQL)

### Supabase Connection & Security Architecture
- **Connection Pooling (Supavisor):**
  - **FastAPI Runtime:** Connects via Supabase Transaction Pooler (`port 6543`) using `asyncpg` with prepared statement caching disabled (`statement_cache_size=0`) for PgBouncer/Supavisor compatibility.
  - **Alembic Migrations & Workers:** Connect via Supabase Session/Direct connection (`port 5432`) for DDL locks and long-running batch jobs.
- **API-First Access Control (No Direct PostgREST Bypass):**
  - Because all state transitions, freeze checks, and financial rollups must pass through FastAPI's ACID service layer, Supabase's public Data API (`anon` / `authenticated` roles) is locked down with restrictive RLS policies. FastAPI connects using a dedicated backend database role.

### AppSheet-to-PostgreSQL Table Mapping

The 29 AppSheet sheets map to **18 normalized PostgreSQL tables** (plus split 1:1 extension tables for the 199-col and 185-col sheets), while **11 AppSheet UI/Filter/Sync sheets are eliminated**:

#### Core Relational Tables
1. **`users`** *(from `Users` — 29 cols)*: `id`, `login_id` (unique), `email` (unique), `password_hash`, `first_name`, `last_name`, `contact_number`, `designation`, `department`, `control_level`, `firm`, `brand`, `branch`, `sub_branch`, `location`, `name_in_dms`, `is_active`, `created_at`, `updated_at`.
2. **`purchase_masters`** *(from `Purchase Master` — 31 cols)*: `id`, `invoice_no`, `invoice_date`, `invoice_amount`, `vendor_name`, `brand`, `branch`, `firm`, `department`, `material_received_date`, `hard_copies_received`, `tally_accounted_date`, `invoice_scan_path`, `accounts_submit`, `correction_done`, `final_status`, `remarks`, `accounts_remarks`.
3. **`invoice_child_records`** *(from `Invoice Child Records` — 56 cols)*: `id`, `purchase_id` (FK → `purchase_masters.id`), `vin_number` (unique/indexed), `chassis_no`, `engine_motor_no`, `battery_no`, `charger_no`, `cng_cylinder_no`, `cng_serial_no`, `cng_approval_no`, `fuel_type`, `colour`, `current_location`, `branch`, `brand`, `cgst`, `igst`, `cess`, `fame`, `discount`, `freight_others`, `grand_total`, `billing_status`, `stock_status`.
4. **`stock_transfers`** *(from `Stock Transfer Requisition` — 31 cols)*: `id`, `requisition_type`, `from_branch`, `to_branch`, `brand`, `prepared_by` (FK → `users.id`), `branch_status`, `final_status`, `dms_gate_pass_path`, `dms_invoice_path`, `sales_tax_invoice_path`, `tcs_copy_path`, `account_ref_no`, `accounted_date`, `account_updated_by`.
5. **`stock_transfer_items`** *(replaces comma-separated `Selected VIN List`)*: `id`, `transfer_id` (FK → `stock_transfers.id`), `vin_child_id` (FK → `invoice_child_records.id`).
6. **`vin_orders`** *(normalized from `VIN order form` — 199 cols)*:
   - Core table: `id`, `order_no`, `vin_child_id` (FK), `vin_number` (indexed), `created_by` (FK → `users.id`), `branch`, `brand`, `customer_name`, `co_name`, `address_1`, `address_2`, `aadhar_last4` *(masked/encrypted)*, `account_type`, `accessories_amount`, `balance_amount`, `bm_bh_verified`, `bm_bh_approved_at`, `automate_billing`, `billing_status`, `is_frozen`, `created_at`, `updated_at`.
   - Split 1:1 extension tables (to avoid 199-column bloat):
     - **`vin_order_financing`**: loan/hypothecation, bank/BG/BT details, down payment.
     - **`vin_order_insurance`**: insurance provider, policy type (`With/Without Insu`), premium.
     - **`vin_order_delivery`**: PR status, delivery date, gate pass, registration/BH passing flags.
7. **`order_documents`** *(from `Order form Supporting Documents` — 8 cols)*: `id`, `order_id` (FK → `vin_orders.id`), `doc_type`, `storage_path` *(Supabase Storage key)*, `file_name`, `uploaded_by`, `created_at`.
8. **`offer_lists`** *(from `Offer lists` — 8 cols)*: `id`, `order_id` (FK → `vin_orders.id`), `consumer_offer`, `offer_amount`, `credited_amount`, `remarks`, `updated_at`.
9. **`package_lists`** *(from `Package lists` — 8 cols)*: `id`, `order_id` (FK → `vin_orders.id`), `package_name`, `package_amount`, `credited_amount`, `remarks`, `updated_at`.
10. **`tally_billings`** *(normalized from `Tally Billing Master` — 185 cols)*:
    - Core table: `id`, `order_id` (FK → `vin_orders.id`), `vin_child_id` (FK → `invoice_child_records.id`), `booking_id`, `bulk_pr_id`, `assigned_to` (FK → `users.id`), `assigned_by` (FK → `users.id`), `assigned_at`, `accounts_approval`, `acc_approved_by`, `accounts_approved_at`, `amount_collected_by_cx`, `balance_amount`, `branch_narration`, `updated_at`.
    - Split 1:1 extension tables:
      - **`tally_billing_taxes`**: GST, TCS, round-off, discount flags (`CSC`, `EMPS`, `MG 5%/40%`).
      - **`tally_billing_erp_sync`**: Realbooks voucher ID, Tally sync status, Propack/EBW status, last synced timestamp.
11. **`tally_receipts`** *(from `Tally Receipt` — 10 cols)*: `id`, `order_id` (FK → `vin_orders.id`), `receipt_no`, `receipt_date`, `mode_of_payment`, `amount`, `remarks`, `created_at`.
12. **`unfreeze_requests`** *(from `Unfreeze` — 17 cols)*: `id`, `order_id` (FK → `vin_orders.id`), `vin_number`, `columns_name` (JSONB), `purpose`, `remarks`, `status`, `requested_by` (FK), `requested_at`, `processed_by` (FK), `processed_at`, `freeze_timestamp`.
13. **`tally_billing_chats`** *(from `Tally Billing Chat` — 9 cols)*: `id`, `order_id` (FK), `billing_id` (FK), `sender_id` (FK), `message`, `created_at`.
14. **`audit_chats`** *(from `Audit Chat` — 9 cols)*: `id`, `billing_id` (FK → `tally_billings.id`), `sender_id` (FK), `message`, `created_at`.
15. **`log_masters`** & **`log_histories`** *(from `LOG Master` 15 cols & `LOG History` 6 cols)*: `id`, `user_id` (FK), `entity_type`, `entity_id`, `action`, `diff` (JSONB), `created_at`.
16. **`sales_targets`** *(from `Sales Target` — 13 cols)*: `id`, `branch`, `brand`, `start_date`, `end_date`, `budget_target`, `oem_target`, `dms_invoice_done`, `availed`, `high_priority_counts`, `high_priority_balance`.
17. **`dropdown_sources`** & **`ops_sources`** *(15 cols & 7 cols)*: Normalized lookup tables (`category`, `key`, `label`, `brand`, `branch`, `is_active`, `sort_order`).
18. **`outbox_events`** *(reliability table)*: `id`, `aggregate_type`, `aggregate_id`, `event_type`, `idempotency_key` (unique), `payload` (JSONB), `status`, `attempts`, `created_at`, `processed_at`.

#### Eliminated AppSheet Sheets (Moved to Next.js UI & SQL Queries)
- **Navigation UI:** `Home Page`, `Welcome`, `Welcome Menu`, `Sub Menu` → Next.js App Router pages & sidebar navigation.
- **Filter State:** `Filter`, `Filter Revinue`, `Stock Filter`, `_Per User Settings` → URL query parameters (`?branch=...&status=...&from=...`) & user preferences JSON.
- **Dashboards & Sync:** `Sales Dashboard`, `Revinue Dashboard`, `Sync` → Supabase PostgreSQL Materialized Views + Redis cache.

#### Essential Indexes
```sql
CREATE INDEX idx_icr_vin ON invoice_child_records (vin_number);
CREATE INDEX idx_icr_branch_status ON invoice_child_records (branch, billing_status);
CREATE INDEX idx_orders_vin ON vin_orders (vin_number);
CREATE INDEX idx_orders_branch_status_date ON vin_orders (branch, billing_status, created_at DESC);
CREATE INDEX idx_billing_order ON tally_billings (order_id);
CREATE INDEX idx_billing_assigned ON tally_billings (assigned_to, accounts_approval);
CREATE INDEX idx_receipts_order ON tally_receipts (order_id);
CREATE INDEX idx_outbox_pending ON outbox_events (status, created_at) WHERE status = 'PENDING';
```

---

## 7. REST API Specification (FastAPI)

Base URL: `/api/v1` (JSON payloads, Bearer JWT authentication, auto-documented at `/docs` and `/redoc`).

### Health & Observability
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health/live` | Liveness probe (FastAPI process responsive). |
| `GET` | `/health/ready` | Readiness probe (verifies Supabase PostgreSQL & Redis connectivity). |

### Auth & Users
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/auth/login` | Authenticate via `login_id`/`email` + password (Argon2id); returns access JWT + HttpOnly refresh cookie. |
| `POST` | `/auth/refresh` | Rotate refresh token and issue new short-lived access JWT. |
| `POST` | `/auth/logout` | Revoke refresh session and clear cookie. |
| `GET` | `/auth/me` | Current user profile, branch/brand scope, and permissions. |
| `GET` / `POST` / `PATCH` | `/users` | Admin user management (replaces `Users` sheet). |

### Purchases & VIN Inventory
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/purchases` | Paginated purchase invoices filtered by `branch`, `brand`, `status`, `date_from`, `date_to`. |
| `POST` | `/purchases` | Create purchase master + child VIN records inside one transaction. |
| `POST` | `/purchases/import` | Upload CSV/Excel; enqueues Python worker job (replaces `Vin Purchase invoice import` & `Mass Upload`). |
| `GET` | `/jobs/{job_id}` | Poll or SSE-stream bulk import progress & row validation errors. |
| `GET` | `/inventory/vins` | Searchable, paginated VIN stock with aging, location, and billing status. |

### Stock Transfers
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` / `POST` | `/stock-transfers` | List or create `Stock Transfer Requisition` with selected VINs. |
| `PATCH` | `/stock-transfers/{id}/approve` | Branch/Accounts approval; links DMS Gate Pass / Sales Tax Invoice uploaded via Supabase Storage signed URLs. |

### VIN Orders, Offers, Packages & Documents
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/orders` | Paginated orders with filters (`branch`, `brand`, `billing_status`, `vin_number`, `search`). |
| `POST` | `/orders` | Create `VIN order form` linked to an available VIN (`IN_STOCK`). |
| `GET` / `PATCH` | `/orders/{id}` | Get full normalized order details or update (blocked if `is_frozen = true`). |
| `POST` | `/orders/{id}/send-for-billing` | Atomic transition: validates docs, freezes order, creates `tally_billings`, logs audit, inserts outbox events. |
| `POST` | `/orders/{id}/cancel` | `VIN Cancelled` flow: cancels order, releases VIN back to stock, notifies billing. |
| `POST` | `/orders/{id}/offers` | Add/update `Offer lists` items. |
| `POST` | `/orders/{id}/packages` | Add/update `Package lists` items. |
| `POST` | `/orders/{id}/documents/presign` | Generate short-lived Supabase Storage signed upload/download URLs for supporting documents. |

### Tally Billing, Receipts & Unfreeze
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/billings` | Accounts billing queue filtered by `assigned_to`, `accounts_approval`, `branch`. |
| `PATCH` | `/billings/{id}/assign` | Assign billing executive (`Assign To`). |
| `PATCH` | `/billings/{id}/approve` | Accounts approval + enqueues async Realbooks/Tally/Propack/EBW sync. |
| `POST` | `/billings/{id}/correction` | `Order for correction` workflow returning order to branch with remarks. |
| `POST` | `/orders/{id}/receipts` | Record `Tally Receipt`; atomically updates credited totals & triggers BG/BT/WA async jobs. |
| `POST` | `/unfreeze-requests` | Request column-level unlock for a frozen order. |
| `PATCH` | `/unfreeze-requests/{id}/resolve` | Approve/reject unfreeze request (`processed_by`). |

### Collaboration, Audit, Config & Dashboards
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` / `POST` | `/orders/{id}/billing-chat` | Read/post `Tally Billing Chat` messages (broadcast via WebSocket/SSE). |
| `GET` / `POST` | `/billings/{id}/audit-chat` | Read/post `Audit Chat` messages. |
| `GET` | `/audit-logs` | Query immutable `LOG Master` & `LOG History` by entity, user, or date. |
| `GET` | `/dashboards/sales` | Aggregated `Sales Dashboard` + `Sales Target` metrics (Redis-cached). |
| `GET` | `/dashboards/revenue` | Aggregated `Revinue Dashboard` metrics (Redis-cached). |
| `GET` | `/config/dropdowns` | Cached `Dropdown Source` & `Ops Source` options. |

---

## 8. Automation Migration (125 Bots → Transactions & Python Workers)

In the AppSheet schema, there are **125 automations** (**87 active**, **38 disabled**; **122 change-triggered**, **3 scheduled**). Disabled bots are **not** migrated without explicit product owner confirmation. Active automations migrate cleanly into 4 buckets:

1. **Replaced by ACID SQLAlchemy Transactions (No Bots Needed):**
   - `Send for billing`, `Billing status to order form`, `Vin Status update from Order form`, `Vin Status update from Billing`, `VIN Cancelled`, `Order for correction triger to tally sheet`
   - `Update tally receipt to total amount credited`, `update package total amount credited`, `Update offer total amount credited`
2. **Replaced by Python Bulk Import Worker (`openpyxl` / `polars` + ARQ/Celery):**
   - `Vin Purchase invoice import`, `Mass Upload` (chunked streaming parser, batch `INSERT`, downloadable row-level validation error report).
3. **Replaced by Python Webhook & ERP Sync Workers (Outbox + Retries + DLQ):**
   - **WhatsApp Business API:** `WhatsApp API`, `WA Trigger With Insu BG`, `WA Trigger Without Insu BG`, `WA Trigger With Insu BT`, `WA Trigger Without Insu BT`, `WA API PR Done Delivery update TATA Group 2`, `WA API PR Done Delivery update Bellad Group 2`.
   - **Accounting / ERP Rules:** `Ather Realbooks*` rule engine (evaluating `Discount`, `CSC`, `EMPS`, `Round off` in deterministic Python rule functions instead of 10+ duplicate bots), `BG API Trigger on Tally Receipt`, `BT API Trigger on Tally Receipt`, `Propack Bot`, `EBW Bot`, `MG with Discount 5% / 40%`.
4. **Replaced by Scheduled Cron Jobs (ARQ / Celery Beat):**
   - Replaces the 3 scheduled AppSheet bots for `Sales Target` rollups, stock aging notifications, and `Audit Recovery` checks.

---

## 9. Security, Auditability & Production Readiness

- **Authentication & Credential Hygiene:** Migrate away from plaintext passwords in `Users`; hash with **Argon2id** (`pwdlib`/`argon2-cffi`), issue short-lived JWT access tokens + `HttpOnly; Secure; SameSite=Lax` refresh cookies, and enforce forced password reset on initial migration.
- **Backend RBAC & Freeze Enforcement:** Every FastAPI route enforces `Firm`, `Brand`, `Branch`, `Sub Branch`, and `Designation`/`Department` permissions via dependency injection. Frozen orders (`is_frozen = true`) reject mutations at the API layer unless an approved `unfreeze_requests` record exists.
- **PII & Document Protection:** Mask `Aadhar Card No` in list APIs (`XXXX-XXXX-1234`), encrypt sensitive IDs at rest, and serve all documents from **Supabase Storage** private buckets via short-lived (5-minute) signed URLs.
- **Rate Limiting & Input Hardening:** Apply Redis-backed rate limiting on `/auth/login`, `/purchases/import`, and external webhook endpoints; validate all payloads with strict Pydantic v2 models.
- **Data Migration Strategy (Google Sheets → Supabase PostgreSQL):**
  1. Export Google Sheets data to CSV/Parquet.
  2. Run a deterministic Python ETL pipeline (`apps/api/scripts/etl/`) that cleans duplicate/orphaned keys, splits `VIN order form` (199 cols) and `Tally Billing Master` (185 cols) into normalized PostgreSQL tables, and verifies row counts + financial totals (`INVOICE AMOUNT`, `Balance Amount`, `Amount Credited`).
  3. Run shadow read-only validation for 1 week before cutting over from AppSheet.

---

## 10. Repository Structure & Getting Started

Current planning artifacts in this repository:
- [Bellad Accounts V3_Schema_Full_2026-12-02.json](./Bellad%20Accounts%20V3_Schema_Full_2026-12-02.json) — Original AppSheet schema export.
- [docs/system-design.drawio](./docs/system-design.drawio) — Multi-tab Draw.io diagrams (Architecture, Lifecycle Flow, Normalized ERD).
- [AGENTS.md](./AGENTS.md) — Engineering & AI-agent rules for this project.
- [README.md](./README.md) — Full production system design documentation (this file).

Recommended monorepo layout for **Next.js + FastAPI + Supabase PostgreSQL**:

```text
vehicle-billing-app/
├── AGENTS.md
├── README.md
├── docs/
│   └── system-design.drawio
├── apps/
│   ├── web/                          # Next.js (App Router) + TypeScript + Tailwind + TanStack Query
│   │   ├── src/app/                  # Role-based routes (replaces Home/Welcome/Menu sheets)
│   │   ├── src/components/           # Data tables, forms, chat drawers, uploaders
│   │   ├── src/lib/                  # API client, Zod schemas, URL filter helpers
│   │   └── package.json
│   └── api/                          # FastAPI + SQLAlchemy 2.0 + Alembic + ARQ/Celery Workers
│       ├── app/
│       │   ├── core/                 # Config, security (Argon2id/JWT), RBAC, Supabase Storage, Redis
│       │   ├── db/                   # Async engine (Supavisor), models, base mixins
│       │   ├── domains/              # purchases, inventory, orders, billing, receipts, audit, integrations, analytics
│       │   ├── workers/              # ARQ/Celery tasks (bulk import, WhatsApp, Realbooks, BG/BT, cron)
│       │   └── main.py               # FastAPI app factory, lifespan, health checks
│       ├── alembic/                  # PostgreSQL schema migrations (run against port 5432)
│       ├── scripts/etl/              # AppSheet -> Supabase PostgreSQL ETL & verification scripts
│       ├── tests/                    # Pytest async integration tests (state machine, RBAC, rollups)
│       └── pyproject.toml
├── supabase/
│   ├── config.toml                   # Supabase CLI local dev config (Postgres + Storage)
│   └── migrations/                   # Storage bucket & RLS lockdown policies
└── docker-compose.yml                # Local Redis + optional local Postgres/Worker services
```

### Local Development Setup (Target Workflow)

1. **Database & Storage (Supabase):**
   - Link a Supabase project (`supabase link`) or start local Supabase (`supabase start`).
   - Configure `DATABASE_URL` (Transaction Pooler `6543` for FastAPI) and `DIRECT_DATABASE_URL` (`5432` for Alembic).
2. **Backend & Workers (`apps/api`):**
   ```bash
   cd apps/api
   uv sync                              # or pip install -e ".[dev]"
   alembic upgrade head                 # Apply PostgreSQL migrations
   uvicorn app.main:app --reload        # Start FastAPI on :8000 (Swagger at /docs)
   arq app.workers.settings.WorkerSettings  # Start async worker
   ```
3. **Frontend (`apps/web`):**
   ```bash
   cd apps/web
   npm install
   npm run dev                          # Start Next.js on :3000
   ```
