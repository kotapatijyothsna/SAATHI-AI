import { useCallback, useEffect, useState } from "react";
import { Bell, Check, Volume2, VolumeX } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { playAlertSound, setSoundPrefs, unlockAudio } from "../services/soundService";
import api from "../services/api";

export default function NotificationsPage() {
  const { t } = useAccessibility();
  const [notifications, setNotifications] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [prefs, setPrefs] = useState({
    sound_enabled: true,
    sound_volume: 0.7,
    email_enabled: true,
    whatsapp_enabled: false,
  });
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [notifRes, prefRes, delRes] = await Promise.all([
        api.get("/notifications"),
        api.get("/notifications/preferences"),
        api.get("/safety/delivery-status"),
      ]);
      setNotifications(notifRes.data);
      setPrefs(prefRes.data);
      setDeliveries(delRes.data);
      setSoundPrefs({
        sound_enabled: prefRes.data.sound_enabled,
        sound_volume: prefRes.data.sound_volume,
      });
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load notifications.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSavePrefs = async (patch) => {
    const merged = { ...prefs, ...patch };
    setPrefs(merged);
    setSoundPrefs({
      sound_enabled: merged.sound_enabled,
      sound_volume: Number(merged.sound_volume),
    });
    try {
      const { data } = await api.put("/notifications/preferences", {
        sound_enabled: merged.sound_enabled,
        sound_volume: Number(merged.sound_volume),
        email_enabled: merged.email_enabled,
        whatsapp_enabled: merged.whatsapp_enabled,
      });
      setPrefs(data);
      setStatus("Sound and notification preferences saved.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save notification preferences.");
    }
  };

  const handleTestSound = async () => {
    setStatus("");
    await unlockAudio();
    const res = await playAlertSound(null, "SAATHI AI Test Alert Sound", true);
    if (res.played) {
      setStatus("Notification sound played cleanly.");
    } else if (res.reason === "disabled") {
      setStatus("Sound is currently turned off. Enable Alert Sound above first.");
    } else {
      setStatus("Browser blocked sound playback; visual alert displayed.");
    }
  };

  const markRead = async (id) => {
    try {
      await api.patch(`/notifications/${id}/read`);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      window.dispatchEvent(new Event("saathi-notifications-updated"));
    } catch {
      // ignore
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Notifications & Alert Sound", "నోటిఫికేషన్లు & అలర్ట్ సౌండ్")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Configure alert sounds, volume, and review all reminder, medication, meeting, and SOS delivery updates.",
            "అలర్ట్ సౌండ్, వాల్యూమ్ మార్చుకోండి మరియు అన్ని రిమైండర్ నోటిఫికేషన్లను చూడండి."
          )}
        </p>
      </div>

      {status && <div role="status" className="alert alert-success">{status}</div>}
      {error && <div role="alert" className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{t("Centralized Sound Settings", "సౌండ్ సెట్టింగ్స్")}</h3>
            <span className={`badge ${prefs.sound_enabled ? "badge-success" : "badge-neutral"}`}>
              {prefs.sound_enabled ? <Volume2 size={12} /> : <VolumeX size={12} />}
              <span>{prefs.sound_enabled ? "Sound On" : "Sound Off"}</span>
            </span>
          </div>

          <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
            <input
              id="np-sound"
              type="checkbox"
              checked={prefs.sound_enabled}
              onChange={(e) => handleSavePrefs({ sound_enabled: e.target.checked })}
            />
            <label htmlFor="np-sound" className="form-label" style={{ margin: 0 }}>
              Play chime sound for medications, routines, meetings, check-ins, and SOS alerts
            </label>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="np-vol">
              Notification Volume ({Math.round(Number(prefs.sound_volume) * 100)}%)
            </label>
            <input
              id="np-vol"
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={prefs.sound_volume}
              onChange={(e) => handleSavePrefs({ sound_volume: Number(e.target.value) })}
            />
          </div>

          <button type="button" className="btn btn-teal btn-sm" onClick={handleTestSound}>
            <Volume2 size={15} />
            <span>Test Notification Sound</span>
          </button>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Delivery Status ({deliveries.length})</h3>
          </div>
          {deliveries.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>No external notifications recorded yet.</p>
          ) : (
            <div className="item-list" style={{ maxHeight: "260px", overflowY: "auto" }}>
              {deliveries.slice(0, 10).map((d) => (
                <div key={d.id} className="item-row" style={{ fontSize: "0.84rem" }}>
                  <div>
                    <strong>{d.contact_name}</strong> ({d.channel.toUpperCase()})
                    <div style={{ color: "var(--text-muted)" }}>{d.detail}</div>
                  </div>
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
      </div>

      <div className="card">
        <div className="card-header">
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Bell size={18} color="var(--primary)" />
            <h3 className="card-title">Alert History ({notifications.length})</h3>
          </div>
        </div>
        {notifications.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No notifications yet.</p>
        ) : (
          <div className="item-list">
            {notifications.map((n) => (
              <div key={n.id} className="item-row">
                <div>
                  <div style={{ fontWeight: 600 }}>
                    {n.title}{" "}
                    <span className="badge badge-neutral">{n.notification_type}</span>
                    {n.is_test && <span className="badge badge-warning">TEST</span>}
                  </div>
                  <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>{n.message}</div>
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                    {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
                {!n.is_read ? (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => markRead(n.id)}>
                    <Check size={14} />
                    <span>Mark Read</span>
                  </button>
                ) : (
                  <span className="badge badge-neutral">Read</span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
