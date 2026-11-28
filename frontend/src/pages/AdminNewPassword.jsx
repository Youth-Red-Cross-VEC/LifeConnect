import { useRef, useState } from "react";
import { Link, Navigate, useNavigate, useOutletContext } from "react-router-dom";
import { api, clearSession, getUserType } from "../services/api";
import { connectionErrorText, errorText } from "../services/errors";
import { newPasswordError } from "../services/formValidation";

const AdminNewPassword = () => {
  const [form, setForm] = useState({ password: "", confirmpassword: "" });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const submitting = useRef(false);
  const navigate = useNavigate();
  const { reset, setReset } = useOutletContext();

  if (!reset?.email || !reset.otp) {
    return <Navigate to="/admin/forgot-password" replace state={{ restartReset: true }} />;
  }

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting.current) return;
    setError("");
    if (!form.password || !form.confirmpassword) {
      setError("Both fields are required");
      return;
    }
    if (form.password !== form.confirmpassword) {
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
      const res = await api.adminNewPassword({ email: reset.email, otp: reset.otp, new_password: form.password });
      if (typeof res?.message === "string" && res.message && !res.detail && !res.error) {
        if (getUserType() === "admin") clearSession();
        navigate("/admin/login", { replace: true, state: { passwordReset: true } });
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

  return (
    <main id="main-content" tabIndex={-1} className="center">
      <div className="card narrow">
        <h2 className="title">Set Your New Password</h2>
        <p className="muted">Use at least 8 characters, including an uppercase letter and a digit.</p>

        {error ? <div role="alert" className="error">{error}</div> : null}

        <form className="stack" onSubmit={handleSubmit}>
          <label className="field">
            <span>Email</span>
            <input value={reset.email} readOnly />
          </label>

          <label className="field">
            <span>Enter Your New Password</span>
            <input
              type="password"
              autoComplete="new-password"
              name="password"
              value={form.password}
              onChange={handleChange}
              required
              disabled={isLoading}
            />
          </label>

          <label className="field">
            <span>Confirm Your New Password</span>
            <input
              type="password"
              autoComplete="new-password"
              name="confirmpassword"
              value={form.confirmpassword}
              onChange={handleChange}
              required
              disabled={isLoading}
            />
          </label>

          <button type="submit" className="primary full" disabled={isLoading}>
            {isLoading ? "Resetting..." : "Reset Password"}
          </button>
        </form>
        {!isLoading && (
          <div className="footer-links">
            <Link to="/admin/otp-verification">Enter a different code</Link>
            {" · "}
            <Link to="/admin/forgot-password" onClick={() => setReset(null)}>Request a new code</Link>
          </div>
        )}
      </div>
    </main>
  );
};

export default AdminNewPassword;
