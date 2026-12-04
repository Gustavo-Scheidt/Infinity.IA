import json
from types import SimpleNamespace

from app.services.ai.base import AIProvider, AISuggestion, ProjectOverview
from app.services.ai.openai_provider import OpenAIProvider
from tests.test_flow import make_zip, new_project, upload


class FakeAI(AIProvider):
    name = "fake"

    def review_file(self, path, language, content, static_titles):
        return [
            AISuggestion(title="ok", category="bug", severity="high", original="x = 1", replacement="x = 2"),
            AISuggestion(title="inventado", original="nao existe", replacement="y", severity="bogus"),
        ]


def test_ai_suggestions_validated(client, monkeypatch):
    monkeypatch.setattr("app.services.pipeline.get_provider", lambda: FakeAI())
    pid = new_project(client)
    vid = upload(client, pid, make_zip({"m.py": "x = 1\n"})).json()["id"]
    sugs = {s["title"]: s for s in client.get(f"/api/v1/versions/{vid}/suggestions").json()}
    assert sugs["ok"]["replacement"] == "x = 2"
    assert sugs["inventado"]["replacement"] is None  # trecho inexistente → vira só alerta
    assert sugs["inventado"]["severity"] == "low"  # severidade inválida normalizada


class FailingAI(AIProvider):
    name = "openai"

    def review_file(self, path, language, content, static_titles):
        self.last_error = "AuthenticationError: chave inválida"
        return []


def test_ai_failure_is_reported(client, monkeypatch):
    monkeypatch.setattr("app.services.pipeline.get_provider", lambda: FailingAI())
    pid = new_project(client)
    vid = upload(client, pid, make_zip({"m.py": "x = 1\n"})).json()["id"]
    stats = client.get(f"/api/v1/versions/{vid}").json()["stats"]
    assert stats["ai_failures"] >= 1
    assert "chave inválida" in stats["ai_error"]


class SummaryAI(AIProvider):
    name = "fake"

    def __init__(self):
        self.reviewed_paths: list[list[str]] = []

    def review_file(self, path, language, content, static_titles):
        return []

    def summarize_project(self, files):
        self.reviewed_paths.append([file["path"] for file in files])
        return ProjectOverview(summary="Resumo do projeto", files_reviewed=len(files))


def test_project_summary_includes_unchanged_files(client, monkeypatch):
    provider = SummaryAI()
    monkeypatch.setattr("app.services.pipeline.get_provider", lambda: provider)
    project_id = new_project(client)
    archive = make_zip({"main.py": "def main():\n    return 'ok'\n"})

    upload(client, project_id, archive)
    second = upload(client, project_id, archive).json()["id"]

    assert client.get(f"/api/v1/versions/{second}").json()["stats"]["overview_status"] == "ready"
    assert provider.reviewed_paths == [["main.py"], ["main.py"]]


def test_missing_summary_files_are_reported(client, monkeypatch):
    provider = SummaryAI()
    monkeypatch.setattr("app.services.pipeline.get_provider", lambda: provider)
    project_id = new_project(client)
    version_id = upload(client, project_id, make_zip({"README.md": "# docs"})).json()["id"]
    stats = client.get(f"/api/v1/versions/{version_id}").json()["stats"]

    assert stats["overview"] is None
    assert stats["overview_status"] == "no_files"


class FailingSummaryAI(SummaryAI):
    def summarize_project(self, files):
        self.last_error = "Timeout: resumo indisponível"
        return ProjectOverview(files_reviewed=len(files))


def test_summary_failure_is_reported(client, monkeypatch):
    provider = FailingSummaryAI()
    monkeypatch.setattr("app.services.pipeline.get_provider", lambda: provider)
    project_id = new_project(client)
    version_id = upload(client, project_id, make_zip({"main.py": "print('ok')"})).json()["id"]
    stats = client.get(f"/api/v1/versions/{version_id}").json()["stats"]

    assert stats["overview_status"] == "failed"
    assert "Timeout" in stats["ai_error"]


def test_summary_discards_references_to_unreviewed_files():
    response_data = {
        "summary": "O arquivo apresenta a função principal.",
        "problems": [
            {"title": "Problema inventado", "file_path": "missing.py"},
            {"title": "Problema localizado", "file_path": "main.py"},
        ],
        "recommendations": [],
    }
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response_data)))]
    )
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **_: response),
        )
    )
    provider = OpenAIProvider.__new__(OpenAIProvider)
    provider.client = client
    provider.last_error = None

    overview = provider.summarize_project(
        [{"path": "main.py", "language": "python", "content": "def main(): pass"}]
    )

    assert [item.file_path for item in overview.problems] == ["main.py"]
