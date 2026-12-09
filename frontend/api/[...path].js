const API_ORIGIN = "https://aers-api-git-deploy-vercel-prep-nous-kods.vercel.app";

export default async function handler(req, res) {
  const method = (req.method || "GET").toUpperCase();
  if (!["GET", "POST", "PATCH", "OPTIONS"].includes(method)) {
    res.status(405).json({ detail: "Method not allowed" });
    return;
  }

  if (method === "OPTIONS") {
    res.status(204).end();
    return;
  }

  const bypassSecret = process.env.AERS_API_BYPASS_SECRET;
  if (!bypassSecret) {
    res.status(503).json({ detail: "AERS API proxy is not configured" });
    return;
  }

  try {
    const incoming = new URL(req.url || "/api", "https://aers-web.local");
    const apiPath = incoming.pathname.replace(/^\/api(?=\/|$)/, "") || "/";
    const target = new URL(`/api${apiPath}`, API_ORIGIN);
    target.search = incoming.search;

    const headers = new Headers();
    for (const key of ["accept", "content-type", "authorization", "x-request-id"]) {
      const value = req.headers[key];
      if (typeof value === "string") headers.set(key, value);
    }
    headers.set("x-vercel-protection-bypass", bypassSecret);

    let body;
    if (method !== "GET" && method !== "HEAD" && req.body !== undefined) {
      body = typeof req.body === "string" || Buffer.isBuffer(req.body)
        ? req.body
        : JSON.stringify(req.body);
    }

    const upstream = await fetch(target, { method, headers, body, redirect: "manual" });
    const responseText = await upstream.text();

    res.status(upstream.status);
    res.setHeader(
      "Content-Type",
      upstream.headers.get("content-type") || "application/json"
    );
    const cacheControl = upstream.headers.get("cache-control");
    if (cacheControl) res.setHeader("Cache-Control", cacheControl);
    const requestId = upstream.headers.get("x-request-id");
    if (requestId) res.setHeader("X-Request-ID", requestId);
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.send(responseText);
  } catch {
    res.status(502).json({ detail: "AERS API upstream is unavailable" });
  }
}
