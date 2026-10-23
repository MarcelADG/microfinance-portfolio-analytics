import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { topN } from "../utils/filters";
import { formatCurrency, formatNumber, formatPercent } from "../utils/formatters";

export function OccupationAnalysis({ data }) {
  const category = data.occupation.category_summary || [];
  const review = data.occupation.values_needing_review || [];
  const rules = data.occupation.standardization_rule_summary || [];
  const topBorrowers = topN(category, "borrower_count", 12);
  const topDisbursed = topN(category, "total_disbursed", 12);
  const topRemaining = topN(category, "estimated_remaining_principal", 12);
  const highestLate = [...category].sort((a, b) => (b.late_payment_rate || 0) - (a.late_payment_rate || 0)).slice(0, 12);
  const reviewCount = review.length;

  return (
    <>
      <PageHeader
        eyebrow="Occupation Analysis"
        title="Occupation Categories and Standardization Review"
        description="Portfolio performance by rule-based occupation categories, plus genuinely ambiguous or unmapped raw occupation values that remain reviewable."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Occupation Categories" value={formatNumber(category.length)} />
        <KpiCard label="Review Values Shown" value={formatNumber(reviewCount)} tone="warning" />
        <KpiCard label="Standardization Rules" value={formatNumber(new Set(rules.map((row) => row.occupation_standardization_rule)).size)} />
        <KpiCard label="Largest Category" value={topBorrowers[0]?.occupation_category || "Unavailable"} helper={topBorrowers[0] ? `${formatNumber(topBorrowers[0].borrower_count)} borrowers` : ""} />
      </section>

      <section className="dashboard-grid two">
        <ChartCard title="Top Occupation Categories by Borrower Count" subtitle="Category scale across borrowers.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topBorrowers} layout="vertical" margin={{ left: 135 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" />
              <YAxis type="category" dataKey="occupation_category" width={132} />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Bar dataKey="borrower_count" name="Borrowers" fill="#2f6f73" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Occupation Categories by Total Disbursed" subtitle="Exposure by category.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topDisbursed} layout="vertical" margin={{ left: 135 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="occupation_category" width={132} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="total_disbursed" name="Total disbursed" fill="#7a5c99" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Estimated Remaining Principal by Occupation" subtitle="Where estimated unpaid principal is concentrated.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topRemaining} layout="vertical" margin={{ left: 135 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="occupation_category" width={132} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Repayment and Late Rates by Occupation" subtitle="Highest late-loan-rate categories shown.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={highestLate} layout="vertical" margin={{ left: 135 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <YAxis type="category" dataKey="occupation_category" width={132} />
              <Tooltip formatter={(value) => formatPercent(value)} />
              <Legend />
              <Bar dataKey="principal_repayment_rate" name="Repayment rate" fill="#2f6f73" />
              <Bar dataKey="late_payment_rate" name="Late loan rate" fill="#b05b42" />
              <Bar dataKey="penalty_loan_rate" name="Penalty loan rate" fill="#7a5c99" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Occupation Category Performance"
        rows={category}
        defaultSort={{ key: "estimated_remaining_principal", direction: "desc" }}
        columns={[
          { key: "occupation_category", label: "Occupation Category" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
          { key: "penalty_loan_rate", label: "Penalty Loan Rate", type: "percent", align: "right" },
        ]}
      />

      <SortableTable
        title="Occupation Values Needing Review"
        subtitle="These values were left for manual review because they are blank, invalid, location-only, unclear acronyms, or genuinely ambiguous. Valid occupations are mapped to the closest rule-based analytical category where possible."
        rows={review}
        defaultSort={{ key: "borrower_count", direction: "desc" }}
        columns={[
          { key: "occupation_raw", label: "Raw Occupation" },
          { key: "occupation_clean", label: "Cleaned Occupation" },
          { key: "occupation_category", label: "Assigned Category" },
          { key: "occupation_standardization_rule", label: "Rule" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right", help: "Unique portfolio borrowers with loan history." },
          { key: "source_rows", label: "Source Rows", type: "number", align: "right", help: "Cleaned member-profile source rows, including members without loan history." },
          { key: "loan_count", label: "Loans", type: "number", align: "right", help: "Unique loans with loan history." },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
        ]}
      />

      <SortableTable
        title="Rule-Based Occupation Standardization Summary"
        rows={rules}
        defaultSort={{ key: "borrower_count", direction: "desc" }}
        columns={[
          { key: "occupation_standardization_rule", label: "Rule" },
          { key: "occupation_category", label: "Category" },
          { key: "needs_occupation_review", label: "Needs Review" },
          { key: "raw_value_count", label: "Raw Values", type: "number", align: "right" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right", help: "Unique portfolio borrowers with loan history." },
          { key: "source_rows", label: "Source Rows", type: "number", align: "right", help: "Cleaned member-profile source rows, including members without loan history." },
          { key: "loan_count", label: "Loans", type: "number", align: "right", help: "Unique loans with loan history." },
        ]}
      />

      <MethodologyNote>
        <p>{data.occupation.methodology_note}</p>
      </MethodologyNote>
    </>
  );
}
