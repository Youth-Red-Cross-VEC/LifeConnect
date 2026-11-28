import { useRef, useState } from "react";
import AdminBase from "./AdminBase";
import RequestsTable from "../components/RequestsTable";
import RequestPagination from "../components/RequestPagination";
import { useRequestList } from "../hooks/useRequestList";
import { api } from "../services/api";
import { errorText } from "../services/requests";

export default function NewRequestsAdmin() {
  const list = useRequestList(api.getPendingRequests);
  const [message, setMessage] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);

  const act = async (requestId, approve) => {
    if (inFlight.current) return;
    if (!window.confirm(approve ? "Approve this request and queue matching donor notifications?" : "Decline this request? This decision cannot be undone here.")) return;
    inFlight.current = true;
    setBusy(true); setMessage(""); setActionError("");
    try {
      const result = await (approve ? api.approveRequest(requestId) : api.declineRequest(requestId));
      if (typeof result?.message === "string" && result.message && !result.detail && !result.error) {
        setMessage(result.message);
        list.refreshAfterRemoval();
      } else {
        setActionError(errorText(result, "Unable to update the request. Reload the list before retrying."));
      }
    } catch {
      setActionError("Could not confirm the update. Reload the list before retrying.");
    } finally {
      inFlight.current = false; setBusy(false);
    }
  };

  return (
    <AdminBase active="new-requests">
            <style>{`
        .new-requests-main {
          padding: 20px;
        }

        .new-requests-main h1 {
          text-align: center;
          color: #c82333;
          margin-bottom: 20px;
          font-size: 2.2rem;
        }

        .new-requests-table {
          width: 100%;
          border-collapse: collapse;
          background-color: #fff;
          border-radius: 8px;
          overflow: hidden;
          box-shadow: 0 2px 5px rgba(0, 0, 0, 0.1);
        }

        .new-requests-table thead { background-color: #c82333; color: #fff; }

        .new-requests-table th,
        .new-requests-table td {
          padding: 12px 15px;
          text-align: left;
          font-size: 14px;
        }

        .new-requests-table tbody tr:nth-child(even) { background-color: #f2f2f2; }
        .new-requests-table tbody tr:hover { background-color: #fde8ea; }

        .new-requests-table th {
          font-weight: bold;
          text-transform: uppercase;
        }

        .view-btn, .approve-btn {
          cursor: pointer;
          padding: 6px 12px;
          background-color: #c82333;
          color: white;
          border: none;
          border-radius: 4px;
          margin-right: 4px;
          font-size: 13px;
          transition: background-color 0.3s ease;
        }

        .view-btn:hover, .approve-btn:hover { background-color: #a71d2a; }

        .send-btn {
          padding: 6px 12px;
          background-color: #28a745;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          margin-right: 4px;
          font-size: 13px;
          transition: background-color 0.3s ease;
        }

        .send-btn:hover { background-color: #218838; }

        .decline-btn {
          cursor: pointer;
          padding: 6px 12px;
          background-color: #dc3545;
          color: white;
          border: none;
          border-radius: 4px;
          font-size: 13px;
          transition: background-color 0.3s ease;
        }

        .decline-btn:hover { background-color: #c82333; }

        .details-row { display: none; }
        .details-row.open { display: table-row; }

        .details-inner-table { width: 100%; border-collapse: collapse; margin-bottom: 10px; }
        .details-inner-table td { padding: 6px 8px; border: 1px solid #eee; font-size: 14px; }

        .action-buttons { margin-top: 8px; display: flex; gap: 8px; flex-wrap: wrap; }
      `}</style>
      <section className="new-requests-main">
        <h1>New Blood Requests</h1>
        {busy && <p role="status">Updating request...</p>}
        {message && <p role="status">{message}</p>}
        {actionError && <div role="alert">{actionError} <button type="button" disabled={busy} onClick={list.reload}>Reload requests</button></div>}
        <RequestsTable requests={list.data} isLoading={list.isLoading} error={list.error} onRetry={list.reload}
          tableClass="new-requests-table" emptyText="No pending requests." actionsBusy={busy}
          renderExtra={request => <div className="action-buttons">
            <button className="approve-btn" type="button" disabled={busy || list.isLoading} onClick={() => act(request.id, true)}>Approve &amp; Notify Donors</button>
            <button className="decline-btn" type="button" disabled={busy || list.isLoading} onClick={() => act(request.id, false)}>Decline Request</button>
          </div>} />
        <RequestPagination {...list} isLoading={list.isLoading || busy} />
      </section>
    </AdminBase>
  );
}
