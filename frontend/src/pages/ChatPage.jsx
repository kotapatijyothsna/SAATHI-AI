import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Edit3,
  Mail,
  Mic,
  Send,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import api, { API_BASE_URL } from "../services/api";

const QUICK_PROMPTS = [
  "Create a reminder for 8 PM to drink water",
  "Schedule a test-mode safety check-in for 10 minutes from now",
  "Remind me to call Mom this Sunday",
  "Add milk and eggs to my shopping list",
];

export default function ChatPage() {
  const { elderly_mode: elderlyMode, t } = useAccessibility();

  const [messages, setMessages] = useState([]);
  const [streamingReply, setStreamingReply] = useState("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [aiConfigured, setAiConfigured] = useState(true);
  const [requireConfirm, setRequireConfirm] = useState(true);
  const [lastLatencyMs, setLastLatencyMs] = useState(null);
  const [pendingConfirmation, setPendingConfirmation] = useState(null);
  const [editingActionIdx, setEditingActionIdx] = useState(null);
  const [error, setError] = useState("");

  const bottomRef = useRef(null);
  const inFlightRef = useRef(false);

  useEffect(() => {
    const loadInitial = async () => {
      try {
        const [healthRes, historyRes] = await Promise.all([
          api.get("/health"),
          api.get("/chat/history"),
        ]);
        setAiConfigured(Boolean(healthRes.data.ai_configured));
        setMessages(historyRes.data);
      } catch (err) {
        setError(err.response?.data?.detail || "Could not load chat history.");
      } finally {
        setLoading(false);
      }
    };
    loadInitial();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingReply, pendingConfirmation]);

  const sendMessage = async (textToSend) => {
    const clean = textToSend.trim();
    if (!clean || inFlightRef.current || sending) return;

    inFlightRef.current = true;
    setSending(true);
    setError("");
    setInput("");
    setStreamingReply("");
    setPendingConfirmation(null);
    setEditingActionIdx(null);

    const optimisticUserId = `temp-user-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: optimisticUserId, role: "user", content: clean, agents_used: [], actions: [] },
    ]);

    try {
      const token = localStorage.getItem("saathi_token");
      const resp = await fetch(`${API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: clean, require_confirmation: requireConfirm }),
      });

      if (resp.status === 401) {
        const currentPath = window.location.pathname;
        if (currentPath !== "/login" && currentPath !== "/register" && currentPath !== "/") {
          localStorage.removeItem("saathi_token");
          window.location.href = "/login";
        }
        throw new Error("Session expired. Please log in again.");
      }

      if (!resp.ok || !resp.body) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || `Request failed (${resp.status})`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalPayload = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const evt of events) {
          const line = evt
            .split("\n")
            .find((l) => l.startsWith("data: "));
          if (!line) continue;
          const payload = JSON.parse(line.slice(6));
          if (payload.type === "token" && payload.text) {
            setStreamingReply((prev) => prev + payload.text);
          } else if (payload.type === "done" && payload.response) {
            finalPayload = payload.response;
          }
        }
      }

      if (finalPayload) {
        setAiConfigured(Boolean(finalPayload.ai_configured));
        if (finalPayload.latency_ms) {
          setLastLatencyMs(finalPayload.latency_ms);
        }
        setStreamingReply("");
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUserId),
          finalPayload.user_message,
          finalPayload.assistant_message,
        ]);

        if (finalPayload.pending_confirmation && finalPayload.proposed_actions?.length > 0) {
          setPendingConfirmation({
            original_message: clean,
            response_language: finalPayload.response_language || "en",
            actions: finalPayload.proposed_actions,
          });
        }
      }
    } catch (err) {
      setStreamingReply("");
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserId));
      setError(err.message || "Failed to send message.");
    } finally {
      inFlightRef.current = false;
      setSending(false);
    }
  };

  const handleConfirmPending = async () => {
    if (!pendingConfirmation || inFlightRef.current || sending) return;
    inFlightRef.current = true;
    setSending(true);
    setError("");
    try {
      const { data } = await api.post("/chat/confirm", pendingConfirmation);
      setMessages((prev) => [...prev, data.user_message, data.assistant_message]);
      setPendingConfirmation(null);
      setEditingActionIdx(null);
      window.dispatchEvent(new Event("saathi-notifications-updated"));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save confirmed action.");
    } finally {
      inFlightRef.current = false;
      setSending(false);
    }
  };

  const handleCancelPending = () => {
    setPendingConfirmation(null);
    setEditingActionIdx(null);
  };

  const updatePendingPayloadField = (idx, fieldKey, newVal) => {
    setPendingConfirmation((prev) => {
      if (!prev) return prev;
      const nextActions = prev.actions.map((act, i) =>
        i === idx ? { ...act, payload: { ...act.payload, [fieldKey]: newVal } } : act
      );
      return { ...prev, actions: nextActions };
    });
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(input);
  };

  return (
    <div className="card chat-container">
      <div
        className="card-header"
        style={{ borderBottom: "1px solid var(--border)", paddingBottom: "0.75rem", flexWrap: "wrap" }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
          <Bot size={20} color="var(--primary)" />
          <div>
            <h2 className="card-title">{t("SAATHI AI Companion", "SAATHI AI సహాయకుడు")}</h2>
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
              {t(
                "High-Speed Streaming Chat (English / తెలుగు) · Confirmation System Active",
                "వేగవంతమైన టెక్స్ట్ చాట్ (తెలుగు / ఇంగ్లీష్) · నిర్ధారణ వ్యవస్థ"
              )}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
          <Link to="/voice" className="btn btn-teal btn-sm">
            <Mic size={14} />
            <span>{t("Open Voice Assistant", "వాయిస్ అసిస్టెంట్")}</span>
          </Link>

          <button
            type="button"
            className={`btn btn-sm ${requireConfirm ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setRequireConfirm((v) => !v)}
            title="Ask for confirmation before saving actions"
          >
            <ShieldCheck size={14} />
            <span>{requireConfirm ? t("Confirm Before Save", "సేవ్ ముందు నిర్ధారణ") : t("Auto Save", "ఆటో సేవ్")}</span>
          </button>

          <Link to="/contacts" className="btn btn-secondary btn-sm">
            <Mail size={14} />
            <span>{t("Trusted Contacts", "నమ్మకమైన వ్యక్తులు")}</span>
          </Link>

          {lastLatencyMs !== null && <span className="badge badge-neutral">{lastLatencyMs} ms</span>}
          <span className={`badge ${aiConfigured ? "badge-success" : "badge-warning"}`}>
            {aiConfigured ? "Gemini Fast Ready" : "Gemini Key Missing"}
          </span>
        </div>
      </div>

      {!aiConfigured && (
        <div className="alert alert-warning" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          <AlertTriangle size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Gemini AI is not configured.</strong> Set <code>GEMINI_API_KEY</code> in{" "}
            <code>backend/.env</code> to enable AI replies. All manual features continue to work.
          </div>
        </div>
      )}

      {error && (
        <div role="alert" className="alert alert-error" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          <div style={{ flex: 1 }}>{error}</div>
          <Link to="/contacts" className="btn btn-secondary btn-sm">
            {t("Contact Trusted Person", "నమ్మకమైన వ్యక్తిని సంప్రదించండి")}
          </Link>
        </div>
      )}

      <div className="chat-messages">
        {loading ? (
          <p style={{ color: "var(--text-muted)" }}>Loading conversation...</p>
        ) : messages.length === 0 ? (
          <div style={{ padding: "1.5rem 0.5rem" }}>
            <p style={{ color: "var(--text-secondary)", marginTop: 0 }}>
              {t(
                "Ask a question or try one of these everyday requests:",
                "ఇంగ్లీష్ లేదా తెలుగులో టైప్ చేయండి:"
              )}
            </p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  className={`btn btn-secondary ${elderlyMode ? "elderly-btn" : "btn-sm"}`}
                  onClick={() => sendMessage(q)}
                  disabled={sending}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`chat-bubble ${msg.role}`}>
              <div style={{ whiteSpace: "pre-wrap" }}>{msg.content}</div>

              {msg.role === "assistant" && msg.agents_used?.length > 0 && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginTop: "0.5rem" }}>
                  {msg.agents_used.map((agent) => (
                    <span key={agent} className="badge badge-primary">
                      {agent}
                    </span>
                  ))}
                </div>
              )}

              {msg.role === "assistant" && msg.actions?.length > 0 && (
                <div style={{ marginTop: "0.5rem", display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                  {msg.actions.map((act, idx) => (
                    <div
                      key={`${msg.id}-act-${idx}`}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.35rem",
                        fontSize: "0.8rem",
                        color: act.success ? "var(--success)" : "var(--danger)",
                      }}
                    >
                      {act.success ? <CheckCircle2 size={14} /> : <XCircle size={14} />}
                      <span>{act.message}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}

        {/* Progressive Streaming Response & Typing Indicator */}
        {sending && (
          <div className="chat-bubble assistant" aria-live="polite">
            {streamingReply ? (
              <div style={{ whiteSpace: "pre-wrap" }}>{streamingReply}</div>
            ) : (
              <span style={{ color: "var(--text-muted)" }}>
                {t("SAATHI AI is typing...", "SAATHI AI సమాధానం రాస్తోంది...")}
              </span>
            )}
          </div>
        )}

        {/* Confirmation System Card */}
        {pendingConfirmation && (
          <div className="confirmation-card" role="region" aria-label="Action Confirmation">
            <strong style={{ display: "block", marginBottom: "0.5rem" }}>
              {t("Confirm Details Before Saving", "సేవ్ చేసే ముందు వివరాలను నిర్ధారించండి")}
            </strong>
            <div className="item-list" style={{ marginBottom: "0.75rem" }}>
              {pendingConfirmation.actions.map((act, idx) => (
                <div key={`conf-${idx}`} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.45rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                    <span style={{ fontWeight: 600 }}>{act.confirmation_text}</span>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setEditingActionIdx(editingActionIdx === idx ? null : idx)}
                    >
                      <Edit3 size={14} />
                      <span>{editingActionIdx === idx ? t("Done Editing", "పూర్తయింది") : t("Correct", "సవరించండి")}</span>
                    </button>
                  </div>

                  {editingActionIdx === idx && (
                    <div className="grid-2" style={{ gap: "0.5rem", marginTop: "0.25rem" }}>
                      {"title" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.title || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "title", e.target.value)}
                          placeholder="Title"
                        />
                      )}
                      {"name" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.name || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "name", e.target.value)}
                          placeholder="Name"
                        />
                      )}
                      {"remind_at" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.remind_at || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "remind_at", e.target.value)}
                          placeholder="YYYY-MM-DDTHH:MM:SS"
                        />
                      )}
                      {"scheduled_time" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.scheduled_time || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "scheduled_time", e.target.value)}
                          placeholder="HH:MM"
                        />
                      )}
                      {"contact_name" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.contact_name || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "contact_name", e.target.value)}
                          placeholder="Contact name"
                        />
                      )}
                      {"description" in act.payload && (
                        <input
                          type="text"
                          className="form-control"
                          value={act.payload.description || ""}
                          onChange={(e) => updatePendingPayloadField(idx, "description", e.target.value)}
                          placeholder="Details / Address"
                        />
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-teal"
                onClick={handleConfirmPending}
                disabled={sending}
              >
                <CheckCircle2 size={16} />
                <span>{t("Confirm & Save", "నిర్ధారించి సేవ్ చేయండి")}</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleCancelPending}
                disabled={sending}
              >
                {t("Cancel", "రద్దు చేయండి")}
              </button>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={handleSubmit}
        style={{
          display: "flex",
          gap: "0.5rem",
          paddingTop: "0.75rem",
          borderTop: "1px solid var(--border)",
          flexWrap: "wrap",
        }}
      >
        <input
          type="text"
          className="form-control"
          style={{ flex: "1 1 260px" }}
          placeholder={t(
            "Ask a question or create a reminder (English / తెలుగు)...",
            "ప్రశ్న అడగండి లేదా రిమైండర్ పెట్టండి..."
          )}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
        />
        <button
          type="submit"
          className={`btn btn-primary ${elderlyMode ? "elderly-btn" : ""}`}
          disabled={sending || !input.trim()}
        >
          <Send size={16} />
          <span>{sending ? t("Sending...", "పంపుతోంది...") : t("Send", "పంపండి")}</span>
        </button>
      </form>
    </div>
  );
}
