import { useCallback, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import AdminBase from "./AdminBase";
import AsyncState from "../components/AsyncState";
import { useApiData } from "../hooks/useApiData";
import { api } from "../services/api";
import { LoadError, unwrapData } from "../services/unwrap";
import { errorText } from "../services/requests";

export default function ManageEachDonorAdmin() {
  const [params] = useSearchParams();
  const id = params.get("id");
  return <DonorRecord key={id} id={id} />;
}

function DonorRecord({ id }) {
  const load = useCallback(async (signal) => {
    if (!id) throw new LoadError("Select a donor from the donor list.");
    return unwrapData(await api.getDonorById(id, "/admin/login", signal), "Unable to load this donor.");
  }, [id]);
  const { data, isLoading, error, reload } = useApiData(load);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const inFlight = useRef(false);
  async function changeStatus() {
    if (inFlight.current || !data) return;
    if (!window.confirm(data.active_status ? "Deactivate this donor? Their sessions will be revoked." : "Activate this donor account?")) return;
    inFlight.current = true; setBusy(true); setNotice(""); setActionError("");
    try {
      const result = await (data.active_status ? api.deactivateDonor(data.id) : api.activateDonor(data.id));
      if (result?.success && !result.detail && !result.error) { setNotice(result.message); reload(); }
      else setActionError(errorText(result, "Unable to change donor status."));
    } catch { setActionError("Unable to confirm the status change. Reload before retrying."); }
    finally { inFlight.current = false; setBusy(false); }
  }
  const values = data ? {
    "Donor ID": data.id, "Name": data.name, "Email": data.email, "Blood Group": data.blood_group,
    "Active Status": data.active_status ? "Active" : "Inactive", "Times Donated": data.number_of_times_donated,
    "Last Donated Date": data.last_donated_date || "No recorded donation",
    "First Name": data.personal_details?.first_name, "Last Name": data.personal_details?.last_name,
    "Contact Number": data.personal_details?.contact_number, "Date of Birth": data.personal_details?.date_of_birth,
    "Address": data.address?.address, "City": data.address?.city, "State": data.address?.state,
    "Country": data.address?.country, "Pincode": data.address?.pincode,
  } : {};
  return <AdminBase active="donors">
      <style>{`
        .manage-donor-page {
          font-family: Arial, sans-serif;
          background-color: #f4f9ff;
        }

        .manage-donor-page h2 {
          text-align: center;
          color: #003366;
          margin-top: 20px;
          font-size: 2rem;
        }

        .manage-donor-form {
          max-width: 800px;
          margin: 20px auto;
          background: #fff;
          padding: 20px;
          border-radius: 8px;
          box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
        }

        .manage-donor-form label {
          display: block;
          font-weight: bold;
          margin-bottom: 5px;
          color: #003366;
        }

        .manage-donor-form input,
        .manage-donor-form select {
          width: 100%;
          padding: 8px;
          margin-bottom: 15px;
          border: 1px solid #ccc;
          border-radius: 4px;
          font-size: 14px;
          background: #f9f9f9;
          box-sizing: border-box;
        }

        .manage-donor-form input[readonly] {
          background: #e9e9e9;
          cursor: not-allowed;
        }

        .manage-donor-form h3 {
          margin-top: 20px;
          color: #003366;
          border-bottom: 2px solid #003366;
          padding-bottom: 5px;
        }

        .manage-donor-form button[type="submit"] {
          background-color: #003366;
          color: white;
          border: none;
          padding: 10px 15px;
          font-size: 16px;
          border-radius: 4px;
          cursor: pointer;
          transition: background-color 0.3s;
        }

        .manage-donor-form button[type="submit"]:hover { background-color: #00509e; }
      `}</style>
    <section className="manage-donor-form">
      <h2>Donor Details</h2>
      {notice && <p role="status">{notice}</p>}
      {actionError && <div role="alert">{actionError}<button type="button" disabled={busy} onClick={reload}>Reload donor</button></div>}
      <AsyncState isLoading={isLoading} error={error} onRetry={reload}>
        <p>Profile records and donation totals are read-only here. Donors manage supported contact updates from their own account.</p>
        <dl>{Object.entries(values).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value ?? "Not recorded"}</dd></div>)}</dl>
        {data && <button type="button" disabled={busy} onClick={changeStatus}>{busy ? "Updating..." : data.active_status ? "Deactivate donor" : "Activate donor"}</button>}
      </AsyncState>
      <Link to="/admin/donors">Back to donor list</Link>
    </section>
  </AdminBase>;
}
