
"use client";

import { useEffect, useState } from "react";
import {
  getDashboardSummary,
  type DashboardSummary,
} from "@/lib/api";

export default function LiveDashboardStats() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getDashboardSummary()
      .then(setSummary)
      .catch(() => {
        setError("Unable to load dashboard data. Check the API server.");
      });
  }, []);

  if (error) {
    return <p role="alert">{error}</p>;
  }

  if (!summary) {
    return <p>Loading dashboard data...</p>;
  }

  const stats = [
    { label: "Demand Records", value: summary.total_records.toLocaleString() },
    { label: "Products", value: summary.unique_products.toLocaleString() },
    { label: "Stores", value: summary.unique_stores.toLocaleString() },
    { label: "Average Demand", value: summary.average_demand.toLocaleString() },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {stats.map((stat) => (
        <div key={stat.label} className="rounded-xl border p-5">
          <p className="text-sm text-muted-foreground">{stat.label}</p>
          <p className="mt-2 text-2xl font-semibold">{stat.value}</p>
        </div>
      ))}
    </div>
  );
}
