export default function MetricCard({ label, value, description }) {
  return (
    <article className="q-metric-card">
      <span>{label}</span>
      <strong>{value}</strong>
      {description && <p>{description}</p>}
    </article>
  );
}
