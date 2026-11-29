import { request } from "./client.js";

export const adminApi = {
  getAdmins: (params, signal) => request(`/api/v1/admins/?${new URLSearchParams(params)}`, { method: "GET", signal }, "/admin/login"),
  activateAdmin: (id) => request(`/api/v1/admins/${encodeURIComponent(id)}/activate`, { method: "PATCH" }, "/admin/login"),
  deactivateAdmin: (id) => request(`/api/v1/admins/${encodeURIComponent(id)}/deactivate`, { method: "PATCH" }, "/admin/login"),
  getDonorGroupStats: (signal) => request("/api/v1/analytics/donors/by-blood-group", { signal }, "/admin/login"),
  getMonthlyRequestStats: (signal) => request("/api/v1/analytics/requests/monthly", { signal }, "/admin/login"),
  // ── Admin Profile ──
  updateAdminDetails: (adminId, data) =>
    request(`/api/v1/admins/${encodeURIComponent(adminId)}`, {
      method: "PUT",
      body: data,
    }, "/admin/login"),

  getAdminProfile: (signal) =>
    request("/api/v1/admins/me/profile", {
      method: "GET", signal,
    }, "/admin/login"),

  // ── Admin Dashboard / Analytics ──
  getAdminDashboardData: (signal) =>
    request("/api/v1/analytics/dashboard", {
      method: "GET", signal,
    }, "/admin/login"),

  getAdminAnalytics: (signal) =>
    request("/api/v1/analytics/dashboard", {
      method: "GET", signal,
    }, "/admin/login"),
};
