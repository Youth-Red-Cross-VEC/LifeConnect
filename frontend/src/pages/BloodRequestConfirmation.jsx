import { Link, useOutletContext } from "react-router-dom";

export default function BloodRequestConfirmation() {
  const { receipt } = useOutletContext();
  return (
    <main id="main-content" className="center" tabIndex={-1}>
      <div className="card narrow">
        <h1 className="accent">{receipt ? "Request Received!" : "Request confirmation"}</h1>
        {receipt ? <>
          <p className="muted">Your blood request was submitted for administrator review.</p>
          <section className="stack" aria-label="Submitted request details">
            <h3>Request Details</h3>
            <p><b>Patient Name:</b> {receipt.patient_name}</p>
            <p><b>Blood Group:</b> {receipt.blood_group}</p>
            <p><b>Hospital Name:</b> {receipt.hospital_name}</p>
            <p><b>Contact Number:</b> {receipt.contact_number}</p>
            <p><b>Hospital Address:</b> {receipt.hospital?.hospital_address || "Not available"}</p>
          </section>
        </> : <p>No request details are available on this page. If you already submitted a request, check with LifeConnect before submitting again.</p>}
        <div className="muted small">Phone: 9150450401 · Email: yrclifeconnect@gmail.com</div>
        <Link className="primary full" to="/">Go back to Home</Link>
      </div>
    </main>
  );
}
