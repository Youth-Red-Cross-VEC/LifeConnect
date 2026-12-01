"""A3, A4, B9: deployment files must not expose the database, must pin the trusted proxy, and must ship SPA headers."""

import re
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from fastapi import Response
from httpx import ASGITransport, AsyncClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.auth.router import _set_refresh_cookie
from app.main import app, create_app
from tests.test_config_validation import DEPLOYED, build

ROOT = Path(__file__).resolve().parent.parent
LOGIN = "/api/v1/auth/donor/login"


def _load(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))


def _env(service: dict) -> dict:
    env = service.get("environment", [])
    if isinstance(env, dict):
        return {k: str(v) for k, v in env.items()}
    return dict(item.split("=", 1) for item in env)


def _default_of(value: str) -> str:
    """'${NAME:-default}' -> 'default'; a literal stays as is."""
    m = re.fullmatch(r"\$\{[A-Z_]+:-([^}]*)\}", value)
    return m.group(1) if m else value


def _published(service: dict) -> list[str]:
    return [str(p) for p in service.get("ports", [])]


# ---------------------------------------------------------------- A3: client IP behind nginx

def _trusted_proxy_ip() -> str:
    compose = _load("docker-compose.yml")
    return _default_of(_env(compose["services"]["api"])["FORWARDED_ALLOW_IPS"])


def test_only_the_pinned_nginx_container_is_a_trusted_proxy():
    compose = _load("docker-compose.yml")
    trusted = _trusted_proxy_ip()
    assert trusted != "*", "trusting every peer lets any client spoof X-Forwarded-For"
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", trusted), "trust one address, not a subnet or a list"

    nginx_ip = compose["services"]["frontend"]["networks"]["default"]["ipv4_address"]
    assert nginx_ip == trusted, "the trusted address must be the frontend (nginx) container's pinned address"
    subnet = compose["networks"]["default"]["ipam"]["config"][0]["subnet"]
    assert nginx_ip.rsplit(".", 1)[0] == subnet.rsplit(".", 1)[0]


def test_uvicorn_runs_with_proxy_headers_enabled():
    compose = _load("docker-compose.yml")
    assert "--proxy-headers" in compose["services"]["api"]["command"][-1].split()
    assert "--proxy-headers" in (ROOT / "Dockerfile").read_text(encoding="utf-8")


def test_nginx_replaces_spoofable_forwarding_headers_with_connection_values():
    conf = (ROOT / "frontend" / "nginx-site.conf").read_text(encoding="utf-8")
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in conf
    assert "$proxy_add_x_forwarded_for" not in conf
    assert "proxy_set_header Forwarded \"\";" in conf
    assert "proxy_set_header X-Forwarded-Proto $scheme;" in conf


def test_nginx_api_body_limit_matches_the_application_limit():
    from app.core.api_limits import MAX_BODY_BYTES

    site = (ROOT / "frontend" / "nginx-site.conf").read_text(encoding="utf-8")
    proxy = site.split("location ^~ /api/ {", 1)[1].split("}", 1)[0]
    for directive in ("client_max_body_size", "client_body_buffer_size"):
        size = re.search(rf"{directive} (\d+)k;", proxy)
        assert size and int(size[1]) * 1024 == MAX_BODY_BYTES
    assert "proxy_max_temp_file_size 0;" in proxy
    assert 'proxy_set_header Accept-Encoding "";' in proxy and "gzip off;" in proxy
    assert 'add_header Cache-Control "no-store, no-cache, must-revalidate" always;' in proxy


async def _attempts(wrapped_app, peer: str, forwarded_for: list[str]) -> list[int]:
    transport = ASGITransport(app=wrapped_app, client=(peer, 40000))
    codes = []
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        for xff in forwarded_for:
            r = await c.post(
                LOGIN,
                json={"email": "nobody@example.com", "password": "Wrong123"},
                headers={"X-Forwarded-For": xff},
            )
            codes.append(r.status_code)
    return codes


@pytest.mark.asyncio
async def test_two_clients_behind_nginx_get_separate_rate_limit_buckets(client):
    wrapped = ProxyHeadersMiddleware(app, trusted_hosts=_trusted_proxy_ip())
    nginx = _trusted_proxy_ip()

    noisy = await _attempts(wrapped, nginx, ["203.0.113.10"] * 8)
    quiet = await _attempts(wrapped, nginx, ["203.0.113.20"])

    assert 429 in noisy, "the login limit must still trip for one client"
    assert quiet == [401], "a different client must not inherit the noisy client's exhausted budget"


