from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_claims, require_roles
from app.db.models import (
    BillingChat,
    InvoiceChildRecord,
    LogMaster,
    OutboxEvent,
    TallyBilling,
    UnfreezeRequest,
    VinOrder,
)
from app.db.session import get_db

router = APIRouter(prefix="/orders", tags=["VIN Orders & KYC"])


class CreateOrderIn(BaseModel):
    vin_child_id: int
    customer_name: str
    phone: str
    aadhar_last4: str = "1234"
    account_type: str = "Cash"
    financier_name: str | None = None
    insurance_type: str = "With Insu"
    accessories_amount: Decimal = Decimal("0.00")
    offer_discount: Decimal = Decimal("0.00")
    package_amount: Decimal = Decimal("0.00")


class UpdateOrderIn(BaseModel):
    customer_name: str | None = None
    phone: str | None = None
    accessories_amount: Decimal | None = None
    offer_discount: Decimal | None = None
    package_amount: Decimal | None = None


class ChatIn(BaseModel):
    message: str


def _serialize_order(o: VinOrder) -> dict[str, Any]:
    return {
        "id": o.id,
        "order_no": o.order_no,
        "vin_child_id": o.vin_child_id,
        "vin_number": o.vin_number,
        "branch": o.branch,
        "brand": o.brand,
        "model_name": o.model_name,
        "customer_name": o.customer_name,
        "phone": o.phone,
        "aadhar_masked": f"XXXX-XXXX-{o.aadhar_last4}",
        "account_type": o.account_type,
        "financier_name": o.financier_name,
        "insurance_type": o.insurance_type,
        "ex_showroom_price": float(o.ex_showroom_price),
        "accessories_amount": float(o.accessories_amount),
        "offer_discount": float(o.offer_discount),
        "package_amount": float(o.package_amount),
        "net_payable": float(o.net_payable),
        "amount_credited": float(o.amount_credited),
        "balance_amount": float(o.balance_amount),
        "docs_complete": o.docs_complete,
        "bm_bh_verified": o.bm_bh_verified,
        "bm_bh_verified_by": o.bm_bh_verified_by,
        "billing_status": o.billing_status,
        "is_frozen": o.is_frozen,
        "created_at": o.created_at.isoformat(),
    }


