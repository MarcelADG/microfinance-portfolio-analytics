import { AlertTriangle, CheckCircle2, Info } from "lucide-react";

const iconMap = {
  warning: AlertTriangle,
  methodology: CheckCircle2,
  info: Info,
};

export function InsightCards({ insights = [] }) {
  if (!insights.length) return null;
  return (
    <section className="insight-grid">
      {insights.map((insight, index) => {
        const Icon = iconMap[insight.severity] || Info;
        return (
          <article className={`insight-card ${insight.severity || "info"}`} key={`${insight.title}-${index}`}>
            <Icon size={18} />
            <div>
              <h3>{insight.title}</h3>
              <p>{insight.detail}</p>
            </div>
          </article>
        );
      })}
    </section>
  );
}
