from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(32))  # SALES | BM_BH | ACCOUNTS | AUDITOR | ADMIN
    designation: Mapped[str] = mapped_column(String(64))
    department: Mapped[str] = mapped_column(String(64))
    firm: Mapped[str] = mapped_column(String(64), default="Bellad Group")
    brand: Mapped[str] = mapped_column(String(64), default="ALL")
    branch: Mapped[str] = mapped_column(String(64), default="Hubli")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PurchaseMaster(Base):
    __tablename__ = "purchase_masters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invoice_date: Mapped[str] = mapped_column(String(32))
    invoice_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    vendor_name: Mapped[str] = mapped_column(String(120))
    brand: Mapped[str] = mapped_column(String(64), index=True)
    branch: Mapped[str] = mapped_column(String(64), index=True)
    firm: Mapped[str] = mapped_column(String(64), default="Bellad Group")
    hard_copies_received: Mapped[bool] = mapped_column(Boolean, default=True)
    final_status: Mapped[str] = mapped_column(String(32), default="ACCOUNTED")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    vehicles: Mapped[list["InvoiceChildRecord"]] = relationship(back_populates="purchase")


class InvoiceChildRecord(Base):
    __tablename__ = "invoice_child_records"
    __table_args__ = (
        Index("idx_icr_branch_status", "branch", "stock_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchase_masters.id"), index=True)
    vin_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    chassis_no: Mapped[str] = mapped_column(String(64))
    engine_motor_no: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(120))
    fuel_type: Mapped[str] = mapped_column(String(32))
    colour: Mapped[str] = mapped_column(String(48))
    brand: Mapped[str] = mapped_column(String(64), index=True)
    branch: Mapped[str] = mapped_column(String(64), index=True)
    current_location: Mapped[str] = mapped_column(String(64))
    cgst: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    igst: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    grand_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    stock_status: Mapped[str] = mapped_column(String(32), default="IN_STOCK", index=True)
    billing_status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    purchase: Mapped["PurchaseMaster"] = relationship(back_populates="vehicles")


