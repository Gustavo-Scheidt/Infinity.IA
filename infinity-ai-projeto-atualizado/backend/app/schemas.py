from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class VersionOut(ORM):
    id: int
    project_id: int
    number: int
    filename: str
    status: str
    error: str
    stats: dict
    created_at: datetime


class ProjectOut(ORM):
    id: int
    name: str
    description: str
    created_at: datetime
    version_count: int = 0
    latest_version: VersionOut | None = None


class FileOut(ORM):
    path: str
    size: int
    language: str
    change: str


class VersionDetail(VersionOut):
    files: list[FileOut] = []


class SuggestionOut(ORM):
    id: int
    version_id: int
    file_path: str
    source: str
    rule: str
    category: str
    severity: str
    title: str
    explanation: str
    line_start: int
    line_end: int
    original: str | None
    replacement: str | None
    status: str
    decided_at: datetime | None


class ScoreOut(BaseModel):
    current: dict
    history: list[dict]


class ValidationRunOut(ORM):
    id: int
    version_id: int
    status: str
    summary: dict
    duration_ms: int
    created_at: datetime
