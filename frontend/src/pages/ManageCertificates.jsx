import TableScroll from "../components/TableScroll";
import CertificatePreview from "../components/CertificatePreview";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import AdminBase from "./AdminBase";
import AsyncState from "../components/AsyncState";
import AdminPagination from "../components/AdminPagination";
import { usePagedData } from "../hooks/usePagedData";
import { api, saveBlob } from "../services/api";
import { ApiError } from "../services/http";
import { errorText } from "../services/requests";

export default function ManageCertificates() {
  const list = usePagedData(api.listCertificates, { offsetBased: true, itemsKey: "certificates" });
  const [pending, setPending] = useState("");
  const busy = Boolean(pending);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState(null);
  const [emailFile, setEmailFile] = useState(null);
  const [donorId, setDonorId] = useState("");
  const inFlight = useRef(false);
  async function act(filename, remove) {
    if (inFlight.current) return;
    if (remove && !window.confirm("Remove access to this certificate and queue its file for deletion?")) return;
    inFlight.current = true; setPending(remove ? "Removing certificate..." : "Preparing download..."); setError(""); setNotice("");
    try {
      if (remove) {
        if (preview === filename) setPreview(null);
        if (emailFile === filename) setEmailFile(null);
        const result = await api.deleteCertificate(filename);
        if (result?.success && !result.detail && !result.error) { setNotice(result.message); list.refreshAfterRemoval(); }
        else setError(errorText(result, "Unable to remove this certificate."));
      } else {
        const blob = await api.downloadCertificate(filename);
        if (blob) saveBlob(blob, filename);
      }
    } catch (err) { setError(err instanceof ApiError ? err.message : "Unable to complete the certificate operation. Please retry."); }
    finally { inFlight.current = false; setPending(""); }
  }
  async function queueEmail(event) {
    event.preventDefault();
    if (inFlight.current || !emailFile || !donorId.trim()) return;
    if (!window.confirm("Queue this certificate for the donor's registered email address?")) return;
    inFlight.current = true;
    setPending("Queueing certificate email...");
    setNotice("");
    setError("");
    try {
      const result = await api.queueCertificateEmail(emailFile, donorId.trim());
      if (!result?.success || result.detail || result.error) {
        setError(errorText(result, "Unable to queue certificate email."));
        return;
      }
      setNotice("Certificate email queued. Inbox delivery is unconfirmed.");
      setEmailFile(null);
      if (preview === emailFile) setPreview(null);
    } catch {
      setError("Could not confirm queueing. Check the certificate list and delivery records before trying again.");
    } finally {
      inFlight.current = false;
      setPending("");
    }
  }

  function resetSelection() {
    setPreview(null);
    setEmailFile(null);
  }

  return <AdminBase active="certificate-list">
    <section className="admin-management p-4">
      <h1>Manage certificates</h1>
      <Link to="/admin/generate-certificate">Generate a certificate</Link>
      <p>Files are usually removed after mail relay acceptance. Relay acceptance does not confirm inbox delivery.</p>
      <button type="button" disabled={busy || list.isLoading} onClick={() => { resetSelection(); list.reload(); }}>Refresh certificate list</button>
      {pending && <p role="status">{pending}</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <div role="alert">{error}<button type="button" disabled={busy} onClick={list.reload}>Reload certificates</button></div>}
      <AsyncState isLoading={list.isLoading} error={list.error} onRetry={list.reload} isEmpty={list.data.items.length === 0} emptyText="No certificates available.">
        <TableScroll label="Certificates table"><table>
          <thead><tr><th>Certificate</th><th>Actions</th></tr></thead>
          <tbody>{list.data.items.map(filename => <tr key={filename}>
            <td>{filename}</td><td>
              <button type="button" disabled={busy} aria-expanded={preview === filename} onClick={() => setPreview(preview === filename ? null : filename)}>View certificate</button>
              <button type="button" disabled={busy} onClick={() => { setEmailFile(filename); setDonorId(""); setError(""); setNotice(""); }}>Queue email</button>
              <button type="button" disabled={busy} onClick={() => act(filename, false)}>Download</button>
              <button type="button" disabled={busy} onClick={() => act(filename, true)}>Remove certificate</button>
            </td>
          </tr>)}</tbody>
        </table></TableScroll>
      </AsyncState>
      <AdminPagination {...list} isLoading={list.isLoading || busy} setPage={page => { resetSelection(); list.setPage(page); }} />
      {emailFile && <form onSubmit={queueEmail} aria-label="Queue certificate email">
        <p>Queue email for {emailFile}.</p>
        <label htmlFor="certificate-email-donor">Donor ID</label>
        <input id="certificate-email-donor" required maxLength={36} value={donorId}
          onChange={event => setDonorId(event.target.value)} disabled={busy} />
        <button type="submit" disabled={busy}>Queue certificate email</button>
        <button type="button" disabled={busy} onClick={() => setEmailFile(null)}>Cancel</button>
      </form>}
      {preview && <CertificatePreview key={preview} filename={preview} />}
    </section>
  </AdminBase>;
}
