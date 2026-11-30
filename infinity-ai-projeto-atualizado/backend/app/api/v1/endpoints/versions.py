import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Suggestion, ValidationRun, Version
from app.db.session import get_db
from app.schemas import ScoreOut, SuggestionOut, ValidationRunOut, VersionDetail
from app.services.patch import apply_many
from app.services.scoring import project_scores
from app.services.storage import version_dir
from app.services.validator import approval_digest, project_digest, validate_version

router = APIRouter(prefix="/versions")


def _get(db: Session, version_id: int) -> Version:
    v = db.get(Version, version_id)
    if not v:
        raise HTTPException(404, "Versão não encontrada")
    return v


@router.get("/{version_id}", response_model=VersionDetail)
def get_version(version_id: int, db: Session = Depends(get_db)):
    return _get(db, version_id)


@router.get("/{version_id}/score", response_model=ScoreOut)
def get_score(version_id: int, db: Session = Depends(get_db)):
    """Nota de qualidade (0–100) da versão, com a evolução das versões anteriores."""
    v = _get(db, version_id)
    history = project_scores(db, v.project_id, upto_number=v.number)
    return {"current": history[-1], "history": [
        {k: h.get(k) for k in ("number", "version_id", "score", "score_after", "validation_status")} for h in history]}


@router.post("/{version_id}/validate", response_model=ValidationRunOut)
def validate(version_id: int, db: Session = Depends(get_db)):
    version = _get(db, version_id)
    if version.status != "ready":
        raise HTTPException(409, "A versão ainda não está pronta para validação")
    return validate_version(db, version)


@router.get("/{version_id}/validations", response_model=list[ValidationRunOut])
def validation_history(version_id: int, db: Session = Depends(get_db)):
    _get(db, version_id)
    return list(db.scalars(select(ValidationRun).where(ValidationRun.version_id == version_id)
                           .order_by(ValidationRun.created_at.desc(), ValidationRun.id.desc())))


@router.get("/{version_id}/suggestions", response_model=list[SuggestionOut])
def list_suggestions(
    version_id: int,
    status: str | None = None,
    severity: str | None = None,
    file: str | None = Query(None, description="filtra por caminho (contém)"),
    db: Session = Depends(get_db),
):
    _get(db, version_id)
    q = select(Suggestion).where(Suggestion.version_id == version_id)
    if status:
        q = q.where(Suggestion.status == status)
    if severity:
        q = q.where(Suggestion.severity == severity)
    if file:
        q = q.where(Suggestion.file_path.contains(file))
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    items = list(db.scalars(q))
    items.sort(key=lambda s: (order.get(s.severity, 9), s.file_path, s.line_start))
    return items


@router.get("/{version_id}/export")
def export_version(version_id: int, db: Session = Depends(get_db)):
    """ZIP da versão com SOMENTE as sugestões aprovadas aplicadas."""
    v = _get(db, version_id)
    if v.status != "ready":
        raise HTTPException(409, "Versão ainda não está pronta")
    src = version_dir(v.project_id, v.id)
    if not src.exists():
        raise HTTPException(404, "Arquivos da versão não encontrados")

    import shutil
    import tempfile

    approved = list(db.scalars(
        select(Suggestion).where(Suggestion.version_id == v.id, Suggestion.status == "approved")
    ))
    runs = list(db.scalars(
        select(ValidationRun)
        .where(ValidationRun.version_id == v.id)
        .order_by(ValidationRun.created_at.desc(), ValidationRun.id.desc())
    ))
    if not runs or runs[0].status != "passed" or runs[0].approval_digest != approval_digest(approved):
        raise HTTPException(409, "Execute e aprove a validação após a última alteração nas aprovações antes de exportar.")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(src, work)
        results = apply_many(work, approved)
        for s in approved:
            ok, _ = results.get(s.id, (False, ""))
            if not ok and s.replacement is not None and s.original:
                s.status = "stale"  # não aplicável: nunca aplicamos "no escuro"
        if project_digest(work) != runs[0].summary.get("project_digest"):
            db.commit()
            raise HTTPException(409, "O projeto mudou desde a validação. Execute uma nova validação.")
        db.commit()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(work.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(work).as_posix())
    buf.seek(0)
    name = f"infinity-v{v.number}-aprovado.zip"
    return StreamingResponse(
        buf, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
