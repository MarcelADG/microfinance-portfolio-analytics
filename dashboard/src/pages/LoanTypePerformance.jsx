import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { InsightCards } from "../components/InsightCards";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { formatCurrency, formatDecimal, formatNumber, formatPercent } from "../utils/formatters";

function loanTypeInsights(rows) {
  if (!rows.length) return [];
  const largest = [...rows].sort((a, b) => b.total_disbursed - a.total_disbursed)[0];
  const highestLate = [...rows].sort((a, b) => b.late_payment_rate - a.late_payment_rate)[0];
  const highestPenalty = [...rows].sort((a, b) => b.penalty_loan_rate - a.penalty_loan_rate)[0];
  const largestRemaining = [...rows].sort((a, b) => b.estimated_remaining_principal - a.estimated_remaining_principal)[0];
  return [
    {
      title: `${largest.loan_type} has the largest disbursed base`,
      detail: `${formatCurrency(largest.total_disbursed, { compact: true })} total disbursed across ${formatNumber(largest.loan_count)} loans.`,
      severity: "info",
    },
    {
      title: `${highestLate.loan_type} shows the highest late-loan rate`,
      detail: `${formatPercent(highestLate.late_payment_rate)} of loans have observed late-payment activity.`,
      severity: "warning",
    },
    {
      title: `${highestPenalty.loan_type} shows the highest penalty-loan rate`,
      detail: `${formatPercent(highestPenalty.penalty_loan_rate)} of loans have observed penalty activity.`,
      severity: "warning",
    },
    {
      title: `${largestRemaining.loan_type} has the most estimated remaining principal`,
      detail: `${formatCurrency(largestRemaining.estimated_remaining_principal, { compact: true })} remains estimated as unpaid.`,
      severity: "methodology",
    },
  ];
}

export function LoanTypePerformance({ data }) {
  const rows = data.loanTypes.scorecard || [];
  const totals = rows.reduce(
    (acc, row) => {
      acc.loan_count += row.loan_count || 0;
      acc.total_disbursed += row.total_disbursed || 0;
      acc.remaining += row.estimated_remaining_principal || 0;
      acc.active += row.active_loans || 0;
      return acc;
    },
    { loan_count: 0, total_disbursed: 0, remaining: 0, active: 0 }
  );

  return (
    <>
      <PageHeader
        eyebrow="Loan Type Performance"
        title="KF, KM, and BREG Product Comparison"
        description="A product-level comparison across scale, repayment progress, late activity, penalty activity, and active-loan exposure."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Loan Types" value={formatNumber(rows.length)} helper="KF, KM, and BREG" />
        <KpiCard label="Total Loans" value={formatNumber(totals.loan_count)} />
        <KpiCard label="Total Disbursed" value={formatCurrency(totals.total_disbursed, { compact: true })} />
        <KpiCard label="Estimated Remaining Principal" value={formatCurrency(totals.remaining, { compact: true })} tone="warning" />
        <KpiCard label="Active Loans" value={formatNumber(totals.active)} />
      </section>

      <InsightCards insights={loanTypeInsights(rows)} />

      <section className="dashboard-grid two">
        <ChartCard title="Disbursed, Principal Repaid, and Estimated Remaining Principal" subtitle="Amounts are product-level workbook metrics.">
          <ResponsiveContainer width="100%" height={330}>
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="loan_type" />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Legend />
              <Bar dataKey="total_disbursed" name="Total disbursed" fill="#2f6f73" />
              <Bar dataKey="principal_repaid" name="Principal repaid" fill="#6a8f4e" />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Rate Comparison by Loan Type" subtitle="Repayment, late-loan, and penalty-loan rates.">
          <ResponsiveContainer width="100%" height={330}>
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="loan_type" />
              <YAxis tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <Tooltip formatter={(value) => formatPercent(value)} />
              <Legend />
              <Bar dataKey="principal_repayment_rate" name="Principal repayment rate" fill="#2f6f73" />
              <Bar dataKey="late_payment_rate" name="Late loan rate" fill="#b05b42" />
              <Bar dataKey="penalty_loan_rate" name="Penalty loan rate" fill="#7a5c99" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Paid-Off vs Active Loans" subtitle="Product-level status split.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="loan_type" />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Legend />
              <Bar dataKey="paid_off_loans" name="Paid off" fill="#6a8f4e" />
              <Bar dataKey="active_loans" name="Active / estimated unpaid" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Average Loan Size and Average Days Late" subtitle="Scale and late-payment intensity by product.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="loan_type" />
              <YAxis yAxisId="left" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis yAxisId="right" orientation="right" />
              <Tooltip formatter={(value, name) => (name === "Average days late" ? formatDecimal(value) : formatCurrency(value))} />
              <Legend />
              <Bar yAxisId="left" dataKey="average_loan_size" name="Average loan size" fill="#2f6f73" />
              <Bar yAxisId="right" dataKey="average_days_late" name="Average days late" fill="#9a6b32" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Loan Type Scorecard"
        subtitle="Dvs is treated as loan_type/product type, not branch."
        rows={rows}
        defaultSort={{ key: "total_disbursed", direction: "desc" }}
        columns={[
          { key: "loan_type", label: "Loan Type" },
          { key: "loan_type_description", label: "Description" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "principal_repaid", label: "Principal Repaid", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
          { key: "penalty_loan_rate", label: "Penalty Loan Rate", type: "percent", align: "right" },
        ]}
      />

      <MethodologyNote title="Product Type Note">
        <p>{data.loanTypes.note}</p>
      </MethodologyNote>
    </>
  );
}
