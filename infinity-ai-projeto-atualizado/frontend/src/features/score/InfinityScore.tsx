import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { api } from "../../services/api";
import type { Suggestion, Version } from "../../types";

type Category = "bug" | "security" | "quality" | "performance" | "style";
type Snapshot = { version: Version; score: number; scores: Record<Category, number>; findings: number };
const CATEGORIES: { id: Category; label: string; hint: string }[] = [
  { id: "quality", label: "Qualidade", hint: "Boas práticas e clareza" },
  { id: "security", label: "Segurança", hint: "Riscos de segurança identificados" },
  { id: "bug", label: "Confiabilidade", hint: "Possíveis erros e comportamentos inesperados" },
  { id: "performance", label: "Performance", hint: "Oportunidades de eficiência" },
  { id: "style", label: "Consistência", hint: "Padrões e organização do código" },
];
const PENALTY = { critical: 18, high: 10, medium: 5, low: 2, info: 0 } as const;

function buildSnapshot(version: Version, suggestions: Suggestion[]): Snapshot {
  const scores = Object.fromEntries(CATEGORIES.map(({ id }) => {
    const penalty = suggestions.filter((s) => s.source !== "tip" && s.category === id)
      .reduce((sum, s) => sum + (PENALTY[s.severity] ?? 0), 0);
    return [id, Math.max(0, 100 - penalty)];
  })) as Record<Category, number>;
  const findings = suggestions.filter((s) => s.source !== "tip").length;
  const score = Math.round(Object.values(scores).reduce((sum, value) => sum + value, 0) / CATEGORIES.length);
  return { version, score, scores, findings };
}

function scoreTone(score: number) {
  if (score >= 80) return { title: "Boa evolução", copy: "O projeto apresenta bons indicadores nos pontos analisados pela Infinity.", className: "score-good" };
  if (score >= 60) return { title: "Evolução em andamento", copy: "Há oportunidades de melhoria. Acompanhe os próximos envios para ver o progresso.", className: "score-mid" };
  return { title: "Atenção aos indicadores", copy: "A análise encontrou pontos que merecem revisão prioritária.", className: "score-low" };
}

