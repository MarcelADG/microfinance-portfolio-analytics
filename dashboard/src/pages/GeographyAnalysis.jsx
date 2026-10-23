import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { topN } from "../utils/filters";
import { formatCurrency, formatNumber, formatPercent } from "../utils/formatters";

export function GeographyAnalysis({ data }) {
  const district = data.geography.district_summary || [];
  const village = data.geography.village_summary || [];
  const city = data.geography.city_regency_summary || [];
  const priorityDistricts = data.geography.collection_priority_top_districts || [];
  const topDistrictsByDisbursed = topN(district, "total_disbursed", 12);
  const topVillagesByRemaining = topN(village, "estimated_remaining_principal", 12);
  const topDistrictsByLate = [...district].sort((a, b) => (b.late_payment_rate || 0) - (a.late_payment_rate || 0)).slice(0, 12);

  const totalDistricts = district.length;
  const totalVillages = village.length;
  const topDistrict = topDistrictsByDisbursed[0];

  return (
    <>
      <PageHeader
        eyebrow="Geography Analysis"
        title="Exposure and Repayment Patterns by Place"
        description="Ranked geography views across district, village, and city/regency fields from the cleaned workbook. Map coordinates are unavailable, so the dashboard uses bars and tables."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Districts" value={formatNumber(totalDistricts)} />
        <KpiCard label="Villages" value={formatNumber(totalVillages)} />
        <KpiCard label="City / Regency Values" value={formatNumber(city.length)} />
        <KpiCard label="Largest District by Disbursed" value={topDistrict?.segment_value || "Unavailable"} helper={topDistrict ? formatCurrency(topDistrict.total_disbursed, { compact: true }) : ""} />
      </section>

      <section className="dashboard-grid two">
        <ChartCard title="Top Districts by Total Disbursed" subtitle="District-level portfolio scale.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topDistrictsByDisbursed} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="segment_value" width={86} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="total_disbursed" name="Total disbursed" fill="#2f6f73" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Villages by Estimated Remaining Principal" subtitle="Village-level estimated unpaid principal concentration.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topVillagesByRemaining} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="segment_value" width={86} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated remaining principal" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Late Loan Rate by District" subtitle="Highest district-level late-loan rates.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={topDistrictsByLate} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <YAxis type="category" dataKey="segment_value" width={86} />
              <Tooltip formatter={(value) => formatPercent(value)} />
              <Bar dataKey="late_payment_rate" name="Late loan rate" fill="#9a6b32" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top Districts by High Collection Priority Estimated Remaining Principal" subtitle="Collection-priority overlay from rules-based framework.">
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={priorityDistricts} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => formatCurrency(value, { compact: true })} />
              <YAxis type="category" dataKey="district" width={86} />
              <Tooltip formatter={(value) => formatCurrency(value)} />
              <Bar dataKey="estimated_remaining_principal" name="Estimated Remaining Principal in High Collection Priority Loans" fill="#b05b42" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <SortableTable
        title="District Performance Table"
        rows={district}
        defaultSort={{ key: "estimated_remaining_principal", direction: "desc" }}
        columns={[
          { key: "segment_value", label: "District" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
          { key: "average_loan_size", label: "Average Loan Size", type: "compactCurrency", align: "right" },
        ]}
      />

      <SortableTable
        title="Village Performance Table"
        rows={village}
        defaultSort={{ key: "estimated_remaining_principal", direction: "desc" }}
        columns={[
          { key: "segment_value", label: "Village" },
          { key: "borrower_count", label: "Borrowers", type: "number", align: "right" },
          { key: "loan_count", label: "Loans", type: "number", align: "right" },
          { key: "total_disbursed", label: "Total Disbursed", type: "compactCurrency", align: "right" },
          { key: "estimated_remaining_principal", label: "Estimated Remaining Principal", type: "compactCurrency", align: "right" },
          { key: "principal_repayment_rate", label: "Repayment Rate", type: "percent", align: "right" },
          { key: "late_payment_rate", label: "Late Loan Rate", type: "percent", align: "right" },
        ]}
      />

      <MethodologyNote>
        <p>No map is shown because the workbook does not include latitude/longitude coordinates. Ranked bar charts and sortable tables are used instead.</p>
      </MethodologyNote>
    </>
  );
}
