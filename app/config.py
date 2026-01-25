"""
ULVS - Universal Local Verification Station

Application configuration using pydantic-settings.
All values can be overridden via environment variables.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    Environment variables override defaults. Example:
        OLLAMA_HOST=http://localhost:11434
        OLLAMA_MODEL=prometheus2
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore extra env vars not defined in Settings
    )
    
    # ==========================================================================
    # Application
    # ==========================================================================
    app_name: str = "ULVS"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"
    
    # ==========================================================================
    # Ollama (Local LLM Judge)
    # ==========================================================================
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "prometheus2"
    ollama_timeout: float = 120.0  # seconds
    ollama_temperature: float = 0.0  # deterministic output
    ollama_num_ctx: int = 8192  # context window
    
    # ==========================================================================
    # Opik (Tracing)
    # ==========================================================================
    opik_host: str = "http://localhost:5000"
    opik_project: str = "ulvs-verification"
    opik_enabled: bool = True
    
    # ==========================================================================
    # Prometheus (Metrics)
    # ==========================================================================
    prometheus_pushgateway: str = "http://localhost:9091"
    prometheus_job_name: str = "ulvs"
    metrics_enabled: bool = True
    
    # ==========================================================================
    # Verification Defaults
    # ==========================================================================
    default_threshold: float = 0.7
    default_metrics: list[str] = ["faithfulness", "answer_relevancy"]
    max_batch_size: int = 100
    
    # ==========================================================================
    # Drift Detection
    # ==========================================================================
    drift_window_size: int = 100  # number of recent verifications
    drift_alert_threshold: float = 0.8  # alert if pass rate drops below this


@lru_cache
def get_settings() -> Settings:
    """
    Get cached settings instance.
    
    Using lru_cache ensures settings are loaded once and reused.
    """
    return Settings()
