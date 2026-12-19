import { useEffect, useState } from "react";
import { API_BASE_URL, apiJson } from "../utils/api";

const integrations = {
  jira: "/jira/connection/",
  azureBoards: "/azure-boards/connection/",
  github: "/github/connection/",
  gitlab: "/gitlab/connection/",
};

export default function useIntegrationStatuses(companyName) {
  const [statuses, setStatuses] = useState({});
  const [loading, setLoading] = useState(Boolean(companyName));
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    Promise.resolve().then(async () => {
      if (!companyName) {
        if (!controller.signal.aborted) {
          setStatuses({});
          setLoading(false);
        }
        return;
      }

      setLoading(true);
      const results = await Promise.all(
        Object.entries(integrations).map(async ([name, path]) => {
          try {
            const result = await apiJson(
              `${API_BASE_URL}${path}${encodeURIComponent(companyName)}`,
              { signal: controller.signal },
            );
            return [name, Boolean(result?.connected)];
          } catch {
            return [name, null];
          }
        }),
      );
      if (!controller.signal.aborted) {
        setStatuses(Object.fromEntries(results));
        setLoading(false);
      }
    });
    return () => controller.abort();
  }, [companyName, refreshKey]);

  useEffect(() => {
    const refresh = () => setRefreshKey((value) => value + 1);
    const events = [
      "githubConnectionUpdated",
      "gitlabConnectionUpdated",
      "jiraProjectsUpdated",
      "azureBoardsConnectionUpdated",
      "azureBoardsProjectsUpdated",
    ];
    events.forEach((event) => window.addEventListener(event, refresh));
    return () => events.forEach((event) => window.removeEventListener(event, refresh));
  }, []);

  return { statuses, loading };
}
