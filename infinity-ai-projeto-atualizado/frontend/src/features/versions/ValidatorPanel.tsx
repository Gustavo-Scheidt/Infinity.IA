import { useEffect, useState } from "react";
import { api } from "../../services/api";
import type { ValidationRun } from "../../types";

export function ValidatorPanel({ versionId, onValidated }: { versionId: number; onValidated: () => void }) {
  const [history, setHistory] = useState<ValidationRun[]>([]);
  const [busy, setBusy] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const refresh = () => api.validationHistory(versionId).then(setHistory).catch((e) => setError(e.message));
  useEffect(() => { void refresh(); }, [versionId]);

  const run = async () => {
    setBusy(true); setError("");
    try {
      const result = await api.validate(versionId);
      setHistory((old) => [result, ...old]);
      onValidated();
    } catch (e) { setError(e instanceof Error ? e.message : "Falha na validação"); }
    finally { setBusy(false); }
  };

  const download = async () => {
    setExporting(true); setError("");
    try {
      const blob = await api.exportProject(versionId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = `infinity-validado-v${versionId}.zip`; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError(e instanceof Error ? e.message : "Falha ao exportar o projeto"); }
    finally { setExporting(false); }
  };

  const latest = history[0];
  const label = (status: ValidationRun["status"]) => status === "passed" ? "Aprovada"
    : status === "failed" ? "Reprovada" : status === "invalidated" ? "Desatualizada" : "Bloqueada";

  return <section className="validator">
    <div className="title-row">
      <div><h3>Infinity Validator</h3><p className="muted">Verifica a versão com as correções que você aprovou.</p></div>
      <button className="btn primary" disabled={busy} onClick={() => void run()}>
        {busy ? "Validando…" : "Executar validação"}
      </button>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {latest ? <>
      <div className="validator-metrics">
        <article className="card"><small>Status</small><strong className={`validation-${latest.status}`}>{label(latest.status)}</strong></article>
        <article className="card"><small>Verificações aprovadas</small><strong>{latest.summary.passed}/{latest.summary.total}</strong></article>
        <article className="card"><small>Reprovadas</small><strong>{latest.summary.failed}</strong></article>
        <article className="card"><small>Tempo total</small><strong>{(latest.duration_ms / 1000).toFixed(2)} s</strong></article>
      </div>
      <article className="card">
        <h4>Verificações</h4>
        {latest.summary.checks.map((check, index) => <p key={index}>
          <b>{check.status === "passed" ? "✓" : check.status === "failed" ? "×" : "!"} {check.name}</b> — {check.message}
        </p>)}
        <h4>Arquivos analisados ({latest.summary.files.length})</h4>
        <p className="muted mono validator-files">{latest.summary.files.join(", ") || "Nenhum arquivo textual"}</p>
        {latest.summary.findings.length > 0 && <>
          <h4>Problemas encontrados</h4>
          {latest.summary.findings.map((finding, index) => <p className="error" key={index}>
            {finding.file}{finding.line ? `:${finding.line}` : ""} — {finding.title ?? finding.message}: {finding.message}
          </p>)}
        </>}
      </article>
      {latest.status === "passed" && <p><button className="btn primary" disabled={exporting} onClick={() => void download()}>
        {exporting ? "Preparando ZIP…" : "Exportar ZIP validado"}
      </button></p>}
    </> : <p className="muted">Nenhuma validação foi executada.</p>}
    <h4>Histórico de validações</h4>
    <div className="validator-history">{history.map((run) => <article key={run.id}>
      <span className={`validation-${run.status}`}>{label(run.status)}</span>
      <span>{new Date(run.created_at).toLocaleString()}</span>
      <span>{(run.duration_ms / 1000).toFixed(2)} s</span>
      <span>{run.summary.passed} aprovadas · {run.summary.failed} reprovadas · {run.summary.blocked} bloqueadas</span>
    </article>)}</div>
  </section>;
}
