import { Link } from "react-router-dom";

export default function ConfirmationFallback({ title, message, to, label }) {
  return (
    <main id="main-content" className="center" tabIndex={-1}>
      <div className="card narrow">
        <h1 className="accent">{title}</h1>
        <p>{message}</p>
        <div className="actions"><Link className="primary" to={to}>{label}</Link></div>
      </div>
    </main>
  );
}
