const PROXY_HEADER = "X-ADPULSE-Proxy-Secret";

function resolveApiOrigin(rawOrigin) {
  if (!rawOrigin) {
    throw new Error("ADPULSE_API_ORIGIN is not configured");
  }
  const origin = new URL(rawOrigin);
  if (
    origin.protocol !== "https:" ||
    origin.username ||
    origin.password ||
    origin.pathname !== "/" ||
    origin.search ||
    origin.hash
  ) {
    throw new Error("ADPULSE_API_ORIGIN must be a clean HTTPS origin");
  }
  return origin;
}

export function buildUpstreamRequest(request, env) {
  const origin = resolveApiOrigin(env.ADPULSE_API_ORIGIN);
  const secret = env.ADPULSE_PROXY_SECRET;
  if (!secret || secret.length < 32) {
    throw new Error("ADPULSE_PROXY_SECRET is missing or too short");
  }

  const incoming = new URL(request.url);
  const target = new URL(incoming.pathname + incoming.search, origin);
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.set(PROXY_HEADER, secret);

  const init = {
    method: request.method,
    headers,
    redirect: "manual",
  };
  if (request.method !== "GET" && request.method !== "HEAD") {
    // Forward the streaming request body (including large multipart uploads)
    // without parsing or buffering it in the Pages Function.
    init.body = request.body;
    init.duplex = "half";
  }
  return new Request(target, init);
}

export async function proxyToApi(context) {
  let upstream;
  try {
    upstream = buildUpstreamRequest(context.request, context.env);
  } catch (error) {
    return Response.json(
      { detail: "The ADPULSE API proxy is not configured correctly." },
      { status: 503 },
    );
  }

  try {
    // Do not rewrite Set-Cookie, Content-Range, streaming bodies or CSRF
    // response headers. They must reach the browser unchanged.
    return await fetch(upstream);
  } catch (error) {
    return Response.json(
      { detail: "The ADPULSE API origin is unavailable." },
      { status: 502 },
    );
  }
}
