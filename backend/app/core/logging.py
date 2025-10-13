"""
Structured Logging Configuration
Sets up consistent logging across the application
"""

import structlog
import logging.config
from typing import Any, Dict
import sys
import os

from .config import settings


def setup_logging() -> None:
    """Configure structured logging"""

    # Configure stdlib logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO if settings.is_production else logging.DEBUG,
    )

    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer() if not settings.is_production
            else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = __name__) -> structlog.BoundLogger:
    """Get a structured logger instance"""
    return structlog.get_logger(name)


class SecurityLogger:
    """Security-focused logging utility"""

    def __init__(self):
        self.logger = get_logger("security")

    def log_auth_attempt(self, email: str, success: bool, ip: str):
        """Log authentication attempts"""
        self.logger.info(
            "auth_attempt",
            email=email,
            success=success,
            ip_address=ip,
        )

    def log_oauth_exchange(self, platform: str, user_id: str, success: bool):
        """Log OAuth token exchanges"""
        self.logger.info(
            "oauth_exchange",
            platform=platform,
            user_id=user_id,
            success=success,
        )

    def log_sensitive_operation(self, operation: str, user_id: str, details: Dict[str, Any]):
        """Log sensitive operations"""
        self.logger.warning(
            "sensitive_operation",
            operation=operation,
            user_id=user_id,
            details=details,
        )

    def log_security_violation(self, violation_type: str, details: Dict[str, Any]):
        """Log security violations"""
        self.logger.error(
            "security_violation",
            violation_type=violation_type,
            details=details,
        )


# Global security logger instance
security_logger = SecurityLogger()