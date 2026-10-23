import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { topN } from "../utils/filters";
import { formatCurrency, formatNumber, formatPercent } from "../utils/formatters";

function demographic(data, field) {
  return (data.borrowers.demographics || []).filter((row) => row.segment_field === field && row.segment_value !== "Unknown");
}

export function BorrowerSegments({ data }) {
  const borrowerType = data.borrowers.borrower_type_segments || [];
  const occupation = topN(data.occupation.category_summary || [], "borrower_count", 10);
  const gender = demographic(data, "gender");
  const age = demographic(data, "age_band");
  const distribution = data.borrowers.loan_count_distribution || [];
  const repeatSummary = Object.fromEntries((data.borrowers.repeat_summary || []).map((row) => [row.metric, row.value]));

  return (
    <>
      <PageHeader
        eyebrow="Borrower Segments"
        title="Member and Borrower Profile Analysis"
        description="Segment-level view of repeat borrowing, borrower concentration, demographics, and repayment performance."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Borrowers" value={formatNumber(repeatSummary.borrower_count || 0)} />
        <KpiCard label="Repeat Borrowers" value={formatNumber(repeatSummary.repeat_borrower_count || 0)} />
        <KpiCard label="Repeat Borrower Rate" value={formatPercent(repeatSummary.repeat_borrower_rate || 0)} />
        <KpiCard label="Avg Loans per Borrower" value={Number(repeatSummary.average_loans_per_borrower || 0).toFixed(2)} />
      </section>

      <section className="dashboard-grid two">
        <ChartCard title="First-Time vs Repeat Borrowers" subtitle="Derived from borrower loan counts in Cleaned_Data.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={borrowerType}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="borrower_segment" />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Legend />
              <Bar dataKey="borrower_count" name="Borrowers" fill="#2f6f73" />
              <Bar dataKey="loan_count" name="Loans" fill="#9a6b32" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Loan Count Distribution per Borrower" subtitle="Number of borrowers by observed loan count.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={distribution}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="borrower_loan_count" />
              <YAxis />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Bar dataKey="borrower_count" name="Borrowers" fill="#7a5c99" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Occupation Categories by Borrower Count" subtitle="Rule-based occupation categories from the pipeline.">
          <ResponsiveContainer width="100%" height={340}>
            <BarChart data={occupation} layout="vertical" margin={{ left: 130 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" />
              <YAxis type="category" dataKey="occupation_category" width={126} />
              <Tooltip formatter={(value) => formatNumber(value)} />
              <Bar dataKey="borrower_count" name="Borrowers" fill="#2f6f73" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Principal Repayment Rate by Age Band" subtitle="Segment rates from EDA_Member_Demographics.">
          <ResponsiveContainer width="100%" height={340}>
            <BarChart data={age}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="segment_value" />
              <YAxis tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <Tooltip formatter={(value) => formatPercent(value)} />
              <Legend />
              <Bar dataKey="principal_repayment_rate" name="Repayment rate" fill="#2f6f73" />
              <Bar dataKey="late_payment_rate" name="Late loan rate" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Estimated Remaining Principal by Gender" subtitle="Gender segments where available in the member data.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={gender}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="segment_value" />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Total Disbursed by Borrower Segment" subtitle="Repeat/first-time segment exposure.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={borrowerType}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="borrower_segment" />
              <YAxis tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="total_disbursed" name="Total disbursed" fill="#2f6f73" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="Segment Performance Table"
        subtitle="Gender, age-band, and occupation-category segment summaries from the cleaned EDA workbook."
        rows={data.borrowers.demographics || []}
        defaultSort={{ key: "estimated_remaining_principal", direction: "desc" }}
        columns={[
          { key: "segment_field", label: "Segment Field" },
          { key: "segment_value", label: "Segment" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
        ]}
      />

      <MethodologyNote>
        <p>Borrower segment views use aggregated EDA workbook tabs and safe non-PII fields from Cleaned_Data. Exact dates of birth are not exported.</p>
      </MethodologyNote>
    </>
  );
}
