import logging

from app.core.config import settings
from app.services.ai.base import AIProvider, AISuggestion, ProjectOverview

log = logging.getLogger(__name__)


class UnavailableAIProvider(AIProvider):
    name = "openai"

    def __init__(self, error: Exception) -> None:
        self.last_error = f"{type(error).__name__}: {str(error)[:200]}"

    def review_file(self, path, language, content, static_titles) -> list[AISuggestion]:
        return []

    def summarize_project(self, files: list[dict[str, str]]) -> ProjectOverview:
        return ProjectOverview(files_reviewed=min(len(files), 8))


def get_provider() -> AIProvider:
    if settings.active_provider == "openai":
        from app.services.ai.openai_provider import OpenAIProvider

        try:
            return OpenAIProvider()
        except Exception as error:
            log.exception("Não foi possível inicializar o provedor de IA")
            return UnavailableAIProvider(error)

    from app.services.ai.mock_provider import MockProvider

    return MockProvider()