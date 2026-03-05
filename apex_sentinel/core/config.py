from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", protected_namespaces=())

    # Core Settings
    app_name: str = "ApexSentinel"

    # Paths
    base_dir: Path = Path(__file__).resolve().parent.parent
    data_dir: Path = base_dir / "data"
    tools_dir: Path = base_dir / "tools"

    # API Settings
    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = True

    # AI Settings
    ai_provider: str = "openrouter"
    api_key: Optional[str] = None
    model_name: str = "mistralai/mixtral-8x7b-instruct"

    # Rate Limiting
    max_requests_per_minute: int = 60

    # Results Directory
    results_dir: Path = Path("results")

    # Tool Paths
    nmap_path: str = "nmap"
    nuclei_path: str = "nuclei"
    nuclei_templates_path: str = str(Path.home() / "nuclei-templates")

    def model_post_init(self, __context):
        # Ensure data directories exist after settings are loaded
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.tools_dir.mkdir(parents=True, exist_ok=True)

    def get_model(self, provider: Optional[str] = None) -> str:
        """
        Return the model name for the given provider.

        The provider argument is currently unused but kept for
        compatibility with callers that pass it.
        """
        return self.model_name


# Global settings instance (will be initialized later in app startup)
settings = Settings()

