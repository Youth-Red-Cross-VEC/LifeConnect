"""B1: weak or placeholder secrets are rejected in every environment; production also needs CAPTCHA."""

import pytest
from pydantic import ValidationError

from app.config import Settings

GOOD_KEY = "".join(format(i, "x") for i in range(16)) * 2

BASE = dict(
    DATABASE_URL="sqlite+aiosqlite://",
    GOOGLE_MAPS_API_KEY="x",
    MAIL_SERVER="x",
    MAIL_USERNAME="x",
    MAIL_PASSWORD="smtp-password-that-must-not-leak",
    MAIL_FROM="a@example.com",
    # Construct settings for validation only. Keep CI's loopback provider setting
    # from changing the production configuration cases, which perform no network I/O.
    GOOGLE_MAPS_BASE_URL="https://maps.googleapis.com/maps/api/distancematrix/json",
)
DEPLOYED = dict(
    APP_ENV="production",
    LIFECONNECT_DOMAIN="portal.example.test",
    DATABASE_URL="postgresql+asyncpg://fixture:synthetic-db-3Jx5w9F4sB@postgres:5432/lifeconnect",
    RATE_LIMIT_STORAGE_URI="redis://:synthetic-redis-6Zp2e4M8K@redis:6379/0",
    GOOGLE_MAPS_API_KEY="synthetic-maps",
    RECAPTCHA_SECRET_KEY="synthetic-recaptcha",
    RECAPTCHA_ENFORCED=True,
)


def build(**overrides) -> Settings:
    # _env_file=None: never read a developer's .env in a unit test
    return Settings(_env_file=None, **{**BASE, "SECRET_KEY": GOOD_KEY, **overrides})


@pytest.mark.parametrize("env", ["development", "test", "staging", "production", "anything"])
def test_a_short_secret_is_rejected_in_every_environment(env):
    extra = dict(RECAPTCHA_SECRET_KEY="r", RECAPTCHA_ENFORCED=True) if env == "production" else {}
    with pytest.raises(ValidationError, match="at least 32 characters"):
        build(APP_ENV=env, SECRET_KEY="short-secret-value-123", **extra)


@pytest.mark.parametrize("placeholder", [
    "your-secret-key-here",
    "your-secret-key-here-padded-to-32-chars!!",
    "CHANGE_ME_CHANGE_ME_CHANGE_ME_CHANGE_ME",
    "changeme-changeme-changeme-changeme-12",
    "replace-me-with-a-generated-key-please",
    "this-is-a-placeholder-value-for-the-key",
])
def test_placeholder_secrets_are_rejected_whatever_their_length(placeholder):
    with pytest.raises(ValidationError, match="placeholder"):
        build(SECRET_KEY=placeholder)


def test_a_generated_key_is_accepted_in_development():
    assert build(APP_ENV="development").SECRET_KEY == GOOD_KEY


def test_the_error_does_not_echo_secrets_or_other_settings():
    with pytest.raises(ValidationError) as caught:
        build(SECRET_KEY="short-secret-value-123")
    text = str(caught.value)
    assert "short-secret-value-123" not in text
    assert "smtp-password-that-must-not-leak" not in text


def test_the_error_tells_you_how_to_fix_it():
    with pytest.raises(ValidationError, match="secrets.token_urlsafe"):
        build(SECRET_KEY="short")


def test_production_requires_recaptcha_secret_and_enforcement():
    prod = {key: val for key, val in DEPLOYED.items() if not key.startswith("RECAPTCHA_")}
    with pytest.raises(ValidationError, match="RECAPTCHA_SECRET_KEY"):
        build(**prod, RECAPTCHA_ENFORCED=True)
    with pytest.raises(ValidationError, match="RECAPTCHA_ENFORCED"):
        build(**prod, RECAPTCHA_SECRET_KEY="r", RECAPTCHA_ENFORCED=False)
    with pytest.raises(ValidationError, match="RECAPTCHA_ENFORCED"):
        build(**prod, RECAPTCHA_SECRET_KEY="r")  # the default (false) is not enough
    ok = build(**{**DEPLOYED, "APP_ENV": "Production"})
    assert ok.RECAPTCHA_ENFORCED is True


