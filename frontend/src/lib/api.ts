export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";

export interface DemoUser {
  id?: number;
  login_id: string;
  full_name: string;
  role: "SALES" | "BM_BH" | "ACCOUNTS" | "AUDITOR" | "ADMIN";
  designation: string;
  branch: string;
  brand?: string;
}

export interface VinItem {
  id: number;
  vin_number: string;
  chassis_no: string;
  engine_motor_no: string;
  model_name: string;
  fuel_type: string;
  colour: string;
  brand: string;
  branch: string;
  current_location: string;
  grand_total: number;
  stock_status: string;
  billing_status: string;
}

export interface VinOrderItem {
  id: number;
  order_no: string;
  vin_child_id: number;
  vin_number: string;
  branch: string;
  brand: string;
  model_name: string;
  customer_name: string;
  phone: string;
  aadhar_masked: string;
  account_type: string;
  financier_name: string | null;
  insurance_type: string;
  ex_showroom_price: number;
  accessories_amount: number;
  offer_discount: number;
  package_amount: number;
  net_payable: number;
  amount_credited: number;
  balance_amount: number;
  docs_complete: boolean;
  bm_bh_verified: boolean;
  bm_bh_verified_by: string | null;
  billing_status: string;
  is_frozen: boolean;
  created_at: string;
}

export interface BillingItem {
  id: number;
  order_id: number;
  order_no: string;
  vin_number: string;
  model_name: string;
  customer_name: string;
  branch: string;
  brand: string;
  booking_id: string;
  assigned_to_name: string | null;
  accounts_approval: string;
  acc_approved_by: string | null;
  realbooks_voucher_id: string | null;
  branch_narration: string | null;
  net_payable: number;
  amount_credited: number;
  balance_amount: number;
  billing_status: string;
  is_frozen: boolean;
}

export interface ReceiptItem {
  id: number;
  order_id: number;
  order_no: string;
  vin_number: string;
  customer_name: string;
  receipt_no: string;
  receipt_date: string;
  mode_of_payment: string;
  amount: number;
  remarks: string | null;
  created_by_name: string;
}

export interface UnfreezeItem {
  id: number;
  order_id: number;
  vin_number: string;
  columns_name: string[];
  purpose: string;
  remarks: string | null;
  status: string;
  requested_by_name: string;
  processed_by_name: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  user_login: string;
  user_role: string;
  entity_type: string;
  entity_id: string;
  action: string;
  diff: Record<string, unknown>;
  created_at: string;
}

export interface OutboxItem {
  id: number;
  aggregate_type: string;
  aggregate_id: string;
  event_type: string;
  idempotency_key: string;
  payload: Record<string, unknown>;
  status: string;
  attempts: number;
  created_at: string;
  processed_at: string | null;
}

export interface DashboardData {
  kpis: {
    total_vins: number;
    in_stock: number;
    total_orders: number;
    pending_billing: number;
    billed_or_delivered: number;
    total_revenue: number;
    total_collected: number;
    pending_balance: number;
    pending_outbox: number;
  };
  branches: { branch: string; total_units: number }[];
}

export async function apiFetch<T>(
  path: string,
  token: string | null,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `API Error (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export function formatINR(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}
