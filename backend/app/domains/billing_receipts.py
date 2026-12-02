from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_claims, require_roles
from app.db.models import (
    InvoiceChildRecord,
    LogMaster,
    OutboxEvent,
    TallyBilling,
    TallyReceipt,
    UnfreezeRequest,
    VinOrder,
)
from app.db.session import get_db

router = APIRouter(tags=["Tally Billing, Receipts & Unfreeze"])


class CorrectionIn(BaseModel):
    remarks: str


class ReceiptIn(BaseModel):
    receipt_no: str
    receipt_date: str
    mode_of_payment: str
    amount: Decimal
    remarks: str | None = None
    mark_pr_done: bool = False


class UnfreezeCreateIn(BaseModel):
    order_id: int
    columns_name: list[str]
    purpose: str
    remarks: str | None = None


class UnfreezeResolveIn(BaseModel):
    status: str  # APPROVED | REJECTED


@router.get("/billings")
async def list_billings(
    accounts_approval: str | None = None,
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = (
        select(TallyBilling, VinOrder)
        .join(VinOrder, TallyBilling.order_id == VinOrder.id)
        .order_by(TallyBilling.id.desc())
    )
    if accounts_approval and accounts_approval != "ALL":
        stmt = stmt.where(TallyBilling.accounts_approval == accounts_approval)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": b.id,
            "order_id": b.order_id,
            "order_no": o.order_no,
            "vin_number": o.vin_number,
            "model_name": o.model_name,
            "customer_name": o.customer_name,
            "branch": o.branch,
            "brand": o.brand,
            "booking_id": b.booking_id,
            "assigned_to_name": b.assigned_to_name,
            "accounts_approval": b.accounts_approval,
            "acc_approved_by": b.acc_approved_by,
            "realbooks_voucher_id": b.realbooks_voucher_id,
            "branch_narration": b.branch_narration,
            "net_payable": float(o.net_payable),
            "amount_credited": float(o.amount_credited),
            "balance_amount": float(o.balance_amount),
            "billing_status": o.billing_status,
            "is_frozen": o.is_frozen,
        }
        for b, o in rows
    ]


