// datetime-local values use the device timezone; the API stores UTC deadlines.
export function bloodRequestPayload(form, recaptchaToken) {
  return {
    patient_name: form.patient_name, attendant_name: form.attendant_name,
    blood_group: form.blood_group, hospital_id: form.hospital_id,
    contact_number: form.contact_number, patient_age: Number(form.patient_age),
    due_date: new Date(form.due_date).toISOString(), request_reason: form.request_reason,
    units_required: Number(form.units_required), recaptcha_token: recaptchaToken,
  };
}
