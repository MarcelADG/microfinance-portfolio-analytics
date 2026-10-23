import { ArrowDownRight, ArrowUpRight, Info } from "lucide-react";

export function KpiCard({ label, value, helper, tone = "neutral", trend }) {
  const TrendIcon = trend === "down" ? ArrowDownRight : ArrowUpRight;
  return (
    <section className={`kpi-card ${tone}`}>
      <div className="kpi-topline">
        <span>{label}</span>
        <Info size={15} />
      </div>
      <div className="kpi-value">{value}</div>
      {helper ? (
        <div className="kpi-helper">
          {trend ? <TrendIcon size={15} /> : null}
          <span>{helper}</span>
        </div>
      ) : null}
    </section>
  );
}
