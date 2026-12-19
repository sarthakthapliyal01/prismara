import { useState } from "react";
import { EmptyState, Modal } from "./components/ui/ProductUI";
import StandupPage from "./pages/standup/StandupPage";
import CapacityPlanningPage from "./pages/capacity/CapacityPlanningPage";
import ReleaseReadiness from "./pages/release-readiness/ReleaseReadiness";
import DoraPage from "./pages/dora/DoraPage";
import EngMetricsPage from "./pages/eng-metrics/EngMetricsPage";
import TechQualityPage from "./pages/tech-quality/TechQualityPage";
import IntegrationsPage from "./pages/integrations/IntegrationsPage";
import JiraIntegration from "./pages/integrations/components/JiraIntegration";
import AzureBoardsIntegration from "./pages/integrations/components/AzureBoardsIntegration";
import GitHubIntegration from "./pages/integrations/components/GithubIntegration";
import GitLabIntegration from "./pages/integrations/components/GitlabIntegration";
import RolesAndBillingPage from "./pages/roles-billing/RolesAndBillingPage";
import SettingsPage from "./pages/settings/SettingsPage";

const integrationTitles = {
  jira: "Jira connection",
  "azure-boards": "Azure Boards connection",
  github: "GitHub connection",
  gitlab: "GitLab connection",
};

export default function WorkspacePages({ currentPage, setCurrentPage, user, companyName, theme, onToggleTheme }) {
  const [activeModal, setActiveModal] = useState(null);
  const closeModal = () => setActiveModal(null);

  switch (currentPage) {
    case "release-readiness":
      return <ReleaseReadiness user={user} companyName={companyName} />;
    case "dora": return <DoraPage companyName={companyName} />;
    case "eng-metrics":
      return <EngMetricsPage companyName={companyName} />;
    case "standup":
      return <StandupPage user={user} companyName={companyName} onOpenCapacityDetails={() => setCurrentPage("capacity-planning")} />;
    case "capacity-planning":
      return <CapacityPlanningPage onBack={() => setCurrentPage("standup")} />;
    case "roles-and-billing":
      return <RolesAndBillingPage onBack={() => setCurrentPage("integration")} />;
    case "tech-quality":
      return <TechQualityPage companyName={companyName} />;
    case "integration":
      return (
        <>
          <IntegrationsPage
            onOpenJiraModal={() => setActiveModal("jira")}
            onOpenAzureBoardsModal={() => setActiveModal("azure-boards")}
            onOpenGithubModal={() => setActiveModal("github")}
            onOpenGitlabModal={() => setActiveModal("gitlab")}
            onOpenCapacityPlanning={() => setCurrentPage("capacity-planning")}
            onOpenRolesAndBilling={() => setCurrentPage("roles-and-billing")}
          />
          {activeModal && (
            <Modal title={integrationTitles[activeModal]} onClose={closeModal}>
              <div className="q-connection">
                {activeModal === "jira" && <JiraIntegration embedded onClose={closeModal} />}
                {activeModal === "azure-boards" && <AzureBoardsIntegration embedded onClose={closeModal} />}
                {activeModal === "github" && <GitHubIntegration companyName={companyName} />}
                {activeModal === "gitlab" && <GitLabIntegration companyName={companyName} />}
              </div>
            </Modal>
          )}
        </>
      );
    case "settings":
      return <SettingsPage companyName={companyName} theme={theme} onToggleTheme={onToggleTheme} onOpenIntegrations={() => setCurrentPage("integration")} />;
    default:
      return <EmptyState title="Page not found" description="Choose a page from workspace navigation." />;
  }
}
