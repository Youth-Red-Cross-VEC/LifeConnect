import { NavLink, Link, useNavigate } from "react-router-dom";
import { useRef, useState } from "react";
import { useNavigationDisclosure } from "../hooks/useNavigationDisclosure";
import { logout } from "../services/api";

const groups = [
  ["Manage Requests", [
    ["/admin/dashboard", "Dashboard", "dashboard", "chart-line"],
    ["/admin/requests/new", "New Requests", "new-requests", "hand-holding-heart"],
    ["/admin/requests/ongoing", "Ongoing Requests", "ongoing-requests", "spinner"],
    ["/admin/requests/closed", "Closed Requests", "closed-requests", "check-circle"],
    ["/admin/requests/expired", "Expired Requests", "expired-requests", "clock"],
    ["/admin/requests/declined", "Declined Requests", "declined-requests", "times-circle"],
  ]],
  ["Manage Activities", [
    ["/admin/donors", "Manage Donors", "donors", "users"],
    ["/admin/hospitals/all", "Manage Hospitals", "hospitals", "hospital"],
    ["/admin/generate-certificate", "Generate Certificates", "certificates", "award"],
  ]],
  ["Admin Corner", [
    ["/admin/analytics", "Analytics", "analytics", "chart-pie"],
    ["/admin/accounts", "Administrator accounts", "accounts"],
    ["/admin/certificates", "Manage certificates", "certificate-list"],
    ["/admin/profile", "Admin Profile", "profile", "user-gear"],
  ]],
];

export default function AdminBase({ children, active = "" }) {
  const { open, toggle, close, trigger, navigation, handleEscape } = useNavigationDisclosure();
  const navigate = useNavigate();

  const [signingOut, setSigningOut] = useState(false);
  const signOutInFlight = useRef(false);

  function signOut() {
    if (signOutInFlight.current) return;
    signOutInFlight.current = true;
    setSigningOut(true);
    logout().then(
      () => navigate("/admin/login", { replace: true, state: { loggedOut: true } }),
      () => navigate("/admin/login?reason=logout-unconfirmed", { replace: true }),
    );
  }

  return (
    <div className="admin-shell" onKeyDown={handleEscape}>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <header className="admin-header">
        <div className="admin-header-brand">
          <button type="button" className="navigation-toggle" onClick={toggle} ref={trigger}
            aria-controls="admin-navigation" aria-expanded={open}>
            <span aria-hidden="true">{open ? "×" : "☰"}</span><span className="sr-only">Admin menu</span>
          </button>
          <Link to="/" className="admin-brand">
            <img src="/images/index/LifeConnect_Logo.png" alt="" /> Life Connect
          </Link>
        </div>
        <div className="admin-header-actions">
          <Link className="admin-help" to="/admin/queries">Queries</Link>
          <Link className="admin-help" to="/help">Help</Link>
          <button className="admin-logout" type="button" disabled={signingOut} onClick={signOut}>{signingOut ? "Signing out..." : "Logout"}</button>
        </div>
      </header>
      {signingOut && <p className="async-loading" role="status">Signing out...</p>}
      <div className="admin-layout" inert={signingOut}>
        <aside className={open ? "admin-sidebar navigation-open" : "admin-sidebar"}>
          <nav id="admin-navigation" aria-label="Administrator navigation" ref={navigation}>
            {groups.map(([heading, links]) => (
              <section key={heading} className="admin-nav-group" aria-label={heading}>
                <p>{heading}</p>
                <ul>
                  {links.map(([path, text, key, icon]) => (
                    <li key={path}>
                      <NavLink to={path} end className={active === key ? "selected" : undefined} onClick={close}>
                        {icon && <i className={`fa-solid fa-${icon}`} aria-hidden="true" />} {text}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </nav>
        </aside>
        <main id="main-content" className="admin-content" tabIndex={-1}>{children}</main>
      </div>
    </div>
  );
}
