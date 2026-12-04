"""Pipeline de versão: extract → diff → análise estática → IA → sugestões pendentes."""
import hashlib
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import FileRecord, Suggestion, Version
from app.db.session import SessionLocal
from app.services import static_analyzer
from app.services.ai import get_provider
from app.services.diff import compute_diff
from app.services.storage import CODE_LANGS, UploadError, read_text, safe_extract, version_dir

log = logging.getLogger(__name__)


def fingerprint(path: str, rule: str, original: str | None, title: str) -> str:
    return hashlib.sha256(f"{path}|{rule}|{original or title}".encode()).hexdigest()


def run_analysis(version_id: int, zip_path: str) -> None:
    """Executa em background. Usa sessão própria."""
    db = SessionLocal()
    try:
        _run(db, version_id, Path(zip_path))
    except UploadError as e:
        _fail(db, version_id, str(e))
    except Exception as e:  # noqa: BLE001
        log.exception("Falha na análise da versão %s", version_id)
        _fail(db, version_id, f"Erro interno: {e}")
    finally:
        db.close()


def _fail(db: Session, version_id: int, msg: str) -> None:
    v = db.get(Version, version_id)
    if v:
        v.status, v.error = "failed", msg
        db.commit()


def _run(db: Session, version_id: int, zip_path: Path) -> None:
    version = db.get(Version, version_id)
    if not version:
        return
    version.status = "extracting"
    db.commit()

    dest = version_dir(version.project_id, version.id)
    files = safe_extract(zip_path, dest)

    prev = db.scalar(
        select(Version)
        .where(
            Version.project_id == version.project_id,
            Version.number < version.number,
            Version.status == "ready",
        )
        .order_by(Version.number.desc())
    )
    prev_hashes: dict[str, str] = {}
    prev_rejected: set[str] = set()
    if prev:
        prev_hashes = {f.path: f.sha256 for f in prev.files}
        prev_rejected = set(
            db.scalars(
                select(Suggestion.fingerprint).where(
                    Suggestion.version_id == prev.id,
                    Suggestion.status == "rejected",
                )
            )
        )

    diff = compute_diff(prev_hashes, {f.path: f.sha256 for f in files})
    for f in files:
        db.add(
            FileRecord(
                version_id=version.id,
                path=f.path,
                sha256=f.sha256,
                size=f.size,
                language=f.language,
                change=diff["changes"][f.path],
            )
        )

    version.stats = diff["stats"]
    version.status = "analyzing"
    db.commit()

    provider = get_provider()

    ai_failures = 0
    ai_error: str | None = None
    if provider.last_error:
        ai_failures += 1
        ai_error = provider.last_error

    to_check = [
        f
        for f in files
        if diff["changes"][f.path] != "unchanged" and f.language in CODE_LANGS
    ]
    ai_budget = settings.AI_MAX_FILES_PER_VERSION
    suggestion_total = 0
    tip_total = 0
    static_findings_by_path: dict[str, str] = {}

    for f in to_check:
        if f.size > settings.MAX_ANALYZE_FILE_KB * 1024:
            continue

        content = read_text(dest / f.path)
        if content is None:
            continue

        found = static_analyzer.analyze(f.path, f.language, content)
        static_findings_by_path[f.path] = "; ".join(item.title for item in found)

        rows = [
            dict(
                source="static",
                rule=x.rule,
                category=x.category,
                severity=x.severity,
                title=x.title,
                explanation=x.explanation,
                line_start=x.line_start,
                line_end=x.line_end,
                original=x.original,
                replacement=x.replacement,
            )
            for x in found
        ]

        if ai_budget > 0:
            ai_budget -= 1
            provider.last_error = None
            ai_items = provider.review_file(
                f.path,
                f.language,
                content,
                [x.title for x in found],
            )
            if provider.last_error:
                ai_failures += 1
                ai_error = ai_error or provider.last_error

            for a in ai_items:
                # Dicas são consultivas; patches só entram quando o trecho é exato e único.
                orig, repl = a.original, a.replacement
                if a.kind == "fix" and orig is not None and repl is not None:
                    if content.count(orig) != 1 and "\r\n" in content and "\r\n" not in orig:
                        crlf_orig = orig.replace("\n", "\r\n")
                        if content.count(crlf_orig) == 1:
                            orig = crlf_orig
                            repl = repl.replace("\n", "\r\n")
                    if content.count(orig) != 1:
                        orig = repl = None
                else:
                    orig = repl = None

                rows.append(
                    dict(
                        source="tip" if a.kind != "fix" else "ai",
                        rule=f"ai-tip-{a.kind}" if a.kind != "fix" else "ai-review",
                        category=a.category,
                        severity=a.severity,
                        title=a.title,
                        explanation=a.explanation,
                        line_start=max(
                            1, min(a.line_start, len(content.splitlines()) or 1)
                        ),
                        line_end=max(
                            1,
                            min(
                                max(a.line_end, a.line_start),
                                len(content.splitlines()) or 1,
                            ),
                        ),
                        original=orig,
                        replacement=repl,
                    )
                )

        seen: set[str] = set()
        for r in rows:
            fp = fingerprint(
                f.path,
                r["rule"],
                r["original"],
                r["title"] + str(r["line_start"]),
            )
            if fp in seen:
                continue

            seen.add(fp)
            status = "rejected" if fp in prev_rejected else "pending"
            db.add(
                Suggestion(
                    version_id=version.id,
                    file_path=f.path,
                    source_hash=f.sha256,
                    fingerprint=fp,
                    status=status,
                    **r,
                )
            )

            if r["source"] == "tip":
                tip_total += 1
            else:
                suggestion_total += 1

    overview = None
    overview_status = "disabled" if provider.name == "mock" else "no_files"
    if provider.name != "mock":
        eligible = [
            f for f in files
            if f.language in CODE_LANGS and f.size <= settings.MAX_ANALYZE_FILE_KB * 1024
        ]

        def overview_priority(f) -> tuple[int, int, int, int, str]:
            name = Path(f.path).name.lower()
            is_entry = int(name.startswith(("main.", "app.", "index.", "server.")))
            has_findings = int(f.path in static_findings_by_path and bool(static_findings_by_path[f.path]))
            is_changed = int(diff["changes"][f.path] != "unchanged")
            return (-has_findings, -is_entry, -is_changed, -f.size, f.path)

        overview_files = []
        for f in sorted(eligible, key=overview_priority)[:8]:
            content = read_text(dest / f.path)
            if content is not None:
                overview_files.append(
                    {
                        "path": f.path,
                        "language": f.language,
                        "content": content,
                        "static_findings": static_findings_by_path.get(f.path, ""),
                    }
                )

        if overview_files:
            provider.last_error = None
            result = provider.summarize_project(overview_files)
            overview = result.model_dump()
            if provider.last_error:
                ai_failures += 1
                ai_error = ai_error or provider.last_error
                overview_status = "failed"
            elif result.summary.strip() or result.problems or result.recommendations:
                overview_status = "ready"
            else:
                overview_status = "empty"

    version.stats = {
        **version.stats,
        "suggestions": suggestion_total,
        "tips": tip_total,
        "ai_provider": provider.name,
        "ai_model": settings.OPENAI_MODEL if provider.name == "openai" else None,
        "ai_failures": ai_failures,
        "ai_error": ai_error,
        "overview": overview,
        "overview_status": overview_status,
    }
    version.status = "ready"
    db.commit()
