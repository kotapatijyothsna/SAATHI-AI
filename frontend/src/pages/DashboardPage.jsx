import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  CheckSquare,
  HelpCircle,
  Home,
  Mail,
  MessageSquare,
  Plus,
  Route as RouteIcon,
  Send,
  ShieldCheck,
  Volume2,
} from "lucide-react";
import EmergencyContactCard from "../components/EmergencyContactCard";
import SOSButton from "../components/SOSButton";
import { useAccessibility } from "../context/AccessibilityContext";
import { useSpeech } from "../hooks/useSpeech";
import api from "../services/api";

export default function DashboardPage() {
  const navigate = useNavigate();
  const {
    preferred_language: lang,
    elderly_mode: elderlyMode,
    low_literacy_mode: lowLiteracyMode,
    t,
  } = useAccessibility();
  const { speak } = useSpeech();

  const [summary, setSummary] = useState(null);
  const [contacts, setContacts] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [chatInput, setChatInput] = useState("");
  const [chatReply, setChatReply] = useState(null);
  const [sendingChat, setSendingChat] = useState(false);

  // Low Digital-Literacy Step-by-Step Guided Assistant state
  const [guideOpen, setGuideOpen] = useState(false);
  const [guideStep, setGuideStep] = useState(1);
  const [guideType, setGuideType] = useState("reminder");
  const [guideTitle, setGuideTitle] = useState("");
  const [guideTime, setGuideTime] = useState("20:00");
  const [guideContact, setGuideContact] = useState("");
  const [guideNotice, setGuideNotice] = useState("");

  const loadSummary = useCallback(async () => {
    try {
      const [sumRes, tcRes, delRes] = await Promise.all([
        api.get("/dashboard/summary"),
        api.get("/safety/contacts"),
        api.get("/safety/delivery-status"),
      ]);
      setSummary(sumRes.data);
      setContacts(tcRes.data);
      setDeliveries(delRes.data);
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

  const openGuidedStep = (type) => {
    setGuideType(type);
    setGuideTitle(
      type === "medicine"
        ? "Take Medicine (per doctor schedule)"
        : type === "water"
        ? "Drink a glass of water"
        : ""
    );
    setGuideStep(2);
    setGuideOpen(true);
    setGuideNotice("");
    const promptText =
      lang === "te"
        ? "దశ రెండు: సమయం మరియు వివరాలను ఎంచుకోండి."
        : "Step 2: Choose the time or item below, then tap Next.";
    speak(promptText, lang);
  };

  const handleSaveGuidedAction = async () => {
    try {
      const now = new Date();
      const [hh, mm] = (guideTime || "20:00").split(":").map(Number);
      const target = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hh || 20, mm || 0, 0);
      if (target <= now) target.setDate(target.getDate() + 1);

      if (guideType === "shopping") {
        await api.post("/household/shopping", {
          name: guideTitle.trim() || "Milk",
          quantity: "1",
          category: "groceries",
        });
      } else {
        await api.post("/reminders", {
          title: guideTitle.trim() || "Daily Reminder",
          description: guideContact ? `Contact: ${guideContact}` : null,
          category: guideType === "medicine" ? "medication" : guideType === "water" ? "water" : "general",
          remind_at: target.toISOString(),
          is_recurring: true,
          recurrence_pattern: "daily",
        });
      }
      setGuideNotice(t("Saved successfully!", "విజయవంతంగా సేవ్ చేయబడింది!"));
      setGuideOpen(false);
      setGuideStep(1);
      loadSummary();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save guided task.");
    }
  };

  if (loading) {
    return (
      <div className="loader-screen">
        <div className="loader-orb" />
        <span>Loading your daily overview...</span>
      </div>
    );
  }

  if (error && !summary) {
    return <div className="alert alert-error">{error}</div>;
  }

  const showSimplified = elderlyMode || lowLiteracyMode;

  return (
    <div>
      {/* Header */}
      <div
        className="dash-hero"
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
          <h1 style={{ margin: "0 0 0.25rem", fontSize: showSimplified ? "2rem" : "1.65rem", letterSpacing: "-0.01em" }}>
            {summary.greeting}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: showSimplified ? "1.05rem" : "0.95rem" }}>
            {summary.current_date}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className={`btn btn-secondary ${showSimplified ? "elderly-btn" : "btn-sm"}`}
            onClick={() =>
              speak(
                lang === "te"
                  ? `నమస్కారం ${summary.user_name}. మీకు ${summary.upcoming_reminders_count} రిమైండర్లు ఉన్నాయి.`
                  : `${summary.greeting}. You have ${summary.upcoming_reminders_count} upcoming reminders and ${summary.pending_routine_tasks} pending routine tasks.`,
                lang
              )
            }
          >
            <Volume2 size={17} />
            <span>{t("Read Summary Aloud", "వాయిస్‌లో వినండి")}</span>
          </button>

          {!showSimplified && (
            <>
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
            </>
          )}
        </div>
      </div>

      {guideNotice && <div className="alert alert-success">{guideNotice}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      {/* Elderly-Friendly & Low Digital-Literacy Large Button View */}
      {showSimplified && (
        <div style={{ marginBottom: "1.5rem" }}>
          <div className="elderly-grid">
            <button
              type="button"
              className="elderly-tile"
              onClick={() => navigate("/chat")}
            >
              <MessageSquare size={28} color="var(--primary)" />
              <span>{t("Talk to SAATHI (Voice / Text)", "మాట్లాడండి (వాయిస్ / టెక్స్ట్)")}</span>
            </button>

            <button
              type="button"
              className="elderly-tile"
              onClick={() => {
                setGuideOpen(true);
                setGuideStep(1);
              }}
            >
              <HelpCircle size={28} color="var(--teal)" />
              <span>{t("Step-by-Step Easy Helper", "సులభమైన దశల వారీ సహాయం")}</span>
            </button>

            <button
              type="button"
              className="elderly-tile"
              onClick={() => navigate("/journeys")}
            >
              <RouteIcon size={28} color="var(--primary)" />
              <span>{t("My Plan: Arrange a Visit or Refill", "నా ప్లాన్: ఆసుపత్రి / మందుల ఏర్పాటు")}</span>
            </button>

            <button
              type="button"
              className="elderly-tile"
              onClick={() => navigate("/reminders")}
            >
              <CalendarClock size={28} color="var(--primary)" />
              <span>
                {t("Medicines & Reminders", "మందులు & రిమైండర్లు")} ({summary.upcoming_reminders_count})
              </span>
            </button>

            <button
              type="button"
              className="elderly-tile"
              onClick={() => navigate("/contacts")}
            >
              <Mail size={28} color="var(--teal)" />
              <span>{t("Trusted Family & Email Alerts", "నమ్మకమైన కుటుంబం & ఇమెయిల్")} ({contacts.length})</span>
            </button>
          </div>

          {/* Embedded Large SOS Control */}
          <div className="card" style={{ marginBottom: "1.25rem" }}>
            <SOSButton onEventCreated={() => loadSummary()} />
          </div>
        </div>
      )}

      {/* Low Digital-Literacy Step-by-Step Guided Wizard */}
      {guideOpen && (
        <div className="card" style={{ marginBottom: "1.25rem", borderWidth: "2px", borderColor: "var(--teal)" }}>
          <div className="card-header">
            <h3 className="card-title">
              {t(`Step ${guideStep} of 3 — Easy Guided Helper`, `దశ ${guideStep} / 3 — సులభ సహాయం`)}
            </h3>
            <div style={{ display: "flex", gap: "0.4rem" }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() =>
                  speak(
                    t(
                      "Choose what you want to set up, pick a time, then confirm before saving.",
                      "మీరు ఏమి సేవ్ చేయాలనుకుంటున్నారో ఎంచుకుని, సమయాన్ని నిర్ధారించండి."
                    ),
                    lang
                  )
                }
              >
                <HelpCircle size={15} />
                <span>{t("Help", "సహాయం")}</span>
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => {
                  setGuideOpen(false);
                  setGuideStep(1);
                }}
              >
                {t("Cancel", "రద్దు")}
              </button>
            </div>
          </div>

          {guideStep === 1 && (
            <div className="elderly-grid" style={{ marginBottom: 0 }}>
              <button type="button" className="elderly-tile" onClick={() => openGuidedStep("medicine")}>
                <span>{t("1. Medicine Reminder", "1. మందుల రిమైండర్")}</span>
              </button>
              <button type="button" className="elderly-tile" onClick={() => openGuidedStep("water")}>
                <span>{t("2. Water Reminder", "2. నీళ్ల రిమైండర్")}</span>
              </button>
              <button type="button" className="elderly-tile" onClick={() => openGuidedStep("shopping")}>
                <span>{t("3. Add Grocery Item", "3. కిరాణా వస్తువు")}</span>
              </button>
            </div>
          )}

          {guideStep === 2 && (
            <div>
              <div className="form-group">
                <label className="form-label" htmlFor="g-title">
                  {t("What should I remind or add?", "పేరు ఏమిటి?")}
                </label>
                <input
                  id="g-title"
                  type="text"
                  className="form-control"
                  value={guideTitle}
                  onChange={(e) => setGuideTitle(e.target.value)}
                  placeholder={t("e.g., Morning BP tablet / Milk", "ఉదా: మందు / పాలు")}
                />
              </div>

              {guideType !== "shopping" && (
                <div className="grid-2" style={{ gap: "0.75rem" }}>
                  <div className="form-group">
                    <label className="form-label" htmlFor="g-time">
                      {t("Time (HH:MM)", "సమయం")}
                    </label>
                    <input
                      id="g-time"
                      type="time"
                      className="form-control"
                      value={guideTime}
                      onChange={(e) => setGuideTime(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" htmlFor="g-contact">
                      {t("Contact name (optional)", "వ్యక్తి పేరు (ఐచ్ఛికం)")}
                    </label>
                    <input
                      id="g-contact"
                      type="text"
                      className="form-control"
                      value={guideContact}
                      onChange={(e) => setGuideContact(e.target.value)}
                    />
                  </div>
                </div>
              )}

              <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
                <button type="button" className="btn btn-secondary elderly-btn" onClick={() => setGuideStep(1)}>
                  <ArrowLeft size={16} />
                  <span>{t("Back", "వెనక్కి")}</span>
                </button>
                <button
                  type="button"
                  className="btn btn-primary elderly-btn"
                  onClick={() => {
                    setGuideStep(3);
                    const confirmText =
                      lang === "te"
                        ? `నిర్ధారించండి: ${guideTitle}. సమయం ${guideTime}.`
                        : `Please confirm: ${guideTitle} at ${guideTime}.`;
                    speak(confirmText, lang);
                  }}
                >
                  <span>{t("Next: Review & Confirm", "తరువాత: నిర్ధారించండి")}</span>
                </button>
              </div>
            </div>
          )}

          {guideStep === 3 && (
            <div className="confirmation-card" style={{ marginTop: 0 }}>
              <p style={{ fontSize: "1.05rem", fontWeight: 600, marginTop: 0 }}>
                {t("Please confirm before saving:", "సేవ్ చేయడానికి ముందు నిర్ధారించండి:")}
              </p>
              <ul style={{ marginTop: 0 }}>
                <li><strong>{t("Item:", "పేరు:")}</strong> {guideTitle || "Daily Reminder"}</li>
                {guideType !== "shopping" && <li><strong>{t("Time:", "సమయం:")}</strong> {guideTime}</li>}
                {guideContact && <li><strong>{t("Contact:", "వ్యక్తి:")}</strong> {guideContact}</li>}
              </ul>
              <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
                <button type="button" className="btn btn-secondary elderly-btn" onClick={() => setGuideStep(2)}>
                  <ArrowLeft size={16} />
                  <span>{t("Back & Correct", "వెనక్కి & మార్చండి")}</span>
                </button>
                <button type="button" className="btn btn-teal elderly-btn" onClick={handleSaveGuidedAction}>
                  <CheckCircle2 size={18} />
                  <span>{t("Confirm & Save", "నిర్ధారించి సేవ్ చేయండి")}</span>
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {!summary.ai_configured && (
        <div className="alert alert-warning">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            <strong>Gemini AI key not configured:</strong> Add <code>GEMINI_API_KEY</code> in{" "}
            <code>backend/.env</code> to enable AI Companion reasoning.
          </div>
        </div>
      )}

      {/* Overview Stats */}
      <div className="grid-4" style={{ marginBottom: "1.25rem" }}>
        <div className="card">
          <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
            {t("Upcoming Reminders", "రాబోయే రిమైండర్లు")}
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
            {t("Routine Progress", "దినచర్య పురోగతి")}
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
            {t("Household & Groceries", "ఇంటి పనులు & సరుకులు")}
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
            {t("Safety Check-ins", "సేఫ్టీ చెక్-ఇన్లు")}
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

      {/* Trusted Contacts / Human Assistance Section on Elderly/Simple Mode */}
      {showSimplified && contacts.length > 0 && (
        <div style={{ marginBottom: "1.25rem" }}>
          <h3 style={{ marginTop: 0 }}>{t("Human Assistance — Trusted Contacts", "మానవ సహాయం — నమ్మకమైన వ్యక్తులు")}</h3>
          <div className="grid-2">
            {contacts.slice(0, 2).map((c) => (
              <EmergencyContactCard
                key={c.id}
                contact={c}
                latestDelivery={deliveries.find((d) => d.trusted_contact_id === c.id) || null}
              />
            ))}
          </div>
        </div>
      )}

      {/* Main Content Grid */}
      <div className="grid-2">
        {/* Upcoming Reminders */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <CalendarClock size={18} color="var(--primary)" />
              <h3 className="card-title">{t("Upcoming Reminders", "రాబోయే రిమైండర్లు")}</h3>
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
                    className={`btn btn-secondary ${showSimplified ? "elderly-btn" : "btn-sm"}`}
                    onClick={() => handleQuickCompleteReminder(rem.id)}
                  >
                    <CheckCircle2 size={14} />
                    <span>{t("Done", "పూర్తయింది")}</span>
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
                    className={`btn btn-secondary ${showSimplified ? "elderly-btn" : "btn-sm"}`}
                    onClick={() => handleQuickCompleteRoutine(task.id)}
                  >
                    {task.is_completed ? "Undo" : t("Complete", "పూర్తి")}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {!showSimplified && (
          <>
            {/* Upcoming Medications */}
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Upcoming Medicines ({summary.upcoming_medications?.length || 0})</h3>
                <Link to="/medications" className="btn btn-ghost btn-sm">
                  Open Medicines
                </Link>
              </div>
              {!summary.upcoming_medications || summary.upcoming_medications.length === 0 ? (
                <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>
                  No medicine reminders right now.
                </p>
              ) : (
                <div className="item-list">
                  {summary.upcoming_medications.map((m) => (
                    <div key={`med-${m.id}`} className="item-row">
                      <div>
                        <div style={{ fontWeight: 600 }}>
                          {m.medication_name} ({m.tablets_per_dose} tablet{m.tablets_per_dose === 1 ? "" : "s"})
                        </div>
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          {new Date(m.scheduled_at).toLocaleString()} · {m.dosage_instructions}
                        </div>
                      </div>
                      <span className="badge badge-teal">{m.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Upcoming Meetings & Events */}
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Upcoming Social Events ({summary.upcoming_events?.length || 0})</h3>
                <Link to="/social" className="btn btn-ghost btn-sm">
                  Open Social
                </Link>
              </div>
              {!summary.upcoming_events || summary.upcoming_events.length === 0 ? (
                <p style={{ color: "var(--text-muted)", fontSize: "0.9rem", margin: 0 }}>
                  No upcoming meetings or events scheduled.
                </p>
              ) : (
                <div className="item-list">
                  {summary.upcoming_events.map((ev) => (
                    <div key={`ev-${ev.id}`} className="item-row">
                      <div>
                        <div style={{ fontWeight: 600 }}>{ev.title}</div>
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          {ev.event_date} at {ev.event_time}
                          {ev.location_or_link ? ` · ${ev.location_or_link}` : ""}
                        </div>
                      </div>
                      <span className="badge badge-primary">{ev.attendance_status}</span>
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
                  {summary.pending_household.slice(0, 3).map((tItem) => (
                    <div key={`hh-${tItem.id}`} className="item-row">
                      <span style={{ fontSize: "0.9rem", fontWeight: 500 }}>{tItem.title}</span>
                      <span className="badge badge-neutral">{tItem.category}</span>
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
          </>
        )}
      </div>
    </div>
  );
}
