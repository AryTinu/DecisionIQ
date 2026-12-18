
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CircleAlert,
  Database,
  Sparkles,
  Store,
  Package,
} from "lucide-react";

import StatCard from "@/components/dashboard/StatCard";
import SalesChart from "@/components/dashboard/SalesChart";
import RiskAlerts from "@/components/dashboard/RiskAlerts";
import QuickActions from "@/components/dashboard/QuickActions";
import {
  getDashboardSummary,
  type DashboardSummary,
} from "@/lib/api";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getDashboardSummary()
      .then(setSummary)
      .catch(() => {
        setError("Unable to load live data. Check that the backend is running.");
      });
  }, []);

  const handleExport = () => window.print();

  return (
    <div className="diq-overview">
      <section className="diq-page-heading">
        <div>
          <p className="diq-page-eyebrow">BUSINESS INTELLIGENCE</p>
          <h1>Overview</h1>
          <p className="diq-page-description">
            Retail demand and data quality overview.
          </p>
        </div>

        <div className="diq-heading-actions">
          <span className="diq-date-label">
            <span className="diq-live-dot" />
            {summary ? "Live dataset connected" : "Connecting to API"}
          </span>
          <button
            type="button"
            className="diq-outline-button"
            onClick={handleExport}
          >
            <BarChart3 size={17} aria-hidden="true" />
            Export overview
          </button>
        </div>
      </section>

      <section className="diq-welcome-banner">
        <div className="diq-welcome-icon">
          <Sparkles size={23} aria-hidden="true" />
        </div>
        <div className="diq-welcome-copy">
          <h2>Your retail data at a glance</h2>
          <p>
            Explore historical demand, product coverage, and data quality
            from your integrated retail dataset.
          </p>
        </div>
        <Link href="/forecasting" className="diq-welcome-link">
          Explore forecasting <ArrowRight size={16} />
        </Link>
      </section>

      {error && (
        <p role="alert" className="diq-page-description">
          {error}
        </p>
      )}

      <section className="diq-kpi-grid" aria-label="Dataset key metrics">
        <StatCard
          title="Demand Records"
          value={summary ? summary.total_records.toLocaleString() : "—"}
          change="Phase 1"
          description="Integrated demand rows"
          icon={Database}
          trend="up"
          iconStyle="blue"
        />

        <StatCard
          title="Products"
          value={summary ? summary.unique_products.toLocaleString() : "—"}
          change="Catalog"
          description="Unique product IDs"
          icon={Package}
          trend="up"
          iconStyle="green"
        />

        <StatCard
          title="Stores"
          value={summary ? summary.unique_stores.toLocaleString() : "—"}
          change="Coverage"
          description="Unique store IDs"
          icon={Store}
          trend="up"
          iconStyle="purple"
        />

        <StatCard
          title="Negative Demand"
          value={
            summary ? summary.negative_demand_rows.toLocaleString() : "—"
          }
          change="Data quality"
          description="Rows requiring interpretation"
          icon={CircleAlert}
          trend="down"
          iconStyle="orange"
        />
      </section>

      <section className="diq-analysis-grid">
        <SalesChart />
        <RiskAlerts />
      </section>

      <QuickActions />

      <section className="diq-insight-summary">
        <div className="diq-insight-summary-icon">
          <Sparkles size={20} aria-hidden="true" />
        </div>
        <div className="diq-insight-summary-copy">
          <strong>Dataset status</strong>
          <p>
            {summary
              ? `Historical data spans ${summary.start_date.slice(0, 10)} to ${summary.end_date.slice(0, 10)}. Average demand is ${summary.average_demand}. Forecasts and risk scores will appear when their models and APIs are implemented.`
              : "Loading historical dataset statistics..."}
          </p>
        </div>
        <Link
          href="/forecasting"
          className="diq-insight-summary-trend"
        >
          <ArrowUpRight size={17} />
          <span>Explore trends</span>
        </Link>
      </section>
    </div>
  );
}
