const API_ORIGIN = "https://aers-api-git-deploy-vercel-prep-nous-kods.vercel.app";
const MAX_BODY_BYTES = 64 * 1024;
const ALLOWED_METHODS = new Set(["GET", "POST", "PATCH"]);

function applySecurityHeaders(response) {
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("X-Frame-Options", "DENY");
  response.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  response.setHeader("X-DNS-Prefetch-Control", "off");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader(
    "Content-Security-Policy",
    "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
  );
  response.setHeader("Cross-Origin-Resource-Policy", "same-site");
  response.setHeader("Cross-Origin-Opener-Policy", "same-origin");
  response.setHeader("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
}

function jsonError(response, statusCode, detail) {
  applySecurityHeaders(response);
  response.status(statusCode).json({ detail });
}

export default async function handler(request, response) {
  const method = (request.method || "GET").toUpperCase();

  if (!ALLOWED_METHODS.has(method)) {
    applySecurityHeaders(response);
    response.setHeader("Allow", "GET, POST, PATCH");
    response.status(405).json({ detail: "Method not allowed." });
    return;
  }

  if (method === "OPTIONS") {
    applySecurityHeaders(response);
    response.status(204).end();
    return;
  }

  const bypassSecret = process.env.AERS_API_BYPASS_SECRET;
  if (!bypassSecret) {
    jsonError(response, 503, "The AERS API proxy is not configured.");
    return;
  }

  const host = request.headers.host;
  const origin = request.headers.origin;
  const isMutation = method === "POST" || method === "PATCH";

  // Same-origin enforcement prevents a third-party site from submitting
  // state-changing requests through a browser's authenticated preview session.
  if (isMutation && (!host || origin !== `https://${host}`)) {
    jsonError(response, 403, "Cross-origin state changes are not allowed.");
    return;
  }

  const contentLength = Number(request.headers["content-length"] || 0);
  if (Number.isFinite(contentLength) && contentLength > MAX_BODY_BYTES) {
    jsonError(response, 413, "Request body exceeds the 64 KiB limit.");
    return;
  }

  try {
    const incomingUrl = new URL(
      request.url || "/api",
      `https://${host || "aers-web.local"}`
    );
    if (!incomingUrl.pathname.startsWith("/api/")) {
      jsonError(response, 404, "API route not found.");
      return;
    }

    // Vercel maps /api/:path* to this catch-all function. Prefer its
    // framework-parsed route parameter, with the original URL as a fallback.
    const routePath = request.query?.path;
    const routeSegments = Array.isArray(routePath)
      ? routePath
      : typeof routePath === "string"
        ? routePath.split("/")
        : incomingUrl.pathname.slice("/api/".length).split("/");

    if (
      routeSegments.length === 0 ||
      routeSegments.some((segment) => {
        const value = String(segment);
        return !value || value === "." || value === ".." || value.includes("\\0");
      })
    ) {
      jsonError(response, 400, "Invalid API path.");
      return;
    }

    const apiPath = routeSegments.map((segment) => encodeURIComponent(String(segment))).join("/");
    const upstreamUrl = new URL(`/api/${apiPath}`, API_ORIGIN);
    upstreamUrl.search = incomingUrl.search;

    const headers = new Headers();
    for (const name of ["accept", "content-type", "x-request-id"]) {
      const value = request.headers[name];
      if (typeof value === "string") {
        headers.set(name, value);
      }
    }

    // Vercel supplies x-real-ip at the edge. Forward it so the API rate limiter
    // sees the originating client rather than this serverless function.
    const clientIp = request.headers["x-real-ip"];
    if (typeof clientIp === "string") {
      headers.set("x-real-ip", clientIp);
    }

    headers.set("x-vercel-protection-bypass", bypassSecret);

    let body;
    if (method !== "GET" && method !== "HEAD" && request.body !== undefined) {
      body = typeof request.body === "string" || Buffer.isBuffer(request.body)
        ? request.body
        : JSON.stringify(request.body);
    }

    const upstream = await fetch(upstreamUrl, {
      method,
      headers,
      body,
      redirect: "manual",
      signal: AbortSignal.timeout(35_000),
    });

    const responseBody = await upstream.text();
    applySecurityHeaders(response);
    response.status(upstream.status);
    response.setHeader(
      "Content-Type",
      upstream.headers.get("content-type") || "application/json"
    );

    const cacheControl = upstream.headers.get("cache-control");
    if (cacheControl) {
      response.setHeader("Cache-Control", cacheControl);
    }

    const requestId = upstream.headers.get("x-request-id");
    if (requestId) {
      response.setHeader("X-Request-ID", requestId);
    }

    response.send(responseBody);
  } catch (error) {
    const isTimeout = error?.name === "TimeoutError";
    jsonError(
      response,
      isTimeout ? 504 : 502,
      isTimeout ? "The AERS API request timed out." : "The AERS API is temporarily unavailable."
    );
  }
}
