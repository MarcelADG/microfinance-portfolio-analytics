import { useMemo, useState } from "react";
import { ArrowDownUp, Search } from "lucide-react";
import { formatCell } from "../utils/formatters";
import { matchesSearch } from "../utils/filters";
import { EmptyState } from "./StatusStates";

export function SortableTable({ rows = [], columns = [], title, subtitle, defaultSort, pageSize = 12 }) {
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState(defaultSort || { key: columns[0]?.key, direction: "asc" });
  const [visibleRows, setVisibleRows] = useState(pageSize);

  const sortedRows = useMemo(() => {
    const filtered = rows.filter((row) => matchesSearch(row, search, columns));
    return [...filtered].sort((a, b) => {
      const left = a[sort.key];
      const right = b[sort.key];
      const leftNumber = Number(left);
      const rightNumber = Number(right);
      let result;
      if (!Number.isNaN(leftNumber) && !Number.isNaN(rightNumber)) {
        result = leftNumber - rightNumber;
      } else {
        result = String(left ?? "").localeCompare(String(right ?? ""));
      }
      return sort.direction === "asc" ? result : -result;
    });
  }, [rows, search, sort, columns]);

  const toggleSort = (key) => {
    setSort((current) => ({
      key,
      direction: current.key === key && current.direction === "asc" ? "desc" : "asc",
    }));
  };

  return (
    <section className="table-card">
      <div className="table-header">
        <div>
          {title ? <h2>{title}</h2> : null}
          {subtitle ? <p>{subtitle}</p> : null}
        </div>
        <label className="table-search">
          <Search size={16} />
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search rows" />
        </label>
      </div>
      {!sortedRows.length ? (
        <EmptyState />
      ) : (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column.key} className={column.align === "right" ? "right" : ""}>
                      <button onClick={() => toggleSort(column.key)} title={column.help || `Sort by ${column.label}`}>
                        <span className={column.help ? "column-label has-help" : "column-label"} title={column.help || undefined}>
                          {column.label}
                        </span>
                        <ArrowDownUp size={13} />
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sortedRows.slice(0, visibleRows).map((row, index) => (
                  <tr key={`${row.loan_display_id || row.segment_value || row.bucket || row.priority_label || "row"}-${index}`}>
                    {columns.map((column) => (
                      <td key={column.key} className={column.align === "right" ? "right" : ""}>
                        {column.render ? column.render(row[column.key], row) : formatCell(row[column.key], column.type)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {visibleRows < sortedRows.length ? (
            <button className="secondary-button" onClick={() => setVisibleRows((current) => current + pageSize)}>
              Show more rows ({Math.min(visibleRows, sortedRows.length)} of {sortedRows.length})
            </button>
          ) : null}
        </>
      )}
    </section>
  );
}
