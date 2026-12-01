import re

from limits import parse_many
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Literal, Optional
from urllib.parse import unquote, urlsplit

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

MIN_SECRET_KEY_LENGTH = 32
# Anything that looks like the value shipped in .env.example or a doc, never a generated key.
_PLACEHOLDER_SECRET = re.compile(
    r"your[-_ ]?secret|change[-_ ]?me|replace[-_ ]?me|placeholder|secret[-_ ]?key[-_ ]?here|example", re.I
)
_GENERATE_HINT = 'python -c "import secrets; print(secrets.token_urlsafe(48))"'
_DNS_NAME = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII
)
_MAPS_ENDPOINT = "https://maps.googleapis.com/maps/api/distancematrix/json"


def _configured(value: str | None) -> bool:
    return bool(
        value
        and value.strip()
        and not _PLACEHOLDER_SECRET.search(value)
        and not value.lower().startswith(("your-", "your_"))
    )


def _generated_password(value: str | None) -> bool:
    return bool(value and _configured(value) and len(value.strip()) >= 20 and len(set(value)) >= 8)


def _require_shared_rate_limit_store(uri: str) -> None:
    """memory:// keeps one counter per process, so with N workers/replicas the effective
    limit is N times the configured one. Refuse it in production/staging instead of
    silently weakening brute-force protection."""
    if not uri.startswith(("redis://", "rediss://", "redis+unix://")):
        raise ValueError(
            "RATE_LIMIT_STORAGE_URI must be an authenticated shared Redis store when "
            "APP_ENV=production or staging: memory:// counts per process, so the effective "
            "limit is multiplied by the number of web workers/replicas. Install the optional "
            "client with: pip install -r requirements-redis.txt"
        )
    try:
        url = urlsplit(uri)
        if url.scheme == "redis+unix":
            endpoint = bool(
                url.path.startswith("/")
                and len(url.path) > 1
                and not url.hostname
                and url.port is None
            )
        else:
            endpoint = (
                bool(url.hostname)
                and url.port != 0
                and re.fullmatch(r"(?:/[0-9]*)?", url.path) is not None
            )
        valid = (
            endpoint
            and not any(char.isspace() for char in uri)
            and "?" not in uri
            and "#" not in uri
            and _generated_password(unquote(url.password or ""))
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError(
            "RATE_LIMIT_STORAGE_URI requires a Redis endpoint and a generated password of at least "
            "20 characters, without query overrides"
        )


class DatabaseURLSettings(BaseSettings):
    """Shared database URL input for the application and database-only migration jobs."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    DATABASE_URL: str


class Settings(DatabaseURLSettings):
    """
    Application settings loaded from environment variables.
    Uses Pydantic for validation and type safety.
    """

    # Database Configuration
    DATABASE_POOL_SIZE: int = Field(default=20, gt=0)
    DATABASE_MAX_OVERFLOW: int = Field(default=10, ge=0)
    DATABASE_POOL_TIMEOUT: int = Field(default=30, gt=0)
    DATABASE_POOL_RECYCLE: int = Field(default=1800, gt=0)

    # Security - JWT Configuration (Partner will implement auth using these)
    SECRET_KEY: str
    ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=30)

    # External APIs
    GOOGLE_MAPS_API_KEY: str
    GOOGLE_MAPS_BASE_URL: str = _MAPS_ENDPOINT
    RECAPTCHA_SECRET_KEY: Optional[str] = None  # Add when reCAPTCHA API keys are available
    # When true, login endpoints reject requests without a valid reCAPTCHA token. Set true in production.
    RECAPTCHA_ENFORCED: bool = False

    # Email Configuration
    MAIL_SERVER: str
    MAIL_PORT: int = Field(default=587, ge=1, le=65535)
    MAIL_USERNAME: str
    MAIL_PASSWORD: str
    MAIL_FROM: str
    MAIL_USE_TLS: bool = True
    MAIL_CA_FILE: str | None = None

    # Application Settings
    APP_NAME: str = "LifeConnect API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    LIFECONNECT_DOMAIN: str | None = None

    # CORS Settings
    ALLOWED_ORIGINS: list[str] | None = None

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, gt=0)
    # memory:// counts per process. With more than one web worker/replica use a shared
    # store (e.g. redis://host:6379/0) or the effective limit is multiplied by the worker count.
    RATE_LIMIT_STORAGE_URI: str = "memory://"

    # Per-IP limits on credential endpoints (brute force / email flooding)
    ACCOUNT_AUTH_RATE_LIMIT: str = "10/10 minutes"
    ACCOUNT_CODE_SEND_RATE_LIMIT: str = "3/10 minutes"
    SUPPORT_QUERY_RATE_LIMIT: str = "5/minute;30/hour"
    AUTH_RATE_LIMIT: str = "5/minute"
    PASSWORD_RESET_RATE_LIMIT: str = "3/minute"

    # The public blood-request form emails the admins on every submission, so it gets its own, stricter
    # limit (several limits can be joined with ';').
    BLOOD_REQUEST_RATE_LIMIT: str = "5/minute;30/hour"
    # One notification email is sent per new request, BCC'd to at most this many active admins.
    ADMIN_NOTIFY_MAX_RECIPIENTS: int = 20
    NOTIFY_INCLUDE_CONTACT: bool = True
    CERT_RETENTION_DAYS: int = 30

    # One-time codes (admin invite, password reset)
    OTP_TTL_SECONDS: int = Field(default=600, ge=1, le=900)
    OTP_MAX_ATTEMPTS: int = Field(default=5, ge=1, le=10)

    # Donation eligibility: days a donor stays unavailable after donating (90 is the common deferral).
    DONATION_COOLDOWN_DAYS: int = 90

    # Scheduler (enable on exactly ONE dedicated process, never on web workers)
    SCHEDULER_ENABLED: bool = False
    SCHEDULER_TIMEZONE: str = "Asia/Kolkata"
    # Start the in-process scheduler at app startup when SCHEDULER_ENABLED is true.
    RUN_SCHEDULER: bool = True

    # Optional TrueType/OpenType font used to draw certificate text. Unset: DejaVuSans from matplotlib.
    CERT_FONT_PATH: Optional[str] = None

    # Serve /docs, /redoc and /openapi.json. Unset: on in development, off when APP_ENV=production.
    ENABLE_DOCS: Optional[bool] = None

    @property
    def docs_enabled(self) -> bool:
        if self.ENABLE_DOCS is not None:
            return self.ENABLE_DOCS
        return self.APP_ENV in {"test", "development"}

    @field_validator("AUTH_RATE_LIMIT", "PASSWORD_RESET_RATE_LIMIT", "BLOOD_REQUEST_RATE_LIMIT",
                     "SUPPORT_QUERY_RATE_LIMIT", "ACCOUNT_AUTH_RATE_LIMIT", "ACCOUNT_CODE_SEND_RATE_LIMIT")
    @classmethod
    def valid_rate_windows(cls, value: str) -> str:
        for item in parse_many(value):
            if item.amount < 1 or item.get_expiry() < 1:
                raise ValueError("Rate limits require a positive count and duration")
        return value

    @model_validator(mode="after")
    def _validate_security_settings(self) -> "Settings":
        # Every environment: the JWT signing key must be a real secret. A short or copied-from-the-docs
        # key lets anyone who guesses it mint admin tokens.
        if self.SECRET_KEY.strip().lower() in {"secret", "changeme", "your-secret-key-here"} or _PLACEHOLDER_SECRET.search(self.SECRET_KEY):
            raise ValueError(
                f"SECRET_KEY is still a placeholder from the docs or .env.example. Generate one with: {_GENERATE_HINT}"
            )
        if len(self.SECRET_KEY.strip()) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters. Generate one with: {_GENERATE_HINT}"
            )
        self.APP_ENV = self.APP_ENV.strip().lower()
        if self.APP_ENV not in {"development", "test", "staging", "production"}:
            raise ValueError("APP_ENV must identify development, test, staging or production")
        production = self.APP_ENV in {"production", "staging"}
        if self.ALLOWED_ORIGINS is None:
            self.ALLOWED_ORIGINS = [] if production else ["http://localhost:3000", "http://localhost:5173"]
        if any(origin in {"*", "null"} for origin in self.ALLOWED_ORIGINS):
            raise ValueError("ALLOWED_ORIGINS must contain exact HTTPS origins in production and explicit trusted origins in development")
        if production:
            self._validate_deployment_settings(self.ALLOWED_ORIGINS)
        return self

    def _validate_deployment_settings(self, origins: list[str]) -> None:
        if self.DEBUG:
            raise ValueError("DEBUG must be false in staging and production")
        for origin in origins:
            try:
                url = urlsplit(origin)
                valid_port = url.port is None or url.port > 0
                exact = (
                    valid_port
                    and url.hostname
                    and url.username is None
                    and "\\" not in origin
                    and origin == f"https://{url.netloc}"
                    and "*" not in origin
                    and not any(char.isspace() or ord(char) < 32 for char in origin)
                )
            except ValueError:
                exact = False
            if not exact:
                raise ValueError(
                    "ALLOWED_ORIGINS must contain exact HTTPS origins in staging and production"
                )
        _require_shared_rate_limit_store(self.RATE_LIMIT_STORAGE_URI)
        if not self.MAIL_USE_TLS:
            raise ValueError("MAIL_USE_TLS is required for deployed SMTP credentials")
        for name in (
            "MAIL_SERVER",
            "MAIL_USERNAME",
            "MAIL_PASSWORD",
            "RECAPTCHA_SECRET_KEY",
            "GOOGLE_MAPS_API_KEY",
        ):
            if not _configured(getattr(self, name)):
                raise ValueError(f"{name} requires a configured value in staging and production")
        try:
            validate_email(self.MAIL_FROM, check_deliverability=False)
        except EmailNotValidError:
            raise ValueError("MAIL_FROM must be a valid sender address") from None
        if not self.RECAPTCHA_ENFORCED:
            raise ValueError("RECAPTCHA_ENFORCED must be true in staging and production")
        if self.GOOGLE_MAPS_BASE_URL != _MAPS_ENDPOINT:
            raise ValueError(
                "GOOGLE_MAPS_BASE_URL must use the configured Google HTTPS endpoint in staging and production"
            )
        if len(set(self.SECRET_KEY)) < 8:
            raise ValueError(
                f"SECRET_KEY requires a generated value. Generate one with: {_GENERATE_HINT}"
            )
        domain = self.LIFECONNECT_DOMAIN or ""
        if len(domain) > 253 or not _DNS_NAME.fullmatch(domain):
            raise ValueError(
                "LIFECONNECT_DOMAIN must be a lowercase DNS hostname without a scheme, port or path"
            )
        try:
            db = make_url(self.DATABASE_URL)
            valid_db = (
                db.drivername in {"postgres", "postgresql", "postgresql+asyncpg"}
                and db.host
                and db.username
                and db.database
                and db.port != 0
                and (db.port is None or 0 < db.port <= 65535)
                and _generated_password(db.password)
            )
        except (ArgumentError, ValueError):
            valid_db = False
        if not valid_db:
            raise ValueError(
                "DATABASE_URL requires a PostgreSQL host, database, user and generated password "
                "of at least 20 characters"
            )


@lru_cache()
def get_settings() -> Settings:
    """
    Cached settings instance for dependency injection.
    Uses lru_cache to ensure settings are only loaded once.
    """
    return Settings()
