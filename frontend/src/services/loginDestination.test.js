import assert from "node:assert/strict";
import { test } from "node:test";
import { loginDestination } from "./loginDestination.js";

test("login destinations preserve path, encoded search parameters and fragment", () => {
  const record = { pathname: "/admin/hospitals/manage", search: "?id=HOSP%231", hash: "#main-content" };
  assert.deepEqual(loginDestination(record, "admin"), record);
  assert.deepEqual(loginDestination({ pathname: "/donor/query" }, "donor"), {
    pathname: "/donor/query", search: "", hash: "",
  });
  assert.deepEqual(loginDestination({ pathname: "/help", hash: "#contact" }, "admin"), {
    pathname: "/help", search: "", hash: "#contact",
  });
});

test("login destinations stay on internal routes for the requested role", () => {
  for (const pathname of ["/donor/dashboard", "/admin/../donor/query", "/admin/%2e%2e/help",
    "https://example.test/admin/dashboard", "//example.test/admin/dashboard", "/admin/\\host", "/admin//profile"]) {
    assert.equal(loginDestination({ pathname }, "admin"), "/admin/dashboard", pathname);
  }
  assert.equal(loginDestination(undefined, "donor"), "/donor/dashboard");
  assert.equal(loginDestination({ pathname: "/help" }, "donor"), "/donor/dashboard");
  assert.deepEqual(loginDestination({ pathname: "/admin/profile", search: "bad", hash: 42 }, "admin"), {
    pathname: "/admin/profile", search: "", hash: "",
  });
});
