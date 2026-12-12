import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  Edit3,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import { getCategoryIcon, journeyStatusBadge, priorityBadge } from "../components/careJourneyIcons";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

export default function JourneyDetailPage() {
  const { journeyId } = useParams();
  const navigate = useNavigate();
  const { t } = useAccessibility();

  const [journey, setJourney] = useState(null);
  const [categories, setCategories] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({ title: "", description: "", category: "", start_date: "", end_date: "" });

  const [newTask, setNewTask] = useState({
    title: "",
    description: "",
    task_category: "general",
    priority: "medium",
    frequency: "daily",
    reminder_enabled: true,
    reminder_time: "09:00",
  });

  const [checkIn, setCheckIn] = useState({
    mood_score: 4,
    energy_level: 4,
    status_label: "good",
    notes: "",
    feedback: "",
  });

  const loadAll = useCallback(async () => {
    try {
      const [jRes, cRes, sRes] = await Promise.all([
        api.get(`/v1/care-journeys/${journeyId}`),
        api.get("/v1/care-journeys/categories"),
        api.get(`/v1/care-journeys/${journeyId}/summary`),
      ]);
      setJourney(jRes.data);
      setCategories(cRes.data);
      setSummary(sRes.data);
      setEditForm({
        title: jRes.data.title || "",
        description: jRes.data.description || "",
        category: jRes.data.category || "medical_care",
        start_date: jRes.data.start_date || "",
        end_date: jRes.data.end_date || "",
      });
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load Care Journey details.");
    } finally {
      setLoading(false);
    }
  }, [journeyId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleStatusChange = async (newStatus) => {
    setBusy(true);
    setError("");
    try {
      await api.put(`/v1/care-journeys/${journeyId}`, { status: newStatus });
      setNotice(`Journey status updated to ${newStatus}.`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update journey status.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.put(`/v1/care-journeys/${journeyId}`, {
        title: editForm.title,
        description: editForm.description,
        category: editForm.category,
        start_date: editForm.start_date || null,
        end_date: editForm.end_date || null,
      });
      setEditing(false);
      setNotice("Care Journey updated.");
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save changes.");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteJourney = async () => {
    if (!window.confirm(`Delete "${journey.title}" and all its tasks/reminders?`)) return;
    setBusy(true);
    try {
      await api.delete(`/v1/care-journeys/${journeyId}`);
      navigate("/journeys");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete journey.");
      setBusy(false);
    }
  };

  const handleRegeneratePlan = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const { data } = await api.post(`/v1/care-journeys/${journeyId}/generate-plan`, {
        regenerate: true,
        allow_demo_fallback: true,
      });
      setNotice(
        data.notice ||
          (data.ai_generated ? "AI Care Plan generated using Gemini." : "Starter Care Plan generated.")
      );
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to generate care plan.");
    } finally {
      setBusy(false);
    }
  };

  const handleAddTask = async (e) => {
    e.preventDefault();
    if (!newTask.title.trim()) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/v1/care-journeys/${journeyId}/tasks`, {
        title: newTask.title.trim(),
        description: newTask.description.trim() || null,
        task_category: newTask.task_category,
        priority: newTask.priority,
        frequency: newTask.frequency,
        reminder_enabled: newTask.reminder_enabled,
        reminder_time: newTask.reminder_enabled ? newTask.reminder_time : null,
        escalate_on_miss: newTask.task_category === "medication",
      });
      setNewTask({
        title: "",
        description: "",
        task_category: "general",
        priority: "medium",
        frequency: "daily",
        reminder_enabled: true,
        reminder_time: "09:00",
      });
      setNotice("Task added and reminder synced.");
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add task.");
    } finally {
      setBusy(false);
    }
  };

  const handleTaskAction = async (task, nextStatus) => {
    setError("");
    try {
      await api.patch(`/v1/care-journeys/${journeyId}/tasks/${task.id}`, {
        status: nextStatus,
        is_completed: nextStatus === "completed",
      });
      setNotice(`Task "${task.title}" marked as ${nextStatus}.`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update task.");
    }
  };

  const handleDeleteTask = async (taskId) => {
    try {
      await api.delete(`/v1/care-journeys/${journeyId}/tasks/${taskId}`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete task.");
    }
  };

  const handleCheckInSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post(`/v1/care-journeys/${journeyId}/check-ins`, {
        mood_score: Number(checkIn.mood_score),
        energy_level: Number(checkIn.energy_level),
        status_label: checkIn.status_label,
        notes: checkIn.notes.trim() || null,
        feedback: checkIn.feedback.trim() || null,
        apply_ai_adjustments: true,
      });
      setCheckIn({ mood_score: 4, energy_level: 4, status_label: "good", notes: "", feedback: "" });
      setNotice(data.ai_response || "Daily check-in saved!");
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save check-in.");
    } finally {
      setBusy(false);
    }
  };

  const handleRefreshSummary = async () => {
    setBusy(true);
    setError("");
    try {
      const { data } = await api.get(`/v1/care-journeys/${journeyId}/summary`, { params: { refresh: true } });
      setSummary(data);
      setNotice("Progress insights refreshed.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not refresh AI summary.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="card">Loading Care Journey...</div>;
  if (!journey) return <div className="alert alert-error">{error || "Care Journey not found."}</div>;

  const CatIcon = getCategoryIcon(journey.category_icon);
  const pendingTasks = journey.tasks.filter((tItem) => !tItem.is_completed && tItem.status !== "skipped");
  const completedTasks = journey.tasks.filter((tItem) => tItem.is_completed || tItem.status === "skipped");
  const aiPlan = journey.ai_plan;

  return (
    <div>
      <div style={{ marginBottom: "1rem", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
        <Link to="/journeys" className="btn btn-secondary btn-sm">
          <ArrowLeft size={15} />
          <span>{t("All Care Journeys", "అన్ని కేర్ ప్రయాణాలు")}</span>
        </Link>

        <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing((v) => !v)}>
            <Edit3 size={14} /> <span>Edit</span>
          </button>
          {journey.status === "active" && (
            <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={() => handleStatusChange("paused")}>
              <PauseCircle size={14} /> <span>Pause</span>
            </button>
          )}
          {journey.status === "paused" && (
            <button type="button" className="btn btn-teal btn-sm" disabled={busy} onClick={() => handleStatusChange("active")}>
              <PlayCircle size={14} /> <span>Resume</span>
            </button>
          )}
          {journey.status !== "completed" && (
            <button type="button" className="btn btn-primary btn-sm" disabled={busy} onClick={() => handleStatusChange("completed")}>
              <CheckCircle2 size={14} /> <span>Mark Completed</span>
            </button>
          )}
          <button type="button" className="btn btn-danger btn-sm" disabled={busy} onClick={handleDeleteJourney}>
            <Trash2 size={14} /> <span>Delete</span>
          </button>
        </div>
      </div>

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {/* Journey Overview */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <div style={{ padding: "0.65rem", borderRadius: "var(--radius-sm)", background: "var(--primary-soft)", color: "var(--primary)" }}>
              <CatIcon size={24} />
            </div>
            <div>
              <h1 style={{ margin: 0, fontSize: "1.4rem" }}>{journey.title}</h1>
              <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                {journey.category_name} ·{" "}
                <Calendar size={13} style={{ verticalAlign: "text-bottom" }} />{" "}
                {journey.start_date || "Today"}{journey.end_date ? ` → ${journey.end_date}` : " (Ongoing)"}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", alignItems: "center" }}>
            <span className={`badge ${journeyStatusBadge(journey.status)}`}>{journey.status.toUpperCase()}</span>
            <span className="badge badge-neutral">
              {journey.extraction_source === "gemini" ? "Gemini AI Plan" : "Structured Plan"}
            </span>
          </div>
        </div>

        <p style={{ margin: "0 0 1rem", color: "var(--text-secondary)" }}>{journey.description}</p>

        {journey.agents_used?.length > 0 && (
          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", alignItems: "center", marginBottom: "1rem" }}>
            <span style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>Coordinating AI Agents:</span>
            {journey.agents_used.map((a) => (
              <span key={a} className="badge badge-teal">{a.replace("_", " ")}</span>
            ))}
          </div>
        )}

        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.88rem", marginBottom: "0.35rem" }}>
          <strong>Progress: {journey.progress_percentage}%</strong>
          <span>
            {journey.task_counts.completed} completed · {journey.task_counts.pending} pending · {journey.task_counts.missed} missed
          </span>
        </div>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${journey.progress_percentage}%` }} />
        </div>

        {editing && (
          <form onSubmit={handleSaveEdit} style={{ marginTop: "1rem", paddingTop: "1rem", borderTop: "1px solid var(--border)" }}>
            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label">Title</label>
                <input className="form-control" required value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Category</label>
                <select className="form-control" value={editForm.category} onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}>
                  {categories.map((c) => (
                    <option key={c.slug} value={c.slug}>{c.name}</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Start Date</label>
                <input type="date" className="form-control" value={editForm.start_date} onChange={(e) => setEditForm({ ...editForm, start_date: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">End Date (optional)</label>
                <input type="date" className="form-control" value={editForm.end_date} onChange={(e) => setEditForm({ ...editForm, end_date: e.target.value })} />
              </div>
            </div>
            <div className="form-group">
              <label className="form-label">Description</label>
              <textarea className="form-control" rows={2} required value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} />
            </div>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>Save Changes</button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(false)}>Cancel</button>
            </div>
          </form>
        )}
      </div>

      {/* AI Care Plan & Insights */}
      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Sparkles size={18} color="var(--primary)" />
              <h3 className="card-title">AI-Generated Care Plan</h3>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={handleRegeneratePlan}>
              <RefreshCw size={14} /> <span>{aiPlan ? "Regenerate Plan" : "Generate AI Plan"}</span>
            </button>
          </div>

          {!aiPlan ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No AI plan generated yet. Click &ldquo;Generate AI Plan&rdquo; above to create structured steps and reminders.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", fontSize: "0.9rem" }}>
              <p style={{ margin: 0 }}><strong>Overview:</strong> {aiPlan.overview}</p>
              {aiPlan.goals?.length > 0 && (
                <div>
                  <strong>Goals:</strong>
                  <ul style={{ margin: "0.25rem 0 0 1.2rem" }}>
                    {aiPlan.goals.map((g, i) => <li key={i}>{g}</li>)}
                  </ul>
                </div>
              )}
              {aiPlan.daily_schedule?.length > 0 && (
                <div>
                  <strong>Suggested Daily Rhythm:</strong>
                  <ul style={{ margin: "0.25rem 0 0 1.2rem" }}>
                    {aiPlan.daily_schedule.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
              )}
              {aiPlan.weekly_focus && (
                <div><strong>Weekly Focus:</strong> {aiPlan.weekly_focus}</div>
              )}
              {aiPlan.recommendations?.length > 0 && (
                <div>
                  <strong>Recommendations:</strong>
                  <ul style={{ margin: "0.25rem 0 0 1.2rem" }}>
                    {aiPlan.recommendations.map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                </div>
              )}
              {aiPlan.safety_notice && (
                <div className="alert alert-info" style={{ marginBottom: 0, fontSize: "0.82rem" }}>
                  <ShieldAlert size={16} style={{ flexShrink: 0 }} />
                  <span>{aiPlan.safety_notice}</span>
                </div>
              )}
            </div>
          )}
        </div>

        {/* AI Progress Insights */}
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <h3 className="card-title">AI Progress Insights</h3>
            <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={handleRefreshSummary}>
              <RefreshCw size={14} /> <span>Refresh Insights</span>
            </button>
          </div>
          {summary ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem", fontSize: "0.9rem" }}>
              <p style={{ margin: 0 }}>{summary.summary}</p>
              {summary.highlights?.length > 0 && (
                <div>
                  <strong>Highlights:</strong>
                  <ul style={{ margin: "0.2rem 0 0 1.2rem" }}>
                    {summary.highlights.map((h, i) => <li key={i}>{h}</li>)}
                  </ul>
                </div>
              )}
              {summary.next_steps?.length > 0 && (
                <div>
                  <strong>Recommended Next Steps:</strong>
                  <ul style={{ margin: "0.2rem 0 0 1.2rem" }}>
                    {summary.next_steps.map((n, i) => <li key={i}>{n}</li>)}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <p style={{ color: "var(--text-muted)" }}>No summary yet.</p>
          )}
        </div>
      </div>

      {/* Tasks & Reminders */}
      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Pending & Daily Tasks ({pendingTasks.length})</h3>
          </div>

          {pendingTasks.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>No pending tasks. Add one below!</p>
          ) : (
            <div className="item-list" style={{ marginBottom: "1rem" }}>
              {pendingTasks.map((task) => (
                <div key={task.id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.45rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                    <div>
                      <strong>{task.title}</strong>{" "}
                      <span className={`badge ${priorityBadge(task.priority)}`}>{task.priority}</span>{" "}
                      <span className="badge badge-neutral">{task.frequency}</span>
                      {task.status === "missed" && <span className="badge badge-warning">missed</span>}
                    </div>
                    {task.reminder_enabled && (
                      <span className="badge badge-teal">
                        <Bell size={12} /> {task.reminder_time || "Reminder on"}
                      </span>
                    )}
                  </div>
                  {task.description && <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>{task.description}</div>}
                  <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                    <button type="button" className="btn btn-teal btn-sm" onClick={() => handleTaskAction(task, "completed")}>
                      <CheckCircle2 size={14} /> Complete
                    </button>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleTaskAction(task, "missed")}>
                      Mark Missed
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleTaskAction(task, "skipped")}>
                      Skip
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDeleteTask(task.id)}>
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Add Custom Task */}
          <form onSubmit={handleAddTask} style={{ borderTop: "1px solid var(--border)", paddingTop: "0.9rem" }}>
            <h4 style={{ margin: "0 0 0.6rem", fontSize: "0.95rem" }}>Add Task</h4>
            <div className="form-group">
              <input
                type="text"
                className="form-control"
                required
                placeholder="Task title (e.g., Evening walk 15 mins)"
                value={newTask.title}
                onChange={(e) => setNewTask({ ...newTask, title: e.target.value })}
              />
            </div>
            <div className="grid-3" style={{ gap: "0.5rem" }}>
              <select className="form-control" value={newTask.task_category} onChange={(e) => setNewTask({ ...newTask, task_category: e.target.value })}>
                <option value="general">General</option>
                <option value="medication">Medication</option>
                <option value="appointment">Appointment</option>
                <option value="wellness">Wellness</option>
                <option value="hydration">Hydration</option>
                <option value="meal">Meal</option>
                <option value="exercise">Exercise</option>
                <option value="caregiver">Caregiver</option>
              </select>
              <select className="form-control" value={newTask.priority} onChange={(e) => setNewTask({ ...newTask, priority: e.target.value })}>
                <option value="high">High Priority</option>
                <option value="medium">Medium Priority</option>
                <option value="low">Low Priority</option>
              </select>
              <select className="form-control" value={newTask.frequency} onChange={(e) => setNewTask({ ...newTask, frequency: e.target.value })}>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="once">Once</option>
              </select>
            </div>
            <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap", margin: "0.65rem 0" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.86rem" }}>
                <input
                  type="checkbox"
                  checked={newTask.reminder_enabled}
                  onChange={(e) => setNewTask({ ...newTask, reminder_enabled: e.target.checked })}
                />
                Create Reminder
              </label>
              {newTask.reminder_enabled && (
                <input
                  type="time"
                  className="form-control"
                  style={{ width: "auto" }}
                  value={newTask.reminder_time}
                  onChange={(e) => setNewTask({ ...newTask, reminder_time: e.target.value })}
                />
              )}
            </div>
            <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>
              <Plus size={14} /> Add Task
            </button>
          </form>
        </div>

        {/* Completed Tasks & Upcoming Reminders */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Completed Tasks ({completedTasks.length})</h3>
            </div>
            {completedTasks.length === 0 ? (
              <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>No completed tasks yet.</p>
            ) : (
              <div className="item-list">
                {completedTasks.map((task) => (
                  <div key={task.id} className="item-row completed">
                    <div>
                      <div style={{ fontWeight: 600, textDecoration: task.is_completed ? "line-through" : "none" }}>{task.title}</div>
                      <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                        {task.status} {task.completed_at ? `· ${new Date(task.completed_at).toLocaleString()}` : ""}
                      </div>
                    </div>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleTaskAction(task, "pending")}>
                      Reopen
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-header">
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <Clock size={18} color="var(--teal)" />
                <h3 className="card-title">Synced Reminders ({journey.reminders?.length || 0})</h3>
              </div>
              <Link to="/reminders" className="btn btn-ghost btn-sm">Open Reminders</Link>
            </div>
            {!journey.reminders?.length ? (
              <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>No reminders linked yet.</p>
            ) : (
              <div className="item-list">
                {journey.reminders.map((rem) => (
                  <div key={rem.id} className="item-row" style={{ flexWrap: "wrap" }}>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>{rem.title}</div>
                      <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                        {new Date(rem.remind_at).toLocaleString()} · {rem.is_recurring ? rem.recurrence_pattern : "once"}
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "0.35rem" }}>
                      {rem.escalate_on_miss && <span className="badge badge-warning">Trusted Alert if Missed</span>}
                      <span className="badge badge-teal">{rem.status}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Daily Check-in & Timeline */}
      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>Daily Check-in & Feedback</h3>
          <form onSubmit={handleCheckInSubmit}>
            <div className="grid-3" style={{ gap: "0.65rem" }}>
              <div className="form-group">
                <label className="form-label">Mood (1–5)</label>
                <input type="number" min={1} max={5} className="form-control" value={checkIn.mood_score} onChange={(e) => setCheckIn({ ...checkIn, mood_score: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Energy (1–5)</label>
                <input type="number" min={1} max={5} className="form-control" value={checkIn.energy_level} onChange={(e) => setCheckIn({ ...checkIn, energy_level: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">How do you feel?</label>
                <select className="form-control" value={checkIn.status_label} onChange={(e) => setCheckIn({ ...checkIn, status_label: e.target.value })}>
                  <option value="great">Great</option>
                  <option value="good">Good</option>
                  <option value="okay">Okay</option>
                  <option value="stressed">Stressed</option>
                  <option value="needs_help">Need Support</option>
                </select>
              </div>
            </div>
            <div className="form-group">
              <label className="form-label">Notes (optional)</label>
              <input className="form-control" placeholder="How did today go?" value={checkIn.notes} onChange={(e) => setCheckIn({ ...checkIn, notes: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Feedback to adjust future activities (optional)</label>
              <input className="form-control" placeholder="e.g., Afternoon walk felt tiring, prefer shorter stretches" value={checkIn.feedback} onChange={(e) => setCheckIn({ ...checkIn, feedback: e.target.value })} />
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Plus size={15} /> Save Daily Check-in
            </button>
          </form>

          {journey.check_ins?.length > 0 && (
            <div style={{ marginTop: "1rem", borderTop: "1px solid var(--border)", paddingTop: "0.85rem" }}>
              <h4 style={{ margin: "0 0 0.5rem", fontSize: "0.92rem" }}>Check-in History ({journey.check_ins.length})</h4>
              <div className="item-list">
                {journey.check_ins.map((c) => (
                  <div key={c.id} className="item-row" style={{ flexDirection: "column", alignItems: "flex-start", gap: "0.25rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", width: "100%", flexWrap: "wrap" }}>
                      <strong>{c.status_label.toUpperCase()} · Mood {c.mood_score || "—"}/5 · Energy {c.energy_level || "—"}/5</strong>
                      <span style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>{new Date(c.checked_in_at).toLocaleString()}</span>
                    </div>
                    {c.notes && <div style={{ fontSize: "0.84rem" }}>{c.notes}</div>}
                    {c.feedback && <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>Feedback: {c.feedback}</div>}
                    {c.ai_response && (
                      <div style={{ fontSize: "0.82rem", color: "var(--primary)", background: "var(--primary-soft)", padding: "0.35rem 0.55rem", borderRadius: "var(--radius-sm)", width: "100%" }}>
                        AI Coach: {c.ai_response}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Progress Timeline */}
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>Progress Timeline</h3>
          {!journey.progress_history?.length ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              Progress snapshots appear here as you generate plans, complete tasks, and check in.
            </p>
          ) : (
            <ol style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {journey.progress_history.map((p) => (
                <li key={p.id} style={{ borderLeft: "3px solid var(--teal)", padding: "0.35rem 0 0.75rem 0.85rem", marginLeft: "0.35rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                    <strong>{p.progress_percentage}% ({p.completed_tasks}/{p.total_tasks} tasks)</strong>
                    <span style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>{new Date(p.recorded_at).toLocaleString()}</span>
                  </div>
                  {p.milestone_note && <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>{p.milestone_note}</div>}
                  {p.ai_recommendation && (
                    <div style={{ fontSize: "0.8rem", color: "var(--teal)", marginTop: "0.15rem" }}>
                      <AlertCircle size={12} style={{ verticalAlign: "text-bottom" }} /> {p.ai_recommendation}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </div>
  );
}
