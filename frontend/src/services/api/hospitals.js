import { request } from "./client.js";

export const hospitalApi = {
  getHospital: (id, signal) => request(`/api/v1/hospitals/${encodeURIComponent(id)}`, { signal }, "/admin/login"),
  // ── Blood Banks (uses hospitals endpoint) ──
  getBloodBanks: (params, signal) => {
    const query = new URLSearchParams(params || {}).toString();
    return request(`/api/v1/hospitals/blood-banks${query ? `?${query}` : ""}`, {
      method: "GET", signal,
    });
  },

  // ── Hospitals ──
  addHospital: (data) =>
    request("/api/v1/hospitals/", {
      method: "POST",
      body: data,
    }, "/admin/login"),

  getHospitals: (params, signal) => {
    const query = new URLSearchParams(params || {}).toString();
    return request(`/api/v1/hospitals/${query ? `?${query}` : ""}`, {
      method: "GET", signal,
    }, "/admin/login");
  },

  updateHospital: (hospitalId, data) =>
    request(`/api/v1/hospitals/${encodeURIComponent(hospitalId)}`, {
      method: "PATCH",
      body: data,
    }, "/admin/login"),

  deleteHospital: (hospitalId) =>
    request(`/api/v1/hospitals/${encodeURIComponent(hospitalId)}`, {
      method: "DELETE",
    }, "/admin/login"),

  getHospitalAutofill: (q, signal) =>
    request(`/api/v1/hospitals/autofill?q=${encodeURIComponent(q)}`, {
      method: "GET", signal,
    }),
};
