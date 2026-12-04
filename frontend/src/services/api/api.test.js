import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

import { api, logout, restoreSession } from "./index.js";

const dir = path.dirname(fileURLToPath(import.meta.url));
const SKIP = new Set(["client.js", "index.js"]);

test("P2-33: domain modules do not define the same call twice (the merge would hide one)", async () => {
  const seen = new Map();
  for (const file of readdirSync(dir).filter((f) => f.endsWith(".js") && !f.endsWith(".test.js") && !SKIP.has(f))) {
    const mod = await import(`./${file}`);
    for (const [exportName, group] of Object.entries(mod)) {
      for (const key of Object.keys(group)) {
        assert.ok(!seen.has(key), `${key} is in both ${seen.get(key)} and ${file}:${exportName}`);
        seen.set(key, `${file}:${exportName}`);
      }
    }
  }
  assert.deepEqual(Object.keys(api).sort(), [...seen.keys()].sort());
});

test("api exposes the calls the pages rely on", () => {
  for (const name of [
    "donorLogin", "adminLogin", "getDonors", "approveRequest", "closeRequest", "getHospitals",
    "updateHospital", "deleteHospital", "generateCertificate", "downloadCertificate", "getQueries",
  ]) {
    assert.equal(typeof api[name], "function", name);
  }
});

