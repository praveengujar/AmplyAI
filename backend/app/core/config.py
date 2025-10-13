"""
Application Configuration
Manages all environment variables and settings
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List
import os


class Settings(BaseSettings):
    """Application settings from environment variables"""

    # Environment
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # Database
    DATABASE_URL: str = Field(
        default="postgresql://amplyai:dev_password@localhost:5432/amplyai_dev"
    )
    TEST_DATABASE_URL: str = Field(
        default="postgresql://amplyai:dev_password@localhost:5432/amplyai_test"
    )

    # Redis
    REDIS_URL: str = Field(default="redis://localhost:6379")

    # Security
    SECRET_KEY: str = Field(default="dev-secret-key-change-in-production")
    JWT_SECRET: str = Field(default="dev-jwt-secret-change-in-production")
    JWT_ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    ENCRYPTION_KEY: str = Field(default="dev-encryption-key-32-chars-long")

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Google Cloud Platform
    GCP_PROJECT_ID: str = Field(default="")
    GCP_REGION: str = Field(default="us-central1")
    GOOGLE_APPLICATION_CREDENTIALS: str = Field(default="")
    VERTEX_AI_LOCATION: str = Field(default="us-central1")

    # Social Media APIs
    META_APP_ID: str = Field(default="")
    META_APP_SECRET: str = Field(default="")
    META_REDIRECT_URI: str = Field(default="http://localhost:3000/auth/meta/callback")

    TIKTOK_CLIENT_KEY: str = Field(default="")
    TIKTOK_CLIENT_SECRET: str = Field(default="")
    TIKTOK_REDIRECT_URI: str = Field(default="http://localhost:3000/auth/tiktok/callback")

    LINKEDIN_CLIENT_ID: str = Field(default="")
    LINKEDIN_CLIENT_SECRET: str = Field(default="")
    LINKEDIN_REDIRECT_URI: str = Field(default="http://localhost:3000/auth/linkedin/callback")

    # Email
    SENDGRID_API_KEY: str = Field(default="")
    FROM_EMAIL: str = Field(default="noreply@amplyai.com")

    # Monitoring
    LANGSMITH_API_KEY: str = Field(default="")
    LANGSMITH_PROJECT: str = Field(default="amplyai")

    # Computer Vision
    AZURE_CV_ENDPOINT: str = Field(default="")
    AZURE_CV_KEY: str = Field(default="")

    class Config:
        env_file = ".env"
        case_sensitive = True

    def get_database_url(self, test: bool = False) -> str:
        """Get database URL for testing or production"""
        if test:
            return self.TEST_DATABASE_URL
        return self.DATABASE_URL

    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self.ENVIRONMENT.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development"""
        return self.ENVIRONMENT.lower() == "development"


# Global settings instance
settings = Settings()