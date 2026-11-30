import { Link, Route, Routes } from "react-router-dom";
import { InfinityLogo } from "./components/InfinityLogo";
import { ParticleField } from "./components/ParticleField";
import { usePolling } from "./hooks/usePolling";
import { ProjectPage } from "./pages/ProjectPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { VersionPage } from "./pages/VersionPage";
import { api } from "./services/api";

export default function App() {
  const { data: health } = usePolling(api.health, () => false, []);
  return (
    <div className="app">
      <ParticleField />
      <header className="topbar">
        <Link to="/" className="brand">
          <InfinityLogo size={34} />
          <span>Infinity <b>AI</b></span>
        </Link>
        <span className={`status ${!health ? "off" : health.ai_provider === "mock" ? "warn" : "ok"}`}>
          <i />
          <span className="status-text">
            {!health ? "API offline" : health.ai_provider === "mock" ? "Somente análise estática" : "IA ativa"}
          </span>
        </span>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<ProjectsPage />} />
          <Route path="/projects/:id" element={<ProjectPage />} />
          <Route path="/versions/:id" element={<VersionPage />} />
        </Routes>
      </main>
    </div>
  );
}
