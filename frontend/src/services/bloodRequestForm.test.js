import test from "node:test";
import assert from "node:assert/strict";
import { bloodRequestPayload } from "./bloodRequestForm.js";

test("creation converts local deadlines to UTC and accepts newborn age without sending display-only fields", () => {
  const form = { patient_name: "Patient", attendant_name: "Contact", blood_group: "O+",
    hospital_id: "HOSP-1", hospital_name: "Display", hospital_address: "Display only",
    contact_number: "9000000000", patient_age: "0", due_date: "2030-01-01T15:30",
    request_reason: "Reason", units_required: "2" };
  const payload = bloodRequestPayload(form, "synthetic");
  assert.equal(payload.due_date, new Date(2030, 0, 1, 15, 30).toISOString());
  assert.equal(payload.patient_age, 0);
  assert.equal(payload.units_required, 2);
  assert.equal(payload.recaptcha_token, "synthetic");
  assert.equal(payload.hospital_name, undefined);
  assert.equal(payload.hospital_address, undefined);
});

test("an invalid deadline cannot silently become a successful request payload", () => {
  assert.throws(() => bloodRequestPayload({ due_date: "invalid" }), RangeError);
});
