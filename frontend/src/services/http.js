import { errorText, RequestTimeoutError } from "./errors.js";

// Shared HTTP client: auth header, JSON bodies, safe response parsing, one-shot token
// refresh and a single, central 401 policy. Everything is injectable so it can be tested.

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// Turn any response into something callers can use. Never assumes JSON:
//  - 204/205 or an empty body           -> null
//  - JSON                                -> the parsed value
//  - anything else (HTML error pages...) -> the text; failures become { detail }
async function parseBody(response) {
  if (response.status === 204 || response.status === 205) return null;
  const type = response.headers?.get?.("content-type") || "";
  let body = null;
  try {
    if (type.includes("json")) {
      body = await response.json();
    } else {
      const text = await response.text();
      body = text === "" ? null : text;
    }
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
  }
  if (!response.ok) {
    if (response.status === 500) {
      const reference = body?.error_id;
      return {
        detail: "Internal server error",
        ...(typeof reference === "string" && /^[a-f0-9]{32}$/i.test(reference) ? { error_id: reference } : {}),
      };
    }
    if (body?.detail || body?.error) {
      const { detail, error, error_id, error_code } = body;
      return {
        ...(detail !== undefined && { detail }), ...(error !== undefined && { error }),
        ...(error_id !== undefined && { error_id }), ...(error_code !== undefined && { error_code }),
      };
    }
    return { detail: typeof body?.message === "string" && body.message
      ? body.message : response.statusText || `Request failed (${response.status})` };
  }
  return body;
}

export function createHttpClient({
  baseUrl,
  session,
  fetchImpl = (...args) => fetch(...args),
  timeoutMs = 30_000,
  redirect = (path) => {
    window.location.href = `${path}?reason=session-expired`;
  },
}) {
  let refreshInFlight = null;
  let logoutInFlight = null;

  async function withinDeadline(callerSignal, run) {
    const deadline = new AbortController();
    const signal = callerSignal ? AbortSignal.any([callerSignal, deadline.signal]) : deadline.signal;
    signal.throwIfAborted();
    let onAbort;
    const aborted = new Promise((_, reject) => {
      onAbort = () => reject(signal.reason);
      signal.addEventListener("abort", onAbort, { once: true });
    });
    const timer = setTimeout(() => deadline.abort(new RequestTimeoutError()), timeoutMs);
    try {
      // A caller can stop waiting for a shared refresh without cancelling it for other requests.
      const result = await Promise.race([run(signal), aborted]);
      signal.throwIfAborted();
      return result;
    } catch (error) {
      signal.throwIfAborted();
      throw error;
    } finally {
      signal.removeEventListener("abort", onAbort);
      clearTimeout(timer);
    }
  }

  // The browser sends the HttpOnly refresh cookie; JavaScript never sees its value.
  function refreshSession() {
    if (logoutInFlight || session.logoutPending()) return Promise.resolve(false);
    if (!refreshInFlight) {
      const originalToken = session.getToken();
      const originalId = session.getUserId();
      const originalType = session.getUserType();
      refreshInFlight = withinDeadline(undefined, async (signal) => {
        const res = await fetchImpl(`${baseUrl}/api/v1/auth/refresh`, {
          method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, signal,
        });
        if (!res.ok) return false;
        const data = await res.json();
        signal.throwIfAborted();
        if (logoutInFlight || session.logoutPending() || session.getToken() !== originalToken || !data?.access_token
          || !["donor", "admin"].includes(data.user_type)) return false;
        if (originalToken && ((originalId && originalId !== data.user_id)
          || (originalType && originalType !== data.user_type))) return false;
        session.saveLogin(data, data.user_type);
        return true;
      })
        .catch(() => false)
        .finally(() => {
          refreshInFlight = null;
        });
    }
    return refreshInFlight;
  }

  // options.responseType: "blob" returns a Blob for downloads (throws ApiError on failure).
  async function request(endpoint, options = {}, redirectOn401 = "/donor/login") {
    return withinDeadline(options.signal, signal => requestOnce(endpoint, { ...options, signal }, redirectOn401));
  }

  async function requestOnce(endpoint, options, redirectOn401) {
    const { responseType, _retried, ...fetchOptions } = options;
    const isLogin = /\/auth\/(donor|admin)\/login(?:\?|$)/.test(endpoint);
    if (isLogin && session.logoutPending()) await logout();
    fetchOptions.signal.throwIfAborted();
    const token = session.getToken();
    const accountId = session.getUserId();
    const accountType = session.getUserType();
    const sameAccount = () => (!accountId || accountId === session.getUserId())
      && (!accountType || accountType === session.getUserType());

    const headers = {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(fetchOptions.headers || {}),
    };

    let body = fetchOptions.body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
      // FastAPI expects JSON bodies, never URL-encoded form data
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    const response = await fetchImpl(`${baseUrl}${endpoint}`, {
      ...fetchOptions,
      credentials: "include",
      headers,
      body,
    });
    fetchOptions.signal.throwIfAborted();

    // An authenticated call was rejected: the access token expired. Refresh once and replay.
    // A 401 with NO token is just an answer (e.g. a wrong password at login), not an expired
    // session, so it must not clear anything or redirect.
    if (response.status === 401 && token && !isLogin) {
      if (logoutInFlight || !session.getToken()) return undefined;
      if (!sameAccount()) return undefined;
      // Another request may already have completed rotation while this response was in flight.
      if (!_retried) {
        const refreshed = session.getToken() !== token || (await refreshSession());
        fetchOptions.signal.throwIfAborted();
        if (logoutInFlight || !session.getToken() || !sameAccount()) return undefined;
        if (refreshed) return requestOnce(endpoint, { ...options, _retried: true }, redirectOn401);
      }
      if (session.getToken()) {
        session.clear();
        redirect(redirectOn401);
      }
      return undefined;
    }

    if (responseType === "blob") {
      if (!response.ok) {
        const err = await parseBody(response);
        throw new ApiError(errorText(err, `Request failed (${response.status})`), response.status);
      }
      return response.blob();
    }

    return parseBody(response);
  }

  // Revoke the HttpOnly refresh cookie on the server, then clear in-memory state.
  function logout() {
    if (logoutInFlight) return logoutInFlight;
    session.clear();
    // Let any outstanding rotation set its cookie before revoking that chain.
    logoutInFlight = (async () => {
      session.markLogoutPending();
      await refreshInFlight;
      await withinDeadline(undefined, async signal => {
        const reply = await fetchImpl(`${baseUrl}/api/v1/auth/logout`, {
          method: "POST", credentials: "include",
          headers: { "Content-Type": "application/json" },
          signal, redirect: "error",
        });
        if (reply.ok && (await reply.json())?.message === "Logged out") return reply;
        throw new ApiError("Unable to confirm server sign-out. Please retry.", reply.status);
      });
      session.confirmLogout();
    })().finally(() => {
      session.clear();
      logoutInFlight = null;
    });
    return logoutInFlight;
  }

  return { request, logout, restoreSession: refreshSession };
}
