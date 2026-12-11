import { useEffect, useState } from "react";
import { Building2, HeartPulse, MapPin, Phone, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

export default function EmergencyInfoCard() {
  const { t } = useAccessibility();
  const [card, setCard] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/safety/emergency-card")
      .then(({ data }) => setCard(data))
      .catch((err) => setError(err.response?.data?.detail || "Could not load emergency card."));
  }, []);

  if (error) {
    return <div className="alert alert-warning">{error}</div>;
  }

  if (!card) {
    return <div className="card">Loading emergency card...</div>;
  }

  return (
    <div className="card" style={{ borderWidth: "2px", borderColor: "var(--danger)" }}>
      <div className="card-header" style={{ flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <HeartPulse size={20} color="var(--danger)" />
          <h3 className="card-title">{t("Emergency Contact & Responder Card", "అత్యవసర సంప్రదింపు కార్డు")}</h3>
        </div>
        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
          <a href={`tel:${card.national_emergency_number}`} className="btn btn-danger btn-sm">
            <Phone size={14} />
            <span>India Emergency: {card.national_emergency_number}</span>
          </a>
          <a href={`tel:${card.ambulance_number}`} className="btn btn-secondary btn-sm">
            <Phone size={14} />
            <span>Ambulance: {card.ambulance_number}</span>
          </a>
        </div>
      </div>

      <div className="grid-2" style={{ gap: "0.75rem", marginBottom: "0.75rem" }}>
        <div className="item-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
          <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>Resident</span>
          <strong>{card.full_name}</strong>
          <span style={{ fontSize: "0.84rem" }}>
            {card.phone_number || "No phone set"} · Lang: {card.preferred_language?.toUpperCase()}
          </span>
        </div>

        <div className="item-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
          <span style={{ fontSize: "0.78rem", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "0.25rem" }}>
            <MapPin size={12} /> Approved Home Address
          </span>
          <strong>
            {card.share_address_in_emergency
              ? card.home_address || "Not added yet (set in Settings)"
              : "Hidden by user consent"}
          </strong>
        </div>

        <div className="item-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
          <span style={{ fontSize: "0.78rem", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "0.25rem" }}>
            <Building2 size={12} /> Preferred Hospital
          </span>
          <strong>{card.preferred_hospital || "Not set (set in Settings)"}</strong>
        </div>

        <div className="item-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
          <span style={{ fontSize: "0.78rem", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "0.25rem" }}>
            <ShieldCheck size={12} /> User-Approved Emergency Notes
          </span>
          <span style={{ fontSize: "0.88rem" }}>
            {card.share_medical_notes_in_emergency
              ? card.emergency_medical_notes || "None entered"
              : "Hidden by user consent"}
          </span>
        </div>
      </div>

      <div style={{ marginBottom: "0.65rem" }}>
        <div style={{ fontSize: "0.84rem", fontWeight: 600, marginBottom: "0.35rem" }}>
          Consented Emergency Contacts (Escalation Order):
        </div>
        {card.consented_contacts.length === 0 ? (
          <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
            No consented emergency contacts configured yet.
          </span>
        ) : (
          <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
            {card.consented_contacts.map((c) => (
              <span key={c.id} className="badge badge-teal">
                #{c.escalation_order} {c.name} ({c.relationship_label || "Contact"})
                {c.phone ? ` · ${c.phone}` : ""}
              </span>
            ))}
          </div>
        )}
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
        <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>{card.disclaimer}</span>
        <Link to="/settings" className="btn btn-ghost btn-sm">
          Update Address & Consent
        </Link>
      </div>
    </div>
  );
}
