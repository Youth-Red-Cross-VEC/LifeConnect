// Keep profile writes limited to supported, changed fields. In particular, saving
// an address must not turn a cooldown's false availability into an explicit pause.
export function editableProfile(donor) {
  return {
    name: donor.name ?? "",
    is_available: typeof donor.availability_paused === "boolean" ? !donor.availability_paused : donor.is_available ?? false,
    contact_number: donor.personal_details?.contact_number ?? "",
    address: donor.address?.address ?? "",
    city: donor.address?.city ?? "",
    state: donor.address?.state ?? "",
    pincode: donor.address?.pincode ?? "",
  };
}

export function profileChanges(form, saved) {
  return Object.fromEntries(Object.keys(saved).filter(key => form[key] !== saved[key]).map(key => [key, form[key]]));
}
