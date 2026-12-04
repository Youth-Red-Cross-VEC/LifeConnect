import { connectionErrorText, errorText } from "../services/errors";
import { passwordLengthError } from "../services/formValidation";
import { loginDestination } from "../services/loginDestination";
import { useState, useCallback, useRef } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useGoogleReCaptcha } from "react-google-recaptcha-v3";
import { api, logout, logoutPending as hasPendingLogout, setToken, setUserType, setUserId, setUsername } from "../services/api";

const recaptchaConfigured = Boolean(import.meta.env.VITE_RECAPTCHA_SITE_KEY);

const AdminLogin = () => {
  const [form, setForm] = useState({
    email: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [logoutPending, setLogoutPending] = useState(false);
  const submitting = useRef(false);
  const { executeRecaptcha } = useGoogleReCaptcha();
  const navigate = useNavigate();
  const { state, search } = useLocation();
  const reason = new URLSearchParams(search).get("reason");

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = useCallback(async (e) => {
    e.preventDefault();
    if (submitting.current) return;
    setError("");
    const passwordError = passwordLengthError(form.password);
    if (passwordError) {
      setError(passwordError);
      return;
    }
    if (recaptchaConfigured && !executeRecaptcha) {
      setError("reCAPTCHA not ready. Please wait and try again.");
      return;
    }
    submitting.current = true;
    setIsLoading(true);
    try {
      const token = recaptchaConfigured ? await executeRecaptcha("admin_login") : undefined;
      const res = await api.adminLogin({
        email: form.email,
        password: form.password,
        recaptcha_token: token,
      });
      if (res && res.access_token) {
        setToken(res.access_token);
        setUserType("admin");
        setUserId(res.user_id || "");
        setUsername(res.username || "Admin");
        navigate(loginDestination(state?.from, "admin"), { replace: true });
      } else {
        setError(errorText(res, "Invalid credentials"));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Could not sign in. Check your connection and try again."));
    } finally {
      submitting.current = false;
      setIsLoading(false);
    }
  }, [executeRecaptcha, form, navigate, state]);

  async function retryLogout() {
    if (submitting.current) return;
    submitting.current = true;
    setLogoutPending(true);
    try {
      await logout();
      navigate("/admin/login", { replace: true, state: { loggedOut: true } });
    } catch {
      // Keep the unconfirmed sign-out notice and let the user retry explicitly.
    } finally {
      submitting.current = false;
      setLogoutPending(false);
    }
  }

  return (
    <main id="main-content" tabIndex={-1} className="admin-login-wrapper">
      <style>{`
        .admin-login-wrapper {
          font-family: Arial, Helvetica, sans-serif;
          min-height: max(100svh, 650px);
          width: 100%;
          justify-content: flex-end;
          align-items: flex-end;
          display: flex;
          background-color: #f8f8f8;
          color: #333;
          position: relative;
          overflow: hidden;
          margin: 0;
          padding: 0;
        }

        /* Navbar styling for smaller screens */
        .admin-login-wrapper .navbar {
          display: none;
          width: 100%;
          background-color: #b30001;
          padding: 10px;
          position: fixed;
          top: 0;
          left: 0;
          z-index: 1000;
          justify-content: space-between;
          align-items: center;
        }

        .admin-login-wrapper .navbar-logo {
          color: white;
          font-size: 1.5rem;
          font-weight: bold;
        }

        .admin-login-wrapper .navbar-buttons {
          display: flex;
          gap: 10px;
        }

        .admin-login-wrapper .navbar-btn {
          color: #b30001;
          background-color: white;
          padding: 10px 15px;
          border-radius: 15px;
          text-decoration: none;
          font-weight: bold;
        }

        .admin-login-wrapper .navbar-btn:hover {
          background-color: #BF0001;
          color: white;
        }

        /* Styling for the login form container */
        .admin-login-wrapper .container {
          width: 350px;
          padding: 20px;
          border-radius: 10px;
          background-color: #fff;
          box-shadow: 0 0 10px rgba(163, 131, 131, 0.733);
          text-align: center;
          position: absolute;
          bottom: 60px;
          right: 250px;
          z-index: 2;
        }

        /* Form styling */
        .admin-login-wrapper form {
          display: flex;
          flex-direction: column;
        }

        /* Label and input styling */
        .admin-login-wrapper label,
        .admin-login-wrapper input {
          text-align: left;
          margin-bottom: 8px;
          font-weight: bolder;
        }

        .admin-login-wrapper input {
          width: 100%;
          padding: 8px;
          margin-bottom: 5px;
          border: 2px solid #b30001;
          border-radius: 10px;
          margin-top: 3px;
        }

        /* Header styling */
        .admin-login-wrapper h2 {
          padding: 10px;
          margin-bottom: 10px;
          color: #b30001;
          font-weight: bolder;
        }

        /* Button styling */
        .admin-login-wrapper button {
          padding: 10px;
          border: none;
          border-radius: 10px;
          cursor: pointer;
          background-color: #b30001;
          color: white;
          font-size: medium;
          font-weight: bold;
        }

        /* Link styling */
        .admin-login-wrapper a {
          color: #b30001;
          text-decoration: none;
          margin: 0 5px;
          display: inline-block;
          font-size: medium;
          font-weight: bold;
        }

        .admin-login-wrapper a:hover {
          text-decoration: underline;
        }

        /* Styling for return button */
        .admin-login-wrapper .top-right-btn {
          position: absolute;
          top: 20px;
          right: 20px;
          padding: 10px;
          background-color: #b30001;
          border: none;
          border-radius: 10px;
          cursor: pointer;
          z-index: 5;
        }

        .admin-login-wrapper a.top-right-btn {
          color: white;
        }

        /* Styling for the background circular shape */
        .admin-login-wrapper .container::before {
          content: "";
          position: absolute;
          height: 1500px;
          width: 1500px;
          top: -10%;
          right: 48%;
          background-image: linear-gradient(-40deg, #b30001, #b30001);
          transform: translate(-20%, -60%);
          border-radius: 50%;
          z-index: -1;
        }

        /* Styling for the red-shape content section */
        .admin-login-wrapper .red-shape-content {
          position: absolute;
          top: 10%;
          left: 5%;
          color: white;
          text-align: left;
          z-index: 10;
          width: 480px;
          padding: 10px;
        }

        .admin-login-wrapper .red-shape-content h3 {
          font-weight: 600;
          line-height: 1.2;
          font-size: 1.8rem;
          margin-bottom: 10px;
          text-align: left;
        }

        .admin-login-wrapper .red-shape-content p {
          font-size: 1rem;
          line-height: 1.5;
          text-align: left;
          margin-bottom: 15px;
          color: #ffe9e9;
        }

        .admin-login-wrapper .red-shape-content .signup-btn {
          display: inline-block;
          margin-top: 10px;
          padding: 10px 20px;
          background-color: white;
          color: #b30001;
          font-weight: bold;
          font-size: 1rem;
          border-radius: 15px;
          cursor: pointer;
          transition: 0.3s;
          text-decoration: none;
        }

        .admin-login-wrapper .red-shape-content .signup-btn:hover {
          background-color: #0a0909;
          color: white;
        }

        .admin-login-wrapper .red-shape-content .image {
          width: 100%;
          max-width: 250px;
          margin: 20px 0 0 0;
          display: block;
          border-radius: 10px;
          box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
        }

        .admin-login-wrapper .error-alert {
          background-color: #f8d7da;
          color: #721c24;
          padding: 10px;
          border-radius: 5px;
          margin-bottom: 15px;
          font-weight: bold;
          text-align: center;
        }

        /* reCAPTCHA v3 badge is injected by Google automatically */

        /* Responsive Design */
        @media (max-width: 768px) {
          .admin-login-wrapper {
            flex-direction: column;
            justify-content: center;
            align-items: center;
            overflow-x: hidden;
            overflow-y: auto;
            padding: 80px 20px 20px 20px;
          }

          .admin-login-wrapper .navbar {
            display: flex;
          }

          .admin-login-wrapper .container {
            width: 90%;
            bottom: auto;
            margin: 20px auto;
            z-index: 2;
            position: relative;
            padding: 20px;
            box-shadow: none;
            left: 0;
            right: 0;
          }

          .admin-login-wrapper .container::before {
            content: none;
          }

          .admin-login-wrapper .red-shape-content {
            display: none;
          }

          .admin-login-wrapper .top-right-btn {
            display: none;
          }
        }

        @media (min-width: 769px) and (max-width: 1024px) {
          .admin-login-wrapper .navbar {
            display: none;
          }

          .admin-login-wrapper .container {
            width: min(43%, 350px);
            bottom: auto;
            top: 18%;
            right: 5%;
          }

          .admin-login-wrapper .container::before {
            height: 1200px;
            width: 1200px;
            top: -10%;
            right: 25%;
            transform: translate(-20%, -60%);
          }

          .admin-login-wrapper .red-shape-content {
            width: min(42%, 380px);
            left: 5%;
            top: 16%;
            text-align: center;
            transform: none;
          }

          .admin-login-wrapper .red-shape-content h3,
          .admin-login-wrapper .red-shape-content p {
            text-align: center;
            margin: 0 auto;
          }

          .admin-login-wrapper .red-shape-content .image {
            max-width: 300px;
            margin: 20px auto 0 auto;
          }
        }

        @media (min-width: 1025px) {
          .admin-login-wrapper .navbar {
            display: none;
          }

          .admin-login-wrapper .container {
            width: 350px;
            bottom: auto;
            top: 20%;
            right: 250px;
          }

          .admin-login-wrapper .container::before {
            height: 1500px;
            width: 1500px;
            top: -10%;
            right: 48%;
            transform: translate(-20%, -60%);
          }

          .admin-login-wrapper .red-shape-content {
            width: 430px;
            left: 5%;
            top: 10%;
            text-align: center;
            transform: none;
          }

          .admin-login-wrapper .red-shape-content h3,
          .admin-login-wrapper .red-shape-content p {
            text-align: center;
            margin: 0 auto;
          }

          .admin-login-wrapper .red-shape-content .image {
            margin: 20px auto 0 auto;
          }
        }
      `}</style>

      {/* Navbar for smaller screens */}
      <nav className="navbar">
        <div className="navbar-logo">Life Connect</div>
        <div className="navbar-buttons">
          <a href="/admin/signup" className="navbar-btn">Sign Up</a>
          <a href="/" className="navbar-btn">Home</a>
        </div>
      </nav>

      {/* Section for new user introduction and sign-up information */}
      <div className="red-shape-content">
        <h3>New here?</h3>
        <p>
          &quot;Join our esteemed community of lifesavers and make a significant
          impact. By signing up as an admin, you become the backbone of a
          life-saving mission, ensuring every donation reaches those who need it
          most&quot;.
          <br />
          <br />
          <b>Click here to sign up and start making a difference.</b>
        </p>
        <a href="/admin/signup" className="signup-btn">Sign Up</a>
        <img
          src="/images/adminLogin/img5.png"
          className="image"
          alt="Illustration for new users"
        />
      </div>

      {/* Form Container */}
      <div className="container">
        {error && <div role="alert" className="error-alert">{error}</div>}
        {(reason === "logout-unconfirmed" || hasPendingLogout()) && <>
          <p role="alert">Local sign-in details were cleared, but server sign-out could not be confirmed.</p>
          <button type="button" className="ghost-btn" disabled={logoutPending || isLoading} onClick={retryLogout}>
            {logoutPending ? "Signing out..." : "Retry sign-out"}
          </button>
        </>}
        {state?.loggedOut && <p role="status">Signed out successfully.</p>}
        {reason === "session-expired" && <p role="status">Your session has expired. Please sign in again.</p>}
        {state?.passwordReset && <p role="status">Password reset successful. Sign in with your new password.</p>}
        {state?.registered && <p role="status">Account created. Sign in with your administrator credentials.</p>}
        {state?.permissionsChanged && <p role="status">Your account permissions changed. Please sign in again.</p>}

        <h2>Admin Login</h2>
        <form onSubmit={handleSubmit}>
          <label htmlFor="email">Email:</label>
          <input
            type="email"
            autoComplete="username"
            maxLength={100}
            id="email"
            name="email"
            value={form.email}
            onChange={handleChange}
            required
            disabled={isLoading || logoutPending}
          />

          <label htmlFor="password">Password:</label>
          <input
            type="password"
            autoComplete="current-password"
            id="password"
            name="password"
            value={form.password}
            onChange={handleChange}
            required
            disabled={isLoading || logoutPending}
          />

          <button type="submit" disabled={isLoading || logoutPending}>
            {isLoading ? "Logging in..." : "Login"}
          </button>
        </form>
        <br />
        <a href="/admin/forgot-password" id="fp">Forget Password</a>
      </div>

      <a className="top-right-btn" href="/">Return to Home Page</a>
    </main>
  );
};

export default AdminLogin;
