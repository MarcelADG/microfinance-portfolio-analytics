import { SlidersHorizontal } from "lucide-react";

function SelectFilter({ label, value, options, onChange, disabled }) {
  return (
    <label className="filter-control">
      <span>{label}</span>
      <select value={value || "All"} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
        <option value="All">All</option>
        {(options || []).map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </label>
  );
}

export function FilterBar({ filters, options, onChange, note }) {
  const update = (key, value) => onChange({ ...filters, [key]: value });
  const months = options?.months || [];
  return (
    <section className="filter-bar">
      <div className="filter-title">
        <SlidersHorizontal size={18} />
        <span>Filters</span>
      </div>
      <label className="filter-control">
        <span>From month</span>
        <select value={filters.fromMonth || ""} onChange={(event) => update("fromMonth", event.target.value)}>
          {months.map((month) => (
            <option key={month} value={month}>
              {month}
            </option>
          ))}
        </select>
      </label>
      <label className="filter-control">
        <span>To month</span>
        <select value={filters.toMonth || ""} onChange={(event) => update("toMonth", event.target.value)}>
          {months.map((month) => (
            <option key={month} value={month}>
              {month}
            </option>
          ))}
        </select>
      </label>
      <SelectFilter label="Loan type" value={filters.loan_type} options={options?.loan_types} onChange={(value) => update("loan_type", value)} />
      <SelectFilter label="District" value={filters.district} options={options?.districts} onChange={(value) => update("district", value)} />
      <SelectFilter
        label="Occupation"
        value={filters.occupation_category}
        options={options?.occupation_categories}
        onChange={(value) => update("occupation_category", value)}
      />
      <SelectFilter label="Gender" value={filters.gender} options={options?.genders} onChange={(value) => update("gender", value)} />
      <SelectFilter label="Age band" value={filters.age_band} options={options?.age_bands} onChange={(value) => update("age_band", value)} />
      {note ? <div className="filter-note">{note}</div> : null}
    </section>
  );
}
