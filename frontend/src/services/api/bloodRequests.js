import { request } from "./client.js";

export const bloodRequestApi = {
  // ── Blood Requests ──
  generateBloodRequest: (data) =>
    request("/api/v1/blood-requests/", {
      method: "POST",
      body: data,
    }),

  getBloodRequests: (status) =>
    request(`/api/v1/blood-requests/${encodeURIComponent(status)}`, {
      method: "GET",
    }, "/admin/login"),

  getBloodRequest: (requestId, signal) =>
    request(`/api/v1/blood-requests/${encodeURIComponent(requestId)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  getPendingRequests: (params = {}, signal) =>
    request(`/api/v1/blood-requests/pending?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  getOngoingRequests: (params = {}, signal) =>
    request(`/api/v1/blood-requests/ongoing?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  getClosedRequests: (params = {}, signal) =>
    request(`/api/v1/blood-requests/closed?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  getExpiredRequests: (params = {}, signal) =>
    request(`/api/v1/blood-requests/expired?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  getDeclinedRequests: (params = {}, signal) =>
    request(`/api/v1/blood-requests/declined?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  approveRequest: (requestId) =>
    request(`/api/v1/blood-requests/${encodeURIComponent(requestId)}/approve`, {
      method: "POST",
    }, "/admin/login"),

  declineRequest: (requestId, reason) =>
    request(`/api/v1/blood-requests/${encodeURIComponent(requestId)}/decline${reason ? `?reason=${encodeURIComponent(reason)}` : ""}`, {
      method: "POST",
    }, "/admin/login"),

  closeRequest: (requestId, data) =>
    request(`/api/v1/blood-requests/${encodeURIComponent(requestId)}/close`, {
      method: "POST",
      body: data,
    }, "/admin/login"),

  getRequestStats: () =>
    request("/api/v1/blood-requests/stats/summary", {
      method: "GET",
    }, "/admin/login"),
};
