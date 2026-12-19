import ChecksCard from "./ChecksCard";
import { EmptyState, PageHeader } from "../../components/ui/ProductUI";
import MetricCard from "../../components/ui/MetricCard";
import useGithubMetrics from "../../hooks/useGithubMetrics";

export default function TechQualityPage({ companyName }) {
  const { metrics, loading, error } = useGithubMetrics(companyName);

  return (
    <section className="q-page">
      <PageHeader eyebrow="Code health" title="Tech quality" description="Test coverage signals, sensitive-file changes, and review activity in pull requests." />
      {loading ? (
        <EmptyState loading />
      ) : error ? (
        <EmptyState title="Quality metrics unavailable" description={error} />
      ) : !metrics?.totalPullRequests ? (
        <EmptyState title="No GitHub pull request data" description="Connect GitHub and sync pull requests to see tech quality metrics." />
      ) : (
        <div className="q-metric-grid">
          <MetricCard label="Pull requests missing tests" value={`${metrics.missingTestsPct}%`} description="Code-changing pull requests without test files" />
          <MetricCard label="Sensitive-file changes" value={`${metrics.sensitiveChangesPct}%`} description="Pull requests touching flagged sensitive paths" />
          <MetricCard label="Reviewed pull requests" value={`${metrics.reviewedPct}%`} description="Pull requests with at least one submitted review" />
          <MetricCard label="Average files changed" value={metrics.averageFilesChanged} description="Across all tracked pull requests" />
        </div>
      )}
    <ChecksCard companyName={companyName} /></section>
  );
}
