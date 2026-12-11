import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Mic,
  MicOff,
  Send,
  Upload,
  Volume2,
  VolumeX,
  XCircle,
} from "lucide-react";
import { useSpeech } from "../hooks/useSpeech";
import api from "../services/api";

const QUICK_PROMPTS = [
  "Create a reminder for 8 PM to drink water",
  "Schedule a test-mode safety check-in for 10 minutes from now",
  "Remind me to call Mom this Sunday",
  "Add milk and eggs to my shopping list",
];

function detectTelugu(text) {
  return /[\u0C00-\u0C7F]/.test(text || "");
}

export default function ChatPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [aiConfigured, setAiConfigured] = useState(true);
  const [voiceLang, setVoiceLang] = useState("auto");
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [lastTranscriptInfo, setLastTranscriptInfo] = useState(null);
  const [error, setError] = useState("");

  const bottomRef = useRef(null);
  const fileInputRef = useRef(null);

  const {
    ttsSupported,
    hasTeluguVoice,
    hasEnglishVoice,
    isSpeaking,
    isRecording,
    voiceNotice,
    micError,
    setMicError,
    speak,
    stopSpeaking,
    startRecording,
    stopRecording,
  } = useSpeech();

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
  }, [messages]);

  const sendMessage = async (textToSend) => {
    const clean = textToSend.trim();
    if (!clean || sending) return;

    setSending(true);
    setError("");
    setInput("");

    try {
      const { data } = await api.post("/chat/message", { message: clean });
      setAiConfigured(Boolean(data.ai_configured));
      setMessages((prev) => [...prev, data.user_message, data.assistant_message]);
      if (autoSpeak && data.assistant_message?.content) {
        const lang = data.response_language || (detectTelugu(data.assistant_message.content) ? "te" : "en");
        speak(data.assistant_message.content, lang);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to send message.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(input);
  };

  const sendAudioBlob = async (blob, filename) => {
    setTranscribing(true);
    setError("");
    setMicError("");
    try {
      const formData = new FormData();
      formData.append("file", blob, filename);
      formData.append("language", voiceLang);

      const { data } = await api.post("/voice/chat", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      const tr = data.transcription;
      setLastTranscriptInfo(tr);

      if (!tr.success) {
        setMicError(tr.error || "Could not transcribe speech. Please try again or use text chat.");
        return;
      }

      if (data.chat) {
        setAiConfigured(Boolean(data.chat.ai_configured));
        setMessages((prev) => [...prev, data.chat.user_message, data.chat.assistant_message]);
        if (autoSpeak && data.chat.assistant_message?.content) {
          const lang = data.chat.response_language || tr.detected_language || "en";
          speak(data.chat.assistant_message.content, lang);
        }
      }
    } catch (err) {
      setMicError(err.response?.data?.detail || "Voice processing failed. You can continue using text chat.");
    } finally {
      setTranscribing(false);
    }
  };

  const handleMicToggle = async () => {
    if (isRecording) {
      const blob = await stopRecording();
      if (blob && blob.size > 0) {
        const ext = blob.type.includes("ogg") ? "ogg" : "webm";
        await sendAudioBlob(blob, `recording.${ext}`);
      } else {
        setMicError("No audio captured. Please try speaking again.");
      }
    } else {
      await startRecording();
    }
  };

  const handleAudioUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await sendAudioBlob(file, file.name);
    e.target.value = "";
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
            <h2 className="card-title">SAATHI AI Companion</h2>
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
              Text & Multilingual Voice (English / Telugu) · All 9 Agents Active
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
          <select
            aria-label="Voice Language"
            className="form-control"
            style={{ width: "auto", padding: "0.35rem 0.6rem", fontSize: "0.82rem" }}
            value={voiceLang}
            onChange={(e) => setVoiceLang(e.target.value)}
          >
            <option value="auto">Voice: Auto (EN / TE)</option>
            <option value="en">Voice: English</option>
            <option value="te">Voice: Telugu (తెలుగు)</option>
          </select>

          <button
            type="button"
            className={`btn btn-sm ${autoSpeak ? "btn-teal" : "btn-secondary"}`}
            onClick={() => {
              if (isSpeaking) stopSpeaking();
              setAutoSpeak((v) => !v);
            }}
            title="Toggle automatic voice playback"
          >
            {autoSpeak ? <Volume2 size={15} /> : <VolumeX size={15} />}
            <span>{autoSpeak ? "TTS On" : "TTS Off"}</span>
          </button>

          {isSpeaking && (
            <button type="button" className="btn btn-danger btn-sm" onClick={stopSpeaking}>
              Stop Audio
            </button>
          )}

          <span className={`badge ${aiConfigured ? "badge-success" : "badge-warning"}`}>
            {aiConfigured ? "Gemini Connected" : "Gemini Key Missing"}
          </span>
        </div>
      </div>

      {/* Voice capability & status bar */}
      <div
        style={{
          display: "flex",
          gap: "0.5rem",
          flexWrap: "wrap",
          paddingTop: "0.5rem",
          fontSize: "0.78rem",
          color: "var(--text-muted)",
        }}
      >
        <span>STT: Whisper Small (CPU INT8)</span>
        <span>·</span>
        <span>
          Browser TTS:{" "}
          {!ttsSupported
            ? "Unsupported (text fallback)"
            : `EN ${hasEnglishVoice ? "ready" : "missing"} / TE ${hasTeluguVoice ? "ready" : "not installed (text fallback)"}`}
        </span>
        {lastTranscriptInfo?.success && (
          <>
            <span>·</span>
            <span style={{ color: "var(--teal)", fontWeight: 600 }}>
              Heard ({lastTranscriptInfo.detected_language}): &ldquo;{lastTranscriptInfo.text}&rdquo;
            </span>
          </>
        )}
      </div>

      {!aiConfigured && (
        <div className="alert alert-warning" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          <AlertTriangle size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Gemini AI is not configured.</strong> Set <code>GEMINI_API_KEY</code> in{" "}
            <code>backend/.env</code> to enable AI replies. Voice transcription (Whisper) and all
            manual tools still work.
          </div>
        </div>
      )}

      {voiceNotice && (
        <div className="alert alert-info" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          {voiceNotice}
        </div>
      )}

      {micError && (
        <div className="alert alert-warning" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          {micError}
        </div>
      )}

      {error && (
        <div className="alert alert-error" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
          {error}
        </div>
      )}

      <div className="chat-messages">
        {loading ? (
          <p style={{ color: "var(--text-muted)" }}>Loading conversation...</p>
        ) : messages.length === 0 ? (
          <div style={{ padding: "1.5rem 0.5rem" }}>
            <p style={{ color: "var(--text-secondary)", marginTop: 0 }}>
              Type or speak in English or Telugu. Try one of these everyday requests:
            </p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => sendMessage(q)}
                  disabled={sending || transcribing}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`chat-bubble ${msg.role}`}>
              <div>{msg.content}</div>

              {msg.role === "assistant" && (
                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    alignItems: "center",
                    gap: "0.35rem",
                    marginTop: "0.55rem",
                  }}
                >
                  {msg.agents_used?.map((agent) => (
                    <span key={agent} className="badge badge-primary">
                      {agent}
                    </span>
                  ))}
                  {ttsSupported && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.15rem 0.45rem", fontSize: "0.75rem" }}
                      onClick={() => speak(msg.content, detectTelugu(msg.content) ? "te" : "en")}
                    >
                      <Volume2 size={13} />
                      <span>Speak</span>
                    </button>
                  )}
                </div>
              )}

              {msg.role === "assistant" && msg.actions?.length > 0 && (
                <div style={{ marginTop: "0.55rem", display: "flex", flexDirection: "column", gap: "0.25rem" }}>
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
        {(sending || transcribing) && (
          <div className="chat-bubble assistant" style={{ color: "var(--text-muted)" }}>
            {transcribing ? "Transcribing voice with Whisper Small (CPU INT8)..." : "Coordinating agents..."}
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
        <button
          type="button"
          className={`btn ${isRecording ? "btn-danger" : "btn-secondary"}`}
          onClick={handleMicToggle}
          disabled={sending || transcribing}
          title={isRecording ? "Stop recording and send" : "Record voice message (English or Telugu)"}
        >
          {isRecording ? <MicOff size={16} /> : <Mic size={16} />}
          <span>{isRecording ? "Stop" : "Speak"}</span>
        </button>

        <input
          ref={fileInputRef}
          type="file"
          accept="audio/*,.webm,.wav,.mp3,.ogg,.m4a"
          style={{ display: "none" }}
          onChange={handleAudioUpload}
        />
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => fileInputRef.current?.click()}
          disabled={sending || transcribing || isRecording}
          title="Upload an English or Telugu audio recording"
        >
          <Upload size={16} />
        </button>

        <input
          type="text"
          className="form-control"
          style={{ flex: "1 1 220px" }}
          placeholder="Type or use Speak (English / తెలుగు)..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending || transcribing}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={sending || transcribing || !input.trim()}
        >
          <Send size={16} />
          <span>Send</span>
        </button>
      </form>
    </div>
  );
}
