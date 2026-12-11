import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, Edit2, Info, Plus, Trash2 } from "lucide-react";
import api from "../services/api";

function defaultLocalDatetime() {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  d.setMinutes(0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function RemindersPage() {
  const [reminders, setReminders] = useState([]);
  const [filter, setFilter] = useState("upcoming");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({
    title: "",
    description: "",
    category: "general",
    remind_at: defaultLocalDatetime(),
    is_recurring: false,
    recurrence_pattern: "daily",
  });

  const loadReminders = useCallback(async () => {
    try {
      const { data } = await api.get("/reminders");
      setReminders(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load reminders.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadReminders();
  }, [loadReminders]);

  const resetForm = () => {
    setEditingId(null);
    setForm({
      title: "",
      description: "",
      category: "general",
      remind_at: defaultLocalDatetime(),
      is_recurring: false,
      recurrence_pattern: "daily",
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const isoUtc = new Date(form.remind_at).toISOString();
    const payload = {
      title: form.title,
      description: form.description || null,
      category: form.category,
      remind_at: isoUtc,
      is_recurring: form.is_recurring,
      recurrence_pattern: form.is_recurring ? form.recurrence_pattern : null,
    };

    try {
      if (editingId) {
        await api.put(`/reminders/${editingId}`, payload);
      } else {
        await api.post("/reminders", payload);
      }
      resetForm();
      loadReminders();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save reminder.");
    }
  };

  const startEdit = (rem) => {
    const dt = new Date(rem.remind_at);
    const pad = (n) => String(n).padStart(2, "0");
    const localStr = `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
    setEditingId(rem.id);
    setForm({
      title: rem.title,
      description: rem.description || "",
      category: rem.category,
      remind_at: localStr,
      is_recurring: rem.is_recurring,
      recurrence_pattern: rem.recurrence_pattern || "daily",
    });
  };

  const handleComplete = async (id) => {
    try {
      await api.patch(`/reminders/${id}/complete`);
      loadReminders();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update reminder.");
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/reminders/${id}`);
      if (editingId === id) resetForm();
      loadReminders();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete reminder.");
    }
  };

  const visible = reminders.filter((r) => {
    if (filter === "upcoming") return !r.is_completed;
    if (filter === "completed") return r.is_completed;
    return true;
  });

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Smart & Health Reminders</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Persistent scheduled reminders powered by APScheduler.
        </p>
      </div>

      <div className="alert alert-info">
        <Info size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Health Safety Note:</strong> Medication reminders follow only the schedule and
          instructions you enter. SAATHI AI never diagnoses conditions or changes dosages.
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingId ? "Edit Reminder" : "Create Reminder"}
          </h3>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="rem-title">Title</label>
              <input
                id="rem-title"
                type="text"
                className="form-control"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., Take Vitamin D (per prescription)"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="rem-cat">Category</label>
                <select
                  id="rem-cat"
                  className="form-control"
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                >
                  <option value="general">General</option>
                  <option value="medication">Medication</option>
                  <option value="appointment">Appointment</option>
                  <option value="water">Water</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="rem-dt">Date & Time</label>
                <input
                  id="rem-dt"
                  type="datetime-local"
                  className="form-control"
                  required
                  value={form.remind_at}
                  onChange={(e) => setForm({ ...form, remind_at: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="rem-desc">Instructions / Notes</label>
              <input
                id="rem-desc"
                type="text"
                className="form-control"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Optional notes..."
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="rem-rec"
                type="checkbox"
                checked={form.is_recurring}
                onChange={(e) => setForm({ ...form, is_recurring: e.target.checked })}
              />
              <label htmlFor="rem-rec" className="form-label" style={{ margin: 0 }}>
                Repeat automatically
              </label>
              {form.is_recurring && (
                <select
                  className="form-control"
                  style={{ width: "auto" }}
                  value={form.recurrence_pattern}
                  onChange={(e) => setForm({ ...form, recurrence_pattern: e.target.value })}
                >
                  <option value="hourly">Hourly</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                </select>
              )}
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary">
                <Plus size={16} />
                <span>{editingId ? "Update Reminder" : "Save Reminder"}</span>
              </button>
              {editingId && (
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </div>

        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <h3 className="card-title">Your Reminders</h3>
            <div style={{ display: "flex", gap: "0.35rem" }}>
              {["upcoming", "completed", "all"].map((tab) => (
                <button
                  key={tab}
                  type="button"
                  className={`btn btn-sm ${filter === tab ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => setFilter(tab)}
                >
                  {tab[0].toUpperCase() + tab.slice(1)}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading reminders...</p>
          ) : visible.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No reminders in this list.</p>
          ) : (
            <div className="item-list">
              {visible.map((rem) => (
                <div key={rem.id} className={`item-row ${rem.is_completed ? "completed" : ""}`}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.2rem" }}
                      onClick={() => handleComplete(rem.id)}
                      aria-label={`Toggle ${rem.title}`}
                    >
                      {rem.is_completed ? (
                        <CheckCircle2 size={20} color="var(--teal)" />
                      ) : (
                        <Circle size={20} color="var(--text-muted)" />
                      )}
                    </button>
                    <div>
                      <div
                        style={{
                          fontWeight: 600,
                          textDecoration: rem.is_completed ? "line-through" : "none",
                        }}
                      >
                        {rem.title}
                      </div>
                      <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        <span className="badge badge-primary" style={{ marginRight: "0.4rem" }}>
                          {rem.category}
                        </span>
                        {new Date(rem.remind_at).toLocaleString()}
                        {rem.is_recurring ? ` · ${rem.recurrence_pattern}` : ""}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => startEdit(rem)}
                      aria-label={`Edit ${rem.title}`}
                    >
                      <Edit2 size={15} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDelete(rem.id)}
                      aria-label={`Delete ${rem.title}`}
                    >
                      <Trash2 size={15} />
                    </button>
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
