import ConfirmationFallback from "../components/ConfirmationFallback";

export default function OngoingRequestsUpdationConfirmation() {
  return <ConfirmationFallback title="Ongoing request updates"
    message="Check the ongoing and closed request lists to verify the current status."
    to="/admin/requests/ongoing" label="View ongoing requests" />;
}
