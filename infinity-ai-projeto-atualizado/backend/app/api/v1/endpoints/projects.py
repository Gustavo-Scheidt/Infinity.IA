import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Project, Version
from app.db.session import get_db
from app.schemas import ProjectCreate, ProjectOut, VersionOut
from app.services.pipeline import run_analysis

router = APIRouter(prefix="/projects")


def _out(db: Session, p: Project) -> ProjectOut:
    latest = db.scalar(
        select(Version).where(Version.project_id == p.id).order_by(Version.number.desc()).limit(1)
    )
    count = db.scalar(select(func.count()).select_from(Version).where(Version.project_id == p.id))
    return ProjectOut(
        id=p.id, name=p.name, description=p.description, created_at=p.created_at,
        version_count=count or 0,
        latest_version=VersionOut.model_validate(latest) if latest else None,
    )


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db)):
    p = Project(name=body.name.strip(), description=body.description.strip())
    db.add(p)
    db.commit()
    return _out(db, p)


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return [_out(db, p) for p in db.scalars(select(Project).order_by(Project.id.desc()))]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Projeto não encontrado")
    return _out(db, p)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Projeto não encontrado")
    db.delete(p)
    db.commit()
    shutil.rmtree(settings.STORAGE_DIR / str(project_id), ignore_errors=True)


@router.get("/{project_id}/versions", response_model=list[VersionOut])
def list_versions(project_id: int, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projeto não encontrado")
    return list(db.scalars(
        select(Version).where(Version.project_id == project_id).order_by(Version.number.desc())
    ))


@router.post("/{project_id}/versions", response_model=VersionOut, status_code=202)
def upload_version(
    project_id: int,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Recebe o ZIP e dispara a análise automaticamente."""
    if not db.get(Project, project_id):
        raise HTTPException(404, "Projeto não encontrado")
    name = file.filename or "upload.zip"
    if not name.lower().endswith(".zip"):
        raise HTTPException(400, "Envie um arquivo .zip")

    limit = settings.MAX_ZIP_MB * 1024 * 1024
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip", dir=settings.STORAGE_DIR)
    size = 0
    try:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, f"ZIP excede {settings.MAX_ZIP_MB} MB")
            tmp.write(chunk)
    except HTTPException:
        tmp.close()
        Path(tmp.name).unlink(missing_ok=True)
        raise
    tmp.close()

    number = (db.scalar(select(func.max(Version.number)).where(Version.project_id == project_id)) or 0) + 1
    v = Version(project_id=project_id, number=number, filename=Path(name).name[:255])
    db.add(v)
    db.commit()
    background.add_task(_analyze_and_cleanup, v.id, tmp.name)
    return v


def _analyze_and_cleanup(version_id: int, zip_path: str) -> None:
    try:
        run_analysis(version_id, zip_path)
    finally:
        Path(zip_path).unlink(missing_ok=True)
