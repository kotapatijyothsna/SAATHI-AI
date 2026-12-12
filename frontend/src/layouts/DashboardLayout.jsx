import { useCallback, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  CalendarClock,
  CheckSquare,
  ClipboardList,
  Contrast,
  HeartHandshake,
  Home,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  MessageSquare,
  Mic,
  Pill,
  Route as RouteIcon,
  Settings,
  ShieldAlert,
  Type,
  Users,
  Volume2,
  X,
} from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { useAuth } from "../context/AuthContext";
import { initSoundUnlockListeners, playAlertSound, setSoundPrefs, unlockAudio } from "../services/soundService";
import api from "../services/api";

const FULL_NAV_ITEMS = [
  { to: "/dashboard", labelEn: "Dashboard", labelTe: "హోమ్", icon: LayoutDashboard, essential: true },
  { to: "/chat", labelEn: "AI Companion", labelTe: "AI సహాయకుడు", icon: MessageSquare, essential: true },
  { to: "/voice", labelEn: "Voice Assistant", labelTe: "వాయిస్ సహాయం", icon: Mic, essential: true },
  { to: "/medications", labelEn: "My Medicines", labelTe: "మందుల నోట్స్", icon: Pill, essential: true },
  { to: "/journeys", labelEn: "Care Journeys", labelTe: "కేర్ ప్రయాణాలు", icon: RouteIcon, essential: true },
  { to: "/tasks", labelEn: "Care Tasks & Visits", labelTe: "కేర్ పనులు & ఆసుపత్రి", icon: ClipboardList, essential: true },
  { to: "/safety", labelEn: "SOS Emergency", labelTe: "SOS అత్యవసరం", icon: ShieldAlert, essential: true },
  { to: "/contacts", labelEn: "Trusted Contacts", labelTe: "నమ్మకమైన వ్యక్తులు", icon: Users, essential: true },
  { to: "/family", labelEn: "Family Circle", labelTe: "కుటుంబ సర్కిల్", icon: HeartHandshake, essential: true },
  { to: "/social", labelEn: "Social Connection", labelTe: "సామాజిక సంబంధాలు", icon: HeartHandshake, essential: false },
  { to: "/reminders", labelEn: "Reminders", labelTe: "రిమైండర్లు", icon: CalendarClock, essential: false },
  { to: "/routines", labelEn: "My Routine", labelTe: "దినచర్య", icon: CheckSquare, essential: false },
  { to: "/household", labelEn: "Household", labelTe: "ఇంటి పనులు", icon: Home, essential: false },
  { to: "/notifications", labelEn: "Notifications", labelTe: "నోటిఫికేషన్లు", icon: Bell, essential: true },
  { to: "/settings", labelEn: "Settings", labelTe: "సెట్టింగ్స్", icon: Settings, essential: true },
];

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const {
    preferred_language: lang,
    font_scale: fontScale,
    high_contrast: highContrast,
    captions_enabled: captionsEnabled,
    elderly_mode: elderlyMode,
    low_literacy_mode: lowLiteracyMode,
    captionText,
    setCaptionText,
    updateAccessibility,
    t,
  } = useAccessibility();

  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [visualAlert, setVisualAlert] = useState(null);
  const [browserPerm, setBrowserPerm] = useState(() =>
    typeof window !== "undefined" && "Notification" in window ? window.Notification.permission : "unsupported"
  );
  const seenIdsRef = useRef(null);

  useEffect(() => {
    initSoundUnlockListeners();
    api
      .get("/notifications/preferences")
      .then(({ data }) => {
        setSoundPrefs({ sound_enabled: data.sound_enabled, sound_volume: data.sound_volume });
      })
      .catch(() => {});

    const onVisualAlert = (ev) => {
      setVisualAlert(ev.detail);
    };
    window.addEventListener("saathi-visual-alert", onVisualAlert);
    return () => window.removeEventListener("saathi-visual-alert", onVisualAlert);
  }, []);

  const fetchNotifications = useCallback(async () => {
    try {
      const { data } = await api.get("/notifications");
      if (seenIdsRef.current === null) {
        seenIdsRef.current = new Set(data.map((item) => item.id));
      } else {
        const newlyAdded = data.filter((item) => !item.is_read && !seenIdsRef.current.has(item.id));
        newlyAdded.forEach((item) => seenIdsRef.current.add(item.id));
        if (newlyAdded.length > 0) {
          const latest = newlyAdded[0];
          playAlertSound(`notif-${latest.id}`, latest.title);
          if (
            typeof window !== "undefined" &&
            "Notification" in window &&
            window.Notification.permission === "granted"
          ) {
            new window.Notification(latest.is_test ? `[Simulated Test] ${latest.title}` : latest.title, {
              body: latest.message,
            });
          }
        }
      }
      setNotifications(data);
    } catch {
      // ignore silent poll failures
    }
  }, []);

  const requestBrowserNotifPermission = async () => {
    if (typeof window === "undefined" || !("Notification" in window)) return;
    const perm = await window.Notification.requestPermission();
    setBrowserPerm(perm);
  };

  useEffect(() => {
    fetchNotifications();
    const timer = setInterval(fetchNotifications, 15000);
    const onRefresh = () => fetchNotifications();
    window.addEventListener("saathi-notifications-updated", onRefresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener("saathi-notifications-updated", onRefresh);
    };
  }, [fetchNotifications]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const markAsRead = async (id) => {
    try {
      await api.patch(`/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((item) => (item.id === id ? { ...item, is_read: true } : item))
      );
    } catch {
      // ignore
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const cycleFontScale = () => {
    const next = fontScale === "normal" ? "large" : fontScale === "large" ? "xlarge" : "normal";
    updateAccessibility({ font_scale: next });
  };

  const simplifiedNav = elderlyMode || lowLiteracyMode;
  const visibleNav = simplifiedNav ? FULL_NAV_ITEMS.filter((i) => i.essential) : FULL_NAV_ITEMS;

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${sidebarOpen ? "open" : ""}`}
        onClick={() => setSidebarOpen(false)}
        aria-hidden="true"
      />
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`} aria-label="Main Navigation">
        <div className="brand-row">
          <div className="brand-mark">S</div>
          <div style={{ flex: 1 }}>
            <div className="brand-title">SAATHI AI</div>
            <div className="brand-sub">{t("AI Life Companion", "AI జీవిత సహాయకుడు")}</div>
          </div>
          <button
            type="button"
            className="btn btn-ghost btn-sm mobile-menu-btn"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="nav-list" style={{ overflowY: "auto" }}>
          {visibleNav.map(({ to, labelEn, labelTe, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              style={simplifiedNav ? { padding: "0.9rem 1rem", fontSize: "1.02rem" } : undefined}
            >
              <Icon size={simplifiedNav ? 22 : 18} />
              <span>{t(labelEn, labelTe)}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="user-avatar" aria-hidden="true">
              {(user?.full_name || "S").trim().charAt(0).toUpperCase()}
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: "0.9rem", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {user?.full_name}
              </div>
              <div style={{ fontSize: "0.76rem", color: "var(--text-muted)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {user?.email}
              </div>
            </div>
          </div>
          <button type="button" className="btn btn-secondary" onClick={handleLogout}>
            <LogOut size={16} />
            <span>{t("Sign out", "లాగ్ అవుట్")}</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar" style={{ flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>

            <button
              type="button"
              className={`btn btn-sm ${elderlyMode ? "btn-primary" : "btn-secondary"}`}
              onClick={() => updateAccessibility({ elderly_mode: !elderlyMode })}
              aria-pressed={elderlyMode}
              aria-label="Toggle Easy Mode"
            >
              <span>{t(elderlyMode ? "Easy Mode: On" : "Easy Mode", elderlyMode ? "సులభ మోడ్: ఆన్" : "సులభ మోడ్")}</span>
            </button>

            <button
              type="button"
              className={`btn btn-sm ${lowLiteracyMode ? "btn-teal" : "btn-secondary"}`}
              onClick={() => updateAccessibility({ low_literacy_mode: !lowLiteracyMode })}
              aria-pressed={lowLiteracyMode}
              aria-label="Toggle Simple Guided Mode"
            >
              <span>{t(lowLiteracyMode ? "Simple Guide: On" : "Simple Guide", lowLiteracyMode ? "సులభ గైడ్: ఆన్" : "సులభ గైడ్")}</span>
            </button>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => updateAccessibility({ preferred_language: lang === "en" ? "te" : "en" })}
              aria-label="Switch language between English and Telugu"
            >
              <span>{lang === "en" ? "EN / తెలుగు" : "తెలుగు / EN"}</span>
            </button>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={cycleFontScale}
              aria-label={`Text size ${fontScale}`}
              title="Cycle text size"
            >
              <Type size={14} />
              <span>{fontScale === "normal" ? "A" : fontScale === "large" ? "A+" : "A++"}</span>
            </button>

            <button
              type="button"
              className={`btn btn-sm ${highContrast ? "btn-primary" : "btn-secondary"}`}
              onClick={() => updateAccessibility({ high_contrast: !highContrast })}
              aria-pressed={highContrast}
              aria-label="Toggle High Contrast Mode"
              title="High Contrast Mode"
            >
              <Contrast size={14} />
            </button>
          </div>

          <div style={{ position: "relative", display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Link to="/contacts" className="btn btn-secondary btn-sm" aria-label="Trusted Contacts Email Assistance">
              <Mail size={15} />
              <span>{t("Trusted Contacts", "నమ్మకమైన వ్యక్తులు")}</span>
            </Link>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setNotifOpen((o) => !o);
                fetchNotifications();
              }}
              aria-label="Notifications"
            >
              <Bell size={16} />
              <span>{t("Alerts", "అలర్ట్‌లు")}</span>
              {unreadCount > 0 && <span className="badge badge-teal">{unreadCount}</span>}
            </button>

            {notifOpen && (
              <div
                className="card"
                role="region"
                aria-label="Notifications panel"
                style={{
                  position: "absolute",
                  right: 0,
                  top: "120%",
                  width: "340px",
                  maxHeight: "380px",
                  overflowY: "auto",
                  zIndex: 40,
                  boxShadow: "var(--shadow-md)",
                }}
              >
                <div className="card-header" style={{ marginBottom: "0.65rem" }}>
                  <h4 className="card-title" style={{ fontSize: "0.95rem" }}>
                    {t("Notifications", "నోటిఫికేషన్లు")}
                  </h4>
                  <div style={{ display: "flex", gap: "0.35rem", alignItems: "center" }}>
                    {browserPerm === "default" && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        style={{ fontSize: "0.74rem", padding: "0.2rem 0.45rem" }}
                        onClick={requestBrowserNotifPermission}
                      >
                        Enable Browser Alerts
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => setNotifOpen(false)}
                    >
                      Close
                    </button>
                  </div>
                </div>
                {notifications.length === 0 ? (
                  <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--text-muted)" }}>
                    {t("No notifications yet.", "ఇంకా నోటిఫికేషన్లు లేవు.")}
                  </p>
                ) : (
                  <div className="item-list">
                    {notifications.map((n) => (
                      <div
                        key={n.id}
                        className={`item-row ${n.is_read ? "completed" : ""}`}
                        style={{ flexDirection: "column", alignItems: "flex-start", gap: "0.35rem" }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%", gap: "0.5rem" }}>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
                            {n.is_test && <span className="badge badge-warning">Simulated Test</span>}
                            <span style={{ fontSize: "0.74rem", color: "var(--text-muted)" }}>
                              {new Date(n.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                            </span>
                          </div>
                          {!n.is_read && (
                            <button
                              type="button"
                              className="btn btn-ghost btn-sm"
                              style={{ padding: "0.1rem 0.4rem", fontSize: "0.75rem", flexShrink: 0 }}
                              onClick={() => markAsRead(n.id)}
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                        <strong style={{ fontSize: "0.88rem", color: "var(--text-main)" }}>
                          {n.title}
                        </strong>
                        <span style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                          {n.message}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <main className="page-content">
          {visualAlert && (
            <div className="alert alert-warning" role="alert" style={{ justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <strong>{visualAlert.label}:</strong> {visualAlert.reason}
              </div>
              <div style={{ display: "flex", gap: "0.4rem" }}>
                <button
                  type="button"
                  className="btn btn-teal btn-sm"
                  onClick={async () => {
                    await unlockAudio();
                    setVisualAlert(null);
                  }}
                >
                  <Volume2 size={14} />
                  <span>Enable Sound</span>
                </button>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setVisualAlert(null)}>
                  Dismiss
                </button>
              </div>
            </div>
          )}
          <div key={location.pathname} className="page-transition">
            <Outlet />
          </div>
        </main>
      </div>

      {/* Live Speech Captions Bar */}
      {captionsEnabled && captionText && (
        <div className="caption-bar" role="status" aria-live="polite" aria-label="Live spoken captions">
          <div>
            <strong style={{ fontSize: "0.78rem", color: "var(--amber)", display: "block" }}>
              {t("Captions", "క్యాప్షన్లు")}
            </strong>
            <span style={{ fontSize: "0.95rem" }}>{captionText}</span>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setCaptionText("")}
          >
            {t("Hide", "దాచు")}
          </button>
        </div>
      )}
    </div>
  );
}
