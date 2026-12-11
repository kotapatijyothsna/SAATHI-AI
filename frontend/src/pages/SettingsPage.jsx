import { useState } from "react";
import { Accessibility, Save } from "lucide-react";
import SafetySettings from "../components/SafetySettings";
import { useAccessibility } from "../context/AccessibilityContext";
import { useAuth } from "../context/AuthContext";

export default function SettingsPage() {
  const { user, updateProfile } = useAuth();
  const { updateAccessibility, t } = useAccessibility();

  const [form, setForm] = useState({
    full_name: user?.full_name || "",
    preferred_language: user?.profile?.preferred_language || "en",
    timezone: user?.profile?.timezone || "Asia/Kolkata",
    living_situation: user?.profile?.living_situation || "",
    phone_number: user?.profile?.phone_number || "",
    bio: user?.profile?.bio || "",
    notifications_enabled: user?.profile?.notifications_enabled ?? true,
    font_scale: user?.profile?.font_scale || "normal",
    high_contrast: user?.profile?.high_contrast ?? false,
    captions_enabled: user?.profile?.captions_enabled ?? true,
    speech_rate: user?.profile?.speech_rate ?? 1.0,
    elderly_mode: user?.profile?.elderly_mode ?? false,
    low_literacy_mode: user?.profile?.low_literacy_mode ?? false,
    home_address: user?.profile?.home_address || "",
    preferred_hospital: user?.profile?.preferred_hospital || "",
    emergency_medical_notes: user?.profile?.emergency_medical_notes || "",
    share_address_in_emergency: user?.profile?.share_address_in_emergency ?? true,
    share_medical_notes_in_emergency: user?.profile?.share_medical_notes_in_emergency ?? false,
    share_daily_summary: user?.profile?.share_daily_summary ?? false,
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
      const payload = { ...form, speech_rate: Number(form.speech_rate) };
      await updateProfile(payload);
      await updateAccessibility({
        preferred_language: payload.preferred_language,
        font_scale: payload.font_scale,
        high_contrast: payload.high_contrast,
        captions_enabled: payload.captions_enabled,
        speech_rate: payload.speech_rate,
        elderly_mode: payload.elderly_mode,
        low_literacy_mode: payload.low_literacy_mode,
      });
      setStatus(t("Profile and accessibility preferences saved.", "ప్రొఫైల్ & యాక్సెసిబిలిటీ సెట్టింగ్స్ సేవ్ అయ్యాయి."));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Profile, Accessibility & Settings", "ప్రొఫైల్, యాక్సెసిబిలిటీ & సెట్టింగ్స్")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Customize readability, speech rate, captions, elderly-friendly views, and safety escalation.",
            "ఫాంట్ పరిమాణం, హై కాంట్రాస్ట్, క్యాప్షన్లు, పెద్దల మోడ్ మరియు సేఫ్టీ సెట్టింగ్స్ మార్చుకోండి."
          )}
        </p>
      </div>

      {status && <div role="status" className="alert alert-success">{status}</div>}
      {error && <div role="alert" className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>Personal & Accessibility Preferences</h3>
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
                  <option value="te">Telugu (తెలుగు)</option>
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

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="set-font">Font Size</label>
                <select
                  id="set-font"
                  className="form-control"
                  value={form.font_scale}
                  onChange={(e) => setForm({ ...form, font_scale: e.target.value })}
                >
                  <option value="normal">Normal (Default)</option>
                  <option value="large">Large</option>
                  <option value="xlarge">Extra Large</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="set-rate">
                  Speech Rate ({Number(form.speech_rate).toFixed(1)}x)
                </label>
                <input
                  id="set-rate"
                  type="range"
                  min="0.7"
                  max="1.4"
                  step="0.1"
                  value={form.speech_rate}
                  onChange={(e) => setForm({ ...form, speech_rate: Number(e.target.value) })}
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

            <div className="form-group">
              <label className="form-label" htmlFor="set-addr">Home Address (for Emergency Card)</label>
              <input
                id="set-addr"
                type="text"
                className="form-control"
                value={form.home_address}
                onChange={(e) => setForm({ ...form, home_address: e.target.value })}
                placeholder="Flat/House No, Street, Landmark, City"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="set-hosp">Preferred Hospital</label>
                <input
                  id="set-hosp"
                  type="text"
                  className="form-control"
                  value={form.preferred_hospital}
                  onChange={(e) => setForm({ ...form, preferred_hospital: e.target.value })}
                  placeholder="e.g., Apollo / AIIMS"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="set-med-notes">User-Entered Emergency Medical Notes</label>
                <input
                  id="set-med-notes"
                  type="text"
                  className="form-control"
                  value={form.emergency_medical_notes}
                  onChange={(e) => setForm({ ...form, emergency_medical_notes: e.target.value })}
                  placeholder="e.g., Blood group O+, no penicillin"
                />
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem", marginBottom: "1rem" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.high_contrast}
                  onChange={(e) => setForm({ ...form, high_contrast: e.target.checked })}
                />
                <span>High-Contrast Mode</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.captions_enabled}
                  onChange={(e) => setForm({ ...form, captions_enabled: e.target.checked })}
                />
                <span>Show Live Spoken Captions</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.elderly_mode}
                  onChange={(e) => setForm({ ...form, elderly_mode: e.target.checked })}
                />
                <span>Elderly-Friendly Dashboard (Large Buttons & Minimal Navigation)</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.low_literacy_mode}
                  onChange={(e) => setForm({ ...form, low_literacy_mode: e.target.checked })}
                />
                <span>Low Digital-Literacy Mode (Step-by-Step Guided Assistance)</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.notifications_enabled}
                  onChange={(e) => setForm({ ...form, notifications_enabled: e.target.checked })}
                />
                <span>Enable in-app and email reminder & safety notifications</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.share_address_in_emergency}
                  onChange={(e) => setForm({ ...form, share_address_in_emergency: e.target.checked })}
                />
                <span>Show Home Address on Emergency Contact Card</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.share_medical_notes_in_emergency}
                  onChange={(e) => setForm({ ...form, share_medical_notes_in_emergency: e.target.checked })}
                />
                <span>Show User-Entered Medical Notes on Emergency Contact Card</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem" }}>
                <input
                  type="checkbox"
                  checked={form.share_daily_summary}
                  onChange={(e) => setForm({ ...form, share_daily_summary: e.target.checked })}
                />
                <span>Allow Consented Daily/Weekly Summaries for Family Circle</span>
              </label>
            </div>

            <button type="submit" className="btn btn-primary" disabled={saving}>
              <Save size={16} />
              <span>{saving ? "Saving..." : "Save All Preferences"}</span>
            </button>
          </form>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <SafetySettings />

          <div className="card">
            <div className="card-header">
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <Accessibility size={18} color="var(--teal)" />
                <h3 className="card-title">Accessibility & Safety Summary</h3>
              </div>
            </div>
            <p style={{ margin: 0, fontSize: "0.88rem", color: "var(--text-secondary)" }}>
              All accessibility settings (font scale, high contrast, speech rate, captions, elderly mode,
              and low digital-literacy guided mode) persist to your account profile in the database.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
