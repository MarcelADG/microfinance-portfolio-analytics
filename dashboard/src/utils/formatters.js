export function formatCurrency(value, options = {}) {
  const numeric = Number(value || 0);
  const { compact = false } = options;
  if (!compact) {
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      maximumFractionDigits: 0,
    }).format(numeric);
  }
  const abs = Math.abs(numeric);
  if (abs >= 1_000_000_000) return `Rp ${(numeric / 1_000_000_000).toFixed(1)}bn`;
  if (abs >= 1_000_000) return `Rp ${(numeric / 1_000_000).toFixed(1)}mn`;
  if (abs >= 1_000) return `Rp ${(numeric / 1_000).toFixed(1)}k`;
  return `Rp ${numeric.toFixed(0)}`;
}

export function formatNumber(value) {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(Number(value || 0));
}

export function formatDecimal(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "Unavailable";
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(Number(value));
}

export function formatPercent(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "Unavailable";
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

export function formatDate(value) {
  if (!value) return "Unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  // Calendar dates describe a reporting day, rather than a local instant.
  const calendarOptions = /^\d{4}-\d{2}-\d{2}$/.test(String(value)) ? { timeZone: "UTC" } : {};
  return new Intl.DateTimeFormat("en-GB", { year: "numeric", month: "short", day: "2-digit", ...calendarOptions }).format(date);
}

export function formatCell(value, type) {
  if (value === null || value === undefined || value === "") return "Unavailable";
  if (type === "currency") return formatCurrency(value);
  if (type === "compactCurrency") return formatCurrency(value, { compact: true });
  if (type === "percent") return formatPercent(value);
  if (type === "number") return formatNumber(value);
  if (type === "decimal") return formatDecimal(value);
  if (type === "date") return formatDate(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}
