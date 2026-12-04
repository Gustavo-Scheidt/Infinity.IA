import { DragEvent, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { InfinityLogo } from "../components/InfinityLogo";
import { VersionBadge, isProcessing } from "../components/Badges";
import { VersionView } from "../features/versions/VersionView";
import { InfinityScore } from "../features/score/InfinityScore";
import { usePolling } from "../hooks/usePolling";
import { api } from "../services/api";

export function ProjectPage() {
  const id = Number(useParams().id);
  const [tab, setTab] = useState<"analysis" | "score" | "versions">("analysis");
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [err, setErr] = useState("");

  const { data: project } = usePolling(() => api.getProject(id), () => false, [id]);
  const { data: versions, refresh } = usePolling(
    () => api.listVersions(id),
    (vs) => vs.some((v) => isProcessing(v.status)),
    [id],
  );

  const upload = async (file?: File) => {
    if (!file) return;
    setUploading(true);
    setErr("");
    try {
      await api.uploadVersion(id, file); // a análise começa automaticamente
      await refresh();
      setTab("analysis");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setUploading(false);
    }
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDrag(false);
    upload(e.dataTransfer.files[0]);
  };
  const latest = versions?.reduce((a, b) => (b.number > a.number ? b : a), versions[0]);
  const busy = uploading || !!versions?.some((v) => isProcessing(v.status));

  const remove = async () => {
    if (!confirm("Excluir este projeto e todas as versões?")) return;
    setErr("");
    try {
      await api.deleteProject(id);
      nav("/");
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <>
      <p><Link to="/">← Projetos</Link></p>
      <div className="title-row">
        <div>
          <h2>{project?.name}</h2>
          <p className="muted">{project?.description}</p>
        </div>
        <button className="btn ghost" onClick={remove}>Excluir projeto</button>
      </div>

      <div
        className={`drop ${drag ? "over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
        onClick={() => !busy && input.current?.click()}
      >
        <InfinityLogo size={44} mode={busy ? "busy" : "idle"} />
        <p>{busy ? "Analisando sua versão…" : "Arraste o ZIP da nova versão aqui ou clique para escolher"}</p>
        <p className="muted small">A análise começa automaticamente ao importar.</p>
        <input ref={input} type="file" accept=".zip" hidden onChange={(e) => upload(e.target.files?.[0])} />
      </div>
      {err && <p className="error">{err}</p>}

      <nav className="tabs proj-tabs">
        <button className={tab === "analysis" ? "active" : ""} onClick={() => setTab("analysis")}>
          Análise da Infinity {latest && <span>v{latest.number}</span>}
        </button>
        <button className={tab === "score" ? "active" : ""} onClick={() => setTab("score")}>
          Infinity Score <span>↗</span>
        </button>
        <button className={tab === "versions" ? "active" : ""} onClick={() => setTab("versions")}>
          Versões <span>{versions?.length ?? 0}</span>
        </button>
      </nav>

      {tab === "analysis" && (
        latest
          ? <VersionView key={latest.id} id={latest.id} embedded />
          : <p className="muted">Envie um ZIP para a Infinity analisar o projeto.</p>
      )}

      {tab === "score" && <InfinityScore versions={versions ?? []} projectName={project?.name ?? "este projeto"} />}

      {tab === "versions" && <div className="list">
        {versions?.map((v) => (
          <Link key={v.id} to={`/versions/${v.id}`} className="card version">
            <strong>v{v.number}</strong>
            <span className="muted">{v.filename}</span>
            <span className="muted small">
              {v.status === "ready"
                ? `${v.stats.suggestions ?? 0} sugestões · ${v.stats.tips ?? 0} dicas · +${v.stats.added ?? 0} ~${v.stats.modified ?? 0} −${v.stats.removed ?? 0}`
                : v.error}
            </span>
            <VersionBadge s={v.status} />
          </Link>
        ))}
        {versions?.length === 0 && <p className="muted">Nenhuma versão enviada.</p>}
      </div>}
    </>
  );
}
