import { useRef, useState } from "react";
import { Link, Navigate, useNavigate, useOutletContext } from "react-router-dom";
import { api, clearSession, getUserType } from "../services/api";
import { connectionErrorText, errorText } from "../services/errors";
import { newPasswordError } from "../services/formValidation";

export default function DonorNewPassword() {
  const [form, setForm] = useState({ password: "", confirm_password: "" });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const submitting = useRef(false);
  const navigate = useNavigate();
  const { reset, setReset } = useOutletContext();

  if (!reset?.email || !reset.otp) {
    return <Navigate to="/donor/forgot-password" replace state={{ restartReset: true }} />;
  }

  const onSubmit = async (e) => {
    e.preventDefault();
    if (submitting.current) return;
    setError("");
    if (!form.password || !form.confirm_password) {
      setError("Both fields are required");
      return;
    }
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match");
      return;
    }
    const passwordError = newPasswordError(form.password);
    if (passwordError) {
      setError(passwordError);
      return;
    }
    submitting.current = true;
    setIsLoading(true);
    try {
      const res = await api.donorNewPassword({ email: reset.email, otp: reset.otp, new_password: form.password });
      if (typeof res?.message === "string" && res.message && !res.detail && !res.error) {
        if (getUserType() === "donor") clearSession();
        // Leaving the reset routes unmounts their in-memory state.
        navigate("/donor/login", { replace: true, state: { passwordReset: true } });
      } else {
        setError(errorText(res, "Failed to reset password. Please try again."));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Could not confirm the password reset. Try signing in before requesting another code."));
    } finally {
      submitting.current = false;
      setIsLoading(false);
    }
  };

  const update = (key) => (value) => setForm((prev) => ({ ...prev, [key]: value }));

  return (
    <main id="main-content" className="center" tabIndex={-1}>
      <div className="card narrow">
        <h2 className="accent">Set Your New Password</h2>
        <p className="muted">Use at least 8 characters, including an uppercase letter and a digit.</p>

        {error ? <div role="alert" className="error">{error}</div> : null}

        <form className="stack" onSubmit={onSubmit}>
          <label className="field">
            <span>Email</span>
            <input value={reset.email} readOnly />
          </label>

          <label className="field">
            <span>New Password</span>
            <input
              type="password"
              autoComplete="new-password"
              value={form.password}
              onChange={(e) => update("password")(e.target.value)}
              required
              disabled={isLoading}
            />
          </label>

          <label className="field">
            <span>Confirm Password</span>
            <input
              type="password"
              autoComplete="new-password"
              value={form.confirm_password}
              onChange={(e) => update("confirm_password")(e.target.value)}
              required
              disabled={isLoading}
            />
          </label>

          <button className="primary full" type="submit" disabled={isLoading}>
            {isLoading ? "Resetting..." : "Reset Password"}
          </button>
        </form>
        {!isLoading && (
          <div className="footer-links">
            <Link to="/donor/otp-validation">Enter a different code</Link>
            {" · "}
            <Link to="/donor/forgot-password" onClick={() => setReset(null)}>Request a new code</Link>
          </div>
        )}
      </div>
    </main>
  );
}
