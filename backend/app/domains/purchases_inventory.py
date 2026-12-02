from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_claims, require_roles
from app.db.models import InvoiceChildRecord, LogMaster, PurchaseMaster
from app.db.session import get_db

router = APIRouter(tags=["Purchases & VIN Inventory"])


class CreatePurchaseWithVin(BaseModel):
    invoice_no: str
    invoice_date: str
    vendor_name: str
    brand: str
    branch: str
    vin_number: str
    chassis_no: str
    engine_motor_no: str
    model_name: str
    fuel_type: str = "Petrol"
    colour: str = "White"
    grand_total: Decimal


@router.get("/purchases")
async def list_purchases(
    branch: str | None = None,
    brand: str | None = None,
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(PurchaseMaster).order_by(PurchaseMaster.id.desc())
    if branch and branch != "ALL":
        stmt = stmt.where(PurchaseMaster.branch == branch)
    if brand and brand != "ALL":
        stmt = stmt.where(PurchaseMaster.brand == brand)
    rows = (await db.scalars(stmt)).all()
    return [
        {
            "id": p.id,
            "invoice_no": p.invoice_no,
            "invoice_date": p.invoice_date,
            "invoice_amount": float(p.invoice_amount),
            "vendor_name": p.vendor_name,
            "brand": p.brand,
            "branch": p.branch,
            "final_status": p.final_status,
        }
        for p in rows
    ]


@router.post("/purchases", status_code=status.HTTP_201_CREATED)
async def create_purchase_and_vin(
    payload: CreatePurchaseWithVin,
    claims: dict[str, Any] = Depends(require_roles("SALES", "BM_BH", "ACCOUNTS")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    dup_vin = await db.scalar(
        select(InvoiceChildRecord).where(InvoiceChildRecord.vin_number == payload.vin_number)
    )
    if dup_vin:
        raise HTTPException(status_code=409, detail=f"VIN {payload.vin_number} already exists")

    purchase = PurchaseMaster(
        invoice_no=payload.invoice_no,
        invoice_date=payload.invoice_date,
        invoice_amount=payload.grand_total,
        vendor_name=payload.vendor_name,
        brand=payload.brand,
        branch=payload.branch,
    )
    db.add(purchase)
    await db.flush()

    vin = InvoiceChildRecord(
        purchase_id=purchase.id,
        vin_number=payload.vin_number.upper().strip(),
        chassis_no=payload.chassis_no,
        engine_motor_no=payload.engine_motor_no,
        model_name=payload.model_name,
        fuel_type=payload.fuel_type,
        colour=payload.colour,
        brand=payload.brand,
        branch=payload.branch,
        current_location=f"{payload.branch} Main Yard",
        cgst=payload.grand_total * Decimal("0.09"),
        grand_total=payload.grand_total,
        stock_status="IN_STOCK",
        billing_status="AVAILABLE",
    )
    db.add(vin)
    await db.flush()

    db.add(
        LogMaster(
            user_login=claims["login_id"],
            user_role=claims["role"],
            entity_type="invoice_child_records",
            entity_id=str(vin.id),
            action="PURCHASE_INWARD",
            diff={"vin_number": vin.vin_number, "branch": vin.branch, "grand_total": float(vin.grand_total)},
        )
    )
    await db.commit()
    return {"purchase_id": purchase.id, "vin_id": vin.id, "vin_number": vin.vin_number}


@router.get("/inventory/vins")
async def list_inventory_vins(
    branch: str | None = None,
    brand: str | None = None,
    stock_status: str | None = None,
    search: str | None = Query(default=None),
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(InvoiceChildRecord).order_by(InvoiceChildRecord.id.desc())
    if branch and branch != "ALL":
        stmt = stmt.where(InvoiceChildRecord.branch == branch)
    if brand and brand != "ALL":
        stmt = stmt.where(InvoiceChildRecord.brand == brand)
    if stock_status and stock_status != "ALL":
        stmt = stmt.where(InvoiceChildRecord.stock_status == stock_status)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            (InvoiceChildRecord.vin_number.ilike(like)) | (InvoiceChildRecord.model_name.ilike(like))
        )
    rows = (await db.scalars(stmt)).all()
    return [
        {
            "id": v.id,
            "vin_number": v.vin_number,
            "chassis_no": v.chassis_no,
            "engine_motor_no": v.engine_motor_no,
            "model_name": v.model_name,
            "fuel_type": v.fuel_type,
            "colour": v.colour,
            "brand": v.brand,
            "branch": v.branch,
            "current_location": v.current_location,
            "grand_total": float(v.grand_total),
            "stock_status": v.stock_status,
            "billing_status": v.billing_status,
        }
        for v in rows
    ]
