from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_claims
from app.db.models import InvoiceChildRecord, LogMaster, OutboxEvent, VinOrder
from app.db.session import get_db

router = APIRouter(tags=["Audit, Integrations & Analytics"])


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = 50,
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (await db.scalars(select(LogMaster).order_by(LogMaster.id.desc()).limit(limit))).all()
    return [
        {
            "id": l.id,
            "user_login": l.user_login,
            "user_role": l.user_role,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "action": l.action,
            "diff": l.diff,
            "created_at": l.created_at.isoformat(),
        }
        for l in rows
    ]


@router.get("/integrations/outbox")
async def list_outbox_events(
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (await db.scalars(select(OutboxEvent).order_by(OutboxEvent.id.desc()).limit(50))).all()
    return [
        {
            "id": e.id,
            "aggregate_type": e.aggregate_type,
            "aggregate_id": e.aggregate_id,
            "event_type": e.event_type,
            "idempotency_key": e.idempotency_key,
            "payload": e.payload,
            "status": e.status,
            "attempts": e.attempts,
            "created_at": e.created_at.isoformat(),
            "processed_at": e.processed_at.isoformat() if e.processed_at else None,
        }
        for e in rows
    ]


@router.post("/integrations/outbox/dispatch")
async def dispatch_pending_outbox(
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Demo simulator for the async Python worker (ARQ/Celery) dispatching WhatsApp/Realbooks/BG-BT jobs."""
    pending = (await db.scalars(select(OutboxEvent).where(OutboxEvent.status == "PENDING"))).all()
    now = datetime.now(timezone.utc)
    for ev in pending:
        ev.status = "DISPATCHED"
        ev.attempts += 1
        ev.processed_at = now
    await db.commit()
    return {"dispatched_count": len(pending)}


@router.get("/dashboards/sales")
async def sales_dashboard(
    claims: dict[str, Any] = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    total_vins = await db.scalar(select(func.count(InvoiceChildRecord.id))) or 0
    in_stock = await db.scalar(
        select(func.count(InvoiceChildRecord.id)).where(InvoiceChildRecord.stock_status == "IN_STOCK")
    ) or 0
    total_orders = await db.scalar(select(func.count(VinOrder.id))) or 0
    pending_billing = await db.scalar(
        select(func.count(VinOrder.id)).where(VinOrder.billing_status == "SENT_FOR_BILLING")
    ) or 0
    billed_or_delivered = await db.scalar(
        select(func.count(VinOrder.id)).where(
            VinOrder.billing_status.in_(["BILLED", "RECEIPT_POSTED", "DELIVERED"])
        )
    ) or 0
    total_revenue = await db.scalar(select(func.coalesce(func.sum(VinOrder.net_payable), 0))) or 0
    total_collected = await db.scalar(select(func.coalesce(func.sum(VinOrder.amount_credited), 0))) or 0
    pending_outbox = await db.scalar(
        select(func.count(OutboxEvent.id)).where(OutboxEvent.status == "PENDING")
    ) or 0

    branch_rows = (
        await db.execute(
            select(
                InvoiceChildRecord.branch,
                func.count(InvoiceChildRecord.id).label("total_units"),
            ).group_by(InvoiceChildRecord.branch)
        )
    ).all()

    return {
        "kpis": {
            "total_vins": total_vins,
            "in_stock": in_stock,
            "total_orders": total_orders,
            "pending_billing": pending_billing,
            "billed_or_delivered": billed_or_delivered,
            "total_revenue": float(total_revenue),
            "total_collected": float(total_collected),
            "pending_balance": float(total_revenue) - float(total_collected),
            "pending_outbox": pending_outbox,
        },
        "branches": [{"branch": r.branch, "total_units": r.total_units} for r in branch_rows],
    }
