import { useEffect, useState } from "react";
import { API_BASE_URL, apiClient } from "../utils/api";

export default function useGithubMetrics(companyName) {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(Boolean(companyName));
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const refresh = () => setRefreshKey((value) => value + 1);
    window.addEventListener("githubPrsUpdated", refresh);
    return () => window.removeEventListener("githubPrsUpdated", refresh);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    Promise.resolve().then(async () => {
      if (!companyName) {
        if (!controller.signal.aborted) {
          setMetrics(null);
          setLoading(false);
          setError("");
        }
        return;
      }

      setLoading(true);
      setError("");
      try {
        const response = await apiClient(
          `${API_BASE_URL}/github/eng-metrics/${encodeURIComponent(companyName)}`,
          { signal: controller.signal },
        );
        if (!response.ok) throw new Error(`Metrics request failed (${response.status})`);
        const data = await response.json();
        if (!controller.signal.aborted) setMetrics(data);
      } catch (requestError) {
        if (!controller.signal.aborted) {
          setError(requestError.message || "Unable to load GitHub metrics.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    });
    return () => controller.abort();
  }, [companyName, refreshKey]);

  return { metrics, loading, error };
}