export function InfinityScore({ versions, projectName }: { versions: Version[]; projectName: string }) {
  const [suggestionsByVersion, setSuggestionsByVersion] = useState<Record<number, Suggestion[]>>({});
  const [loading, setLoading] = useState(true);
  const readyVersions = useMemo(() => versions.filter((v) => v.status === "ready").sort((a, b) => a.number - b.number), [versions]);
  const processingVersions = versions.filter((v) => v.status === "uploaded" || v.status === "extracting" || v.status === "analyzing");
  const versionKey = readyVersions.map((v) => v.id).join(",");

  useEffect(() => {
    let active = true;
    setLoading(true);
    if (!readyVersions.length) {
      setSuggestionsByVersion({});
      setLoading(false);
      return () => { active = false; };
    }
    Promise.all(readyVersions.map(async (version) => {
      try { return [version.id, await api.listSuggestions(version.id)] as const; }
      catch { return [version.id, [] as Suggestion[]] as const; }
    })).then((entries) => {
      if (!active) return;
      setSuggestionsByVersion(Object.fromEntries(entries));
      setLoading(false);
    });
    return () => { active = false; };
  }, [versionKey]);

  const snapshots = readyVersions.map((version) => buildSnapshot(version, suggestionsByVersion[version.id] ?? []));
  const current = snapshots[snapshots.length - 1];
  const previous = snapshots[snapshots.length - 2];
  const delta = current && previous ? current.score - previous.score : null;
  const tone = current ? scoreTone(current.score) : null;
  const chartMax = Math.max(...snapshots.map((s) => s.score), 100);

  if (loading) return <div className="score-empty"><span className="score-loader" /><p>Calculando os indicadores das versões…</p></div>;
  if (!current && processingVersions.length > 0) return <section className="score-empty card score-pending"><span className="score-loader" /><span className="score-kicker">ANÁLISE EM ANDAMENTO</span><h3>A Infinity está analisando sua versão</h3><p className="muted">O Infinity Score aparecerá assim que a análise da {processingVersions.length === 1 ? `versão ${processingVersions[0].number}` : "nova versão"} terminar.</p><span className="score-waiting">Seus indicadores estão sendo preparados</span></section>;
  if (!current) {
    const failedVersions = versions.filter((v) => v.status === "failed");
    return <section className="score-empty card"><span className="score-kicker">EVOLUÇÃO DO PROJETO</span><h3>{failedVersions.length ? "Não foi possível concluir a análise" : "Seu primeiro Infinity Score começa aqui"}</h3><p className="muted">{failedVersions.length ? "Envie uma nova versão do ZIP para tentar novamente. O Infinity Score será criado quando uma análise for concluída." : "Envie um ZIP do projeto para criar a primeira linha de base. Cada versão analisada ajudará a mostrar como os indicadores estão mudando."}</p></section>;
  }

  return (
    <section className="score-page" aria-label={`Infinity Score de ${projectName}`}>
      <div className="score-heading">
        <div><span className="score-kicker">INTELIGÊNCIA DE EVOLUÇÃO</span><h2>Infinity Score</h2><p className="muted">Acompanhe os indicadores encontrados em cada versão do seu projeto.</p></div>
        <span className="score-live"><i /> {snapshots.length} {snapshots.length === 1 ? "versão analisada" : "versões analisadas"}</span>
      </div>

      {processingVersions.length > 0 && <div className="score-processing-banner"><span className="score-loader" /><span>A versão {processingVersions[0].number} está em análise. O score atual mostra a última versão concluída.</span></div>}

      <section className="score-overview card">
        <div className={`score-ring ${tone?.className}`} style={{ "--score-angle": `${current.score * 3.6}deg` } as CSSProperties}>
          <div className="score-ring-inner"><strong>{current.score}</strong><span>/100</span></div>
        </div>
        <div className="score-summary">
          <span className="score-kicker">PONTUAÇÃO ATUAL · V{current.version.number}</span>
          <h3>{tone?.title}</h3><p>{tone?.copy}</p>
          {delta !== null ? <strong className={`score-delta ${delta >= 0 ? "positive" : "negative"}`}>{delta >= 0 ? "↑" : "↓"} {Math.abs(delta)} pontos {delta >= 0 ? "desde" : "em relação à"} versão anterior</strong> : <span className="score-delta neutral">Primeira versão · linha de base criada</span>}
          <small>{current.findings} apontamentos considerados nesta versão</small>
        </div>
        <div className="score-chart" aria-label="Evolução do score por versão">
          <div className="score-chart-bars">{snapshots.map((snapshot) => <div className="score-chart-column" key={snapshot.version.id} title={`v${snapshot.version.number}: ${snapshot.score}/100`}><span style={{ height: `${Math.max(8, snapshot.score / chartMax * 100)}%` }} /><small>v{snapshot.version.number}</small></div>)}</div>
          <div className="score-chart-label">HISTÓRICO DE PONTUAÇÃO</div>
        </div>
      </section>

      <div className="score-section-heading"><div><span className="score-kicker">LEITURA POR DIMENSÃO</span><h3>Indicadores do projeto</h3></div><span className="muted small">Versão {current.version.number}</span></div>
      <section className="score-metrics">
        {CATEGORIES.map(({ id, label, hint }) => {
          const value = current.scores[id];
          return <article className="score-metric card" key={id}>
            <div className="score-metric-top"><div><h4>{label}</h4><p>{hint}</p></div><strong>{value}<small>/100</small></strong></div>
            <div className="score-track"><span className={value >= 80 ? "track-good" : value >= 60 ? "track-mid" : "track-low"} style={{ width: `${value}%` }} /></div>
          </article>;
        })}
      </section>
      <p className="score-footnote">Score calculado a partir da quantidade e severidade dos apontamentos de código da Infinity por versão. É um indicador comparativo; não substitui testes automatizados nem auditoria especializada. Recomendações gerais não entram na pontuação.</p>
      {snapshots.length > 1 && <section className="score-history card"><div><span className="score-kicker">LINHA DO TEMPO</span><h3>Como o projeto evoluiu</h3></div><div className="score-history-list">{[...snapshots].reverse().map((snapshot, index, all) => { const prior = all[index + 1]; const change = prior ? snapshot.score - prior.score : null; return <article key={snapshot.version.id}><span className="history-dot" /><div><strong>Versão {snapshot.version.number}</strong><small>{new Date(snapshot.version.created_at).toLocaleDateString("pt-BR")}</small></div><span className="history-findings">{snapshot.findings} apontamentos</span><strong className="history-score">{snapshot.score}<small>/100</small></strong>{change !== null && <span className={`history-change ${change >= 0 ? "positive" : "negative"}`}>{change >= 0 ? "+" : ""}{change} pts</span>}</article>; })}</div></section>}
    </section>
  );
}


