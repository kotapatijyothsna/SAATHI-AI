import { useCallback, useEffect, useRef, useState } from "react";
import { useAccessibility } from "../context/AccessibilityContext";

export function useSpeech() {
  const { speech_rate: savedRate, captions_enabled: captionsEnabled, setCaptionText } = useAccessibility();

  const ttsSupported =
    typeof window !== "undefined" &&
    "speechSynthesis" in window &&
    typeof window.SpeechSynthesisUtterance !== "undefined";

  const micSupported =
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) &&
    typeof window !== "undefined" &&
    "MediaRecorder" in window;

  const [voices, setVoices] = useState([]);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [micError, setMicError] = useState("");

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);

  useEffect(() => {
    if (!ttsSupported) return;

    const loadVoices = () => {
      const list = window.speechSynthesis.getVoices() || [];
      setVoices(list);
    };

    loadVoices();
    window.speechSynthesis.addEventListener("voiceschanged", loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener("voiceschanged", loadVoices);
    };
  }, [ttsSupported]);

  const hasTeluguVoice = voices.some((v) => v.lang?.toLowerCase().startsWith("te"));
  const hasEnglishVoice = voices.some((v) => v.lang?.toLowerCase().startsWith("en"));

  const findBestVoice = useCallback(
    (langCode) => {
      const target = (langCode || "en").toLowerCase();
      if (target.startsWith("te")) {
        return voices.find((v) => v.lang?.toLowerCase().startsWith("te")) || null;
      }
      return (
        voices.find((v) => v.lang?.toLowerCase() === "en-in") ||
        voices.find((v) => v.lang?.toLowerCase() === "en-us") ||
        voices.find((v) => v.lang?.toLowerCase().startsWith("en")) ||
        null
      );
    },
    [voices]
  );

  const stopSpeaking = useCallback(() => {
    if (!ttsSupported) return;
    window.speechSynthesis.cancel();
    setIsSpeaking(false);
    setCaptionText("");
  }, [ttsSupported, setCaptionText]);

  const speak = useCallback(
    (text, langCode = "en", options = {}) => {
      setVoiceNotice("");
      if (!text || !text.trim()) return false;

      if (captionsEnabled) {
        setCaptionText(text);
      }

      if (!ttsSupported) {
        setVoiceNotice("Browser text-to-speech is not supported here. Showing text response.");
        return false;
      }

      const targetLang = langCode.toLowerCase().startsWith("te") ? "te" : "en";
      const matchedVoice = findBestVoice(targetLang);

      if (targetLang === "te" && !matchedVoice) {
        setVoiceNotice(
          "No Telugu browser voice is installed on this device. Displaying the Telugu text response instead."
        );
        return false;
      }
      if (targetLang === "en" && !matchedVoice && voices.length === 0) {
        setVoiceNotice("No speech synthesis voices are available in this browser. Showing text response.");
        return false;
      }

      window.speechSynthesis.cancel();
      const utterance = new window.SpeechSynthesisUtterance(text);
      utterance.rate = Number(options.rate || savedRate || 1.0);
      if (matchedVoice) {
        utterance.voice = matchedVoice;
        utterance.lang = matchedVoice.lang;
      } else {
        utterance.lang = targetLang === "te" ? "te-IN" : "en-IN";
      }

      utterance.onstart = () => {
        setIsSpeaking(true);
        if (captionsEnabled) setCaptionText(text);
      };
      utterance.onend = () => {
        setIsSpeaking(false);
        setCaptionText("");
      };
      utterance.onerror = () => {
        setIsSpeaking(false);
        setCaptionText("");
        setVoiceNotice("Speech playback failed on this device; text remains visible.");
      };
      window.speechSynthesis.speak(utterance);
      return true;
    },
    [captionsEnabled, findBestVoice, savedRate, setCaptionText, ttsSupported, voices.length]
  );

  const startRecording = useCallback(async () => {
    setMicError("");
    if (!micSupported) {
      setMicError(
        "Microphone recording is unavailable in this browser. Please type your message or upload an audio file."
      );
      return false;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      const mimeCandidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg"];
      const supportedMime = mimeCandidates.find((m) => window.MediaRecorder.isTypeSupported(m));
      const recorder = supportedMime
        ? new window.MediaRecorder(stream, { mimeType: supportedMime })
        : new window.MediaRecorder(stream);

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      return true;
    } catch (err) {
      const msg =
        err?.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow mic access in your browser or use text chat."
          : `Could not access microphone: ${err?.message || "Unknown error"}`;
      setMicError(msg);
      return false;
    }
  }, [micSupported]);

  const stopRecording = useCallback(() => {
    return new Promise((resolve) => {
      const recorder = mediaRecorderRef.current;
      if (!recorder || recorder.state === "inactive") {
        setIsRecording(false);
        resolve(null);
        return;
      }

      recorder.onstop = () => {
        const mimeType = recorder.mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: mimeType });
        chunksRef.current = [];
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        setIsRecording(false);
        resolve(blob);
      };

      recorder.stop();
    });
  }, []);

  return {
    ttsSupported,
    micSupported,
    hasTeluguVoice,
    hasEnglishVoice,
    isSpeaking,
    isRecording,
    voiceNotice,
    micError,
    setMicError,
    setVoiceNotice,
    speak,
    stopSpeaking,
    startRecording,
    stopRecording,
  };
}
