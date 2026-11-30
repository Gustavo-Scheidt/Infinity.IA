"""Nota de qualidade (0–100) calculada a partir dos achados da análise (estática + IA).

Método (simples e explicável):
- cada achado desconta pontos do arquivo conforme a gravidade (crítico 30, alto 18, médio 9, baixo 4, info 1);
- nota do arquivo = 100 - descontos (mínimo 0);
- nota do projeto = 60% média dos arquivos (ponderada pelo tamanho) + 40% nota do pior arquivo,
  para que um problema grave não seja diluído por muitos arquivos limpos;
- "nota após validação" só ignora achados aprovados depois de o Validator aprovar a versão corrigida.
Dicas (source = tip) não entram na nota. Arquivos inalterados herdam os achados da versão anterior.
"""
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import FileRecord, Suggestion, ValidationRun, Version
from app.services.storage import CODE_LANGS

WEIGHT = {"critical": 30, "high": 18, "medium": 9, "low": 4, "info": 1}
GRADES = [(90, "Excelente"), (75, "Boa"), (60, "Atenção"), (40, "Ruim"), (0, "Crítica")]


def grade(score: int | None) -> str | None:
    if score is None:
        return None
    return next(label for limit, label in GRADES if score >= limit)


def _fixed(s: Suggestion, version_id: int) -> bool:
    return s.version_id == version_id and s.status == "approved" and s.replacement is not None


def _summarize(v: Version, sizes: dict[str, int], current: dict[str, list[Suggestion]],
               validation_status: str | None = None) -> dict:
    rows = []
    for path, items in current.items():
        penalty = sum(WEIGHT.get(s.severity, 1) for s in items)
        fixed = sum(WEIGHT.get(s.severity, 1) for s in items
                    if validation_status == "passed" and _fixed(s, v.id))
        rows.append({
            "path": path, "issues": len(items),
            "score": max(0, 100 - penalty), "score_after": max(0, 100 - (penalty - fixed)),
            "weight": max(sizes.get(path, 0), 200),
        })

    def project(key: str) -> int | None:
        if not rows:
            return None
        total = sum(r["weight"] for r in rows)
        mean = sum(r[key] * r["weight"] for r in rows) / total
        return round(0.6 * mean + 0.4 * min(r[key] for r in rows))

    score, after = project("score"), project("score_after")
    all_items = [s for items in current.values() for s in items]
    by_sev: dict[str, int] = defaultdict(int)
    by_cat: dict[str, dict] = defaultdict(lambda: {"count": 0, "penalty": 0})
    for s in all_items:
        by_sev[s.severity] += 1
        by_cat[s.category]["count"] += 1
        by_cat[s.category]["penalty"] += WEIGHT.get(s.severity, 1)
    worst = sorted((r for r in rows if r["issues"]), key=lambda r: (r["score"], r["path"]))[:6]
    return {
        "version_id": v.id, "number": v.number, "status": v.status,
        "validation_status": validation_status,
        "score": score, "score_after": after, "grade": grade(score), "grade_after": grade(after),
        "files": len(rows), "issues": len(all_items),
        "approved_fixes": sum(1 for s in all_items if _fixed(s, v.id)),
        "fixable": sum(1 for s in all_items if s.replacement is not None),
        "by_severity": {k: by_sev[k] for k in ("critical", "high", "medium", "low", "info") if by_sev[k]},
        "by_category": sorted(
            ({"category": k, **val} for k, val in by_cat.items()), key=lambda x: -x["penalty"]),
        "worst_files": [{"path": r["path"], "score": r["score"], "issues": r["issues"]} for r in worst],
    }


def project_scores(db: Session, project_id: int, upto_number: int | None = None) -> list[dict]:
    """Nota de cada versão do projeto, em ordem, até `upto_number`."""
    versions = list(db.scalars(
        select(Version).where(Version.project_id == project_id).order_by(Version.number)))
    inherited: dict[str, list[Suggestion]] = {}
    out: list[dict] = []
    for v in versions:
        if upto_number is not None and v.number > upto_number:
            break
        if v.status != "ready":
            out.append({"version_id": v.id, "number": v.number, "status": v.status,
                        "score": None, "score_after": None})
            continue
        files = list(db.scalars(select(FileRecord).where(FileRecord.version_id == v.id)))
        sugs = db.scalars(select(Suggestion).where(
            Suggestion.version_id == v.id, Suggestion.source.in_(("static", "ai"))))
        own: dict[str, list[Suggestion]] = defaultdict(list)
        for s in sugs:
            own[s.file_path].append(s)
        current: dict[str, list[Suggestion]] = {}
        for f in files:
            if f.language not in CODE_LANGS:
                continue
            current[f.path] = inherited.get(f.path, []) if f.change == "unchanged" else own.get(f.path, [])
        inherited = current
        validation = db.scalar(select(ValidationRun).where(ValidationRun.version_id == v.id)
                               .order_by(ValidationRun.created_at.desc(), ValidationRun.id.desc()))
        out.append(_summarize(v, {f.path: f.size for f in files}, current,
                              validation.status if validation else None))
    return out
