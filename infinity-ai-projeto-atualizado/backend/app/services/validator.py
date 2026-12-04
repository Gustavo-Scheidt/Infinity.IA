"""Validação determinística; testes do usuário só rodam em Docker restrito."""
import ast
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Suggestion, ValidationRun, Version
from app.services import static_analyzer
from app.services.patch import apply_many
from app.services.storage import CODE_LANGS, read_text, version_dir


def approval_digest(items: list[Suggestion]) -> str:
    payload = "\n".join(
        f"{s.id}:{s.status}:{s.decided_at}" for s in sorted(items, key=lambda item: item.id)
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def project_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        file_digest = hashlib.sha256()
        with path.open("rb") as fh:
            while chunk := fh.read(65536):
                file_digest.update(chunk)
        digest.update(file_digest.digest())
    return digest.hexdigest()


def _run_tests(root: Path) -> dict:
    has_tests = any(root.rglob("test_*.py")) or any(root.rglob("*_test.py"))
    if not has_tests:
        return {"name": "Testes", "status": "blocked", "message": "Nenhum teste Python reconhecido foi encontrado."}
    docker = shutil.which("docker")
    if not docker:
        return {"name": "Testes", "status": "blocked", "message": "Docker não está disponível; os testes não foram executados."}
    cmd = [docker, "run", "--rm", "--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
           "--security-opt=no-new-privileges", "--pids-limit=128", f"--memory={settings.VALIDATOR_MEMORY}",
           f"--cpus={settings.VALIDATOR_CPUS}", "--user=65534:65534",
           "--tmpfs=/tmp:rw,noexec,nosuid,size=64m", "--mount",
           f"type=bind,src={root.resolve()},dst=/workspace,readonly", "-w", "/workspace",
           settings.VALIDATOR_DOCKER_IMAGE, "-q", "-p", "no:cacheprovider"]
    started = time.monotonic()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=settings.VALIDATOR_TIMEOUT_SECONDS, check=False, shell=False)
        output = (result.stdout + "\n" + result.stderr).strip()[-12000:]
        if result.returncode == 0:
            state = "passed"
        elif result.returncode == 5 or "no tests ran" in output.lower():
            state = "blocked"
        else:
            state = "failed"
        return {"name": "Testes", "status": state,
                "duration_ms": int((time.monotonic() - started) * 1000),
                "message": output or f"pytest saiu com código {result.returncode}."}
    except subprocess.TimeoutExpired:
        return {"name": "Testes", "status": "failed",
                "duration_ms": settings.VALIDATOR_TIMEOUT_SECONDS * 1000,
                "message": f"Tempo limite de {settings.VALIDATOR_TIMEOUT_SECONDS}s excedido."}
    except OSError as exc:
        return {"name": "Testes", "status": "blocked", "message": f"Não foi possível iniciar Docker: {exc}"}


def validate_version(db: Session, version: Version) -> ValidationRun:
    started = time.monotonic()
    approved = list(db.scalars(select(Suggestion).where(
        Suggestion.version_id == version.id, Suggestion.status == "approved")))
    digest = approval_digest(approved)
    src = version_dir(version.project_id, version.id)
    checks: list[dict] = []
    findings: list[dict] = []

    with tempfile.TemporaryDirectory(prefix="infinity-validation-") as tmp:
        work = Path(tmp) / "project"
        shutil.copytree(src, work)
        applied = apply_many(work, approved)
        unapplied = [{"file": item.file_path, "title": item.title,
                      "message": applied.get(item.id, (False, "sem resultado"))[1]}
                     for item in approved if not applied.get(item.id, (False, ""))[0]]
        if unapplied:
            for suggestion in approved:
                if not applied.get(suggestion.id, (False, ""))[0]:
                    suggestion.status = "stale"
                    suggestion.decided_at = None
            checks.append({"name": "Aplicação das correções aprovadas", "status": "failed",
                           "message": f"{len(unapplied)} correção(ões) aprovada(s) não puderam ser aplicadas."})
            findings.extend(unapplied)

        syntax_issues: list[dict] = []
        security_issues: list[dict] = []
        analyzed: list[str] = []
        file_langs = {file.path: file.language for file in version.files}
        for path in sorted(item for item in work.rglob("*") if item.is_file()):
            rel = path.relative_to(work).as_posix()
            content = read_text(path)
            if content is None:
                continue
            analyzed.append(rel)
            try:
                if path.suffix.lower() == ".py":
                    ast.parse(content, filename=rel)
                elif path.suffix.lower() == ".json":
                    json.loads(content)
            except (SyntaxError, json.JSONDecodeError) as exc:
                syntax_issues.append({"file": rel, "message": str(exc)})

            language = file_langs.get(rel, "text")
            if language in CODE_LANGS:
                for issue in static_analyzer.analyze(rel, language, content):
                    if issue.category == "security":
                        security_issues.append({"file": rel, "title": issue.title, "severity": issue.severity,
                                                "message": issue.explanation, "line": issue.line_start})

        checks.append({"name": "Sintaxe (Python/JSON)", "status": "failed" if syntax_issues else "passed",
                       "message": f"{len(syntax_issues)} erro(s) de sintaxe." if syntax_issues
                       else "Arquivos Python e JSON válidos."})
        checks.append({"name": "Segurança estática",
                       "status": "failed" if any(item["severity"] in {"high", "critical"}
                                                   for item in security_issues) else "passed",
                       "message": f"{len(security_issues)} achado(s); severidade alta/crítica reprova."})
        findings.extend(syntax_issues + security_issues)
        checks.append(_run_tests(work))
        states = {check["status"] for check in checks}
        run_status = "failed" if "failed" in states else "blocked" if "blocked" in states else "passed"
        summary = {"checks": checks, "findings": findings, "files": analyzed,
                   "total": len(checks), "passed": sum(c["status"] == "passed" for c in checks),
                   "failed": sum(c["status"] == "failed" for c in checks),
                   "blocked": sum(c["status"] == "blocked" for c in checks),
                   "project_digest": project_digest(work)}

    run = ValidationRun(version_id=version.id, status=run_status, summary=summary,
                        approval_digest=digest,
                        duration_ms=int((time.monotonic() - started) * 1000))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
