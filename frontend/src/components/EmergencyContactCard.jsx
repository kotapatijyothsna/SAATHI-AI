import { useState } from "react";
import { CheckCircle2, Mail, MessageCircle, Send, ShieldCheck } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

export default function EmergencyContactCard({
  contact,
  latestDelivery,
  onToggleConsent,
  onVerified,
  onTestEmailSent,
  onEdit,
  onDelete,
}) {
  const { t } = useAccessibility();
  const [sendingTest, setSendingTest] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const handleTestEmail = async () => {
    if (!contact.email || sendingTest) return;
    setSendingTest(true);
    setTestResult(null);
    try {
      const { data } = await api.post("/notifications/test-email", {
        recipient_email: contact.email,
        recipient_name: contact.name,
      });
      setTestResult({ ok: data.success, text: data.message });
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      if (onTestEmailSent) onTestEmailSent(data);
    } catch (err) {
      setTestResult({
        ok: false,
        text: err.response?.data?.detail || "Could not send test email.",
      });
    } finally {
      setSendingTest(false);
    }
  };

  const handleVerify = async () => {
    if (verifying) return;
    setVerifying(true);
    setTestResult(null);
    try {
      const { data } = await api.post(`/safety/contacts/${contact.id}/verify`);
      if (onVerified) onVerified(data);
      setTestResult({
        ok: data.email_verified || data.phone_verified,
        text: `Verification check: Email ${data.email_verified ? "valid" : "not verified"}, Mobile ${data.phone_verified ? "valid E.164" : "not valid E.164"}.`,
      });
    } catch (err) {
      setTestResult({ ok: false, text: err.response?.data?.detail || "Verification check failed." });
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div
      className="card"
      style={{
        display: "flex",
        flexDirection: "column",
        gap: "0.75rem",
        borderWidth: contact.is_primary ? "2px" : "1px",
        borderColor: contact.is_primary ? "var(--primary)" : "var(--border)",
      }}
      aria-label={`Trusted contact ${contact.name}`}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: "0.5rem",
          flexWrap: "wrap",
        }}
      >
        <div>
          <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>{contact.name}</div>
          <div style={{ fontSize: "0.86rem", color: "var(--text-secondary)" }}>
            {contact.relationship_label || t("Trusted Contact", "నమ్మకమైన వ్యక్తి")}
            {contact.email ? ` · ${contact.email}` : ""}
            {contact.phone ? ` · Mobile: ${contact.phone}` : ""}
          </div>
          <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: "0.15rem" }}>
            Escalation Priority: #{contact.escalation_order || 1}
            {contact.availability_preferences ? ` · Availability: ${contact.availability_preferences}` : ""}
            {contact.is_available === false ? " · (Currently Unavailable)" : ""}
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
          {contact.is_primary && <span className="badge badge-primary">{t("Primary", "ప్రధానం")}</span>}
          <span className="badge badge-neutral">
            Channel: {(contact.preferred_channels || "email").toUpperCase()}
          </span>
          {contact.email_verified && <span className="badge badge-success">Email Verified</span>}
          {contact.phone_verified && <span className="badge badge-success">Mobile Verified</span>}
          <span className={`badge ${contact.notify_consent ? "badge-teal" : "badge-neutral"}`}>
            <ShieldCheck size={12} />
            <span>
              {contact.notify_consent
                ? t("Alerts Enabled", "అలర్ట్ ఆన్")
                : t("Alerts Disabled", "అలర్ట్ ఆఫ్")}
            </span>
          </span>
        </div>
      </div>

      {latestDelivery && (
        <div
          style={{
            padding: "0.55rem 0.75rem",
            borderRadius: "var(--radius-sm)",
            background: "var(--bg-subtle)",
            fontSize: "0.84rem",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.4rem",
          }}
        >
          <span>
            <strong>{latestDelivery.channel.toUpperCase()} Status:</strong> {latestDelivery.delivery_state}
          </span>
          <span className={`badge ${latestDelivery.acknowledged ? "badge-success" : "badge-warning"}`}>
            <CheckCircle2 size={12} />
            <span>
              {latestDelivery.acknowledged
                ? t("Human Acknowledged", "వ్యక్తి ధృవీకరించారు")
                : t("Not Yet Acknowledged", "ఇంకా ధృవీకరించలేదు")}
            </span>
          </span>
        </div>
      )}

      {testResult && (
        <div
          role="status"
          className={`alert ${testResult.ok ? "alert-success" : "alert-warning"}`}
          style={{ marginBottom: 0 }}
        >
          {testResult.text}
        </div>
      )}

      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
        {onToggleConsent && (
          <button
            type="button"
            className={`btn btn-sm ${contact.notify_consent ? "btn-secondary" : "btn-teal"}`}
            onClick={() => onToggleConsent(contact)}
          >
            {contact.preferred_channels === "whatsapp" ? <MessageCircle size={14} /> : <Mail size={14} />}
            <span>
              {contact.notify_consent
                ? t("Disable Alerts", "అలర్ట్ ఆపండి")
                : t("Enable Alerts", "అలర్ట్ ఆన్ చేయండి")}
            </span>
          </button>
        )}

        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={handleVerify}
          disabled={verifying}
        >
          <ShieldCheck size={14} />
          <span>{verifying ? "Checking..." : "Verify Details"}</span>
        </button>

        {contact.email && (
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleTestEmail}
            disabled={sendingTest}
            aria-label={`Send test email to ${contact.name}`}
          >
            <Send size={14} />
            <span>{sendingTest ? t("Sending...", "పంపుతోంది...") : t("Test Email", "టెస్ట్ ఇమెయిల్")}</span>
          </button>
        )}

        {onEdit && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => onEdit(contact)}>
            {t("Edit", "మార్చండి")}
          </button>
        )}
        {onDelete && (
          <button type="button" className="btn btn-danger btn-sm" onClick={() => onDelete(contact.id)}>
            {t("Remove", "తొలగించండి")}
          </button>
        )}
      </div>
    </div>
  );
}
