// Run with: npm test   (Node's built-in runner; no extra dependencies)
import { test } from "node:test";
import assert from "node:assert/strict";
import { setImmediate } from "node:timers";

import { ApiError, createHttpClient } from "./http.js";
import { errorText, RequestTimeoutError } from "./errors.js";
import { createSession } from "./session.js";

function memoryStore(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: (k) => data.delete(k),
  };
}

function response(status, body, { type = "application/json", statusText = "" } = {}) {
  const text = body === undefined ? "" : typeof body === "string" ? body : JSON.stringify(body);
  return {
    status,
    ok: status >= 200 && status < 300,
    statusText,
    headers: { get: (h) => (h.toLowerCase() === "content-type" ? type : null) },
    json: async () => JSON.parse(text),
    text: async () => text,
    blob: async () => ({ size: text.length, kind: "blob" }),
  };
}

// fetch fake: `script` maps "METHOD url" to a response (or a function / array of responses)
function setup({ stored = {}, script = {}, timeoutMs } = {}) {
  const session = createSession(memoryStore(stored));
  if (stored.lc_token) session.setToken(stored.lc_token);
  const calls = [];
  const redirects = [];
  const fetchImpl = async (url, init = {}) => {
    calls.push({ url, init });
    const key = `${init.method || "GET"} ${url.replace("http://api", "")}`;
    let next = script[key];
    if (Array.isArray(next)) next = next.shift();
    if (typeof next === "function") next = next(init);
    if (!next) throw new Error(`unscripted request: ${key}`);
    return next;
  };
  const client = createHttpClient({
    baseUrl: "http://api",
    session,
    fetchImpl,
    timeoutMs,
    redirect: (path) => redirects.push(path),
  });
  return { session, calls, redirects, client };
}

test("P2-36: a wrong password at login is returned to the caller, not treated as an expired session", async () => {
  const { client, session, redirects } = setup({
    script: { "POST /api/v1/auth/donor/login": response(401, { detail: "Invalid email or password" }) },
  });
  const res = await client.request("/api/v1/auth/donor/login", { method: "POST", body: { email: "a@b.c", password: "x" } });
  assert.deepEqual(res, { detail: "Invalid email or password" });
  assert.deepEqual(redirects, []);
  assert.equal(session.getToken(), null);
});

test("P2-36: an authenticated call that is rejected and cannot be refreshed clears the session and redirects", async () => {
  const { client, session, redirects } = setup({
    stored: { lc_token: "T" },
    script: { "GET /api/v1/admins/me/profile": response(401, { detail: "expired" }) },
  });
  const res = await client.request("/api/v1/admins/me/profile", {}, "/admin/login");
  assert.equal(res, undefined);
  assert.deepEqual(redirects, ["/admin/login"]);
  assert.equal(session.getToken(), null);
});

test("expired access token: refreshes once and replays the request with the new token", async () => {
  const { client, session, calls, redirects } = setup({
    stored: { lc_token: "OLD" },
    script: {
      "GET /api/v1/donors/": [response(401, { detail: "expired" }), response(200, { items: [1] })],
      "POST /api/v1/auth/refresh": response(200, { access_token: "NEW", user_type: "donor", user_id: "DON-1", username: "Donor" }),
    },
  });
  const res = await client.request("/api/v1/donors/", {}, "/admin/login");
  assert.deepEqual(res, { items: [1] });
  assert.deepEqual(redirects, []);
  assert.equal(session.getToken(), "NEW");
  const replay = calls.filter((c) => c.url.endsWith("/api/v1/donors/")).pop();
  assert.equal(replay.init.headers.Authorization, "Bearer NEW");
});

test("concurrent 401s share a single refresh call (the server rotates tokens)", async () => {
  const { client, calls } = setup({
    stored: { lc_token: "OLD" },
    script: {
      "GET /a": [response(401, {}), response(200, { ok: "a" })],
      "GET /b": [response(401, {}), response(200, { ok: "b" })],
      "POST /api/v1/auth/refresh": response(200, { access_token: "NEW", user_type: "donor", user_id: "DON-1", username: "Donor" }),
    },
  });
  const [a, b] = await Promise.all([client.request("/a"), client.request("/b")]);
  assert.deepEqual([a, b], [{ ok: "a" }, { ok: "b" }]);
  assert.equal(calls.filter((c) => c.url.endsWith("/auth/refresh")).length, 1);
});

