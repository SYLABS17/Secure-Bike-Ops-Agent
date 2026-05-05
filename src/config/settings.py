"""
RCA Agent Configuration Settings
================================

Centralized configuration management for the RCA Multi-Agent System.
All settings are loaded from environment variables with sensible defaults.
"""

import os
from dataclasses import dataclass, field
from typing import Optional, Dict
from dotenv import load_dotenv

load_dotenv()


@dataclass
class AzureAIConfig:
    """Azure AI Foundry / AI Services configuration."""
    endpoint: str = field(default_factory=lambda: os.getenv("AZURE_AI_ENDPOINT", ""))
    api_key: str = field(default_factory=lambda: os.getenv("AZURE_AI_API_KEY", ""))
    project_name: str = field(default_factory=lambda: os.getenv("AZURE_AI_PROJECT_NAME", ""))
    model_deployment: str = field(default_factory=lambda: os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4o"))
    region: str = field(default_factory=lambda: os.getenv("AZURE_AI_REGION", ""))
    
    # Optional: for SDK that requires these
    subscription_id: str = field(default_factory=lambda: os.getenv("AZURE_AI_SUBSCRIPTION_ID", ""))
    resource_group: str = field(default_factory=lambda: os.getenv("AZURE_AI_RESOURCE_GROUP", ""))
    
    @property
    def base_url(self) -> str:
        """Get base URL for OpenAI-compatible API calls."""
        if "/api/projects/" in self.endpoint:
            return self.endpoint.split("/api/projects/")[0]
        return self.endpoint.rstrip("/")
    
    @property
    def is_configured(self) -> bool:
        """Check if Azure AI is properly configured."""
        return bool(self.endpoint and self.api_key)


@dataclass
class DatabricksConfig:
    """Azure Databricks SQL Warehouse configuration."""
    server_hostname: str = field(default_factory=lambda: os.getenv("DATABRICKS_SERVER_HOSTNAME", ""))
    http_path: str = field(default_factory=lambda: os.getenv("DATABRICKS_HTTP_PATH", ""))
    token: str = field(default_factory=lambda: os.getenv("DATABRICKS_TOKEN", ""))
    catalog: str = field(default_factory=lambda: os.getenv("DATABRICKS_CATALOG", "main"))
    schema: str = field(default_factory=lambda: os.getenv("DATABRICKS_SCHEMA", "rca_demo"))
    
    @property
    def is_configured(self) -> bool:
        """Check if Databricks is properly configured."""
        return bool(self.server_hostname and self.http_path and self.token)


@dataclass
class AppConfig:
    """Application-level configuration."""
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    cache_enabled: bool = field(default_factory=lambda: os.getenv("CACHE_ENABLED", "true").lower() == "true")
    max_retries: int = field(default_factory=lambda: int(os.getenv("MAX_RETRIES", "3")))
    timeout_seconds: int = field(default_factory=lambda: int(os.getenv("TIMEOUT_SECONDS", "180")))


@dataclass
class Settings:
    """Main settings container."""
    azure_ai: AzureAIConfig = field(default_factory=AzureAIConfig)
    databricks: DatabricksConfig = field(default_factory=DatabricksConfig)
    app: AppConfig = field(default_factory=AppConfig)
    
    def validate(self) -> Dict[str, bool]:
        """Validate all configurations and return status."""
        return {
            "azure_ai": self.azure_ai.is_configured,
            "databricks": self.databricks.is_configured,
        }
    
    def summary(self) -> str:
        """Return a summary of the configuration."""
        lines = [
            "=" * 50,
            "RCA Agent Configuration",
            "=" * 50,
            f"Azure AI Endpoint: {self.azure_ai.endpoint[:50]}..." if self.azure_ai.endpoint else "Azure AI: Not configured",
            f"Azure AI Model: {self.azure_ai.model_deployment}",
            f"Databricks Host: {self.databricks.server_hostname[:30]}..." if self.databricks.server_hostname else "Databricks: Not configured",
            "=" * 50,
        ]
        return "\n".join(lines)


# Global settings instance
settings = Settings()
