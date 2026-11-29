import { request } from "./client.js";

export const donorApi = {
  // ── Donors ──
  getDonors: (params, signal) => {
    const query = new URLSearchParams(params).toString();
    return request(`/api/v1/donors/${query ? `?${query}` : ""}`, {
      method: "GET", signal,
    }, "/admin/login");
  },

  getDonorById: (donorId, redirectOn401 = "/donor/login", signal) =>
    request(`/api/v1/donors/${encodeURIComponent(donorId)}`, { method: "GET", signal }, redirectOn401),

  modifyDonorDetails: (donorId, data) =>
    request(`/api/v1/donors/${encodeURIComponent(donorId)}`, {
      method: "PATCH",
      body: data,
    }),

  deactivateDonor: (donorId) =>
    request(`/api/v1/donors/${encodeURIComponent(donorId)}/deactivate`, {
      method: "POST",
    }, "/admin/login"),

  activateDonor: (donorId) =>
    request(`/api/v1/donors/${encodeURIComponent(donorId)}/activate`, {
      method: "POST",
    }, "/admin/login"),
};
