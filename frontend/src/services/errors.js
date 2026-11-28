// Only known form fields can become labels. Some validation paths include supplied keys.
const fieldLabels = new Map(Object.entries({
  email: "Email", user_email: "Your email", user_name: "Your name", user_query: "Your query",
  admin_response: "Response", name: "Name", username: "Name", first_name: "First name",
  last_name: "Last name", department: "Department", marital_status: "Marital status",
  password: "Password", new_password: "New password", otp: "Verification code",
  enrollment_code: "Verification code", invite_otp: "Invitation code", date_of_birth: "Date of birth",
  vec_registration_number: "VEC registration number", contact_number: "Contact number",
  secondary_contact_number: "Secondary contact number", mobile_number: "Mobile number",
  blood_group: "Blood group", patient_name: "Patient name", attendant_name: "Attendant name",
  patient_age: "Patient age", units_required: "Units required", units_donated: "Units donated",
  due_date: "Required by", donation_date: "Donation date", donor_id: "Donor ID", donor_ids: "Donor IDs",
  report: "Report", location: "Location", hospital_id: "Hospital", hospital_name: "Hospital name",
  hospital_address: "Hospital address", address: "Address", pincode: "Pincode", city: "City",
  state: "State", country: "Country", branch: "Branch", landmark: "Landmark",
  request_reason: "Reason for request", description: "Description", search: "Search", q: "Search",
}));

function validationMessage(item) {
  if (typeof item?.msg !== "string" || !item.msg) return "";
  if (!Array.isArray(item.loc)) return item.msg;
  const key = item.loc.findLast(segment => typeof segment === "string");
  if (item.type === "extra_forbidden" || !fieldLabels.has(key)) return "Check the submitted fields.";
  let message = item.msg.replace(/^Value error, /, "");
  if (key === "email" || key === "user_email") {
    if (item.type === "value_error") message = "Enter a valid email address.";
  }
  if (item.type === "missing") message = "This field is required.";
  if (item.type === "string_pattern_mismatch") message = "Enter a value in the format shown.";
  return `${fieldLabels.get(key)}: ${message}`;
}

export function errorText(result, fallback) {
  const { detail, message, error, error_id: reference } = result ?? {};
  const fields = Array.isArray(detail) ? [...new Set(detail.map(validationMessage).filter(Boolean))] : [];
  const text = fields.length ? fields.join("; ")
    : [detail, message, error].find(value => typeof value === "string" && value) || fallback;
  return typeof reference === "string" && /^[a-f0-9]{32}$/i.test(reference) ? `${text} (Reference: ${reference})` : text;
}

export class RequestTimeoutError extends Error {
  constructor() {
    super("The request timed out.");
    this.name = "RequestTimeoutError";
  }
}

export function connectionErrorText(error, fallback) {
  return error instanceof RequestTimeoutError ? `${error.message} ${fallback}` : fallback;
}
