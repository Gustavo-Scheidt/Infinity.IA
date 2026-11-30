"""Aplicação segura de sugestões aprovadas."""
import hashlib
from pathlib import Path

from app.db.models import Suggestion


def apply_suggestion(base: Path, s: Suggestion) -> tuple[bool, str]:
    """Aplica uma sugestão num arquivo. Valida hash e trecho original (deve ser único)."""
    if not s.original or s.replacement is None:
        return False, "sem correção automática"
    target = (base / s.file_path).resolve()
    if base.resolve() not in target.parents or not target.is_file():
        return False, "arquivo não encontrado"
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != s.source_hash:
        return False, "arquivo mudou desde a análise"
    text = raw.decode("utf-8")
    if text.count(s.original) != 1:
        return False, "trecho original não encontrado ou ambíguo"
    target.write_bytes(text.replace(s.original, s.replacement, 1).encode("utf-8"))
    return True, "ok"


def apply_many(base: Path, suggestions: list[Suggestion]) -> dict[int, tuple[bool, str]]:
    """Aplica em ordem decrescente de linha por arquivo; o hash só vale para a primeira
    alteração do arquivo, então sugestões seguintes são validadas pelo trecho original."""
    results: dict[int, tuple[bool, str]] = {}
    by_file: dict[str, list[Suggestion]] = {}
    for s in suggestions:
        by_file.setdefault(s.file_path, []).append(s)
    for path, items in by_file.items():
        target = (base / path).resolve()
        if base.resolve() not in target.parents or not target.is_file():
            for s in items:
                results[s.id] = (False, "arquivo não encontrado")
            continue
        raw = target.read_bytes()
        original_hash = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8", errors="replace")
        for s in sorted(items, key=lambda x: x.line_start, reverse=True):
            if not s.original or s.replacement is None:
                results[s.id] = (False, "sem correção automática")
            elif original_hash != s.source_hash:
                results[s.id] = (False, "arquivo mudou desde a análise")
            elif text.count(s.original) != 1:
                results[s.id] = (False, "trecho original não encontrado ou ambíguo")
            else:
                text = text.replace(s.original, s.replacement, 1)
                results[s.id] = (True, "ok")
        target.write_bytes(text.encode("utf-8"))
    return results
