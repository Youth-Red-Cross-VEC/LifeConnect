import { connectionErrorText, errorText } from "../services/errors";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import AdminBase from "./AdminBase";
import CertificatePreview from "../components/CertificatePreview";
import { utcDate } from "../services/formValidation";
import { api, saveBlob } from "../services/api";
import { ApiError } from "../services/http";

export default function GenerateCertificate() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    donor_id: "",
    donation_date: "",
    location: "",
    send_email: true,
  });
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [generatedFile, setGeneratedFile] = useState("");
  const [preview, setPreview] = useState(false);
  const [emailQueued, setEmailQueued] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const inFlight = useRef(false);

  const handleChange = (e) => {
    const { name, type, checked, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (inFlight.current) return;
    inFlight.current = true;
    setError("");
    setSuccessMsg("");
    setGeneratedFile("");
    setPreview(false);
    setIsLoading(true);
    try {
      // Uses correct endpoint: POST /api/v1/certificates/generate on port 8000
      // The server reads the donor's name, email and blood group from their record.
      const payload = { ...form, donor_id: form.donor_id.trim(), location: form.location.trim() || null };
      const res = await api.generateCertificate(payload);
      if (typeof res?.filename === "string" && res.filename && !res.detail && !res.error) {
        setSuccessMsg(res.message || "Certificate generated.");
        setGeneratedFile(res.filename || "");
        setEmailQueued(payload.send_email);
        setForm({ donor_id: "", donation_date: "", location: "", send_email: true });
      } else {
        setError(errorText(res, "Unable to generate the certificate. Please review the request before retrying."));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Unable to confirm certificate generation. Check the certificate list before retrying."));
    } finally {
      inFlight.current = false;
      setIsLoading(false);
    }
  };

  // The download endpoint needs the bearer token, so fetch the file through the API client.
  const handleDownload = async () => {
    if (inFlight.current) return;
    inFlight.current = true; setDownloading(true);
    setError("");
    try {
      const blob = await api.downloadCertificate(generatedFile);
      if (blob) saveBlob(blob, generatedFile);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not download the certificate. Please retry.");
    } finally {
      inFlight.current = false; setDownloading(false);
    }
  };

  return (
    <AdminBase active="certificates">
      <style>{`
        .cert-form-container {
          margin: 40px auto;
          max-width: 580px;
          background-color: #f8f9fa;
          padding: 36px 32px;
          border-radius: 12px;
          box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
        }

        .cert-form-container h2 {
          text-align: center;
          margin-bottom: 24px;
          font-size: 1.6rem;
          color: #343a40;
        }

        .cert-form-group {
          margin-bottom: 20px;
        }

        .cert-form-group label {
          font-weight: 600;
          margin-bottom: 6px;
          display: block;
          color: #495057;
          font-size: 14px;
        }

        .cert-form-group input {
          width: 100%;
          padding: 11px 14px;
          border: 1.5px solid #ced4da;
          border-radius: 6px;
          font-size: 14px;
          box-sizing: border-box;
          transition: border-color 0.2s;
        }

        .cert-form-group input:focus {
          border-color: #bf0001;
          outline: none;
        }

        .cert-submit-btn {
          width: 100%;
          padding: 13px;
          background-color: #bf0001;
          color: white;
          border: none;
          border-radius: 6px;
          font-size: 16px;
          cursor: pointer;
          transition: background-color 0.3s;
          font-weight: 600;
        }

        .cert-submit-btn:hover:not(:disabled) { background-color: #a30001; }
        .cert-submit-btn:disabled { opacity: 0.6; cursor: not-allowed; }

        .cert-back-link {
          display: block;
          text-align: center;
          margin-top: 16px;
          color: #bf0001;
          text-decoration: none;
          font-size: 14px;
          cursor: pointer;
        }

        .cert-back-link:hover { text-decoration: underline; }

        .cert-download {
          display: block;
          margin: 0 auto 18px;
          padding: 10px 18px;
          background: #003f88;
          color: #fff;
          border: none;
          border-radius: 6px;
          cursor: pointer;
          font-size: 14px;
        }

        .cert-success {
          background: #d4edda;
          color: #155724;
          border: 1px solid #c3e6cb;
          border-radius: 6px;
          padding: 12px 16px;
          margin-bottom: 18px;
          font-size: 14px;
          text-align: center;
        }

        .cert-error {
          background: #f8d7da;
          color: #721c24;
          border: 1px solid #f5c6cb;
          border-radius: 6px;
          padding: 12px 16px;
          margin-bottom: 18px;
          font-size: 14px;
        }

        @media (max-width: 768px) {
          .cert-form-container {
            margin: 20px;
            padding: 20px;
          }
          .cert-form-container h2 { font-size: 1.3rem; }
        }
      `}</style>

      <div className="cert-form-container">
        <h2>Generate Manual Certificates</h2>
        <button type="button" onClick={() => navigate("/admin/certificates")}>Manage certificates</button>

        {successMsg && <div role="status" className="cert-success">✅ {successMsg}</div>}
        {generatedFile && <>
          {emailQueued && <p>The file may become unavailable once the mail relay accepts it. Queueing does not confirm inbox delivery.</p>}
          <button type="button" aria-expanded={preview} onClick={() => setPreview(value => !value)}>
            {preview ? "Hide certificate preview" : "View certificate"}
          </button>
          <button type="button" className="cert-download" disabled={downloading || isLoading} onClick={handleDownload}>
            {downloading ? "Downloading..." : "Download certificate"}
          </button>
          {preview && <CertificatePreview filename={generatedFile} />}
        </>}
        {error && <div role="alert" className="cert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="cert-form-group">
            <label htmlFor="donor_id">Donor ID</label>
            <input
              type="text"
              name="donor_id"
              id="donor_id"
              maxLength={36}
              placeholder="Enter the donor's ID (e.g. DON-xxxxxxxx)"
              value={form.donor_id}
              onChange={handleChange}
              required
              disabled={isLoading || downloading}
            />
          </div>

          <div className="cert-form-group">
            <label htmlFor="donation_date">Donation Date</label>
            <input
              type="date"
              name="donation_date"
              id="donation_date"
              max={utcDate()}
              value={form.donation_date}
              onChange={handleChange}
              required
              disabled={isLoading || downloading}
            />
          </div>

          <div className="cert-form-group">
            <label htmlFor="location">Location (Optional)</label>
            <input
              type="text"
              name="location"
              id="location"
              maxLength={200}
              placeholder="Enter location"
              value={form.location}
              onChange={handleChange}
              disabled={isLoading || downloading}
            />
          </div>

          <label><input type="checkbox" name="send_email" checked={form.send_email} onChange={handleChange} disabled={isLoading || downloading} /> Queue certificate email</label>
          <p>Leave unchecked to generate a certificate for download. Email queueing does not confirm delivery.</p>
          <button type="submit" className="cert-submit-btn" disabled={isLoading || downloading}>
            {isLoading ? "Generating Certificate..." : "Generate Certificate"}
          </button>
        </form>

        <a className="cert-back-link" href="/admin/dashboard">← Back to Dashboard</a>
      </div>
    </AdminBase>
  );
}
