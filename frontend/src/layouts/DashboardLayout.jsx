import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Bell,
  Brain,
  CalendarClock,
  CheckSquare,
  HeartHandshake,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/chat", label: "AI Companion", icon: MessageSquare },
  { to: "/routines", label: "My Routine", icon: CheckSquare },
  { to: "/reminders", label: "Reminders", icon: CalendarClock },
  { to: "/safety", label: "Safety", icon: ShieldCheck },
  { to: "/contacts", label: "Trusted Contacts", icon: Users },
  { to: "/household", label: "Household", icon: Home },
  { to: "/social", label: "Social Connections", icon: HeartHandshake },
  { to: "/memory", label: "Memory", icon: Brain },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [browserPerm, setBrowserPerm] = useState(() =>
    typeof window !== "undefined" && "Notification" in window ? window.Notification.permission : "unsupported"
  );
  const seenIdsRef = useRef(null);

  const fetchNotifications = useCallback(async () => {
    try {
      const { data } = await api.get("/notifications");
      if (seenIdsRef.current === null) {
        seenIdsRef.current = new Set(data.map((item) => item.id));
      } else {
        const newlyAdded = data.filter((item) => !item.is_read && !seenIdsRef.current.has(item.id));
        newlyAdded.forEach((item) => seenIdsRef.current.add(item.id));
        if (
          newlyAdded.length > 0 &&
          typeof window !== "undefined" &&
          "Notification" in window &&
          window.Notification.permission === "granted"
        ) {
          const latest = newlyAdded[0];
          new window.Notification(latest.is_test ? `[Simulated Test] ${latest.title}` : latest.title, {
            body: latest.message,
          });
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

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="brand-row">
          <div className="brand-mark">S</div>
          <div style={{ flex: 1 }}>
            <div className="brand-title">SAATHI AI</div>
            <div className="brand-sub">AI Life Companion</div>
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
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div style={{ padding: "0.25rem 0.5rem" }}>
            <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>{user?.full_name}</div>
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>{user?.email}</div>
          </div>
          <button type="button" className="btn btn-secondary" onClick={handleLogout}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <span className="badge badge-teal">Phase 2 · Voice & Safety Active</span>
          </div>

          <div style={{ position: "relative", display: "flex", alignItems: "center", gap: "0.75rem" }}>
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
              <span>Alerts</span>
              {unreadCount > 0 && <span className="badge badge-teal">{unreadCount}</span>}
            </button>

            {notifOpen && (
              <div
                className="card"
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
                  <h4 className="card-title" style={{ fontSize: "0.95rem" }}>Notifications</h4>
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
                    No notifications yet. Reminders and safety check-in updates will appear here.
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
          <Outlet />
        </main>
      </div>
    </div>
  );
}
