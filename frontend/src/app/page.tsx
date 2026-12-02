"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Car,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  IndianRupee,
  LayoutDashboard,
  Lock,
  MessageSquare,
  Plus,
  Receipt,
  RefreshCw,
  Send,
  ShieldCheck,
  Unlock,
  Webhook,
  XCircle,
} from "lucide-react";
import {
  apiFetch,
  formatINR,
  type AuditLogItem,
  type BillingItem,
  type DashboardData,
  type DemoUser,
  type OutboxItem,
  type ReceiptItem,
  type UnfreezeItem,
  type VinItem,
  type VinOrderItem,
} from "@/lib/api";

type TabId =
  | "dashboard"
  | "inventory"
  | "orders"
  | "billing"
  | "receipts"
  | "audit";

const STATUS_BADGE: Record<string, string> = {
  IN_STOCK: "bg-emerald-100 text-emerald-800 border-emerald-200",
  ALLOCATED: "bg-amber-100 text-amber-800 border-amber-200",
  ORDER_DRAFT: "bg-slate-100 text-slate-700 border-slate-200",
  ORDER_VERIFIED: "bg-blue-100 text-blue-800 border-blue-200",
  SENT_FOR_BILLING: "bg-indigo-100 text-indigo-800 border-indigo-200",
  CORRECTION_REQUESTED: "bg-rose-100 text-rose-800 border-rose-200",
  BILLED: "bg-purple-100 text-purple-800 border-purple-200",
  RECEIPT_POSTED: "bg-teal-100 text-teal-800 border-teal-200",
  DELIVERED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  CANCELLED: "bg-red-100 text-red-800 border-red-200",
  PENDING: "bg-amber-100 text-amber-800 border-amber-200",
  APPROVED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  DISPATCHED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  CORRECTION: "bg-rose-100 text-rose-800 border-rose-200",
};

function Badge({ label }: { label: string }) {
  const cls =
    STATUS_BADGE[label] ?? "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}
    >
      {label.replaceAll("_", " ")}
    </span>
  );
}

