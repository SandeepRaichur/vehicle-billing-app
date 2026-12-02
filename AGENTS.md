# AGENTS.md — Bellad Accounts V3 (Vehicle Billing Application)

Guidelines for developers and AI coding agents working in this repository.

---

## 1. Project Context
This repository is a production full-stack migration of the **Bellad Accounts V3** Google AppSheet application (`Bellad Accounts V3_Schema_Full_2026-12-02.json`: 29 tables, 125 automations — 87 active, 38 disabled) into a fast, scalable web platform.

- **Primary Goal:** Eliminate AppSheet client-side sync lag, 185–199 column flat-sheet bottlenecks, virtual-column recalculations, and brittle cross-sheet bot chains.
- **Architecture Source of Truth:** See [README.md](./README.md) and [docs/system-design.drawio](./docs/system-design.drawio).

---

## 2. Preferred Tech Stack & Conventions
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS + TanStack Query (server-state caching & URL-synced filters).
- **Backend API:** Node.js (NestJS or Express + TypeScript) *or* Python (FastAPI) with strict schema validation (Zod / Pydantic).
- **Database:** PostgreSQL with Prisma or Drizzle ORM (TypeScript) / SQLAlchemy + Alembic (Python).
- **Queue / Cache:** Redis + BullMQ (for bulk imports, WhatsApp API, Realbooks/Tally/BG/BT webhooks, and scheduled jobs).
- **Object Storage:** AWS S3 / Google Cloud Storage via pre-signed URLs (never store binary files or base64 blobs in PostgreSQL).

---

## 3. Non-Negotiable Architecture Rules

### Database & Schema Rules
1. **Do NOT recreate AppSheet UI/Filter tables in PostgreSQL.**
   - Eliminate `Home Page`, `Welcome`, `Welcome Menu`, `Sub Menu`, `Filter`, `Filter Revinue`, `Stock Filter`, `Sales Dashboard`, `Revinue Dashboard`, `Sync`, and `_Per User Settings`.
   - Implement navigation via frontend routes, filters via URL query params + indexed SQL queries, and dashboards via SQL views / materialized views.
2. **Normalize wide tables.**
   - Do not create 185-column (`Tally Billing Master`) or 199-column (`VIN order form`) monolithic tables. Split into core tables + normalized 1:1 / 1:N sub-tables (e.g., `vin_orders`, `order_financing`, `order_insurance`, `order_documents`, `tally_billings`, `billing_taxes`, `tally_receipts`).
3. **Always enforce Foreign Keys & Indexes.**
   - Index `vin_number`, `order_status`, `billing_status`, `branch_id`, `brand_id`, and `created_at` on transactional tables.
4. **Atomic Financial & Status Updates.**
   - Receipt posting, credited total rollups (`Offer lists`, `Package lists`, `Tally Receipt`), and `Send for billing` / `VIN Cancelled` state transitions MUST run inside a single database transaction (`BEGIN ... COMMIT`). Never rely on fire-and-forget callbacks for financial consistency.

### Security & Auth Rules
1. **Password Handling:** The legacy `Users` sheet had a `Password` column. In production, store only salted **Argon2id / bcrypt** hashes (`password_hash`), issue short-lived JWT access tokens + HttpOnly refresh cookies, and never return password hashes in API responses.
2. **RBAC & Multi-Branch Scoping:** Enforce `Firm`, `Brand`, `Branch`, `Sub Branch`, and `Designation`/`Department` permissions in backend middleware—never only in frontend UI visibility checks.
3. **Freeze / Lock Enforcement:** When an order is frozen (`is_frozen = true` after `Send for billing`), reject direct edits at the API layer unless an approved `Unfreeze` record exists or the user holds an authorized Accounts/Admin role.
4. **Immutable Audit Logs:** Write every state transition, unfreeze action, and billing edit to `log_masters` / `log_histories` inside the same DB transaction.

### Async Workers & External APIs
1. **Transactional Outbox Pattern:** External calls (WhatsApp Business API, Ather Realbooks, Tally, BG/BT APIs, Propack, EBW) MUST be enqueued asynchronously via Redis/BullMQ after DB commit—never inside HTTP request handlers.
2. **Idempotency & Retries:** Every outbound webhook/ERP sync job must carry an idempotency key (e.g., `order_id + event_type + version`) and use exponential backoff + Dead Letter Queue (DLQ).
3. **Ignore Disabled Legacy Bots Unless Confirmed:** 38 of the 125 automations in the AppSheet export are marked `Disabled: true`. Do not port disabled bots without explicit product owner confirmation.

---

## 4. Coding & PR Expectations for Agents
- Keep modules separated by domain: `purchases`, `inventory`, `orders`, `billing`, `receipts`, `audit`, `integrations`, `analytics`.
- Validate all request payloads and state transitions (use an explicit order/billing state machine).
- Write integration tests for every state transition (`Purchase -> Order -> Send for Billing -> Tally Billing -> Receipt -> Delivery / Cancel`).
- Keep `README.md` and `docs/system-design.drawio` updated whenever core tables, endpoints, or flows change.

