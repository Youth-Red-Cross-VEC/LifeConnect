export const MAX_PASSWORD_BYTES = 72;
export const PHONE_HELP = "Enter 10 to 15 digits, with an optional leading +. Spaces, parentheses and hyphens are allowed.";
export const POSTAL_HELP = "Enter 5 to 10 letters or digits, with optional single spaces or hyphens between groups.";

export function passwordLengthError(value) {
  return new TextEncoder().encode(value).length > MAX_PASSWORD_BYTES
    ? "Password must be at most 72 bytes (UTF-8)." : "";
}

export function newPasswordError(value) {
  if (Array.from(value).length < 8) return "Password must be at least 8 characters.";
  if (!/\p{Uppercase}/u.test(value)) return "Password must contain an uppercase letter.";
  // Include Unicode digit forms such as superscripts. The API has the final say.
  if (!/\p{Number}/u.test(value)) return "Password must contain a digit.";
  return passwordLengthError(value);
}

export function phoneError(value, maxLength = 15) {
  const normalized = value.replace(/[ ()-]/g, "");
  if (value.length > 48 || /[^+0-9 ()-]/.test(value) || !/^\+?[0-9]{10,15}$/.test(normalized)) {
    return PHONE_HELP;
  }
  if (normalized.length > maxLength) return "Enter at most 14 digits when using a leading +.";
  return "";
}

export function postalCodeError(value) {
  const postal = value.trim();
  return postal.length < 5 || postal.length > 10 || !/^[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*$/.test(postal)
    ? POSTAL_HELP : "";
}

export function utcDate() {
  return new Date().toISOString().slice(0, 10);
}
