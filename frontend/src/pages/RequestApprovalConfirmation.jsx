import ConfirmationFallback from "../components/ConfirmationFallback";

export default function RequestApprovalConfirmation() {
  return <ConfirmationFallback title="Request approval"
    message="Check the request lists for its current status. Approval may queue donor notifications. This page cannot confirm email delivery."
    to="/admin/requests/new" label="View pending requests" />;
}
