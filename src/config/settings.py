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
class FabricConfig:
    """Microsoft Fabric Data Agent configuration."""
    workspace_id: str = field(default_factory=lambda: os.getenv("FABRIC_WORKSPACE_ID", ""))
    agent_id: str = field(default_factory=lambda: os.getenv("FABRIC_DATA_AGENT_ID", ""))
    tenant_id: str = field(default_factory=lambda: os.getenv("FABRIC_TENANT_ID", ""))
    
    # Legacy name support
    @property
    def data_agent_id(self) -> str:
        return self.agent_id
    
    @property
    def is_configured(self) -> bool:
        """Check if Fabric is properly configured."""
        return bool(self.workspace_id and self.agent_id)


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
    fabric: FabricConfig = field(default_factory=FabricConfig)
    app: AppConfig = field(default_factory=AppConfig)
    
    def validate(self) -> Dict[str, bool]:
        """Validate all configurations and return status."""
        return {
            "azure_ai": self.azure_ai.is_configured,
            "fabric": self.fabric.is_configured,
        }
    
    def summary(self) -> str:
        """Return a summary of the configuration."""
        lines = [
            "=" * 50,
            "RCA Agent Configuration",
            "=" * 50,
            f"Azure AI Endpoint: {self.azure_ai.endpoint[:50]}..." if self.azure_ai.endpoint else "Azure AI: Not configured",
            f"Azure AI Model: {self.azure_ai.model_deployment}",
            f"Fabric Workspace: {self.fabric.workspace_id[:20]}..." if self.fabric.workspace_id else "Fabric: Not configured",
            "=" * 50,
        ]
        return "\n".join(lines)


# Global settings instance
settings = Settings()
