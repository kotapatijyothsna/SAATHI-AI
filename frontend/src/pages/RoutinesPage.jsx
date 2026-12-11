import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, Edit2, Plus, Trash2 } from "lucide-react";
import api from "../services/api";

const TABS = [
  { key: "all", label: "All" },
  { key: "morning", label: "Morning" },
  { key: "evening", label: "Evening" },
  { key: "daily", label: "Daily" },
];

export default function RoutinesPage() {
  const [tasks, setTasks] = useState([]);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({
    title: "",
    routine_type: "morning",
    scheduled_time: "07:00",
    description: "",
    is_recurring: true,
  });

  const loadTasks = useCallback(async () => {
    try {
      const { data } = await api.get("/routines");
      setTasks(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load routines.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const resetForm = () => {
    setEditingId(null);
    setForm({
      title: "",
      routine_type: "morning",
      scheduled_time: "07:00",
      description: "",
      is_recurring: true,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const payload = {
      ...form,
      scheduled_time: form.scheduled_time || null,
      description: form.description || null,
    };
    try {
      if (editingId) {
        await api.put(`/routines/${editingId}`, payload);
      } else {
        await api.post("/routines", payload);
      }
      resetForm();
      loadTasks();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save routine task.");
    }
  };

  const startEdit = (task) => {
    setEditingId(task.id);
    setForm({
      title: task.title,
      routine_type: task.routine_type,
      scheduled_time: task.scheduled_time || "",
      description: task.description || "",
      is_recurring: task.is_recurring,
    });
  };

  const handleToggle = async (id) => {
    try {
      await api.patch(`/routines/${id}/complete`);
      loadTasks();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update task status.");
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/routines/${id}`);
      if (editingId === id) resetForm();
      loadTasks();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete routine task.");
    }
  };

  const visibleTasks = filter === "all" ? tasks : tasks.filter((t) => t.routine_type === filter);
  const completedCount = tasks.filter((t) => t.is_completed).length;
  const progress = tasks.length ? Math.round((completedCount / tasks.length) * 100) : 0;

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>My Routine</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Organize your morning, evening, and daily habits.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
          <strong style={{ fontSize: "0.95rem" }}>Daily Progress</strong>
          <span style={{ fontSize: "0.9rem", fontWeight: 600, color: "var(--teal)" }}>
            {completedCount} of {tasks.length} completed ({progress}%)
          </span>
        </div>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
      </div>

      <div className="grid-2" style={{ alignItems: "start" }}>
        {/* Form */}
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingId ? "Edit Routine Task" : "Add Routine Task"}
          </h3>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="routine-title">Task Name</label>
              <input
                id="routine-title"
                type="text"
                className="form-control"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., Morning walk for 20 minutes"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="routine-type">Routine Type</label>
                <select
                  id="routine-type"
                  className="form-control"
                  value={form.routine_type}
                  onChange={(e) => setForm({ ...form, routine_type: e.target.value })}
                >
                  <option value="morning">Morning</option>
                  <option value="evening">Evening</option>
                  <option value="daily">Daily</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="routine-time">Time (24h HH:MM)</label>
                <input
                  id="routine-time"
                  type="time"
                  className="form-control"
                  value={form.scheduled_time}
                  onChange={(e) => setForm({ ...form, scheduled_time: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="routine-desc">Notes (optional)</label>
              <input
                id="routine-desc"
                type="text"
                className="form-control"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Helpful details..."
              />
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary">
                <Plus size={16} />
                <span>{editingId ? "Save Changes" : "Add to Routine"}</span>
              </button>
              {editingId && (
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </div>

        {/* List */}
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <h3 className="card-title">Routine Tasks</h3>
            <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
              {TABS.map((t) => (
                <button
                  key={t.key}
                  type="button"
                  className={`btn btn-sm ${filter === t.key ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => setFilter(t.key)}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading tasks...</p>
          ) : visibleTasks.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No tasks in this view yet.</p>
          ) : (
            <div className="item-list">
              {visibleTasks.map((task) => (
                <div key={task.id} className={`item-row ${task.is_completed ? "completed" : ""}`}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", minWidth: 0 }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.2rem" }}
                      onClick={() => handleToggle(task.id)}
                      aria-label={`Toggle ${task.title}`}
                    >
                      {task.is_completed ? (
                        <CheckCircle2 size={20} color="var(--teal)" />
                      ) : (
                        <Circle size={20} color="var(--text-muted)" />
                      )}
                    </button>
                    <div>
                      <div
                        style={{
                          fontWeight: 600,
                          textDecoration: task.is_completed ? "line-through" : "none",
                        }}
                      >
                        {task.title}
                      </div>
                      <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        <span className="badge badge-neutral" style={{ marginRight: "0.4rem" }}>
                          {task.routine_type}
                        </span>
                        {task.scheduled_time || "Flexible"}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => startEdit(task)}
                      aria-label={`Edit ${task.title}`}
                    >
                      <Edit2 size={15} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDelete(task.id)}
                      aria-label={`Delete ${task.title}`}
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
