import { useEffect, useState } from "react";
import type { ScoreData } from "../../types";

const R = 92;
const C = 2 * Math.PI * R;
const SEV_LABEL: Record<string, string> = { critical: "Crítico", high: "Alto", medium: "Médio", low: "Baixo", info: "Info" };
const CAT_LABEL: Record<string, string> = {
  bug: "Bugs", security: "Segurança", quality: "Qualidade", performance: "Performance", style: "Estilo",
};

export const scoreColor = (n: number) =>
  n >= 90 ? "var(--green)" : n >= 75 ? "var(--cyan)" : n >= 60 ? "var(--amber)" : "var(--red)";

/** Número que sobe até o valor final (respeita "reduzir animações"). */
function useCountUp(value: number, ms = 900) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setN(value); return; }
    let raf = 0;
    const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / ms);
      setN(Math.round(value * (1 - Math.pow(1 - k, 3))));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, ms]);
  return n;
}

function Ring({ score, after }: { score: number; after: number }) {
  const [drawn, setDrawn] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setDrawn(true)); return () => cancelAnimationFrame(id); }, []);
  const shown = useCountUp(score);
  const color = scoreColor(score);
  const off = (v: number) => (drawn ? C * (1 - v / 100) : C);
  return (
    <div className="ring" role="img" aria-label={`Nota ${score} de 100`}
      style={{ position: "relative", width: 220, height: 220, flex: "0 0 220px", overflow: "hidden" }}>
      <svg viewBox="0 0 220 220" width="220" height="220"
        style={{ display: "block", width: 220, height: 220, maxWidth: "100%" }}>
        <circle cx="110" cy="110" r={R} className="ring-track" fill="none" stroke="rgba(150,170,255,.14)" strokeWidth="12" />
        {after > score && (
          <circle cx="110" cy="110" r={R} className="ring-arc ghost" fill="none" stroke="rgba(53,208,255,.35)" strokeWidth="7" strokeDasharray={C} strokeDashoffset={off(after)} />
        )}
        <circle cx="110" cy="110" r={R} className="ring-arc" fill="none" stroke={color} strokeWidth="12" strokeDasharray={C} strokeDashoffset={off(score)} />
      </svg>
      <div className="ring-center">
        <b style={{ color }}>{shown}</b>
        <span>de 100</span>
      </div>
    </div>
  );
}