export default function BelladDemoApp() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState<TabId>("dashboard");
  const [token, setToken] = useState<string | null>(null);
  const [currentUser, setCurrentUser] = useState<DemoUser | null>(null);
  const [toast, setToast] = useState<{
    type: "ok" | "err";
    msg: string;
  } | null>(null);

  const [branchFilter, setBranchFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");

  const [showPurchaseForm, setShowPurchaseForm] = useState(false);
  const [showOrderForm, setShowOrderForm] = useState(false);
  const [chatOrderId, setChatOrderId] = useState<number | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [receiptOrderId, setReceiptOrderId] = useState<number | null>(null);

  const [purchaseForm, setPurchaseForm] = useState({
    invoice_no: "TATA-INV-2026-099",
    invoice_date: "2026-12-02",
    vendor_name: "Tata Motors Commercial Vehicles",
    brand: "TATA",
    branch: "Hubli",
    vin_number: "MAT455012R9H00999",
    chassis_no: "CHS-TATA-999",
    engine_motor_no: "ENG-4SP-999",
    model_name: "Tata Ace Gold Diesel",
    fuel_type: "Diesel",
    colour: "Arctic White",
    grand_total: "715000",
  });

  const [orderForm, setOrderForm] = useState({
    vin_child_id: "",
    customer_name: "Ramesh Gowda",
    phone: "9845509876",
    aadhar_last4: "5678",
    account_type: "Finance",
    financier_name: "HDFC Bank",
    insurance_type: "With Insu",
    accessories_amount: "8500",
    offer_discount: "10000",
    package_amount: "5000",
  });

  const [receiptForm, setReceiptForm] = useState({
    receipt_no: "RCPT-2026-9001",
    receipt_date: "2026-12-02",
    mode_of_payment: "NEFT",
    amount: "600000",
    remarks: "Final settlement received",
    mark_pr_done: true,
  });

  const notify = (type: "ok" | "err", msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4500);
  };

  const demoUsersQuery = useQuery({
    queryKey: ["demo-users"],
    queryFn: () => apiFetch<DemoUser[]>("/auth/demo-users", null),
  });

  const switchRole = async (loginId: string) => {
    try {
      const res = await apiFetch<{ access_token: string; user: DemoUser }>(
        "/auth/login",
        null,
        {
          method: "POST",
          body: JSON.stringify({ login_id: loginId, password: "demo1234" }),
        }
      );
      setToken(res.access_token);
      setCurrentUser(res.user);
      notify("ok", `Signed in as ${res.user.full_name} (${res.user.role})`);
      qc.invalidateQueries();
    } catch (e: unknown) {
      notify("err", (e as Error).message);
    }
  };

  useEffect(() => {
    if (!token) {
      switchRole("sales");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ["dashboard"] });
    qc.invalidateQueries({ queryKey: ["vins"] });
    qc.invalidateQueries({ queryKey: ["orders"] });
    qc.invalidateQueries({ queryKey: ["billings"] });
    qc.invalidateQueries({ queryKey: ["receipts"] });
    qc.invalidateQueries({ queryKey: ["unfreeze"] });
    qc.invalidateQueries({ queryKey: ["audit"] });
    qc.invalidateQueries({ queryKey: ["outbox"] });
  };

  const dashboardQuery = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiFetch<DashboardData>("/dashboards/sales", token),
    enabled: !!token,
  });

  const vinsQuery = useQuery({
    queryKey: ["vins", branchFilter, searchQuery],
    queryFn: () =>
      apiFetch<VinItem[]>(
        `/inventory/vins?branch=${branchFilter}&search=${encodeURIComponent(
          searchQuery
        )}`,
        token
      ),
    enabled: !!token,
  });

  const ordersQuery = useQuery({
    queryKey: ["orders", branchFilter, searchQuery],
    queryFn: () =>
      apiFetch<VinOrderItem[]>(
        `/orders?branch=${branchFilter}&search=${encodeURIComponent(
          searchQuery
        )}`,
        token
      ),
    enabled: !!token,
  });

  const billingsQuery = useQuery({
    queryKey: ["billings"],
    queryFn: () => apiFetch<BillingItem[]>("/billings", token),
    enabled: !!token,
  });

  const receiptsQuery = useQuery({
    queryKey: ["receipts"],
    queryFn: () => apiFetch<ReceiptItem[]>("/receipts", token),
    enabled: !!token,
  });

  const unfreezeQuery = useQuery({
    queryKey: ["unfreeze"],
    queryFn: () => apiFetch<UnfreezeItem[]>("/unfreeze-requests", token),
    enabled: !!token,
  });

  const auditQuery = useQuery({
    queryKey: ["audit"],
    queryFn: () => apiFetch<AuditLogItem[]>("/audit-logs", token),
    enabled: !!token,
  });

  const outboxQuery = useQuery({
    queryKey: ["outbox"],
    queryFn: () => apiFetch<OutboxItem[]>("/integrations/outbox", token),
    enabled: !!token,
  });

  const chatQuery = useQuery({
    queryKey: ["chat", chatOrderId],
    queryFn: () =>
      apiFetch<
        {
          id: number;
          sender_name: string;
          sender_role: string;
          message: string;
          created_at: string;
        }[]
      >(`/orders/${chatOrderId}/billing-chat`, token),
    enabled: !!token && chatOrderId !== null,
  });

  const createPurchaseMut = useMutation({
    mutationFn: () =>
      apiFetch("/purchases", token, {
        method: "POST",
        body: JSON.stringify({
          ...purchaseForm,
          grand_total: Number(purchaseForm.grand_total),
        }),
      }),
    onSuccess: () => {
      notify("ok", "Purchase Invoice & VIN added to stock!");
      setShowPurchaseForm(false);
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const createOrderMut = useMutation({
    mutationFn: () =>
      apiFetch("/orders", token, {
        method: "POST",
        body: JSON.stringify({
          ...orderForm,
          vin_child_id: Number(orderForm.vin_child_id),
          accessories_amount: Number(orderForm.accessories_amount),
          offer_discount: Number(orderForm.offer_discount),
          package_amount: Number(orderForm.package_amount),
        }),
      }),
    onSuccess: () => {
      notify("ok", "VIN Order created in ORDER_DRAFT status!");
      setShowOrderForm(false);
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const orderActionMut = useMutation({
    mutationFn: ({
      orderId,
      action,
    }: {
      orderId: number;
      action: "verify" | "send-for-billing" | "cancel";
    }) =>
      apiFetch(`/orders/${orderId}/${action}`, token, {
        method: "POST",
      }),
    onSuccess: (_, vars) => {
      notify("ok", `Order action '${vars.action}' completed atomically!`);
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const testFrozenEditMut = useMutation({
    mutationFn: (orderId: number) =>
      apiFetch(`/orders/${orderId}`, token, {
        method: "PATCH",
        body: JSON.stringify({ accessories_amount: 99999 }),
      }),
    onSuccess: () => {
      notify("ok", "Order updated (unfrozen or Admin/Accounts override).");
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const requestUnfreezeMut = useMutation({
    mutationFn: (orderId: number) =>
      apiFetch("/unfreeze-requests", token, {
        method: "POST",
        body: JSON.stringify({
          order_id: orderId,
          columns_name: ["accessories_amount", "offer_discount"],
          purpose: "Customer added extra accessories post billing submission",
          remarks: "Demo unfreeze request",
        }),
      }),
    onSuccess: () => {
      notify("ok", "Unfreeze request submitted to Accounts/Admin!");
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const billingActionMut = useMutation({
    mutationFn: ({
      id,
      endpoint,
      method,
      body,
    }: {
      id: number;
      endpoint: string;
      method: "PATCH" | "POST";
      body?: Record<string, unknown>;
    }) =>
      apiFetch(`/billings/${id}/${endpoint}`, token, {
        method,
        body: body ? JSON.stringify(body) : undefined,
      }),
    onSuccess: () => {
      notify("ok", "Billing action completed & synced!");
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const resolveUnfreezeMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: "APPROVED" | "REJECTED" }) =>
      apiFetch(`/unfreeze-requests/${id}/resolve`, token, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: (_, vars) => {
      notify("ok", `Unfreeze request ${vars.status}`);
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const postReceiptMut = useMutation({
    mutationFn: () =>
      apiFetch(`/orders/${receiptOrderId}/receipts`, token, {
        method: "POST",
        body: JSON.stringify({
          ...receiptForm,
          amount: Number(receiptForm.amount),
        }),
      }),
    onSuccess: () => {
      notify("ok", "Tally Receipt posted & credited totals updated atomically!");
      setReceiptOrderId(null);
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const sendChatMut = useMutation({
    mutationFn: () =>
      apiFetch(`/orders/${chatOrderId}/billing-chat`, token, {
        method: "POST",
        body: JSON.stringify({ message: chatInput }),
      }),
    onSuccess: () => {
      setChatInput("");
      qc.invalidateQueries({ queryKey: ["chat", chatOrderId] });
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const dispatchOutboxMut = useMutation({
    mutationFn: () =>
      apiFetch<{ dispatched_count: number }>(
        "/integrations/outbox/dispatch",
        token,
        { method: "POST" }
      ),
    onSuccess: (res) => {
      notify(
        "ok",
        `Python Worker dispatched ${res.dispatched_count} pending webhook/ERP jobs!`
      );
      invalidateAll();
    },
    onError: (e: Error) => notify("err", e.message),
  });

  const inStockVins = (vinsQuery.data ?? []).filter(
    (v) => v.stock_status === "IN_STOCK"
  );
  const kpis = dashboardQuery.data?.kpis;

  const navItems: { id: TabId; label: string; icon: typeof LayoutDashboard }[] = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "inventory", label: "VIN Inventory", icon: Car },
    { id: "orders", label: "VIN Orders & KYC", icon: FileText },
    { id: "billing", label: "Tally Billing Queue", icon: ClipboardCheck },
    { id: "receipts", label: "Receipts & Delivery", icon: Receipt },
    { id: "audit", label: "Audit & Outbox", icon: Webhook },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-slate-900 text-white px-6 py-3 flex flex-wrap items-center justify-between gap-4 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="bg-indigo-500 p-2 rounded-lg">
            <Car className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-semibold text-base tracking-tight">
                Bellad Accounts V3
              </h1>
              <span className="text-[11px] px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-200 border border-indigo-400/30">
                Next.js + FastAPI + Supabase PG
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Interactive Production Prototype — Vehicle Billing & Inventory
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <div className="text-xs font-medium text-white">
              {currentUser?.full_name ?? "Connecting..."}
            </div>
            <div className="text-[11px] text-slate-400">
              {currentUser?.designation} • {currentUser?.branch}
            </div>
          </div>
          <select
            aria-label="Switch Demo Role"
            value={currentUser?.login_id ?? "sales"}
            onChange={(e) => switchRole(e.target.value)}
            className="bg-slate-800 border border-slate-700 text-white text-xs rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {(demoUsersQuery.data ?? []).map((u) => (
              <option key={u.login_id} value={u.login_id}>
                Role: {u.role} ({u.full_name})
              </option>
            ))}
          </select>
        </div>
      </header>

      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2 px-4 py-3 rounded-lg shadow-lg text-sm font-medium border ${
            toast.type === "ok"
              ? "bg-emerald-900 text-emerald-50 border-emerald-700"
              : "bg-rose-900 text-rose-50 border-rose-700"
          }`}
        >
          {toast.type === "ok" ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertTriangle className="w-4 h-4 shrink-0" />
          )}
          <span>{toast.msg}</span>
        </div>
      )}

      <div className="flex flex-1">
        <aside className="w-60 bg-white border-r border-slate-200 p-4 hidden md:flex flex-col gap-1">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-3 mb-2">
            Modules
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors text-left ${
                  active
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {item.label}
              </button>
            );
          })}

          <div className="mt-auto pt-4 border-t border-slate-200 text-xs text-slate-500 space-y-1.5 px-2">
            <div className="font-semibold text-slate-700">Live Demo Flow:</div>
            <p>1. Switch to <b>SALES</b> → Create Order</p>
            <p>2. Switch to <b>BM_BH</b> → Verify</p>
            <p>3. <b>Send for Billing</b> (Freezes!)</p>
            <p>4. Switch to <b>ACCOUNTS</b> → Approve & Post Receipt</p>
            <p>5. Check <b>Audit & Outbox</b></p>
          </div>
        </aside>

        <div className="md:hidden fixed bottom-0 inset-x-0 bg-white border-t border-slate-200 flex justify-around py-2 z-40">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex flex-col items-center text-[10px] px-2 py-1 ${
                  activeTab === item.id ? "text-indigo-600 font-semibold" : "text-slate-500"
                }`}
              >
                <Icon className="w-4 h-4 mb-0.5" />
                {item.label.split(" ")[0]}
              </button>
            );
          })}
        </div>

        <main className="flex-1 p-6 pb-20 md:pb-6 overflow-x-auto space-y-6">
          {(activeTab === "inventory" || activeTab === "orders") && (
            <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                <input
                  type="text"
                  placeholder="Search VIN, Order No, Customer..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm w-64 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
                <select
                  value={branchFilter}
                  onChange={(e) => setBranchFilter(e.target.value)}
                  className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm"
                >
                  <option value="ALL">All Branches</option>
                  <option value="Hubli">Hubli</option>
                  <option value="Dharwad">Dharwad</option>
                  <option value="Belgaum">Belgaum</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                {activeTab === "inventory" && (
                  <button
                    onClick={() => setShowPurchaseForm(!showPurchaseForm)}
                    className="inline-flex items-center gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium px-3.5 py-2 rounded-lg"
                  >
                    <Plus className="w-4 h-4" /> Inward Purchase + VIN
                  </button>
                )}
                {activeTab === "orders" && (
                  <button
                    onClick={() => {
                      if (inStockVins.length > 0 && !orderForm.vin_child_id) {
                        setOrderForm((f) => ({
                          ...f,
                          vin_child_id: String(inStockVins[0].id),
                        }));
                      }
                      setShowOrderForm(!showOrderForm);
                    }}
                    className="inline-flex items-center gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium px-3.5 py-2 rounded-lg"
                  >
                    <Plus className="w-4 h-4" /> Create VIN Order
                  </button>
                )}
              </div>
            </div>
          )}

          {activeTab === "dashboard" && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">
                    Sales & Billing Command Center
                  </h2>
                  <p className="text-sm text-slate-500">
                    Real-time aggregated metrics (replaces AppSheet Sales & Revenue Dashboard sheets)
                  </p>
                </div>
                <button
                  onClick={invalidateAll}
                  className="inline-flex items-center gap-1.5 text-sm bg-white border border-slate-300 px-3 py-1.5 rounded-lg hover:bg-slate-50"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Refresh
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <KpiCard
                  title="Available VIN Stock"
                  value={`${kpis?.in_stock ?? 0} / ${kpis?.total_vins ?? 0}`}
                  sub="Units IN_STOCK across branches"
                  icon={<Car className="w-5 h-5 text-emerald-600" />}
                />
                <KpiCard
                  title="Pending Tally Billing"
                  value={String(kpis?.pending_billing ?? 0)}
                  sub={`${kpis?.billed_or_delivered ?? 0} Billed / Delivered`}
                  icon={<ClipboardCheck className="w-5 h-5 text-indigo-600" />}
                />
                <KpiCard
                  title="Total Order Value"
                  value={formatINR(kpis?.total_revenue ?? 0)}
                  sub={`Collected: ${formatINR(kpis?.total_collected ?? 0)}`}
                  icon={<IndianRupee className="w-5 h-5 text-blue-600" />}
                />
                <KpiCard
                  title="Pending Outbox Jobs"
                  value={String(kpis?.pending_outbox ?? 0)}
                  sub="WhatsApp / Realbooks / BG-BT"
                  icon={<Activity className="w-5 h-5 text-amber-600" />}
                />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="bg-white p-5 rounded-xl border border-slate-200">
                  <h3 className="font-semibold text-slate-800 mb-3">
                    Branch Inventory Distribution
                  </h3>
                  <div className="space-y-3">
                    {(dashboardQuery.data?.branches ?? []).map((b) => (
                      <div
                        key={b.branch}
                        className="flex items-center justify-between text-sm bg-slate-50 px-3 py-2 rounded-lg"
                      >
                        <span className="font-medium text-slate-700">
                          {b.branch}
                        </span>
                        <span className="font-semibold text-indigo-700">
                          {b.total_units} VINs
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200">
                  <h3 className="font-semibold text-slate-800 mb-3">
                    Architecture Highlights (Why Faster than AppSheet)
                  </h3>
                  <ul className="text-sm text-slate-600 space-y-2 list-disc pl-5">
                    <li>
                      <b>Zero Full-Table Syncs:</b> Paginated indexed SQL queries replace 29-table client syncs.
                    </li>
                    <li>
                      <b>ACID State Machine:</b> <i>Send for Billing</i> freezes the order, creates Tally Billing, logs Audit, and queues Outbox in one transaction.
                    </li>
                    <li>
                      <b>Backend RBAC & Freeze Lock:</b> API rejects edits to frozen orders unless Accounts/Admin approves an Unfreeze request.
                    </li>
                    <li>
                      <b>Async Outbox Workers:</b> WhatsApp, Realbooks, and BG/BT calls never block user clicks.
                    </li>
                  </ul>
                </div>
              </div>
            </div>
          )}

          {activeTab === "inventory" && (
            <div className="space-y-4">
              {showPurchaseForm && (
                <div className="bg-white p-5 rounded-xl border border-indigo-200 shadow-sm space-y-4">
                  <h3 className="font-semibold text-slate-800">
                    New Purchase Invoice & VIN Inwarding
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
                    <input
                      className="border rounded-lg px-3 py-2"
                      placeholder="Invoice No"
                      value={purchaseForm.invoice_no}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, invoice_no: e.target.value })
                      }
                    />
                    <input
                      className="border rounded-lg px-3 py-2"
                      placeholder="VIN Number"
                      value={purchaseForm.vin_number}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, vin_number: e.target.value })
                      }
                    />
                    <input
                      className="border rounded-lg px-3 py-2"
                      placeholder="Model Name"
                      value={purchaseForm.model_name}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, model_name: e.target.value })
                      }
                    />
                    <select
                      className="border rounded-lg px-3 py-2"
                      value={purchaseForm.brand}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, brand: e.target.value })
                      }
                    >
                      <option value="TATA">TATA</option>
                      <option value="Ather">Ather</option>
                      <option value="Bajaj">Bajaj</option>
                    </select>
                    <select
                      className="border rounded-lg px-3 py-2"
                      value={purchaseForm.branch}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, branch: e.target.value })
                      }
                    >
                      <option value="Hubli">Hubli</option>
                      <option value="Dharwad">Dharwad</option>
                      <option value="Belgaum">Belgaum</option>
                    </select>
                    <input
                      className="border rounded-lg px-3 py-2"
                      type="number"
                      placeholder="Grand Total (INR)"
                      value={purchaseForm.grand_total}
                      onChange={(e) =>
                        setPurchaseForm({ ...purchaseForm, grand_total: e.target.value })
                      }
                    />
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => createPurchaseMut.mutate()}
                      disabled={createPurchaseMut.isPending}
                      className="bg-indigo-600 text-white text-sm px-4 py-2 rounded-lg hover:bg-indigo-700"
                    >
                      Save Purchase & Add VIN
                    </button>
                    <button
                      onClick={() => setShowPurchaseForm(false)}
                      className="bg-slate-100 text-slate-700 text-sm px-4 py-2 rounded-lg"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="px-4 py-3 font-semibold">VIN Number</th>
                      <th className="px-4 py-3 font-semibold">Brand / Model</th>
                      <th className="px-4 py-3 font-semibold">Branch / Yard</th>
                      <th className="px-4 py-3 font-semibold">Grand Total</th>
                      <th className="px-4 py-3 font-semibold">Stock Status</th>
                      <th className="px-4 py-3 font-semibold">Billing Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(vinsQuery.data ?? []).map((v) => (
                      <tr key={v.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-800">
                          {v.vin_number}
                          <div className="text-[11px] font-sans font-normal text-slate-400">
                            {v.chassis_no} • {v.fuel_type}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-800">{v.model_name}</div>
                          <div className="text-xs text-slate-500">
                            {v.brand} • {v.colour}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          <div>{v.branch}</div>
                          <div className="text-xs text-slate-400">{v.current_location}</div>
                        </td>
                        <td className="px-4 py-3 font-medium">
                          {formatINR(v.grand_total)}
                        </td>
                        <td className="px-4 py-3">
                          <Badge label={v.stock_status} />
                        </td>
                        <td className="px-4 py-3">
                          <Badge label={v.billing_status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === "orders" && (
            <div className="space-y-4">
              {showOrderForm && (
                <div className="bg-white p-5 rounded-xl border border-indigo-200 shadow-sm space-y-4">
                  <h3 className="font-semibold text-slate-800">
                    Create New VIN Order Form (Normalized KYC + Pricing)
                  </h3>
                  {inStockVins.length === 0 ? (
                    <p className="text-sm text-rose-600">
                      No IN_STOCK VINs available. Add a Purchase in VIN Inventory first!
                    </p>
                  ) : (
                    <>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
                        <select
                          className="border rounded-lg px-3 py-2"
                          value={orderForm.vin_child_id}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, vin_child_id: e.target.value })
                          }
                        >
                          {inStockVins.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.vin_number} — {v.model_name} ({formatINR(v.grand_total)})
                            </option>
                          ))}
                        </select>
                        <input
                          className="border rounded-lg px-3 py-2"
                          placeholder="Customer Name"
                          value={orderForm.customer_name}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, customer_name: e.target.value })
                          }
                        />
                        <input
                          className="border rounded-lg px-3 py-2"
                          placeholder="Phone"
                          value={orderForm.phone}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, phone: e.target.value })
                          }
                        />
                        <select
                          className="border rounded-lg px-3 py-2"
                          value={orderForm.account_type}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, account_type: e.target.value })
                          }
                        >
                          <option value="Cash">Cash</option>
                          <option value="Finance">Finance</option>
                          <option value="BG">BG</option>
                          <option value="BT">BT</option>
                        </select>
                        <input
                          className="border rounded-lg px-3 py-2"
                          placeholder="Financier Name"
                          value={orderForm.financier_name}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, financier_name: e.target.value })
                          }
                        />
                        <input
                          className="border rounded-lg px-3 py-2"
                          placeholder="Aadhar Last 4"
                          maxLength={4}
                          value={orderForm.aadhar_last4}
                          onChange={(e) =>
                            setOrderForm({ ...orderForm, aadhar_last4: e.target.value })
                          }
                        />
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => createOrderMut.mutate()}
                          disabled={createOrderMut.isPending}
                          className="bg-indigo-600 text-white text-sm px-4 py-2 rounded-lg hover:bg-indigo-700"
                        >
                          Create Order (Draft)
                        </button>
                        <button
                          onClick={() => setShowOrderForm(false)}
                          className="bg-slate-100 text-slate-700 text-sm px-4 py-2 rounded-lg"
                        >
                          Cancel
                        </button>
                      </div>
                    </>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4">
                {(ordersQuery.data ?? []).map((o) => (
                  <div
                    key={o.id}
                    className="bg-white p-5 rounded-xl border border-slate-200 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-bold text-slate-900">{o.order_no}</span>
                        <span className="font-mono text-xs bg-slate-100 px-2 py-0.5 rounded">
                          {o.vin_number}
                        </span>
                        <Badge label={o.billing_status} />
                        {o.is_frozen ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">
                            <Lock className="w-3 h-3" /> FROZEN
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 bg-slate-100 px-2 py-0.5 rounded-full">
                            <Unlock className="w-3 h-3" /> EDITABLE
                          </span>
                        )}
                      </div>
                      <div className="text-sm text-slate-700">
                        <b>{o.customer_name}</b> ({o.phone}) • Aadhar:{" "}
                        <span className="font-mono text-xs">{o.aadhar_masked}</span> •{" "}
                        {o.model_name} ({o.branch})
                      </div>
                      <div className="text-xs text-slate-500 flex flex-wrap gap-4">
                        <span>Net Payable: <b>{formatINR(o.net_payable)}</b></span>
                        <span>Credited: <b className="text-emerald-700">{formatINR(o.amount_credited)}</b></span>
                        <span>Balance: <b className="text-rose-700">{formatINR(o.balance_amount)}</b></span>
                        <span>
                          BM/BH Verified:{" "}
                          <b>{o.bm_bh_verified ? `Yes (${o.bm_bh_verified_by})` : "Pending"}</b>
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {(o.billing_status === "ORDER_DRAFT" ||
                        o.billing_status === "CORRECTION_REQUESTED") && (
                        <button
                          onClick={() =>
                            orderActionMut.mutate({ orderId: o.id, action: "verify" })
                          }
                          className="inline-flex items-center gap-1 text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white px-3 py-1.5 rounded-lg"
                        >
                          <ShieldCheck className="w-3.5 h-3.5" /> BM/BH Verify
                        </button>
                      )}

                      {(o.billing_status === "ORDER_VERIFIED" ||
                        o.billing_status === "CORRECTION_REQUESTED") &&
                        o.bm_bh_verified && (
                          <button
                            onClick={() =>
                              orderActionMut.mutate({
                                orderId: o.id,
                                action: "send-for-billing",
                              })
                            }
                            className="inline-flex items-center gap-1 text-xs font-medium bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-1.5 rounded-lg"
                          >
                            <Send className="w-3.5 h-3.5" /> Send for Billing
                          </button>
                        )}

                      {o.is_frozen && (
                        <>
                          <button
                            onClick={() => testFrozenEditMut.mutate(o.id)}
                            className="text-xs font-medium bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 px-3 py-1.5 rounded-lg"
                          >
                            Test Edit Lock
                          </button>
                          <button
                            onClick={() => requestUnfreezeMut.mutate(o.id)}
                            className="text-xs font-medium bg-slate-100 hover:bg-slate-200 text-slate-700 px-3 py-1.5 rounded-lg"
                          >
                            Request Unfreeze
                          </button>
                        </>
                      )}

                      {["ORDER_DRAFT", "ORDER_VERIFIED"].includes(o.billing_status) && (
                        <button
                          onClick={() =>
                            orderActionMut.mutate({ orderId: o.id, action: "cancel" })
                          }
                          className="inline-flex items-center gap-1 text-xs font-medium bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 px-3 py-1.5 rounded-lg"
                        >
                          <XCircle className="w-3.5 h-3.5" /> Cancel VIN
                        </button>
                      )}

                      <button
                        onClick={() => setChatOrderId(o.id)}
                        className="inline-flex items-center gap-1 text-xs font-medium bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 px-3 py-1.5 rounded-lg"
                      >
                        <MessageSquare className="w-3.5 h-3.5" /> Chat
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "billing" && (
            <div className="space-y-6">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Tally Billing Queue (Accounts Department)
                </h2>
                <p className="text-sm text-slate-500">
                  Assign executives, approve billing (triggers Realbooks/Tally outbox), or return for correction.
                </p>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Booking / Order</th>
                      <th className="px-4 py-3 font-semibold">Customer & VIN</th>
                      <th className="px-4 py-3 font-semibold">Assigned / Voucher</th>
                      <th className="px-4 py-3 font-semibold">Status</th>
                      <th className="px-4 py-3 font-semibold">Accounts Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(billingsQuery.data ?? []).map((b) => (
                      <tr key={b.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-800">{b.booking_id}</div>
                          <div className="text-xs text-slate-500">{b.order_no} • {b.branch}</div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium">{b.customer_name}</div>
                          <div className="font-mono text-xs text-slate-500">{b.vin_number}</div>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div>Exec: <b>{b.assigned_to_name ?? "Unassigned"}</b></div>
                          {b.realbooks_voucher_id && (
                            <div className="text-indigo-700 font-mono">
                              {b.realbooks_voucher_id}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <Badge label={b.accounts_approval} />
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-2">
                            {b.accounts_approval === "PENDING" && (
                              <>
                                <button
                                  onClick={() =>
                                    billingActionMut.mutate({
                                      id: b.id,
                                      endpoint: "assign",
                                      method: "PATCH",
                                    })
                                  }
                                  className="text-xs bg-slate-100 hover:bg-slate-200 px-2.5 py-1 rounded-md font-medium"
                                >
                                  Assign Me
                                </button>
                                <button
                                  onClick={() =>
                                    billingActionMut.mutate({
                                      id: b.id,
                                      endpoint: "approve",
                                      method: "PATCH",
                                    })
                                  }
                                  className="text-xs bg-emerald-600 hover:bg-emerald-700 text-white px-2.5 py-1 rounded-md font-medium"
                                >
                                  Approve Billing
                                </button>
                                <button
                                  onClick={() =>
                                    billingActionMut.mutate({
                                      id: b.id,
                                      endpoint: "correction",
                                      method: "POST",
                                      body: { remarks: "Mismatch in accessories/DO amount" },
                                    })
                                  }
                                  className="text-xs bg-rose-50 text-rose-700 border border-rose-200 px-2.5 py-1 rounded-md font-medium"
                                >
                                  Correction
                                </button>
                              </>
                            )}
                            {b.accounts_approval === "APPROVED" &&
                              b.billing_status !== "DELIVERED" && (
                                <button
                                  onClick={() => {
                                    setReceiptOrderId(b.order_id);
                                    setReceiptForm((f) => ({
                                      ...f,
                                      receipt_no: `RCPT-2026-${Math.floor(
                                        1000 + Math.random() * 8999
                                      )}`,
                                      amount: String(b.balance_amount || b.net_payable),
                                    }));
                                  }}
                                  className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white px-2.5 py-1 rounded-md font-medium"
                                >
                                  Post Receipt
                                </button>
                              )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
                <h3 className="font-semibold text-slate-800">
                  Unfreeze Requests (Column-Level Lock Governance)
                </h3>
                {(unfreezeQuery.data ?? []).length === 0 ? (
                  <p className="text-sm text-slate-500">No unfreeze requests yet.</p>
                ) : (
                  <div className="space-y-2">
                    {(unfreezeQuery.data ?? []).map((u) => (
                      <div
                        key={u.id}
                        className="flex flex-wrap items-center justify-between gap-3 bg-slate-50 p-3 rounded-lg text-sm"
                      >
                        <div>
                          <span className="font-mono text-xs font-semibold mr-2">
                            {u.vin_number}
                          </span>
                          <Badge label={u.status} />
                          <div className="text-xs text-slate-600 mt-1">
                            Requested by <b>{u.requested_by_name}</b> • Columns:{" "}
                            <code>{u.columns_name.join(", ")}</code> • {u.purpose}
                          </div>
                        </div>
                        {u.status === "PENDING" && (
                          <div className="flex gap-2">
                            <button
                              onClick={() =>
                                resolveUnfreezeMut.mutate({ id: u.id, status: "APPROVED" })
                              }
                              className="text-xs bg-emerald-600 text-white px-3 py-1 rounded-md"
                            >
                              Approve Unlock
                            </button>
                            <button
                              onClick={() =>
                                resolveUnfreezeMut.mutate({ id: u.id, status: "REJECTED" })
                              }
                              className="text-xs bg-rose-600 text-white px-3 py-1 rounded-md"
                            >
                              Reject
                            </button>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === "receipts" && (
            <div className="space-y-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Tally Receipts & Atomic Credited Rollups
                </h2>
                <p className="text-sm text-slate-500">
                  Every receipt updates order credited totals and triggers WhatsApp + BG/BT outbox events in one ACID transaction.
                </p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Receipt No</th>
                      <th className="px-4 py-3 font-semibold">Order / VIN</th>
                      <th className="px-4 py-3 font-semibold">Customer</th>
                      <th className="px-4 py-3 font-semibold">Mode</th>
                      <th className="px-4 py-3 font-semibold">Amount</th>
                      <th className="px-4 py-3 font-semibold">Posted By</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(receiptsQuery.data ?? []).map((r) => (
                      <tr key={r.id}>
                        <td className="px-4 py-3 font-mono text-xs font-semibold">
                          {r.receipt_no}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium">{r.order_no}</div>
                          <div className="font-mono text-xs text-slate-400">{r.vin_number}</div>
                        </td>
                        <td className="px-4 py-3">{r.customer_name}</td>
                        <td className="px-4 py-3">{r.mode_of_payment}</td>
                        <td className="px-4 py-3 font-semibold text-emerald-700">
                          {formatINR(r.amount)}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {r.created_by_name} • {r.receipt_date}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === "audit" && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-800">
                      Transactional Outbox (Async Workers)
                    </h3>
                    <p className="text-xs text-slate-500">
                      WhatsApp API, Realbooks, Tally, BG/BT webhooks queued safely after DB commit.
                    </p>
                  </div>
                  <button
                    onClick={() => dispatchOutboxMut.mutate()}
                    className="bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium px-3 py-1.5 rounded-lg"
                  >
                    Run Worker Dispatch
                  </button>
                </div>
                <div className="space-y-2 max-h-[500px] overflow-y-auto">
                  {(outboxQuery.data ?? []).map((e) => (
                    <div
                      key={e.id}
                      className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-800">
                          {e.event_type}
                        </span>
                        <Badge label={e.status} />
                      </div>
                      <div className="font-mono text-[11px] text-slate-500">
                        Key: {e.idempotency_key}
                      </div>
                      <pre className="text-[11px] text-slate-600 overflow-x-auto">
                        {JSON.stringify(e.payload)}
                      </pre>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
                <div>
                  <h3 className="font-semibold text-slate-800">
                    Immutable Audit Trail (LOG Master)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Who, What, When, and Old → New diff written inside the same ACID transaction.
                  </p>
                </div>
                <div className="space-y-2 max-h-[500px] overflow-y-auto">
                  {(auditQuery.data ?? []).map((a) => (
                    <div
                      key={a.id}
                      className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-indigo-700">
                          {a.action}
                        </span>
                        <span className="text-slate-500">
                          {a.user_login} ({a.user_role})
                        </span>
                      </div>
                      <div className="text-slate-600">
                        Entity: <code>{a.entity_type}#{a.entity_id}</code>
                      </div>
                      <pre className="text-[11px] text-slate-600 overflow-x-auto">
                        {JSON.stringify(a.diff)}
                      </pre>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {receiptOrderId !== null && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <h3 className="font-bold text-slate-900">Post Tally Receipt</h3>
            <div className="space-y-3 text-sm">
              <input
                className="w-full border rounded-lg px-3 py-2"
                placeholder="Receipt No"
                value={receiptForm.receipt_no}
                onChange={(e) =>
                  setReceiptForm({ ...receiptForm, receipt_no: e.target.value })
                }
              />
              <select
                className="w-full border rounded-lg px-3 py-2"
                value={receiptForm.mode_of_payment}
                onChange={(e) =>
                  setReceiptForm({ ...receiptForm, mode_of_payment: e.target.value })
                }
              >
                <option value="UPI">UPI</option>
                <option value="NEFT">NEFT</option>
                <option value="RTGS">RTGS</option>
                <option value="Finance">Finance Disbursement</option>
                <option value="Cash">Cash</option>
              </select>
              <input
                className="w-full border rounded-lg px-3 py-2"
                type="number"
                placeholder="Amount (INR)"
                value={receiptForm.amount}
                onChange={(e) =>
                  setReceiptForm({ ...receiptForm, amount: e.target.value })
                }
              />
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={receiptForm.mark_pr_done}
                  onChange={(e) =>
                    setReceiptForm({ ...receiptForm, mark_pr_done: e.target.checked })
                  }
                />
                Mark PR Done & Vehicle Delivered (Triggers WhatsApp Delivery Alert)
              </label>
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setReceiptOrderId(null)}
                className="px-4 py-2 text-sm bg-slate-100 rounded-lg"
              >
                Cancel
              </button>
              <button
                onClick={() => postReceiptMut.mutate()}
                className="px-4 py-2 text-sm bg-emerald-600 text-white rounded-lg hover:bg-emerald-700"
              >
                Post Receipt
              </button>
            </div>
          </div>
        </div>
      )}

      {chatOrderId !== null && (
        <div className="fixed inset-0 bg-black/40 z-50 flex justify-end">
          <div className="bg-white w-full max-w-md h-full flex flex-col shadow-xl">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="font-bold text-slate-800">
                Tally Billing Chat (Order #{chatOrderId})
              </h3>
              <button
                onClick={() => setChatOrderId(null)}
                className="text-sm text-slate-500 hover:text-slate-800"
              >
                Close
              </button>
            </div>
            <div className="flex-1 p-4 overflow-y-auto space-y-3">
              {(chatQuery.data ?? []).map((c) => (
                <div key={c.id} className="bg-slate-50 p-3 rounded-lg border border-slate-200 text-sm">
                  <div className="flex justify-between text-xs text-slate-500 mb-1">
                    <b>{c.sender_name}</b>
                    <span>{c.sender_role}</span>
                  </div>
                  <p className="text-slate-800">{c.message}</p>
                </div>
              ))}
            </div>
            <div className="p-4 border-t border-slate-200 flex gap-2">
              <input
                className="flex-1 border rounded-lg px-3 py-2 text-sm"
                placeholder="Type message to Accounts/Branch..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
              />
              <button
                onClick={() => chatInput.trim() && sendChatMut.mutate()}
                className="bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium"
              >
                Send
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function KpiCard({
  title,
  value,
  sub,
  icon,
}: {
  title: string;
  value: string;
  sub: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="bg-white p-5 rounded-xl border border-slate-200 flex items-start justify-between">
      <div>
        <div className="text-xs font-medium text-slate-500">{title}</div>
        <div className="text-2xl font-bold text-slate-900 mt-1">{value}</div>
        <div className="text-xs text-slate-400 mt-1">{sub}</div>
      </div>
      <div className="p-2.5 bg-slate-50 rounded-lg border border-slate-100">
        {icon}
      </div>
    </div>
  );
}
