import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useApiData } from "../hooks/useApiData";
import { api } from "../services/api";
import { messageFor, unwrapData, unwrapList } from "../services/unwrap";
import { connectionErrorText, errorText } from "../services/errors";
import { passwordLengthError } from "../services/formValidation";

async function loadMine(signal) {
  const result = await api.myErasure(signal);
  return result === null ? null : unwrapData(result, "Unable to load your request.");
}

async function loadPending(signal) {
  return unwrapList(await api.pendingErasures(signal), "Unable to load erasure requests.");
}

export function DonorErasure() {
  const { data, setData, error, isLoading, reload } = useApiData(loadMine, {
    initial: null, errorMessage: "Unable to load your request.",
  });
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const inFlight = useRef(false);
  const [submitError, setSubmitError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (inFlight.current || isLoading || error || data?.status === "pending") return;
    const passwordError = passwordLengthError(password);
    if (passwordError) {
      setSubmitError(passwordError);
      return;
    }
    if (!window.confirm("Submit an account erasure request? If approved, your account and linked personal data will be permanently removed.")) return;
    inFlight.current = true;
    setSubmitting(true);
    setNotice("");
    setSubmitError("");
    try {
      const result = await api.submitErasure(password);
      if (!result?.id || result.status !== "pending") {
        setSubmitError(errorText(result, "Unable to request erasure. Please retry."));
        return;
      }
      setData(result);
      setNotice("Request submitted for review.");
    } catch (error) {
      setSubmitError(connectionErrorText(error, "Could not confirm the erasure request. Reload the request status before retrying."));
    } finally {
      inFlight.current = false;
      setPassword("");
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className="center" tabIndex={-1}>
      <section className="card narrow">
        <h1 className="title">Request account erasure</h1>
        <p>If approved, your account and linked personal data will be removed and your sessions will end. Donation totals will be kept.</p>
        {isLoading && <p role="status">Loading request…</p>}
        {error && <p role="alert">{error}</p>}
        {error && <button type="button" onClick={reload}>Retry request status</button>}
        {submitError && <p role="alert">{submitError}</p>}
        {notice && <p role="status">{notice}</p>}
        {data?.status === "pending" && <p>Awaiting review. Reference {data.id}</p>}
        {data?.status === "rejected" && <p>Your previous request was declined. You can submit a new one.</p>}
        {!isLoading && !error && data?.status !== "pending" && (
          <form className="stack" onSubmit={submit}>
            <label className="field">
              <span>Current password</span>
              <input type="password" autoComplete="current-password" required
                value={password} onChange={(e) => setPassword(e.target.value)} disabled={submitting} />
            </label>
            <button className="primary" disabled={submitting}>{submitting ? "Submitting…" : "Request erasure"}</button>
          </form>
        )}
        <Link to="/donor/dashboard">Back to dashboard</Link>
      </section>
    </main>
  );
}

export function AdminErasure() {
  const { data, error, isLoading, reload } = useApiData(loadPending, {
    initial: [], errorMessage: "Unable to load erasure requests.",
  });
  const [decision, setDecision] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");
  const [reviewError, setReviewError] = useState("");
  const reviewing = useRef(false);

  async function review() {
    if (reviewing.current || !decision) return;
    reviewing.current = true;
    setSubmitting(true);
    setNotice("");
    setReviewError("");
    try {
      unwrapData(await api.reviewErasure(decision.id, decision.action), "Unable to review the request.");
      setNotice(decision.action === "approve" ? "Account erasure approved." : "Request declined.");
      setDecision(null);
      reload();
    } catch (err) {
      setReviewError(messageFor(err, "Could not confirm the decision. Reload requests before retrying."));
    } finally {
      reviewing.current = false;
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className="center" tabIndex={-1}>
      <section className="card">
        <h1 className="title">Account erasure requests</h1>
        {isLoading && <p role="status">Loading requests…</p>}
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        {reviewError && <p role="alert">{reviewError}</p>}
        {(error || reviewError) && <button type="button" onClick={() => { setReviewError(""); setDecision(null); reload(); }}>Reload requests</button>}
        {!isLoading && !error && data.length === 0 && <p>There are no pending requests.</p>}
        {!isLoading && !error && data.map((item) => (
          <div key={item.id} className="stack">
            <p>Donor {item.donor_id} · Reference {item.id}</p>
            {decision?.id === item.id ? (
              <>
                <p>{decision.action === "approve" ? "Permanently erase this account?" : "Decline this request?"}</p>
                <button className="primary" disabled={submitting} onClick={review}>Confirm</button>
                <button disabled={submitting} onClick={() => setDecision(null)}>Cancel</button>
              </>
            ) : (
              <div>
                <button disabled={submitting} onClick={() => setDecision({ id: item.id, action: "approve" })}>Approve</button>
                <button disabled={submitting} onClick={() => setDecision({ id: item.id, action: "reject" })}>Decline</button>
              </div>
            )}
          </div>
        ))}
        <Link to="/admin/dashboard">Back to dashboard</Link>
      </section>
    </main>
  );
}
