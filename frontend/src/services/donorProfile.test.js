import test from "node:test";
import assert from "node:assert/strict";
import { editableProfile, profileChanges } from "./donorProfile.js";

const donor = {
  name: "Test Donor", is_available: false, availability_paused: false, blood_group: "O+", active_status: true,
  personal_details: { contact_number: "9000000001" },
  address: { address: "1 Test Street", city: "Chennai", state: "TN", pincode: "00123" },
};

test("saving a city during cooldown leaves availability and private fields out of the patch", () => {
  const saved = editableProfile(donor);
  assert.deepEqual(profileChanges({ ...saved, city: "Salem", blood_group: "A+", active_status: false }, saved), { city: "Salem" });
  assert.equal(saved.pincode, "00123");
  assert.equal(saved.is_available, true, "notification preference stays enabled during cooldown");
});

test("an explicit availability pause and cleared field are submitted rather than omitted", () => {
  const saved = editableProfile({ ...donor, is_available: true });
  assert.deepEqual(profileChanges({ ...saved, is_available: false, name: "" }, saved), { name: "", is_available: false });
});

test("canonical save responses become the next baseline and unchanged saves send nothing", () => {
  const saved = editableProfile(donor);
  assert.deepEqual(profileChanges(saved, saved), {});
  const normalized = editableProfile({ ...donor, name: "New Name" });
  assert.deepEqual(profileChanges(normalized, normalized), {});
});
