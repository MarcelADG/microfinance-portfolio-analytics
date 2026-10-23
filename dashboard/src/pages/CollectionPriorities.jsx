import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { filterRows, topN } from "../utils/filters";
import { formatCurrency, formatNumber } from "../utils/formatters";

const priorityColors = {
  "High Collection Priority": "#b05b42",
  "Medium Collection Priority": "#c38b38",
  "Low Collection Priority": "#6a8f4e",
};

function groupByPriority(rows) {
  const grouped = new Map();
  rows.forEach((row) => {
    const key = row.priority_label || "Unclassified";
    if (!grouped.has(key)) {
      grouped.set(key, {
        priority_label: key,
        loan_count: 0,
        borrower_count_set: new Set(),
        estimated_remaining_principal: 0,
        late_loans: 0,
        penalty_loans: 0,
      });
    }
    const target = grouped.get(key);
    target.loan_count += 1;
    target.borrower_count_set.add(row.borrower_display_id);
    target.estimated_remaining_principal += row.estimated_remaining_principal || 0;
    if ((row.late_installment_count || 0) > 0) target.late_loans += 1;
    if ((row.penalty_paid || 0) > 0) target.penalty_loans += 1;
  });
  return Array.from(grouped.values()).map((row) => ({
    ...row,
    borrower_count: row.borrower_count_set.size,
    borrower_count_set: undefined,
  }));
}

function groupTop(rows, dimension) {
  const grouped = new Map();
  rows.forEach((row) => {
    const key = row[dimension] || "Unknown";
    if (!grouped.has(key)) grouped.set(key, { [dimension]: key, loan_count: 0, estimated_remaining_principal: 0 });
    const target = grouped.get(key);
    target.loan_count += 1;
    target.estimated_remaining_principal += row.estimated_remaining_principal || 0;
  });
  return topN(Array.from(grouped.values()), "estimated_remaining_principal", 10);
}

export function CollectionPriorities({ data, filters }) {
  const rows = data.collection.loans || [];
  const filtered = useMemo(() => filterRows(rows, filters), [rows, filters]);
  const summary = groupByPriority(filtered);
  const highRows = filtered.filter((row) => row.priority_label === "High Collection Priority");
  const topDistricts = groupTop(highRows, "district");
  const topOccupations = groupTop(highRows, "occupation_category");
  const highSummary = summary.find((row) => row.priority_label === "High Collection Priority") || {};
  const totalRemaining = filtered.reduce((sum, row) => sum + Number(row.estimated_remaining_principal || 0), 0);

  return (
    <>
      <PageHeader
        eyebrow="Collection Priorities"
        title="Rules-Based Collections Workbench"
        description="A transparent prioritization framework built from estimated unpaid principal, late-payment activity, penalty activity, and repayment progress."
      />

      <MethodologyNote title="Collection Priority Methodology">
        <p>{data.collection.framework.methodology_note}</p>
        <p>{data.collection.framework.help_text}</p>
        <p>
          <strong>High Collection Priority:</strong> {data.collection.framework.high_priority_rule}
        </p>
        <p>
          <strong>Medium Collection Priority:</strong> {data.collection.framework.medium_priority_rule}
        </p>
        <p>
          <strong>Low Collection Priority:</strong> {data.collection.framework.low_priority_rule}
        </p>
        <p>High remaining principal threshold used in this export: Rp {formatNumber(data.collection.framework.high_remaining_threshold)}.</p>
      </MethodologyNote>

      <section className="kpi-grid compact">
        <KpiCard label="Loans in Filter" value={formatNumber(filtered.length)} />
        <KpiCard label="High Collection Priority Loans" value={formatNumber(highSummary.loan_count || 0)} tone="warning" />
        <KpiCard label="High Collection Priority Borrowers" value={formatNumber(highSummary.borrower_count || 0)} tone="warning" />
        <KpiCard label="Filtered Estimated Remaining Principal" value={formatCurrency(totalRemaining, { compact: true })} />
        <KpiCard
          label="Estimated Remaining Principal in High Collection Priority Loans"
          value={formatCurrency(highSummary.estimated_remaining_principal || 0, { compact: true })}
          tone="warning"
        />
      </section>

      <section className="dashboard-grid two">
        <ChartCard title="Estimated Remaining Principal by Collection Priority" subtitle={data.collection.framework.help_text}>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={summary}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="priority_label" />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal">
                {summary.map((row) => (
                  <Cell key={row.priority_label} fill={priorityColors[row.priority_label] || "#64748b"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Historical Late/Penalty Activity by Collection Priority"
          subtitle="Counts of loans with observed late or penalty activity. Low Collection Priority may include paid-off loans with historical late/penalty activity."
        >
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={summary}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="priority_label" />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Legend />
              <Bar dataKey="late_loans" name="Late loans" fill="#b05b42" />
              <Bar dataKey="penalty_loans" name="Penalty loans" fill="#7a5c99" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Districts by High Collection Priority Estimated Remaining Principal" subtitle="Filtered high collection priority loans only.">
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={topDistricts} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="district" width={86} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated Remaining Principal in High Collection Priority Loans" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Occupations by High Collection Priority Estimated Remaining Principal" subtitle="Filtered high collection priority loans only.">
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={topOccupations} layout="vertical" margin={{ left: 130 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="occupation_category" width={126} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated Remaining Principal in High Collection Priority Loans" fill="#9a6b32" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Ranked Collection Priority Table"
        subtitle={data.collection.framework.help_text}
        rows={filtered}
        defaultSort={{ key: "priority_score", direction: "desc" }}
        pageSize={16}
        columns={[
          { key: "priority_label", label: "Collection Priority" },
          { key: "loan_display_id", label: "Loan Display ID", help: "Invented synthetic loan identifier." },
          { key: "borrower_display_id", label: "Borrower Display ID", help: "Invented synthetic borrower identifier." },
          { key: "priority_explanation", label: "Explanation" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_installment_count", label: "Late Rows", type: "number", align: "right" },
          { key: "max_days_late", label: "Max Days Late", type: "number", align: "right" },
          { key: "penalty_paid", label: "Penalty Paid", type: "compactCurrency", align: "right" },
          { key: "loan_type", label: "Loan Type" },
          { key: "district", label: "District" },
          { key: "occupation_category", label: "Occupation" },
          { key: "latest_payment_date", label: "Latest Payment", type: "date" },
          { key: "latest_due_date", label: "Latest Due", type: "date" },
        ]}
      />

      <MethodologyNote title="Privacy Note">
        <p>Search, sort and filter fictional records generated independently from company data. All identifiers, dates, places and amounts are synthetic.</p>
      </MethodologyNote>
    </>
  );
}
