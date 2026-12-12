import { Link } from "react-router-dom";
import { Languages, Mic, Pill, ShieldAlert } from "lucide-react";
import SaathiMascot from "./SaathiMascot";
import { StarField } from "./motion";

export default function AuthVisual({ title, subtitle }) {
  return (
    <aside className="auth-visual" aria-hidden="true">
      <StarField />
      <Link to="/" className="l-brand" style={{ position: "relative", zIndex: 1 }} tabIndex={-1}>
        <div className="brand-mark">S</div>
        <div>
          <div className="brand-title">SAATHI AI</div>
          <div className="brand-sub">Complete AI Life Companion</div>
        </div>
      </Link>

      <div className="auth-visual-center">
        <div className="tilt-stage">
          <SaathiMascot size={260} />
        </div>
      </div>

      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
        <div className="auth-points">
          <span className="badge badge-warning">
            <Pill size={13} /> Medicine reminders
          </span>
          <span className="badge badge-primary">
            <Mic size={13} /> Voice assistant
          </span>
          <span className="badge badge-teal">
            <Languages size={13} /> English & తెలుగు
          </span>
          <span className="badge badge-neutral">
            <ShieldAlert size={13} /> One-tap SOS
          </span>
        </div>
      </div>
    </aside>
  );
}
