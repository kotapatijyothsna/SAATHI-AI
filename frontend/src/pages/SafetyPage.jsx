import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, Play, Plus, ShieldCheck, Users } from "lucide-react";
import api from "../services/api";

function defaultCheckinDatetime() {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  d.setMinutes(0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function SafetyPage() {
  const [checkins, setCheckins] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({
    label: "Evening Check-in",
    scheduled_at: defaultCheckinDatetime(),
    grace_period_minutes: 30,
    is_test_mode: false,
    notes: "",
  });

  const loadData = useCallback(async () => {
    try {
      const [cRes, tcRes] = await Promise.all([
        api.get("/safety/checkins"),
        api.get("/safety/contacts"),
      ]);
      setCheckins(cRes.data);
      setContacts(tcRes.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load safety check-ins.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await api.post("/safety/checkins", {
        label: form.label,
        scheduled_at: new Date(form.scheduled_at).toISOString(),
        grace_period_minutes: Number(form.grace_period_minutes),
        is_test_mode: form.is_test_mode,
        notes: form.notes || null,
      });
      setNotice(
        form.is_test_mode
          ? "Test-mode check-in created. Check Alerts in the top bar for the simulated notification."
          : "Safety check-in scheduled."
      );
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      setForm({
        label: "Evening Check-in",
        scheduled_at: defaultCheckinDatetime(),
        grace_period_minutes: 30,
        is_test_mode: false,
        notes: "",
      });
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create check-in.");
    }
  };

  const handleConfirm = async (id) => {
    setError("");
    setNotice("");
    try {
      await api.post(`/safety/checkins/${id}/confirm`);
      setNotice("Check-in confirmed. Thank you for updating your status.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not confirm check-in.");
    }
  };

  const handleTestNotify = async (id) => {
    setError("");
    setNotice("");
    try {
      await api.post(`/safety/checkins/${id}/test-notify`);
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      setNotice("Simulated check-in notification sent. Open Alerts in the top bar to view it.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not trigger test notification.");
    }
  };

  const consentedCount = contacts.filter((c) => c.notify_consent).length;

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-end",
          flexWrap: "wrap",
          gap: "1rem",
          marginBottom: "1.25rem",
        }}
      >
        <div>
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Consent-Based Safety Check-ins</h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            Schedule regular status check-ins, configure grace periods, and run safe test-mode drills.
          </p>
        </div>
        <Link to="/contacts" className="btn btn-secondary btn-sm">
          <Users size={15} />
          <span>Trusted Contacts ({contacts.length}, {consentedCount} consented)</span>
        </Link>
      </div>

      <div className="alert alert-info">
        <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Safety Policy:</strong> A missed check-in does <em>not</em> prove an emergency.
          SAATHI AI never detects falls/accidents without hardware, never contacts anyone without explicit
          user consent, and never automatically contacts emergency services.
        </div>
      </div>

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>Schedule Check-in</h3>
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label className="form-label" htmlFor="chk-label">Check-in Label</label>
              <input
                id="chk-label"
                type="text"
                className="form-control"
                required
                value={form.label}
                onChange={(e) => setForm({ ...form, label: e.target.value })}
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="chk-dt">Scheduled Time</label>
                <input
                  id="chk-dt"
                  type="datetime-local"
                  className="form-control"
                  required
                  value={form.scheduled_at}
                  onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="chk-grace">Grace Period (minutes)</label>
                <input
                  id="chk-grace"
                  type="number"
                  min={1}
                  max={1440}
                  className="form-control"
                  required
                  value={form.grace_period_minutes}
                  onChange={(e) => setForm({ ...form, grace_period_minutes: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="chk-notes">Notes (optional)</label>
              <input
                id="chk-notes"
                type="text"
                className="form-control"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                placeholder="e.g., Evening home arrival check-in"
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="chk-test"
                type="checkbox"
                checked={form.is_test_mode}
                onChange={(e) => setForm({ ...form, is_test_mode: e.target.checked })}
              />
              <label htmlFor="chk-test" className="form-label" style={{ margin: 0 }}>
                Enable Test Mode (clearly labels simulated notifications)
              </label>
            </div>

            <button type="submit" className="btn btn-primary">
              <Plus size={16} />
              <span>{form.is_test_mode ? "Create Test Check-in" : "Schedule Check-in"}</span>
            </button>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <ShieldCheck size={18} color="var(--teal)" />
              <h3 className="card-title">Check-in History</h3>
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading check-ins...</p>
          ) : checkins.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No check-ins scheduled yet.</p>
          ) : (
            <div className="item-list">
              {checkins.map((c) => (
                <div
                  key={c.id}
                  className={`item-row ${c.status === "confirmed" ? "completed" : ""}`}
                  style={{ flexWrap: "wrap" }}
                >
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {c.is_test_mode && (
                        <span className="badge badge-warning" style={{ marginRight: "0.4rem" }}>
                          TEST MODE
                        </span>
                      )}
                      {c.label}
                    </div>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                      {new Date(c.scheduled_at).toLocaleString()} · Grace {c.grace_period_minutes}m ·{" "}
                      <strong>Status: {c.status}</strong>
                    </div>
                  </div>

                  <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                    {c.status !== "confirmed" && (
                      <button
                        type="button"
                        className="btn btn-teal btn-sm"
                        onClick={() => handleConfirm(c.id)}
                      >
                        <CheckCircle2 size={14} />
                        <span>Confirm I&apos;m Safe</span>
                      </button>
                    )}
                    {c.is_test_mode && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleTestNotify(c.id)}
                      >
                        <Play size={14} />
                        <span>Simulate Alert</span>
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
