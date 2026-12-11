import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, HeartHandshake, Plus, Trash2 } from "lucide-react";
import api from "../services/api";

export default function SocialPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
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
      const { data } = await api.get("/social/reminders");
      setItems(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load social reminders.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSocial();
  }, [loadSocial]);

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
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Social Connections</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Stay connected with family calls, birthdays, and meaningful occasions.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>Add Social Reminder</h3>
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
              <h3 className="card-title">Upcoming Calls & Occasions</h3>
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading social reminders...</p>
          ) : items.length === 0 ? (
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
