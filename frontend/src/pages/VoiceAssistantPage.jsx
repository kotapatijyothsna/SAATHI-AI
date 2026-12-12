import { useEffect, useRef, useState } from "react";
import {
  Mic,
  MicOff,
  Radio,
  RotateCcw,
  Send,
  Square,
  Upload,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { useSpeech } from "../hooks/useSpeech";
import api from "../services/api";

export default function VoiceAssistantPage() {
  const { preferred_language: prefLang, t } = useAccessibility();

  const [language, setLanguage] = useState(prefLang === "te" ? "te" : "en");
  const [recognizedText, setRecognizedText] = useState("");
  const [aiReply, setAiReply] = useState("");
  const [replyLang, setReplyLang] = useState("en");
  const [latencyMs, setLatencyMs] = useState(null);
  const [history, setHistory] = useState([]);
  const [listeningLive, setListeningLive] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [error, setError] = useState("");
  // null = unknown yet; false = server-side Whisper is switched off (e.g. low-RAM cloud tier)
  const [whisperEnabled, setWhisperEnabled] = useState(null);

  const recognitionRef = useRef(null);
  const fileInputRef = useRef(null);

  const SpeechRecognitionCtor =
    typeof window !== "undefined"
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;
  const browserSttSupported = Boolean(SpeechRecognitionCtor);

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
    setLanguage(prefLang === "te" ? "te" : "en");
  }, [prefLang]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // ignore
        }
      }
      stopSpeaking();
    };
  }, [stopSpeaking]);

  useEffect(() => {
    let active = true;
    api
      .get("/voice/status")
      .then(({ data }) => {
        if (active) setWhisperEnabled(data?.enabled !== false);
      })
      .catch(() => {
        if (active) setWhisperEnabled(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const whisperOff = whisperEnabled === false;

  const sendToVoiceAgent = async (transcriptText) => {
    const clean = (transcriptText || "").trim();
    if (!clean || generating) return;

    setGenerating(true);
    setError("");
    setRecognizedText(clean);

    try {
      const { data } = await api.post("/voice/assist", {
        transcript: clean,
        language,
        history: history.slice(-6).map((h) => ({ role: h.role, content: h.content })),
      });
      setAiReply(data.reply);
      setReplyLang(data.response_language || language);
      setLatencyMs(data.latency_ms ?? null);
      if (data.error) {
        setError(data.error);
      }

      setHistory((prev) => [
        ...prev,
        { id: `${Date.now()}-u`, role: "user", content: clean, lang: language },
        {
          id: `${Date.now()}-a`,
          role: "assistant",
          content: data.reply,
          lang: data.response_language || language,
          latencyMs: data.latency_ms,
        },
      ]);

      if (autoSpeak && data.reply) {
        speak(data.reply, data.response_language || language);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Voice AI request failed. Text fallback remains active below.");
    } finally {
      setGenerating(false);
    }
  };

  const startBrowserSpeechRecognition = () => {
    if (!SpeechRecognitionCtor) return;
    setError("");
    setMicError("");

    try {
      const recognition = new SpeechRecognitionCtor();
      recognition.lang = language === "te" ? "te-IN" : "en-IN";
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.maxAlternatives = 1;

      let latestFinal = "";
      recognition.onstart = () => setListeningLive(true);
      recognition.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            latestFinal += `${chunk} `;
          } else {
            interim += chunk;
          }
        }
        setRecognizedText((latestFinal || interim).trim());
      };
      recognition.onerror = (ev) => {
        setListeningLive(false);
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          setMicError(
            "Microphone permission was denied. Please allow microphone access or type your message below."
          );
        } else if (ev.error !== "aborted") {
          setMicError(
            `Browser speech recognition stopped (${ev.error}). ${
              whisperOff ? "Please try again or type below." : "You can use Whisper Mic or type below."
            }`
          );
        }
      };
      recognition.onend = () => {
        setListeningLive(false);
        const finalClean = latestFinal.trim();
        if (finalClean) {
          sendToVoiceAgent(finalClean);
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err) {
      setListeningLive(false);
      setMicError(`Could not start browser speech recognition: ${err.message}`);
    }
  };

  const stopListeningAll = async () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      setListeningLive(false);
    }
    if (isRecording) {
      const blob = await stopRecording();
      if (blob && blob.size > 0) {
        const ext = blob.type.includes("ogg") ? "ogg" : "webm";
        await processWhisperAudio(blob, `voice.${ext}`);
      }
    }
  };

  const processWhisperAudio = async (blob, filename) => {
    setTranscribing(true);
    setError("");
    setMicError("");
    try {
      const formData = new FormData();
      formData.append("file", blob, filename);
      formData.append("language", language);

      const { data: tr } = await api.post("/voice/transcribe", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      if (!tr.success && /disabled/i.test(String(tr.error || ""))) {
        // Server has Whisper switched off (low-RAM cloud tier): hide those controls instead of erroring.
        setWhisperEnabled(false);
        return;
      }
      if (!tr.success || !(tr.text || "").trim()) {
        setMicError(tr.error || "Could not recognize speech. Please try again or type your message.");
        return;
      }
      setRecognizedText(tr.text);
      await sendToVoiceAgent(tr.text);
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (err.response?.status === 503 || /disabled/i.test(String(detail || ""))) {
        // Server has Whisper switched off: hide those controls instead of showing an error.
        setWhisperEnabled(false);
      } else {
        setMicError(detail || "Speech transcription failed. Text fallback is available.");
      }
    } finally {
      setTranscribing(false);
    }
  };

  const handleWhisperToggle = async () => {
    if (isRecording) {
      await stopListeningAll();
    } else {
      await startRecording();
    }
  };

  const handleAudioUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await processWhisperAudio(file, file.name);
    e.target.value = "";
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-end",
          flexWrap: "wrap",
          gap: "0.75rem",
          marginBottom: "1.25rem",
        }}
      >
        <div>
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
            {t("SAATHI AI Voice Assistant", "SAATHI AI వాయిస్ అసిస్టెంట్")}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            {t(
              "Dedicated voice interface powered by VoiceAgent (English & Telugu STT + fast direct AI reply + TTS).",
              "తెలుగు మరియు ఇంగ్లీష్ వాయిస్ సహాయం — నేరుగా మాట్లాడి సమాధానం వినండి."
            )}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
          <label htmlFor="va-lang" className="form-label" style={{ margin: 0 }}>
            {t("Language:", "భాష:")}
          </label>
          <select
            id="va-lang"
            className="form-control"
            style={{ width: "auto" }}
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            aria-label="Voice Assistant Language"
          >
            <option value="en">English (en)</option>
            <option value="te">Telugu (తెలుగు)</option>
          </select>

          <button
            type="button"
            className={`btn btn-sm ${autoSpeak ? "btn-teal" : "btn-secondary"}`}
            onClick={() => {
              if (autoSpeak) stopSpeaking();
              setAutoSpeak(!autoSpeak);
            }}
          >
            {autoSpeak ? <Volume2 size={15} /> : <VolumeX size={15} />}
            <span>{autoSpeak ? t("Auto-Speak On", "ఆటో స్పీక్ ఆన్") : t("Auto-Speak Off", "ఆటో స్పీక్ ఆఫ్")}</span>
          </button>
        </div>
      </div>

      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "1rem" }}>
        <span className={`badge ${browserSttSupported ? "badge-success" : "badge-neutral"}`}>
          {browserSttSupported ? "Browser Speech Recognition Ready" : "Browser STT Unavailable (Whisper/Text Active)"}
        </span>
        <span className={`badge ${hasEnglishVoice ? "badge-teal" : "badge-warning"}`}>
          {hasEnglishVoice ? "English TTS Voice Ready" : "No English TTS Voice"}
        </span>
        <span className={`badge ${hasTeluguVoice ? "badge-teal" : "badge-warning"}`}>
          {hasTeluguVoice ? "Telugu TTS Voice Ready" : "Telugu TTS Missing (Text Fallback)"}
        </span>
        {whisperEnabled === true && <span className="badge badge-primary">Whisper Offline STT Ready</span>}
        {whisperOff && (
          <span
            className="badge badge-neutral"
            title="Offline Whisper needs 2 GB+ RAM, so it runs on the local/demo server. The cloud version uses your browser's speech recognition."
          >
            Cloud mode: Browser Speech Active
          </span>
        )}
      </div>

      {micError && <div role="alert" className="alert alert-error">{micError}</div>}
      {voiceNotice && <div role="status" className="alert alert-warning">{voiceNotice}</div>}
      {error && <div role="alert" className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        {/* Voice Controls & Live Interaction */}
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "0.85rem" }}>
            {t("Speak & Control", "వాయిస్ నియంత్రణలు")}
          </h3>

          <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", marginBottom: "1rem" }}>
            {browserSttSupported && (
              <button
                type="button"
                className="btn btn-primary elderly-btn"
                onClick={startBrowserSpeechRecognition}
                disabled={listeningLive || isRecording || generating || transcribing}
              >
                <Mic size={18} />
                <span>{listeningLive ? t("Listening...", "వింటోంది...") : t("Fast Voice Speak", "వాయిస్ మాట్లాడండి")}</span>
              </button>
            )}

            {!whisperOff && (
            <button
              type="button"
              className={`btn elderly-btn ${isRecording ? "btn-danger" : "btn-teal"}`}
              onClick={handleWhisperToggle}
              disabled={listeningLive || transcribing || generating}
            >
              {isRecording ? <MicOff size={18} /> : <Radio size={18} />}
              <span>
                {isRecording
                  ? t("Finish Recording", "రికార్డింగ్ ఆపండి")
                  : transcribing
                  ? t("Transcribing...", "మారుస్తోంది...")
                  : t("Whisper Mic (Offline STT)", "విస్పర్ మైక్")}
              </span>
            </button>
            )}

            <button
              type="button"
              className="btn btn-danger btn-sm"
              onClick={stopListeningAll}
              disabled={!listeningLive && !isRecording}
            >
              <Square size={15} />
              <span>{t("Stop Listening", "వినడం ఆపండి")}</span>
            </button>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={stopSpeaking}
              disabled={!isSpeaking}
            >
              <VolumeX size={15} />
              <span>{t("Stop Speaking", "మాట్లాడటం ఆపండి")}</span>
            </button>

            {!whisperOff && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => fileInputRef.current?.click()}
                disabled={transcribing || generating}
              >
                <Upload size={15} />
                <span>{t("Upload Audio", "ఆడియో అప్‌లోడ్")}</span>
              </button>
            )}
            <input
              ref={fileInputRef}
              type="file"
              accept="audio/*"
              style={{ display: "none" }}
              onChange={handleAudioUpload}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="va-transcript">
              {t("Recognized Speech (editable text fallback)", "గుర్తించిన మాటలు (మార్చవచ్చు)")}
            </label>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <input
                id="va-transcript"
                type="text"
                className="form-control"
                value={recognizedText}
                onChange={(e) => setRecognizedText(e.target.value)}
                placeholder={
                  language === "te"
                    ? "తెలుగు లేదా ఇంగ్లీష్‌లో మాట్లాడండి లేదా ఇక్కడ టైప్ చేయండి..."
                    : "Speak or type a voice query here..."
                }
              />
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => sendToVoiceAgent(recognizedText)}
                disabled={!recognizedText.trim() || generating}
              >
                <Send size={16} />
                <span>{generating ? "..." : t("Ask", "అడగండి")}</span>
              </button>
            </div>
          </div>

          {/* Live AI Reply Box */}
          <div
            style={{
              padding: "0.9rem 1rem",
              borderRadius: "var(--radius-sm)",
              background: "var(--bg-subtle)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.4rem" }}>
              <strong style={{ fontSize: "0.88rem", color: "var(--primary)" }}>
                {t("Voice AI Response", "వాయిస్ AI సమాధానం")}
              </strong>
              <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
                {latencyMs !== null && <span className="badge badge-neutral">{latencyMs} ms</span>}
                {aiReply && ttsSupported && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => speak(aiReply, replyLang)}
                  >
                    <Volume2 size={14} />
                    <span>{t("Play Voice", "వినండి")}</span>
                  </button>
                )}
              </div>
            </div>
            <p style={{ margin: 0, fontSize: "0.96rem", lineHeight: 1.55 }}>
              {generating
                ? t("Generating voice response...", "సమాధానం తయారు చేస్తోంది...")
                : aiReply || t("Your spoken answer will appear and play here.", "మీ సమాధానం ఇక్కడ కనిపిస్తుంది.")}
            </p>
          </div>
        </div>

        {/* Separate Voice Conversation History */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{t("Voice Conversation History", "వాయిస్ సంభాషణ చరిత్ర")}</h3>
            {history.length > 0 && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setHistory([])}>
                <RotateCcw size={14} />
                <span>{t("Clear", "క్లియర్")}</span>
              </button>
            )}
          </div>
          {history.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>
              {t(
                "Voice conversations stay separate from your text AI Companion history.",
                "వాయిస్ సంభాషణలు టెక్స్ట్ చాట్ నుండి వేరుగా ఉంటాయి."
              )}
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem", maxHeight: "420px", overflowY: "auto" }}>
              {history.map((item) => (
                <div
                  key={item.id}
                  className={`chat-bubble ${item.role === "user" ? "chat-bubble-user" : "chat-bubble-assistant"}`}
                  style={{ maxWidth: "100%" }}
                >
                  <div style={{ fontSize: "0.75rem", opacity: 0.8, marginBottom: "0.2rem" }}>
                    {item.role === "user" ? t("You (Voice)", "మీరు") : `VoiceAgent (${item.lang || "en"})`}
                    {item.latencyMs ? ` · ${item.latencyMs} ms` : ""}
                  </div>
                  <div>{item.content}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