@pytest.mark.asyncio
async def test_spoofed_forwarded_for_from_an_untrusted_peer_is_ignored(client):
    wrapped = ProxyHeadersMiddleware(app, trusted_hosts=_trusted_proxy_ip())

    # A client that talks to the API directly and rotates X-Forwarded-For must not dodge the limit.
    codes = await _attempts(wrapped, "198.51.100.77", [f"203.0.113.{i}" for i in range(1, 9)])

    assert 429 in codes


# ---------------------------------------------------------------- A4: compose exposure

def test_database_is_not_published_by_the_base_compose_file():
    compose = _load("docker-compose.yml")
    assert not _published(compose["services"]["postgres"])


def test_nothing_but_the_frontend_is_published_beyond_loopback():
    compose = _load("docker-compose.yml")
    for name, service in compose["services"].items():
        for port in _published(service):
            if name == "frontend":
                continue  # the intended public entry point
            assert port.startswith("127.0.0.1:"), f"{name} publishes {port} on every interface"


def test_postgres_password_is_required_everywhere_it_is_used():
    compose = _load("docker-compose.yml")
    assert _env(compose["services"]["postgres"])["POSTGRES_PASSWORD"].startswith("${POSTGRES_PASSWORD:?")
    for name in ("api", "scheduler"):
        url = _env(compose["services"][name])["DATABASE_URL"]
        assert "${POSTGRES_PASSWORD:?" in url, f"{name} would start with an empty database password"


def test_dev_override_publishes_only_on_loopback():
    dev = _load("docker-compose.dev.yml")
    published = [p for s in dev["services"].values() for p in _published(s)]
    assert published, "the dev override exists to publish postgres/api for local debugging"
    assert all(p.startswith("127.0.0.1:") for p in published)


# ---------------------------------------------------------------- B9: SPA security headers

def _snippet() -> str:
    return (ROOT / "frontend" / "security-headers.conf").read_text(encoding="utf-8")


def test_spa_pages_and_assets_carry_the_security_headers():
    conf = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    prod = (ROOT / "frontend" / "nginx-production.conf.template").read_text(encoding="utf-8")
    site = (ROOT / "frontend" / "nginx-site.conf").read_text(encoding="utf-8")
    assert "include snippets/site.conf;" in conf and "include snippets/site.conf;" in prod
    assert "include snippets/security-headers.conf;" in site.split("location")[0]
    assert "add_header" not in site.split("location / {")[1], "SPA and assets must inherit server headers"
    assert "server_tokens off;" in conf
    for name in (
        "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy",
        "Content-Security-Policy",
    ):
        assert re.search(rf"add_header {name} .* always;", _snippet()), f"{name} missing"
    upstream = (ROOT / "frontend" / "nginx-upstream.conf").read_text(encoding="utf-8")
    assert 'default "";' in upstream and 'https "max-age=31536000";' in upstream
    assert "add_header Strict-Transport-Security $lifeconnect_hsts always;" in _snippet()
    assert "proxy_hide_header Strict-Transport-Security;" in site


def test_csp_is_strict_and_allows_exactly_the_origins_the_frontend_uses():
    csp = re.search(r'add_header Content-Security-Policy "([^"]+)" always;', _snippet()).group(1)
    directives = {d.split()[0]: d.split()[1:] for d in (x.strip() for x in csp.split(";")) if d}

    assert directives["default-src"] == ["'self'"]
    assert directives["object-src"] == ["'none'"]
    assert directives["base-uri"] == ["'self'"]
    assert directives["frame-ancestors"] == ["'none'"]
    assert "'unsafe-eval'" not in csp and "'unsafe-inline'" not in directives["script-src"]
    assert "*" not in " ".join(sum(directives.values(), []))

    assert "https://www.google.com/recaptcha/" in directives["script-src"]
    assert "https://www.gstatic.com/recaptcha/" in directives["script-src"]
    assert "https://www.google.com/recaptcha/" in directives["frame-src"]
    assert "https://fonts.googleapis.com" in directives["style-src"]
    assert "https://cdnjs.cloudflare.com" in directives["style-src"]
    assert "https://fonts.gstatic.com" in directives["font-src"]
    assert "https://cdnjs.cloudflare.com" in directives["font-src"]
    assert directives["connect-src"] == ["'self'", "https://www.google.com/recaptcha/"]


