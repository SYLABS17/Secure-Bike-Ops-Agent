"""
Application Settings for RCA Agent
Manages configuration via environment variables with Pydantic
"""

from functools import lru_cache
from typing import Optional, List
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AzureAISettings(BaseSettings):
    """Azure AI Foundry Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="AZURE_AI_",
        env_file=".env",
        extra="ignore"
    )
    
    # Azure AI Foundry Project
    project_connection_string: str = Field(
        ...,
        description="Azure AI Foundry project connection string"
    )
    
    # Model Configuration
    model_deployment: str = Field(
        default="gpt-4o",
        description="Model deployment name for the agent"
    )
    
    # Agent Configuration
    agent_name: str = Field(
        default="rca-agent",
        description="Name of the RCA agent"
    )
    
    # Token limits
    max_completion_tokens: int = Field(
        default=16000,
        description="Maximum tokens for completion"
    )
    max_prompt_tokens: int = Field(
        default=128000,
        description="Maximum tokens for prompt"
    )
    
    # Temperature for analysis (lower = more deterministic)
    temperature: float = Field(
        default=0.1,
        ge=0.0,
        le=2.0,
        description="Temperature for model responses"
    )


class FabricSettings(BaseSettings):
    """Microsoft Fabric Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="FABRIC_",
        env_file=".env",
        extra="ignore"
    )
    
    # SQL Endpoint
    sql_endpoint: str = Field(
        ...,
        description="Fabric SQL Analytics endpoint"
    )
    
    database_name: str = Field(
        ...,
        description="Lakehouse/Warehouse database name"
    )
    
    # Authentication
    tenant_id: str = Field(
        ...,
        description="Azure AD Tenant ID"
    )
    
    client_id: Optional[str] = Field(
        default=None,
        description="Service Principal Client ID (optional, uses DefaultAzureCredential if not set)"
    )
    
    client_secret: Optional[SecretStr] = Field(
        default=None,
        description="Service Principal Client Secret"
    )
    
    # Connection settings
    connection_timeout: int = Field(
        default=30,
        description="Connection timeout in seconds"
    )
    
    query_timeout: int = Field(
        default=300,
        description="Query timeout in seconds"
    )
    
    # Schema prefix for AdventureWorks tables
    table_prefix: str = Field(
        default="adventureworks_",
        description="Prefix for table names"
    )


class CacheSettings(BaseSettings):
    """Caching Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="CACHE_",
        env_file=".env",
        extra="ignore"
    )
    
    enabled: bool = Field(
        default=True,
        description="Enable caching"
    )
    
    # Redis settings (optional)
    redis_url: Optional[str] = Field(
        default=None,
        description="Redis connection URL"
    )
    
    # Disk cache settings (fallback)
    disk_cache_dir: str = Field(
        default=".cache/rca_agent",
        description="Directory for disk cache"
    )
    
    # TTL settings
    query_cache_ttl: int = Field(
        default=3600,
        description="Query cache TTL in seconds"
    )
    
    analysis_cache_ttl: int = Field(
        default=1800,
        description="Analysis cache TTL in seconds"
    )


class ObservabilitySettings(BaseSettings):
    """Monitoring and Logging Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="OBSERVABILITY_",
        env_file=".env",
        extra="ignore"
    )
    
    # Application Insights
    app_insights_connection_string: Optional[str] = Field(
        default=None,
        description="Application Insights connection string"
    )
    
    # Logging
    log_level: str = Field(
        default="INFO",
        description="Log level"
    )
    
    log_format: str = Field(
        default="json",
        description="Log format: json or console"
    )
    
    # Metrics
    enable_metrics: bool = Field(
        default=True,
        description="Enable custom metrics"
    )
    
    # Tracing
    enable_tracing: bool = Field(
        default=True,
        description="Enable distributed tracing"
    )


class RCASettings(BaseSettings):
    """RCA Analysis Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="RCA_",
        env_file=".env",
        extra="ignore"
    )
    
    # Analysis parameters
    max_dimensions_to_analyze: int = Field(
        default=10,
        description="Maximum dimensions to analyze in drill-down"
    )
    
    pareto_threshold: float = Field(
        default=0.8,
        description="Pareto threshold (e.g., 80% contribution)"
    )
    
    significance_level: float = Field(
        default=0.05,
        description="Statistical significance level"
    )
    
    min_sample_size: int = Field(
        default=30,
        description="Minimum sample size for statistical tests"
    )
    
    # Hypothesis generation
    max_hypotheses: int = Field(
        default=10,
        description="Maximum hypotheses to generate"
    )
    
    # Output settings
    max_root_causes: int = Field(
        default=5,
        description="Maximum root causes to report"
    )
    
    include_visualizations: bool = Field(
        default=True,
        description="Include auto-generated visualizations"
    )


class APISettings(BaseSettings):
    """API Configuration"""
    
    model_config = SettingsConfigDict(
        env_prefix="API_",
        env_file=".env",
        extra="ignore"
    )
    
    title: str = Field(
        default="RCA Agent API",
        description="API title"
    )
    
    version: str = Field(
        default="1.0.0",
        description="API version"
    )
    
    host: str = Field(
        default="0.0.0.0",
        description="API host"
    )
    
    port: int = Field(
        default=8000,
        description="API port"
    )
    
    # CORS
    cors_origins: List[str] = Field(
        default=["*"],
        description="Allowed CORS origins"
    )
    
    # Rate limiting
    rate_limit_requests: int = Field(
        default=100,
        description="Rate limit requests per minute"
    )
    
    # Request timeout
    request_timeout: int = Field(
        default=600,
        description="Request timeout in seconds"
    )


class Settings(BaseSettings):
    """Main Settings Container"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )
    
    # Environment
    environment: str = Field(
        default="development",
        description="Environment: development, staging, production"
    )
    
    # Debug mode
    debug: bool = Field(
        default=False,
        description="Debug mode"
    )
    
    # Nested settings
    azure_ai: AzureAISettings = Field(default_factory=AzureAISettings)
    fabric: FabricSettings = Field(default_factory=FabricSettings)
    cache: CacheSettings = Field(default_factory=CacheSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)
    rca: RCASettings = Field(default_factory=RCASettings)
    api: APISettings = Field(default_factory=APISettings)
    
    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = ["development", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return v


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Convenience function for dependency injection
def get_azure_ai_settings() -> AzureAISettings:
    return get_settings().azure_ai


def get_fabric_settings() -> FabricSettings:
    return get_settings().fabric


def get_rca_settings() -> RCASettings:
    return get_settings().rca