@router.get("")
async def list_orders(
    branch: str | None = None,
    billing_status: str | None = None,
    search: str | None = Query(default=None),
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(VinOrder).order_by(VinOrder.id.desc())
    if branch and branch != "ALL":
        stmt = stmt.where(VinOrder.branch == branch)
    if billing_status and billing_status != "ALL":
        stmt = stmt.where(VinOrder.billing_status == billing_status)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            (VinOrder.vin_number.ilike(like))
            | (VinOrder.order_no.ilike(like))
            | (VinOrder.customer_name.ilike(like))
        )
    rows = (await db.scalars(stmt)).all()
    return [_serialize_order(o) for o in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: CreateOrderIn,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH", "ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == payload.vin_child_id))
    if not vin:
        raise HTTPException(status_code=404, detail="VIN record not found")
    if vin.stock_status != "IN_STOCK":
        raise HTTPException(status_code=409, detail=f"VIN {vin.vin_number} is not IN_STOCK (status: {vin.stock_status})")

    count = await db.scalar(select(func.count(VinOrder.id))) or 0
    order_no = f"ORD-2026-{count + 1:04d}"
    net_payable = vin.grand_total + payload.accessories_amount + payload.package_amount - payload.offer_discount

    order = VinOrder(
        order_no=order_no,
        vin_child_id=vin.id,
        vin_number=vin.vin_number,
        created_by_id=int(claims["sub"]),
        branch=vin.branch,
        brand=vin.brand,
        model_name=vin.model_name,
        customer_name=payload.customer_name,
        phone=payload.phone,
        aadhar_last4=payload.aadhar_last4[-4:],
        account_type=payload.account_type,
        financier_name=payload.financier_name,
        insurance_type=payload.insurance_type,
        ex_showroom_price=vin.grand_total,
        accessories_amount=payload.accessories_amount,
        offer_discount=payload.offer_discount,
        package_amount=payload.package_amount,
        net_payable=net_payable,
        amount_credited=Decimal("0.00"),
        balance_amount=net_payable,
        docs_complete=True,
        bm_bh_verified=False,
        billing_status="ORDER_DRAFT",
        is_frozen=False,
    )
    vin.stock_status = "ALLOCATED"
    vin.billing_status = "ORDER_DRAFT"
    db.add(order)
    await db.flush()

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="vin_orders",
            entity_id=str(order.id),
            action="CREATE_ORDER",
            diff={"order_no": order_no, "vin_number": vin.vin_number, "net_payable": float(net_payable)},
        )
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.patch("/{order_id}")
async def update_order(
    order_id: int,
    payload: UpdateOrderIn,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH", "ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.is_frozen:
        approved_unfreeze = await db.scalar(
            select(UnfreezeRequest).where(
                UnfreezeRequest.order_id == order_id,
                UnfreezeRequest.status == "APPROVED",
            )
        )
        if not approved_unfreeze and claims["role"] not in ("ADMIN", "ACCOUNTS"):
            raise HTTPException(
                status_code=403,
                detail="Order is FROZEN after Send for Billing. Submit an Unfreeze request for Accounts/Admin approval.",
            )

    if payload.customer_name is not None:
        order.customer_name = payload.customer_name
    if payload.phone is not None:
        order.phone = payload.phone
    if payload.accessories_amount is not None:
        order.accessories_amount = payload.accessories_amount
    if payload.offer_discount is not None:
        order.offer_discount = payload.offer_discount
    if payload.package_amount is not None:
        order.package_amount = payload.package_amount

    order.net_payable = (
        order.ex_showroom_price + order.accessories_amount + order.package_amount - order.offer_discount
    )
    order.balance_amount = order.net_payable - order.amount_credited

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="vin_orders",
            entity_id=str(order.id),
            action="UPDATE_ORDER",
            diff={"net_payable": float(order.net_payable)},
        )
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/verify")
async def verify_order(
    order_id: int,
    claims: dict[str, Any] = Depends(require_roles("BM_BH")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.billing_status not in ("ORDER_DRAFT", "CORRECTION_REQUESTED"):
        raise HTTPException(status_code=409, detail=f"Cannot verify order in status {order.billing_status}")

    old_status = order.billing_status
    order.bm_bh_verified = True
    order.bm_bh_verified_by = claims["full_name"]
    order.billing_status = "ORDER_VERIFIED"

    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == order.vin_child_id))
    if vin:
        vin.billing_status = "ORDER_VERIFIED"

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="vin_orders",
            entity_id=str(order.id),
            action="BM_BH_VERIFY",
            diff={"billing_status": [old_status, "ORDER_VERIFIED"], "verified_by": claims["full_name"]},
        )
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/send-for-billing")
async def send_for_billing(
    order_id: int,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if not order.bm_bh_verified:
        raise HTTPException(status_code=400, detail="BM/BH Verification is required before Send for Billing")
    if order.billing_status not in ("ORDER_VERIFIED", "CORRECTION_REQUESTED"):
        raise HTTPException(status_code=409, detail=f"Cannot send for billing from status {order.billing_status}")

    old_status = order.billing_status
    order.billing_status = "SENT_FOR_BILLING"
    order.is_frozen = True

    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == order.vin_child_id))
    if vin:
        vin.billing_status = "SENT_FOR_BILLING"

    existing_billing = await db.scalar(select(TallyBilling).where(TallyBilling.order_id == order.id))
    if existing_billing:
        existing_billing.accounts_approval = "PENDING"
    else:
        db.add(
            TallyBilling(
                order_id=order.id,
                vin_child_id=order.vin_child_id,
                booking_id=f"BK-{order.branch[:3].upper()}-{order.id + 900}",
                accounts_approval="PENDING",
                branch_narration=f"Submitted by {claims['full_name']} ({order.account_type})",
            )
        )

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="vin_orders",
            entity_id=str(order.id),
            action="SEND_FOR_BILLING",
            diff={"billing_status": [old_status, "SENT_FOR_BILLING"], "is_frozen": [False, True]},
        )
    )
    db.add(
        OutboxEvent(
            aggregate_type="vin_orders",
            aggregate_id=str(order.id),
            event_type="ORDER_SENT_FOR_BILLING",
            idempotency_key=f"order:{order.id}:SENT_FOR_BILLING:{order.updated_at.timestamp() if order.updated_at else '1'}",
            payload={"order_no": order.order_no, "vin_number": order.vin_number, "branch": order.branch},
            status="PENDING",
        )
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/cancel")
async def cancel_order(
    order_id: int,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH", "ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    order = await db.scalar(select(VinOrder).where(VinOrder.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.billing_status in ("BILLED", "RECEIPT_POSTED", "DELIVERED", "CANCELLED"):
        raise HTTPException(status_code=409, detail=f"Cannot cancel order in status {order.billing_status}")

    old_status = order.billing_status
    order.billing_status = "CANCELLED"
    order.is_frozen = True

    vin = await db.scalar(select(InvoiceChildRecord).where(InvoiceChildRecord.id == order.vin_child_id))
    if vin:
        vin.stock_status = "IN_STOCK"
        vin.billing_status = "AVAILABLE"

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="vin_orders",
            entity_id=str(order.id),
            action="VIN_CANCELLED",
            diff={"billing_status": [old_status, "CANCELLED"], "vin_released": order.vin_number},
        )
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.get("/{order_id}/billing-chat")
async def get_billing_chat(
    order_id: int,
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        await db.scalars(select(BillingChat).where(BillingChat.order_id == order_id).order_by(BillingChat.id.asc()))
    ).all()
    return [
        {
            "id": c.id,
            "order_id": c.order_id,
            "sender_name": c.sender_name,
            "sender_role": c.sender_role,
            "message": c.message,
            "created_at": c.created_at.isoformat(),
        }
        for c in rows
    ]


@router.post("/{order_id}/billing-chat", status_code=status.HTTP_201_CREATED)
async def post_billing_chat(
    order_id: int,
    payload: ChatIn,
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    chat = BillingChat(
        order_id=order_id,
        sender_name=claims["full_name"],
        sender_role=claims["role"],
        message=payload.message,
    )
    db.add(chat)
    await db.commit()
    await db.refresh(chat)
    return {
        "id": chat.id,
        "order_id": chat.order_id,
        "sender_name": chat.sender_name,
        "sender_role": chat.sender_role,
        "message": chat.message,
        "created_at": chat.created_at.isoformat(),
    }
