import { BrowserRouter, Outlet, Routes, Route, useLocation, useNavigationType } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import "./App.css";
import "./responsive.css";
import ProtectedRoute from "./components/ProtectedRoute";
import { restoreSession } from "./services/api";

// Import all pages
import Landing from "./pages/Landing";
import BloodBanks from "./pages/BloodBanks";
import BloodRequestConfirmation from "./pages/BloodRequestConfirmation";
import DonorDashboard from "./pages/DonorDashboard";
import DonorDetailsUpdateConfirmation from "./pages/DonorDetailsUpdateConfirmation";
import DonorLogin from "./pages/DonorLogin";
import DonorNewPassword from "./pages/DonorNewPassword";
import DonorForgetPassword from "./pages/DonorForgetPassword";
import DonorOTPValidationPage from "./pages/DonorOTPValidationPage";
import ExpiredRequestsAdmin from "./pages/ExpiredRequestsAdmin";
import ExpiredRequestsUpdationConfirmation from "./pages/ExpiredRequestsUpdationConfirmation";
import FetchDonors from "./pages/FetchDonors";
import AddNewHospital from "./pages/AddNewHospital";
import AdminHelp from "./pages/AdminHelp";
import AnalyticsAdmin from "./pages/AnalyticsAdmin";
import AvailableDonors from "./pages/AvailableDonors";
import AdminSignup from "./pages/AdminSignup";
import AdminLogin from "./pages/AdminLogin";
import AdminProfile from "./pages/AdminProfile";
import AdminAccounts from "./pages/AdminAccounts";
import ManageCertificates from "./pages/ManageCertificates";
import AdminForgetPassword from "./pages/AdminForgetPassword";
import AdminOTPVerificationPage from "./pages/AdminOTPVerificationPage";
import AdminNewPassword from "./pages/AdminNewPassword";
import ClosedRequestsAdmin from "./pages/ClosedRequestsAdmin";
import NewRequestsAdmin from "./pages/NewRequestsAdmin";
import OngoingRequestsAdmin from "./pages/OngoingRequestsAdmin";
import RequestApprovalConfirmation from "./pages/RequestApprovalConfirmation";
import ManageDonorsAdmin from "./pages/ManageDonorsAdmin";
import ManageEachDonorAdmin from "./pages/ManageEachDonorAdmin";
import ManageEachHospitalAdmin from "./pages/ManageEachHospitalAdmin";
import QueryPageAdmin from "./pages/QueryPageAdmin";
import RegisterDonor from "./pages/RegisterDonor";
import GenerateRequests from "./pages/GenerateRequests";
import NewDonorRegistrationConfirmation from "./pages/NewDonorRegistrationConfirmation";
import QueryPageDonor from "./pages/QueryPageDonor";
import DeclinedRequestsAdmin from "./pages/DeclinedRequestsAdmin";
import GenerateCertificate from "./pages/GenerateCertificate";
import ManageHospitalDetails from "./pages/ManageHospitalDetails";
import OngoingRequestsUpdationConfirmation from "./pages/OngoingRequestsUpdationConfirmation";
import AdminDashboard from "./pages/AdminDashboard";
import AboutUs from "./pages/AboutUs";
import NotFound from "./pages/NotFound";
import { AdminErasure, DonorErasure } from "./pages/PrivacyErasure";

function PasswordResetFlow() {
  // Keep the code off disk, out of URLs and out of browser history state.
  const [reset, setReset] = useState(null);
  return <Outlet context={{ reset, setReset }} />;
}

function BloodRequestFlow() {
  // Patient details stay in memory, outside URLs, browser history and storage.
  const [receipt, setReceipt] = useState(null);
  return <Outlet context={{ receipt, setReceipt }} />;
}

const pageTitles = {
  "/": "Blood donation and requests", "/about": "About us", "/blood-banks": "Blood banks",
  "/available-donors": "Available donors", "/find-donors": "Find a donor", "/help": "Administrator help",
  "/donor/login": "Donor login", "/admin/login": "Administrator login", "/donor/register": "Donor registration",
  "/admin/signup": "Redeem an administrator invitation", "/admin/dashboard": "Administrator dashboard",
  "/donor/dashboard": "Donor dashboard", "/admin/queries": "Support queries", "/donor/query": "Submit a support query",
  "/donor/privacy": "Account erasure", "/admin/privacy": "Account erasure review", "/donor/generate-request": "Request blood",
  "/admin/donors/manage": "Donor record", "/admin/hospitals/manage": "Hospital record",
  "/admin/hospitals/all": "Manage hospitals", "/admin/hospitals/add": "Add a hospital",
};

function RouteContext() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  const previousPath = useRef(pathname);

  useEffect(() => {
    const segment = pathname.split("/").filter(Boolean).at(-1) || "";
    const fallback = segment.replaceAll("-", " ");
    const label = pageTitles[pathname] || fallback.charAt(0).toUpperCase() + fallback.slice(1);
    document.title = label ? `${label} | LifeConnect` : "LifeConnect";
    if (previousPath.current !== pathname) {
      previousPath.current = pathname;
      if (navigationType !== "POP") window.scrollTo(0, 0);
      (document.getElementById("main-content") || document.getElementById("page-start"))?.focus({ preventScroll: true });
    }
  }, [pathname, navigationType]);
  return null;
}

