from app.core.config import settings
from app.services.ai.base import AIProvider


def get_provider() -> AIProvider:
    if settings.active_provider == "openai":
        from app.services.ai.openai_provider import OpenAIProvider

        return OpenAIProvider()
    from app.services.ai.mock_provider import MockProvider

    return MockProvider()
