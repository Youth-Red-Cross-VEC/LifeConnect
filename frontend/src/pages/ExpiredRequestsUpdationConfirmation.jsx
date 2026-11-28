import ConfirmationFallback from "../components/ConfirmationFallback";

export default function ExpiredRequestsUpdationConfirmation() {
  return <ConfirmationFallback title="Expired request updates"
    message="Check the expired and closed request lists to verify the current status."
    to="/admin/requests/expired" label="View expired requests" />;
}