function App() {
  const [sessionReady, setSessionReady] = useState(false);
  useEffect(() => {
    restoreSession().finally(() => setSessionReady(true));
  }, []);

  if (!sessionReady) return <div role="status" className="p-4">Checking your session...</div>;

  return (
    <BrowserRouter>
      <div id="page-start" className="w-full min-h-screen m-0 p-0" tabIndex={-1}>
        <RouteContext />
        <Routes>
          {/* Main Routes */}
          <Route path="/" element={<Landing />} />
          <Route path="/blood-banks" element={<BloodBanks />} />
          <Route path="/find-donors" element={<FetchDonors />} />
          <Route path="/available-donors" element={<AvailableDonors />} />
          <Route path="/about" element={<AboutUs />} />

          {/* Donor Auth Routes (public) */}
          <Route path="/donor/login" element={<DonorLogin />} />
          <Route path="/donor/register" element={<RegisterDonor />} />
          <Route element={<PasswordResetFlow key="donor" />}>
            <Route path="/donor/new-password" element={<DonorNewPassword />} />
            <Route path="/donor/forgot-password" element={<DonorForgetPassword />} />
            <Route path="/donor/otp-validation" element={<DonorOTPValidationPage />} />
          </Route>
          <Route path="/donor/registration-confirmation" element={<NewDonorRegistrationConfirmation />} />

          {/* Donor Protected Routes */}
          <Route path="/donor/dashboard" element={<ProtectedRoute type="donor"><DonorDashboard /></ProtectedRoute>} />
          <Route path="/donor/privacy" element={<ProtectedRoute type="donor"><DonorErasure /></ProtectedRoute>} />
          <Route path="/donor/update-confirmation" element={<ProtectedRoute type="donor"><DonorDetailsUpdateConfirmation /></ProtectedRoute>} />
          <Route path="/donor/query" element={<ProtectedRoute type="donor"><QueryPageDonor /></ProtectedRoute>} />
          <Route element={<BloodRequestFlow />}>
            <Route path="/donor/generate-request" element={<ProtectedRoute type="donor"><GenerateRequests /></ProtectedRoute>} />
            <Route path="/blood-request/confirmation" element={<BloodRequestConfirmation />} />
          </Route>

          {/* Admin Auth Routes (public) */}
          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/admin/signup" element={<AdminSignup />} />
          <Route element={<PasswordResetFlow key="admin" />}>
            <Route path="/admin/forgot-password" element={<AdminForgetPassword />} />
            <Route path="/admin/otp-verification" element={<AdminOTPVerificationPage />} />
            <Route path="/admin/new-password" element={<AdminNewPassword />} />
          </Route>

          {/* Admin Protected Dashboard Routes */}
          <Route path="/admin/dashboard" element={<ProtectedRoute type="admin"><AdminDashboard /></ProtectedRoute>} />
          <Route path="/admin/privacy" element={<ProtectedRoute type="admin"><AdminErasure /></ProtectedRoute>} />
          <Route path="/admin/requests/expired" element={<ProtectedRoute type="admin"><ExpiredRequestsAdmin /></ProtectedRoute>} />
          <Route path="/admin/requests/expired/confirmation" element={<ProtectedRoute type="admin"><ExpiredRequestsUpdationConfirmation /></ProtectedRoute>} />
          <Route path="/admin/analytics" element={<ProtectedRoute type="admin"><AnalyticsAdmin /></ProtectedRoute>} />
          <Route path="/admin/hospitals/add" element={<ProtectedRoute type="admin"><AddNewHospital /></ProtectedRoute>} />
          <Route path="/help" element={<ProtectedRoute type="admin"><AdminHelp /></ProtectedRoute>} />
          <Route path="/admin/profile" element={<ProtectedRoute type="admin"><AdminProfile /></ProtectedRoute>} />
          <Route path="/admin/accounts" element={<ProtectedRoute type="admin"><AdminAccounts /></ProtectedRoute>} />
          <Route path="/admin/certificates" element={<ProtectedRoute type="admin"><ManageCertificates /></ProtectedRoute>} />
          <Route path="/admin/requests/closed" element={<ProtectedRoute type="admin"><ClosedRequestsAdmin /></ProtectedRoute>} />
          <Route path="/admin/requests/new" element={<ProtectedRoute type="admin"><NewRequestsAdmin /></ProtectedRoute>} />
          <Route path="/admin/requests/ongoing" element={<ProtectedRoute type="admin"><OngoingRequestsAdmin /></ProtectedRoute>} />
          <Route path="/admin/requests/approval-confirmation" element={<ProtectedRoute type="admin"><RequestApprovalConfirmation /></ProtectedRoute>} />
          <Route path="/admin/donors" element={<ProtectedRoute type="admin"><ManageDonorsAdmin /></ProtectedRoute>} />
          <Route path="/admin/donors/manage" element={<ProtectedRoute type="admin"><ManageEachDonorAdmin /></ProtectedRoute>} />
          <Route path="/admin/hospitals/manage" element={<ProtectedRoute type="admin"><ManageEachHospitalAdmin /></ProtectedRoute>} />
          <Route path="/admin/queries" element={<ProtectedRoute type="admin"><QueryPageAdmin /></ProtectedRoute>} />
          <Route path="/admin/requests/declined" element={<ProtectedRoute type="admin"><DeclinedRequestsAdmin /></ProtectedRoute>} />
          <Route path="/admin/generate-certificate" element={<ProtectedRoute type="admin"><GenerateCertificate /></ProtectedRoute>} />
          <Route path="/admin/hospitals/all" element={<ProtectedRoute type="admin"><ManageHospitalDetails /></ProtectedRoute>} />
          <Route path="/admin/requests/ongoing/confirmation" element={<ProtectedRoute type="admin"><OngoingRequestsUpdationConfirmation /></ProtectedRoute>} />

          {/* Confirmation Routes */}

          <Route path="*" element={<NotFound />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}

export default App;

