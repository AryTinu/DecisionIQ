
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface DashboardSummary {
  total_records: number;
  unique_products: number;
  unique_stores: number;
  start_date: string;
  end_date: string;
  average_demand: number;
  negative_demand_rows: number;
  zero_demand_rows: number;
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const response = await fetch(
    `${API_BASE_URL}/api/dashboard/summary`,
    { cache: "no-store" }
  );

  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }

  return response.json();
}
