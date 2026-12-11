import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  MapPin,
  Phone,
  Play,
  Plus,
  ShieldCheck,
  Users,
} from "lucide-react";
import EmergencyInfoCard from "../components/EmergencyInfoCard";
import SafetySettings from "../components/SafetySettings";
import SOSButton from "../components/SOSButton";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

function defaultCheckinDatetime() {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  d.setMinutes(0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function SafetyPage() {
  const { t } = useAccessibility();
  const [checkins, setCheckins] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [sosEvents, setSosEvents] = useState([]);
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

  // Nearby Verified Emergency Facilities
  const [facilityCategory, setFacilityCategory] = useState("all");
  const [coords, setCoords] = useState(null);
  const [nearbyData, setNearbyData] = useState(null);
  const [loadingNearby, setLoadingNearby] = useState(false);
  const [nearbyError, setNearbyError] = useState("");

  const [cardRefreshKey, setCardRefreshKey] = useState(0);

  const loadData = useCallback(async () => {
    try {
      const [cRes, tcRes, delRes, sosRes] = await Promise.all([
        api.get("/safety/checkins"),
        api.get("/safety/contacts"),
        api.get("/safety/delivery-status"),
        api.get("/safety/sos"),
      ]);
      setCheckins(cRes.data);
      setContacts(tcRes.data);
      setDeliveries(delRes.data);
      setSosEvents(sosRes.data);
      setCardRefreshKey((k) => k + 1);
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

  const fetchNearbyFacilities = async (lat, lon, cat = facilityCategory) => {
    setLoadingNearby(true);
    setNearbyError("");
    try {
      const { data } = await api.get("/safety/nearby-facilities", {
        params: { lat, lon, radius_meters: 5000, category: cat },
      });
      setNearbyData(data);
      if (data.error) setNearbyError(data.error);
    } catch (err) {
      setNearbyError(err.response?.data?.detail || "Could not load nearby emergency services.");
    } finally {
      setLoadingNearby(false);
    }
  };

  const handleFindNearby = (cat = facilityCategory) => {
    setNearbyError("");
    if (coords) {
      fetchNearbyFacilities(coords.latitude, coords.longitude, cat);
      return;
    }
    if (!("geolocation" in navigator)) {
      setNearbyError("Browser geolocation is unavailable on this device.");
      return;
    }
    setLoadingNearby(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const next = { latitude: pos.coords.latitude, longitude: pos.coords.longitude };
        setCoords(next);
        fetchNearbyFacilities(next.latitude, next.longitude, cat);
      },
      (err) => {
        setLoadingNearby(false);
        setNearbyError(`GPS permission required to locate nearby facilities (${err.message}).`);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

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
          ? "Test-mode check-in created."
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
      setNotice("Simulated check-in notification sent.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not trigger test notification.");
    }
  };

  const handleAcknowledgeDelivery = async (statusId) => {
    try {
      await api.post(`/safety/delivery-status/${statusId}/acknowledge`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not record acknowledgement.");
    }
  };

  const handleReportFalseAlarm = async (eventId) => {
    const reason = window.prompt("Please describe why this alert was a false alarm:");
    if (!reason || !reason.trim()) return;
    try {
      await api.post(`/safety/sos/${eventId}/false-alarm`, { reason: reason.trim() });
      setNotice("False alarm reported and recorded in audit log.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not report false alarm.");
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
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
            {t("SOS Emergency & Safety Check-ins", "SOS అత్యవసర సహాయం & సేఫ్టీ")}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            {t(
              "Trigger confirmed SOS alerts with GPS & maps link, locate nearby hospitals/police/fire stations, and manage check-ins.",
              "GPS లొకేషన్‌తో SOS పంపండి, సమీప ఆసుపత్రులు/పోలీస్/ఫైర్ స్టేషన్లు చూడండి."
            )}
          </p>
        </div>
        <Link to="/contacts" className="btn btn-secondary btn-sm">
          <Users size={15} />
          <span>Trusted Contacts ({contacts.length}, {consentedCount} with alerts on)</span>
        </Link>
      </div>

      {/* Prominent SOS Emergency Trigger */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <SOSButton
          onEventCreated={() => loadData()}
          onLocationFound={(loc) => {
            setCoords(loc);
            fetchNearbyFacilities(loc.latitude, loc.longitude, facilityCategory);
          }}
        />
      </div>

      {/* Emergency Contact Card with Approved Address, 112 & Consented Contacts */}
      <div style={{ marginBottom: "1.25rem" }}>
        <EmergencyInfoCard refreshKey={cardRefreshKey} />
      </div>

      {/* Nearby Verified Emergency Facilities */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <MapPin size={18} color="var(--danger)" />
            <h3 className="card-title">Nearby Emergency Facilities (Hospitals, Police, Fire)</h3>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <select
              aria-label="Filter nearby emergency facility type"
              className="form-control"
              style={{ width: "auto" }}
              value={facilityCategory}
              onChange={(e) => {
                const nextCat = e.target.value;
                setFacilityCategory(nextCat);
                if (coords) fetchNearbyFacilities(coords.latitude, coords.longitude, nextCat);
              }}
            >
              <option value="all">All Facilities</option>
              <option value="hospital">Hospitals</option>
              <option value="police">Police Stations</option>
              <option value="fire_station">Fire Stations</option>
            </select>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => handleFindNearby(facilityCategory)}
              disabled={loadingNearby}
            >
              <MapPin size={14} />
              <span>{loadingNearby ? "Searching Nearby..." : "Find Nearby Facilities"}</span>
            </button>
          </div>
        </div>

        <p style={{ margin: "0 0 0.75rem", fontSize: "0.84rem", color: "var(--text-secondary)" }}>
          {nearbyData?.safety_note ||
            "SAATHI AI never shares private user details automatically with nearby facilities. Open Directions or call a verified public facility directly."}
        </p>

        {nearbyError && <div className="alert alert-warning">{nearbyError}</div>}

        {nearbyData?.facilities?.length > 0 && (
          <div className="item-list">
            {nearbyData.facilities.map((fac, idx) => (
              <div key={`${fac.name}-${idx}`} className="item-row" style={{ flexWrap: "wrap" }}>
                <div>
                  <div style={{ fontWeight: 600 }}>
                    {fac.name}{" "}
                    <span className="badge badge-primary">{fac.category.replace("_", " ")}</span>{" "}
                    <span className="badge badge-neutral">{fac.distance_km} km</span>
                  </div>
                  <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                    {fac.address} · {fac.source}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                  <a
                    href={fac.directions_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-teal btn-sm"
                  >
                    <ExternalLink size={14} />
                    <span>Directions</span>
                  </a>
                  {fac.phone && (
                    <a href={`tel:${fac.phone}`} className="btn btn-secondary btn-sm">
                      <Phone size={14} />
                      <span>Call ({fac.phone})</span>
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="alert alert-info">
        <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Safety Policy:</strong> A missed check-in does <em>not</em> prove an emergency.
          SAATHI AI never detects falls/accidents without hardware, never contacts anyone without explicit
          user consent, and never automatically contacts emergency services (108/112/911).
        </div>
      </div>

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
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

      {/* Escalation Settings & Delivery Status vs Human Acknowledgement */}
      <div className="grid-2" style={{ alignItems: "start" }}>
        <SafetySettings />

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Email & WhatsApp Delivery vs Acknowledgement</h3>
            <span className="badge badge-neutral">{sosEvents.length} SOS / {deliveries.length} Deliveries</span>
          </div>

          {deliveries.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No alert deliveries logged yet. Trigger a Test Mode SOS above to inspect delivery tracking.
            </p>
          ) : (
            <div className="item-list">
              {deliveries.slice(0, 10).map((d) => (
                <div key={d.id} className="item-row" style={{ flexDirection: "column", alignItems: "flex-start", gap: "0.35rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", width: "100%", flexWrap: "wrap", gap: "0.4rem" }}>
                    <strong>{d.contact_name} ({d.channel.toUpperCase()})</strong>
                    <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                      <span
                        className={`badge ${
                          d.delivery_state === "delivered"
                            ? "badge-success"
                            : d.delivery_state === "queued"
                            ? "badge-neutral"
                            : d.delivery_state === "simulated_test"
                            ? "badge-warning"
                            : "badge-danger"
                        }`}
                      >
                        Delivery: {d.delivery_state}
                      </span>
                      <span className={`badge ${d.acknowledged ? "badge-success" : "badge-warning"}`}>
                        {d.acknowledged ? "Seen by contact" : "Not seen yet"}
                      </span>
                    </div>
                  </div>
                  {d.detail && (
                    <span style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{d.detail}</span>
                  )}
                  {!d.acknowledged && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleAcknowledgeDelivery(d.id)}
                    >
                      <CheckCircle2 size={14} />
                      <span>Mark as seen by contact</span>
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}

          {sosEvents.length > 0 && (
            <div style={{ marginTop: "1rem", borderTop: "1px solid var(--border)", paddingTop: "0.85rem" }}>
              <h4 style={{ margin: "0 0 0.5rem", fontSize: "0.92rem" }}>Recent SOS Events & False-Alarm Reporting</h4>
              <div className="item-list">
                {sosEvents.slice(0, 5).map((ev) => (
                  <div key={ev.id} className="item-row" style={{ flexWrap: "wrap" }}>
                    <div style={{ fontSize: "0.84rem" }}>
                      <strong>Alert #{ev.id}</strong> · {ev.status}
                      {ev.is_test_mode ? " [TEST]" : ""}
                      {ev.is_false_alarm ? ` (False Alarm: ${ev.false_alarm_reason})` : ""}
                    </div>
                    {!ev.is_false_alarm && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => handleReportFalseAlarm(ev.id)}
                      >
                        Report False Alarm
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
