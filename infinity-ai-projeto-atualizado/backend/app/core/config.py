from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "INFINITY AI"
    APP_VERSION: str = "0.2.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./data/infinity.db"
    STORAGE_DIR: Path = Path("./data/storage")
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Limites de upload (segurança)
    MAX_ZIP_MB: int = 50
    MAX_FILES: int = 5000
    MAX_UNCOMPRESSED_MB: int = 300
    MAX_COMPRESSION_RATIO: int = 200
    MAX_ANALYZE_FILE_KB: int = 200  # arquivos maiores não vão para a IA

    # IA: "auto" = openai se houver chave, senão mock
    LLM_PROVIDER: str = "auto"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""  # opcional: provedor compatível com OpenAI
    OPENAI_MODEL: str = "gpt-4o-mini"
    AI_MAX_FILES_PER_VERSION: int = 40

    VALIDATOR_DOCKER_IMAGE: str = "infinity-validator:python311-pytest"
    VALIDATOR_TIMEOUT_SECONDS: int = 120
    VALIDATOR_MEMORY: str = "512m"
    VALIDATOR_CPUS: str = "1.0"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def active_provider(self) -> str:
        if self.LLM_PROVIDER == "auto":
            return "openai" if self.OPENAI_API_KEY else "mock"
        return self.LLM_PROVIDER


settings = Settings()
