/**
 * Centralized browser-compatible Notification Sound Service using Web Audio API.
 * - Respects user sound_enabled & sound_volume settings
 * - Respects browser autoplay restrictions (unlocks on first interaction; emits visual fallback if blocked)
 * - Deduplicates repeated sounds for the same notification key
 */

const STORAGE_KEY = "saathi_sound_prefs";
const playedNotificationKeys = new Set();

let audioCtx = null;
let audioUnlocked = false;
let listenersBound = false;

function readPrefs() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        sound_enabled: parsed.sound_enabled ?? true,
        sound_volume: typeof parsed.sound_volume === "number" ? parsed.sound_volume : 0.7,
      };
    }
  } catch {
    // ignore storage failures
  }
  return { sound_enabled: true, sound_volume: 0.7 };
}

export function getSoundPrefs() {
  return readPrefs();
}

export function setSoundPrefs(patch) {
  const next = { ...readPrefs(), ...patch };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // ignore
  }
  window.dispatchEvent(new CustomEvent("saathi-sound-prefs-changed", { detail: next }));
  return next;
}

function getAudioContext() {
  if (typeof window === "undefined") return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!audioCtx) {
    audioCtx = new Ctx();
  }
  return audioCtx;
}

export async function unlockAudio() {
  const ctx = getAudioContext();
  if (!ctx) return false;
  try {
    if (ctx.state === "suspended") {
      await ctx.resume();
    }
    audioUnlocked = ctx.state === "running";
    return audioUnlocked;
  } catch {
    return false;
  }
}

export function isAudioUnlocked() {
  if (!audioCtx) return false;
  return audioUnlocked || audioCtx.state === "running";
}

export function initSoundUnlockListeners() {
  if (typeof window === "undefined" || listenersBound) return;
  listenersBound = true;
  const handleFirstGesture = () => {
    unlockAudio();
  };
  window.addEventListener("pointerdown", handleFirstGesture, { passive: true });
  window.addEventListener("keydown", handleFirstGesture, { passive: true });
  window.addEventListener("touchstart", handleFirstGesture, { passive: true });
}

function emitVisualFallback(label, reason) {
  window.dispatchEvent(
    new CustomEvent("saathi-visual-alert", {
      detail: {
        label: label || "New SAATHI AI Alert",
        reason: reason || "Audio playback unavailable until browser audio is enabled.",
        timestamp: Date.now(),
      },
    })
  );
}

/**
 * Play a short, gentle two-tone chime.
 * @param {string|null} dedupeKey Unique key (e.g. `notif-42`) so the same alert isn't replayed twice
 * @param {string} visualLabel Fallback label shown visually if browser blocks autoplay or sound is off
 * @param {boolean} forcePlay Ignore dedupe key (used for manual "Test Sound" button)
 */
export async function playAlertSound(dedupeKey = null, visualLabel = "Alert", forcePlay = false) {
  const prefs = readPrefs();

  if (dedupeKey && !forcePlay) {
    if (playedNotificationKeys.has(dedupeKey)) {
      return { played: false, reason: "deduplicated" };
    }
    playedNotificationKeys.add(dedupeKey);
    if (playedNotificationKeys.size > 300) {
      const oldest = playedNotificationKeys.values().next().value;
      playedNotificationKeys.delete(oldest);
    }
  }

  if (!prefs.sound_enabled) {
    return { played: false, reason: "disabled" };
  }

  const volume = Math.max(0.0, Math.min(1.0, Number(prefs.sound_volume ?? 0.7)));
  if (volume <= 0) {
    return { played: false, reason: "muted" };
  }

  const ctx = getAudioContext();
  if (!ctx) {
    emitVisualFallback(visualLabel, "Browser Web Audio API unavailable; showing visual alert.");
    return { played: false, reason: "unsupported" };
  }

  try {
    if (ctx.state === "suspended") {
      await ctx.resume();
    }
    if (ctx.state !== "running") {
      emitVisualFallback(visualLabel, "Click anywhere or tap 'Enable Sound' to allow alert audio.");
      return { played: false, reason: "autoplay_blocked" };
    }
    audioUnlocked = true;

    const now = ctx.currentTime;
    const playTone = (freq, startOffset, duration) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + startOffset);
      gain.gain.setValueAtTime(0.0001, now + startOffset);
      gain.gain.exponentialRampToValueAtTime(Math.max(0.02, volume * 0.28), now + startOffset + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + startOffset + duration);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + startOffset);
      osc.stop(now + startOffset + duration + 0.02);
    };

    // Short 2-note calm chime (~0.42s total) — never plays continuously
    playTone(587.33, 0.0, 0.18); // D5
    playTone(880.0, 0.16, 0.24); // A5
    return { played: true, reason: "ok" };
  } catch {
    emitVisualFallback(visualLabel, "Sound playback restricted by browser; visual alert active.");
    return { played: false, reason: "playback_error" };
  }
}
