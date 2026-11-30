import { useState } from "react";
import { CategoryBadge, SeverityBadge, StatusBadge } from "../../components/Badges";
import type { Suggestion } from "../../types";

interface Props {
  s: Suggestion;
  onDecide: (id: number, action: "approve" | "reject" | "reset") => Promise<void>;
}

function Diff({ original, replacement }: { original: string; replacement: string }) {
  const strip = (t: string) => t.replace(/\n$/, "");
  return (
    <pre className="diff">
      {strip(original).split("\n").map((l, i) => (
        <div key={"o" + i} className="del">- {l}</div>
      ))}
      {replacement === "" ? (
        <div className="muted">(trecho removido)</div>
      ) : (
        strip(replacement).split("\n").map((l, i) => <div key={"n" + i} className="add">+ {l}</div>)
      )}
    </pre>
  );
}

export function SuggestionCard({ s, onDecide }: Props) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const fixable = s.original !== null && s.replacement !== null;

  const act = async (a: "approve" | "reject" | "reset") => {
    setBusy(true);
    setErr("");
    try {
      await onDecide(s.id, a);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className={`card sug st-${s.status} sv-${s.severity}`}>
      <header>
        <SeverityBadge s={s.severity} />
        <CategoryBadge c={s.category} />
        <span className="badge src">{s.source === "ai" ? "IA" : "Estática"}</span>
        <StatusBadge s={s.status} />
        <span className="loc">linha {s.line_start}{s.line_end > s.line_start ? `–${s.line_end}` : ""}</span>
      </header>
      <h4>{s.title}</h4>
      {s.explanation && <p className="muted">{s.explanation}</p>}
      {fixable ? <Diff original={s.original!} replacement={s.replacement!} /> : (
        <p className="note">Alerta sem correção automática — revise manualmente.</p>
      )}
      {err && <p className="error">{err}</p>}
      <footer>
        {s.status === "pending" && (
          <>
            <button className="btn ok" disabled={busy || !fixable} onClick={() => act("approve")}
              title={fixable ? "" : "Sem correção automática para aprovar"}>Aprovar</button>
            <button className="btn no" disabled={busy} onClick={() => act("reject")}>Rejeitar</button>
          </>
        )}
        {(s.status === "approved" || s.status === "rejected") && (
          <button className="btn ghost" disabled={busy} onClick={() => act("reset")}>Desfazer</button>
        )}
        {s.status === "stale" && <span className="muted">O arquivo mudou; esta sugestão não será aplicada.</span>}
      </footer>
    </article>
  );
}
