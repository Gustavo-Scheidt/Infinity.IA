"""Extração segura de ZIP e utilitários de arquivos."""
import hashlib
import shutil
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.core.config import settings

IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env", "dist", "build",
    ".idea", ".vscode", ".next", ".mypy_cache", ".pytest_cache", ".ruff_cache", "target",
}
SECRET_NAMES = {".env", "id_rsa", "id_dsa", "id_ed25519", "credentials.json", "secrets.json",
                ".npmrc", ".pypirc", ".netrc"}
SECRET_TEMPLATE_NAMES = {".env.example", ".env.sample", ".env.template"}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"}
LANGUAGES = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript",
    ".tsx": "typescript", ".java": "java", ".go": "go", ".rb": "ruby", ".php": "php",
    ".cs": "csharp", ".c": "c", ".h": "c", ".cpp": "cpp", ".rs": "rust", ".kt": "kotlin",
    ".sql": "sql", ".sh": "shell", ".html": "html", ".css": "css", ".json": "json",
    ".yml": "yaml", ".yaml": "yaml", ".md": "markdown", ".toml": "toml",
}
CODE_LANGS = {"python", "javascript", "typescript", "java", "go", "ruby", "php", "csharp",
              "c", "cpp", "rust", "kotlin", "sql", "shell"}


class UploadError(ValueError):
    pass


@dataclass
class ExtractedFile:
    path: str
    sha256: str
    size: int
    language: str


def is_secret(path: str) -> bool:
    p = PurePosixPath(path)
    name = p.name.lower()
    if name in SECRET_TEMPLATE_NAMES:
        return False
    return (
        name in SECRET_NAMES
        or name.startswith(".env.")
        or p.suffix.lower() in SECRET_SUFFIXES
    )


def language_of(path: str) -> str:
    return LANGUAGES.get(PurePosixPath(path).suffix.lower(), "text")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def version_dir(project_id: int, version_id: int) -> Path:
    return settings.STORAGE_DIR / str(project_id) / str(version_id)


def _clean_name(name: str) -> str | None:
    name = name.replace("\\", "/")
    p = PurePosixPath(name)
    if name.startswith("/") or ".." in p.parts or (p.parts and p.parts[0].endswith(":")):
        raise UploadError(f"Caminho inválido no ZIP (Zip Slip): {name}")
    if any(part in IGNORED_DIRS for part in p.parts) or "__MACOSX" in p.parts:
        return None
    return str(p)


def safe_extract(zip_path: Path, dest: Path) -> list[ExtractedFile]:
    """Extrai com limites e proteção contra Zip Slip; ignora segredos/symlinks/pastas pesadas."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    root = dest.resolve()
    max_total = settings.MAX_UNCOMPRESSED_MB * 1024 * 1024

    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as e:
        raise UploadError("Arquivo não é um ZIP válido.") from e

    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > settings.MAX_FILES:
            raise UploadError(f"ZIP excede {settings.MAX_FILES} arquivos.")
        if sum(i.file_size for i in infos) > max_total:
            raise UploadError(f"ZIP excede {settings.MAX_UNCOMPRESSED_MB} MB descompactado.")

        valid_entries: list[tuple[zipfile.ZipInfo, str]] = []
        for info in infos:
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                continue  # symlinks nunca são extraídos
            if (info.compress_size == 0 and info.file_size > 0) or (
                info.compress_size and info.file_size / info.compress_size > settings.MAX_COMPRESSION_RATIO
            ):
                raise UploadError("Razão de compressão suspeita (possível zip bomb).")
            rel = _clean_name(info.filename)
            if rel is not None:
                valid_entries.append((info, rel))

        # Se tudo (após ignorar __MACOSX/pastas ignoradas) está dentro de uma única pasta raiz, remove esse prefixo.
        tops = {PurePosixPath(rel).parts[0] for _, rel in valid_entries if rel}
        strip = len(tops) == 1 and all(len(PurePosixPath(rel).parts) > 1 for _, rel in valid_entries)

        out: list[ExtractedFile] = []
        written = 0
        for info, rel in valid_entries:
            if strip:
                rel = str(PurePosixPath(*PurePosixPath(rel).parts[1:]))
                if not rel or rel == ".":
                    continue
            if is_secret(rel):
                continue
            target = (dest / rel).resolve()
            if root not in target.parents:
                raise UploadError(f"Caminho inválido no ZIP: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            size = 0
            with zf.open(info) as src, target.open("wb") as dst:
                while chunk := src.read(65536):
                    written += len(chunk)
                    if written > max_total:
                        raise UploadError("Limite de tamanho descompactado excedido.")
                    size += len(chunk)
                    digest.update(chunk)
                    dst.write(chunk)
            out.append(ExtractedFile(rel, digest.hexdigest(), size, language_of(rel)))
    return sorted(out, key=lambda f: f.path)


def read_text(path: Path) -> str | None:
    """Lê arquivo como texto; None se for binário."""
    data = path.read_bytes()
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None
