import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  Mic,
  PauseCircle,
  PlayCircle,
  Plus,
  Route as RouteIcon,
  Sparkles,
  Trash2,
} from "lucide-react";
import { getCategoryIcon, journeyStatusBadge } from "../components/careJourneyIcons";
import VisitCoordinatorPanel from "../components/VisitCoordinatorPanel";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

function todayIso() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export default function JourneysPage() {
  const { t, preferred_language: lang } = useAccessibility();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("universal"); // universal | visit
  const [dashboard, setDashboard] = useState({
    total_journeys: 0,
    active_journeys: 0,
    paused_journeys: 0,
    completed_journeys: 0,
    total_tasks: 0,
    pending_tasks: 0,
    completed_tasks: 0,
    overall_progress: 0,
    counts_by_category: {},
  });
  const [categories, setCategories] = useState([]);
  const [journeys, setJourneys] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    category: "medical_care",
    description: "",
    start_date: todayIso(),
    end_date: "",
    reminders_enabled: true,
    preferred_time: "09:00",
    frequency: "daily",
    escalate_missed_medication: false,
  });
  const [createdPreview, setCreatedPreview] = useState(null);
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef(null);

  const SpeechRecognitionCtor =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

  const loadData = useCallback(async () => {
    try {
      // Load independently so one failing request never blanks the whole page
      // (e.g. categories still populate the form even if the journey list fails).
      const [dashRes, catRes, jRes] = await Promise.allSettled([
        api.get("/v1/care-journeys/dashboard"),
        api.get("/v1/care-journeys/categories"),
        api.get("/v1/care-journeys", {
          params: {
            ...(selectedCategory !== "all" ? { category: selectedCategory } : {}),
            ...(statusFilter !== "all" ? { status: statusFilter } : {}),
          },
        }),
      ]);
      if (dashRes.status === "fulfilled") setDashboard(dashRes.value.data);
      if (catRes.status === "fulfilled") {
        const cats = Array.isArray(catRes.value.data) ? catRes.value.data : [];
        setCategories(cats);
        // Make sure the form always has a valid category selected.
        setForm((prev) =>
          cats.length > 0 && !cats.some((c) => c.slug === prev.category)
            ? { ...prev, category: cats[0].slug }
            : prev
        );
      }
      if (jRes.status === "fulfilled") setJourneys(jRes.value.data);

      const failed = [dashRes, catRes, jRes].find((r) => r.status === "rejected");
      if (failed) {
        const status = failed.reason?.response?.status;
        setError(
          status >= 500
            ? "Care Journeys service hit a server error. If this persists, run the database migrations (alembic upgrade head) and restart the backend."
            : failed.reason?.response?.data?.detail || "Some Care Journey data could not be loaded."
        );
      } else {
        setError("");
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load Care Journeys.");
    } finally {
      setLoading(false);
    }
  }, [selectedCategory, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const startVoiceInput = () => {
    if (!SpeechRecognitionCtor) return;
    const rec = new SpeechRecognitionCtor();
    rec.lang = lang === "te" ? "te-IN" : "en-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.onstart = () => setListening(true);
    rec.onresult = (ev) => {
      let text = "";
      for (let i = 0; i < ev.results.length; i += 1) text += ev.results[i][0].transcript;
      setForm((prev) => ({ ...prev, description: text.trim() }));
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
  };

  const openCreateWithCategory = (slug) => {
    setForm((prev) => ({ ...prev, category: slug || prev.category }));
    setCreateOpen(true);
    setCreatedPreview(null);
    setError("");
    setNotice("");
  };

  const handleCreateAndGenerate = async (e) => {
    e.preventDefault();
    if (!form.title.trim() || !form.description.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const idemKey = `cj-${form.category}-${form.title.trim().slice(0, 24)}-${form.start_date}`.slice(0, 80);
      const { data: created } = await api.post("/v1/care-journeys", {
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category,
        start_date: form.start_date || null,
        end_date: form.end_date || null,
        reminder_preferences: {
          enabled: form.reminders_enabled,
          preferred_time: form.preferred_time,
          frequency: form.frequency,
          escalate_missed_medication: form.escalate_missed_medication,
        },
        idempotency_key: idemKey,
        auto_generate_plan: false,
      });

      const { data: planRes } = await api.post(`/v1/care-journeys/${created.id}/generate-plan`, {
        regenerate: false,
        allow_demo_fallback: true,
      });

      setCreatedPreview(planRes);
      setNotice(
        planRes.notice ||
          (planRes.ai_generated
            ? "AI Care Plan generated using Gemini and saved to your dashboard."
            : "Starter Care Plan generated and saved.")
      );
      setCreateOpen(false);
      setForm({
        title: "",
        category: form.category,
        description: "",
        start_date: todayIso(),
        end_date: "",
        reminders_enabled: true,
        preferred_time: "09:00",
        frequency: "daily",
        escalate_missed_medication: false,
      });
      window.dispatchEvent(new Event("saathi-notifications-updated"));
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create Care Journey or generate AI plan.");
      loadData();
    } finally {
      setBusy(false);
    }
  };

  const handleQuickStatus = async (journey, nextStatus) => {
    setError("");
    try {
      await api.put(`/v1/care-journeys/${journey.id}`, { status: nextStatus });
      setNotice(`"${journey.title}" is now ${nextStatus}.`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update journey status.");
    }
  };

  const handleDelete = async (journey) => {
    if (!window.confirm(`Delete Care Journey "${journey.title}"?`)) return;
    try {
      await api.delete(`/v1/care-journeys/${journey.id}`);
      if (createdPreview?.journey?.id === journey.id) setCreatedPreview(null);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete journey.");
    }
  };

  const activeCategoryObj = categories.find((c) => c.slug === form.category);

  return (
    <div>
      {/* Page Header */}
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
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.55rem" }}>
            <RouteIcon size={22} style={{ verticalAlign: "text-bottom", marginRight: "0.45rem" }} />
            {t("Universal AI Care Journeys", "యూనివర్సల్ AI కేర్ ప్రయాణాలు")}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            {t(
              "Create personalized AI-powered care plans for medical care, medications, mental wellness, daily living, elderly care, personal goals, and caregiver support.",
              "వైద్య సంరక్షణ, మందులు, మానసిక ఆరోగ్యం, దినచర్య, పెద్దల సంరక్షణ మరియు కుటుంబ సహాయం కోసం AI ప్లాన్‌లు రూపొందించండి."
            )}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className={`btn btn-sm ${activeTab === "universal" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setActiveTab("universal")}
          >
            <Sparkles size={15} />
            <span>{t("Care Journeys", "కేర్ ప్రయాణాలు")}</span>
          </button>
          <button
            type="button"
            className={`btn btn-sm ${activeTab === "visit" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setActiveTab("visit")}
          >
            <Calendar size={15} />
            <span>{t("Visit & Ride Coordinator", "ఆసుపత్రి & రవాణా")}</span>
          </button>
          {activeTab === "universal" && (
            <button
              type="button"
              className="btn btn-teal btn-sm"
              onClick={() => openCreateWithCategory(selectedCategory !== "all" ? selectedCategory : "medical_care")}
            >
              <Plus size={16} />
              <span>{t("Create New Journey", "కొత్త ప్రయాణం సృష్టించండి")}</span>
            </button>
          )}
        </div>
      </div>

      {activeTab === "visit" ? (
        <VisitCoordinatorPanel />
      ) : (
        <>
          {notice && <div className="alert alert-success">{notice}</div>}
          {error && <div className="alert alert-error" role="alert">{error}</div>}

          {/* Main Dashboard Stats */}
          <div className="grid-5" style={{ marginBottom: "1.25rem" }}>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Total Care Journeys</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--primary)" }}>{dashboard.total_journeys}</div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Active Journeys</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--teal)" }}>{dashboard.active_journeys}</div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Completed Journeys</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--success)" }}>{dashboard.completed_journeys}</div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Pending Tasks</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--warning)" }}>{dashboard.pending_tasks}</div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Overall Progress</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>{dashboard.overall_progress}%</div>
              <div className="progress-track" style={{ marginTop: "0.35rem" }}>
                <div className="progress-fill" style={{ width: `${dashboard.overall_progress}%` }} />
              </div>
            </div>
          </div>

          {/* Create Care Journey Form */}
          {createOpen && (
            <div className="card confirmation-card" style={{ marginBottom: "1.25rem" }}>
              <div className="card-header">
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <Sparkles size={19} color="var(--primary)" />
                  <h3 className="card-title">{t("Create New Care Journey", "కొత్త కేర్ ప్రయాణం సృష్టించండి")}</h3>
                </div>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setCreateOpen(false)}>
                  Close
                </button>
              </div>

              <form onSubmit={handleCreateAndGenerate}>
                <div className="grid-2" style={{ gap: "0.75rem" }}>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-title">Journey Title</label>
                    <input
                      id="cj-title"
                      type="text"
                      className="form-control"
                      required
                      placeholder="e.g., Father's Daily Care & Appointments"
                      value={form.title}
                      onChange={(e) => setForm({ ...form, title: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-category">Care Category</label>
                    <select
                      id="cj-category"
                      className="form-control"
                      value={form.category}
                      onChange={(e) => setForm({ ...form, category: e.target.value })}
                    >
                      {categories.map((c) => (
                        <option key={c.slug} value={c.slug}>{c.name}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="cj-desc">Describe what assistance is needed</label>
                  <textarea
                    id="cj-desc"
                    className="form-control"
                    rows={3}
                    required
                    placeholder="Describe your care goals, routine needs, schedules, or support preferences..."
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                  />
                  <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginTop: "0.45rem" }}>
                    {SpeechRecognitionCtor && (
                      <button type="button" className="btn btn-secondary btn-sm" onClick={listening ? () => recognitionRef.current?.stop() : startVoiceInput}>
                        <Mic size={14} /> {listening ? "Listening..." : "Speak"}
                      </button>
                    )}
                    {(activeCategoryObj?.sample_prompts || []).map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setForm((prev) => ({ ...prev, description: prompt, title: prev.title || `${activeCategoryObj.name} Plan` }))}
                      >
                        Try: &ldquo;{prompt.slice(0, 58)}...&rdquo;
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid-4" style={{ gap: "0.75rem" }}>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-start">Start Date</label>
                    <input
                      id="cj-start"
                      type="date"
                      className="form-control"
                      value={form.start_date}
                      onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-end">End Date (optional)</label>
                    <input
                      id="cj-end"
                      type="date"
                      className="form-control"
                      value={form.end_date}
                      onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-time">Preferred Reminder Time</label>
                    <input
                      id="cj-time"
                      type="time"
                      className="form-control"
                      value={form.preferred_time}
                      onChange={(e) => setForm({ ...form, preferred_time: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" htmlFor="cj-freq">Reminder Frequency</label>
                    <select
                      id="cj-freq"
                      className="form-control"
                      value={form.frequency}
                      onChange={(e) => setForm({ ...form, frequency: e.target.value })}
                    >
                      <option value="daily">Daily</option>
                      <option value="weekly">Weekly</option>
                      <option value="once">One-time</option>
                    </select>
                  </div>
                </div>

                <div style={{ display: "flex", gap: "1.25rem", flexWrap: "wrap", marginBottom: "1rem" }}>
                  <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.9rem" }}>
                    <input
                      type="checkbox"
                      checked={form.reminders_enabled}
                      onChange={(e) => setForm({ ...form, reminders_enabled: e.target.checked })}
                    />
                    <span>Sync tasks with SAATHI Reminders</span>
                  </label>
                  {(form.category === "medication_care" || form.category === "elderly_care" || form.category === "medical_care") && (
                    <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.9rem" }}>
                      <input
                        type="checkbox"
                        checked={form.escalate_missed_medication}
                        onChange={(e) => setForm({ ...form, escalate_missed_medication: e.target.checked })}
                      />
                      <span>Notify consented trusted contacts if a medication reminder is missed</span>
                    </label>
                  )}
                </div>

                <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
                  <button type="submit" className="btn btn-primary" disabled={busy}>
                    <Sparkles size={16} />
                    <span>{busy ? "Generating AI Care Plan..." : "Generate AI Care Plan"}</span>
                  </button>
                  <button type="button" className="btn btn-secondary" onClick={() => setCreateOpen(false)} disabled={busy}>
                    Cancel
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* Newly Generated Plan Preview */}
          {createdPreview?.journey && (
            <div className="card" style={{ marginBottom: "1.25rem", borderColor: "var(--teal)", borderWidth: "2px" }}>
              <div className="card-header" style={{ flexWrap: "wrap" }}>
                <div>
                  <span className="badge badge-teal" style={{ marginBottom: "0.35rem" }}>
                    {createdPreview.ai_generated ? "Gemini AI Care Plan" : "Demo Starter Care Plan"}
                  </span>
                  <h3 className="card-title">{createdPreview.journey.title}</h3>
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => navigate(`/journeys/${createdPreview.journey.id}`)}
                >
                  <span>Open Full Journey</span>
                  <ArrowRight size={14} />
                </button>
              </div>
              {createdPreview.journey.ai_plan?.overview && (
                <p style={{ marginTop: 0, fontSize: "0.92rem" }}>{createdPreview.journey.ai_plan.overview}</p>
              )}
              <div className="item-list">
                {createdPreview.journey.tasks.map((task) => (
                  <div key={task.id} className="item-row">
                    <div>
                      <strong>{task.title}</strong>
                      {task.description && <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{task.description}</div>}
                    </div>
                    <span className="badge badge-primary">{task.reminder_time || task.frequency}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Category Selection Cards */}
          <div style={{ marginBottom: "1.5rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
              <h2 style={{ margin: 0, fontSize: "1.15rem" }}>{t("Care Categories", "సంరక్షణ వర్గాలు")}</h2>
              {selectedCategory !== "all" && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSelectedCategory("all")}>
                  Show All Categories
                </button>
              )}
            </div>

            <div className="category-grid">
              {categories.map((cat) => {
                const Icon = getCategoryIcon(cat.icon);
                const count = dashboard.counts_by_category?.[cat.slug] || 0;
                const isSelected = selectedCategory === cat.slug;
                return (
                  <div
                    key={cat.slug}
                    className={`category-card ${isSelected ? "selected" : ""}`}
                    role="button"
                    tabIndex={0}
                    onClick={() => setSelectedCategory(isSelected ? "all" : cat.slug)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelectedCategory(isSelected ? "all" : cat.slug);
                      }
                    }}
                  >
                    <div>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
                        <div style={{ padding: "0.45rem", borderRadius: "var(--radius-sm)", background: cat.color === "teal" ? "var(--teal-soft)" : "var(--primary-soft)", color: cat.color === "teal" ? "var(--teal)" : "var(--primary)" }}>
                          <Icon size={20} />
                        </div>
                        <span className="badge badge-neutral">{count} {count === 1 ? "journey" : "journeys"}</span>
                      </div>
                      <div style={{ fontWeight: 700, fontSize: "1rem", marginBottom: "0.25rem" }}>{cat.name}</div>
                      <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{cat.description}</div>
                    </div>

                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={(e) => {
                        e.stopPropagation();
                        openCreateWithCategory(cat.slug);
                      }}
                    >
                      <Plus size={14} /> <span>Start {cat.name}</span>
                    </button>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Care Journeys List */}
          <div className="card">
            <div className="card-header" style={{ flexWrap: "wrap" }}>
              <h3 className="card-title">
                Your Care Journeys ({journeys.length})
              </h3>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <select
                  aria-label="Filter by status"
                  className="form-control"
                  style={{ width: "auto" }}
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="all">All Statuses</option>
                  <option value="active">Active</option>
                  <option value="paused">Paused</option>
                  <option value="completed">Completed</option>
                </select>
                <button type="button" className="btn btn-primary btn-sm" onClick={() => openCreateWithCategory(selectedCategory !== "all" ? selectedCategory : "medical_care")}>
                  <Plus size={14} /> New Journey
                </button>
              </div>
            </div>

            {loading ? (
              <p style={{ color: "var(--text-muted)" }}>Loading Care Journeys...</p>
            ) : journeys.length === 0 ? (
              <div style={{ textAlign: "center", padding: "1.5rem 0.5rem", color: "var(--text-secondary)" }}>
                <p style={{ margin: "0 0 0.75rem" }}>
                  No care journeys match this view yet. Pick any category above or click &ldquo;Create New Journey&rdquo; to build an AI-powered care plan.
                </p>
                <button type="button" className="btn btn-primary btn-sm" onClick={() => openCreateWithCategory("medical_care")}>
                  <Plus size={14} /> Create New Journey
                </button>
              </div>
            ) : (
              <div className="grid-2">
                {journeys.map((j) => {
                  const Icon = getCategoryIcon(j.category_icon);
                  return (
                    <div key={j.id} className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: "0.75rem" }}>
                      <div>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", marginBottom: "0.4rem" }}>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                            <Icon size={18} color="var(--primary)" />
                            <Link to={`/journeys/${j.id}`} style={{ fontWeight: 700, fontSize: "1.02rem" }}>
                              {j.title}
                            </Link>
                          </div>
                          <span className={`badge ${journeyStatusBadge(j.status)}`}>{j.status}</span>
                        </div>

                        <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginBottom: "0.45rem" }}>
                          {j.category_name} · {j.start_date || "Today"}{j.end_date ? ` → ${j.end_date}` : ""}
                        </div>
                        <p style={{ margin: "0 0 0.65rem", fontSize: "0.86rem", color: "var(--text-secondary)" }}>
                          {(j.description || "").slice(0, 140)}
                          {(j.description || "").length > 140 ? "..." : ""}
                        </p>

                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", marginBottom: "0.25rem" }}>
                          <span>{j.task_counts?.completed || 0}/{j.task_counts?.total || 0} tasks done</span>
                          <strong>{j.progress_percentage}%</strong>
                        </div>
                        <div className="progress-track">
                          <div className="progress-fill" style={{ width: `${j.progress_percentage}%` }} />
                        </div>
                      </div>

                      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center" }}>
                        <Link to={`/journeys/${j.id}`} className="btn btn-primary btn-sm">
                          <span>Open Journey</span>
                          <ArrowRight size={14} />
                        </Link>

                        <div style={{ display: "flex", gap: "0.35rem" }}>
                          {j.status === "active" && (
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleQuickStatus(j, "paused")} title="Pause journey">
                              <PauseCircle size={14} />
                            </button>
                          )}
                          {j.status === "paused" && (
                            <button type="button" className="btn btn-teal btn-sm" onClick={() => handleQuickStatus(j, "active")} title="Resume journey">
                              <PlayCircle size={14} />
                            </button>
                          )}
                          {j.status !== "completed" && (
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleQuickStatus(j, "completed")} title="Complete journey">
                              <CheckCircle2 size={14} />
                            </button>
                          )}
                          <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDelete(j)} title="Delete journey">
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
