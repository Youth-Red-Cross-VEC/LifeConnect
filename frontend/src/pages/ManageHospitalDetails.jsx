import { errorText } from "../services/requests";
import { useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import AdminBase from "./AdminBase";
import AsyncState from "../components/AsyncState";
import { usePagedData } from "../hooks/usePagedData";
import AdminPagination from "../components/AdminPagination";
import { api } from "../services/api";

export default function ManageHospitalDetails() {
  const list = usePagedData(api.getHospitals);
  const hospitals = list.data.items;
  const [search, setSearch] = useState("");
  const { state } = useLocation();
  const [notice, setNotice] = useState(state?.hospitalAdded ? "Hospital added successfully!" : "");
  const inFlight = useRef(false);
  const [error, setError] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState(null);
  const navigate = useNavigate();

  const handleModify = (hospitalId) => {
    navigate(`/admin/hospitals/manage?id=${encodeURIComponent(hospitalId)}`);
  };

  const handleDelete = async (hospitalId) => {
    if (inFlight.current) return;
    if (deleteConfirm !== hospitalId) {
      setDeleteConfirm(hospitalId);
      return;
    }
    inFlight.current = true;
    setIsDeleting(true);
    setNotice("");
    setError("");
    try {
      const res = await api.deleteHospital(hospitalId);
      if (res?.success && !res.detail && !res.error) {
        setNotice(res.message);
        list.refreshAfterRemoval();
      } else {
        setError(errorText(res, "Failed to delete hospital."));
      }
    } catch {
      setError("Server error. Try again.");
    } finally {
      inFlight.current = false;
      setIsDeleting(false);
      setDeleteConfirm(null);
    }
  };

  return (
    <AdminBase active="hospitals">
      <style>{`
        .mh-page {
          padding: 20px;
          font-family: Arial, sans-serif;
        }

        .mh-page h1 {
          color: #003f88;
          text-align: center;
          margin-bottom: 24px;
          font-size: 2rem;
        }

        .mh-error {
          background: #f8d7da;
          color: #721c24;
          border: 1px solid #f5c6cb;
          border-radius: 6px;
          padding: 10px 16px;
          margin-bottom: 16px;
          font-size: 14px;
        }

        .mh-add-btn {
          display: inline-block;
          margin-bottom: 20px;
          color: white;
          background-color: #003f88;
          text-decoration: none;
          padding: 10px 18px;
          border-radius: 6px;
          border: none;
          cursor: pointer;
          font-size: 14px;
          font-weight: 600;
          transition: background-color 0.3s;
        }
        .mh-add-btn:hover { background-color: #0056b3; }

        .mh-table-container {
          overflow-x: auto;
          border-radius: 8px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }

        .mh-table {
          width: 100%;
          border-collapse: collapse;
          background: white;
          border: 1px solid #dee2e6;
        }

        .mh-table th {
          background-color: #003f88;
          color: white;
          text-transform: uppercase;
          padding: 12px 15px;
          text-align: left;
          font-size: 13px;
        }

        .mh-table td {
          padding: 12px 15px;
          border-bottom: 1px solid #dee2e6;
          color: #333;
          font-size: 14px;
        }

        .mh-table tbody tr:hover { background-color: #f0f7ff; }

        .modify-btn {
          background-color: #003f88;
          color: white;
          border: none;
          padding: 7px 14px;
          border-radius: 5px;
          cursor: pointer;
          font-size: 13px;
          margin-right: 8px;
          transition: background-color 0.2s;
        }
        .modify-btn:hover { background-color: #218838; }

        .delete-btn {
          background-color: #dc3545;
          color: white;
          border: none;
          padding: 7px 14px;
          border-radius: 5px;
          cursor: pointer;
          font-size: 13px;
          transition: background-color 0.2s;
        }
        .delete-btn:hover { background-color: #c82333; }
        .delete-btn:disabled { opacity: 0.6; cursor: not-allowed; }

        .confirm-badge {
          font-size: 11px;
          background: #fff3cd;
          color: #856404;
          border: 1px solid #ffeeba;
          border-radius: 4px;
          padding: 2px 8px;
          margin-left: 6px;
        }
      `}</style>

      <div className="mh-page">
        <h1>Manage Hospitals</h1>

        {error && <div role="alert" className="mh-error">{error}</div>}
        {notice && <p role="status">{notice}</p>}
        <form onSubmit={event => {
          event.preventDefault();
          if (inFlight.current) return;
          setDeleteConfirm(null);
          list.search(search.trim() ? { search: search.trim() } : {});
        }}>
          <label htmlFor="hospital-search">Search hospitals</label>
          <input id="hospital-search" value={search} maxLength={100} onChange={event => setSearch(event.target.value)} disabled={isDeleting} />
          <button type="submit" disabled={isDeleting}>Search</button>
        </form>

        <button
          className="mh-add-btn"
          onClick={() => navigate("/admin/hospitals/add")}
        >
          + Add New Hospital
        </button>

        <AsyncState
          isLoading={list.isLoading}
          error={list.error}
          onRetry={list.reload}
          isEmpty={hospitals.length === 0}
          skeleton="table"
          loadingText="Loading hospitals..."
          emptyText="No hospitals found."
        >
          <div className="mh-table-container table-scroll" role="region" aria-label="Hospital records table" tabIndex={0}>
            <table className="mh-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>City</th>
                  <th>State</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {hospitals.map((hospital) => (
                    <tr key={hospital.id}>
                      <td>{hospital.id}</td>
                      <td>{hospital.hospital_name}</td>
                      <td>{hospital.city}</td>
                      <td>{hospital.state}</td>
                      <td>
                        <button
                          className="modify-btn"
                          onClick={() => handleModify(hospital.id)}
                          disabled={isDeleting}
                        >
                          Modify
                        </button>
                        <button
                          className="delete-btn"
                          onClick={() => handleDelete(hospital.id)}
                          disabled={isDeleting}
                        >
                          {isDeleting && deleteConfirm === hospital.id ? "Deleting..." : deleteConfirm === hospital.id ? "Confirm?" : "Delete"}
                          {!isDeleting && deleteConfirm === hospital.id && (
                            <span className="confirm-badge">Click again</span>
                          )}
                        </button>
                        {deleteConfirm === hospital.id && <button type="button" disabled={isDeleting} onClick={() => setDeleteConfirm(null)}>Cancel deletion</button>}
                      </td>
                    </tr>
                ))}
              </tbody>
            </table>
          </div>
        </AsyncState>
        <AdminPagination {...list} isLoading={list.isLoading || isDeleting} setPage={page => { setDeleteConfirm(null); list.setPage(page); }} />
      </div>
    </AdminBase>
  );
}
