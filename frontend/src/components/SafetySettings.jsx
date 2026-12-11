import { useCallback, useEffect, useState } from "react";
import { Mail, Save, Send, Shield } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

export default function SafetySettings() {
  const { user } = useAuth();
  const { t } = useAccessibility();

  const [form, setForm] = useState({
    emergency_escalation_enabled: false,
    escalation_delay_minutes: 15,
    sos_test_mode_default: true,
    safety_paused: false,
    safety_pause_reason: "",
    monitoring_enabled: true,
    location_sharing_enabled: true,
  });
  const [emailStatus, setEmailStatus] = useState(null);
  const [testRecipient, setTestRecipient] = useState(user?.email || "");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [sendingTest, setSendingTest] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [testFeedback, setTestFeedback] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [safetyRes, emailRes] = await Promise.all([
        api.get("/safety/settings"),
        api.get("/notifications/email-status"),
      ]);
      setForm(safetyRes.data);
      setEmailStatus(emailRes.data);
      if (!testRecipient && user?.email) {
        setTestRecipient(user.email);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load safety & email settings.");
    } finally {
      setLoading(false);
    }
  }, [testRecipient, user?.email]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatus("");
    setError("");
    try {
      const [safetyRes] = await Promise.all([
        api.put("/safety/settings", {
          emergency_escalation_enabled: form.emergency_escalation_enabled,
          escalation_delay_minutes: Number(form.escalation_delay_minutes),
          sos_test_mode_default: form.sos_test_mode_default,
          safety_paused: form.safety_paused,
          safety_pause_reason: form.safety_pause_reason || null,
          monitoring_enabled: form.monitoring_enabled,
          location_sharing_enabled: form.location_sharing_enabled,
        }),
        emailStatus
          ? api.patch("/notifications/settings", {
              notifications_enabled: emailStatus.notifications_enabled,
            })
          : Promise.resolve(),
      ]);
      setForm(safetyRes.data);
      setStatus(t("Safety and email notification settings saved.", "సేఫ్టీ మరియు ఇమెయిల్ సెట్టింగ్స్ సేవ్ అయ్యాయి."));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save safety settings.");
    } finally {
      setSaving(false);
    }
  };

  const handleSendTestEmail = async () => {
    if (!testRecipient.trim() || sendingTest) return;
    setSendingTest(true);
    setTestFeedback(null);
    try {
      const { data } = await api.post("/notifications/test-email", {
        recipient_email: testRecipient.trim(),
      });
      setTestFeedback({ ok: data.success, text: data.message });
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      loadAll();
    } catch (err) {
      setTestFeedback({
        ok: false,
        text: err.response?.data?.detail || "Test email request failed.",
      });
    } finally {
      setSendingTest(false);
    }
  };

  return (
    <div className="card">
      <div className="card-header" style={{ flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Shield size={18} color="var(--primary)" />
          <h3 className="card-title">{t("Email & Safety Escalation Settings", "ఇమెయిల్ & సేఫ్టీ సెట్టింగ్స్")}</h3>
        </div>
        {emailStatus && (
          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            <span className={`badge ${emailStatus.email_configured ? "badge-success" : "badge-warning"}`}>
              <Mail size={12} />
              <span>
                {emailStatus.email_configured
                  ? `Resend Ready (${emailStatus.sender_email || "configured"})`
                  : "Resend Email Not Configured"}
              </span>
            </span>
            <span className={`badge ${emailStatus.whatsapp_configured ? "badge-success" : "badge-neutral"}`}>
              <span>
                {emailStatus.whatsapp_configured ? "WhatsApp Cloud Ready" : "WhatsApp Not Configured"}
              </span>
            </span>
          </div>
        )}
      </div>

      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <p style={{ color: "var(--text-muted)" }}>Loading safety & email settings...</p>
      ) : (
        <>
          <form onSubmit={handleSave} style={{ marginBottom: "1.25rem" }}>
            {emailStatus && (
              <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
                <input
                  id="ss-email-enabled"
                  type="checkbox"
                  checked={emailStatus.notifications_enabled}
                  onChange={(e) =>
                    setEmailStatus({ ...emailStatus, notifications_enabled: e.target.checked })
                  }
                />
                <label htmlFor="ss-email-enabled" className="form-label" style={{ margin: 0 }}>
                  {t(
                    "Enable automatic Resend email notifications (reminders, routines, check-ins)",
                    "ఆటోమేటిక్ Resend ఇమెయిల్ నోటిఫికేషన్లు ఆన్ చేయండి"
                  )}
                </label>
              </div>
            )}

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ss-escalation"
                type="checkbox"
                checked={form.emergency_escalation_enabled}
                onChange={(e) =>
                  setForm({ ...form, emergency_escalation_enabled: e.target.checked })
                }
              />
              <label htmlFor="ss-escalation" className="form-label" style={{ margin: 0 }}>
                {t(
                  "Email consented trusted contacts if a missed check-in remains unconfirmed",
                  "చెక్-ఇన్ మిస్ అయిన తర్వాత అనుమతించిన వ్యక్తులకు ఇమెయిల్ పంపండి"
                )}
              </label>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="ss-delay">
                {t("Follow-up delay after missed check-in (minutes)", "అలర్ట్ ఆలస్యం (నిమిషాల్లో)")}
              </label>
              <input
                id="ss-delay"
                type="number"
                min={1}
                max={240}
                className="form-control"
                value={form.escalation_delay_minutes}
                onChange={(e) => setForm({ ...form, escalation_delay_minutes: e.target.value })}
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ss-test-default"
                type="checkbox"
                checked={form.sos_test_mode_default}
                onChange={(e) => setForm({ ...form, sos_test_mode_default: e.target.checked })}
              />
              <label htmlFor="ss-test-default" className="form-label" style={{ margin: 0 }}>
                {t(
                  "Default SOS Button to Safe Test Mode",
                  "SOS బటన్ డిఫాల్ట్‌గా సేఫ్ టెస్ట్ మోడ్‌లో ఉంచండి"
                )}
              </label>
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ss-paused"
                type="checkbox"
                checked={Boolean(form.safety_paused)}
                onChange={(e) => setForm({ ...form, safety_paused: e.target.checked })}
              />
              <label htmlFor="ss-paused" className="form-label" style={{ margin: 0 }}>
                {t("Pause / Away Mode (skip check-in escalations while away; SOS stays active)", "పాజ్ / అవే మోడ్ (చెక్-ఇన్ ఆలస్యం అలర్ట్‌లు ఆపండి)")}
              </label>
            </div>

            {form.safety_paused && (
              <div className="form-group">
                <label className="form-label" htmlFor="ss-pause-reason">Pause / Away Reason (optional)</label>
                <input
                  id="ss-pause-reason"
                  type="text"
                  className="form-control"
                  value={form.safety_pause_reason || ""}
                  onChange={(e) => setForm({ ...form, safety_pause_reason: e.target.value })}
                  placeholder="e.g., Visiting family until Sunday"
                />
              </div>
            )}

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ss-monitoring"
                type="checkbox"
                checked={form.monitoring_enabled ?? true}
                onChange={(e) => setForm({ ...form, monitoring_enabled: e.target.checked })}
              />
              <label htmlFor="ss-monitoring" className="form-label" style={{ margin: 0 }}>
                {t("Allow Check-in Monitoring (consent toggle — revoke anytime)", "చెక్-ఇన్ మానిటరింగ్ అనుమతి")}
              </label>
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ss-loc-share"
                type="checkbox"
                checked={form.location_sharing_enabled ?? true}
                onChange={(e) => setForm({ ...form, location_sharing_enabled: e.target.checked })}
              />
              <label htmlFor="ss-loc-share" className="form-label" style={{ margin: 0 }}>
                {t("Allow GPS Location Sharing during SOS (consent toggle)", "SOS సమయంలో GPS లొకేషన్ షేర్ చేయడానికి అనుమతి")}
              </label>
            </div>

            <button type="submit" className="btn btn-primary" disabled={saving}>
              <Save size={16} />
              <span>{saving ? t("Saving...", "సేవ్ అవుతోంది...") : t("Save Settings", "సెట్టింగ్స్ సేవ్ చేయండి")}</span>
            </button>
          </form>

          {/* Safe Test Email Box */}
          <div style={{ borderTop: "1px solid var(--border)", paddingTop: "1rem" }}>
            <h4 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>
              {t("Send Safe Test Email (Resend API)", "సేఫ్ టెస్ట్ ఇమెయిల్ పంపండి")}
            </h4>
            {emailStatus?.sender_notice && (
              <p style={{ margin: "0 0 0.6rem", fontSize: "0.8rem", color: "var(--text-muted)" }}>
                {emailStatus.sender_notice}
              </p>
            )}
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.65rem" }}>
              <input
                type="email"
                className="form-control"
                style={{ flex: "1 1 210px" }}
                value={testRecipient}
                onChange={(e) => setTestRecipient(e.target.value)}
                placeholder="recipient@example.com"
                aria-label="Test email recipient"
              />
              <button
                type="button"
                className="btn btn-teal"
                onClick={handleSendTestEmail}
                disabled={sendingTest || !testRecipient.trim()}
              >
                <Send size={15} />
                <span>{sendingTest ? "Sending..." : "Test Email"}</span>
              </button>
            </div>

            {testFeedback && (
              <div className={`alert ${testFeedback.ok ? "alert-success" : "alert-warning"}`} style={{ marginBottom: "0.65rem" }}>
                {testFeedback.text}
              </div>
            )}

            {emailStatus?.recent_deliveries?.length > 0 && (
              <div className="item-list">
                {emailStatus.recent_deliveries.slice(0, 4).map((d) => (
                  <div key={d.id} className="item-row" style={{ fontSize: "0.82rem" }}>
                    <span>
                      <strong>{d.contact_name}</strong> · {d.detail}
                    </span>
                    <span className={`badge ${d.delivery_state === "delivered" ? "badge-success" : d.delivery_state === "simulated_test" ? "badge-warning" : "badge-neutral"}`}>
                      {d.delivery_state}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
