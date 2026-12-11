import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  CheckSquare,
  Home,
  MessageSquare,
  Plus,
  Send,
  ShieldCheck,
} from "lucide-react";
import api from "../services/api";

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [chatInput, setChatInput] = useState("");
  const [chatReply, setChatReply] = useState(null);
  const [sendingChat, setSendingChat] = useState(false);

  const loadSummary = useCallback(async () => {
    try {
      const { data } = await api.get("/dashboard/summary");
      setSummary(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const handleQuickCompleteReminder = async (id) => {
    try {
      await api.patch(`/reminders/${id}/complete`);
      loadSummary();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not complete reminder.");
    }
  };

  const handleQuickCompleteRoutine = async (id) => {
    try {
      await api.patch(`/routines/${id}/complete`);
      loadSummary();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update routine task.");
    }
  };

  const handleWidgetChat = async (e) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    setSendingChat(true);
    try {
      const { data } = await api.post("/chat/message", { message: chatInput });
      setChatReply(data);
      setChatInput("");
      loadSummary();
    } catch (err) {
      setError(err.response?.data?.detail || "AI Companion request failed.");
    } finally {
      setSendingChat(false);
    }
  };

  if (loading) {
    return <div className="card">Loading your daily overview...</div>;
  }

  if (error && !summary) {
    return <div className="alert alert-error">{error}</div>;
  }

  return (
    <div>
      {/* Header */}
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
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.65rem", letterSpacing: "-0.01em" }}>
            {summary.greeting}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.95rem" }}>
            {summary.current_date}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <Link to="/reminders" className="btn btn-primary btn-sm">
            <Plus size={15} />
            <span>New Reminder</span>
          </Link>
          <Link to="/routines" className="btn btn-secondary btn-sm">
            <Plus size={15} />
            <span>Add Routine</span>
          </Link>
          <Link to="/household" className="btn btn-secondary btn-sm">
            <Plus size={15} />
            <span>Add Grocery / Chore</span>
          </Link>
        </div>
      </div>

      {!summary.ai_configured && (
        <div className="alert alert-warning">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            <strong>Gemini AI key not configured:</strong> Add <code>GEMINI_API_KEY</code> in{" "}
            <code>backend/.env</code> to enable AI Companion reasoning. All dashboard, reminder,
            routine, and household tools work normally.
          </div>
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      {/* Overview Stats */}
      <div className="grid-4" style={{ marginBottom: "1.25rem" }}>
        <div className="card">
          <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
            Upcoming Reminders
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, color: "var(--primary)" }}>
            {summary.upcoming_reminders_count}
          </div>
          <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
            {summary.completed_reminders_count} completed
          </div>
        </div>

        <div className="card">
          <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
            Routine Progress
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, color: "var(--teal)" }}>
            {summary.routine_progress_percent}%
          </div>
          <div className="progress-track" style={{ marginTop: "0.45rem" }}>
            <div className="progress-fill" style={{ width: `${summary.routine_progress_percent}%` }} />
          </div>
        </div>

        <div className="card">
          <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
            Household & Groceries
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700 }}>
            {summary.pending_household_tasks + summary.shopping_items_remaining}
          </div>
          <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
            {summary.pending_household_tasks} chores · {summary.shopping_items_remaining} shopping items
          </div>
        </div>

        <Link to="/safety" className="card" style={{ display: "block" }}>
          <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
            Safety Check-ins
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", marginTop: "0.25rem" }}>
            <ShieldCheck size={20} color="var(--teal)" />
            <span style={{ fontWeight: 600, fontSize: "0.95rem" }}>Active</span>
          </div>
          <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
            {summary.safety_status}
          </div>
        </Link>
      </div>

      {/* Main Content Grid */}
      <div className="grid-2">
        {/* Upcoming Reminders */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <CalendarClock size={18} color="var(--primary)" />
              <h3 className="card-title">Upcoming Reminders</h3>
            </div>
            <Link to="/reminders" className="btn btn-ghost btn-sm">
              View all
            </Link>
          </div>

          {summary.upcoming_reminders.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>
              No upcoming reminders. Create one above or ask SAATHI AI!
            </p>
          ) : (
            <div className="item-list">
              {summary.upcoming_reminders.map((rem) => (
                <div key={rem.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "0.92rem" }}>{rem.title}</div>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                      {new Date(rem.remind_at).toLocaleString()} · {rem.category}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleQuickCompleteReminder(rem.id)}
                  >
                    <CheckCircle2 size={14} />
                    <span>Done</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Today's Routine */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <CheckSquare size={18} color="var(--teal)" />
              <h3 className="card-title">Today&apos;s Routine ({summary.completed_routine_tasks}/{summary.total_routine_tasks})</h3>
            </div>
            <Link to="/routines" className="btn btn-ghost btn-sm">
              Manage
            </Link>
          </div>

          {summary.routine_tasks.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>
              No routine tasks yet. Add morning or evening habits in My Routine.
            </p>
          ) : (
            <div className="item-list">
              {summary.routine_tasks.map((task) => (
                <div key={task.id} className={`item-row ${task.is_completed ? "completed" : ""}`}>
                  <div>
                    <div
                      style={{
                        fontWeight: 600,
                        fontSize: "0.92rem",
                        textDecoration: task.is_completed ? "line-through" : "none",
                      }}
                    >
                      {task.title}
                    </div>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                      {task.routine_type} {task.scheduled_time ? `· ${task.scheduled_time}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleQuickCompleteRoutine(task.id)}
                  >
                    {task.is_completed ? "Undo" : "Complete"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Household Overview */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Home size={18} color="var(--primary)" />
              <h3 className="card-title">Household & Shopping Snapshot</h3>
            </div>
            <Link to="/household" className="btn btn-ghost btn-sm">
              Open Household
            </Link>
          </div>
          {summary.pending_household.length === 0 && summary.shopping_items.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>
              Your household tasks and shopping list are empty.
            </p>
          ) : (
            <div className="item-list">
              {summary.pending_household.slice(0, 3).map((t) => (
                <div key={`hh-${t.id}`} className="item-row">
                  <span style={{ fontSize: "0.9rem", fontWeight: 500 }}>{t.title}</span>
                  <span className="badge badge-neutral">{t.category}</span>
                </div>
              ))}
              {summary.shopping_items.filter((i) => !i.is_purchased).slice(0, 4).map((s) => (
                <div key={`shop-${s.id}`} className="item-row">
                  <span style={{ fontSize: "0.9rem" }}>{s.name} ({s.quantity})</span>
                  <span className="badge badge-teal">Buy</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Quick AI Companion Widget */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <MessageSquare size={18} color="var(--primary)" />
              <h3 className="card-title">Quick AI Companion</h3>
            </div>
            <Link to="/chat" className="btn btn-ghost btn-sm">
              Full Chat
            </Link>
          </div>

          <p style={{ fontSize: "0.86rem", color: "var(--text-secondary)", marginTop: 0 }}>
            Try: &ldquo;Create a reminder for 8 PM&rdquo; or &ldquo;Add milk to my shopping list.&rdquo;
          </p>

          <form onSubmit={handleWidgetChat} style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem" }}>
            <input
              type="text"
              className="form-control"
              placeholder="Ask SAATHI AI..."
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              disabled={sendingChat}
            />
            <button type="submit" className="btn btn-primary" disabled={sendingChat || !chatInput.trim()}>
              <Send size={15} />
            </button>
          </form>

          {chatReply && (
            <div
              style={{
                background: "var(--bg-subtle)",
                border: "1px solid var(--border)",
                borderRadius: "var(--radius-sm)",
                padding: "0.75rem",
                fontSize: "0.88rem",
              }}
            >
              <div style={{ marginBottom: "0.4rem", whiteSpace: "pre-wrap" }}>
                {chatReply.assistant_message.content}
              </div>
              {chatReply.agents_used?.length > 0 && (
                <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                  {chatReply.agents_used.map((a) => (
                    <span key={a} className="badge badge-primary">
                      {a}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