class VinOrder(Base):
    __tablename__ = "vin_orders"
    __table_args__ = (
        Index("idx_orders_branch_status_date", "branch", "billing_status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    vin_child_id: Mapped[int] = mapped_column(ForeignKey("invoice_child_records.id"), index=True)
    vin_number: Mapped[str] = mapped_column(String(64), index=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    branch: Mapped[str] = mapped_column(String(64), index=True)
    brand: Mapped[str] = mapped_column(String(64), index=True)
    model_name: Mapped[str] = mapped_column(String(120))
    customer_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    aadhar_last4: Mapped[str] = mapped_column(String(4), default="1234")
    account_type: Mapped[str] = mapped_column(String(32), default="Cash")  # Cash | Finance | BG | BT
    financier_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    insurance_type: Mapped[str] = mapped_column(String(32), default="With Insu")
    ex_showroom_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    accessories_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    offer_discount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    package_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    net_payable: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    amount_credited: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    balance_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    docs_complete: Mapped[bool] = mapped_column(Boolean, default=True)
    bm_bh_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    bm_bh_verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    billing_status: Mapped[str] = mapped_column(String(32), default="ORDER_DRAFT", index=True)
    is_frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TallyBilling(Base):
    __tablename__ = "tally_billings"
    __table_args__ = (
        Index("idx_billing_assigned", "assigned_to_id", "accounts_approval"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), unique=True, index=True)
    vin_child_id: Mapped[int] = mapped_column(ForeignKey("invoice_child_records.id"), index=True)
    booking_id: Mapped[str] = mapped_column(String(64))
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    assigned_to_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    accounts_approval: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING | APPROVED | CORRECTION
    acc_approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    realbooks_voucher_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    branch_narration: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TallyReceipt(Base):
    __tablename__ = "tally_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    receipt_no: Mapped[str] = mapped_column(String(64), unique=True)
    receipt_date: Mapped[str] = mapped_column(String(32))
    mode_of_payment: Mapped[str] = mapped_column(String(32))  # UPI | NEFT | RTGS | Cheque | Cash | Finance
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UnfreezeRequest(Base):
    __tablename__ = "unfreeze_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    vin_number: Mapped[str] = mapped_column(String(64))
    columns_name: Mapped[list[str]] = mapped_column(JSON)
    purpose: Mapped[str] = mapped_column(String(200))
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PENDING | APPROVED | REJECTED
    requested_by_name: Mapped[str] = mapped_column(String(120))
    processed_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BillingChat(Base):
    __tablename__ = "tally_billing_chats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    sender_name: Mapped[str] = mapped_column(String(120))
    sender_role: Mapped[str] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LogMaster(Base):
    __tablename__ = "log_masters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_login: Mapped[str] = mapped_column(String(64))
    user_role: Mapped[str] = mapped_column(String(32))
    entity_type: Mapped[str] = mapped_column(String(48), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    action: Mapped[str] = mapped_column(String(64))
    diff: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    aggregate_type: Mapped[str] = mapped_column(String(48))
    aggregate_id: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)  # PENDING | DISPATCHED
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class StockTransfer(Base):
    __tablename__ = "stock_transfers"
    __table_args__ = (
        Index("idx_stock_transfers_branches", "from_branch", "to_branch", "final_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requisition_type: Mapped[str] = mapped_column(String(48), default="INTER_BRANCH")
    from_branch: Mapped[str] = mapped_column(String(64), index=True)
    to_branch: Mapped[str] = mapped_column(String(64), index=True)
    brand: Mapped[str] = mapped_column(String(64), index=True)
    prepared_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    branch_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    final_status: Mapped[str] = mapped_column(String(32), default="IN_TRANSIT", index=True)
    dms_gate_pass_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dms_invoice_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sales_tax_invoice_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tcs_copy_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    account_ref_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accounted_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    account_updated_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StockTransferItem(Base):
    __tablename__ = "stock_transfer_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transfer_id: Mapped[int] = mapped_column(ForeignKey("stock_transfers.id"), index=True)
    vin_child_id: Mapped[int] = mapped_column(ForeignKey("invoice_child_records.id"), index=True)


class VinOrderFinancing(Base):
    __tablename__ = "vin_order_financing"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), unique=True, index=True)
    financier_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    loan_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    down_payment: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    hypothecation_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    bg_bt_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class VinOrderInsurance(Base):
    __tablename__ = "vin_order_insurance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), unique=True, index=True)
    insurance_provider: Mapped[str | None] = mapped_column(String(120), nullable=True)
    policy_type: Mapped[str] = mapped_column(String(32), default="With Insu")
    policy_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    premium_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class VinOrderDelivery(Base):
    __tablename__ = "vin_order_delivery"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), unique=True, index=True)
    pr_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    delivery_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    gate_pass_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bh_passing: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class OrderDocument(Base):
    __tablename__ = "order_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    doc_type: Mapped[str] = mapped_column(String(64))
    storage_path: Mapped[str] = mapped_column(String(255))
    file_name: Mapped[str] = mapped_column(String(180))
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OfferList(Base):
    __tablename__ = "offer_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    consumer_offer: Mapped[str] = mapped_column(String(120))
    offer_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    credited_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PackageList(Base):
    __tablename__ = "package_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("vin_orders.id"), index=True)
    package_name: Mapped[str] = mapped_column(String(120))
    package_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    credited_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TallyBillingTax(Base):
    __tablename__ = "tally_billing_taxes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billing_id: Mapped[int] = mapped_column(ForeignKey("tally_billings.id"), unique=True, index=True)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    tcs_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    round_off: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0.00"))
    csc_discount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    emps_discount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    mg_discount_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))


class TallyBillingErpSync(Base):
    __tablename__ = "tally_billing_erp_sync"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billing_id: Mapped[int] = mapped_column(ForeignKey("tally_billings.id"), unique=True, index=True)
    realbooks_voucher_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tally_sync_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    propack_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    ebw_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditChat(Base):
    __tablename__ = "audit_chats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billing_id: Mapped[int] = mapped_column(ForeignKey("tally_billings.id"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    sender_name: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LogHistory(Base):
    __tablename__ = "log_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_login: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(48), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    action: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SalesTarget(Base):
    __tablename__ = "sales_targets"
    __table_args__ = (
        Index("idx_sales_targets_branch_brand", "branch", "brand"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    branch: Mapped[str] = mapped_column(String(64), index=True)
    brand: Mapped[str] = mapped_column(String(64), index=True)
    start_date: Mapped[str] = mapped_column(String(32))
    end_date: Mapped[str] = mapped_column(String(32))
    budget_target: Mapped[int] = mapped_column(Integer, default=0)
    oem_target: Mapped[int] = mapped_column(Integer, default=0)
    dms_invoice_done: Mapped[int] = mapped_column(Integer, default=0)
    availed: Mapped[int] = mapped_column(Integer, default=0)
    high_priority_counts: Mapped[int] = mapped_column(Integer, default=0)
    high_priority_balance: Mapped[int] = mapped_column(Integer, default=0)


class DropdownSource(Base):
    __tablename__ = "dropdown_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    key: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    brand: Mapped[str] = mapped_column(String(64), default="ALL")
    branch: Mapped[str] = mapped_column(String(64), default="ALL")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class OpsSource(Base):
    __tablename__ = "ops_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    key: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    brand: Mapped[str] = mapped_column(String(64), default="ALL")
    branch: Mapped[str] = mapped_column(String(64), default="ALL")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
