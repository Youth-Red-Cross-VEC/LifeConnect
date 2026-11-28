import TableScroll from "../components/TableScroll";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AdminBase from "./AdminBase";
import AsyncState from "../components/AsyncState";
import AdminPagination from "../components/AdminPagination";
import { useApiData } from "../hooks/useApiData";
import { usePagedData } from "../hooks/usePagedData";
import { api, clearSession, getUserId } from "../services/api";
import { unwrapData } from "../services/unwrap";
import { connectionErrorText, errorText } from "../services/errors";

const loadProfile = async (signal) => unwrapData(await api.getAdminProfile(signal), "Unable to load your account permissions.");

export default function AdminAccounts() {
  const profile = useApiData(loadProfile);
  const list = usePagedData(api.getAdmins);
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const inFlight = useRef(false);
  const navigate = useNavigate();
  const canManage = profile.data?.role === "super_admin";

  async function invite(event) {
    event.preventDefault();
    if (inFlight.current || !canManage) return;
    inFlight.current = true; setBusy(true); setNotice(""); setError("");
    try {
      const result = await api.adminInvite({ email: email.trim() });
      if (typeof result?.message === "string" && result.message && !result.detail && !result.error && result.success !== false) setNotice(result.message);
      else setError(errorText(result, "Unable to issue an invitation."));
    } catch (error) {
      setError(connectionErrorText(error, "Unable to confirm invitation processing. Check with the recipient before retrying."));
    }
    finally { inFlight.current = false; setBusy(false); }
  }

  async function change(row, roleChange) {
    if (inFlight.current || !canManage) return;
    const role = row.role === "super_admin" ? "admin" : "super_admin";
    const active = row.active_status === "Active";
    if (!window.confirm(roleChange ? `Change ${row.username}'s role to ${role}? Their sessions will be revoked.`
      : `${active ? "Deactivate" : "Activate"} ${row.username}'s account?`)) return;
    inFlight.current = true; setBusy(true); setNotice(""); setError("");
    try {
      const result = await (roleChange ? api.updateAdminDetails(row.id, { role })
        : active ? api.deactivateAdmin(row.id) : api.activateAdmin(row.id));
      if ((result?.id || result?.success) && !result.detail && !result.error) {
        if (roleChange && row.id === getUserId()) {
          clearSession(); navigate("/admin/login", { replace: true, state: { permissionsChanged: true } }); return;
        }
        setNotice(result.message || "Administrator account updated."); list.reload();
      } else setError(errorText(result, "Unable to update the account."));
    } catch (error) {
      setError(connectionErrorText(error, "Unable to confirm the account update. Reload before retrying."));
    }
    finally { inFlight.current = false; setBusy(false); }
  }

  return <AdminBase active="accounts">
    <section className="admin-management p-4">
      <h1>Administrator accounts</h1>
      <AsyncState isLoading={profile.isLoading} error={profile.error} onRetry={profile.reload}>
        {canManage ? <form onSubmit={invite}>
          <label htmlFor="new-admin-email">Invitation email</label>
          <input id="new-admin-email" type="email" required maxLength={100} value={email} disabled={busy} onChange={event => setEmail(event.target.value)} />
          <button type="submit" disabled={busy}>{busy ? "Working..." : "Send invitation"}</button>
          <p>The recipient can redeem the emailed code on the administrator sign-up page.</p>
        </form> : <p>Only super administrators can issue invitations or change account roles and status.</p>}
      </AsyncState>
      <Link to="/admin/signup">Redeem an invitation</Link>
      {notice && <p role="status">{notice}</p>}
      {error && <div role="alert">{error} <button type="button" disabled={busy} onClick={() => { profile.reload(); list.reload(); }}>Reload accounts</button></div>}
      <AsyncState isLoading={list.isLoading} error={list.error} onRetry={list.reload} isEmpty={list.data.items.length === 0} emptyText="No administrator accounts found.">
        <TableScroll label="Administrator accounts table"><table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{list.data.items.map(row => <tr key={row.id}>
            <td>{row.username}</td><td>{row.email}</td><td>{row.role}</td><td>{row.active_status}</td>
            <td>{canManage && <>
              <button type="button" disabled={busy} onClick={() => change(row, true)}>Change role</button>
              <button type="button" disabled={busy || row.id === profile.data.id} onClick={() => change(row, false)}>{row.active_status === "Active" ? "Deactivate" : "Activate"}</button>
            </>}</td>
          </tr>)}</tbody>
        </table></TableScroll>
      </AsyncState>
      <AdminPagination {...list} isLoading={list.isLoading || busy} />
    </section>
  </AdminBase>;
}
