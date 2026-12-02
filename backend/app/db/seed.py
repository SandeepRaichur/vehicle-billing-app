from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import (
    BillingChat,
    InvoiceChildRecord,
    LogMaster,
    OutboxEvent,
    PurchaseMaster,
    TallyBilling,
    TallyReceipt,
    User,
    VinOrder,
)


async def seed_demo_data(db: AsyncSession) -> None:
    """Seed idempotent demo data for Bellad Accounts V3 prototype."""
    existing = await db.scalar(select(User.id).limit(1))
    if existing is not None:
        return

    demo_pw = hash_password("demo1234")
    users = [
        User(
            login_id="sales",
            email="sales@bellad.in",
            password_hash=demo_pw,
            full_name="Rahul Patil",
            role="SALES",
            designation="Sales Executive",
            department="Sales",
            brand="ALL",
            branch="Hubli",
        ),
        User(
            login_id="bm",
            email="bm@bellad.in",
            password_hash=demo_pw,
            full_name="Suresh Kulkarni",
            role="BM_BH",
            designation="Branch Manager (BM/BH)",
            department="Management",
            brand="ALL",
            branch="Hubli",
        ),
        User(
            login_id="accounts",
            email="accounts@bellad.in",
            password_hash=demo_pw,
            full_name="Priya Deshpande",
            role="ACCOUNTS",
            designation="Accounts Executive",
            department="Accounts",
            brand="ALL",
            branch="Head Office",
        ),
        User(
            login_id="auditor",
            email="auditor@bellad.in",
            password_hash=demo_pw,
            full_name="Vikram Joshi",
            role="AUDITOR",
            designation="Internal Auditor",
            department="Audit",
            brand="ALL",
            branch="Head Office",
        ),
        User(
            login_id="admin",
            email="admin@bellad.in",
            password_hash=demo_pw,
            full_name="Anand Bellad",
            role="ADMIN",
            designation="Super Admin / Tech Head",
            department="Admin",
            brand="ALL",
            branch="Head Office",
        ),
    ]
    db.add_all(users)
    await db.flush()

    p1 = PurchaseMaster(
        invoice_no="TATA-INV-2026-001",
        invoice_date="2026-11-25",
        invoice_amount=Decimal("2840000.00"),
        vendor_name="Tata Motors Commercial Vehicles",
        brand="TATA",
        branch="Hubli",
    )
    p2 = PurchaseMaster(
        invoice_no="ATHER-INV-2026-014",
        invoice_date="2026-11-28",
        invoice_amount=Decimal("435000.00"),
        vendor_name="Ather Energy Ltd",
        brand="Ather",
        branch="Dharwad",
    )
    p3 = PurchaseMaster(
        invoice_no="BAJAJ-INV-2026-009",
        invoice_date="2026-11-30",
        invoice_amount=Decimal("560000.00"),
        vendor_name="Bajaj Auto Ltd",
        brand="Bajaj",
        branch="Belgaum",
    )
    db.add_all([p1, p2, p3])
    await db.flush()

    vins = [
        InvoiceChildRecord(
            purchase_id=p1.id,
            vin_number="MAT455012R9H00101",
            chassis_no="CHS-TATA-101",
            engine_motor_no="ENG-4SP-101",
            model_name="Tata Ace Gold Petrol",
            fuel_type="Petrol",
            colour="Arctic White",
            brand="TATA",
            branch="Hubli",
            current_location="Hubli Main Yard",
            cgst=Decimal("78000.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("680000.00"),
            stock_status="IN_STOCK",
            billing_status="AVAILABLE",
        ),
        InvoiceChildRecord(
            purchase_id=p1.id,
            vin_number="MAT455012R9H00102",
            chassis_no="CHS-TATA-102",
            engine_motor_no="ENG-4SP-102",
            model_name="Tata Intra V30",
            fuel_type="Diesel",
            colour="Meteor Silver",
            brand="TATA",
            branch="Hubli",
            current_location="Hubli Main Yard",
            cgst=Decimal("102000.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("890000.00"),
            stock_status="IN_STOCK",
            billing_status="AVAILABLE",
        ),
        InvoiceChildRecord(
            purchase_id=p1.id,
            vin_number="MAT455012R9H00103",
            chassis_no="CHS-TATA-103",
            engine_motor_no="ENG-CNG-103",
            model_name="Tata Ace Gold CNG",
            fuel_type="CNG",
            colour="Arctic White",
            brand="TATA",
            branch="Hubli",
            current_location="Hubli Showroom",
            cgst=Decimal("85000.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("745000.00"),
            stock_status="ALLOCATED",
            billing_status="SENT_FOR_BILLING",
        ),
        InvoiceChildRecord(
            purchase_id=p2.id,
            vin_number="MYH450X2026D00201",
            chassis_no="CHS-ATH-201",
            engine_motor_no="MTR-PMSM-201",
            model_name="Ather 450X 3.7 kWh",
            fuel_type="EV",
            colour="Space Grey",
            brand="Ather",
            branch="Dharwad",
            current_location="Dharwad EV Hub",
            cgst=Decimal("3600.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("148000.00"),
            stock_status="IN_STOCK",
            billing_status="AVAILABLE",
        ),
        InvoiceChildRecord(
            purchase_id=p2.id,
            vin_number="MYH450X2026D00202",
            chassis_no="CHS-ATH-202",
            engine_motor_no="MTR-PMSM-202",
            model_name="Ather Rizta Z",
            fuel_type="EV",
            colour="Pangong Blue",
            brand="Ather",
            branch="Dharwad",
            current_location="Dharwad EV Hub",
            cgst=Decimal("3400.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("142000.00"),
            stock_status="DELIVERED",
            billing_status="DELIVERED",
        ),
        InvoiceChildRecord(
            purchase_id=p3.id,
            vin_number="MD2B35AX26BG00301",
            chassis_no="CHS-BAJ-301",
            engine_motor_no="ENG-RE-301",
            model_name="Bajaj Maxima C CNG",
            fuel_type="CNG",
            colour="Golden Yellow",
            brand="Bajaj",
            branch="Belgaum",
            current_location="Belgaum Yard",
            cgst=Decimal("34000.00"),
            igst=Decimal("0.00"),
            grand_total=Decimal("285000.00"),
            stock_status="IN_STOCK",
            billing_status="AVAILABLE",
        ),
    ]
    db.add_all(vins)
    await db.flush()

    sales_user = users[0]
    accounts_user = users[2]

    # Sample Order 1: Frozen & Sent for Billing (ready for Accounts Approval demo)
    o1 = VinOrder(
        order_no="ORD-2026-0001",
        vin_child_id=vins[2].id,
        vin_number=vins[2].vin_number,
        created_by_id=sales_user.id,
        branch="Hubli",
        brand="TATA",
        model_name=vins[2].model_name,
        customer_name="Basavaraj Angadi",
        phone="9845011223",
        aadhar_last4="4821",
        account_type="Finance",
        financier_name="Cholamandalam Finance",
        insurance_type="With Insu",
        ex_showroom_price=Decimal("745000.00"),
        accessories_amount=Decimal("12000.00"),
        offer_discount=Decimal("15000.00"),
        package_amount=Decimal("8000.00"),
        net_payable=Decimal("750000.00"),
        amount_credited=Decimal("150000.00"),
        balance_amount=Decimal("600000.00"),
        docs_complete=True,
        bm_bh_verified=True,
        bm_bh_verified_by="Suresh Kulkarni",
        billing_status="SENT_FOR_BILLING",
        is_frozen=True,
    )
    # Sample Order 2: Delivered with Receipt Posted (shows completed lifecycle)
    o2 = VinOrder(
        order_no="ORD-2026-0002",
        vin_child_id=vins[4].id,
        vin_number=vins[4].vin_number,
        created_by_id=sales_user.id,
        branch="Dharwad",
        brand="Ather",
        model_name=vins[4].model_name,
        customer_name="Sneha Kulkarni",
        phone="9900123456",
        aadhar_last4="9014",
        account_type="Cash",
        insurance_type="With Insu",
        ex_showroom_price=Decimal("142000.00"),
        accessories_amount=Decimal("4500.00"),
        offer_discount=Decimal("5000.00"),
        package_amount=Decimal("3500.00"),
        net_payable=Decimal("145000.00"),
        amount_credited=Decimal("145000.00"),
        balance_amount=Decimal("0.00"),
        docs_complete=True,
        bm_bh_verified=True,
        bm_bh_verified_by="Suresh Kulkarni",
        billing_status="DELIVERED",
        is_frozen=True,
    )
    db.add_all([o1, o2])
    await db.flush()

    b1 = TallyBilling(
        order_id=o1.id,
        vin_child_id=vins[2].id,
        booking_id="BK-HUB-901",
        assigned_to_id=accounts_user.id,
        assigned_to_name=accounts_user.full_name,
        accounts_approval="PENDING",
        branch_narration="Customer down payment Rs. 1,50,000 received via UPI. DO awaited from Chola.",
    )
    b2 = TallyBilling(
        order_id=o2.id,
        vin_child_id=vins[4].id,
        booking_id="BK-DWD-442",
        assigned_to_id=accounts_user.id,
        assigned_to_name=accounts_user.full_name,
        accounts_approval="APPROVED",
        acc_approved_by=accounts_user.full_name,
        realbooks_voucher_id="RB-ATH-2026-7712",
        branch_narration="Full payment cleared. Propack activated.",
    )
    db.add_all([b1, b2])

    r2 = TallyReceipt(
        order_id=o2.id,
        receipt_no="RCPT-2026-8801",
        receipt_date="2026-12-01",
        mode_of_payment="UPI",
        amount=Decimal("145000.00"),
        remarks="Full settlement for Ather Rizta Z",
        created_by_name=accounts_user.full_name,
    )
    db.add(r2)

    db.add(
        BillingChat(
            order_id=o1.id,
            sender_name=sales_user.full_name,
            sender_role="SALES",
            message="Uploaded Aadhar and Chola sanction letter. Ready for Tally billing.",
        )
    )
    db.add(
        LogMaster(
            user_login="bm",
            user_role="BM_BH",
            entity_type="vin_orders",
            entity_id=str(o1.id),
            action="SEND_FOR_BILLING",
            diff={"billing_status": ["ORDER_VERIFIED", "SENT_FOR_BILLING"], "is_frozen": [False, True]},
        )
    )
    db.add(
        OutboxEvent(
            aggregate_type="vin_orders",
            aggregate_id=str(o1.id),
            event_type="ORDER_SENT_FOR_BILLING",
            idempotency_key=f"order:{o1.id}:SENT_FOR_BILLING:v1",
            payload={"order_no": o1.order_no, "vin_number": o1.vin_number, "branch": o1.branch},
            status="PENDING",
        )
    )

    await db.commit()
