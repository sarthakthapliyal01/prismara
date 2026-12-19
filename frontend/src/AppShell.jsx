import { useEffect, useLayoutEffect, useState } from "react";
import { useAuth0 } from "@auth0/auth0-react";
import { Loader2 } from "lucide-react";
import AuthPage from "./pages/auth/AuthPage";
import OrganizationPage from "./pages/organization/OrganizationPage";
import Layout from "./components/layout/Layout";
import AppToaster from "./components/layout/AppToaster";
import WorkspacePages from "./WorkspacePages";
import { API_BASE_URL, apiClient } from "./utils/api";

const allowDevBypass = import.meta.env.VITE_DEV_BYPASS_AUTH === "true";

export default function AppShell() {
  const [organizationCreated, setOrganizationCreated] = useState(() => Boolean(localStorage.getItem("companyName")));
  const [devBypass, setDevBypass] = useState(() => allowDevBypass && localStorage.getItem("devBypass") === "true");
  const [currentPage, setCurrentPage] = useState("standup");
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem("prismara-theme") === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  });
  const { isAuthenticated, user, logout, isLoading } = useAuth0();

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("prismara-theme", theme);
    } catch {
      // The selected theme remains active for the current page.
    }
  }, [theme]);

  const handleDevBypass = () => {
    if (!allowDevBypass) return;
    localStorage.setItem("companyName", "Demo Workspace");
    localStorage.setItem("devBypass", "true");
    setOrganizationCreated(true);
    setDevBypass(true);
  };

  useEffect(() => {
    const handleSwitchOrganization = () => {
      localStorage.removeItem("companyName");
      localStorage.removeItem("devBypass");
      localStorage.removeItem("currentProject");
      localStorage.removeItem("selectedSprint");
      localStorage.removeItem("selectedRelease");
      setOrganizationCreated(false);
      setDevBypass(false);
    };
    window.addEventListener("switchOrganization", handleSwitchOrganization);
    return () => window.removeEventListener("switchOrganization", handleSwitchOrganization);
  }, []);

  useEffect(() => {
    if (!isAuthenticated || !user) return;
    apiClient(`${API_BASE_URL}/users`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: user.name,
        email: user.email,
        picture: user.picture,
        auth0_id: user.sub,
        companyName: localStorage.getItem("companyName"),
      }),
    }).catch((error) => console.error("User sync failed:", error));
  }, [isAuthenticated, user]);

  if (isLoading) {
    return <div className="q-loading-screen" role="status"><Loader2 className="animate-spin" size={32} /><span>Loading workspace...</span></div>;
  }
  if (!organizationCreated) {
    return <OrganizationPage onOrganizationCreated={() => setOrganizationCreated(true)} onDevBypass={allowDevBypass ? handleDevBypass : undefined} />;
  }
  if (!isAuthenticated && !devBypass) {
    return <AuthPage onDevBypass={allowDevBypass ? handleDevBypass : undefined} />;
  }

  const activeUser = user || { name: "Demo User", email: "demo@localhost", picture: "" };
  const companyName = localStorage.getItem("companyName");

  return (
    <Layout
      currentPage={currentPage}
      setCurrentPage={setCurrentPage}
      theme={theme}
      onToggleTheme={() => setTheme((value) => value === "dark" ? "light" : "dark")}
      user={activeUser}
      logout={logout}
    >
      <WorkspacePages
        currentPage={currentPage}
        setCurrentPage={setCurrentPage}
        user={activeUser}
        companyName={companyName}
        theme={theme}
        onToggleTheme={() => setTheme((value) => value === "dark" ? "light" : "dark")}
      />
      <AppToaster />
    </Layout>
  );
}
