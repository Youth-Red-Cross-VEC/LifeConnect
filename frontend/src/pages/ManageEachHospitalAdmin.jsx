import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import AdminBase from "./AdminBase";
import AdminRecordForm from "../components/AdminRecordForm";
import { api } from "../services/api";
import { LoadError, unwrapData } from "../services/unwrap";
import { postalCodeError } from "../services/formValidation";

const fields = [
  { key: "id", label: "Hospital ID:", readOnly: true },
  { key: "hospital_name", label: "Hospital Name:", required: true, minLength: 2, maxLength: 100 },
  { key: "hospital_address", label: "Hospital Address:", type: "textarea", required: true, minLength: 5, maxLength: 200 },
  { key: "city", label: "City:", required: true, maxLength: 45 },
  { key: "state", label: "State:", required: true, maxLength: 45 },
  { key: "country", label: "Country:", readOnly: true },
  { key: "pincode", label: "Pincode:", required: true, minLength: 5, maxLength: 10, validate: postalCodeError },
  { key: "branch", label: "Branch:", nullable: true, maxLength: 45 },
  { key: "landmark", label: "Landmark:", nullable: true, maxLength: 100 },
];
export default function ManageEachHospitalAdmin() {
  const [params] = useSearchParams();
  const id = params.get("id");
  const load = useCallback(async (signal) => {
    if (!id) throw new LoadError("Select a hospital from the hospital list.");
    return unwrapData(await api.getHospital(id, signal), "Unable to load this hospital.");
  }, [id]);
  return <AdminBase active="hospitals">
      <style>{`
        .manage-hospital-page {
          font-family: Arial, sans-serif;
          background-color: #f4f9ff;
        }

        .manage-hospital-page h2 {
          text-align: center;
          color: #003366;
          margin-top: 20px;
          font-size: 2rem;
        }

        .manage-hospital-form {
          max-width: 800px;
          margin: 20px auto;
          background: #fff;
          padding: 20px;
          border-radius: 8px;
          box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
        }

        .manage-hospital-form label {
          display: block;
          font-weight: bold;
          margin-bottom: 5px;
          color: #003366;
        }

        .manage-hospital-form input,
        .manage-hospital-form textarea {
          width: 100%;
          padding: 8px;
          margin-bottom: 15px;
          border: 1px solid #ccc;
          border-radius: 4px;
          font-size: 14px;
          background: #f9f9f9;
          box-sizing: border-box;
        }

        .manage-hospital-form input[readonly] {
          background: #e9e9e9;
          cursor: not-allowed;
        }

        .manage-hospital-form .form-actions {
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          margin-top: 10px;
        }

        .manage-hospital-form button[type="submit"] {
          background-color: #003366;
          color: white;
          border: none;
          padding: 10px 15px;
          font-size: 16px;
          border-radius: 4px;
          cursor: pointer;
          transition: background-color 0.3s;
        }

        .manage-hospital-form button[type="submit"]:hover { background-color: #00509e; }

        .manage-hospital-form .back-link {
          display: inline-block;
          background-color: #6c757d;
          color: white;
          padding: 10px 15px;
          font-size: 16px;
          border-radius: 4px;
          text-decoration: none;
          transition: background-color 0.3s;
        }

        .manage-hospital-form .back-link:hover { background-color: #5a6268; }
      `}</style>
    <div className="manage-hospital-page">
      <AdminRecordForm key={id} title="Hospital Details" containerClass="manage-hospital-form" load={load}
        save={api.updateHospital} fields={fields} backTo="/admin/hospitals/all" />
    </div>
  </AdminBase>;
}