test("frontend API requests match the backend contract snapshot", async (t) => {
  const { operations, schemas } = JSON.parse(readFileSync(
    new URL("../../../../tests/contract/openapi_snapshot.json", import.meta.url), "utf8",
  ));
  const email = "donor@example.com";
  const password = "SyntheticPassword123";
  const otp = "123456";
  const id = "contract#id%?";
  const queryId = 23;
  const filename = "Contract certificate.png";
  const date = "2026-01-15";
  const page = { page: 2, page_size: 25 };
  const offset = { limit: 25, offset: 25 };
  const login = { email, password };
  const reset = { email, otp, new_password: password };
  const hospital = { hospital_name: "Test Hospital", hospital_address: "1 Test Street", city: "Chennai", state: "Tamil Nadu", pincode: "600001" };
  const args = {
    activateAdmin: [id], deactivateAdmin: [id], getAdminAnalytics: [], getAdminDashboardData: [],
    getAdminProfile: [], getAdmins: [{ ...page, active_only: true }], getDonorGroupStats: [],
    getMonthlyRequestStats: [], updateAdminDetails: [id, { role: "admin" }],
    adminLogin: [login], adminSignup: [{ ...login, invite_otp: otp, date_of_birth: date,
      mobile_number: "9876543210", username: "Test Admin", vec_registration_number: "123456" }],
    adminInvite: [{ email }], adminForgotPassword: [{ email }], adminNewPassword: [reset],
    donorLogin: [login], donorRegistrationCode: [email], donorRegister: [{ ...login, name: "Test Donor",
      blood_group: "O+", enrollment_code: otp, personal_details: {}, address_details: {}, disease_details: {} }],
    donorForgotPassword: [{ email }], donorNewPassword: [reset],
    getDonors: [{ ...page, blood_group: "O+", search: "Test" }], getDonorById: [id],
    modifyDonorDetails: [id, { is_available: false }], activateDonor: [id], deactivateDonor: [id],
    generateBloodRequest: [{ patient_name: "Test Patient", patient_age: 25, hospital_id: id,
      blood_group: "O+", due_date: date, units_required: 1, contact_number: "9876543210" }],
    getBloodRequests: ["pending"], getBloodRequest: [id], getPendingRequests: [page],
    getOngoingRequests: [page], getClosedRequests: [offset], getExpiredRequests: [offset],
    getDeclinedRequests: [offset], approveRequest: [id], declineRequest: [id, "Test reason"],
    closeRequest: [id, { donation_date: date, units_donated: 1, donor_ids: [id] }], getRequestStats: [],
    getBloodBanks: [{ ...page, city: "Chennai" }], getHospitals: [{ ...page, search: "Test" }],
    getHospital: [id], getHospitalAutofill: ["Test"], addHospital: [hospital],
    updateHospital: [id, hospital], deleteHospital: [id],
    submitQuery: [{ user_email: email, user_name: "Test Donor", user_query: "Test question" }],
    getMyQueries: [], getQueries: [{ ...page, status: "pending" }],
    replyToQuery: [queryId, { admin_response: "Test answer" }], deleteQuery: [queryId],
    myErasure: [], submitErasure: [password], pendingErasures: [], reviewErasure: [id, "approve"],
    generateCertificate: [{ donor_id: id, donation_date: date, send_email: false }],
    listCertificates: [offset], deleteCertificate: [filename],
    queueCertificateEmail: [filename, id], downloadCertificate: [filename],
  };
  assert.deepEqual(Object.keys(args).sort(), Object.keys(api).sort());

  const expected = {
    activateAdmin: "PATCH /admins/{admin_id}/activate", deactivateAdmin: "PATCH /admins/{admin_id}/deactivate",
    getAdminAnalytics: "GET /analytics/dashboard", getAdminDashboardData: "GET /analytics/dashboard",
    getAdminProfile: "GET /admins/me/profile", getAdmins: "GET /admins/",
    getDonorGroupStats: "GET /analytics/donors/by-blood-group", getMonthlyRequestStats: "GET /analytics/requests/monthly",
    updateAdminDetails: "PUT /admins/{admin_id}",
    adminLogin: "POST /auth/admin/login", adminSignup: "POST /admins/register", adminInvite: "POST /admins/invite",
    adminForgotPassword: "POST /auth/admin/password-reset/request", adminNewPassword: "POST /auth/admin/password-reset/confirm",
    donorLogin: "POST /auth/donor/login", donorRegistrationCode: "POST /donors/register/code", donorRegister: "POST /donors/register",
    donorForgotPassword: "POST /auth/donor/password-reset/request", donorNewPassword: "POST /auth/donor/password-reset/confirm",
    getDonors: "GET /donors/", getDonorById: "GET /donors/{donor_id}", modifyDonorDetails: "PATCH /donors/{donor_id}",
    activateDonor: "POST /donors/{donor_id}/activate", deactivateDonor: "POST /donors/{donor_id}/deactivate",
    generateBloodRequest: "POST /blood-requests/", getBloodRequests: "GET /blood-requests/pending",
    getBloodRequest: "GET /blood-requests/{request_id}", getPendingRequests: "GET /blood-requests/pending",
    getOngoingRequests: "GET /blood-requests/ongoing", getClosedRequests: "GET /blood-requests/closed",
    getExpiredRequests: "GET /blood-requests/expired", getDeclinedRequests: "GET /blood-requests/declined",
    approveRequest: "POST /blood-requests/{request_id}/approve", declineRequest: "POST /blood-requests/{request_id}/decline",
    closeRequest: "POST /blood-requests/{request_id}/close", getRequestStats: "GET /blood-requests/stats/summary",
    getBloodBanks: "GET /hospitals/blood-banks", getHospitals: "GET /hospitals/",
    getHospital: "GET /hospitals/{hospital_id}", getHospitalAutofill: "GET /hospitals/autofill",
    addHospital: "POST /hospitals/", updateHospital: "PATCH /hospitals/{hospital_id}", deleteHospital: "DELETE /hospitals/{hospital_id}",
    submitQuery: "POST /queries/", getMyQueries: "GET /queries/my-queries", getQueries: "GET /queries/",
    replyToQuery: "POST /queries/{query_id}/reply", deleteQuery: "DELETE /queries/{query_id}",
    myErasure: "GET /privacy/erasure-requests/mine", submitErasure: "POST /privacy/erasure-requests",
    pendingErasures: "GET /privacy/erasure-requests", reviewErasure: "PATCH /privacy/erasure-requests/{request_id}",
    generateCertificate: "POST /certificates/generate", listCertificates: "GET /certificates/",
    deleteCertificate: "DELETE /certificates/{filename}", queueCertificateEmail: "POST /certificates/send-email",
    downloadCertificate: "GET /certificates/download/{filename}", restoreSession: "POST /auth/refresh", logout: "POST /auth/logout",
  };
  assert.deepEqual(Object.keys(expected).sort(), [...Object.keys(api), "restoreSession", "logout"].sort());

  const expectedQuery = {
    getAdmins: { ...page, active_only: true }, getDonors: { ...page, blood_group: "O+", search: "Test" },
    getPendingRequests: page, getOngoingRequests: page, getClosedRequests: offset, getExpiredRequests: offset,
    getDeclinedRequests: offset, declineRequest: { reason: "Test reason" },
    getBloodBanks: { ...page, city: "Chennai" }, getHospitals: { ...page, search: "Test" },
    getHospitalAutofill: { q: "Test" }, getQueries: { ...page, status: "pending" },
    listCertificates: offset, queueCertificateEmail: { filename, donor_id: id },
  };
  const transformedBodies = {
    donorRegistrationCode: { email }, submitErasure: { current_password: password }, reviewErasure: { decision: "approve" },
  };

  const fetch = t.mock.method(globalThis, "fetch", async (url) => new URL(url).pathname.includes("/download/")
    ? new Response("sample image bytes", { headers: { "Content-Type": "image/png" } })
    : Response.json(new URL(url).pathname.endsWith("/logout") ? { message: "Logged out" } : {}));

  function checkRequest(name) {
    const { arguments: [url, options] } = fetch.mock.calls.at(-1);
    const { pathname, searchParams } = new URL(url);
    const [method, route] = expected[name].split(" ");
    const key = `${method} /api/v1${route}`;
    assert.ok(operations[key], `${name}: ${key} is missing from the backend contract`);
    const pathValues = { filename, query_id: queryId };
    const encoded = route.replace(/\{([^}]+)\}/g, (_, param) => encodeURIComponent(pathValues[param] ?? id));
    assert.equal(pathname, `/api/v1${encoded}`, name);
    assert.equal(options.method || "GET", method, name);
    assert.equal(options.credentials, "include", name);
    const query = new URLSearchParams(expectedQuery[name]);
    assert.deepEqual([...searchParams].sort(), [...query].sort(), `${name}: query values`);

    const params = operations[key].params.filter(param => param.startsWith("query:")).map(param => param.split(":"));
    for (const param of searchParams.keys()) {
      assert.ok(params.some(([, field]) => field === param), `${name}: unknown query parameter ${param}`);
    }
    for (const [, field, required] of params) {
      if (required === "required") assert.ok(searchParams.has(field), `${name}: missing query parameter ${field}`);
    }

    const body = operations[key].body;
    if (!body) {
      assert.equal(options.body, undefined, name);
      return;
    }
    assert.equal(options.headers["Content-Type"], "application/json", name);
    const fields = JSON.parse(options.body);
    assert.deepEqual(fields, transformedBodies[name] ?? args[name].at(-1), `${name}: request body values`);
    for (const [field, type] of Object.entries(schemas[body])) {
      if (!type.endsWith("?")) assert.ok(Object.hasOwn(fields, field), `${name}: missing body field ${field}`);
    }
    for (const field of Object.keys(fields)) {
      assert.ok(Object.hasOwn(schemas[body], field), `${name}: unknown body field ${field}`);
    }
  }

  for (const [name, values] of Object.entries(args)) {
    await api[name](...values);
    checkRequest(name);
  }
  await restoreSession();
  checkRequest("restoreSession");
  await logout();
  checkRequest("logout");
  assert.equal(fetch.mock.calls.length, Object.keys(api).length + 2);
});

