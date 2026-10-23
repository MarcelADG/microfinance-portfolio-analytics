import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { MethodologyNote } from "../components/MethodologyNote";
import { PageHeader } from "../components/PageHeader";
import { SortableTable } from "../components/SortableTable";
import { formatCurrency, formatNumber } from "../utils/formatters";

export function SourceIntegration({ data }) {
  const demo = data.integration;
  const r = demo.reconciliation;
  const eligibility = demo.cohort_eligibility[0];
  const chartRows = [30, 60, 90].map((day) => {
    const point = { day: `Day ${day}` };
    demo.fixed_cohort_horizons.filter((row) => row.horizon_days === day).forEach((row) => { point[row.product] = row.principal_receipt_ratio_pct; });
    return point;
  });
  const passCount = demo.checks.filter((row) => row.passed).length;

  return (
    <>
      <PageHeader eyebrow="Synthetic source integration" title="Reconcile extracts before comparing cohorts" description="An independently invented scenario demonstrates repeated keys, an intentionally changed loan assignment, partial extract coverage and a consistent observation window." />

      <section className="kpi-grid compact">
        <KpiCard label="Synthetic new activities" value={formatNumber(r.new_keys)} helper="Admitted after transaction-key comparison" />
        <KpiCard label="Exact repeated keys" value={formatNumber(r.exact_repeats)} helper="Ignored on the next ingest" />
        <KpiCard label="Quarantined revisions" value={formatNumber(r.quarantined_revisions)} helper="Deliberately injected fictional test case" tone="warning" />
        <KpiCard label="Fixed eligible loan IDs" value={formatNumber(eligibility.fixed_eligible_loan_ids)} helper="Same observed sample at all three horizons" tone="accent" />
      </section>

      <MethodologyNote title="Synthetic results and decision boundaries">
        <p>Every record, date and amount on this page is fictional. The generator creates both extracts in memory from an invented sample and deliberately changes one shared key's loan assignment.</p>
        <p>Blind append would count {formatCurrency(r.overlap_principal_idr)} of synthetic principal twice. The accepted union retains earlier versions, ignores unchanged repeats, quarantines revisions and admits new keys. Both candidate loan aliases are excluded from cohort comparison.</p>
        <p>The incoming extract selects recent originations. Missing older-book receipts prevent a current whole-book balance. Coverage below refers to the earlier synthetic snapshot.</p>
      </MethodologyNote>

      <SortableTable title="Synthetic extract coverage" rows={demo.source_summary} columns={[
        { key: "source", label: "Fictional source" },
        { key: "activities", label: "Activities", type: "number", align: "right" },
        { key: "loan_identifiers", label: "Loan IDs", type: "number", align: "right" },
        { key: "origination_min", label: "First origination", type: "date" },
        { key: "origination_max", label: "Last origination", type: "date" },
        { key: "receipt_cutoff", label: "Latest observed receipt", type: "date" },
      ]} />

      <SortableTable title="Earlier positive-balance loan IDs in the incoming slice" subtitle="Synthetic historical derived amounts. Identifier overlap does not certify complete receipt coverage or resolve candidate aliases." rows={demo.prior_book_coverage} columns={[
        { key: "coverage", label: "Coverage" },
        { key: "earlier_positive_remaining_loan_ids", label: "Earlier loan IDs", type: "number", align: "right" },
        { key: "earlier_derived_remaining_idr", label: "Earlier derived remaining", type: "compactCurrency", align: "right" },
      ]} />

      <ChartCard title="Synthetic principal receipts by loan age" subtitle={`A common ${formatNumber(eligibility.fixed_eligible_loan_ids)}-loan observed sample has elapsed 90 days. Product denominators stay fixed across all horizons.`}>
        <ResponsiveContainer width="100%" height={330}>
          <LineChart data={chartRows} margin={{ right: 25, left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="day" /><YAxis tickFormatter={(value) => `${value}%`} />
            <Tooltip formatter={(value) => `${Number(value).toFixed(2)}%`} /><Legend />
            <Line dataKey="KF" name="KF (synthetic)" stroke="#2f6f73" strokeWidth={3} />
            <Line dataKey="KM" name="KM (synthetic)" stroke="#7a5c99" strokeWidth={3} />
            <Line dataKey="BREG" name="BREG (synthetic)" stroke="#b05b42" strokeWidth={3} />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      <SortableTable title="Common-sample horizon calculations" subtitle="Cumulative generated principal received on day 0 through day H, divided by fictional original principal. These are receipt ratios, not delinquency or default rates." rows={demo.fixed_cohort_horizons} columns={[
        { key: "product", label: "Product" },
        { key: "horizon_days", label: "Horizon days", type: "number", align: "right" },
        { key: "eligible_loans", label: "Same eligible loan IDs", type: "number", align: "right" },
        { key: "eligible_original_principal_idr", label: "Same original principal", type: "compactCurrency", align: "right" },
        { key: "principal_by_horizon_idr", label: "Generated principal received", type: "compactCurrency", align: "right" },
        { key: "principal_receipt_ratio_pct", label: "Receipt ratio (%)", type: "decimal", align: "right" },
      ]} />

      <SortableTable title="Injected revision review queue" rows={demo.quarantine} columns={[
        { key: "transaction_key", label: "Invented activity ID" },
        { key: "legacy_loan_key", label: "Earlier fictional loan ID" },
        { key: "incoming_loan_key", label: "Incoming candidate alias" },
        { key: "disposition", label: "Decision" },
      ]} />

      <SortableTable title={`Synthetic method checks: ${passCount}/${demo.checks.length} passed`} rows={demo.checks.map((row) => ({ ...row, result: row.passed ? "PASS" : "FAIL" }))} columns={[
        { key: "check", label: "Control" },
        { key: "observed", label: "Observed", type: "number", align: "right" },
        { key: "expected", label: "Expected", type: "number", align: "right" },
        { key: "result", label: "Result" },
      ]} />
      <MethodologyNote title="Reproduce the public analysis">
        <p>Run <code>python scripts/generate_synthetic_demo.py</code>. The shared generator calls <code>scripts/synthetic_member_history.py</code> and executes <code>sql/07_source_integration_demo.sql</code>. No private source is needed.</p>
        <p>Latest synthetic receipt date: {demo.scenario.incoming_receipt_cutoff}. Calendar eligibility does not establish source completeness. Product behavior follows invented simulation rules and supports no real lending recommendation.</p>
      </MethodologyNote>
    </>
  );
}
