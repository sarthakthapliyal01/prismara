import { PageHeader } from "../../components/ui/ProductUI";
import { ArrowUpRight, ChevronRight } from "lucide-react";
import { Kanban, Layers } from "lucide-react";
import { FaGithub, FaGitlab } from "react-icons/fa";
import { VscAzureDevops } from "react-icons/vsc";
import useIntegrationStatuses from "../../hooks/useIntegrationStatuses";

function IntegrationsPage({ onOpenJiraModal, onOpenAzureBoardsModal, onOpenGithubModal, onOpenGitlabModal, onOpenCapacityPlanning, onOpenRolesAndBilling }) {
  const companyName = localStorage.getItem("companyName") || "";
  const { statuses, loading } = useIntegrationStatuses(companyName);

  const providers = [
    { key: "jira", name: "Jira Software", category: "Ticket sources", description: "Issues, epics, sprint boards, and workflow status.", icon: <Kanban size={23} />, color: "var(--accent)", open: onOpenJiraModal },
    { key: "azureBoards", name: "Microsoft Azure Boards", category: "Ticket sources", description: "Azure DevOps work items, features, tasks, and bugs.", icon: <VscAzureDevops />, color: "var(--cyan)", open: onOpenAzureBoardsModal },
    { key: "github", name: "GitHub Repositories", category: "Code sources", description: "Pull requests, commits, branches, and code metrics.", icon: <FaGithub />, color: "var(--text-primary)", open: onOpenGithubModal },
    { key: "gitlab", name: "GitLab Repositories", category: "Code sources", description: "Merge requests, commits, branches, and code metrics.", icon: <FaGitlab />, color: "var(--warning)", open: onOpenGitlabModal },
  ];
  return <section className="q-page">
    <PageHeader eyebrow="Workspace configuration" title="Connect your tools." description="Bring your tickets and code together for a shared view of delivery." />
    <section className="q-integration-grid" aria-label="Available integrations">
      {providers.map(p => {
        const connected = statuses[p.key] === true;
        const statusText = loading ? "CHECKING" : connected ? "CONFIGURED" : statuses[p.key] === false ? "NOT CONNECTED" : "UNAVAILABLE";
        return <article className="q-integration" key={p.name}>
        <div className="q-integration-top">
          <div className="q-provider-icon" style={{color:p.color}} aria-hidden="true">{p.icon}</div>
          <div><span className="q-integration-category">{p.category}</span><h3>{p.name}</h3></div>
        </div>
        <p>{p.description}</p>
        <div className="q-integration-bottom">
          <span className="q-badge" data-success={connected}><i />{statusText}</span>
          <button className="q-button" onClick={p.open} aria-label={`${connected ? "Configure" : "Connect"} ${p.name}`}>{connected ? "Configure" : "Connect"}<ArrowUpRight size={14} /></button>
        </div>
      </article>;
      })}
    </section>
    <section className="q-integration-section"><h2 className="q-section-title"><Layers />Capacity planning</h2>
      <div className="q-settings-links">
        <button onClick={() => onOpenCapacityPlanning?.()}><span>Capacity planning<small>Manage team allocation and sprint availability.</small></span><ChevronRight size={18} /></button>
        <button onClick={() => onOpenRolesAndBilling?.()}><span>Roles & rate card<small>Set team roles and default billing rates.</small></span><ChevronRight size={18} /></button>
      </div>
    </section>
  </section>;
}
export default IntegrationsPage;
