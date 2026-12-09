"""Defense-in-depth request controls for the AERS API.

The deployed preview is also protected by Vercel Authentication. This module
adds application-level controls so direct or automated API traffic is bounded.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import time
from typing import Callable, Awaitable

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .db import connect

# Global cap is deliberately above the current dashboard's polling volume.
RATE_LIMITS = {
    "global": (180, 60),
    "write": (25, 60),
    "incident": (5, 60),
    "weather": (8, 60),
}
MAX_REQUEST_BYTES = 64 * 1024


def _client_address(request: Request) -> str:
    """Use Vercel's edge-provided address, then the ASGI peer as a fallback."""
    candidates = [request.headers.get("x-real-ip")]
    if request.client:
        candidates.append(request.client.host)
    for candidate in candidates:
        if not candidate:
            continue
        value = candidate.split(",", 1)[0].strip()
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            continue
    return "unknown"


def _rate_key(address: str, tier: str) -> tuple[str, str]:
    # Do not store a raw client address in the database or logs.
    digest = hashlib.sha256(("aers-rate-v1:" + address).encode("utf-8")).hexdigest()
    return f"{tier}:{digest}", digest


def _consume(bucket: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
    now = time.time()
    with connect() as connection:
        row = connection.execute(
            """
            INSERT INTO rate_limit_buckets(bucket, window_start, hit_count)
            VALUES(?, ?, 1)
            ON CONFLICT(bucket) DO UPDATE SET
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
            (
                bucket,
                now,
                now - window_seconds,
                now - window_seconds,
                now,
            ),
        ).fetchone()

        count = int(row["hit_count"])
        reset_at = float(row["window_start"]) + window_seconds
        allowed = count <= limit
        retry_after = max(1, int(reset_at - now + 0.999)) if not allowed else 0
        return allowed, count, retry_after


def _tiers(request: Request) -> list[tuple[str, int, int]]:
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


async def secure_request(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    path = request.url.path
    method = request.method.upper()

    if path.startswith("/api/") and method in {"POST", "PUT", "PATCH", "DELETE"}:
        # Read once so chunked requests cannot bypass the body-size cap.
        body = await request.body()
        if len(body) > MAX_REQUEST_BYTES:
            response = JSONResponse(
                {"detail": "Request body exceeds the 64 KiB limit."},
                status_code=413,
            )
            response.headers["Cache-Control"] = "no-store"
            return _security_headers(response, request)

        content_type = request.headers.get("content-type", "").lower()
        if body and not content_type.startswith("application/json"):
            response = JSONResponse(
                {"detail": "Mutating API requests must use application/json."},
                status_code=415,
            )
            response.headers["Cache-Control"] = "no-store"
            return _security_headers(response, request)

    if path.startswith("/api/") and method != "OPTIONS":
        address = _client_address(request)
        _, ip_hash = _rate_key(address, "global")
        try:
            for tier, limit, window_seconds in _tiers(request):
                bucket, _ = _rate_key(address, tier)
                allowed, count, retry_after = _consume(bucket, limit, window_seconds)
                if not allowed:
                    with connect() as connection:
                        connection.execute(
                            """
                            INSERT INTO audit_log(action, entity_type, details, ip_hash)
                            VALUES(?, ?, ?, ?)
                            """,
                            (
                                "RATE_LIMITED",
                                "HTTP_REQUEST",
                                json.dumps({"method": method, "tier": tier}),
                                ip_hash,
                            ),
                        )
                    response = JSONResponse(
                        {"detail": "Too many requests. Please retry later."},
                        status_code=429,
                        headers={"Retry-After": str(retry_after)},
                    )
                    response.headers["Cache-Control"] = "no-store"
                    return _security_headers(response, request)
        except Exception:
            # Fail closed: a failed limiter must not silently disable controls.
            response = JSONResponse(
                {"detail": "Request protection is temporarily unavailable."},
                status_code=503,
                headers={"Retry-After": "5"},
            )
            response.headers["Cache-Control"] = "no-store"
            return _security_headers(response, request)

    response = await call_next(request)
    return _security_headers(response, request)


def _security_headers(response: Response, request: Request) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    response.headers["Cross-Origin-Resource-Policy"] = "same-site"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["X-DNS-Prefetch-Control"] = "off"
    response.headers["Cache-Control"] = "no-store"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers.pop("server", None)
    return response
