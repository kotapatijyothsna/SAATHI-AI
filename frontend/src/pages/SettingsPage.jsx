import { useState } from "react";
import { Save } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function SettingsPage() {
  const { user, updateProfile } = useAuth();
  const [form, setForm] = useState({
    full_name: user?.full_name || "",
    preferred_language: user?.profile?.preferred_language || "en",
    timezone: user?.profile?.timezone || "Asia/Kolkata",
    living_situation: user?.profile?.living_situation || "",
    phone_number: user?.profile?.phone_number || "",
    bio: user?.profile?.bio || "",
    memory_consent: user?.profile?.memory_consent ?? false,
    notifications_enabled: user?.profile?.notifications_enabled ?? true,
  });
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus("");
    setError("");
    setSaving(true);
    try {
      await updateProfile(form);
      setStatus("Profile settings saved to the database.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Profile & Settings</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Manage your account preferences and inspect active SAATHI AI capabilities.
        </p>
      </div>

      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>Personal Preferences</h3>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="set-name">Full Name</label>
              <input
                id="set-name"
                type="text"
                className="form-control"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="set-lang">Preferred Language</label>
                <select
                  id="set-lang"
                  className="form-control"
                  value={form.preferred_language}
                  onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                >
                  <option value="en">English</option>
                  <option value="te">Telugu</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="set-tz">Timezone</label>
                <input
                  id="set-tz"
                  type="text"
                  className="form-control"
                  value={form.timezone}
                  onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="set-living">Living Situation</label>
              <input
                id="set-living"
                type="text"
                className="form-control"
                value={form.living_situation}
                onChange={(e) => setForm({ ...form, living_situation: e.target.value })}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="set-phone">Phone Number (optional)</label>
              <input
                id="set-phone"
                type="text"
                className="form-control"
                value={form.phone_number}
                onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="set-mem"
                type="checkbox"
                checked={form.memory_consent}
                onChange={(e) => setForm({ ...form, memory_consent: e.target.checked })}
              />
              <label htmlFor="set-mem" className="form-label" style={{ margin: 0 }}>
                Allow Personal Memory (consent-based preferences)
              </label>
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="set-notif"
                type="checkbox"
                checked={form.notifications_enabled}
                onChange={(e) => setForm({ ...form, notifications_enabled: e.target.checked })}
              />
              <label htmlFor="set-notif" className="form-label" style={{ margin: 0 }}>
                Enable in-app reminder & safety notifications
              </label>
            </div>

            <button type="submit" className="btn btn-primary" disabled={saving}>
              <Save size={16} />
              <span>{saving ? "Saving..." : "Save Profile"}</span>
            </button>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>Development Phase Status</h3>
          <div className="item-list">
            <div className="item-row">
              <div>
                <strong>Phase 1 – Foundation & MVP</strong>
                <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                  Auth, Dashboard, Gemini Multi-Agent Chat, Reminders + APScheduler, Routines, Household
                </div>
              </div>
              <span className="badge badge-success">Active</span>
            </div>
            <div className="item-row">
              <div>
                <strong>Phase 2 – Voice, Safety & Advanced Agents</strong>
                <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                  faster-whisper (EN/TE), Web Speech TTS, Safety Check-ins, Trusted Contacts, Social, Memory
                </div>
              </div>
              <span className="badge badge-success">Active</span>
            </div>
            <div className="item-row">
              <div>
                <strong>Phase 3 – Production & Deployment</strong>
                <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                  PostgreSQL, Alembic, Security Hardening, Vercel & Render Deployment
                </div>
              </div>
              <span className="badge badge-neutral">Pending Approval</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
