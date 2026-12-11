import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useAuth } from "./AuthContext";

const AccessibilityContext = createContext(null);

const STORAGE_KEY = "saathi_accessibility_prefs";

const DEFAULT_PREFS = {
  preferred_language: "en",
  font_scale: "normal",
  high_contrast: false,
  captions_enabled: true,
  speech_rate: 1.0,
  elderly_mode: false,
  low_literacy_mode: false,
};

function readStoredPrefs() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? { ...DEFAULT_PREFS, ...JSON.parse(raw) } : DEFAULT_PREFS;
  } catch {
    return DEFAULT_PREFS;
  }
}

export function AccessibilityProvider({ children }) {
  const { user, isAuthenticated, updateProfile } = useAuth();
  const [prefs, setPrefs] = useState(readStoredPrefs);
  const [captionText, setCaptionText] = useState("");

  // Sync from backend user profile when authenticated
  useEffect(() => {
    if (user?.profile) {
      const next = {
        preferred_language: user.profile.preferred_language || "en",
        font_scale: user.profile.font_scale || "normal",
        high_contrast: Boolean(user.profile.high_contrast),
        captions_enabled: user.profile.captions_enabled ?? true,
        speech_rate: Number(user.profile.speech_rate || 1.0),
        elderly_mode: Boolean(user.profile.elderly_mode),
        low_literacy_mode: Boolean(user.profile.low_literacy_mode),
      };
      setPrefs(next);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
    }
  }, [user]);

  // Apply font scale & high-contrast classes to <html>
  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove("font-large", "font-xlarge", "high-contrast");
    if (prefs.font_scale === "large") root.classList.add("font-large");
    if (prefs.font_scale === "xlarge") root.classList.add("font-xlarge");
    if (prefs.high_contrast) root.classList.add("high-contrast");
  }, [prefs.font_scale, prefs.high_contrast]);

  const updateAccessibility = useCallback(
    async (patch) => {
      setPrefs((prev) => {
        const merged = { ...prev, ...patch };
        try {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(merged));
        } catch {
          // ignore
        }
        return merged;
      });
      if (isAuthenticated) {
        try {
          await updateProfile(patch);
        } catch {
          // keep local state if offline; caller can handle explicit saves in Settings
        }
      }
    },
    [isAuthenticated, updateProfile]
  );

  const t = useCallback(
    (enText, teText) => (prefs.preferred_language === "te" && teText ? teText : enText),
    [prefs.preferred_language]
  );

  return (
    <AccessibilityContext.Provider
      value={{
        ...prefs,
        captionText,
        setCaptionText,
        updateAccessibility,
        t,
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
}

export function useAccessibility() {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) {
    throw new Error("useAccessibility must be used within AccessibilityProvider");
  }
  return ctx;
}
