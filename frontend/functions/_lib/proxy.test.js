import assert from "node:assert/strict";
import { test, mock } from "node:test";

import { buildUpstreamRequest, proxyToApi } from "./proxy.js";

const env = {
  ADPULSE_API_ORIGIN: "https://api-origin.example.com",
  ADPULSE_PROXY_SECRET: "unit-test-proxy-value-that-is-long-enough",
};

test("proxy preserves path, query, cookies, content type and request body", async () => {
  const body = JSON.stringify({ email: "person@example.com" });
  const request = new Request(
    "https://adpulse.pages.dev/api/v1/auth/login?source=browser",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Cookie: "adpulse_session=opaque-session",
        Origin: "https://adpulse.pages.dev",
      },
      body,
    },
  );

  const upstream = buildUpstreamRequest(request, env);
  assert.equal(
    upstream.url,
    "https://api-origin.example.com/api/v1/auth/login?source=browser",
  );
  assert.equal(upstream.headers.get("X-ADPULSE-Proxy-Secret"), env.ADPULSE_PROXY_SECRET);
  assert.equal(upstream.headers.get("Cookie"), "adpulse_session=opaque-session");
  assert.equal(upstream.headers.get("Origin"), "https://adpulse.pages.dev");
  assert.equal(await upstream.text(), body);
});

test("proxy rejects non-HTTPS origins and missing shared credentials", () => {
  const request = new Request("https://adpulse.pages.dev/api/v1/auth/me");
  assert.throws(
    () => buildUpstreamRequest(request, {
      ...env,
      ADPULSE_API_ORIGIN: "http://api-origin.example.com",
    }),
    /HTTPS origin/,
  );
  assert.throws(
    () => buildUpstreamRequest(request, {
      ...env,
      ADPULSE_PROXY_SECRET: "",
    }),
    /missing or too short/,
  );
});

test("proxy preserves upstream status, byte-range and session response headers", async () => {
  const originalFetch = globalThis.fetch;
  let capturedRequest;
  mock.method(globalThis, "fetch", async (request) => {
    capturedRequest = request;
    return new Response("01234", {
      status: 206,
      headers: {
        "Content-Range": "bytes 0-4/10",
        "Accept-Ranges": "bytes",
        "Set-Cookie": "adpulse_session=new-session; HttpOnly; Secure; SameSite=Lax",
      },
    });
  });

  try {
    const response = await proxyToApi({
      request: new Request("https://adpulse.pages.dev/api/v1/ads/1/media/file", {
        headers: { Range: "bytes=0-4", Cookie: "adpulse_session=old-session" },
      }),
      env,
    });
    assert.equal(capturedRequest.headers.get("Range"), "bytes=0-4");
    assert.equal(response.status, 206);
    assert.equal(response.headers.get("Content-Range"), "bytes 0-4/10");
    assert.equal(response.headers.get("Set-Cookie"), "adpulse_session=new-session; HttpOnly; Secure; SameSite=Lax");
    assert.equal(await response.text(), "01234");
  } finally {
    mock.restore();
    globalThis.fetch = originalFetch;
  }
});
