import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { InfinityLogo } from "../../components/InfinityLogo";
import { CategoryBadge, SeverityBadge, VersionBadge, isProcessing } from "../../components/Badges";
import { SuggestionCard } from "../approvals/SuggestionCard";
import { ScorePanel, scoreColor } from "../score/ScorePanel";
import { ValidatorPanel } from "./ValidatorPanel";
import { usePolling } from "../../hooks/usePolling";
import { api } from "../../services/api";
import type { Suggestion, SuggestionStatus } from "../../types";

type Filter = SuggestionStatus | "all";
type View = "score" | "review" | "tips" | "validator";
const TABS: [Filter, string][] = [
  ["pending", "Pendentes"], ["approved", "Aprovadas"], ["rejected", "Rejeitadas"], ["all", "Todas"],
];

/** Revisão de uma versão (sugestões + dicas da IA). `embedded` esconde o link de voltar. */
export function VersionView({ id, embedded = false }: { id: number; embedded?: boolean }) {
  const [view, setView] = useState<View>("score");
  const [filter, setFilter] = useState<Filter>("pending");
  const [actionErr, setActionErr] = useState("");
  const { data: version } = usePolling(() => api.getVersion(id), (v) => isProcessing(v.status), [id]);
  const ready = version?.status === "ready";
  const { data: sugs, setData: setSugs, refresh } = usePolling(
    () => (ready ? api.listSuggestions(id) : Promise.resolve([] as Suggestion[])),
    () => false,
    [id, ready],
  );

  const decide = async (sid: number, action: "approve" | "reject" | "reset") => {
    setActionErr("");
    try {
      const updated = await api.decide(sid, action);
      setSugs((cur) => cur?.map((s) => (s.id === sid ? updated : s)) ?? cur);
    } catch (e) {
      setActionErr((e as Error).message);
    }
  };

  const reviewSuggestions = sugs?.filter((s) => s.source !== "tip");
  const tips = sugs?.filter((s) => s.source === "tip") ?? [];
  const overview = version?.stats.overview;
  const overviewHasContent = Boolean(
    overview?.summary || overview?.problems.length || overview?.recommendations.length,
  );
  const adviceCount = tips.length + (overview?.recommendations.length ?? 0);

  const counts = useMemo(() => {
    const c = { pending: 0, approved: 0, rejected: 0, stale: 0, all: reviewSuggestions?.length ?? 0 };
    reviewSuggestions?.forEach((s) => c[s.status]++);
    return c;
  }, [reviewSuggestions]);

  const byFile = useMemo(() => {
    const m = new Map<string, Suggestion[]>();
    reviewSuggestions?.filter((s) => filter === "all" || s.status === filter).forEach((s) => {
      m.set(s.file_path, [...(m.get(s.file_path) ?? []), s]);
    });
    return [...m.entries()];
  }, [reviewSuggestions, filter]);

  const tipsByFile = useMemo(() => {
    const m = new Map<string, Suggestion[]>();
    tips.forEach((tip) => m.set(tip.file_path, [...(m.get(tip.file_path) ?? []), tip]));
    return [...m.entries()];
  }, [tips]);

  const { data: score, refresh: refreshScore } = usePolling(
    () => (ready ? api.getScore(id) : Promise.resolve(null)),
    () => false,
    [id, ready, counts.approved, counts.rejected],
  );
  const nota = score?.current.score;

  if (!version) return <p className="muted">Carregando…</p>;

  return (
    <>
      {!embedded && <p><Link to={`/projects/${version.project_id}`}>← Versões</Link></p>}
      <div className="title-row">
        <div>
          <h2>Versão {version.number} <VersionBadge s={version.status} /></h2>
          <p className="muted">
            {version.filename}
            {ready && ` · ${version.stats.added ?? 0} novos, ${version.stats.modified ?? 0} alterados, ${version.stats.unchanged ?? 0} inalterados, ${version.stats.removed ?? 0} removidos · IA: ${version.stats.ai_provider}${version.stats.ai_model ? ` (${version.stats.ai_model})` : ""}`}
          </p>
        </div>
        {ready && counts.approved > 0 && <button className="btn primary" onClick={() => setView("validator")}>Validar para exportar</button>}
      </div>

      {isProcessing(version.status) && (
        <div className="center"><InfinityLogo size={72} mode="busy" /><p className="muted">A IA está analisando esta versão…</p></div>
      )}
      {version.status === "failed" && <p className="error">{version.error}</p>}
      {actionErr && <p className="error">{actionErr}</p>}
      {ready && !!version.stats.ai_failures && (
        <div className="card warn">
          <strong>A IA falhou em {version.stats.ai_failures} chamada(s).</strong>
          <p className="muted small">{version.stats.ai_error} — confira a chave (OPENAI_API_KEY), o saldo e o modelo, e envie o ZIP de novo.</p>
        </div>
      )}

      {ready && (
        <>
          <nav className="tabs main-tabs">
            <button className={view === "score" ? "active" : ""} onClick={() => setView("score")}>
              Nota de qualidade {typeof nota === "number" && <span style={view === "score" ? { color: scoreColor(nota) } : undefined}>{nota}</span>}
            </button>
            <button className={view === "review" ? "active" : ""} onClick={() => setView("review")}>Revisão de código</button>
            <button className={view === "tips" ? "active" : ""} onClick={() => setView("tips")}>
              Dicas da Infinity <span>{adviceCount}</span>
            </button>
            <button className={view === "validator" ? "active" : ""} onClick={() => setView("validator")}>Infinity Validator</button>
          </nav>
          {view === "validator" ? <ValidatorPanel versionId={id} onValidated={() => { void refreshScore(); }} /> : view === "score" ? (
            <ScorePanel data={score} />
          ) : view === "review" ? (
            <>
              <nav className="tabs">
                {TABS.map(([k, label]) => (
                  <button key={k} className={filter === k ? "active" : ""} onClick={() => { setFilter(k); refresh(); }}>
                    {label} <span>{counts[k]}</span>
                  </button>
                ))}
              </nav>
              {byFile.length === 0 && <p className="muted">Nada por aqui. 🎉</p>}
              {byFile.map(([file, items]) => (
                <section key={file} className="filegroup">
                  <h4 className="mono">{file}</h4>
                  {items.map((s) => <SuggestionCard key={s.id} s={s} onDecide={decide} />)}
                </section>
              ))}
            </>
          ) : (
            <>
              <p className="muted tips-intro">Veja o que o código faz, os problemas encontrados e o que a Infinity recomenda. Nada é alterado automaticamente.</p>
              {version.stats.ai_provider === "mock" && tips.length === 0 ? (
                <div className="card"><h3>A análise estática está ativa</h3><p className="muted">Configure <code>OPENAI_API_KEY</code> no backend para receber dicas da IA. A análise estática continua disponível sem chave.</p></div>
              ) : (
                <>
                  {overview?.summary ? (
                    <section className="card overview-card">
                      <header><h3>Resumo do código</h3><span className="badge">{overview.files_reviewed} arquivo(s) analisado(s)</span></header>
                      <p>{overview.summary}</p>
                    </section>
                  ) : version.stats.ai_provider !== "mock" && !overviewHasContent ? (
                    <p className="muted">
                      {version.stats.overview_status === "failed"
                        ? "A IA não conseguiu gerar o resumo. Confira os detalhes da falha acima e tente novamente."
                        : version.stats.overview_status === "empty"
                          ? "A IA não retornou conteúdo para o resumo desta versão."
                          : version.stats.overview_status === "no_files"
                            ? "Não foram encontrados arquivos de código legíveis e suportados com até 200 KB para resumir."
                            : "Não há resumo disponível para esta versão."}
                    </p>
                  ) : null}
                  {overview?.problems.length ? (
                    <section className="card overview-card">
                      <h3>Problemas que o código tinha</h3>
                      {overview.problems.map((item, index) => <article className="overview-item" key={`problem-${index}`}>
                        <h4>{item.title}</h4><p className="muted">{item.explanation}</p>
                        {item.file_path && <span className="mono small">{item.file_path}</span>}
                      </article>)}
                    </section>
                  ) : overview?.summary ? <p className="muted">A IA não identificou problemas relevantes nos trechos analisados.</p> : null}
                  {overview?.recommendations.length ? (
                    <section className="card overview-card">
                      <h3>O que a Infinity recomenda</h3>
                      {overview.recommendations.map((item, index) => <article className="overview-item" key={`recommendation-${index}`}>
                        <h4>{item.title}</h4><p className="muted">{item.explanation}</p>
                        {item.file_path && <span className="mono small">{item.file_path}</span>}
                      </article>)}
                    </section>
                  ) : null}
                  {tips.length === 0 && !overviewHasContent ? null : tipsByFile.map(([file, items]) => (
                <section key={file} className="filegroup">
                  <h4 className="mono">{file}</h4>
                  {items.map((tip) => <article className="card tip-card" key={tip.id}>
                    <header>
                      <span className="badge tip-kind">{tip.rule === "ai-tip-simplification" ? "Simplificação" : tip.rule === "ai-tip-risk" ? "Risco" : "Melhoria"}</span>
                      <CategoryBadge c={tip.category} />
                      <SeverityBadge s={tip.severity} />
                      <span className="loc">linha {tip.line_start}{tip.line_end > tip.line_start ? `–${tip.line_end}` : ""}</span>
                    </header>
                    <h4>{tip.title}</h4>
                    <p className="muted">{tip.explanation}</p>
                  </article>)}
                </section>
                  ))}
                  {tips.length === 0 && !overview?.recommendations.length && overviewHasContent && (
                    <p className="muted">Não há dicas adicionais além do resumo e das recomendações acima.</p>
                  )}
                </>
              )}
            </>
          )}
        </>
      )}
    </>
  );
}
