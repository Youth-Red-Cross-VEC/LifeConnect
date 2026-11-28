import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, getUserId, logout, setUsername } from "../services/api";
import { connectionErrorText, errorText } from "../services/errors";
import { phoneError, postalCodeError } from "../services/formValidation";
import { editableProfile, profileChanges } from "../services/donorProfile";

export default function DonorDashboard({ details = {} }) {
  const [form, setForm] = useState({
    id: details.id ?? "",
    name: details.name ?? "",
    is_available: details.is_available ?? false,
    email: details.email ?? "",
    blood_group: details.blood_group ?? "",
    last_donated_date: details.last_donated_date ?? "",
    active_status: details.active_status ?? "",
    number_of_times_donated: details.number_of_times_donated ?? "",
    last_login_date: details.last_login_date ?? "",
    first_name: details.first_name ?? "",
    last_name: details.last_name ?? "",
    age: details.age ?? "",
    contact_number: details.contact_number ?? "",
    date_of_birth: details.date_of_birth ?? "",
    marital_status: details.marital_status ?? "",
    secondary_contact_number: details.secondary_contact_number ?? "",
    address: details.address ?? "",
    city: details.city ?? "",
    state: details.state ?? "",
    country: details.country ?? "",
    pincode: details.pincode ?? "",
    disease_name: details.disease_name ?? "",
    disease_description: details.disease_description ?? "",
  });

  const [saving, setSaving] = useState(false);
  const submitting = useRef(false);
  const signingOut = useRef(false);
  const [logoutPending, setLogoutPending] = useState(false);
  const savedProfile = useRef(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [reloadCount, setReloadCount] = useState(0);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const navigate = useNavigate();

  // Revokes the refresh token on the server, then clears the browser session. The access token already
  // issued stays valid until it expires (ACCESS_TOKEN_EXPIRE_MINUTES), so log out on shared computers.
  const handleLogout = async () => {
    if (signingOut.current || submitting.current) return;
    signingOut.current = true;
    setLogoutPending(true);
    try {
      await logout();
    } catch {
      navigate("/donor/login", { replace: true, state: { logoutFailed: true } });
      return;
    }
    navigate("/donor/login", { replace: true, state: { loggedOut: true } });
  };

  // Load the logged-in donor's real record so the form shows (and saves) real data.
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    api.getDonorById(getUserId(), "/donor/login", signal).then((d) => {
      if (signal.aborted) return;
      if (!d?.id) {
        setLoadError(errorText(d, "Unable to load your profile. Please retry."));
        return;
      }
      setForm((prev) => ({
        ...prev,
        id: d.id,
        name: d.name ?? "",
        is_available: editableProfile(d).is_available,
        email: d.email ?? "",
        blood_group: d.blood_group ?? "",
        last_donated_date: d.last_donated_date ?? "",
        active_status: d.active_status ?? "",
        number_of_times_donated: d.number_of_times_donated ?? "",
        last_login_date: d.last_login_date ?? "",
        first_name: d.personal_details?.first_name ?? "",
        last_name: d.personal_details?.last_name ?? "",
        age: d.personal_details?.age ?? "",
        contact_number: d.personal_details?.contact_number ?? "",
        date_of_birth: d.personal_details?.date_of_birth ?? "",
        marital_status: d.personal_details?.marital_status ?? "",
        secondary_contact_number: d.personal_details?.secondary_contact_number ?? "",
        address: d.address?.address ?? "",
        city: d.address?.city ?? "",
        state: d.address?.state ?? "",
        country: d.address?.country ?? "",
        pincode: d.address?.pincode ?? "",
      }));
      savedProfile.current = editableProfile(d);
      setLoadError("");
    }).catch((error) => {
      if (!signal.aborted) setLoadError(connectionErrorText(error, "Unable to load your profile. Please retry."));
    }).finally(() => {
      if (!signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [reloadCount]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setSuccess("");
    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting.current || signingOut.current || loading || loadError) return;
    submitting.current = true;
    setError("");
    setSuccess("");
    setSaving(true);

    try {
      const payload = profileChanges(form, savedProfile.current);
      if (!Object.keys(payload).length) {
        setSuccess("No changes to save.");
        return;
      }
      const contactError = payload.contact_number ? phoneError(payload.contact_number) : "";
      const postalError = payload.pincode ? postalCodeError(payload.pincode) : "";
      if (contactError || postalError) {
        setError(contactError ? `Contact number: ${contactError}` : `Pincode: ${postalError}`);
        return;
      }
      const res = await api.modifyDonorDetails(getUserId(), payload);
      if (res?.id) {
        savedProfile.current = editableProfile(res);
        setForm((prev) => ({
          ...prev, ...savedProfile.current,
          number_of_times_donated: res.number_of_times_donated,
          last_donated_date: res.last_donated_date ?? "",
        }));
        // A save may finish after sign-out or after another account signs in.
        if (getUserId() === res.id) setUsername(res.name);
        setSuccess("Details updated successfully!");
      } else {
        setError(errorText(res, "Failed to save changes. Please try again."));
      }
    } catch (error) {
      setError(connectionErrorText(error, "Could not confirm your changes. Check your connection before retrying."));
    } finally {
      submitting.current = false;
      setSaving(false);
    }
  };

  return (
    <main id="main-content" tabIndex={-1} className="donor-dashboard-wrapper">
      <style>{`
        .donor-dashboard-wrapper {
          margin: 0;
          padding: 0;
          font-family: 'Poppins', sans-serif;
          background-color: #f8f8f8;
          min-height: 100vh;
          width: 100vw;
          box-sizing: border-box;
          color: #333;
        }

        /* Header Styles */
        .donor-dashboard-wrapper .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          background-color: #8b0000;
          color: #fff;
          padding: 10px 20px;
          box-shadow: 0px 2px 5px rgba(0, 0, 0, 0.2);
          width: 100%;
          box-sizing: border-box;
          border-radius: 0px;
        }

        .donor-dashboard-wrapper .header h1 {
          margin: 0;
          font-family: "Georgia", serif;
          font-size: 2rem;
          font-weight: bold;
          color: whitesmoke;
        }

        .donor-dashboard-wrapper .header a {
          text-decoration: none;
          color: #f4f4f4;
        }

        .donor-dashboard-wrapper .header button {
          background-color: #fff;
          color: #8b0000;
          font-weight: bold;
          border: none;
          padding: 8px 16px;
          font-size: 1rem;
          border-radius: 4px;
          cursor: pointer;
          box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
          width: 150px;
          margin: 0;
        }

        .donor-dashboard-wrapper .header button:hover {
          background-color: #f2f2f2;
        }

        .donor-dashboard-wrapper h1.page-title {
          text-align: center;
          color: #b30001;
          margin-top: 20px;
          font-size: 2.5rem;
          font-weight: bold;
        }

        /* Form Container */
        .donor-dashboard-wrapper form {
          max-width: 1000px;
          margin: 20px auto;
          padding: 20px;
          background-color: #ffffff;
          border-radius: 20px;
          box-shadow: 0 4px 8px rgba(0, 0, 0, 0.15);
        }

        /* Fieldsets */
        .donor-dashboard-wrapper fieldset {
          margin-bottom: 20px;
          border: 1px solid #b30001;
          padding: 15px;
          border-radius: 20px;
          text-align: left;
        }

        .donor-dashboard-wrapper legend {
          font-weight: bold;
          color: #b30001;
          padding: 0 10px;
          font-size: 1.1rem;
        }

        /* Labels and Inputs */
        .donor-dashboard-wrapper label {
          display: block;
          font-weight: 600;
          margin-bottom: 5px;
          margin-top: 10px;
        }

        .donor-dashboard-wrapper input[type="text"],
        .donor-dashboard-wrapper input[type="email"],
        .donor-dashboard-wrapper input[type="tel"],
        .donor-dashboard-wrapper input[type="number"],
        .donor-dashboard-wrapper input[type="date"],
        .donor-dashboard-wrapper select {
          width: 100%;
          box-sizing: border-box;
          padding: 8px;
          margin: 8px 0;
          font-size: 14px;
          border: 1px solid #ccc;
          border-radius: 4px;
          font-family: 'Poppins', sans-serif;
        }

        .donor-dashboard-wrapper input[readonly] {
          background-color: #f0f0f0;
          cursor: not-allowed;
          color: #555;
        }

        /* Submit Button */
        .donor-dashboard-wrapper .submit-btn {
          width: 50%;
          padding: 10px 15px;
          margin: 20px auto;
          background-color: #b30001;
          color: whitesmoke;
          border: none;
          border-radius: 4px;
          font-size: 1rem;
          cursor: pointer;
          transition: background-color 0.3s ease;
          display: block;
          font-weight: bold;
        }

        .donor-dashboard-wrapper .submit-btn:hover:not(:disabled) {
          background-color: #9f2c2c;
        }

        .donor-dashboard-wrapper .submit-btn:disabled {
          opacity: 0.6;
          cursor: not-allowed;
        }

        .donor-dashboard-wrapper a.return-link {
          text-align: center;
          display: block;
          margin-top: 15px;
          margin-bottom: 30px;
          color: #b30001;
          text-decoration: none;
          font-weight: bold;
        }

        .donor-dashboard-wrapper a.return-link:hover {
          text-decoration: underline;
        }

        .donor-dashboard-wrapper .alert-error {
          background-color: #f8d7da;
          color: #721c24;
          padding: 12px;
          border-radius: 8px;
          margin-bottom: 20px;
          border: 1px solid #f5c6cb;
          font-weight: bold;
          text-align: center;
        }

        .donor-dashboard-wrapper .alert-success {
          background-color: #d4edda;
          color: #155724;
          padding: 12px;
          border-radius: 8px;
          margin-bottom: 20px;
          border: 1px solid #c3e6cb;
          font-weight: bold;
          text-align: center;
        }

        .donor-dashboard-wrapper .readonly-note {
          color: #555;
          font-size: 13px;
          font-style: italic;
          margin-top: -4px;
          margin-bottom: 6px;
          font-weight: normal;
        }

        @media (max-width: 768px) {
          .donor-dashboard-wrapper .header {
            flex-direction: column;
            height: auto;
            padding: 10px;
          }

          .donor-dashboard-wrapper .header button {
            text-align: center;
            margin-top: 10px;
            font-size: 12px;
            padding: 8px 16px;
            width: 100%;
          }

          .donor-dashboard-wrapper .header h1 {
            font-size: 24px;
          }

          .donor-dashboard-wrapper h1.page-title {
            font-size: 2rem;
          }

          .donor-dashboard-wrapper form {
            margin: 10px;
            padding: 15px;
          }

          .donor-dashboard-wrapper fieldset {
            padding: 10px;
            border-radius: 10px;
          }

          .donor-dashboard-wrapper label {
            font-size: 14px;
          }

          .donor-dashboard-wrapper .submit-btn {
            width: 100%;
          }
        }
      `}</style>

      {/* Header Section */}
      <div className="header">
        <a href="/">
          <h1>LifeConnect</h1>
        </a>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <button onClick={() => navigate("/")}>Back to Home</button>
          <Link to="/donor/privacy">Account privacy</Link>
          <button type="button" disabled={logoutPending || saving} onClick={handleLogout}>{logoutPending ? "Signing out..." : "Log out"}</button>
        </div>
      </div>

      <h1 className="page-title">Donor Dashboard</h1>
      {loading && <p role="status">Loading your profile...</p>}
      {loadError && <div role="alert">{loadError}
        <button type="button" onClick={() => { setLoading(true); setLoadError(""); setReloadCount(n => n + 1); }}>Retry profile</button>
      </div>}

      <form onSubmit={handleSubmit} hidden={loading || Boolean(loadError)} inert={logoutPending} aria-busy={saving}>
        {error && <div role="alert" className="alert-error">{error}</div>}
        {success && <div role="status" className="alert-success">{success}</div>}

        {/* Section 1: Donor Details */}
        <fieldset>
          <legend>Donor Details</legend>

          <label htmlFor="id">Donor ID:</label>
          <p className="readonly-note">Read-only — assigned by the system</p>
          <input type="text" id="id" name="id" value={form.id} readOnly />

          <label htmlFor="email">Email:</label>
          <p className="readonly-note">Read-only — contact support to change</p>
          <input type="email" id="email" name="email" value={form.email} readOnly />

          <label htmlFor="name">Display Name:</label>
          <input type="text" id="name" name="name" value={form.name} onChange={handleChange}
            required minLength={2} maxLength={100} disabled={saving} />

          <label htmlFor="blood_group">Blood Group:</label>
          <input
            type="text"
            id="blood_group"
            name="blood_group"
            value={form.blood_group}
            readOnly
          />
          <p className="readonly-note">Blood group cannot be changed here. Contact LifeConnect to correct a record.</p>

          <label htmlFor="is_available">
            <input type="checkbox" id="is_available" name="is_available" checked={form.is_available}
              onChange={handleChange} disabled={saving} /> Available for donation notifications
          </label>
          <p className="readonly-note">Matching also checks your account status and donation cooldown. Availability does not confirm medical eligibility.</p>

          <label htmlFor="last_donated_date">Last Donated Date:</label>
          <input
            type="text"
            id="last_donated_date"
            name="last_donated_date"
            value={form.last_donated_date}
            placeholder="No donation recorded"
            readOnly
          />

          <label htmlFor="active_status">Active Status:</label>
          <input
            type="text"
            id="active_status"
            name="active_status"
            value={form.active_status}
            readOnly
          />

          <label htmlFor="number_of_times_donated">Times Donated:</label>
          <input
            type="text"
            id="number_of_times_donated"
            name="number_of_times_donated"
            value={form.number_of_times_donated}
            readOnly
          />

          <label htmlFor="last_login_date">Last Login Date:</label>
          <input
            type="text"
            id="last_login_date"
            name="last_login_date"
            value={form.last_login_date}
            readOnly
          />
        </fieldset>

        {/* Section 2: Personal Details */}
        <fieldset>
          <legend>Personal Details</legend>
          <p className="readonly-note">You can update your contact number here. Other personal records require assistance from the LifeConnect team.</p>

          <label htmlFor="first_name">First Name:</label>
          <input
            type="text"
            id="first_name"
            name="first_name"
            value={form.first_name}
            readOnly
          />

          <label htmlFor="last_name">Last Name:</label>
          <input
            type="text"
            id="last_name"
            name="last_name"
            value={form.last_name}
            readOnly
          />

          <label htmlFor="age">Age:</label>
          <input
            type="number"
            id="age"
            name="age"
            value={form.age}
            readOnly
          />

          <label htmlFor="contact_number">Contact Number:</label>
          <input
            type="tel"
            id="contact_number"
            name="contact_number"
            value={form.contact_number}
            onChange={handleChange}
            required
            maxLength={48}
            title="Use 10 to 15 digits, with optional +, spaces, parentheses or hyphens"
            disabled={saving}
          />

          <label htmlFor="date_of_birth">Date of Birth:</label>
          <input
            type="date"
            id="date_of_birth"
            name="date_of_birth"
            value={form.date_of_birth}
            readOnly
          />

          <label htmlFor="marital_status">Marital Status:</label>
          <input id="marital_status" value={form.marital_status} readOnly />

          <label htmlFor="secondary_contact_number">Secondary Contact Number:</label>
          <input
            type="tel"
            id="secondary_contact_number"
            name="secondary_contact_number"
            value={form.secondary_contact_number}
            readOnly
          />
        </fieldset>

        {/* Section 3: Address Details */}
        <fieldset>
          <legend>Address Details</legend>

          <label htmlFor="address">Address:</label>
          <input
            type="text"
            id="address"
            name="address"
            value={form.address}
            onChange={handleChange}
            required
            minLength={5}
            maxLength={200}
            disabled={saving}
          />

          <label htmlFor="city">City:</label>
          <input
            type="text"
            id="city"
            name="city"
            value={form.city}
            onChange={handleChange}
            required
            minLength={1}
            maxLength={45}
            disabled={saving}
          />

          <label htmlFor="state">State:</label>
          <input
            type="text"
            id="state"
            name="state"
            value={form.state}
            onChange={handleChange}
            required
            minLength={1}
            maxLength={45}
            disabled={saving}
          />

          <label htmlFor="country">Country:</label>
          <input
            type="text"
            id="country"
            name="country"
            value={form.country}
            readOnly
          />

          <label htmlFor="pincode">Pincode:</label>
          <input
            type="text"
            id="pincode"
            name="pincode"
            value={form.pincode}
            onChange={handleChange}
            required
            minLength={5}
            maxLength={10}
            autoComplete="postal-code"
            disabled={saving}
          />
        </fieldset>

        <p className="readonly-note">Donation history shows the totals and latest donation recorded by LifeConnect. Contact the team about missing records or health information.</p>

        <button type="submit" className="submit-btn" disabled={saving}>
          {saving ? "Saving..." : "Update Details"}
        </button>
      </form>

      <a href="/" className="return-link">
        Return to Home Page
      </a>
    </main>
  );
}
