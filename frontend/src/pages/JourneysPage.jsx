import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  Car,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  FlaskConical,
  HeartHandshake,
  Lock,
  Mic,
  RefreshCw,
  Route,
  Sparkles,
  Stethoscope,
  Users,
  Volume2,
  XCircle,
} from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { useAuth } from "../context/AuthContext";
import { useSpeech } from "../hooks/useSpeech";
import api from "../services/api";

const EXAMPLES = [
  "I have a hospital appointment tomorrow at 10. I need a ride and someone to come with me.",
  "Cardiology check-up at Apollo Hospital on Friday at 4:30 pm, please book a cab",
  "My BP tablets are running out, need a refill of amlodipine",
];

const STEP_ICONS = {
  confirmation: Stethoscope,
  documents: FileText,
  transport: Car,
  companion: HeartHandshake,
  attend: CheckCircle2,
  follow_up: ClipboardCheck,
  refill_pickup: ClipboardCheck,
};

const ACTION_LABELS = {
  approve: { en: "Approve", te: "ఆమోదించు", cls: "btn-primary" },
  reject: { en: "Reject", te: "తిరస్కరించు", cls: "btn-ghost" },
  submit: { en: "Send to provider", te: "ప్రొవైడర్‌కు పంపు", cls: "btn-primary" },
  simulate_provider_confirm: { en: "Simulate: provider confirms", te: "సిమ్యులేషన్: నిర్ధారణ", cls: "btn-secondary" },
  simulate_provider_fail: { en: "Simulate: provider fails", te: "సిమ్యులేషన్: విఫలం", cls: "btn-ghost" },
  offer: { en: "Ask someone to help", te: "సహాయం అడుగు", cls: "btn-teal" },
  accept: { en: "Accept", te: "అంగీకరించు", cls: "btn-primary" },
  decline: { en: "Decline", te: "తిరస్కరించు", cls: "btn-ghost" },
  complete: { en: "Mark done", te: "పూర్తైంది", cls: "btn-primary" },
  fail: { en: "It failed", te: "విఫలమైంది", cls: "btn-ghost" },
  skip: { en: "Not needed", te: "అవసరం లేదు", cls: "btn-ghost" },
  retry: { en: "Try again", te: "మళ్ళీ ప్రయత్నించు", cls: "btn-secondary" },
};

const NOTE_ACTIONS = new Set(["complete", "fail", "decline", "reject"]);

