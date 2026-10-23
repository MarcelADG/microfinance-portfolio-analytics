import {
  BarChart3,
  ClipboardCheck,
  DatabaseZap,
  Factory,
  Globe2,
  LayoutDashboard,
  MapPinned,
  PiggyBank,
  TrendingUp,
  Users,
} from "lucide-react";

const icons = {
  overview: LayoutDashboard,
  repayment: TrendingUp,
  loanTypes: PiggyBank,
  collections: ClipboardCheck,
  borrowers: Users,
  geography: MapPinned,
  occupation: Factory,
  quality: DatabaseZap,
  integration: DatabaseZap,
};

export const navItems = [
  { id: "overview", label: "Executive Overview" },
  { id: "repayment", label: "Repayment Trends" },
  { id: "loanTypes", label: "Loan Type Performance" },
  { id: "collections", label: "Collection Priorities" },
  { id: "borrowers", label: "Borrower Segments" },
  { id: "geography", label: "Geography Analysis" },
  { id: "occupation", label: "Occupation Analysis" },
  { id: "quality", label: "Data Quality & Assumptions" },
  { id: "integration", label: "Source Integration & Cohorts" },
];

export function Layout({ activePage, onPageChange, children, metadata }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">
            <Globe2 size={22} />
          </div>
          <div>
            <div className="brand-title">Microfinance Analytics</div>
            <div className="brand-subtitle">Synthetic portfolio demonstration</div>
          </div>
        </div>
        <nav className="nav-list" aria-label="Dashboard navigation">
          {navItems.map((item) => {
            const Icon = icons[item.id] || BarChart3;
            return (
              <button
                className={`nav-item ${activePage === item.id ? "active" : ""}`}
                key={item.id}
                onClick={() => onPageChange(item.id)}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="sidebar-note">
          <strong>Source</strong>
          <span>{metadata?.source_workbook || "output/microfinance_cleaned_eda.xlsx"}</span>
        </div>
      </aside>
      <main className="main-content">
        <div className="synthetic-banner" role="note"><strong>SYNTHETIC DEMONSTRATION.</strong> All amounts, identifiers, dates, places and profile fields are fictional. No company or customer data is shown.</div>
        {children}
      </main>
    </div>
  );
}
