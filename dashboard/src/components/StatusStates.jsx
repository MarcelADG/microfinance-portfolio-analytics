export function LoadingState() {
  return (
    <main className="status-screen">
      <div className="loader" />
      <h1>Loading dashboard data</h1>
      <p>Reading the generated synthetic demonstration JSON files.</p>
    </main>
  );
}

export function ErrorState({ error }) {
  return (
    <main className="status-screen error">
      <h1>Dashboard data could not be loaded</h1>
      <p>{error?.message || "Unknown loading error"}</p>
      <p>Run the export script and make sure the generated files exist under dashboard/public/data.</p>
    </main>
  );
}

export function EmptyState({ title = "No data", message = "No rows match the current filters." }) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      <p>{message}</p>
    </div>
  );
}