test("failed refresh clears the session and redirects once", async () => {
  const { client, session, redirects } = setup({
    stored: { lc_token: "OLD" },
    script: {
      "GET /x": response(401, {}),
      "POST /api/v1/auth/refresh": response(401, { detail: "reuse" }),
    },
  });
  assert.equal(await client.request("/x", {}, "/admin/login"), undefined);
  assert.deepEqual(redirects, ["/admin/login"]);
  assert.equal(session.getToken(), null);
});

test("P2-31: 204 and empty bodies resolve to null instead of throwing", async () => {
  const { client } = setup({
    script: {
      "DELETE /gone": response(204),
      "GET /empty": response(200, undefined),
    },
  });
  assert.equal(await client.request("/gone", { method: "DELETE" }), null);
  assert.equal(await client.request("/empty"), null);
});

test("P2-31: non-JSON success and error bodies are handled", async () => {
  const { client } = setup({
    script: {
      "GET /text": response(200, "plain text", { type: "text/plain" }),
      "GET /bad-gateway": response(502, "<html>nginx</html>", { type: "text/html", statusText: "Bad Gateway" }),
    },
  });
  assert.equal(await client.request("/text"), "plain text");
  assert.deepEqual(await client.request("/bad-gateway"), { detail: "Bad Gateway" });
});

test("JSON error bodies still reach the caller untouched", async () => {
  const { client } = setup({ script: { "GET /nope": response(404, { detail: "Not found" }) } });
  assert.deepEqual(await client.request("/nope"), { detail: "Not found" });
});

test("an error response cannot be mistaken for a successful creation and retains its safe reference", async () => {
  const reference = "d0ac743aaed64bbba9f783e9ae870301";
  const { client } = setup({ script: {
    "POST /create": response(500, { id: "fake", detail: "private database exception", error_id: reference }),
    "POST /invite": response(502, { success: true, message: "Could not send invitation." }),
    "POST /conflict": response(409, { id: "fake", detail: "Already exists" }),
  } });
  const failed = await client.request("/create", { method: "POST" });
  assert.deepEqual(failed, { detail: "Internal server error", error_id: reference });
  assert.equal(errorText(failed, "Failed"), `Internal server error (Reference: ${reference})`);
  assert.deepEqual(await client.request("/invite", { method: "POST" }), { detail: "Could not send invitation." });
  assert.deepEqual(await client.request("/conflict", { method: "POST" }), { detail: "Already exists" });
});

test("a mutation that times out while reading its response is aborted and never replayed", async () => {
  const { client, calls } = setup({ timeoutMs: 20, script: {
    "POST /create": ({ signal }) => ({
      ...response(201, {}),
      json: () => new Promise((_, reject) => {
        signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
      }),
    }),
  } });
  await assert.rejects(client.request("/create", { method: "POST", body: { value: "valid" } }), RequestTimeoutError);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].init.signal.aborted, true);
});

test("a timed-out refresh does not replay a protected write or overwrite the active session", async () => {
  const { client, calls, session } = setup({ timeoutMs: 20, stored: { lc_token: "OLD" }, script: {
    "PATCH /profile": response(401, { detail: "Expired" }),
    "POST /api/v1/auth/refresh": ({ signal }) => new Promise((_, reject) => {
      signal.addEventListener("abort", () => reject(signal.reason), { once: true });
    }),
  } });
  await assert.rejects(client.request("/profile", { method: "PATCH" }), RequestTimeoutError);
  assert.equal(calls.length, 2);
  assert.equal(session.getToken(), "OLD");
});

test("an abandoned read's late 401 does not start or rotate the shared session", async () => {
  let complete;
  const responsePending = new Promise(resolve => { complete = resolve; });
  const { client, calls, redirects, session } = setup({ stored: { lc_token: "CURRENT" }, script: {
    "GET /old-record": responsePending,
  } });
  const controller = new AbortController();
  const request = client.request("/old-record", { signal: controller.signal });
  controller.abort();
  await assert.rejects(request, { name: "AbortError" });
  complete(response(401, { detail: "Expired" }));
  await new Promise(setImmediate);
  assert.deepEqual(calls.map(call => call.url), ["http://api/old-record"]);
  assert.equal(session.getToken(), "CURRENT");
  assert.deepEqual(redirects, []);
});

