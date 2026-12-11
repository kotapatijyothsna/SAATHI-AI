import { Link, Navigate } from "react-router-dom";
import { ArrowRight, CalendarClock, CheckSquare, Home, MessageSquare, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <div style={{ minHeight: "100vh", background: "var(--bg-page)" }}>
      <header
        style={{
          background: "#ffffff",
          borderBottom: "1px solid var(--border)",
          padding: "1rem 2rem",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
          <div className="brand-mark">S</div>
          <div>
            <div className="brand-title">SAATHI AI</div>
            <div className="brand-sub">Complete AI Life Companion</div>
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <Link to="/login" className="btn btn-secondary">
            Log in
          </Link>
          <Link to="/register" className="btn btn-primary">
            Get Started
          </Link>
        </div>
      </header>

      <main style={{ maxWidth: "1080px", margin: "0 auto", padding: "3.5rem 1.5rem" }}>
        <div style={{ maxWidth: "680px", marginBottom: "3rem" }}>
          <span className="badge badge-primary" style={{ marginBottom: "1rem" }}>
            Multi-Agent AI Life Companion
          </span>
          <h1
            style={{
              fontSize: "2.5rem",
              lineHeight: 1.18,
              margin: "0 0 1rem",
              letterSpacing: "-0.02em",
            }}
          >
            Because everyone deserves a safer, smarter, and more independent life.
          </h1>
          <p style={{ fontSize: "1.08rem", color: "var(--text-secondary)", margin: "0 0 1.75rem" }}>
            SAATHI AI unifies your daily routines, smart reminders, household tasks, and AI assistance
            into one calm, reliable companion built for people living independently.
          </p>
          <div style={{ display: "flex", gap: "0.85rem", flexWrap: "wrap" }}>
            <Link to="/register" className="btn btn-primary">
              <span>Create Free Account</span>
              <ArrowRight size={17} />
            </Link>
            <Link to="/login" className="btn btn-secondary">
              Sign in to Dashboard
            </Link>
          </div>
        </div>

        <div className="grid-2">
          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", marginBottom: "0.5rem" }}>
              <MessageSquare size={20} color="var(--primary)" />
              <h3 className="card-title">Gemini Multi-Agent Companion</h3>
            </div>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
              Chat naturally to add groceries, schedule reminders, or organize your day. Requests route
              through specialized Routine, Health Reminder, and Household agents.
            </p>
          </div>

          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", marginBottom: "0.5rem" }}>
              <CheckSquare size={20} color="var(--teal)" />
              <h3 className="card-title">Morning & Evening Routines</h3>
            </div>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
              Build structured morning, evening, and daily habits with real-time completion progress
              saved directly in your personal account.
            </p>
          </div>

          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", marginBottom: "0.5rem" }}>
              <CalendarClock size={20} color="var(--primary)" />
              <h3 className="card-title">Smart & Health Reminders</h3>
            </div>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
              Track appointments, hydration, and user-defined medication schedules backed by persistent
              APScheduler alerts—with strict non-diagnostic safety guardrails.
            </p>
          </div>

          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", marginBottom: "0.5rem" }}>
              <Home size={20} color="var(--teal)" />
              <h3 className="card-title">Household & Shopping Manager</h3>
            </div>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
              Keep your grocery list, cleaning chores, and monthly bills organized in one accessible place.
            </p>
          </div>
        </div>

        <div className="alert alert-info" style={{ marginTop: "2rem" }}>
          <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div>
            <strong>Privacy-First Architecture:</strong> User accounts are isolated with Argon2 password
            hashing and JWT authentication, featuring high-speed AI Chat, Voice Assistant, Medication Notes,
            SOS Emergency & Nearby Facilities, and 1-Day-Before Meeting Reminders.
          </div>
        </div>
      </main>
    </div>
  );
}
