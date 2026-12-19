import { EmptyState, PageHeader } from "../../components/ui/ProductUI";
import MetricCard from "../../components/ui/MetricCard";
import useGithubMetrics from "../../hooks/useGithubMetrics";

function formatHours(hours) {
  if (hours == null) return "—";
  if (hours < 24) return `${Number(hours).toFixed(1)}h`;
  return `${(Number(hours) / 24).toFixed(1)}d`;
}

export default function EngMetricsPage({ companyName }) {
  const { metrics, loading, error } = useGithubMetrics(companyName);

  const data = metrics;
  if (loading) {
    return <section className="q-page"><PageHeader eyebrow="Engineering metrics" title="Engineering metrics" description="Pull request flow and review health across the workspace." /><EmptyState loading /></section>;
  }
  if (error) {
    return <section className="q-page"><PageHeader eyebrow="Engineering metrics" title="Engineering metrics" description="Pull request flow and review health across the workspace." /><EmptyState title="Metrics unavailable" description={error} /></section>;
  }
  if (!data?.totalPullRequests) {
    return <section className="q-page"><PageHeader eyebrow="Engineering metrics" title="Engineering metrics" description="Pull request flow and review health across the workspace." /><EmptyState title="No GitHub pull request data" description="Connect GitHub and sync pull requests to see engineering metrics." /></section>;
  }

  const weeks = data.mergedPerWeek8 || [];
  const maxMerged = Math.max(...weeks.map((week) => week.count), 1);

  return (
    <section className="q-page">
      <PageHeader eyebrow="Engineering metrics" title="Engineering metrics" description="Pull request flow and review health across the workspace." />
      <div className="q-metric-grid">
        <MetricCard label="Median time to merge" value={formatHours(data.medianTimeToMergeHours)} description="Merged pull requests with complete timestamps" />
        <MetricCard label="Median time to first review" value={formatHours(data.medianTimeToFirstReviewHours)} description="Time from opening to the first submitted review" />
        <MetricCard label="Open over 3 days" value={data.staleOpenPrs} description="Open pull requests older than 72 hours" />
        <MetricCard label="Pull requests tracked" value={data.totalPullRequests} description={`${data.mergedPullRequests} merged in total`} />
      </div>
      <section className="q-metric-panel" aria-labelledby="merged-weekly-title">
        <div className="q-metric-panel-heading">
          <div><h2 id="merged-weekly-title">Merged per week</h2><p>Last eight weeks</p></div>
        </div>
        <div className="q-weekly-chart">
          {weeks.map((week) => (
            <div className="q-weekly-bar" key={week.weekStart} title={`${week.weekStart}: ${week.count} merged`}>
              <strong>{week.count}</strong>
              <span style={{ height: `${Math.max(4, (week.count / maxMerged) * 100)}%` }} />
              <small>{new Date(`${week.weekStart}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</small>
            </div>
          ))}
        </div>
      </section>
    </section>
  );
}
