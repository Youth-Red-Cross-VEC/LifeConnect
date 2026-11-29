import { request } from "./client.js";

export const queryApi = {
  // ── Queries ──
  submitQuery: (data) =>
    request("/api/v1/queries/", {
      method: "POST",
      body: data,
    }),

  getMyQueries: (signal) => request("/api/v1/queries/my-queries", { signal }),

  getQueries: (params, signal) => {
    const query = new URLSearchParams(params || {}).toString();
    return request(`/api/v1/queries/${query ? `?${query}` : ""}`, {
      method: "GET", signal,
    }, "/admin/login");
  },

  replyToQuery: (queryId, data) =>
    request(`/api/v1/queries/${encodeURIComponent(queryId)}/reply`, {
      method: "POST",
      body: data,
    }, "/admin/login"),

  deleteQuery: (queryId) =>
    request(`/api/v1/queries/${encodeURIComponent(queryId)}`, {
      method: "DELETE",
    }, "/admin/login"),
};
