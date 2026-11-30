import type { Severity, SuggestionStatus, VersionStatus } from "../types";

const SEV: Record<Severity, string> = {
  critical: "Crítico", high: "Alto", medium: "Médio", low: "Baixo", info: "Info",
};
const CAT: Record<string, string> = {
  bug: "Bug", security: "Segurança", quality: "Qualidade", performance: "Performance", style: "Estilo",
};
const VSTATUS: Record<VersionStatus, string> = {
  uploaded: "Enviado", extracting: "Extraindo…", analyzing: "Analisando…", ready: "Pronto", failed: "Falhou",
};
const SSTATUS: Record<SuggestionStatus, string> = {
  pending: "Pendente", approved: "Aprovada", rejected: "Rejeitada", stale: "Desatualizada",
};

export const SeverityBadge = ({ s }: { s: Severity }) => <span className={`badge sev-${s}`}>{SEV[s]}</span>;
export const CategoryBadge = ({ c }: { c: string }) => <span className="badge cat">{CAT[c] ?? c}</span>;
export const VersionBadge = ({ s }: { s: VersionStatus }) => <span className={`badge vs-${s}`}>{VSTATUS[s]}</span>;
export const StatusBadge = ({ s }: { s: SuggestionStatus }) => <span className={`badge ss-${s}`}>{SSTATUS[s]}</span>;
export const isProcessing = (s: VersionStatus) => s === "uploaded" || s === "extracting" || s === "analyzing";
