import { Link, useLocation, useNavigate } from "react-router-dom";

export default function NewDonorRegistrationConfirmation() {
  const navigate = useNavigate();
  const { state } = useLocation();
  const confirmed = state?.registrationCompleted === true;

  return (
    <main id="main-content" tabIndex={-1} className="center" style={{ minHeight: "100vh", flexDirection: "column", gap: "16px" }}>
      <div className="card" style={{ maxWidth: "480px", textAlign: "center", padding: "40px 32px" }}>
        {confirmed && <div aria-hidden="true" style={{ fontSize: "4rem", marginBottom: "12px" }}>🎉</div>}
        <h1 className="accent">{confirmed ? "Registration Successful!" : "Donor registration"}</h1>
        <p style={{ color: "#555", marginBottom: "8px" }}>
          {confirmed ? "Your LifeConnect donor account was created." : "This page has no confirmed registration. Sign in if you already have an account."}
        </p>
        {!confirmed && <p className="footer-links"><Link to="/donor/register">Start donor registration</Link></p>}
        {confirmed && <p style={{ marginBottom: "24px" }}>You can now sign in to your donor dashboard.</p>}
        <button
          className="primary"
          style={{ padding: "12px 32px", borderRadius: "10px" }}
          onClick={() => navigate("/donor/login")}
        >
          Go to Login
        </button>
      </div>
    </main>
  );
}