def test_frontend_image_ships_the_snippet():
    dockerfile = (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    assert "security-headers.conf /etc/nginx/snippets/security-headers.conf" in dockerfile


class ComposeLoader(yaml.SafeLoader):
    pass


def _compose_override(loader, node):
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return loader.construct_sequence(node)


ComposeLoader.add_constructor("!override", _compose_override)
ComposeLoader.add_constructor("!reset", lambda loader, node: None)


def test_production_overlay_exposes_only_the_tls_edge_and_keeps_state_private():
    overlay = yaml.load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = overlay["services"]
    assert _published(services["frontend"]) == ["80:80", "443:443"]
    for name in ("api", "scheduler", "migrate", "postgres", "redis"):
        assert not _published(services[name])
    assert services["postgres"]["networks"] == services["redis"]["networks"] == ["data"]
    assert services["scheduler"]["networks"] == ["data"]
    assert overlay["networks"]["data"]["internal"] is True
    assert _env(services["api"])["APP_ENV"] == "production"
    redis = services["redis"]
    assert redis["secrets"] == ["lifeconnect_redis_password"]
    assert redis["command"] == ["sh", "/etc/lifeconnect/redis-start.sh"]
    assert "environment" not in redis
    assert "/run/secrets/lifeconnect_redis_password" in redis["healthcheck"]["test"][1]
    assert services["frontend"]["volumes"][0]["read_only"] is True
    assert services["frontend"]["build"]["args"]["VITE_RECAPTCHA_SITE_KEY"].startswith(
        "${VITE_RECAPTCHA_SITE_KEY:?"
    )


def test_production_migrations_have_separate_credentials_and_runtime_checks_revision():
    overlay = yaml.load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = overlay["services"]
    for name in ("api", "scheduler"):
        service = services[name]
        assert service["env_file"][0].startswith("${LIFECONNECT_APP_ENV_FILE:?")
        assert "DATABASE_URL" not in service["environment"]
    migration = services["migrate"]
    assert migration["env_file"][0].startswith("${LIFECONNECT_MIGRATION_ENV_FILE:?")
    assert migration["command"] == ["python", "-m", "alembic", "upgrade", "head"]
    assert migration["profiles"] == ["migration"] and migration["networks"] == ["data"]
    assert "alembic current --check-heads && exec" in services["api"]["command"][-1]


def test_production_retains_bounded_service_logs_and_disables_postgres_request_diagnostics():
    overlay = yaml.load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = overlay["services"]
    for service in services.values():
        assert service["logging"] == {"driver": "local", "options": {"max-size": "10m", "max-file": "3"}}
    command = services["postgres"]["command"]
    assert "log_min_messages=fatal" in command and "log_min_error_statement=panic" in command
    assert "log_error_verbosity=terse" in command


def test_release_overlay_selects_prebuilt_images_and_resets_builds():
    overlay = yaml.load((ROOT / "docker-compose.release.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = overlay["services"]
    artifact_variables = {
        "api": "LIFECONNECT_API_RELEASE_IMAGE",
        "scheduler": "LIFECONNECT_API_RELEASE_IMAGE",
        "migrate": "LIFECONNECT_API_RELEASE_IMAGE",
        "frontend": "LIFECONNECT_FRONTEND_RELEASE_IMAGE",
        "postgres": "LIFECONNECT_POSTGRES_IMAGE",
        "redis": "LIFECONNECT_REDIS_IMAGE",
    }
    assert set(services) == set(artifact_variables)
    for name, variable in artifact_variables.items():
        assert services[name]["image"].startswith("${" + variable + ":?")
    for name in ("api", "scheduler", "migrate", "frontend"):
        assert services[name]["build"] is None


def test_staging_overlay_isolates_storage_and_keeps_mail_on_an_internal_network():
    staging = yaml.load((ROOT / "docker-compose.staging.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = staging["services"]
    assert staging["name"] == "lifeconnect-staging"
    for name in ("postgres", "api", "scheduler", "frontend"):
        assert "container_name" in services[name] and services[name]["container_name"] is None
    assert {volume["name"] for volume in staging["volumes"].values()} == {
        "lifeconnect-staging-postgres-data", "lifeconnect-staging-redis-data", "lifeconnect-staging-certificates",
    }
    assert _published(services["frontend"]) == ["127.0.0.1:${LIFECONNECT_STAGING_HTTPS_PORT:-8443}:443"]
    assert services["frontend"]["networks"]["default"]["ipv4_address"] == services["api"]["environment"]["FORWARDED_ALLOW_IPS"]
    for name in ("api", "scheduler"):
        env = services[name]["environment"]
        assert env["APP_ENV"] == "staging"
        assert env["DATABASE_URL"].endswith("@postgres:5432/lifeconnect_staging")
        assert env["RATE_LIMIT_STORAGE_URI"].endswith("@redis:6379/0")
        assert env["MAIL_SERVER"] == "mailpit" and env["MAIL_USE_TLS"] == "true"
    assert services["migrate"]["environment"]["LIFECONNECT_STAGING_MIGRATION"] == "true"
    sink = services["mailpit"]
    assert sink["networks"] == ["mail"] and staging["networks"]["mail"]["internal"] is True
    assert not _published(sink)
    assert sink["environment"]["MP_SMTP_REQUIRE_STARTTLS"] == "true"
    assert sink["environment"]["MP_SMTP_ALLOWED_RECIPIENTS"] == r"(?i)@example\.com$"
    assert all("RELAY" not in key and "FORWARD" not in key for key in sink["environment"])


def test_production_python_services_have_one_private_persistent_write_mount():
    overlay = yaml.load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)
    services = overlay["services"]
    for name in ("api", "scheduler"):
        service = services[name]
        assert service["read_only"] is service["init"] is True
        assert service["cap_drop"] == ["ALL"]
        assert service["security_opt"] == ["no-new-privileges:true"]
        assert service["volumes"] == ["generated_certificates:/code/app/static/images/certificates"]
    assert services["scheduler"]["depends_on"]["api"]["condition"] == "service_healthy"
    assert services["scheduler"]["environment"]["RUN_SCHEDULER"] == "true"
    assert "&& exec python -m uvicorn" in _load("docker-compose.yml")["services"]["api"]["command"][-1]


def test_production_tls_template_pins_protocols_certificate_and_redirect_host():
    conf = (ROOT / "frontend" / "nginx-production.conf.template").read_text(encoding="utf-8")
    assert "return 308 https://${LIFECONNECT_DOMAIN}$request_uri;" in conf
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in conf
    assert "ssl_reject_handshake on;" in conf
    assert "ssl_certificate /etc/nginx/tls/fullchain.pem;" in conf
    assert "ssl_certificate_key /etc/nginx/tls/privkey.pem;" in conf


@pytest.mark.parametrize("environment,secure", [("production", True), ("staging", True), ("development", False)])
def test_refresh_cookie_matches_transport_and_is_http_only(monkeypatch, environment, secure):
    monkeypatch.setattr(import_module("app.api.auth.router"), "get_settings", lambda: SimpleNamespace(
        APP_ENV=environment, REFRESH_TOKEN_EXPIRE_DAYS=7,
    ))
    response = Response()
    _set_refresh_cookie(response, "synthetic-test-token")
    attributes = {v.strip().lower() for v in response.headers["set-cookie"].split(";")[1:]}
    expected_path = "path=/" if secure else "path=/api/v1/auth"
    assert {"httponly", "samesite=strict", expected_path} <= attributes
    assert response.headers["set-cookie"].startswith("__Host-") is secure
    assert not any(value.startswith("domain=") for value in attributes)
    assert ("secure" in attributes) is secure


PROD = DEPLOYED


def test_production_defaults_to_same_origin_and_accepts_explicit_https_origins():
    assert build(**PROD).ALLOWED_ORIGINS == []
    assert build(**PROD, ALLOWED_ORIGINS=["https://portal.example.test"]).ALLOWED_ORIGINS == [
        "https://portal.example.test"
    ]
    assert "http://localhost:5173" in build(APP_ENV="development").ALLOWED_ORIGINS


@pytest.mark.parametrize("origin", ["*", "http://localhost:5173", "https://*.example.test",
                                      "https://portal.example.test/path", "https://u@portal.example.test"])
def test_production_rejects_overbroad_or_invalid_cors(origin):
    with pytest.raises(ValueError, match="exact HTTPS origins"):
        build(**PROD, ALLOWED_ORIGINS=[origin])


def test_production_rejects_debug():
    with pytest.raises(ValueError, match="DEBUG must be false"):
        build(**PROD, DEBUG=True)


async def test_production_api_rejects_untrusted_hosts_and_accepts_deployment_host(monkeypatch):
    settings = build(**PROD)
    monkeypatch.setattr(import_module("app.main"), "get_settings", lambda: settings)
    deployed = create_app()
    async with AsyncClient(transport=ASGITransport(app=deployed), base_url="https://portal.example.test") as client:
        assert (await client.get("/api/v1/")).status_code == 200
        rejected = await client.get("/api/v1/", headers={"Host": "untrusted.example.test"})
        assert rejected.status_code == 400
        assert rejected.headers["x-content-type-options"] == "nosniff"
