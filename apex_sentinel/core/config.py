import os
from typing import Optional


class Config:
    """Configuration class for Apex Sentinel application."""
    
    # Application settings
    APP_NAME: str = "Apex Sentinel"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Server settings
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "5000"))
    
    # Database settings
    DATABASE_URL: str = os.getenv("DATABASE_URL", "mongodb://localhost:27017/apex-sentinel")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "apex-sentinel")
    
    # Security settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "your-jwt-secret-key-here-change-in-production")
    JWT_ACCESS_TOKEN_EXPIRES: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES", "86400"))  # 24 hours in seconds
    
    # API settings
    API_PREFIX: str = "/api/v1"
    API_TITLE: str = "Apex Sentinel API"
    API_DESCRIPTION: str = "Advanced monitoring and alerting system API"
    
    # Monitoring settings
    ALERT_THRESHOLD_CPU: float = float(os.getenv("ALERT_THRESHOLD_CPU", "80.0"))
    ALERT_THRESHOLD_MEMORY: float = float(os.getenv("ALERT_THRESHOLD_MEMORY", "85.0"))
    ALERT_THRESHOLD_DISK: float = float(os.getenv("ALERT_THRESHOLD_DISK", "90.0"))
    
    # Notification settings
    EMAIL_NOTIFICATIONS_ENABLED: bool = os.getenv("EMAIL_NOTIFICATIONS_ENABLED", "False").lower() == "true"
    SLACK_NOTIFICATIONS_ENABLED: bool = os.getenv("SLACK_NOTIFICATIONS_ENABLED", "False").lower() == "true"
    SLACK_WEBHOOK_URL: Optional[str] = os.getenv("SLACK_WEBHOOK_URL")
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "100"))
    
    @classmethod
    def get(cls, key: str, default=None):
        """Get a configuration value by key."""
        return getattr(cls, key, default)


# Create a global config instance
config = Config()
