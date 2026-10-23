import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard } from "../components/ChartCard";
import { InsightCards } from "../components/InsightCards";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { EmptyState } from "../components/StatusStates";
import { aggregateMonthly, topN } from "../utils/filters";
import { formatCurrency, formatNumber, formatPercent } from "../utils/formatters";

const statusColors = ["#2f6f73", "#9a6b32"];

export function ExecutiveOverview({ data, filters }) {
  const summary = data.portfolio;
  const kpis = summary.kpis;
  const disbursement = aggregateMonthly(data.monthly.disbursement_segments, filters, "loan_month_year");
  const repayment = aggregateMonthly(data.monthly.repayment_segments, filters, "payment_month_year");
  const loanTypes = data.loanTypes.scorecard || [];

  const remainingByType = topN(
    loanTypes.map((row) => ({ ...row, display_rate: row.late_payment_rate })),
    "estimated_remaining_principal",
    3
  );

  return (
    <>
      <PageHeader
        eyebrow="Executive Overview"
        title="Microfinance Portfolio Analytics"
        description="Track portfolio growth, repayment performance, estimated remaining principal, and collection priorities across loan products and borrower segments."
      />

      <section className="kpi-grid">
        <KpiCard label="Total Disbursed" value={formatCurrency(kpis.total_disbursed, { compact: true })} helper="Loan amount counted once per loan" />
        <KpiCard label="Total Collected" value={formatCurrency(kpis.total_collected, { compact: true })} helper="Observed principal, interest, penalties, and fees" />
        <KpiCard label="Principal Repaid" value={formatCurrency(kpis.principal_repaid, { compact: true })} helper={`Repayment rate ${formatPercent(kpis.principal_repayment_rate)}`} />
        <KpiCard label="Estimated Remaining Principal" value={formatCurrency(kpis.estimated_remaining_principal, { compact: true })} helper="Derived from exported repayment history" tone="warning" />
        <KpiCard label="Loan Count" value={formatNumber(kpis.loan_count)} helper={`${formatNumber(kpis.borrower_count)} unique borrowers`} />
        <KpiCard label="Active Loans" value={formatNumber(kpis.active_loans)} helper="Estimated unpaid principal > 0" tone="accent" />
        <KpiCard label="Late Loan Rate" value={formatPercent(kpis.late_loan_rate)} helper="Loans with any observed late-payment activity" tone="warning" />
        <KpiCard label="Penalty Loan Rate" value={formatPercent(kpis.penalty_loan_rate)} helper="Loans with any observed penalty activity" tone="warning" />
        <KpiCard label="Average Loan Size" value={formatCurrency(kpis.average_loan_size, { compact: true })} helper="Supported from loan-level table" />
      </section>

      <InsightCards insights={summary.insights} />

      <section className="dashboard-grid two">
        <ChartCard title="Monthly Disbursement Trend" subtitle="Loan-month totals, filtered where supported by Cleaned_Data.">
          {disbursement.length ? (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={disbursement}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="month" minTickGap={24} />
                <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
                <Tooltip formatter={(value) => formatCurrency(value)} />
                <Area type="monotone" dataKey="total_disbursed" name="Total disbursed" stroke="#2f6f73" fill="#9ac7bd" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState />
          )}
        </ChartCard>

        <ChartCard title="Monthly Collections Trend" subtitle="Observed payment-month collection activity.">
          {repayment.length ? (
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={repayment}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="month" minTickGap={24} />
                <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
                <Tooltip formatter={(value) => formatCurrency(value)} />
                <Legend />
                <Line type="monotone" dataKey="principal_paid" name="Principal paid" stroke="#2f6f73" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="interest_paid" name="Interest paid" stroke="#7a5c99" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="penalty_paid" name="Penalty paid" stroke="#b05b42" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState />
          )}
        </ChartCard>

        <ChartCard title="Active vs Paid-Off Loans" subtitle="Status based on estimated remaining principal and paid-off flag.">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={summary.active_vs_paid_off}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="status" />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Bar dataKey="loan_count" name="Loans">
                {summary.active_vs_paid_off.map((entry, index) => (
                  <Cell key={entry.status} fill={statusColors[index % statusColors.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Estimated Remaining Principal by Loan Type" subtitle="Product-level exposure using the workbook loan type field.">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={remainingByType}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="loan_type" />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Loan Type Scorecard"
        subtitle="loan_type/Dvs is product type, not branch."
        rows={loanTypes}
        defaultSort={{ key: "total_disbursed", direction: "desc" }}
        columns={[
          { key: "loan_type", label: "Loan Type" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Principal Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
          { key: "penalty_loan_rate", label: "Penalty Loan Rate", type: "percent", align: "right" },
        ]}
      />

      <MethodologyNote>
        <p>
          Estimated Remaining Principal is calculated as original loan amount minus cumulative principal paid to date, based on the latest available exported
          payment history. It is labeled estimated because it is derived from transaction history rather than pulled from an official balance column.
        </p>
        <p>Latest month may be partial due to the export cutoff date.</p>
      </MethodologyNote>
    </>
  );
}
