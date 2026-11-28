import { useRef, useState } from "react";
import { useLocation, useNavigate, useOutletContext } from "react-router-dom";
import { api } from "../services/api";
import { connectionErrorText, errorText } from "../services/errors";

const AdminForgetPassword = () => {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const submitting = useRef(false);
  const navigate = useNavigate();
  const { state } = useLocation();
  const { setReset } = useOutletContext();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting.current) return;
    setError("");
    setReset(null);
    submitting.current = true;
    setIsLoading(true);
    try {
      const address = email.trim();
      const res = await api.adminForgotPassword({ email: address });
      if (typeof res?.message === "string" && res.message && !res.detail && !res.error) {
        setReset({ email: address });
        navigate("/admin/otp-verification");
      } else {
        setError(errorText(res, "Unable to request a code. Check your email address and try again."));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Could not request a code. Check your connection and try again."));
    } finally {
      submitting.current = false;
      setIsLoading(false);
    }
  };

  return (
    <main id="main-content" tabIndex={-1} className="center" style={{ minHeight: "100vh" }}>
      <div className="card narrow" style={{ maxWidth: "420px", width: "100%" }}>
        <h2 className="title" style={{ color: "#bf0001", textAlign: "center" }}>
          Forgot Password
        </h2>
        <p className="muted" style={{ textAlign: "center", marginBottom: "20px" }}>
          Please enter your email address to receive a One-Time Password (OTP)
          for resetting your password.
        </p>

        {error || state?.restartReset ? (
          <div role="alert" className="error" style={{ marginBottom: "16px" }}>
            {error || "Request a new code to continue resetting your password."}
          </div>
        ) : null}

        <form className="stack" onSubmit={handleSubmit}>
          <label className="field">
            <span>Email Address</span>
            <input
              type="email"
              autoComplete="email"
              maxLength={100}
              id="admin-fp-email"
              name="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              disabled={isLoading}
              placeholder="Enter your registered email"
            />
          </label>

          <button className="primary full" type="submit" disabled={isLoading}>
            {isLoading ? "Sending OTP..." : "Send OTP"}
          </button>
        </form>

        <p className="muted" style={{ textAlign: "center", marginTop: "16px", fontSize: "0.9rem" }}>
          If the address is registered, check your inbox for a code.
        </p>

        <div className="footer-links" style={{ textAlign: "center", marginTop: "12px" }}>
          <a href="/admin/login">Back to Login</a>
        </div>
      </div>
    </main>
  );
};

export default AdminForgetPassword;
