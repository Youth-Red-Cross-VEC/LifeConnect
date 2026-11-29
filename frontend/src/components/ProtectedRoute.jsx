/**
 * ProtectedRoute — Guards routes that require authentication.
 *
 * Usage:
 *   <ProtectedRoute type="admin">   — only allows logged-in admins
 *   <ProtectedRoute type="donor">   — only allows logged-in donors
 *   <ProtectedRoute>                — allows any authenticated user
 *
 * Reads the session through services/session.js (set on login):
 *   lc_token      — JWT access token
 *   lc_user_type  — "admin" | "donor"
 */
import { Navigate, useLocation } from "react-router-dom";
import { getToken, getUserType } from "../services/api";

export default function ProtectedRoute({ children, type }) {
  const token = getToken();
  const userType = getUserType();
  const location = useLocation();

  const wrongRole = (type === "admin" || type === "donor") && userType !== type;
  if (!token || wrongRole) {
    const loginPath = type === "admin" ? "/admin/login" : "/donor/login";
    return <Navigate to={loginPath} state={{ from: location }} replace />;
  }

  return children;
}
