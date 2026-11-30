from app.services.ai.base import AIProvider, AISuggestion


class MockProvider(AIProvider):
    """Sem IA: só a análise estática gera sugestões (dev/testes/offline)."""

    name = "mock"

    def review_file(self, path, language, content, static_titles) -> list[AISuggestion]:
        return []