test("request lists use the pagination contract for each endpoint", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json([]));
  await api.getPendingRequests({ page: 2, page_size: 25 });
  await api.getOngoingRequests({ page: 3, page_size: 25 });
  await api.getExpiredRequests({ offset: 25, limit: 25 });
  await api.getClosedRequests({ offset: 50, limit: 25 });
  await api.getDeclinedRequests({ offset: 75, limit: 25 });
  assert.deepEqual(fetch.mock.calls.map(({ arguments: [url] }) => new URL(url).pathname + new URL(url).search), [
    "/api/v1/blood-requests/pending?page=2&page_size=25", "/api/v1/blood-requests/ongoing?page=3&page_size=25",
    "/api/v1/blood-requests/expired?offset=25&limit=25", "/api/v1/blood-requests/closed?offset=50&limit=25",
    "/api/v1/blood-requests/declined?offset=75&limit=25",
  ]);
});

test("administrator account and certificate management use existing protected methods", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({}));
  await api.getAdmins({ page: 2, page_size: 25 });
  await api.updateAdminDetails("ADM-1", { role: "admin" });
  await api.activateAdmin("ADM-2");
  await api.deactivateAdmin("ADM-2");
  await api.listCertificates({ limit: 25, offset: 25 });
  await api.deleteCertificate("Sample certificate.png");
  await api.queueCertificateEmail("Sample certificate.png", "DON-1");
  assert.deepEqual(fetch.mock.calls.map(({ arguments: [url, options] }) => [
    options.method || "GET", new URL(url).pathname + new URL(url).search,
  ]), [
    ["GET", "/api/v1/admins/?page=2&page_size=25"], ["PUT", "/api/v1/admins/ADM-1"],
    ["PATCH", "/api/v1/admins/ADM-2/activate"], ["PATCH", "/api/v1/admins/ADM-2/deactivate"],
    ["GET", "/api/v1/certificates/?limit=25&offset=25"], ["DELETE", "/api/v1/certificates/Sample%20certificate.png"],
    ["POST", "/api/v1/certificates/send-email?filename=Sample+certificate.png&donor_id=DON-1"],
  ]);
  assert.ok(fetch.mock.calls.every(({ arguments: [, options] }) => options.credentials === "include"));
});

