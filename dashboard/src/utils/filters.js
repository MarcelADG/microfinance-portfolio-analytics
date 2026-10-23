const FILTER_FIELDS = ["loan_type", "district", "occupation_category", "gender", "age_band"];

export function defaultFilters(summary) {
  const months = summary?.filters?.months || [];
  return {
    fromMonth: months[0] || "",
    toMonth: months[months.length - 1] || "",
    loan_type: "All",
    district: "All",
    occupation_category: "All",
    gender: "All",
    age_band: "All",
  };
}

export function rowMatchesFilters(row, filters, monthField) {
  if (!row) return false;
  if (monthField) {
    const month = row[monthField];
    if (filters.fromMonth && month && month < filters.fromMonth) return false;
    if (filters.toMonth && month && month > filters.toMonth) return false;
  }
  return FILTER_FIELDS.every((field) => {
    if (!filters[field] || filters[field] === "All") return true;
    return String(row[field] ?? "Unknown") === filters[field];
  });
}

export function filterRows(rows = [], filters = {}, monthField) {
  return rows.filter((row) => rowMatchesFilters(row, filters, monthField));
}

export function aggregateMonthly(rows = [], filters = {}, monthField = "payment_month_year") {
  const grouped = new Map();
  filterRows(rows, filters, monthField).forEach((row) => {
    const month = row[monthField];
    if (!month) return;
    if (!grouped.has(month)) {
      grouped.set(month, {
        month,
        loan_count: 0,
        borrower_count: 0,
        total_disbursed: 0,
        principal_repaid: 0,
        estimated_remaining_principal: 0,
        paid_off_loans: 0,
        installment_rows: 0,
        active_loans_with_payments: 0,
        principal_paid: 0,
        interest_paid: 0,
        penalty_paid: 0,
        total_paid: 0,
        late_payment_rows: 0,
        days_late_weighted_sum: 0,
        days_late_count: 0,
      });
    }
    const target = grouped.get(month);
    Object.keys(target).forEach((key) => {
      if (key !== "month" && typeof row[key] === "number") target[key] += row[key];
    });
  });
  return Array.from(grouped.values())
    .map((row) => ({
      ...row,
      average_days_late: row.days_late_count ? row.days_late_weighted_sum / row.days_late_count : 0,
      principal_repayment_rate: row.total_disbursed ? row.principal_repaid / row.total_disbursed : null,
      average_loan_size: row.loan_count ? row.total_disbursed / row.loan_count : 0,
    }))
    .sort((a, b) => a.month.localeCompare(b.month));
}

export function aggregateBy(rows = [], dimension, metrics = [], filters = {}) {
  const grouped = new Map();
  filterRows(rows, filters).forEach((row) => {
    const label = row[dimension] || "Unknown";
    if (!grouped.has(label)) grouped.set(label, { [dimension]: label });
    const target = grouped.get(label);
    metrics.forEach((metric) => {
      target[metric] = (target[metric] || 0) + Number(row[metric] || 0);
    });
  });
  return Array.from(grouped.values());
}

export function topN(rows = [], metric, n = 10) {
  return [...rows].sort((a, b) => Number(b[metric] || 0) - Number(a[metric] || 0)).slice(0, n);
}

export function matchesSearch(row, search, columns) {
  if (!search) return true;
  const needle = search.toLowerCase();
  return columns.some((column) => String(row[column.key] ?? "").toLowerCase().includes(needle));
}
