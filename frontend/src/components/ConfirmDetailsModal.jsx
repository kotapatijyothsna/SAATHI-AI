import { useEffect } from "react";
import { CheckCircle2, Edit3, Volume2, X } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { useSpeech } from "../hooks/useSpeech";

/**
 * Repeat-before-save confirmation dialog that displays important names, dates,
 * times, and addresses clearly (and reads them aloud in Elderly/Simple mode).
 */
export default function ConfirmDetailsModal({
  open,
  title = "Confirm Details Before Saving",
  items = [],
  submitting = false,
  onConfirm,
  onCancel,
}) {
  const { preferred_language: lang, elderly_mode: elderlyMode, low_literacy_mode: lowLit, t } = useAccessibility();
  const { speak, stopSpeaking } = useSpeech();

  const summarySentence = items
    .filter((i) => i.value)
    .map((i) => `${i.label}: ${i.value}`)
    .join(". ");

  useEffect(() => {
    if (open && (elderlyMode || lowLit) && summarySentence) {
      speak(
        lang === "te"
          ? `దయచేసి సేవ్ చేసే ముందు నిర్ధారించండి. ${summarySentence}`
          : `Please confirm before saving. ${summarySentence}`,
        lang
      );
    }
    return () => {
      if (open) stopSpeaking();
    };
  }, [open, elderlyMode, lowLit, summarySentence, lang, speak, stopSpeaking]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="confirmation-card"
      style={{
        marginBottom: "1rem",
        borderWidth: "2px",
        borderColor: "var(--primary)",
        background: "var(--bg-card)",
        boxShadow: "var(--shadow-md)",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
        <strong style={{ fontSize: "1.05rem", color: "var(--primary)" }}>{title}</strong>
        <div style={{ display: "flex", gap: "0.4rem" }}>
          {summarySentence && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => speak(summarySentence, lang)}
              aria-label="Read details aloud"
            >
              <Volume2 size={14} />
              <span>{t("Read Aloud", "వినండి")}</span>
            </button>
          )}
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onCancel}
            aria-label="Close confirmation"
          >
            <X size={16} />
          </button>
        </div>
      </div>

      <p style={{ margin: "0 0 0.65rem", fontSize: "0.88rem", color: "var(--text-secondary)" }}>
        {t(
          "Please verify the names, dates, times, and addresses below before saving:",
          "దయచేసి సేవ్ చేయడానికి ముందు క్రింది వివరాలను సరిచూసుకోండి:"
        )}
      </p>

      <div className="item-list" style={{ marginBottom: "0.85rem" }}>
        {items.map((item, idx) => (
          <div key={`${item.label}-${idx}`} className="item-row" style={{ fontSize: "0.92rem" }}>
            <span style={{ color: "var(--text-secondary)", fontWeight: 600 }}>{item.label}</span>
            <span style={{ fontWeight: 600, textAlign: "right" }}>{item.value || "—"}</span>
          </div>
        ))}
      </div>

      <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
        <button
          type="button"
          className="btn btn-teal elderly-btn"
          onClick={onConfirm}
          disabled={submitting}
        >
          <CheckCircle2 size={17} />
          <span>{submitting ? t("Saving...", "సేవ్ అవుతోంది...") : t("Confirm & Save", "నిర్ధారించి సేవ్ చేయండి")}</span>
        </button>
        <button
          type="button"
          className="btn btn-secondary elderly-btn"
          onClick={onCancel}
          disabled={submitting}
        >
          <Edit3 size={16} />
          <span>{t("Back & Correct", "వెనక్కి & మార్చండి")}</span>
        </button>
      </div>
    </div>
  );
}
