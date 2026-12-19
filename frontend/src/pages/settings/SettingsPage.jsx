import { ArrowUpRight, Moon, Sun } from "lucide-react";
import { PageHeader } from "../../components/ui/ProductUI";
import useIntegrationStatuses from "../../hooks/useIntegrationStatuses";

export default function SettingsPage({ companyName, theme, onToggleTheme, onOpenIntegrations }) {
  const { statuses, loading } = useIntegrationStatuses(companyName);
  const integrations = [
    ["Jira", "jira"],
    ["Azure Boards", "azureBoards"],
    ["GitHub", "github"],
    ["GitLab", "gitlab"],
  ];

  return (
    <section className="q-page">
      <PageHeader eyebrow="Workspace preferences" title="Settings" description="Manage workspace preferences and connected tools." />
      <div className="q-settings-panel">
        <div className="q-settings-row">
          <div><h2>Workspace</h2><p>{companyName || "No workspace selected"}</p></div>
        </div>
        <div className="q-settings-row">
          <div><h2>Appearance</h2><p>Choose the theme for this browser.</p></div>
          <button type="button" className="q-button" onClick={onToggleTheme}>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            Switch to {theme === "dark" ? "light" : "dark"} theme
          </button>
        </div>
        <div className="q-settings-row">
          <div><h2>Integrations</h2><p>View connection status and manage connected providers.</p></div>
          <button type="button" className="q-button" onClick={onOpenIntegrations}>Manage integrations<ArrowUpRight size={15} /></button>
        </div>
        <div className="q-settings-integrations" aria-label="Integration connection statuses">
          {integrations.map(([name, key]) => {
            const connected = statuses[key] === true;
            const status = loading ? "Checking" : connected ? "Connected" : statuses[key] === false ? "Not connected" : "Unavailable";
            return <div className="q-settings-integration" key={key}>
              <span>{name}</span>
              <span className="q-badge" data-success={connected}><i />{status}</span>
            </div>;
          })}
        </div>
      </div>
    </section>
  );
}
