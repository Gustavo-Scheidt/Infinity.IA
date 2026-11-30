from app.services.ai.base import AIProvider, AISuggestion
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
