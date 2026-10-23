import {
  Bar,
  BarChart,
  CartesianGrid,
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
import { formatCurrency, formatDecimal, formatNumber } from "../utils/formatters";

function buildTrendInsights(repaymentRows) {
  if (!repaymentRows.length) return [];
  const highestCollection = topN(repaymentRows, "total_paid", 1)[0];
  const highestPenalty = topN(repaymentRows, "penalty_paid", 1)[0];
  const lateSpike = topN(repaymentRows, "late_payment_rows", 1)[0];
  return [
    highestCollection
      ? {
          title: `${highestCollection.month} had the highest observed collections`,
          detail: `${formatCurrency(highestCollection.total_paid, { compact: true })} collected in the filtered view.`,
          severity: "info",
        }
      : null,
    highestPenalty
      ? {
          title: `${highestPenalty.month} had the highest penalty activity`,
          detail: `${formatCurrency(highestPenalty.penalty_paid, { compact: true })} in observed penalties.`,
          severity: "warning",
        }
      : null,
    lateSpike
      ? {
          title: `${lateSpike.month} had the largest late-payment row count`,
          detail: `${formatNumber(lateSpike.late_payment_rows)} installment rows were flagged late.`,
          severity: "warning",
        }
      : null,
  ].filter(Boolean);
}

export function RepaymentTrends({ data, filters }) {
  const repayment = aggregateMonthly(data.monthly.repayment_segments, filters, "payment_month_year");
  const disbursement = aggregateMonthly(data.monthly.disbursement_segments, filters, "loan_month_year");
  const insights = buildTrendInsights(repayment);

  const totals = repayment.reduce(
    (acc, row) => {
      acc.principal += row.principal_paid || 0;
      acc.interest += row.interest_paid || 0;
      acc.penalty += row.penalty_paid || 0;
      acc.total += row.total_paid || 0;
      acc.lateRows += row.late_payment_rows || 0;
      acc.daysLateSum += row.days_late_weighted_sum || 0;
      acc.daysLateCount += row.days_late_count || 0;
      return acc;
    },
    { principal: 0, interest: 0, penalty: 0, total: 0, lateRows: 0, daysLateSum: 0, daysLateCount: 0 }
  );

  return (
    <>
      <PageHeader
        eyebrow="Repayment Trends"
        title="Collections, Repayment, and Late-Payment Movement"
        description="Payment-month trends are calculated from installment activity in the cleaned workbook and can be filtered by supported borrower and loan dimensions."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Principal Paid" value={formatCurrency(totals.principal, { compact: true })} />
        <KpiCard label="Interest Paid" value={formatCurrency(totals.interest, { compact: true })} />
        <KpiCard label="Penalty Paid" value={formatCurrency(totals.penalty, { compact: true })} tone="warning" />
        <KpiCard label="Total Collected" value={formatCurrency(totals.total, { compact: true })} />
        <KpiCard label="Late Payment Rows" value={formatNumber(totals.lateRows)} tone="warning" />
        <KpiCard label="Average Days Late" value={formatDecimal(totals.daysLateCount ? totals.daysLateSum / totals.daysLateCount : 0)} />
      </section>

      <InsightCards insights={insights} />

      <section className="dashboard-grid two">
        <ChartCard title="Repayment Components by Month" subtitle="Stacked bars show principal as the largest component, with smaller interest and penalty components.">
          {repayment.length ? (
            <ResponsiveContainer width="100%" height={320}>
              <BarChart data={repayment}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="month" minTickGap={24} />
                <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
                <Tooltip formatter={(value) => formatCurrency(value)} />
                <Legend />
                <Bar dataKey="principal_paid" name="Principal paid" stackId="repayment" fill="#2f6f73" />
                <Bar dataKey="interest_paid" name="Interest paid" stackId="repayment" fill="#7a5c99" />
                <Bar dataKey="penalty_paid" name="Penalty paid" stackId="repayment" fill="#b05b42" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState />
          )}
        </ChartCard>

        <ChartCard title="Disbursement vs Total Collected" subtitle="Loan-month disbursements compared with payment-month collections.">
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={mergeMonthly(disbursement, repayment)}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" minTickGap={24} />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Legend />
              <Line dataKey="total_disbursed" name="Total disbursed" stroke="#2f6f73" strokeWidth={2} dot={false} />
              <Line dataKey="total_paid" name="Total collected" stroke="#9a6b32" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Late Payment Rows by Month" subtitle="Count of installment rows flagged late.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={repayment}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" minTickGap={24} />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Bar dataKey="late_payment_rows" name="Late payment rows" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Average Days Late by Month" subtitle="Average across late rows with positive days late.">
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={repayment}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" minTickGap={24} />
              <YAxis />
              <Tooltip formatter={(value) => formatDecimal(value)} />
              <Line dataKey="average_days_late" name="Average days late" stroke="#7a5c99" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Monthly Repayment Detail"
        rows={repayment}
        defaultSort={{ key: "month", direction: "desc" }}
        columns={[
          { key: "month", label: "Month" },
          { key: "principal_paid", label: "Principal Paid", type: "compactCurrency", align: "right" },
          { key: "interest_paid", label: "Interest Paid", type: "compactCurrency", align: "right" },
          { key: "penalty_paid", label: "Penalty Paid", type: "compactCurrency", align: "right" },
          { key: "total_paid", label: "Total Collected", type: "compactCurrency", align: "right" },
          { key: "late_payment_rows", label: "Late Rows", type: "number", align: "right" },
          { key: "average_days_late", label: "Avg Days Late", type: "decimal", align: "right" },
        ]}
      />

      <MethodologyNote title="Time-Series Note">
        <p>Latest month may be partial due to the export cutoff date.</p>
      </MethodologyNote>
    </>
  );
}

function mergeMonthly(disbursement, repayment) {
  const months = new Map();
  disbursement.forEach((row) => months.set(row.month, { month: row.month, total_disbursed: row.total_disbursed || 0, total_paid: 0 }));
  repayment.forEach((row) => {
    const current = months.get(row.month) || { month: row.month, total_disbursed: 0, total_paid: 0 };
    current.total_paid = row.total_paid || 0;
    months.set(row.month, current);
  });
  return Array.from(months.values()).sort((a, b) => a.month.localeCompare(b.month));
}
