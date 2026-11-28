import { useId, useRef, useState } from "react";
import { api } from "../services/api";
import { buildClosePayload, parseDonorIds } from "../services/requests";
import { connectionErrorText, errorText } from "../services/errors";
import { utcDate } from "../services/formValidation";

const EMPTY = { report: "", units_donated: 0, donation_date: "", donor_ids: "" };

// Closes a request through POST /api/v1/blood-requests/{id}/close.
// onClosed(message) is called after the server accepts it.
export default function CloseRequestForm({ requestId, unitsRequired, onClosed, onReload, onBusyChange }) {
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const submitting = useRef(false);
  const prefix = useId();

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const submit = async (event) => {
    event.preventDefault();
    if (submitting.current) return;
    setError("");
    const donorIds = parseDonorIds(form.donor_ids);
    if (donorIds.length > 100 || donorIds.some(id => Array.from(id).length > 36 || /[/\\\p{Cc}]/u.test(id))) {
      setError("Donor IDs: Enter up to 100 IDs of at most 36 characters each, without slashes.");
      return;
    }
    const sendCertificates = event.nativeEvent.submitter?.value === "certificates";
    if (!window.confirm(`Close request ${requestId}? Donation records will be updated.${sendCertificates ? " Certificates will be queued for processing; this does not confirm email delivery." : ""}`)) return;
    submitting.current = true;
    setError("");
    setIsSaving(true);
    onBusyChange?.(true);
    try {
      const res = await api.closeRequest(requestId, buildClosePayload(requestId, form, sendCertificates));
      if (res && typeof res.message === "string" && res.message && !res.detail && !res.error) {
        onClosed(res.message);
      } else {
        setError(errorText(res, "Failed to close the request."));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Could not confirm closure. Reload requests before trying again."));
    } finally {
      submitting.current = false;
      setIsSaving(false);
      onBusyChange?.(false);
    }
  };

  return (
    <form onSubmit={submit} aria-busy={isSaving}>
      <fieldset disabled={isSaving}>
      <label htmlFor={`${prefix}-report`}><strong>Report</strong></label>
      <input id={`${prefix}-report`} className="input-field" type="text" value={form.report} maxLength={255}
        onChange={(e) => setField("report", e.target.value)} />

      <label htmlFor={`${prefix}-units`}><strong>Units Donated</strong></label>
      <input id={`${prefix}-units`} className="input-field" type="number" min={0} max={unitsRequired} step={1} value={form.units_donated} required
        onChange={(e) => setField("units_donated", e.target.value)} />

      <label htmlFor={`${prefix}-donors`}><strong>Responded Donor IDs</strong> (comma separated)</label>
      <input id={`${prefix}-donors`} className="input-field" type="text" value={form.donor_ids}
        onChange={(e) => setField("donor_ids", e.target.value)} />

      <label htmlFor={`${prefix}-date`}><strong>Donation Date</strong></label>
      <input id={`${prefix}-date`} className="input-field" type="date" value={form.donation_date} max={utcDate()} required
        onChange={(e) => setField("donation_date", e.target.value)} />

      {error && <div role="alert" style={{ color: "#c82333" }}>{error}
        {onReload && <button type="button" onClick={onReload}>Reload requests</button>}
      </div>}

      <div className="form-actions">
        <button type="submit" className="close-btn" disabled={isSaving}>{isSaving ? "Closing..." : "Close Request"}</button>
        <button type="submit" value="certificates" className="close-btn" disabled={isSaving}>
          Close Request and Send Certificate
        </button>
      </div>
      </fieldset>
    </form>
  );
}
