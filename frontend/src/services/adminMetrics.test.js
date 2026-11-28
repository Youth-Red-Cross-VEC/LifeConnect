import test from "node:test";
import assert from "node:assert/strict";
import { dashboardMetrics } from "./adminMetrics.js";

test("dashboard uses actual API totals and preserves zero active donors", () => {
  const result = dashboardMetrics({ donors: { active: 0, total: 12 }, hospitals: { total: 3 },
    requests: { total: 9, pending: 2, expired: 1, declined: 0 } });
  assert.equal(result.active_donors_count, 0);
  assert.equal(result.total_donors, 12);
  assert.equal(result.hospital_count, 3);
  assert.equal(result.total_requests, 9);
  assert.deepEqual(result.notifications, { Pending: 2, Expired: 1, Declined: 0 });
});

test("missing metrics cannot silently become zero-valued successful statistics", () => {
  assert.throws(() => dashboardMetrics({ donors: {}, requests: {}, hospitals: {} }), /incomplete/);
});
