import { API_BASE_URL, apiClient } from "../../utils/api";
import { downloadCsv } from "../../utils/export";
import { PageHeader } from "../../components/ui/ProductUI";
import { useEffect, useState, useCallback } from "react";
import { Download, Loader2, Printer } from "lucide-react";

function ReleaseReadiness({ companyName }) {
  const [loading, setLoading] = useState(true);
  const [bugStats, setBugStats] = useState({ total: 0, open: 0, closed: 0 });
  const [taskStats, setTaskStats] = useState({ total: 0, open: 0, closed: 0 });
  const [issues, setIssues] = useState([]);
  const [currentProjectId, setCurrentProjectId] = useState(() => localStorage.getItem("currentProject") || "");
  const [currentSprintId, setCurrentSprintId] = useState(() => {
    const saved = localStorage.getItem("selectedSprint");
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        return parsed?.sprintId || parsed?.id || null;
      } catch {
        return null;
      }
    }
    return null;
  });
  const [currentRelease, setCurrentRelease] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("selectedRelease") || "null");
      return String(saved?.releaseName || saved?.name || saved?.id || "");
    } catch (error) {
      console.error("Invalid saved release selection:", error);
      return "";
    }
  });
  const [filterType, setFilterType] = useState(() => localStorage.getItem("selectedFilterType") || "Sprint");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const isReleaseMode = filterType === "Release";

  const calculateStats = (issues) => {
    let bugsTotal = 0;
    let bugsOpen = 0;
    let bugsClosed = 0;

    let tasksTotal = 0;
    let tasksOpen = 0;
    let tasksClosed = 0;

    issues.forEach((issue) => {
      const typeName = String(issue.type?.name || issue.issuetype?.name || issue.type || "").toLowerCase();
      const statusName = String(issue.status?.name || issue.status || issue.state || "").toLowerCase();

      const isClosed = [
        "done",
        "closed",
        "resolved",
        "complete",
        "completed",
      ].includes(statusName);

      const isBug =
        typeName.includes("bug") ||
        typeName.includes("defect") ||
        typeName.includes("incident") ||
        typeName.includes("problem");

      if (isBug) {
        bugsTotal++;
        if (isClosed) bugsClosed++;
        else bugsOpen++;
      } else {
        tasksTotal++;
        if (isClosed) tasksClosed++;
        else tasksOpen++;
      }
    });

    setIssues(issues);
    setBugStats({ total: bugsTotal, open: bugsOpen, closed: bugsClosed });
    setTaskStats({ total: tasksTotal, open: tasksOpen, closed: tasksClosed });
  };

  const fetchIssuesData = useCallback(async () => {
    const activeCompany = companyName || localStorage.getItem("companyName");
    const targetSelection = isReleaseMode ? currentRelease : currentSprintId;
    if (!activeCompany || !targetSelection) {
      setLoading(false);
      setIssues([]);
      setBugStats({ total: 0, open: 0, closed: 0 });
      setTaskStats({ total: 0, open: 0, closed: 0 });
      return;
    }

    setLoading(true);
    try {
      const params = new URLSearchParams();
      params.append(isReleaseMode ? "release_name" : "sprint_id", targetSelection);
      if (currentProjectId) params.append("project_id", currentProjectId);
      const queryParam = params.toString() ? `?${params.toString()}` : "";
      const url = `${API_BASE_URL}/jira/sprint-issues/${encodeURIComponent(
        activeCompany
      )}${queryParam}`;

      const res = await apiClient(url);
      if (res.ok) {
        const data = await res.json();
        let issues = data.issues || [];

        // If no issues found in DB, attempt a sync from Jira API
        if (issues.length === 0) {
          const syncRes = await apiClient(
            `${API_BASE_URL}/jira/sync-all/${encodeURIComponent(activeCompany)}`,
            { method: "POST" }
          );
          if (syncRes.ok) {
            const reFetchRes = await apiClient(url);
            if (reFetchRes.ok) {
              const reFetchData = await reFetchRes.json();
              issues = reFetchData.issues || [];
            }
          }
        }

        calculateStats(issues);
      } else {
        throw new Error(`Unable to load readiness data (${res.status}).`);
      }
    } catch (err) {
      console.error("Error fetching Jira issues for release readiness:", err);
      setIssues([]);
      setBugStats({ total: 0, open: 0, closed: 0 });
      setTaskStats({ total: 0, open: 0, closed: 0 });
    } finally {
      setLoading(false);
    }
  }, [companyName, currentProjectId, currentRelease, currentSprintId, isReleaseMode]);

  useEffect(() => {
    void Promise.resolve().then(fetchIssuesData);

    const handleSprintSelected = (e) => { // its a event if anything changes in sprint selected it will call this and change the values 
      const sprint = e.detail;
      if (!sprint) return;
      if (sprint.isRelease) {
        setCurrentRelease(String(sprint.releaseName || sprint.name || sprint.id || ""));
      } else {
        setCurrentSprintId(String(sprint.sprintId || sprint.id || sprint.name || ""));
      }
    };

    const handleReleaseSelected = (e) => {
      const release = e.detail;
      if (release) setCurrentRelease(String(release.releaseName || release.name || release.id || ""));
    };
    const handleProjectSelected = (e) => {
      if (e.detail) setCurrentProjectId(String(e.detail));
    };
    const handleFilterTypeChanged = (e) => {
      if (e.detail) setFilterType(String(e.detail));
    };

    window.addEventListener("sprintSelected", handleSprintSelected);
    window.addEventListener("releaseSelected", handleReleaseSelected);
    window.addEventListener("projectSelected", handleProjectSelected);
    window.addEventListener("filterTypeChanged", handleFilterTypeChanged);
    window.addEventListener("jiraProjectsUpdated", fetchIssuesData);
    window.addEventListener("jiraIssuesUpdated", fetchIssuesData);
    window.addEventListener("jiraSyncCompleted", fetchIssuesData);

    return () => {
      window.removeEventListener("sprintSelected", handleSprintSelected);
      window.removeEventListener("releaseSelected", handleReleaseSelected);
      window.removeEventListener("projectSelected", handleProjectSelected);
      window.removeEventListener("filterTypeChanged", handleFilterTypeChanged);
      window.removeEventListener("jiraProjectsUpdated", fetchIssuesData);
      window.removeEventListener("jiraIssuesUpdated", fetchIssuesData);
      window.removeEventListener("jiraSyncCompleted", fetchIssuesData);
    };
  }, [fetchIssuesData]);

  const handleExportCsv = () => {
    setExportError("");
    setExporting(true);
    try {
      const activeCompany = companyName || localStorage.getItem("companyName") || "";
      const selectionLabel = isReleaseMode ? "Release" : "Sprint";
      const selectedTarget = isReleaseMode ? currentRelease : currentSprintId;
      const rows = [
        ["Workspace", activeCompany],
        ["Project ID", currentProjectId || "All projects"],
        [selectionLabel, selectedTarget || "All"],
        [],
        ["Category", "Total", "Open", "Closed", "Completion"],
        ["Bugs", bugStats.total, bugStats.open, bugStats.closed, bugStats.total ? `${Math.round((bugStats.closed / bugStats.total) * 100)}%` : "N/A"],
        ["Tasks", taskStats.total, taskStats.open, taskStats.closed, taskStats.total ? `${Math.round((taskStats.closed / taskStats.total) * 100)}%` : "N/A"],
        [],
        ["Issue Key", "Summary", "Type", "Status", "Priority", "Assignee", "Due Date", "Story Points"],
        ...issues.map((issue) => [
          issue.key || issue.issueKey || issue.issueId,
          issue.summary,
          issue.type?.name || issue.type || issue.issuetype?.name,
          issue.status?.name || issue.status || issue.state,
          issue.priority,
          issue.assignee,
          issue.duedate,
          issue.storyPoints,
        ]),
      ];
      downloadCsv("release-readiness.csv", rows);
    } catch (error) {
      console.error("Release readiness CSV export failed:", error);
      setExportError(error.message || "Unable to export release readiness data.");
    } finally {
      setExporting(false);
    }
  };

  const selectionLabel = isReleaseMode ? "release" : "sprint";
  return <section className="q-page">
    <PageHeader eyebrow="Delivery overview" title="Release readiness" description={`A focused view of bugs and tasks in the selected ${selectionLabel}.`}>
      {loading && <Loader2 size={18} className="animate-spin text-accent" />}
      <div className="q-page-actions q-no-print">
        <button type="button" className="q-button" onClick={handleExportCsv} disabled={loading || exporting}>
          <Download size={16} />{exporting ? "Preparing CSV…" : "Export CSV"}
        </button>
        <button type="button" className="q-button" onClick={() => window.print()}>
          <Printer size={16} />Print / PDF
        </button>
      </div>
    </PageHeader>
    {exportError && <p className="q-export-error" role="alert">{exportError}</p>}
    <div className="q-readiness-grid">{[{name:"Bugs", stats:bugStats},{name:"Tasks",stats:taskStats}].map(({name,stats}) => <article className="q-readiness-card" key={name}>
      <div className="q-readiness-heading"><div><h2>{name}</h2><p className="q-readiness-label">Total in this {selectionLabel}</p></div><div className="q-readiness-total">{loading ? "—" : stats.total}</div></div>
      <div className="q-readiness-meter" role="img" aria-label={`${stats.closed} of ${stats.total} ${name.toLowerCase()} closed`}><span style={{width:`${stats.total ? stats.closed / stats.total * 100 : 0}%`}} /></div>
      <div className="q-readiness-split"><div>Open<strong>{loading ? "—" : stats.open}</strong></div><div>Closed<strong>{loading ? "—" : stats.closed}</strong></div><div>Completion<strong>{loading || !stats.total ? "—" : Math.round(stats.closed / stats.total * 100) + "%"}</strong></div></div>
      {!loading && stats.total === 0 && <p className="q-readiness-empty">No {name.toLowerCase()} available for this selection.</p>}
    </article>)}</div>
  </section>;
}
export default ReleaseReadiness;