test("aborting a caller waiting for refresh leaves another caller's refresh and retry intact", async () => {
  const cancellation = new AbortController();
  let releaseRefresh;
  const { client, calls, session, redirects } = setup({
    stored: { lc_token: "OLD", lc_user_id: "DON-1", lc_user_type: "donor" },
    script: {
      "GET /abandoned": response(401, {}),
      "GET /continued": [response(401, {}), response(200, { ok: true })],
      "POST /api/v1/auth/refresh": () => new Promise(resolve => { releaseRefresh = resolve; }),
    },
  });
  const abandoned = client.request("/abandoned", { signal: cancellation.signal });
  const continued = client.request("/continued");
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(typeof releaseRefresh, "function");
  const expectedFailure = assert.rejects(abandoned, { name: "AbortError" });
  cancellation.abort();
  await expectedFailure;

  const refreshes = calls.filter(call => call.url.endsWith("/auth/refresh"));
  assert.equal(refreshes.length, 1);
  assert.equal(refreshes[0].init.signal.aborted, false);
  releaseRefresh(response(200, { access_token: "NEW", user_type: "donor", user_id: "DON-1" }));
  assert.deepEqual(await continued, { ok: true });
  assert.equal(calls.filter(call => call.url.endsWith("/abandoned")).length, 1);
  assert.equal(calls.at(-1).init.headers.Authorization, "Bearer NEW");
  assert.equal(session.getToken(), "NEW");
  assert.deepEqual(redirects, []);
});

test("P2-32: blob downloads return a Blob and send the bearer token", async () => {
  const { client, calls } = setup({
    stored: { lc_token: "T" },
    script: { "GET /api/v1/certificates/download/cert.png": response(200, "PNGDATA", { type: "image/png" }) },
  });
  const blob = await client.request("/api/v1/certificates/download/cert.png", { responseType: "blob" });
  assert.equal(blob.kind, "blob");
  assert.equal(calls[0].init.headers.Authorization, "Bearer T");
  assert.equal(calls[0].init.responseType, undefined, "responseType is not a fetch option");
});

test("P2-32: a failed blob download throws an ApiError with the server message", async () => {
  const { client } = setup({
    stored: { lc_token: "T" },
    script: { "GET /api/v1/certificates/download/x.png": response(404, { detail: "Certificate not found" }) },
  });
  await assert.rejects(
    () => client.request("/api/v1/certificates/download/x.png", { responseType: "blob" }),
    (err) => err instanceof ApiError && err.status === 404 && err.message === "Certificate not found",
  );
});

test("object bodies are sent as JSON", async () => {
  const { client, calls } = setup({ script: { "POST /p": response(200, {}) } });
  await client.request("/p", { method: "POST", body: { a: 1 } });
  assert.equal(calls[0].init.headers["Content-Type"], "application/json");
  assert.equal(calls[0].init.body, '{"a":1}');
});

test("logout revokes the refresh token on the server and clears the session", async () => {
  const { client, session, calls } = setup({
    stored: { lc_token: "T", lc_user_type: "admin" },
    script: { "POST /api/v1/auth/logout": response(200, { message: "Logged out" }) },
  });
  await client.logout();
  assert.equal(calls[0].init.body, undefined);
  assert.equal(calls[0].init.headers["Content-Type"], "application/json");
  assert.equal(session.getToken(), null);
  assert.equal(session.getUserType(), null);
});

test("logout still clears the session when the server is unreachable", async () => {
  const session = createSession(memoryStore());
  session.setToken("T");
  const client = createHttpClient({
    baseUrl: "http://api",
    session,
    fetchImpl: async () => {
      throw new Error("offline");
    },
  });
  await assert.rejects(() => client.logout());
  assert.equal(session.getToken(), null);
});

test("session survives a storage that throws", () => {
  const broken = {
    getItem: () => {
      throw new Error("blocked");
    },
    setItem: () => {
      throw new Error("blocked");
    },
    removeItem: () => {
      throw new Error("blocked");
    },
  };
  const session = createSession(broken);
  session.setToken("T");
  assert.equal(session.getToken(), "T");
  session.clear();
  assert.equal(session.getToken(), null);
});