function Trend({ history }: { history: ScoreData["history"] }) {
  const pts = history.filter((h) => h.score !== null) as { number: number; score: number }[];
  if (pts.length < 2) {
    return <p className="muted">Envie uma nova versão para acompanhar a evolução da nota.</p>;
  }
  const W = 560, H = 150, padX = 28, top = 26, bottom = 24;
  const x = (i: number) => padX + (i * (W - padX * 2)) / (pts.length - 1);
  const y = (s: number) => top + ((100 - s) / 100) * (H - top - bottom);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.score).toFixed(1)}`).join(" ");
  const first = pts[0], last = pts[pts.length - 1];
  const diff = last.score - first.score;
  return (
    <div>
      <svg className="trend" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Evolução da nota por versão">
        {[0, 50, 100].map((g) => <line key={g} x1={padX} x2={W - padX} y1={y(g)} y2={y(g)} className="grid-line" />)}
        <path d={line} className="trend-line" pathLength={100} />
        {pts.map((p, i) => (
          <g key={p.number}>
            <circle cx={x(i)} cy={y(p.score)} r="5" fill={scoreColor(p.score)} className="trend-dot" />
            <text x={x(i)} y={y(p.score) - 12} textAnchor="middle" className="trend-val">{p.score}</text>
            <text x={x(i)} y={H - 6} textAnchor="middle" className="trend-ver">v{p.number}</text>
          </g>
        ))}
      </svg>
      <p className={`trend-note ${diff > 0 ? "up" : diff < 0 ? "down" : ""}`}>
        {diff === 0 ? `Sem mudança desde a v${first.number}.`
          : `${diff > 0 ? "+" : ""}${diff} pontos desde a v${first.number}.`}
      </p>
    </div>
  );
}

export function ScorePanel({ data }: { data: ScoreData | null }) {
  if (!data) return <p className="muted">Calculando a nota…</p>;
  const c = data.current;
  if (c.score === null || c.score === undefined) {
    return (
      <div className="card">
        <h3>Sem nota nesta versão</h3>
        <p className="muted">A nota é calculada sobre arquivos de código. Envie um ZIP com código Python, JavaScript, TypeScript ou outra linguagem suportada.</p>
      </div>
    );
  }
  const after = c.score_after ?? c.score;
  const gain = after - c.score;
  const fixable = c.fixable ?? 0;
  const approved = c.approved_fixes ?? 0;
  const sevTotal = Object.values(c.by_severity ?? {}).reduce((a, b) => a + b, 0);
  const maxPenalty = Math.max(1, ...(c.by_category ?? []).map((k) => k.penalty));

  return (
    <div className="score">
      <section className="score-hero">
        <Ring score={c.score} after={after} />
        <div className="score-side">
          <h3 style={{ color: scoreColor(c.score) }}>{c.grade}</h3>
          <p className="muted">
            Nota calculada sobre {c.files} arquivo(s) de código e {c.issues} achado(s) da análise estática e da IA.
          </p>
          <div className="after">
            <span className="muted">Nota após correções aprovadas e validadas</span>
            <strong style={{ color: scoreColor(after) }}>{after}</strong>
            {gain > 0 && <em>+{gain}</em>}
          </div>
          <p className="muted small">
            {approved > 0 && c.validation_status === "passed"
              ? `${approved} correção(ões) aprovada(s) foram validadas e contam na nota após a aplicação.`
              : approved > 0
                ? `${approved} correção(ões) aprovada(s), aguardando validação. A nota não considera sucesso até o Validator aprovar.`
              : fixable > 0
                ? `${fixable} achado(s) têm correção automática. Aprove a sugestão e execute o Validator para contar a melhoria na nota.`
                : "Os achados desta versão não têm correção automática. Revise manualmente."}
          </p>
          {c.validation_status && <span className={`validation-${c.validation_status}`}>
            Validator: {c.validation_status === "passed" ? "aprovado" : c.validation_status === "failed" ? "reprovado" : c.validation_status === "invalidated" ? "desatualizado" : "bloqueado"}
          </span>}
        </div>
      </section>

      <section className="score-block">
        <h4>Evolução por versão</h4>
        <Trend history={data.history} />
      </section>

      <div className="score-cols">
        <section className="score-block">
          <h4>Achados por gravidade</h4>
          {sevTotal === 0 ? <p className="muted">Nenhum achado. Código limpo para as regras atuais.</p> : (
            <>
              <div className="stack" role="img" aria-label="Distribuição por gravidade">
                {Object.entries(c.by_severity ?? {}).map(([k, n]) => (
                  <i key={k} className={`seg sev-bg-${k}`} style={{ flexGrow: n }} title={`${SEV_LABEL[k]}: ${n}`} />
                ))}
              </div>
              <ul className="legend">
                {Object.entries(c.by_severity ?? {}).map(([k, n]) => (
                  <li key={k}><i className={`dot sev-bg-${k}`} />{SEV_LABEL[k]}<b>{n}</b></li>
                ))}
              </ul>
            </>
          )}
        </section>

        <section className="score-block">
          <h4>O que mais pesou na nota</h4>
          {(c.by_category ?? []).length === 0 ? <p className="muted">Nada pesou: sem achados.</p> : (
            <ul className="bars">
              {c.by_category!.map((k) => (
                <li key={k.category}>
                  <span>{CAT_LABEL[k.category] ?? k.category}</span>
                  <div className="bar"><i style={{ width: `${(k.penalty / maxPenalty) * 100}%` }} /></div>
                  <b>{k.count}</b>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {(c.worst_files ?? []).length > 0 && (
        <section className="score-block">
          <h4>Arquivos que mais puxam a nota para baixo</h4>
          <ul className="worst">
            {c.worst_files!.map((f) => (
              <li key={f.path}>
                <span className="mono">{f.path}</span>
                <div className="bar"><i style={{ width: `${f.score}%`, background: scoreColor(f.score) }} /></div>
                <span className="muted small">{f.issues} achado(s)</span>
                <b style={{ color: scoreColor(f.score) }}>{f.score}</b>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="muted small method">
        Como a nota é calculada: cada achado desconta pontos do arquivo (crítico 30, alto 18, médio 9, baixo 4, info 1).
        A nota do projeto combina a média dos arquivos, ponderada pelo tamanho (60%), com a nota do pior arquivo (40%).
        Dicas da IA não entram na conta.
      </p>
    </div>
  );
}
