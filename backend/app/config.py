from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every field can be set from the environment (upper-case name)."""

    model_config = SettingsConfigDict(env_file=('../.env', '.env'), extra='ignore')

    database_url: str = 'sqlite:///./data/intentos.db'
    upload_dir: str = './data/uploads'
    demo_mode: bool = True
    seed_on_startup: bool = True
    # When set (single-service deploys), the API also serves the built web app from this folder.
    static_dir: str | None = None
    profile_name: str = 'Citizen'
    city: str = 'Bengaluru'

    nrouter_api_key: str | None = None
    nrouter_base_url: str = 'https://api.nrouter.ai/v1'
    nrouter_model: str = 'nrouter/auto'
    nrouter_vision_model: str = 'nrouter/auto'
    nrouter_transcription_model: str = 'whisper-1'
    llm_timeout_seconds: float = 20

    max_upload_mb: int = 15

    @property
    def llm_enabled(self) -> bool:
        return bool(self.nrouter_api_key)
