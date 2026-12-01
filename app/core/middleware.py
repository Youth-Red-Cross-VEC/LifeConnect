"""
Security Headers Middleware.

Adds security headers to all HTTP responses to protect against common attacks.
"""

import logging
from time import perf_counter
import uuid

from starlette.datastructures import MutableHeaders
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from structlog.contextvars import bound_contextvars
from typing import Callable

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware:
    """Attach a server-generated ID and log only fixed metadata and route templates."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        with bound_contextvars(request_id=request_id):
            try:
                await self.app(scope, receive, send_with_id)
            finally:
                method = scope["method"]
                route = scope.get("route")
                logger.info(
                    "HTTP request",
                    extra={
                        "request_id": request_id,
                        "method": (
                            method
                            if method
                            in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
                            else "OTHER"
                        ),
                        "route": getattr(route, "path", "unmatched"),
                        "operation": getattr(route, "unique_id", getattr(route, "name", None)),
                        "status": status,
                        "duration_ms": round((perf_counter() - started) * 1000, 2),
                    },
                )


class CatchAllMiddleware(BaseHTTPMiddleware):
    """Turn an unhandled exception into a plain 500 without leaking details.

    This middleware is installed inside CORSMiddleware, so the browser still receives the CORS
    headers on the error response; Starlette's built-in ServerErrorMiddleware sits outside CORS
    and its responses have no CORS headers, which the frontend reports as an opaque network error.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            return await call_next(request)
        except Exception as exc:
            error_id = uuid.uuid4().hex
            logger.error("Unhandled request failure error_id=%s type=%s", error_id, type(exc).__name__)
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "error_id": error_id},
            )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply browser isolation and cache controls, including preflights and API errors."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        
        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # Prevent clickjacking - page cannot be embedded in iframes
        response.headers["X-Frame-Options"] = "DENY"
        
        # Browsers only honor HSTS over TLS. Never advertise it on plain HTTP responses.
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        
        policy = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        if (response.headers.get("content-type", "").startswith("text/html")
                and request.url.path in {"/docs", "/docs/oauth2-redirect", "/redoc"}):
            # FastAPI's optional documentation pages use inline bootstrapping and CDN assets.
            policy += ("; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                       "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
                       "connect-src 'self'; img-src 'self' data: https://fastapi.tiangolo.com; "
                       "font-src 'self' https://fonts.gstatic.com")
        response.headers["Content-Security-Policy"] = policy

        # Control what referrer info is sent
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # Disable browser features we don't need
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), "
            "camera=(), "
            "geolocation=(), "
            "gyroscope=(), "
            "magnetometer=(), "
            "microphone=(), "
            "payment=(), "
            "usb=()"
        )
        
        # Prevent caching of API responses with sensitive data
        if "/api/" in request.url.path:
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        
        return response
