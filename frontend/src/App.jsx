import { BrowserRouter, Outlet, Routes, Route, useLocation, useNavigationType } from "react-router-dom";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import "./App.css";
import "./responsive.css";
import ProtectedRoute from "./components/ProtectedRoute";
import { restoreSession } from "./services/api";

// Import all pages
const Landing = lazy(() => import("./pages/Landing"));
const BloodBanks = lazy(() => import("./pages/BloodBanks"));
const BloodRequestConfirmation = lazy(() => import("./pages/BloodRequestConfirmation"));
const DonorDashboard = lazy(() => import("./pages/DonorDashboard"));
const DonorDetailsUpdateConfirmation = lazy(() => import("./pages/DonorDetailsUpdateConfirmation"));
const DonorLogin = lazy(() => import("./pages/DonorLogin"));
const DonorNewPassword = lazy(() => import("./pages/DonorNewPassword"));
const DonorForgetPassword = lazy(() => import("./pages/DonorForgetPassword"));
const DonorOTPValidationPage = lazy(() => import("./pages/DonorOTPValidationPage"));
const ExpiredRequestsAdmin = lazy(() => import("./pages/ExpiredRequestsAdmin"));
const ExpiredRequestsUpdationConfirmation = lazy(() => import("./pages/ExpiredRequestsUpdationConfirmation"));
const FetchDonors = lazy(() => import("./pages/FetchDonors"));
const AddNewHospital = lazy(() => import("./pages/AddNewHospital"));
const AdminHelp = lazy(() => import("./pages/AdminHelp"));
const AnalyticsAdmin = lazy(() => import("./pages/AnalyticsAdmin"));
const AvailableDonors = lazy(() => import("./pages/AvailableDonors"));
const AdminSignup = lazy(() => import("./pages/AdminSignup"));
const AdminLogin = lazy(() => import("./pages/AdminLogin"));
const AdminProfile = lazy(() => import("./pages/AdminProfile"));
const AdminAccounts = lazy(() => import("./pages/AdminAccounts"));
const ManageCertificates = lazy(() => import("./pages/ManageCertificates"));
const AdminForgetPassword = lazy(() => import("./pages/AdminForgetPassword"));
const AdminOTPVerificationPage = lazy(() => import("./pages/AdminOTPVerificationPage"));
const AdminNewPassword = lazy(() => import("./pages/AdminNewPassword"));
const ClosedRequestsAdmin = lazy(() => import("./pages/ClosedRequestsAdmin"));
const NewRequestsAdmin = lazy(() => import("./pages/NewRequestsAdmin"));
const OngoingRequestsAdmin = lazy(() => import("./pages/OngoingRequestsAdmin"));
const RequestApprovalConfirmation = lazy(() => import("./pages/RequestApprovalConfirmation"));
const ManageDonorsAdmin = lazy(() => import("./pages/ManageDonorsAdmin"));
const ManageEachDonorAdmin = lazy(() => import("./pages/ManageEachDonorAdmin"));
const ManageEachHospitalAdmin = lazy(() => import("./pages/ManageEachHospitalAdmin"));
const QueryPageAdmin = lazy(() => import("./pages/QueryPageAdmin"));
const RegisterDonor = lazy(() => import("./pages/RegisterDonor"));
const GenerateRequests = lazy(() => import("./pages/GenerateRequests"));
const NewDonorRegistrationConfirmation = lazy(() => import("./pages/NewDonorRegistrationConfirmation"));
const QueryPageDonor = lazy(() => import("./pages/QueryPageDonor"));
const DeclinedRequestsAdmin = lazy(() => import("./pages/DeclinedRequestsAdmin"));
const GenerateCertificate = lazy(() => import("./pages/GenerateCertificate"));
const ManageHospitalDetails = lazy(() => import("./pages/ManageHospitalDetails"));
const OngoingRequestsUpdationConfirmation = lazy(() => import("./pages/OngoingRequestsUpdationConfirmation"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const AboutUs = lazy(() => import("./pages/AboutUs"));
const NotFound = lazy(() => import("./pages/NotFound"));
const AdminErasure = lazy(() => import("./pages/PrivacyErasure").then(module => ({ default: module.AdminErasure })));
const DonorErasure = lazy(() => import("./pages/PrivacyErasure").then(module => ({ default: module.DonorErasure })));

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
        <Suspense fallback={<div role="status" className="p-4">Loading page...</div>}>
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
        </Suspense>
      </div>
    </BrowserRouter>
  );
}

export default App;