test("a delayed old-token 401 reuses the refreshed token without rotating again", async () => {
  let release;
  const delayed = new Promise((resolve) => { release = resolve; });
  const { client, calls } = setup({
    stored: { lc_token: "OLD", lc_user_type: "donor", lc_user_id: "DON-1" },
    script: {
      "GET /slow": [() => delayed, response(200, { ok: true })],
      "GET /fast": [response(401, {}), response(200, {})],
      "POST /api/v1/auth/refresh": response(200, { access_token: "NEW", user_type: "donor", user_id: "DON-1" }),
    },
  });
  const slow = client.request("/slow");
  await client.request("/fast");
  release(response(401, {}));
  assert.deepEqual(await slow, { ok: true });
  assert.equal(calls.filter((c) => c.url.endsWith("/auth/refresh")).length, 1);
});

test("logout reports server failure while still clearing local credentials", async () => {
  const { client, session } = setup({
    stored: { lc_token: "OLD" },
    script: { "POST /api/v1/auth/logout": response(503, { detail: "Service temporarily unavailable" }) },
  });
  await assert.rejects(() => client.logout(), (err) => err instanceof ApiError && err.status === 503);
  assert.equal(session.getToken(), null);
});

test("logout waits for refresh rotation and never restores local credentials", async () => {
  let release;
  const delayed = new Promise((resolve) => { release = resolve; });
  const { client, session, calls } = setup({
    stored: { lc_token: "OLD" },
    script: {
      "POST /api/v1/auth/refresh": () => delayed,
      "POST /api/v1/auth/logout": response(200, { message: "Logged out" }),
    },
  });
  const refresh = client.restoreSession();
  const logout = client.logout();
  assert.equal(calls.filter((c) => c.url.endsWith("/logout")).length, 0);
  release(response(200, { access_token: "NEW", user_type: "donor" }));
  await Promise.all([refresh, logout]);
  assert.equal(session.getToken(), null);
});

test("a refresh response cannot overwrite a newer login", async () => {
  let release;
  const { client, session } = setup({
    stored: { lc_token: "OLD" },
    script: { "POST /api/v1/auth/refresh": () => new Promise((resolve) => { release = resolve; }) },
  });
  const refresh = client.restoreSession();
  session.saveLogin({ access_token: "LOGIN", user_id: "DON-2" }, "donor");
  release(response(200, { access_token: "STALE", user_type: "donor", user_id: "DON-1" }));
  assert.equal(await refresh, false);
  assert.equal(session.getToken(), "LOGIN");
  assert.equal(session.getUserId(), "DON-2");
});

test("an old account's unauthorized request is not replayed as another account", async () => {
  let release;
  const { client, session, calls, redirects } = setup({
    stored: { lc_token: "OLD", lc_user_id: "DON-1", lc_user_type: "donor" },
    script: { "POST /private": () => new Promise((resolve) => { release = resolve; }) },
  });
  const request = client.request("/private", { method: "POST", body: { value: "first account" } });
  session.saveLogin({ access_token: "LOGIN", user_id: "DON-2" }, "donor");
  release(response(401, {}));
  assert.equal(await request, undefined);
  assert.equal(calls.length, 1);
  assert.deepEqual(redirects, []);
  assert.equal(session.getToken(), "LOGIN");
});

test("a login during a pending refresh is preserved when that refresh fails", async () => {
  let release;
  const { client, session, redirects } = setup({
    stored: { lc_token: "OLD", lc_user_id: "DON-1", lc_user_type: "donor" },
    script: {
      "GET /private": response(401, {}),
      "POST /api/v1/auth/refresh": () => new Promise((resolve) => { release = resolve; }),
    },
  });
  const request = client.request("/private");
  // Wait for the original unauthorized response to start its refresh.
  await new Promise((resolve) => setImmediate(resolve));
  session.saveLogin({ access_token: "LOGIN", user_id: "DON-2" }, "donor");
  release(response(401, {}));
  assert.equal(await request, undefined);
  assert.equal(session.getToken(), "LOGIN");
  assert.deepEqual(redirects, []);
});

test("lost logout acknowledgement blocks restoration in a fresh tab until retry", async () => {
  const shared = memoryStore();
  const client = fetchImpl => createHttpClient({
    baseUrl: "", session: createSession(memoryStore(), shared), fetchImpl,
  });
  await assert.rejects(client(async () => { throw new TypeError("offline"); }).logout());
  const calls = [];
  const reopened = client(async url => {
    calls.push(url);
    return response(200, { message: "Logged out" });
  });
  assert.equal(await reopened.restoreSession(), false);
  assert.deepEqual(calls, []);
  await reopened.logout();
  assert.deepEqual(calls, ["/api/v1/auth/logout"]);
  assert.equal(shared.getItem("lc_logout_pending"), null);
});
