"""API request hardening: request limits, abuse throttling and security headers.

The Vercel preview is additionally protected by Vercel Authentication. This
module provides a second layer of protection at the application boundary.
It is not a substitute for user authentication or authorization.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import time
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .db import connect

# Dashboard refresh currently generates about 110 requests per browser per
# minute. These limits leave room for normal use while bounding abusive traffic.
RATE_LIMITS: dict[str, tuple[int, int]] = {
    "global": (600, 60),
    "write": (60, 60),
    "incident": (10, 60),
    "weather": (60, 60),
}
MAX_REQUEST_BYTES = 64 * 1024
RATE_LIMIT_RETENTION_SECONDS = 24 * 60 * 60


def _client_ip(request: Request) -> str:
    """Return the edge-provided client IP, falling back to the ASGI peer.

    Only a single, syntactically valid IP is accepted. Forwarded-for chains are
    intentionally not parsed because untrusted clients can prepend values.
    """
    candidates = (request.headers.get("x-real-ip"), request.client.host if request.client else None)

    for candidate in candidates:
        if not candidate:
            continue
        try:
            return str(ipaddress.ip_address(candidate.strip()))
        except ValueError:
            continue

    return "unknown"


def _bucket_key(client_ip: str, tier: str) -> tuple[str, str]:
    """Return a privacy-preserving bucket key and the IP digest for audit logs."""
    digest = hashlib.sha256(f"aers-rate-v1:{client_ip}".encode("utf-8")).hexdigest()
    return f"{tier}:{digest}", digest


def _consume_limit(bucket: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
    """Atomically consume one request from a persistent fixed-window bucket.

    The upsert is safe across concurrent serverless instances because the
    counter update is performed by PostgreSQL/SQLite, not process memory.
    """
    now = time.time()

    with connect() as connection:
        row = connection.execute(
            """
            INSERT INTO rate_limit_buckets (bucket, window_start, hit_count)
            VALUES (?, ?, 1)
            ON CONFLICT (bucket) DO UPDATE SET
                hit_count = CASE
                    WHEN rate_limit_buckets.window_start <= ? THEN 1
                    ELSE rate_limit_buckets.hit_count + 1
                END,
                window_start = CASE
                    WHEN rate_limit_buckets.window_start <= ? THEN ?
                    ELSE rate_limit_buckets.window_start
                END
            RETURNING hit_count, window_start
            """,
            (bucket, now, now - window_seconds, now - window_seconds, now),
        ).fetchone()

    count = int(row["hit_count"])
    reset_at = float(row["window_start"]) + window_seconds
    allowed = count <= limit
    retry_after = max(1, int(reset_at - now + 0.999)) if not allowed else 0
    return allowed, count, retry_after


def _request_limit_tiers(request: Request) -> list[tuple[str, int, int]]:
    """Choose applicable limits for this request."""
    method = request.method.upper()
    path = request.url.path

    tiers = [("global", *RATE_LIMITS["global"])]

    if method in {"POST", "PUT", "PATCH", "DELETE"}:
        tiers.append(("write", *RATE_LIMITS["write"]))

    if method == "POST" and path == "/api/incidents":
        tiers.append(("incident", *RATE_LIMITS["incident"]))

    if path == "/api/weather":
        tiers.append(("weather", *RATE_LIMITS["weather"]))

    return tiers


def _security_headers(response: Response, request: Request) -> Response:
    """Apply safe defaults to API responses."""
    headers = response.headers
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
    headers["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    headers["Cross-Origin-Resource-Policy"] = "same-site"
    headers["Cross-Origin-Opener-Policy"] = "same-origin"
    headers["X-Permitted-Cross-Domain-Policies"] = "none"
    headers["X-DNS-Prefetch-Control"] = "off"
    headers["Cache-Control"] = "no-store"

    if request.url.scheme == "https":
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    if "server" in headers:
        del headers["server"]

    return response


def _audit_rate_limit(client_ip_hash: str, method: str, tier: str) -> None:
    """Record throttled requests without retaining raw client IP addresses."""
    try:
        with connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_log (action, entity_type, details, ip_hash)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "RATE_LIMITED",
                    "HTTP_REQUEST",
                    json.dumps({"method": method, "tier": tier}, separators=(",", ":")),
                    client_ip_hash,
                ),
            )
    except Exception:
        # The 429 response must not depend on audit persistence being available.
        pass


async def secure_request(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Validate request size and apply shared rate limits before route handlers."""
    path = request.url.path
    method = request.method.upper()

    if path.startswith("/api/") and method in {"POST", "PUT", "PATCH", "DELETE"}:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BYTES:
                    response = JSONResponse(
                        {"detail": "Request body exceeds the 64 KiB limit."},
                        status_code=413,
                    )
                    return _security_headers(response, request)
            except ValueError:
                response = JSONResponse(
                    {"detail": "Invalid Content-Length header."},
                    status_code=400,
                )
                return _security_headers(response, request)

        body = await request.body()
        if len(body) > MAX_REQUEST_BYTES:
            response = JSONResponse(
                {"detail": "Request body exceeds the 64 KiB limit."},
                status_code=413,
            )
            return _security_headers(response, request)

        content_type = request.headers.get("content-type", "").lower()
        if body and not content_type.startswith("application/json"):
            response = JSONResponse(
                {"detail": "Mutating API requests must use application/json."},
                status_code=415,
            )
            return _security_headers(response, request)

    if path.startswith("/api/") and method != "OPTIONS":
        client_ip = _client_ip(request)
        _, client_ip_hash = _bucket_key(client_ip, "global")

        try:
            for tier, limit, window_seconds in _request_limit_tiers(request):
                bucket, _ = _bucket_key(client_ip, tier)
                allowed, _, retry_after = _consume_limit(bucket, limit, window_seconds)

                if not allowed:
                    _audit_rate_limit(client_ip_hash, method, tier)
                    response = JSONResponse(
                        {"detail": "Too many requests. Please retry later."},
                        status_code=429,
                        headers={"Retry-After": str(retry_after)},
                    )
                    return _security_headers(response, request)
        except Exception:
            # Fail closed: a failed limiter must not silently remove protection.
            response = JSONResponse(
                {"detail": "Request protection is temporarily unavailable."},
                status_code=503,
                headers={"Retry-After": "5"},
            )
            return _security_headers(response, request)

    response = await call_next(request)
    return _security_headers(response, request)
