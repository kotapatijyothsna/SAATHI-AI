import { useCallback, useEffect, useState } from "react";
import { Calendar, CheckCircle2, Circle, Edit2, HeartHandshake, MapPin, Plus, Trash2 } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { playAlertSound } from "../services/soundService";
import api from "../services/api";

function defaultEventDate() {
  const d = new Date(Date.now() + 2 * 24 * 60 * 60 * 1000);
  return d.toISOString().slice(0, 10);
}

export default function SocialPage() {
  const { t } = useAccessibility();
  const [events, setEvents] = useState([]);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingEventId, setEditingEventId] = useState(null);

  const [eventForm, setEventForm] = useState({
    title: "",
    description: "",
    event_date: defaultEventDate(),
    event_time: "17:00",
    location_or_link: "",
    notes: "",
    attendance_status: "attending",
    reminder_at_event_time: true,
  });

  const [form, setForm] = useState({
    contact_name: "",
    occasion_type: "call",
    title: "",
    event_date: new Date().toISOString().slice(0, 10),
    is_recurring_yearly: false,
    notes: "",
  });

  const loadSocial = useCallback(async () => {
    try {
      const [evRes, remRes] = await Promise.all([
        api.get("/social/events"),
        api.get("/social/reminders"),
      ]);
      setEvents(evRes.data);
      setItems(remRes.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load social events and reminders.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSocial();
  }, [loadSocial]);

  const resetEventForm = () => {
    setEditingEventId(null);
    setEventForm({
      title: "",
      description: "",
      event_date: defaultEventDate(),
      event_time: "17:00",
      location_or_link: "",
      notes: "",
      attendance_status: "attending",
      reminder_at_event_time: true,
    });
  };

  const handleSaveEvent = async (e) => {
    e.preventDefault();
    setError("");
    const payload = {
      title: eventForm.title.trim(),
      description: eventForm.description.trim() || null,
      event_date: eventForm.event_date,
      event_time: eventForm.event_time,
      location_or_link: eventForm.location_or_link.trim() || null,
      notes: eventForm.notes.trim() || null,
      attendance_status: eventForm.attendance_status,
      reminder_at_event_time: eventForm.reminder_at_event_time,
    };
    try {
      if (editingEventId) {
        await api.put(`/social/events/${editingEventId}`, payload);
      } else {
        await api.post("/social/events", payload);
      }
      resetEventForm();
      loadSocial();
      playAlertSound(`event-saved-${Date.now()}`, "Meeting Reminder Scheduled");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save social event.");
    }
  };

  const startEditEvent = (ev) => {
    setEditingEventId(ev.id);
    setEventForm({
      title: ev.title,
      description: ev.description || "",
      event_date: ev.event_date,
      event_time: ev.event_time,
      location_or_link: ev.location_or_link || "",
      notes: ev.notes || "",
      attendance_status: ev.attendance_status,
      reminder_at_event_time: ev.reminder_at_event_time,
    });
  };

  const handleAttendance = async (eventId, nextStatus) => {
    try {
      await api.patch(`/social/events/${eventId}/attendance`, { attendance_status: nextStatus });
      loadSocial();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update attendance.");
    }
  };

  const handleDeleteEvent = async (id) => {
    try {
      await api.delete(`/social/events/${id}`);
      if (editingEventId === id) resetEventForm();
      loadSocial();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete event.");
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/social/reminders", {
        ...form,
        notes: form.notes || null,
      });
      setForm({
        contact_name: "",
        occasion_type: "call",
        title: "",
        event_date: new Date().toISOString().slice(0, 10),
        is_recurring_yearly: false,
        notes: "",
      });
      loadSocial();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create social reminder.");
    }
  };

  const handleToggle = async (id) => {
    try {
      await api.patch(`/social/reminders/${id}/complete`);
      loadSocial();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update reminder.");
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/social/reminders/${id}`);
      loadSocial();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete reminder.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Social Connection — Meetings, Events & Calls", "కుటుంబ సమావేశాలు & వేడుకలు")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Add meetings and events with attendance tracking and automatic 1-day-before reminders in your timezone.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Meetings & Events Section */}
      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingEventId ? "Edit Meeting / Event" : "Add Meeting or Event"}
          </h3>
          <form onSubmit={handleSaveEvent}>
            <div className="form-group">
              <label className="form-label" htmlFor="ev-title">Event or Meeting Name</label>
              <input
                id="ev-title"
                type="text"
                className="form-control"
                required
                value={eventForm.title}
                onChange={(e) => setEventForm({ ...eventForm, title: e.target.value })}
                placeholder="e.g., Family Meeting"
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="ev-desc">Event Description</label>
              <input
                id="ev-desc"
                type="text"
                className="form-control"
                value={eventForm.description}
                onChange={(e) => setEventForm({ ...eventForm, description: e.target.value })}
                placeholder="Catching up on festival plans"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-date">Date</label>
                <input
                  id="ev-date"
                  type="date"
                  className="form-control"
                  required
                  value={eventForm.event_date}
                  onChange={(e) => setEventForm({ ...eventForm, event_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-time">Time</label>
                <input
                  id="ev-time"
                  type="time"
                  className="form-control"
                  required
                  value={eventForm.event_time}
                  onChange={(e) => setEventForm({ ...eventForm, event_time: e.target.value })}
                />
              </div>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-loc">Location or Meeting Link</label>
                <input
                  id="ev-loc"
                  type="text"
                  className="form-control"
                  value={eventForm.location_or_link}
                  onChange={(e) => setEventForm({ ...eventForm, location_or_link: e.target.value })}
                  placeholder="Community Hall or https://meet..."
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-att">Attendance Status</label>
                <select
                  id="ev-att"
                  className="form-control"
                  value={eventForm.attendance_status}
                  onChange={(e) => setEventForm({ ...eventForm, attendance_status: e.target.value })}
                >
                  <option value="attending">Attending</option>
                  <option value="pending">Pending</option>
                  <option value="not_attending">Not Attending</option>
                </select>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="ev-notes">Notes</label>
              <input
                id="ev-notes"
                type="text"
                className="form-control"
                value={eventForm.notes}
                onChange={(e) => setEventForm({ ...eventForm, notes: e.target.value })}
                placeholder="Bring sweets / check agenda"
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="ev-attime"
                type="checkbox"
                checked={eventForm.reminder_at_event_time}
                onChange={(e) => setEventForm({ ...eventForm, reminder_at_event_time: e.target.checked })}
              />
              <label htmlFor="ev-attime" className="form-label" style={{ margin: 0 }}>
                Send an additional reminder at exact event time (1-day-before reminder is automatic)
              </label>
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary">
                <Plus size={16} />
                <span>{editingEventId ? "Update Event" : "Schedule Event"}</span>
              </button>
              {editingEventId && (
                <button type="button" className="btn btn-secondary" onClick={resetEventForm}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Calendar size={18} color="var(--primary)" />
              <h3 className="card-title">Upcoming Meetings & Events ({events.length})</h3>
            </div>
          </div>
          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading events...</p>
          ) : events.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No meetings or events added yet. Add one on the left to automatically schedule a 1-day-before reminder.
            </p>
          ) : (
            <div className="item-list">
              {events.map((ev) => (
                <div key={ev.id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.5rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", flexWrap: "wrap" }}>
                    <div>
                      <div style={{ fontWeight: 700 }}>{ev.title}</div>
                      <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
                        {ev.event_date} at {ev.event_time}
                        {ev.location_or_link && (
                          <span>
                            {" "}· <MapPin size={12} /> {ev.location_or_link}
                          </span>
                        )}
                      </div>
                      {ev.description && (
                        <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{ev.description}</div>
                      )}
                      {ev.event_reminders?.length > 0 && (
                        <div style={{ fontSize: "0.76rem", color: "var(--teal)", marginTop: "0.2rem" }}>
                          Reminders scheduled:{" "}
                          {ev.event_reminders
                            .map((r) => `${r.reminder_type === "day_before" ? "1 day before" : "at event"} (${new Date(r.scheduled_at).toLocaleString()})`)
                            .join(" · ")}
                        </div>
                      )}
                    </div>
                    <div style={{ display: "flex", gap: "0.3rem", alignItems: "center" }}>
                      <span
                        className={`badge ${
                          ev.attendance_status === "attending"
                            ? "badge-success"
                            : ev.attendance_status === "not_attending"
                            ? "badge-neutral"
                            : "badge-warning"
                        }`}
                      >
                        {ev.attendance_status.replace("_", " ")}
                      </span>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => startEditEvent(ev)} aria-label="Edit event">
                        <Edit2 size={14} />
                      </button>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDeleteEvent(ev.id)} aria-label="Delete event">
                        <Trash2 size={14} color="var(--danger)" />
                      </button>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                    {["attending", "pending", "not_attending"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        className={`btn btn-sm ${ev.attendance_status === st ? "btn-primary" : "btn-secondary"}`}
                        onClick={() => handleAttendance(ev.id, st)}
                      >
                        {st === "attending" ? "Attending" : st === "not_attending" ? "Not Attending" : "Pending"}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Existing Birthdays & Quick Social Reminders */}
      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>Add Birthday or Call Reminder</h3>
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label className="form-label" htmlFor="soc-contact">Person / Contact Name</label>
              <input
                id="soc-contact"
                type="text"
                className="form-control"
                required
                value={form.contact_name}
                onChange={(e) => setForm({ ...form, contact_name: e.target.value })}
                placeholder="e.g., Amma, Uncle Ravi"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="soc-type">Type</label>
                <select
                  id="soc-type"
                  className="form-control"
                  value={form.occasion_type}
                  onChange={(e) => setForm({ ...form, occasion_type: e.target.value })}
                >
                  <option value="call">Family / Friend Call</option>
                  <option value="birthday">Birthday</option>
                  <option value="occasion">Important Occasion</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="soc-date">Date</label>
                <input
                  id="soc-date"
                  type="date"
                  className="form-control"
                  required
                  value={form.event_date}
                  onChange={(e) => setForm({ ...form, event_date: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="soc-title">Reminder Title</label>
              <input
                id="soc-title"
                type="text"
                className="form-control"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., Sunday evening call with parents"
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="soc-notes">Notes (optional)</label>
              <input
                id="soc-notes"
                type="text"
                className="form-control"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                placeholder="Gift idea or topic to chat about"
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="soc-yearly"
                type="checkbox"
                checked={form.is_recurring_yearly}
                onChange={(e) => setForm({ ...form, is_recurring_yearly: e.target.checked })}
              />
              <label htmlFor="soc-yearly" className="form-label" style={{ margin: 0 }}>
                Repeat every year (for birthdays / anniversaries)
              </label>
            </div>

            <button type="submit" className="btn btn-primary">
              <Plus size={16} />
              <span>Save Social Reminder</span>
            </button>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <HeartHandshake size={18} color="var(--teal)" />
              <h3 className="card-title">Upcoming Calls & Birthdays</h3>
            </div>
          </div>

          {items.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No social reminders yet. Add a family call or birthday on the left.
            </p>
          ) : (
            <div className="item-list">
              {items.map((item) => (
                <div key={item.id} className={`item-row ${item.is_completed ? "completed" : ""}`}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.2rem" }}
                      onClick={() => handleToggle(item.id)}
                      aria-label={`Toggle ${item.title}`}
                    >
                      {item.is_completed ? (
                        <CheckCircle2 size={19} color="var(--teal)" />
                      ) : (
                        <Circle size={19} color="var(--text-muted)" />
                      )}
                    </button>
                    <div>
                      <div
                        style={{
                          fontWeight: 600,
                          textDecoration: item.is_completed ? "line-through" : "none",
                        }}
                      >
                        {item.title}
                      </div>
                      <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        <span className="badge badge-primary" style={{ marginRight: "0.4rem" }}>
                          {item.occasion_type}
                        </span>
                        {item.contact_name} · {item.event_date}
                        {item.is_recurring_yearly ? " · Yearly" : ""}
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDelete(item.id)}
                    aria-label={`Delete ${item.title}`}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
