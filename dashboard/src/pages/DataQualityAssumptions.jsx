import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { formatNumber } from "../utils/formatters";

export function DataQualityAssumptions({ data }) {
  const quality = data.quality;
  const cards = quality.summary_cards || {};
  const severityRows = summarizeSeverity(quality.data_quality_report || []);

  return (
    <>
      <PageHeader
        eyebrow="Data Quality & Assumptions"
        title="Validation, Definitions, and Decision-Support Boundaries"
        description="This page documents the checks, assumptions, KPI definitions, privacy controls, and automation evidence behind the dashboard."
      />

      <section className="kpi-grid compact">
        <KpiCard label="Data Quality Warnings" value={formatNumber(cards.data_quality_warning_count)} tone="warning" />
        <KpiCard label="Member Quality Warnings" value={formatNumber(cards.member_quality_warning_count)} tone="warning" />
        <KpiCard label="Balance Validation Issue Count" value={formatNumber(cards.balance_validation_issue_count)} />
        <KpiCard label="Dictionary Columns" value={formatNumber(cards.data_dictionary_columns)} />
      </section>

      <section className="dashboard-grid two">
        <ChartCard title="Data Quality Checks by Severity" subtitle="Counts from Data_Quality_Report.">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={severityRows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="severity" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="count" name="Checks" fill="#2f6f73" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <section className="quality-panel">
          <h2>Privacy / PII Controls</h2>
          <ul>
            {(quality.privacy_controls || []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      </section>

      <SortableTable
        title="Data Quality Report"
        rows={quality.data_quality_report || []}
        defaultSort={{ key: "severity", direction: "desc" }}
        columns={[
          { key: "category", label: "Category" },
          { key: "check", label: "Check" },
          { key: "value", label: "Value" },
          { key: "severity", label: "Severity" },
          { key: "notes", label: "Notes" },
          { key: "column_name", label: "Column" },
          { key: "missing_count", label: "Missing Count", type: "number", align: "right" },
        ]}
      />

      <SortableTable
        title="Member Data Quality"
        rows={quality.member_data_quality || []}
        columns={[
          { key: "quality_check", label: "Check" },
          { key: "value", label: "Value" },
          { key: "severity", label: "Severity" },
          { key: "explanation", label: "Explanation" },
        ]}
      />

      <SortableTable
        title="Loan Balance Validation Checks"
        rows={quality.loan_balance_validation_summary || []}
        columns={[
          { key: "validation_check", label: "Validation Check" },
          { key: "issue_count", label: "Issue Count", type: "number", align: "right" },
          { key: "severity", label: "Severity" },
          { key: "explanation", label: "Explanation" },
          { key: "loan_display_id_examples", label: "Anonymized Loan Examples" },
        ]}
      />

      <SortableTable
        title="KPI Definitions"
        rows={data.definitions.definitions || []}
        columns={[
          { key: "kpi_name", label: "KPI" },
          { key: "definition", label: "Definition" },
          { key: "formula_logic", label: "Formula Logic" },
          { key: "required_columns", label: "Required Columns" },
          { key: "supported_confidently", label: "Supported" },
          { key: "notes_limitations", label: "Notes / Limitations" },
        ]}
      />

      <SortableTable
        title="Assumptions and Limitations"
        rows={data.assumptions.assumptions || []}
        columns={[
          { key: "topic", label: "Topic" },
          { key: "assumption_or_limitation", label: "Assumption / Limitation" },
        ]}
      />

      <SortableTable
        title="Automation Log"
        rows={quality.automation_log || []}
        columns={[
          { key: "timestamp", label: "Timestamp" },
          { key: "history_file", label: "History File" },
          { key: "member_file", label: "Member File" },
          { key: "output_file", label: "Output File" },
          { key: "rows_processed", label: "Rows Processed", type: "number", align: "right" },
          { key: "data_quality_warning_count", label: "DQ Warnings", type: "number", align: "right" },
        ]}
      />

      <MethodologyNote title="Decision-Support Boundary">
        <p>The source data is installment-level, so loan amounts repeat across payment rows and must be counted once per loan for disbursement KPIs.</p>
        <p>Gender codes were translated for dashboard readability: L = Male, P = Female.</p>
        <p>{data.assumptions.estimated_remaining_principal_definition}</p>
        <p>Latest month may be partial due to the export cutoff date.</p>
        <p>The public dashboard contains only generated synthetic records. No company exports or customer records are published.</p>
        <p>The app is an analytical decision-support dashboard, not an official accounting system.</p>
      </MethodologyNote>
    </>
  );
}

function summarizeSeverity(rows) {
  const grouped = new Map();
  rows.forEach((row) => {
    const severity = row.severity || "unknown";
    grouped.set(severity, (grouped.get(severity) || 0) + 1);
  });
  return Array.from(grouped.entries()).map(([severity, count]) => ({ severity, count }));
}
