import { Link, NavLink } from "react-router-dom";
import { useNavigationDisclosure } from "../hooks/useNavigationDisclosure";

const links = [
  ["/donor/query", "Queries"], ["/about", "About Us"], ["/admin/login", "Admin Login"],
  ["/donor/login", "Donor Login"], ["/blood-banks", "Blood Bank"],
];

export default function PublicHeader() {
  const { open, toggle, close, trigger, navigation, handleEscape } = useNavigationDisclosure();
  return (
    <header className="public-header" onKeyDown={handleEscape}
      onBlur={event => { if (open && !event.currentTarget.contains(event.relatedTarget)) close(); }}>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <Link to="/" className="public-brand">
        <img src="/images/index/LifeConnect_Logo.png" alt="" /> Life Connect
      </Link>
      <button type="button" className="navigation-toggle" ref={trigger} onClick={toggle}
        aria-controls="public-navigation" aria-expanded={open}>
        <span aria-hidden="true">{open ? "×" : "☰"}</span><span className="sr-only">Menu</span>
      </button>
      <nav aria-label="Main navigation" id="public-navigation" ref={navigation} className={open ? "navigation-open" : ""}>
        <ul>
          {links.map(([path, label]) => <li key={path}><NavLink to={path} onClick={close}>{label}</NavLink></li>)}
        </ul>
      </nav>
    </header>
  );
}
