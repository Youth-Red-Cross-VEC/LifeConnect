import ConfirmationFallback from "../components/ConfirmationFallback";

export default function DonorDetailsUpdateConfirmation() {
  return <ConfirmationFallback title="Donor profile changes"
    message="Open your profile to see the information currently saved with LifeConnect."
    to="/donor/dashboard" label="Return to donor dashboard" />;
}
