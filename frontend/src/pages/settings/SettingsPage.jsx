import WebhookSettings from "./WebhookSettings";
import { ArrowUpRight, Moon, Sun } from "lucide-react";
import { PageHeader } from "../../components/ui/ProductUI";
import useIntegrationStatuses from "../../hooks/useIntegrationStatuses";
import { useEffect, useState } from "react";
import { apiJson, apiPost } from "../../utils/api";

export default function SettingsPage({ companyName, theme, onToggleTheme, onOpenIntegrations }) {
  const { statuses, loading } = useIntegrationStatuses(companyName);
  const [slackStatus, setSlackStatus] = useState(null);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [slackBusy, setSlackBusy] = useState(false);
  const [slackMessage, setSlackMessage] = useState("");
  const [slackError, setSlackError] = useState("");
  const integrations = [
    ["Jira", "jira"],
    ["Azure Boards", "azureBoards"],
    ["GitHub", "github"],
    ["GitLab", "gitlab"],
  ];

  useEffect(() => {
    if (!companyName) return undefined;
    let active = true;
    apiJson(`/slack/webhook/${encodeURIComponent(companyName)}`)
      .then((data) => {
        if (active) setSlackStatus(data);
      })
      .catch((error) => {
        if (!active) return;
        setSlackStatus({ connected: false, last4: null });
        setSlackError(error.message || "Unable to load Slack connection status.");
      });
    return () => {
      active = false;
    };
  }, [companyName]);

  const saveSlackWebhook = async (event) => {
    event.preventDefault();
    setSlackBusy(true);
    setSlackMessage("");
    setSlackError("");
    try {
      await apiPost(`/slack/webhook/${encodeURIComponent(companyName)}`, { webhook_url: webhookUrl });
      setSlackStatus({ connected: true, last4: webhookUrl.trim().replace(/\/+$/, "").slice(-4) });
      setWebhookUrl("");
      setSlackMessage("Slack webhook saved.");
    } catch (error) {
      setSlackError(error.message || "Unable to save the Slack webhook.");
    } finally {
      setSlackBusy(false);
    }
  };

  const disconnectSlack = async () => {
    setSlackBusy(true);
    setSlackMessage("");
    setSlackError("");
    try {
      await apiJson(`/slack/webhook/${encodeURIComponent(companyName)}`, { method: "DELETE" });
      setSlackStatus({ connected: false, last4: null });
      setWebhookUrl("");
      setSlackMessage("Slack disconnected.");
    } catch (error) {
      setSlackError(error.message || "Unable to disconnect Slack.");
    } finally {
      setSlackBusy(false);
    }
  };

  const sendSlackTest = async () => {
    setSlackBusy(true);
    setSlackMessage("");
    setSlackError("");
    try {
      await apiJson(`/slack/test/${encodeURIComponent(companyName)}`, { method: "POST" });
      setSlackMessage("Test alert sent to Slack.");
    } catch (error) {
      setSlackError(error.message || "Unable to send the Slack test alert.");
    } finally {
      setSlackBusy(false);
    }
  };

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
        <div className="q-settings-row q-settings-slack">
          <div>
            <h2>Slack alerts</h2>
            <p>
              {slackStatus?.connected
                ? `Connected webhook ending in ${slackStatus.last4}.`
                : "Connect an incoming webhook to receive delivery alerts."}
            </p>
          </div>
          <form className="q-slack-form" onSubmit={saveSlackWebhook}>
            <label htmlFor="slack-webhook-url">Incoming webhook URL</label>
            <input
              id="slack-webhook-url"
              type="url"
              value={webhookUrl}
              onChange={(event) => setWebhookUrl(event.target.value)}
              placeholder="https://hooks.slack.com/services/…"
              autoComplete="off"
              required
              disabled={!companyName || slackBusy}
            />
            <p className="q-settings-help">Only Slack incoming webhook URLs beginning with https://hooks.slack.com/ are accepted.</p>
            <div className="q-page-actions">
              <button type="submit" className="q-button q-button--primary" disabled={!companyName || slackBusy}>
                {slackBusy ? "Saving…" : slackStatus?.connected ? "Update webhook" : "Connect Slack"}
              </button>
              {slackStatus?.connected && <>
                <button type="button" className="q-button" onClick={sendSlackTest} disabled={slackBusy}>Send test alert</button>
                <button type="button" className="q-button" onClick={disconnectSlack} disabled={slackBusy}>Disconnect</button>
              </>}
            </div>
          </form>
          {slackMessage && <p className="q-settings-success" role="status">{slackMessage}</p>}
          {slackError && <p className="q-export-error" role="alert">{slackError}</p>}
        </div>
      </div>
    <WebhookSettings companyName={companyName} /></section>
  );
}
