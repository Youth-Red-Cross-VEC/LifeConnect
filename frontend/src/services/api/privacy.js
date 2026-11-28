import { request } from "./client.js";

const path = "/api/v1/privacy/erasure-requests";

export const privacyApi = {
  myErasure: (signal) => request(`${path}/mine`, { signal }),
  submitErasure: (currentPassword) => request(path, {
    method: "POST", body: { current_password: currentPassword },
  }),
  pendingErasures: (signal) => request(path, { signal }, "/admin/login"),
  reviewErasure: (id, decision) => request(`${path}/${encodeURIComponent(id)}`, {
    method: "PATCH", body: { decision },
  }, "/admin/login"),
};
