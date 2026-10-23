const DATA_FILES = {
  portfolio: "/data/portfolio_summary.json",
  monthly: "/data/monthly_trends.json",
  loanTypes: "/data/loan_type_performance.json",
  collection: "/data/collection_priorities.json",
  borrowers: "/data/borrower_segments.json",
  geography: "/data/geography_summary.json",
  occupation: "/data/occupation_summary.json",
  quality: "/data/data_quality_summary.json",
  definitions: "/data/kpi_definitions.json",
  assumptions: "/data/assumptions.json",
  integration: "/data/source_integration_demo.json",
};

export async function loadDashboardData() {
  const entries = await Promise.all(
    Object.entries(DATA_FILES).map(async ([key, url]) => {
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`Could not load ${url}: ${response.status} ${response.statusText}`);
      }
      return [key, await response.json()];
    })
  );
  return Object.fromEntries(entries);
}
