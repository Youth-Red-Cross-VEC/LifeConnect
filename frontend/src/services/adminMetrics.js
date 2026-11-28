import { LoadError } from "./unwrap.js";

export function dashboardMetrics(result) {
  if (![result?.donors?.active, result?.donors?.total, result?.requests?.total, result?.hospitals?.total].every(Number.isFinite)) {
    throw new LoadError("Dashboard data is incomplete. Please retry.");
  }
  return {
    active_donors_count: result.donors.active, total_donors: result.donors.total,
    total_requests: result.requests.total, hospital_count: result.hospitals.total,
    notifications: { Pending: result.requests.pending, Expired: result.requests.expired, Declined: result.requests.declined },
  };
}
