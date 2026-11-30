export default function MetricCard({
  label,
  value,
  unit,
  note,
}: {
  label: string;
  value: string | null;
  unit?: string;
  note?: string;
}) {
  const na = value === null || value === "—";
  return (
    <div className={`card${na ? " na" : ""}`}>
      <div className="label">{label}</div>
      <div className={`value${!na && !unit ? " text" : ""}`}>
        {na ? "データなし" : value}
        {!na && unit && <span className="unit">{unit}</span>}
      </div>
      {note && <div className="note">{note}</div>}
    </div>
  );
}
