import AdminBase from "./AdminBase";
import AdminRecordForm from "../components/AdminRecordForm";
import { api, getUserId, setUsername } from "../services/api";
import { unwrapData } from "../services/unwrap";
import { phoneError } from "../services/formValidation";

const loadProfile = async (signal) => unwrapData(await api.getAdminProfile(signal), "Unable to load your profile.");
const fields = [
  { key: "id", label: "Admin ID:", readOnly: true },
  { key: "username", label: "Name:", required: true, minLength: 2, maxLength: 45 },
  { key: "email", label: "Email:", readOnly: true, type: "email" },
  { key: "vec_registration_number", label: "VEC Registration Number:", readOnly: true },
  { key: "active_status", label: "Active Status:", readOnly: true },
  { key: "role", label: "Role:", readOnly: true },
  { key: "department", label: "Department:", maxLength: 50, readOnly: row => row.role !== "super_admin" },
  { key: "approved_donation_count", label: "Approved Requests:", readOnly: true },
  { key: "closed_requests_count", label: "Closed Requests:", readOnly: true },
  { key: "mobile_number", label: "Contact Number:", required: true, type: "tel", maxLength: 48, validate: value => phoneError(value, 16) },
  { key: "date_of_birth", label: "Date of Birth:", readOnly: true, type: "date" },
];
export default function AdminProfile() {
  return <AdminBase active="profile">
      <style>{`
        .profile-form-container {
          max-width: 800px;
          margin: 40px auto;
          padding: 30px;
          background-color: #fff;
          border-radius: 8px;
          box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }

        .profile-form-container h2 {
          text-align: center;
          color: #333;
          font-size: 2rem;
          margin-bottom: 30px;
        }

        .profile-form-container form {
          display: flex;
          flex-direction: column;
        }

        .profile-form-container label {
          font-size: 1rem;
          color: #333;
          margin-bottom: 8px;
          font-weight: bold;
        }

        .profile-form-container input {
          padding: 12px;
          font-size: 1rem;
          margin-bottom: 20px;
          border: 1px solid #ccc;
          border-radius: 4px;
          background-color: #f9f9f9;
          color: #333;
        }

        .profile-form-container input:focus {
          outline: none;
          border-color: #2980b9;
          box-shadow: 0 0 5px rgba(41, 128, 185, 0.6);
        }

        .profile-form-container button[type="submit"] {
          background-color: #2980b9;
          color: white;
          padding: 12px;
          border: none;
          border-radius: 4px;
          font-size: 1.1rem;
          cursor: pointer;
          transition: background-color 0.3s ease;
        }

        .profile-form-container button[type="submit"]:hover {
          background-color: #3498db;
        }
      `}</style>
    <AdminRecordForm title="Admin Profile" containerClass="profile-form-container" load={loadProfile}
      save={api.updateAdminDetails} fields={fields} backTo="/admin/dashboard"
      onSaved={row => { if (getUserId() === row.id) setUsername(row.username); }} />
  </AdminBase>;
}
