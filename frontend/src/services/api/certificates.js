import { request } from "./client.js";
import { ApiError } from "../http.js";

export const certificateApi = {
  // ── Certificates ──
  generateCertificate: (data) =>
    request("/api/v1/certificates/generate", {
      method: "POST",
      body: data,
    }, "/admin/login"),

  listCertificates: (params = {}, signal) =>
    request(`/api/v1/certificates/?${new URLSearchParams(params)}`, {
      method: "GET", signal,
    }, "/admin/login"),

  deleteCertificate: (filename) => request(`/api/v1/certificates/${encodeURIComponent(filename)}`, { method: "DELETE" }, "/admin/login"),

  queueCertificateEmail: (filename, donorId) => request(`/api/v1/certificates/send-email?${new URLSearchParams({ filename, donor_id: donorId })}`, {
    method: "POST",
  }, "/admin/login"),

  // Binary download (needs the bearer token, so it cannot be a plain <a href>).
  // Resolves to a Blob; hand it to saveBlob() from ../download to prompt a save.
  downloadCertificate: async (filename, signal) => {
    const file = await request(`/api/v1/certificates/download/${encodeURIComponent(filename)}`, {
      method: "GET",
      responseType: "blob",
      signal,
    }, "/admin/login");
    if (!file) return file; // A rejected session is handled by the shared client.
    const mime = file.type.split(";")[0];
    const expected = filename.endsWith(".png") ? "image/png" : filename.endsWith(".txt") ? "text/plain" : null;
    if (!file.size || mime !== expected) throw new ApiError("The server did not return a valid certificate file.");
    return file;
  },
};
