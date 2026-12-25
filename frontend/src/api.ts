export type DepartmentRow = {
  department_code: string;
  department_name: string;
  direct_cost_usd: string;
  platform_share_usd: string;
  total_charge_usd: string;
  budget_usd: string;
  pct_of_budget: string;
  status: string;
  breach_date: string;
};

export type Summary = {
  billing_month: string;
  rows_in_file: number;
  excluded_rows: Record<string, number>;
  error_events: number;
  unpriced_events: Record<string, number>;
  unpriced_by_model: Record<string, number>;
  billed_events: number;
  billed_tokens: { input: number; cached_input: number; output: number };
  attribution_counts: Record<string, number>;
  departments: DepartmentRow[];
  unallocated_direct_cost_usd: string;
  total_direct_cost_usd: string;
  platform_fee_allocated_usd: string;
  grand_total_usd: string;
  cost_by_model_usd: Record<string, string>;
  cost_by_price_period_usd: Record<string, string>;
  top_5_users_by_cost: { user_email: string; cost_usd: string }[];
};

export type DepartmentDetail = DepartmentRow & {
  billing_month: string;
  cost_by_user: { user_email: string; cost_usd: string }[];
  cost_by_model: { model: string; cost_usd: string }[];
  daily_running: {
    date: string;
    day: number;
    direct_cost_usd: string;
    running_direct_usd: string;
    running_fee_usd: string;
    running_charge_usd: string;
    running_charge_unrounded: string;
    budget_usd: string;
    over_budget: boolean;
  }[];
};

export type ExclusionRow = {
  kind: string;
  source_row_number: number;
  event_id: string;
  timestamp: string;
  user_email: string;
  project_code: string;
  model: string;
  reason: string | null;
};

export type PriceRow = {
  model: string;
  effective_from: string;
  input_usd_per_mtok: string;
  cached_input_usd_per_mtok: string;
  output_usd_per_mtok: string;
  applied_from: string;
  applied_to: string;
  applies_in_month: boolean;
  billed_cost_usd: string;
};

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      /* keep status text */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return response.json() as Promise<T>;
}

export const api = {
  summary: () => fetch("/api/summary").then((r) => parse<Summary>(r)),
  departments: () =>
    fetch("/api/departments").then((r) =>
      parse<{
        departments: DepartmentRow[];
        unallocated: DepartmentRow;
        grand_total_usd: string;
        platform_fee_allocated_usd: string;
        unallocated_direct_cost_usd: string;
        total_direct_cost_usd: string;
      }>(r),
    ),
  department: (code: string) => fetch(`/api/departments/${code}`).then((r) => parse<DepartmentDetail>(r)),
  exclusions: () =>
    fetch("/api/exclusions").then((r) =>
      parse<{
        counts: {
          excluded_rows: Record<string, number>;
          error_events: number;
          unpriced_events: Record<string, number>;
          unpriced_by_model: Record<string, number>;
          rows_in_file: number;
        };
        rows: ExclusionRow[];
      }>(r),
    ),
  prices: () =>
    fetch("/api/prices").then((r) =>
      parse<{
        prices: PriceRow[];
        cost_by_price_period_usd: Record<string, string>;
        cost_by_model_usd: Record<string, string>;
      }>(r),
    ),
  importFiles: (form: FormData) => fetch("/api/imports", { method: "POST", body: form }).then((r) => parse(r)),
  importSample: () => fetch("/api/imports/sample", { method: "POST" }).then((r) => parse(r)),
};
