import { useCallback, useRef, useState } from "react";
import { useApiData } from "../hooks/useApiData";
import AsyncState from "./AsyncState";
import { Link } from "react-router-dom";
import { connectionErrorText, errorText } from "../services/errors";
import { LoadError } from "../services/unwrap";

export default function AdminRecordForm({ load, save, fields, title, containerClass, backTo, onSaved }) {
  const read = useCallback(async (signal) => {
    const result = await load(signal);
    if (typeof result?.id !== "string") throw new LoadError("Unable to load this record. Please retry.");
    return result;
  }, [load]);
  const { data, setData, isLoading, error, reload } = useApiData(read, { errorMessage: "Unable to load this record. Please retry." });
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [saveError, setSaveError] = useState("");
  const [revision, setRevision] = useState(0);
  const inFlight = useRef(false);
  const readOnly = field => typeof field.readOnly === "function" ? field.readOnly(data) : field.readOnly;

  async function submit(event) {
    event.preventDefault();
    if (inFlight.current || isLoading || !data?.id) return;
    const values = new FormData(event.currentTarget);
    const payload = {};
    for (const field of fields) {
      if (readOnly(field)) continue;
      const value = values.get(field.key);
      const normalized = field.nullable && value === "" ? null : value;
      if (normalized !== (data[field.key] ?? (field.nullable ? null : ""))) payload[field.key] = normalized;
    }
    setNotice(""); setSaveError("");
    for (const field of fields) {
      if (!Object.hasOwn(payload, field.key) || !field.validate) continue;
      const message = field.validate(payload[field.key]);
      if (message) {
        setSaveError(`${field.label} ${message}`);
        event.currentTarget.elements.namedItem(field.key)?.focus();
        return;
      }
    }
    if (!Object.keys(payload).length) { setNotice("No changes to save."); return; }
    inFlight.current = true; setSaving(true);
    try {
      const result = await save(data.id, payload);
      if (result?.id === data.id && !result.detail && !result.error) {
        setData(result); setRevision(n => n + 1); setNotice("Details updated successfully."); onSaved?.(result);
      } else setSaveError(errorText(result, "Unable to save changes."));
    } catch (error) {
      setSaveError(connectionErrorText(error, "Could not confirm your changes. Check your connection before retrying."));
    }
    finally { inFlight.current = false; setSaving(false); }
  }

  return <section className={containerClass}>
    <h2>{title}</h2>
    <AsyncState isLoading={isLoading} error={error} onRetry={reload}>
      {notice && <p role="status">{notice}</p>}
      {saveError && <p role="alert">{saveError}</p>}
      {data && <form key={revision} onSubmit={submit} aria-busy={saving}>
        <fieldset disabled={saving}>
          {fields.map(field => <div key={field.key}>
            <label htmlFor={`record-${field.key}`}>{field.label}</label>
            {field.type === "textarea"
              ? <textarea id={`record-${field.key}`} name={field.key} defaultValue={data[field.key] ?? ""} required={field.required} minLength={field.minLength} maxLength={field.maxLength} readOnly={readOnly(field)} />
              : <input id={`record-${field.key}`} name={field.key} type={field.type || "text"} defaultValue={data[field.key] ?? ""} required={field.required} minLength={field.minLength} maxLength={field.maxLength} readOnly={readOnly(field)} />}
          </div>)}
          <button type="submit" disabled={saving}>{saving ? "Saving..." : "Update Details"}</button>
        </fieldset>
      </form>}
    </AsyncState>
    <Link to={backTo}>Back</Link>
  </section>;
}
