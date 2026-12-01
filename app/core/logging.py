import logging
import sys
from collections.abc import MutableMapping
from typing import Any
import structlog
from app.config import get_settings


def mask_email(address: str) -> str:
    """Return a log-safe form of an email address: 'j***@example.com'."""
    local, sep, domain = address.partition("@")
    if not sep:
        return "***"
    return f"{local[:1]}***@{domain}"


def setup_logging() -> None:
    """
    Configure structured logging for the application.
    
    Uses structlog for structured JSON logging in production
    and pretty console output in development.
    """
    settings = get_settings()

    # HTTPX info logs contain full URLs, including distance lookups with address and API key.
    for name in ("httpx", "httpcore", "aiosmtplib"):
        logging.getLogger(name).setLevel(logging.WARNING)

    common: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
    ]
    if settings.APP_ENV == "development":
        processors = common + [
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.dev.ConsoleRenderer(colors=True),
        ]
        logging.basicConfig(
            format="%(message)s",
            stream=sys.stdout,
            level=logging.DEBUG if settings.DEBUG else logging.INFO,
        )
    else:
        handler = logging.StreamHandler(sys.stdout)
        formatter = structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=common
            + [
                structlog.stdlib.ExtraAdder(
                    allow={
                        "request_id",
                        "method",
                        "route",
                        "operation",
                        "status",
                        "duration_ms",
                        "job_id",
                        "outcome",
                        "scheduled_at",
                    }
                )
            ],
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                _omit_tracebacks,
                structlog.processors.JSONRenderer(),
            ],
        )
        handler.setFormatter(formatter)
        logging.basicConfig(handlers=[handler], level=logging.INFO)
        # Uvicorn's own handler also reports lifespan and ASGI failures.
        for server_handler in logging.getLogger("uvicorn").handlers:
            server_handler.setFormatter(formatter)
        # Log the safe 429 response rather than SlowAPI's per-client bucket key.
        logging.getLogger("slowapi").setLevel(logging.ERROR)
        processors = common + [
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def _omit_tracebacks(
    logger: Any, method: str, event: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in ("exc_info", "stack_info", "exception", "stack"):
        event.pop(key, None)
    return event


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """
    Get a logger instance with the given name.

    Usage:
        logger = get_logger(__name__)
        logger.info("certificate_template_loaded")
    """
    return structlog.get_logger(name)
