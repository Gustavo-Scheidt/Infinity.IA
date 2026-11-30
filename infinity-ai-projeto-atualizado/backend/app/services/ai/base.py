from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CATEGORIES = {"bug", "security", "quality", "performance", "style"}
SEVERITIES = {"info", "low", "medium", "high", "critical"}


class AISuggestion(BaseModel):
    kind: Literal["fix", "improvement", "simplification", "risk"] = "fix"
    category: str = "quality"
    severity: str = "low"
    title: str = Field(max_length=200)
    explanation: str = ""
    line_start: int = 1
    line_end: int = 1
    original: str | None = None
    replacement: str | None = None

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        return v if v in CATEGORIES else "quality"

    @field_validator("severity")
    @classmethod
    def _sev(cls, v: str) -> str:
        return v if v in SEVERITIES else "low"


class OverviewItem(BaseModel):
    title: str = Field(max_length=180)
    explanation: str = Field(default="", max_length=1000)
    file_path: str | None = None


class ProjectOverview(BaseModel):
    summary: str = Field(default="", max_length=1600)
    files_reviewed: int = 0
    problems: list[OverviewItem] = Field(default_factory=list)
    recommendations: list[OverviewItem] = Field(default_factory=list)


class AIProvider(ABC):
    name: str
    last_error: str | None = None  # preenchido quando a última chamada à IA falhou

    @abstractmethod
    def review_file(
        self, path: str, language: str, content: str, static_titles: list[str]
    ) -> list[AISuggestion]:
        """Revisa um arquivo e devolve correções e dicas consultivas.

        Para `kind != "fix"`, original/replacement devem ser None. Em correções,
        `original` deve ser um trecho EXATO do arquivo.
        """

    def summarize_project(self, files: list[dict[str, str]]) -> ProjectOverview:
        """Resume o código e as prioridades a partir dos arquivos analisados."""
        return ProjectOverview()