@router.patch("/billings/{billing_id}/assign")
async def assign_billing(
    billing_id: int,
    claims: dict[str, Any] = Depends(require_roles("ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    billing = await db.scalar(select(TallyBilling).where(TallyBilling.id == billing_id))
    if not billing:
        raise HTTPException(status_code=404, detail="Billing record not found")
    billing.assigned_to_id = int(claims["sub"])
    billing.assigned_to_name = claims["full_name"]
    await db.commit()
    return {"id": billing.id, "assigned_to_name": billing.assigned_to_name}


@router.patch("/billings/{billing_id}/approve")
async def approve_billing(
    billing_id: int,
    claims: dict[str, Any] = Depends(require_roles("ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    billing = await db.scalar(select(TallyBilling).where(TallyBilling.id == billing_id))
    if not billing:
        raise HTTPException(status_code=404, detail="Billing record not found")

    order = await db.scalar(select(VinOrder).where(VinOrder.id == billing.order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Linked order not found")

    billing.accounts_approval = "APPROVED"
    billing.acc_approved_by = claims["full_name"]
    billing.realbooks_voucher_id = f"RB-{order.brand[:3].upper()}-2026-{billing.id + 7700}"

    old_status = order.billing_status
    order.billing_status = "BILLED"

    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == order.vin_child_id))
    if vin:
        vin.billing_status = "BILLED"

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="tally_billings",
            entity_id=str(billing.id),
            action="ACCOUNTS_APPROVE_BILLING",
            diff={
                "billing_status": [old_status, "BILLED"],
                "realbooks_voucher_id": billing.realbooks_voucher_id,
            },
        )
    )
    db.add(
        OutboxEvent(
            aggregate_type="tally_billings",
            aggregate_id=str(billing.id),
            event_type="REALBOOKS_TALLY_SYNC",
            idempotency_key=f"billing:{billing.id}:APPROVE:v1",
            payload={
                "order_no": order.order_no,
                "vin_number": order.vin_number,
                "voucher_id": billing.realbooks_voucher_id,
            },
            status="PENDING",
        )
    )
    await db.commit()
    return {"id": billing.id, "accounts_approval": billing.accounts_approval, "voucher_id": billing.realbooks_voucher_id}


@router.post("/billings/{billing_id}/correction")
async def request_correction(
    billing_id: int,
    payload: CorrectionIn,
    claims: dict[str, Any] = Depends(require_roles("ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    billing = await db.scalar(select(TallyBilling).where(TallyBilling.id == billing_id))
    if not billing:
        raise HTTPException(status_code=404, detail="Billing record not found")

    order = await db.scalar(select(VinOrder).where(VinOrder.id == billing.order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Linked order not found")

    billing.accounts_approval = "CORRECTION"
    billing.branch_narration = payload.remarks
    old_status = order.billing_status
    order.billing_status = "CORRECTION_REQUESTED"
    order.is_frozen = False

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="tally_billings",
            entity_id=str(billing.id),
            action="ORDER_FOR_CORRECTION",
            diff={"billing_status": [old_status, "CORRECTION_REQUESTED"], "remarks": payload.remarks},
        )
    )
    await db.commit()
    return {"id": billing.id, "billing_status": order.billing_status}


@router.get("/receipts")
async def list_receipts(
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = (
        select(TallyReceipt, VinOrder)
        .join(VinOrder, TallyReceipt.order_id == VinOrder.id)
        .order_by(TallyReceipt.id.desc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": r.id,
            "order_id": r.order_id,
            "order_no": o.order_no,
            "vin_number": o.vin_number,
            "customer_name": o.customer_name,
            "receipt_no": r.receipt_no,
            "receipt_date": r.receipt_date,
            "mode_of_payment": r.mode_of_payment,
            "amount": float(r.amount),
            "remarks": r.remarks,
            "created_by_name": r.created_by_name,
        }
        for r, o in rows
    ]


@router.post("/orders/{order_id}/receipts", status_code=status.HTTP_201_CREATED)
async def post_receipt(
    order_id: int,
    payload: ReceiptIn,
    claims: dict[str, Any] = Depends(require_roles("ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    dup = await db.scalar(select(TallyReceipt).where(TallyReceipt.receipt_no == payload.receipt_no))
    if dup:
        raise HTTPException(status_code=409, detail=f"Receipt {payload.receipt_no} already exists")

    receipt = TallyReceipt(
        order_id=order.id,
        receipt_no=payload.receipt_no,
        receipt_date=payload.receipt_date,
        mode_of_payment=payload.mode_of_payment,
        amount=payload.amount,
        remarks=payload.remarks,
        created_by_name=claims["full_name"],
    )
    db.add(receipt)

    # Atomic financial rollup
    order.amount_credited = order.amount_credited + payload.amount
    order.balance_amount = max(Decimal("0.00"), order.net_payable - order.amount_credited)
    old_status = order.billing_status
    new_status = "DELIVERED" if payload.mark_pr_done else "RECEIPT_POSTED"
    order.billing_status = new_status

    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == order.vin_child_id))
    if vin:
        vin.billing_status = new_status
        if payload.mark_pr_done:
            vin.stock_status = "DELIVERED"

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="tally_receipts",
            entity_id=str(order.id),
            action="POST_TALLY_RECEIPT",
            diff={
                "receipt_no": payload.receipt_no,
                "amount": float(payload.amount),
                "billing_status": [old_status, new_status],
                "new_balance": float(order.balance_amount),
            },
        )
    )
    db.add(
        OutboxEvent(
            aggregate_type="vin_orders",
            aggregate_id=str(order.id),
            event_type="WHATSAPP_RECEIPT_AND_BG_BT_SYNC",
            idempotency_key=f"receipt:{payload.receipt_no}",
            payload={
                "order_no": order.order_no,
                "customer_name": order.customer_name,
                "phone": order.phone,
                "amount": float(payload.amount),
                "status": new_status,
            },
            status="PENDING",
        )
    )
    await db.commit()
    return {
        "receipt_no": receipt.receipt_no,
        "amount_credited": float(order.amount_credited),
        "balance_amount": float(order.balance_amount),
        "billing_status": order.billing_status,
    }


@router.get("/unfreeze-requests")
async def list_unfreeze_requests(
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (await db.scalars(select(UnfreezeRequest).order_by(UnfreezeRequest.id.desc()))).all()
    return [
        {
            "id": u.id,
            "order_id": u.order_id,
            "vin_number": u.vin_number,
            "columns_name": u.columns_name,
            "purpose": u.purpose,
            "remarks": u.remarks,
            "status": u.status,
            "requested_by_name": u.requested_by_name,
            "processed_by_name": u.processed_by_name,
            "created_at": u.created_at.isoformat(),
        }
        for u in rows
    ]


@router.post("/unfreeze-requests", status_code=status.HTTP_201_CREATED)
async def create_unfreeze_request(
    payload: UnfreezeCreateIn,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == payload.order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    req = UnfreezeRequest(
        order_id=order.id,
        vin_number=order.vin_number,
        columns_name=payload.columns_name,
        purpose=payload.purpose,
        remarks=payload.remarks,
        requested_by_name=claims["full_name"],
    )
    db.add(req)
    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="unfreeze_requests",
            entity_id=str(order.id),
            action="REQUEST_UNFREEZE",
            diff={"columns": payload.columns_name, "purpose": payload.purpose},
        )
    )
    await db.commit()
    await db.refresh(req)
    return {"id": req.id, "status": req.status}


@router.patch("/unfreeze-requests/{req_id}/resolve")
async def resolve_unfreeze_request(
    req_id: int,
    payload: UnfreezeResolveIn,
    claims: dict[str, Any] = Depends(require_roles("ACCOUNTS", "ADMIN")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    req = await db.scalar(select(UnfreezeRequest).where(UnfreezeRequest.id == req_id))
    if not req:
        raise HTTPException(status_code=404, detail="Unfreeze request not found")
    if payload.status not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="Status must be APPROVED or REJECTED")

    req.status = payload.status
    req.processed_by_name = claims["full_name"]
    req.processed_at = datetime.now(timezone.utc)

    if payload.status == "APPROVED":
        order = await db.scalar(select(VinOrder).where(VinOrder.id == req.order_id))
        if order:
            order.is_frozen = False

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="unfreeze_requests",
            entity_id=str(req.id),
            action=f"UNFREEZE_{payload.status}",
            diff={"order_id": req.order_id, "processed_by": claims["full_name"]},
        )
    )
    await db.commit()
    return {"id": req.id, "status": req.status}
