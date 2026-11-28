import { connectionErrorText, errorText } from "../services/errors";
import { postalCodeError } from "../services/formValidation";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import AdminBase from "./AdminBase";
import { api } from "../services/api";

export default function AddNewHospital() {
    const [formData, setFormData] = useState({
        hospital_name: "",
        hospital_address: "",
        city: "",
        state: "",
        country: "",
        pincode: "",
        branch: "",
        landmark: "",
    });

    const [submitting, setSubmitting] = useState(false);
    const inFlight = useRef(false);
    const [error, setError] = useState("");
    const navigate = useNavigate();

    const handleChange = (e) => {
        const { name, value } = e.target;
        setFormData((prev) => ({ ...prev, [name]: value }));
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (inFlight.current) return;
        const postalError = postalCodeError(formData.pincode);
        if (postalError) {
            setError(`Pincode: ${postalError}`);
            return;
        }
        inFlight.current = true;
        setError("");
        setSubmitting(true);
        try {
            const res = await api.addHospital(formData);
            if (res?.id) {
                navigate("/admin/hospitals/all", { replace: true, state: { hospitalAdded: true } });
            } else {
                setError(errorText(res, "Failed to add hospital. Please try again."));
            }
        } catch (error) {
            setError(connectionErrorText(error, "Could not confirm creation. Check the hospital list before trying again."));
        } finally {
            inFlight.current = false;
            setSubmitting(false);
        }
    };

    return (
        <AdminBase active="hospitals">
        <div className="page">
            <div className="center">
                <div className="card" style={{ maxWidth: "600px", width: "100%" }}>
                    <h2 className="title">Hospital Details</h2>

                    <form onSubmit={handleSubmit}>
                        {error && <div role="alert" className="error" style={{ marginBottom: "12px" }}>{error}</div>}
                        <fieldset className="stack" disabled={submitting}>
                            <label className="field">
                                <span>Hospital Name:</span>
                                <input
                                    type="text"
                                    name="hospital_name"
                                    maxLength={100}
                                    minLength={2}
                                    value={formData.hospital_name}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>Hospital Address:</span>
                                <input
                                    type="text"
                                    name="hospital_address"
                                    maxLength={200}
                                    minLength={5}
                                    value={formData.hospital_address}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>City:</span>
                                <input
                                    type="text"
                                    name="city"
                                    maxLength={45}
                                    minLength={1}
                                    value={formData.city}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>State:</span>
                                <input
                                    type="text"
                                    name="state"
                                    maxLength={45}
                                    minLength={1}
                                    value={formData.state}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>Country:</span>
                                <input
                                    type="text"
                                    name="country"
                                    maxLength={45}
                                    minLength={1}
                                    value={formData.country}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>Pincode:</span>
                                <input
                                    type="text"
                                    name="pincode"
                                    maxLength={10}
                                    minLength={5}
                                    value={formData.pincode}
                                    onChange={handleChange}
                                    required
                                />
                            </label>

                            <label className="field">
                                <span>Branch:</span>
                                <input
                                    type="text"
                                    name="branch"
                                    maxLength={45}
                                    value={formData.branch}
                                    onChange={handleChange}
                                />
                            </label>

                            <label className="field">
                                <span>Landmark:</span>
                                <input
                                    type="text"
                                    name="landmark"
                                    maxLength={100}
                                    value={formData.landmark}
                                    onChange={handleChange}
                                />
                            </label>

                            <button type="submit" className="primary full" disabled={submitting}>
                                {submitting ? "Adding Hospital..." : "Add Hospital"}
                            </button>
                        </fieldset>
                    </form>

                    <div className="actions" style={{ marginTop: "20px", justifyContent: "center", gap: "15px" }}>
                        <a
                            href="/admin/dashboard"
                            className="secondary"
                            style={{
                                textDecoration: "none",
                                padding: "10px 20px",
                                borderRadius: "5px",
                                display: "inline-block"
                            }}
                        >
                            Back To Dashboard
                        </a>
                        <a
                            href="/admin/hospitals/all"
                            className="secondary"
                            style={{
                                textDecoration: "none",
                                padding: "10px 20px",
                                borderRadius: "5px",
                                display: "inline-block"
                            }}
                        >
                            Back To Hospital List
                        </a>
                    </div>
                </div>
            </div>

            {/*
        ======================================================
        BACKEND CALL STRUCTURE — Add New Hospital
        ======================================================

        ENDPOINT
        --------
        POST /api/hospitals/add

        AUTH
        ----
        Admin session / JWT required

        REQUEST BODY
        ------------
        {
          hospital_name: string,
          hospital_address: string,
          city: string,
          state: string,
          country: string,
          pincode: string,
          branch: string (optional),
          landmark: string (optional)
        }

        RESPONSE (example)
        ------------------
        {
          success: true,
          message: "Hospital added successfully",
          hospital_id: string
        }

        ERROR CASES
        -----------
        - 400 → validation error
        - 401 → redirect to /admin/login
        - 409 → hospital already exists
        - 500 → server error
      */}
        </div>
        </AdminBase>
    );
}
