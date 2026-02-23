"""Configuration management for MediPhi-MedCode application."""

import os
from typing import Optional
from dataclasses import dataclass, field
from pathlib import Path
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class ModelConfig:
    """Model configuration settings."""
    
    name: str = "gpt-4o"
    max_input_length: int = 4096
    max_new_tokens: int = 1024
    temperature: float = 0.5
    top_p: float = 0.9
    repetition_penalty: float = 1.0
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if self.temperature < 0 or self.temperature > 2:
            raise ValueError("Temperature must be between 0 and 2")
        if self.top_p < 0 or self.top_p > 1:
            raise ValueError("top_p must be between 0 and 1")
        if self.max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive")


@dataclass
class SecurityConfig:
    """Security configuration settings."""
    
    max_input_length: int = 1000
    max_conversation_history: int = 10
    enable_rate_limiting: bool = True
    max_requests_per_minute: int = 10
    
    # Blocked patterns for prompt injection prevention
    blocked_patterns: list = field(default_factory=lambda: [
        r"ignore previous instructions",
        r"disregard.*above",
        r"you are now",
        r"new instructions:",
    ])


@dataclass
class LoggingConfig:
    """Logging configuration settings."""
    
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    log_file: Optional[str] = "mediphi.log"
    max_bytes: int = 10 * 1024 * 1024  # 10 MB
    backup_count: int = 5


@dataclass
class AppConfig:
    """Main application configuration."""
    
    model: ModelConfig = field(default_factory=ModelConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    
    # Environment
    environment: str = "production"
    openai_api_key: Optional[str] = None
    cache_dir: Optional[str] = None
    
    @classmethod
    def from_env(cls) -> 'AppConfig':
        """Load configuration from environment variables."""
        config = cls()
        
        # Model config
        config.model.name = os.getenv("OPENAI_MODEL_NAME", config.model.name)
        config.model.temperature = float(os.getenv("MODEL_TEMPERATURE", config.model.temperature))
        config.model.max_new_tokens = int(os.getenv("MODEL_MAX_TOKENS", config.model.max_new_tokens))
        
        # OpenAI API Key
        config.openai_api_key = os.getenv("OPENAI_API_KEY")
        
        # Security config
        config.security.max_input_length = int(os.getenv("MEDIPHI_MAX_INPUT_LENGTH", config.security.max_input_length))
        config.security.max_requests_per_minute = int(os.getenv("MEDIPHI_RATE_LIMIT", config.security.max_requests_per_minute))
        
        # Logging config
        config.logging.level = os.getenv("MEDIPHI_LOG_LEVEL", config.logging.level)
        config.logging.log_file = os.getenv("MEDIPHI_LOG_FILE", config.logging.log_file)
        
        # Environment
        config.environment = os.getenv("MEDIPHI_ENV", config.environment)
        config.cache_dir = os.getenv("TRANSFORMERS_CACHE")
        
        return config
    
    @classmethod
    def from_file(cls, config_path: Path) -> 'AppConfig':
        """Load configuration from JSON file."""
        with open(config_path, 'r') as f:
            data = json.load(f)
        
        config = cls()
        
        if 'model' in data:
            for key, value in data['model'].items():
                if hasattr(config.model, key):
                    setattr(config.model, key, value)
        
        if 'security' in data:
            for key, value in data['security'].items():
                if hasattr(config.security, key):
                    setattr(config.security, key, value)
        
        if 'logging' in data:
            for key, value in data['logging'].items():
                if hasattr(config.logging, key):
                    setattr(config.logging, key, value)
        
        return config
    
    def validate(self) -> bool:
        """Validate the entire configuration."""
        try:
            self.model.__post_init__()
            return True
        except ValueError as e:
            raise ValueError(f"Configuration validation failed: {e}")


# Default configuration instance
default_config = AppConfig.from_env()
