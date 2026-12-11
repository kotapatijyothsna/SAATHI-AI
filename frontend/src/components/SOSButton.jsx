import { useEffect, useState } from "react";
import { AlertOctagon, CheckCircle2, ExternalLink, MapPin, ShieldAlert, XCircle } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { playAlertSound } from "../services/soundService";
import api from "../services/api";

function requestBrowserLocation() {
  return new Promise((resolve) => {
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      resolve({ status: "unavailable", reason: "Browser geolocation is not supported." });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        resolve({
          status: "granted",
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        }),
      (err) =>
        resolve({
          status: "denied",
          reason: err.message || "Location permission was denied or timed out.",
        }),
      { enableHighAccuracy: true, timeout: 7000, maximumAge: 60000 }
    );
  });
}

export default function SOSButton({ onEventCreated, onLocationFound, compact = false }) {
  const { t } = useAccessibility();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [contacts, setContacts] = useState([]);
  const [alertsOffContacts, setAlertsOffContacts] = useState([]);
  const [emailStatus, setEmailStatus] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);
  const [testMode, setTestMode] = useState(true);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [locStatus, setLocStatus] = useState("");
  const [activeEvent, setActiveEvent] = useState(null);
  const [error, setError] = useState("");

  const loadContacts = () =>
    api
      .get("/safety/contacts")
      .then(({ data }) => {
        const consented = data.filter((c) => c.notify_consent);
        setContacts(consented);
        setAlertsOffContacts(data.filter((c) => !c.notify_consent));
        setSelectedIds(consented.map((c) => c.id));
      })
      .catch(() => {});

  useEffect(() => {
    if (!confirmOpen) return;
    loadContacts();
    api
      .get("/notifications/email-status")
      .then(({ data }) => setEmailStatus(data))
      .catch(() => setEmailStatus(null));
  }, [confirmOpen]);

  const turnOnAlerts = async (contact) => {
    try {
      await api.put(`/safety/contacts/${contact.id}`, { notify_consent: true });
      loadContacts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not turn on alerts for this contact.");
    }
  };

  const toggleContact = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleTrigger = async () => {
    if (submitting) return;
    setSubmitting(true);
    setError("");
    setLocStatus("Requesting browser GPS location...");

    const gps = await requestBrowserLocation();
    if (gps.status === "granted") {
      setLocStatus(`GPS captured (${gps.latitude.toFixed(5)}, ${gps.longitude.toFixed(5)})`);
      if (onLocationFound) onLocationFound({ latitude: gps.latitude, longitude: gps.longitude });
    } else {
      setLocStatus(`Location unavailable (${gps.reason}). Sending SOS alert without coordinates.`);
    }

    try {
      const { data } = await api.post("/safety/sos", {
        is_test_mode: testMode,
        notes: notes.trim() || null,
        latitude: gps.status === "granted" ? gps.latitude : null,
        longitude: gps.status === "granted" ? gps.longitude : null,
        location_accuracy_meters: gps.status === "granted" ? gps.accuracy : null,
        selected_contact_ids: selectedIds.length > 0 ? selectedIds : null,
      });
      setActiveEvent(data);
      setConfirmOpen(false);
      setNotes("");
      playAlertSound(`sos-${data.id}`, `SOS Alert #${data.id} Sent`);
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      if (onEventCreated) onEventCreated(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not send safety alert.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelActive = async () => {
    if (!activeEvent || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const { data } = await api.post(`/safety/sos/${activeEvent.id}/cancel`);
      setActiveEvent(data);
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      if (onEventCreated) onEventCreated(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not cancel alert.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleMarkAcknowledged = async () => {
    if (!activeEvent || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const { data } = await api.post(`/safety/sos/${activeEvent.id}/acknowledge`, {
        acknowledged_by_name: "Trusted Contact",
      });
      setActiveEvent(data);
      playAlertSound(`sos-ack-${data.id}`, "Trusted Contact Acknowledged SOS");
      if (onEventCreated) onEventCreated(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not record acknowledgement.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <button
        type="button"
        className="sos-btn"
        style={compact ? { minHeight: "48px", padding: "0.65rem 1rem", fontSize: "0.95rem" } : {}}
        aria-label={t("Open SOS Help Confirmation", "SOS సహాయ నిర్ధారణ తెరవండి")}
        onClick={() => {
          setError("");
          setLocStatus("");
          setConfirmOpen(true);
        }}
      >
        <AlertOctagon size={22} />
        <span>{t("SOS / Need Human Help", "SOS / సహాయం కావాలి")}</span>
      </button>

      {error && (
        <div role="alert" className="alert alert-error" style={{ marginBottom: 0 }}>
          {error}
        </div>
      )}

      {locStatus && !confirmOpen && (
        <div className="alert alert-info" style={{ marginBottom: 0 }}>
          <MapPin size={16} style={{ flexShrink: 0 }} />
          <span>{locStatus}</span>
        </div>
      )}

      {confirmOpen && (
        <div
          role="dialog"
          aria-label={t("Confirm Safety Help Alert", "సహాయ అలర్ట్ నిర్ధారించండి")}
          className="confirmation-card"
          style={{ borderColor: "var(--danger)", background: "var(--danger-soft)" }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
            <ShieldAlert size={20} color="var(--danger)" />
            <strong style={{ fontSize: "1.02rem" }}>
              {t("Step 1: Confirm Emergency SOS Alert", "దశ 1: SOS అలర్ట్ నిర్ధారించండి")}
            </strong>
          </div>
          <p style={{ margin: "0 0 0.75rem", fontSize: "0.9rem" }}>
            {t(
              "After you confirm, SAATHI gets your location and emails the people you pick below with a map link. It does NOT call 112 for you.",
              "నిర్ధారించిన తర్వాత GPS లొకేషన్ తీసుకుని మీరు ఎంచుకున్న నమ్మకమైన వ్యక్తులకు Email / WhatsApp పంపబడుతుంది."
            )}
          </p>

          {contacts.length > 0 ? (
            <div className="form-group">
              <span className="form-label">{t("Who should get this alert?", "ఈ అలర్ట్ ఎవరికి వెళ్ళాలి?")}</span>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem" }}>
                {contacts.map((c) => (
                  <label key={c.id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.88rem" }}>
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(c.id)}
                      onChange={() => toggleContact(c.id)}
                    />
                    <span>
                      <strong>{c.name}</strong> · Channel: {c.preferred_channels.toUpperCase()} (
                      {c.email || c.phone || "no target"})
                    </span>
                  </label>
                ))}
              </div>
            </div>
          ) : (
            <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", marginBottom: "0.75rem" }}>
              {t(
                "No contact has alerts turned on, so nobody will be emailed. Only an in-app alert will be saved.",
                "ఎవరికీ అలర్ట్ ఆన్ లేదు, కాబట్టి ఎవరికీ ఇమెయిల్ వెళ్ళదు."
              )}
            </p>
          )}

          {alertsOffContacts.length > 0 && (
            <div className="alert alert-warning" style={{ fontSize: "0.88rem" }}>
              <strong>{t("Alerts are off for:", "వీరికి అలర్ట్ ఆఫ్‌లో ఉంది:")}</strong>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginTop: "0.35rem" }}>
                {alertsOffContacts.map((c) => (
                  <div key={c.id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                    <span>
                      {c.name} ({c.email || c.phone || "no email"})
                    </span>
                    <button type="button" className="btn btn-teal btn-sm" onClick={() => turnOnAlerts(c)}>
                      {t("Turn on alerts", "అలర్ట్ ఆన్ చేయండి")}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {emailStatus && !emailStatus.email_configured && (
            <div className="alert alert-warning" style={{ fontSize: "0.88rem" }}>
              {t(
                "Email sending is not set up on the server yet, so emails will fail. Add SMTP_USER and SMTP_PASSWORD (Gmail App Password) to backend/.env and restart the backend.",
                "సర్వర్‌లో ఇమెయిల్ ఇంకా సెటప్ కాలేదు. backend/.env లో SMTP_USER, SMTP_PASSWORD జోడించండి."
              )}
            </div>
          )}

          <div className="form-group">
            <label className="form-label" htmlFor="sos-notes">
              {t("Optional message for your trusted contact", "మీ సందేశం (ఐచ్ఛికం)")}
            </label>
            <input
              id="sos-notes"
              type="text"
              className="form-control"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder={t("e.g., Need help at home", "దయచేసి నాకు సహాయం చేయండి")}
            />
          </div>

          <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
            <input
              id="sos-test-toggle"
              type="checkbox"
              checked={testMode}
              onChange={(e) => setTestMode(e.target.checked)}
            />
            <label htmlFor="sos-test-toggle" className="form-label" style={{ margin: 0 }}>
              {t("Practice mode (contacts get an email clearly marked TEST)", "ప్రాక్టీస్ మోడ్ (ఇమెయిల్ TEST అని ఉంటుంది)")}
            </label>
          </div>

          <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-danger elderly-btn"
              onClick={handleTrigger}
              disabled={submitting}
            >
              {submitting
                ? t("Capturing GPS & Sending...", "లొకేషన్ తీసుకుని పంపుతోంది...")
                : testMode
                ? t("Confirm & Send Test SOS", "టెస్ట్ SOS పంపండి")
                : t("Confirm, Share GPS & Notify Contacts", "నిర్ధారించి SOS పంపండి")}
            </button>
            <button
              type="button"
              className="btn btn-secondary elderly-btn"
              onClick={() => setConfirmOpen(false)}
              disabled={submitting}
            >
              {t("Cancel", "రద్దు చేయండి")}
            </button>
          </div>
        </div>
      )}

      {activeEvent && (
        <div className="card" style={{ borderColor: "var(--warning)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "0.5rem" }}>
            <div>
              <strong>
                {activeEvent.is_test_mode ? "[Test Mode] " : ""}
                {t("SOS Alert Status:", "SOS అలర్ట్ స్థితి:")} {activeEvent.status}
              </strong>
              {activeEvent.maps_url ? (
                <div style={{ fontSize: "0.84rem", marginTop: "0.25rem" }}>
                  GPS: {activeEvent.latitude?.toFixed(5)}, {activeEvent.longitude?.toFixed(5)} ·{" "}
                  <a href={activeEvent.maps_url} target="_blank" rel="noreferrer" style={{ color: "var(--primary)", fontWeight: 600 }}>
                    Open Google Maps Location <ExternalLink size={12} />
                  </a>
                </div>
              ) : (
                <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                  Location unavailable for this alert.
                </div>
              )}
            </div>
            <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
              {activeEvent.status !== "cancelled" && activeEvent.status !== "acknowledged" && (
                <>
                  <button
                    type="button"
                    className="btn btn-teal btn-sm"
                    onClick={handleMarkAcknowledged}
                    disabled={submitting}
                  >
                    <CheckCircle2 size={14} />
                    <span>{t("Seen by contact", "వ్యక్తి చూశారు")}</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleCancelActive}
                    disabled={submitting}
                  >
                    <XCircle size={14} />
                    <span>{t("Cancel Alert", "రద్దు చేయండి")}</span>
                  </button>
                </>
              )}
            </div>
          </div>

          {activeEvent.deliveries?.length > 0 && (
            <div className="item-list" style={{ marginTop: "0.65rem" }}>
              {activeEvent.deliveries.map((d) => (
                <div key={d.id} className="item-row" style={{ fontSize: "0.82rem" }}>
                  <span>
                    <strong>{d.contact_name}</strong> · {d.channel.toUpperCase()}
                    {d.detail ? ` — ${d.detail}` : ""}
                  </span>
                  <span
                    className={`badge ${
                      d.delivery_state === "delivered"
                        ? "badge-success"
                        : d.delivery_state === "simulated_test"
                        ? "badge-warning"
                        : "badge-danger"
                    }`}
                  >
                    {d.delivery_state}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