def test_development_does_not_require_recaptcha():
    ok = build(APP_ENV="development")
    assert ok.RECAPTCHA_ENFORCED is False and ok.RECAPTCHA_SECRET_KEY is None


def test_the_shipped_env_example_fails_loudly_instead_of_running_with_a_placeholder():
    """cp .env.example .env must not give you a working server signing tokens with a public key."""
    from pathlib import Path

    values = {}
    for line in (Path(__file__).resolve().parent.parent / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, **{**BASE, **{k: v for k, v in values.items() if k == "SECRET_KEY"}})


# ------------------------------------------------------------------ B11: docs flag

def test_docs_follow_the_environment_unless_set_explicitly():
    assert build(APP_ENV="development").docs_enabled is True
    assert build(**DEPLOYED).docs_enabled is False
    assert build(ENABLE_DOCS=True, **DEPLOYED).docs_enabled is True
    assert build(APP_ENV="development", ENABLE_DOCS=False).docs_enabled is False


@pytest.mark.parametrize(("name", "value"), [
    ("OTP_TTL_SECONDS", 0), ("OTP_TTL_SECONDS", 901),
    ("OTP_MAX_ATTEMPTS", 0), ("OTP_MAX_ATTEMPTS", 11),
])
def test_recovery_configuration_enforces_short_lived_bounded_codes(name, value):
    with pytest.raises(ValidationError):
        build(**{name: value})


@pytest.mark.parametrize("environment", ["staging", "production"])
@pytest.mark.parametrize(("name", "value"), [
    ("LIFECONNECT_DOMAIN", None),
    ("LIFECONNECT_DOMAIN", "https://portal.example.test"),
    ("DATABASE_URL", "sqlite+aiosqlite://"),
    ("DATABASE_URL", "postgresql://fixture:CHANGE_ME_long_database_password@postgres/lifeconnect"),
    ("DATABASE_URL", "postgresql://fixture:synthetic-db-3Jx5w9F4sB@postgres:99999/lifeconnect"),
    ("RATE_LIMIT_STORAGE_URI", "redis://redis:6379/0"),
    ("RATE_LIMIT_STORAGE_URI", "redis://:synthetic-redis-6Zp2e4M8K@redis:bad/0"),
    ("RATE_LIMIT_STORAGE_URI", "rediss://:synthetic-redis-6Zp2e4M8K@redis/0?ssl_cert_reqs=none"),
    ("GOOGLE_MAPS_BASE_URL", "https://maps.invalid"),
    ("GOOGLE_MAPS_API_KEY", "your-google-maps-api-key"),
    ("MAIL_SERVER", ""),
    ("MAIL_USERNAME", "CHANGE_ME"),
    ("MAIL_FROM", "invalid-address"),
    ("SECRET_KEY", "a" * 48),
])
def test_deployed_settings_reject_insecure_or_incomplete_values(environment, name, value):
    with pytest.raises(ValidationError, match=name) as caught:
        build(**{**DEPLOYED, "APP_ENV": environment, name: value})
    assert "synthetic-db-3Jx5w9F4sB" not in str(caught.value)
    assert "synthetic-redis-6Zp2e4M8K" not in str(caught.value)


def test_staging_accepts_authenticated_tls_redis_and_encoded_postgres_password():
    settings = build(**{**DEPLOYED, "APP_ENV": "staging",
                        "DATABASE_URL": "postgres://fixture:synthetic-db-3Jx%40w9F4sB@postgres/lifeconnect",
                        "RATE_LIMIT_STORAGE_URI": "rediss://:synthetic-redis-6Zp2e4M8K@redis/0"})
    assert settings.APP_ENV == "staging"
    assert settings.ALLOWED_ORIGINS == []
    assert not settings.docs_enabled
