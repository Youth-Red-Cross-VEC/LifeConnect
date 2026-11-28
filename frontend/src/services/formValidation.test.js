import assert from "node:assert/strict";
import { test } from "node:test";
import { errorText } from "./errors.js";
import { newPasswordError, passwordLengthError, phoneError, postalCodeError } from "./formValidation.js";

test("password checks preserve exact Unicode passwords and measure the bcrypt limit in bytes", () => {
  assert.equal(newPasswordError(" Élan²ab "), "");
  assert.match(newPasswordError("lowercase123"), /uppercase/);
  assert.match(newPasswordError("UpperCaseOnly"), /digit/);
  assert.equal(passwordLengthError("🙂".repeat(18)), "");
  assert.match(newPasswordError(`A1${"🙂".repeat(18)}`), /72 bytes/);
});

test("phone and postal checks preserve the server's formatted input and storage limits", () => {
  assert.equal(phoneError("+91 (90000) 00000"), "");
  assert.equal(phoneError(`+${"9".repeat(15)}`, 16), "");
  assert.match(phoneError(`+${"9".repeat(15)}`), /14 digits/);
  for (const invalid of ["12345", "9000000000\n", "(90000) 0000a", "90+00000000"]) assert.ok(phoneError(invalid));
  for (const valid of ["00123", " A1B 2C3 ", "A12-3B"]) assert.equal(postalCodeError(valid), "");
  for (const invalid of ["1e+06", "001/23", "001  23", "12345678901"]) assert.ok(postalCodeError(invalid));
});

test("validation feedback names known fields and omits unknown keys and raw email input", () => {
  const detail = [
    { loc: ["body", "personal_details", "contact_number"], msg: "Value error, Use a phone number", type: "value_error" },
    { loc: ["body", "email"], msg: "Value error, raw email marker", type: "value_error" },
    { loc: ["body", "private-key-marker"], msg: "Extra inputs are not permitted", type: "extra_forbidden" },
  ];
  assert.equal(errorText({ detail }, "Failed"),
    "Contact number: Use a phone number; Email: Enter a valid email address.; Check the submitted fields.");
});