function toLocalInput(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fmt(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

function ladderFor(step) {
  const rungs = [["proposed", "Planned"]];
  if (step.requires_approval) rungs.push(["awaiting_approval", "Needs OK"], ["approved", "Approved"]);
  else if (step.step_type === "companion") rungs.push(["approved", "Accepted"]);
  if (step.uses_provider) rungs.push(["submitted", "Sent"], ["provider_confirmed", "Provider confirmed"]);
  rungs.push(["completed", "Done"]);
  return rungs;
}

function statusBadge(status) {
  if (status === "completed") return "badge-success";
  if (status === "skipped" || status === "cancelled") return "badge-neutral";
  if (status === "failed") return "badge-warning";
  if (status === "awaiting_approval" || status === "submitted") return "badge-warning";
  return "badge-primary";
}

function StatusLadder({ step }) {
  const rungs = ladderFor(step);
  const order = ["proposed", "awaiting_approval", "approved", "submitted", "provider_confirmed", "completed"];
  const currentIdx = order.indexOf(step.status);
  if (["failed", "cancelled", "skipped"].includes(step.status)) {
    return <span className={`badge ${statusBadge(step.status)}`}>{step.status.toUpperCase()}</span>;
  }
  return (
    <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0.25rem" }} aria-label={`Status: ${step.status}`}>
      {rungs.map(([key, label], i) => {
        const reached = order.indexOf(key) <= currentIdx;
        const isCurrent = key === step.status;
        return (
          <span key={key} style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
            <span
              className={`badge ${reached ? (key === "completed" ? "badge-success" : "badge-primary") : "badge-neutral"}`}
              style={{ fontWeight: isCurrent ? 800 : 500, opacity: reached ? 1 : 0.55, outline: isCurrent ? "2px solid currentColor" : "none" }}
            >
              {label}
            </span>
            {i < rungs.length - 1 && <ArrowRight size={12} aria-hidden="true" style={{ opacity: 0.5 }} />}
          </span>
        );
      })}
    </div>
  );
}

export default function JourneysPage() {
  const { t, preferred_language: lang } = useAccessibility();
  const { user } = useAuth();
  const { speak, ttsSupported } = useSpeech();

  const [requestText, setRequestText] = useState("");
  const [intent, setIntent] = useState(null);
  const [draft, setDraft] = useState(null);
  const [journeys, setJourneys] = useState([]);
  const [workload, setWorkload] = useState([]);
  const [linkedElders, setLinkedElders] = useState([]);
  const [ownerId, setOwnerId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [listening, setListening] = useState(false);
  const [rescheduleFor, setRescheduleFor] = useState(null);
  const [rescheduleAt, setRescheduleAt] = useState("");
  const recognitionRef = useRef(null);

  const isCaregiverView = ownerId && user && ownerId !== user.id;
  const params = isCaregiverView ? { owner_user_id: ownerId } : undefined;

  const SpeechRecognitionCtor = typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

  const load = useCallback(async () => {
    try {
      const [jRes, wRes] = await Promise.all([api.get("/journeys", { params }), api.get("/journeys/workload", { params })]);
      setJourneys(jRes.data);
      setWorkload(wRes.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load care journeys.");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ownerId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    api
      .get("/family/linked-elders")
      .then((res) => setLinkedElders(res.data || []))
      .catch(() => setLinkedElders([]));
  }, []);

  const say = (text) => {
    if (ttsSupported && text) speak(text, lang === "te" ? "te" : "en");
  };

  const startListening = () => {
    if (!SpeechRecognitionCtor) return;
    const rec = new SpeechRecognitionCtor();
    rec.lang = lang === "te" ? "te-IN" : "en-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.onstart = () => setListening(true);
    rec.onresult = (ev) => {
      let text = "";
      for (let i = 0; i < ev.results.length; i += 1) text += ev.results[i][0].transcript;
      setRequestText(text.trim());
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
  };

  const understand = async (e) => {
    e?.preventDefault();
    if (!requestText.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.post("/journeys/understand", { request_text: requestText.trim() }, { params });
      setIntent(res.data);
      setDraft({
        journey_type: res.data.journey_type || "appointment",
        appointment_at: toLocalInput(res.data.appointment_at),
        location_name: res.data.location_name || "",
        purpose: res.data.purpose || "",
        needs_transport: res.data.needs_transport,
        needs_companion: res.data.needs_companion,
      });
      say(res.data.questions.length ? res.data.questions.join(" ") : res.data.readback);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not understand the request.");
    } finally {
      setBusy(false);
    }
  };

  const draftMissing = () => {
    if (!draft) return [];
    const missing = [];
    if (draft.journey_type === "appointment") {
      if (!draft.appointment_at) missing.push(t("date & time", "తేదీ & సమయం"));
      if (!draft.location_name.trim()) missing.push(t("hospital / clinic", "ఆసుపత్రి"));
    } else if (!draft.purpose.trim()) {
      missing.push(t("medicine name", "మందు పేరు"));
    }
    return missing;
  };

  const createPlan = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await api.post(
        "/journeys",
        {
          request_text: requestText.trim(),
          journey_type: draft.journey_type,
          appointment_at: draft.appointment_at ? new Date(draft.appointment_at).toISOString() : null,
          location_name: draft.location_name.trim() || null,
          purpose: draft.purpose.trim() || null,
          needs_transport: draft.needs_transport,
          needs_companion: draft.needs_companion,
          extraction_source: intent?.missing_fields?.length ? "user" : intent?.extraction_source || "user",
          idempotency_key: `${requestText.trim().slice(0, 40)}|${draft.appointment_at}|${draft.location_name}`.slice(0, 80),
        },
        { params }
      );
      setNotice(t(`Plan created with ${res.data.steps.length} steps.`, `${res.data.steps.length} దశలతో ప్లాన్ సిద్ధం.`));
      say(res.data.next_action || "");
      setIntent(null);
      setDraft(null);
      setRequestText("");
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create the plan.");
    } finally {
      setBusy(false);
    }
  };

  const act = async (journey, step, action) => {
    let note = null;
    if (NOTE_ACTIONS.has(action)) {
      const prompt =
        action === "complete"
          ? t("How do you know it's done? (optional, e.g. 'Clinic confirmed on phone')", "ఎలా పూర్తైంది? (ఐచ్ఛికం)")
          : t("Reason (optional)", "కారణం (ఐచ్ఛికం)");
      note = window.prompt(prompt);
      if (note === null) return;
    }
    setError("");
    try {
      await api.post(`/journeys/${journey.id}/steps/${step.id}/actions`, { action, note: note || null }, { params });
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "That action isn't allowed right now.");
    }
  };

  const proposeReschedule = async (journey) => {
    if (!rescheduleAt) return;
    setError("");
    try {
      await api.post(`/journeys/${journey.id}/reschedule`, { new_appointment_at: new Date(rescheduleAt).toISOString() }, { params });
      setRescheduleFor(null);
      setRescheduleAt("");
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not propose the change.");
    }
  };

  const decide = async (journey, proposal, decision) => {
    try {
      await api.post(`/journeys/${journey.id}/proposals/${proposal.id}/decision`, { decision }, { params });
      setNotice(decision === "apply" ? t("Plan updated.", "ప్లాన్ నవీకరించబడింది.") : t("Kept the original plan.", "పాత ప్లాన్ ఉంచాం."));
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not apply the change.");
    }
  };

  const cancelJourney = async (journey) => {
    if (!window.confirm(t(`Cancel "${journey.title}" and all its open steps?`, `"${journey.title}" రద్దు చేయాలా?`))) return;
    try {
      await api.post(`/journeys/${journey.id}/cancel`, null, { params });
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not cancel.");
    }
  };

  const missing = draftMissing();

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          <Route size={22} style={{ verticalAlign: "text-bottom", marginRight: "0.4rem" }} />
          {t("Care Journeys", "కేర్ ప్రయాణాలు")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Say what you need once. SAATHI plans every step, asks the right person, waits for your OK, and shows what actually happened.",
            "మీకు కావలసింది ఒక్కసారి చెప్పండి. SAATHI ప్రతి దశను ప్లాన్ చేసి, సరైన వ్యక్తిని అడిగి, మీ అనుమతి కోసం వేచి ఉంటుంది."
          )}
        </p>
      </div>

      {linkedElders.length > 0 && (
        <div className="card" style={{ marginBottom: "1rem", display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap" }}>
          <Users size={18} aria-hidden="true" />
          <label className="form-label" htmlFor="jr-owner" style={{ margin: 0 }}>
            {t("Viewing journeys for", "ఎవరి ప్రయాణాలు")}
          </label>
          <select
            id="jr-owner"
            className="form-control"
            style={{ maxWidth: 320 }}
            value={ownerId || ""}
            onChange={(e) => setOwnerId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">{t("Myself", "నేను")}</option>
            {linkedElders
              .filter((l) => (l.active_scopes || []).includes("tasks"))
              .map((l) => (
                <option key={l.owner_user_id} value={l.owner_user_id}>
                  {l.owner_name} ({l.role})
                </option>
              ))}
          </select>
        </div>
      )}

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {/* 1. Request */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>
          <Sparkles size={18} style={{ verticalAlign: "text-bottom", marginRight: "0.4rem" }} />
          {t("What do you need help with?", "మీకు ఏ సహాయం కావాలి?")}
        </h3>
        <form onSubmit={understand}>
          <label className="sr-only" htmlFor="jr-text">{t("Your request", "మీ అభ్యర్థన")}</label>
          <textarea
            id="jr-text"
            className="form-control"
            rows={3}
            style={{ fontSize: "1.1rem" }}
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            placeholder={t("e.g. I have a hospital appointment tomorrow at 10. I need a ride.", "ఉదా: రేపు 10 గంటలకు ఆసుపత్రి అపాయింట్‌మెంట్, ఆటో కావాలి")}
          />
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.75rem" }}>
            <button type="submit" className="btn btn-primary elderly-btn" disabled={busy || !requestText.trim()}>
              {busy ? t("Thinking…", "ఆలోచిస్తోంది…") : t("Plan it", "ప్లాన్ చేయి")}
            </button>
            {SpeechRecognitionCtor && (
              <button
                type="button"
                className="btn btn-secondary elderly-btn"
                onClick={listening ? () => recognitionRef.current?.stop() : startListening}
                aria-pressed={listening}
              >
                <Mic size={18} /> {listening ? t("Listening… tap to stop", "వింటోంది…") : t("Speak", "మాట్లాడండి")}
              </button>
            )}
          </div>
          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginTop: "0.75rem" }}>
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className="btn btn-ghost btn-sm" onClick={() => setRequestText(ex)}>
                {ex}
              </button>
            ))}
          </div>
        </form>
      </div>

      {/* 2. Read-back & clarification */}
      {intent && draft && (
        <div className="card confirmation-card" style={{ marginBottom: "1.25rem" }}>
          <div className="card-header">
            <h3 className="card-title">{t("Is this right?", "ఇది సరైనదేనా?")}</h3>
            <span className="badge badge-neutral" title="How the request was understood">
              {intent.extraction_source === "llm" ? t("AI understood", "AI అర్థం చేసుకుంది") : t("Keyword parser", "కీవర్డ్ పార్సర్")}
            </span>
          </div>
          {intent.readback && <p style={{ fontSize: "1.1rem", fontWeight: 600 }}>{intent.readback}</p>}
          {intent.questions.length > 0 && (
            <div className="alert alert-info" style={{ fontSize: "1.05rem" }}>
              {intent.questions.map((q) => (
                <div key={q}>❓ {q}</div>
              ))}
              {ttsSupported && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => say(intent.questions.join(" "))}>
                  <Volume2 size={14} /> {t("Read aloud", "చదివి వినిపించు")}
                </button>
              )}
            </div>
          )}
          {intent.validation_notes.map((n) => (
            <div key={n} className="alert alert-warning">{n}</div>
          ))}

          <div className="grid-2" style={{ gap: "0.75rem" }}>
            <div className="form-group">
              <label className="form-label" htmlFor="jr-type">{t("Type", "రకం")}</label>
              <select id="jr-type" className="form-control" value={draft.journey_type} onChange={(e) => setDraft({ ...draft, journey_type: e.target.value })}>
                <option value="appointment">{t("Doctor / hospital visit", "డాక్టర్ / ఆసుపత్రి")}</option>
                <option value="refill">{t("Medicine refill", "మందుల రీఫిల్")}</option>
              </select>
            </div>
            {draft.journey_type === "appointment" && (
              <div className="form-group">
                <label className="form-label" htmlFor="jr-at">{t("Date & time", "తేదీ & సమయం")}</label>
                <input id="jr-at" type="datetime-local" className="form-control" value={draft.appointment_at} onChange={(e) => setDraft({ ...draft, appointment_at: e.target.value })} />
              </div>
            )}
            {draft.journey_type === "appointment" && (
              <div className="form-group">
                <label className="form-label" htmlFor="jr-loc">{t("Hospital / clinic", "ఆసుపత్రి / క్లినిక్")}</label>
                <input id="jr-loc" className="form-control" value={draft.location_name} onChange={(e) => setDraft({ ...draft, location_name: e.target.value })} />
              </div>
            )}
            <div className="form-group">
              <label className="form-label" htmlFor="jr-purpose">
                {draft.journey_type === "refill" ? t("Medicine name", "మందు పేరు") : t("Purpose (optional)", "ఉద్దేశ్యం")}
              </label>
              <input id="jr-purpose" className="form-control" value={draft.purpose} onChange={(e) => setDraft({ ...draft, purpose: e.target.value })} />
            </div>
          </div>
          {draft.journey_type === "appointment" && (
            <div style={{ display: "flex", gap: "1.25rem", flexWrap: "wrap", margin: "0.5rem 0 1rem", fontSize: "1.05rem" }}>
              <label>
                <input type="checkbox" checked={draft.needs_transport} onChange={(e) => setDraft({ ...draft, needs_transport: e.target.checked })} />{" "}
                <Car size={16} /> {t("I need a ride", "నాకు వాహనం కావాలి")}
              </label>
              <label>
                <input type="checkbox" checked={draft.needs_companion} onChange={(e) => setDraft({ ...draft, needs_companion: e.target.checked })} />{" "}
                <HeartHandshake size={16} /> {t("Someone to come with me", "నాతో ఎవరైనా రావాలి")}
              </label>
            </div>
          )}
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
            <button type="button" className="btn btn-primary elderly-btn" disabled={busy || missing.length > 0} onClick={createPlan}>
              <CheckCircle2 size={18} /> {t("Yes, make the plan", "అవును, ప్లాన్ చేయి")}
            </button>
            <button type="button" className="btn btn-ghost elderly-btn" onClick={() => { setIntent(null); setDraft(null); }}>
              {t("Start over", "మళ్ళీ మొదలు")}
            </button>
          </div>
          {missing.length > 0 && (
            <p style={{ color: "var(--text-secondary)", marginTop: "0.5rem" }}>
              {t("Still needed:", "ఇంకా కావాలి:")} {missing.join(", ")}
            </p>
          )}
          <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginTop: "0.5rem" }}>
            <Lock size={12} /> {t("Nothing is booked or sent until you approve each step.", "మీరు ఆమోదించే వరకు ఏదీ బుక్ చేయబడదు.")}
          </p>
        </div>
      )}

      {/* 3. Journeys */}
      {journeys.length === 0 && !intent && (
        <div className="card" style={{ color: "var(--text-secondary)" }}>
          {t("No care journeys yet. Describe a visit or refill above to start one.", "ఇంకా ప్రయాణాలు లేవు.")}
        </div>
      )}

      {journeys.map((j) => {
        const pending = j.proposals.find((p) => p.status === "pending");
        const pct = j.progress.total ? Math.round(((j.progress.completed + j.progress.skipped) / j.progress.total) * 100) : 0;
        const open = !["completed", "cancelled"].includes(j.status);
        return (
          <div key={j.id} className="card" style={{ marginBottom: "1.25rem" }}>
            <div className="card-header" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
              <div>
                <h3 className="card-title" style={{ margin: 0 }}>{j.title}</h3>
                <div style={{ color: "var(--text-secondary)", fontSize: "0.9rem" }}>
                  {j.appointment_at && (
                    <>
                      <CalendarClock size={14} style={{ verticalAlign: "text-bottom" }} /> {fmt(j.appointment_at)} ·{" "}
                    </>
                  )}
                  “{j.request_text}”
                </div>
              </div>
              <span className={`badge ${statusBadge(j.status)}`}>{j.status.replace("_", " ").toUpperCase()}</span>
            </div>

            <div className="progress-track" aria-label={`${pct}% done`} style={{ margin: "0.5rem 0" }}>
              <div className="progress-fill" style={{ width: `${pct}%` }} />
            </div>
            <div style={{ fontSize: "0.9rem", marginBottom: "0.75rem" }}>
              {j.progress.completed}/{j.progress.total} {t("done", "పూర్తి")}
              {j.progress.failed > 0 && <> · <span style={{ color: "var(--danger, #b42318)" }}>{j.progress.failed} {t("failed", "విఫలం")}</span></>}
              {j.next_action && (
                <div style={{ marginTop: "0.35rem", fontWeight: 600 }}>
                  👉 {j.next_action}
                </div>
              )}
            </div>

            {pending && (
              <div className="alert alert-warning" style={{ marginBottom: "1rem" }}>
                <strong>
                  <RefreshCw size={16} style={{ verticalAlign: "text-bottom" }} /> {t("Appointment time changed", "అపాయింట్‌మెంట్ సమయం మారింది")}: {fmt(pending.old_value)} → {fmt(pending.new_value)}
                </strong>
                <p style={{ margin: "0.35rem 0" }}>{t("These parts of your plan are affected. Nothing has changed yet:", "ఇవి ప్రభావితమవుతాయి. ఇంకా ఏదీ మారలేదు:")}</p>
                <ul style={{ margin: "0 0 0.5rem 1.1rem" }}>
                  {pending.impacts.map((imp) => (
                    <li key={imp.step_key}>
                      <strong>{imp.title}</strong> — {imp.effect}
                      {imp.change && imp.change !== "—" && <span style={{ color: "var(--text-secondary)" }}> ({imp.change})</span>}
                    </li>
                  ))}
                </ul>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button type="button" className="btn btn-primary" onClick={() => decide(j, pending, "apply")}>{t("Apply these changes", "మార్పులు వర్తింపజేయి")}</button>
                  <button type="button" className="btn btn-ghost" onClick={() => decide(j, pending, "reject")}>{t("Keep old plan", "పాత ప్లాన్ ఉంచు")}</button>
                </div>
              </div>
            )}

            <ol style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {j.steps.map((s, idx) => {
                const Icon = STEP_ICONS[s.step_type] || ClipboardCheck;
                const dim = s.blocked_by.length > 0 && !["completed", "skipped", "cancelled", "failed"].includes(s.status);
                return (
                  <li
                    key={s.id}
                    style={{
                      borderLeft: `4px solid ${s.status === "completed" ? "var(--success, #16a34a)" : s.status === "failed" ? "var(--danger, #b42318)" : "var(--border, #d0d5dd)"}`,
                      padding: "0.6rem 0 0.9rem 0.9rem",
                      marginLeft: "0.5rem",
                      opacity: dim ? 0.7 : 1,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                      <div style={{ fontWeight: 700, fontSize: "1.05rem" }}>
                        <Icon size={18} style={{ verticalAlign: "text-bottom", marginRight: "0.35rem" }} aria-hidden="true" />
                        {idx + 1}. {s.title}
                        {s.is_simulated && (
                          <span className="badge badge-warning" style={{ marginLeft: "0.4rem" }} title="No real booking or message is made">
                            <FlaskConical size={12} /> {t("SIMULATED", "సిమ్యులేషన్")}
                          </span>
                        )}
                        {s.needs_reconfirmation && <span className="badge badge-warning" style={{ marginLeft: "0.4rem" }}>{t("Re-confirm", "మళ్ళీ నిర్ధారించండి")}</span>}
                      </div>
                      {s.due_at && <span style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>{t("By", "లోపు")} {fmt(s.due_at)}</span>}
                    </div>
                    {s.detail && <div style={{ fontSize: "0.92rem", color: "var(--text-secondary)", margin: "0.2rem 0 0.4rem" }}>{s.detail}</div>}
                    <StatusLadder step={s} />

                    <div style={{ fontSize: "0.88rem", marginTop: "0.4rem", display: "grid", gap: "0.15rem" }}>
                      {s.owner_name && (
                        <div>
                          <HeartHandshake size={13} /> {s.owner_name} — <strong>{s.owner_status}</strong>
                          {s.owner_status === "offered" && s.offer_expires_at && <> ({t("answer by", "జవాబు లోపు")} {fmt(s.offer_expires_at)})</>}
                        </div>
                      )}
                      {s.provider_name && (
                        <div>
                          <Car size={13} /> {s.provider_name} · {s.estimated_cost} · {s.cancellation_policy}
                          {s.provider_reference && <> · Ref {s.provider_reference}</>}
                        </div>
                      )}
                      {s.blocked_by.length > 0 && !["completed", "skipped", "cancelled"].includes(s.status) && (
                        <div style={{ color: "var(--text-secondary)" }}>
                          <Lock size={13} /> {t("After:", "తర్వాత:")} {s.blocked_by.map((k) => j.steps.find((x) => x.step_key === k)?.title || k).join(", ")}
                        </div>
                      )}
                      {s.waiting_on && !s.blocked_by.length && <div style={{ fontWeight: 600 }}>⏳ {s.waiting_on}</div>}
                      {s.verified_by && <div style={{ color: "var(--success, #16a34a)" }}><CheckCircle2 size={13} /> {t("Confirmed by", "నిర్ధారించినవారు")} {s.verified_by}{s.verification_note ? ` — ${s.verification_note}` : ""}</div>}
                      {!s.verified_by && s.verification_note && <div style={{ color: "var(--text-secondary)" }}>{s.verification_note}</div>}
                      {s.failure_reason && <div style={{ color: "var(--danger, #b42318)" }}><AlertTriangle size={13} /> {s.failure_reason}</div>}
                      {s.exception_options.length > 0 && (
                        <div>
                          {t("What you can do:", "మీరు చేయగలిగేది:")}
                          <ul style={{ margin: "0.15rem 0 0 1.1rem" }}>
                            {s.exception_options.map((o) => <li key={o}>{o}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>

                    {s.allowed_actions.length > 0 && (
                      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
                        {s.allowed_actions.map((a) => {
                          const meta = ACTION_LABELS[a] || { en: a, te: a, cls: "btn-ghost" };
                          return (
                            <button key={a} type="button" className={`btn btn-sm ${meta.cls}`} onClick={() => act(j, s, a)}>
                              {t(meta.en, meta.te)}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </li>
                );
              })}
            </ol>

            {open && (
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.75rem", alignItems: "center" }}>
                {j.journey_type === "appointment" && rescheduleFor !== j.id && (
                  <button type="button" className="btn btn-secondary" onClick={() => { setRescheduleFor(j.id); setRescheduleAt(toLocalInput(j.appointment_at)); }}>
                    <RefreshCw size={16} /> {t("Appointment time changed", "సమయం మారింది")}
                  </button>
                )}
                {rescheduleFor === j.id && (
                  <>
                    <label className="sr-only" htmlFor={`rs-${j.id}`}>New time</label>
                    <input id={`rs-${j.id}`} type="datetime-local" className="form-control" style={{ maxWidth: 240 }} value={rescheduleAt} onChange={(e) => setRescheduleAt(e.target.value)} />
                    <button type="button" className="btn btn-primary" onClick={() => proposeReschedule(j)}>{t("Show what changes", "మార్పులు చూపించు")}</button>
                    <button type="button" className="btn btn-ghost" onClick={() => setRescheduleFor(null)}>{t("Close", "మూసివేయి")}</button>
                  </>
                )}
                <button type="button" className="btn btn-ghost" onClick={() => cancelJourney(j)}>
                  <XCircle size={16} /> {t("Cancel journey", "రద్దు చేయి")}
                </button>
              </div>
            )}
          </div>
        );
      })}

      {/* 4. Family workload */}
      {workload.length > 0 && (
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "0.5rem" }}>
            <Users size={18} style={{ verticalAlign: "text-bottom", marginRight: "0.4rem" }} />
            {t("Who is helping", "ఎవరు సహాయం చేస్తున్నారు")}
          </h3>
          <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", marginTop: 0 }}>
            {t(
              "Based only on what family members declared and the tasks they accepted. No location tracking.",
              "కుటుంబ సభ్యులు చెప్పిన వివరాల ఆధారంగా మాత్రమే. లొకేషన్ ట్రాకింగ్ లేదు."
            )}
          </p>
          <div className="item-list">
            {workload.map((w) => (
              <div key={w.family_member_id} className="item-row" style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
                <div>
                  <strong>{w.name}</strong> {w.relationship_label && <span style={{ color: "var(--text-secondary)" }}>({w.relationship_label})</span>}
                  {w.availability_preferences && <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{w.availability_preferences}</div>}
                </div>
                <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                  <span className="badge badge-warning">{w.offered} {t("asked", "అడిగినవి")}</span>
                  <span className="badge badge-primary">{w.accepted} {t("accepted", "అంగీకరించినవి")}</span>
                  <span className="badge badge-success">{w.completed} {t("done", "పూర్తి")}</span>
                  <span className="badge badge-neutral">{w.declined} {t("declined", "తిరస్కరించినవి")}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