test("certificate downloads accept a legacy text response and reject unexpected HTML", async (t) => {
  t.mock.method(globalThis, "fetch", async (url) => new URL(url).pathname.endsWith(".txt")
    ? new Response("Synthetic certificate", { headers: { "Content-Type": "text/plain; charset=utf-8" } })
    : new Response("Gateway page", { headers: { "Content-Type": "text/html" } }));
  assert.equal(await (await api.downloadCertificate("certificate.txt")).text(), "Synthetic certificate");
  await assert.rejects(api.downloadCertificate("certificate.png"), /did not return a valid certificate/);
});

test("donor reset sends the email first and the complete confirmation payload second", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ message: "Request accepted" }));
  const email = "donor@example.com";
  const confirmation = { email, otp: "123456", new_password: "Replacement123" };

  await api.donorForgotPassword({ email });
  await api.donorNewPassword(confirmation);

  assert.deepEqual(fetch.mock.calls.map(({ arguments: [url, options] }) => ({
    path: new URL(url).pathname,
    method: options.method,
    body: JSON.parse(options.body),
  })), [
    { path: "/api/v1/auth/donor/password-reset/request", method: "POST", body: { email } },
    { path: "/api/v1/auth/donor/password-reset/confirm", method: "POST", body: confirmation },
  ]);
});

test("administrator reset uses only administrator endpoints", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ message: "Request accepted" }));
  const email = "administrator@example.com";
  const confirmation = { email, otp: "654321", new_password: "Replacement123" };

  await api.adminForgotPassword({ email });
  await api.adminNewPassword(confirmation);

  assert.deepEqual(fetch.mock.calls.map(({ arguments: [url, options] }) => ({
    path: new URL(url).pathname,
    method: options.method,
    body: JSON.parse(options.body),
  })), [
    { path: "/api/v1/auth/admin/password-reset/request", method: "POST", body: { email } },
    { path: "/api/v1/auth/admin/password-reset/confirm", method: "POST", body: confirmation },
  ]);
});
