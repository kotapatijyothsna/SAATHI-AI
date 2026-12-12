import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  BellRing,
  CalendarClock,
  CheckCircle2,
  CheckSquare,
  Globe2,
  HeartHandshake,
  Home,
  Languages,
  Lock,
  MapPin,
  MessageSquare,
  Mic,
  Pill,
  Route as RouteIcon,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserPlus,
  Users,
  Zap,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import SaathiMascot from "../components/landing/SaathiMascot";
import { CountUp, StarField, TiltCard, useParallax, useReveal } from "../components/landing/motion";
import "../styles/landing.css";

const MARQUEE = [
  { icon: MessageSquare, label: "AI Companion Chat" },
  { icon: Mic, label: "Bilingual Voice Assistant" },
  { icon: Pill, label: "Medicine Notes" },
  { icon: ShieldAlert, label: "One-tap SOS" },
  { icon: MapPin, label: "Nearby Hospitals & Police" },
  { icon: RouteIcon, label: "Care Journeys" },
  { icon: HeartHandshake, label: "Family Circle" },
  { icon: CalendarClock, label: "Smart Reminders" },
  { icon: CheckSquare, label: "Daily Routines" },
  { icon: Home, label: "Household & Bills" },
  { icon: Bell, label: "Live Notifications" },
  { icon: Languages, label: "English & తెలుగు" },
];

const AGENTS = [
  { icon: Sparkles, label: "Main Agent", a: "0deg" },
  { icon: CheckSquare, label: "Routine", a: "51deg" },
  { icon: Pill, label: "Health", a: "103deg" },
  { icon: ShieldAlert, label: "Safety", a: "154deg" },
  { icon: Home, label: "Household", a: "206deg" },
  { icon: HeartHandshake, label: "Social", a: "257deg" },
  { icon: Mic, label: "Voice", a: "309deg" },
];

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  const sceneRef = useParallax();
  const pageRef = useReveal();
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <div className="landing" ref={pageRef}>
      <div className="aurora" aria-hidden="true">
        <div className="blob b1" />
        <div className="blob b2" />
        <div className="blob b3" />
      </div>
      <StarField />

      {/* ---------------- Nav ---------------- */}
      <header className={`l-nav ${scrolled ? "scrolled" : ""}`}>
        <div className="landing-container l-nav-inner">
          <Link to="/" className="l-brand" aria-label="SAATHI AI home">
            <div className="brand-mark">S</div>
            <div>
              <div className="brand-title">SAATHI AI</div>
              <div className="brand-sub">Complete AI Life Companion</div>
            </div>
          </Link>
          <nav className="l-links" aria-label="Sections">
            <a href="#features">Features</a>
            <a href="#agents">Agents</a>
            <a href="#how">How it works</a>
            <a href="#safety">Safety</a>
          </nav>
          <div className="l-actions">
            <Link to="/login" className="btn btn-secondary">
              Log in
            </Link>
            <Link to="/register" className="btn btn-primary">
              Get Started <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </header>

      {/* ---------------- Hero ---------------- */}
      <section className="hero" ref={sceneRef}>
        <div className="grid-floor" aria-hidden="true" />
        <div className="landing-container hero-grid">
          <div className="hero-anim">
            <span className="eyebrow">
              <span className="dot">NEW</span> 8 specialist AI agents · English & తెలుగు
            </span>
            <h1>
              Your smart <span className="text-gradient">saathi</span> for a safer, independent life.
            </h1>
            <p className="hero-lead">
              SAATHI AI brings routines, medicines, reminders, household tasks, family and one-tap SOS
              into one calm companion you can simply talk to — by text or voice.
            </p>
            <div className="hero-ctas">
              <Link to="/register" className="btn btn-primary btn-lg">
                <span>Start free</span>
                <ArrowRight size={18} />
              </Link>
              <a href="#features" className="btn btn-secondary btn-lg">
                <Sparkles size={17} />
                <span>Explore features</span>
              </a>
            </div>
            <div className="trust-row">
              <span>
                <Lock size={15} /> Argon2 + JWT secured
              </span>
              <span>
                <Globe2 size={15} /> Bilingual voice
              </span>
              <span>
                <ShieldCheck size={15} /> Consent-first safety
              </span>
            </div>
          </div>

          {/* 3D scene */}
          <div className="scene" aria-hidden="true">
            <div className="scene-inner">
              <div className="scene-halo" />
              <div className="ring r1">
                <div className="ring-spin" />
              </div>
              <div className="ring r2">
                <div className="ring-spin" />
              </div>
              <div className="scene-mascot">
                <SaathiMascot size={250} />
              </div>

              <div className="float-card fc-1">
                <div className="fc-inner">
                  <div className="fc-icon ic-amber">
                    <Pill size={18} />
                  </div>
                  <div>
                    <strong>Evening medicine</strong>
                    <small>8:00 PM · marked done ✓</small>
                  </div>
                </div>
              </div>

              <div className="float-card fc-2">
                <div className="fc-inner">
                  <div className="fc-icon ic-blue">
                    <MessageSquare size={18} />
                  </div>
                  <div>
                    <strong>
                      Saathi is replying
                      <span className="typing">
                        <i />
                        <i />
                        <i />
                      </span>
                    </strong>
                    <small>“Added milk to your list”</small>
                  </div>
                </div>
              </div>

              <div className="float-card fc-3">
                <div className="fc-inner">
                  <div className="fc-icon ic-rose">
                    <ShieldAlert size={18} />
                  </div>
                  <div>
                    <strong>SOS ready</strong>
                    <small>3 trusted contacts</small>
                  </div>
                </div>
              </div>

              <div className="float-card fc-4">
                <div className="fc-inner">
                  <div className="fc-icon ic-teal">
                    <CheckSquare size={18} />
                  </div>
                  <div>
                    <strong>Morning routine</strong>
                    <small>4 of 5 done · 80%</small>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- Marquee ---------------- */}
      <div className="marquee" aria-label="Capabilities">
        <div className="marquee-track">
          {[...MARQUEE, ...MARQUEE].map(({ icon: Icon, label }, i) => (
            <span className="marquee-item" key={`${label}-${i}`} aria-hidden={i >= MARQUEE.length}>
              <Icon size={18} /> {label}
            </span>
          ))}
        </div>
      </div>

      {/* ---------------- Stats ---------------- */}
      <section className="l-section" style={{ paddingBottom: "2rem" }}>
        <div className="landing-container stats">
          {[
            { end: 8, suffix: "", label: "Specialist AI agents" },
            { end: 15, suffix: "+", label: "Life-care modules" },
            { end: 2, suffix: "", label: "Languages, text & voice" },
            { end: 24, suffix: "/7", label: "Reminders & check-ins" },
          ].map((s, i) => (
            <div className="stat reveal" style={{ "--d": `${i * 0.08}s` }} key={s.label}>
              <div className="stat-num">
                <CountUp end={s.end} suffix={s.suffix} />
              </div>
              <div className="stat-label">{s.label}</div>
            </div>
          ))}
        </div>
      </section>

      {/* ---------------- Features ---------------- */}
      <section className="l-section" id="features">
        <div className="landing-container">
          <div className="section-head reveal">
            <span className="section-kicker">Everything in one place</span>
            <h2>
              One companion. <span className="text-gradient">Every part of your day.</span>
            </h2>
            <p>Talk naturally — SAATHI understands, routes to the right agent and saves real results to your account.</p>
          </div>

          <div className="bento">
            <TiltCard className="feature hero-feature reveal" max={6}>
              <div className="feature-icon ic-blue">
                <MessageSquare size={24} />
              </div>
              <h3>Gemini-powered multi-agent companion</h3>
              <p>
                Ask in English or Telugu. SAATHI streams a reply instantly and hands real tasks to the Routine,
                Health, Household, Safety and Social agents.
              </p>
              <div className="mini-chat">
                <div className="mini-bubble u">Remind me to take BP tablets at 9 pm and add milk to groceries</div>
                <div className="mini-bubble a">
                  Done! I set a daily 9:00 PM medicine reminder and added milk to your shopping list.
                  <div className="mini-tags">
                    <span className="badge badge-primary">HealthReminderAgent</span>
                    <span className="badge badge-teal">HouseholdAgent</span>
                  </div>
                </div>
              </div>
            </TiltCard>

            <TiltCard className="feature reveal" style={{ "--d": "0.08s" }}>
              <div className="feature-icon ic-amber">
                <Mic size={24} />
              </div>
              <h3>Voice assistant</h3>
              <p>Hands-free help with on-device Whisper speech recognition and spoken replies.</p>
            </TiltCard>

            <TiltCard className="feature reveal" style={{ "--d": "0.14s" }}>
              <div className="feature-icon ic-rose">
                <ShieldAlert size={24} />
              </div>
              <h3>One-tap SOS</h3>
              <p>GPS location, email & WhatsApp alerts to trusted contacts, plus nearby hospitals.</p>
            </TiltCard>

            <TiltCard className="feature wide reveal">
              <div className="feature-icon ic-teal">
                <Pill size={24} />
              </div>
              <h3>Medicines & health reminders</h3>
              <p>
                Your own schedule, tablet counts and history — with clear non-diagnostic safety guardrails.
                Hydration and appointment reminders included.
              </p>
            </TiltCard>

            <TiltCard className="feature wide reveal" style={{ "--d": "0.08s" }}>
              <div className="feature-icon ic-violet">
                <RouteIcon size={24} />
              </div>
              <h3>Care journeys & family circle</h3>
              <p>
                Arrange hospital visits and refills step by step, and keep family in the loop with shared tasks
                and updates.
              </p>
            </TiltCard>

            <TiltCard className="feature reveal">
              <div className="feature-icon ic-blue">
                <CheckSquare size={24} />
              </div>
              <h3>Daily routines</h3>
              <p>Morning and evening habits with live progress tracking.</p>
            </TiltCard>

            <TiltCard className="feature reveal" style={{ "--d": "0.08s" }}>
              <div className="feature-icon ic-amber">
                <Home size={24} />
              </div>
              <h3>Household manager</h3>
              <p>Groceries, chores, cleaning schedules and monthly bills.</p>
            </TiltCard>

            <TiltCard className="feature reveal" style={{ "--d": "0.14s" }}>
              <div className="feature-icon ic-teal">
                <Users size={24} />
              </div>
              <h3>Easy & accessible</h3>
              <p>Easy Mode, guided helper, large text, captions and high contrast.</p>
            </TiltCard>
          </div>
        </div>
      </section>

      {/* ---------------- Agents ---------------- */}
      <section className="l-section" id="agents">
        <div className="landing-container orbit-wrap">
          <div className="reveal">
            <div className="orbit">
              <div className="orbit-track">
                {AGENTS.map(({ icon: Icon, label, a }) => (
                  <div className="orbit-node" style={{ "--a": a }} key={label}>
                    <div className="node-body">
                      <div className="node-icon">
                        <Icon size={22} />
                      </div>
                      <span className="node-label">{label}</span>
                    </div>
                  </div>
                ))}
              </div>
              <div className="orbit-track inner" />
              <div className="orbit-core">
                Agent
                <br />
                Orchestrator
              </div>
            </div>
          </div>

          <div>
            <div className="section-head reveal" style={{ textAlign: "left", margin: "0 0 2rem" }}>
              <span className="section-kicker">Multi-agent architecture</span>
              <h2>
                A team of specialists, <span className="text-gradient">working as one.</span>
              </h2>
              <p>The orchestrator routes each request only to the agents it needs — fast, focused and grounded in your data.</p>
            </div>
            <div className="agent-list">
              {[
                { icon: Zap, t: "Fast direct streaming", d: "General questions are answered instantly with live token streaming." },
                { icon: Sparkles, t: "Selective specialist routing", d: "Actions go to Routine, Health, Household, Safety or Social agents." },
                { icon: ShieldCheck, t: "Honest, grounded replies", d: "Responses are built strictly from what was actually saved." },
              ].map(({ icon: Icon, t, d }, i) => (
                <div className="agent-item reveal" style={{ "--d": `${i * 0.1}s` }} key={t}>
                  <div className="fc-icon ic-amber">
                    <Icon size={18} />
                  </div>
                  <div>
                    <strong>{t}</strong>
                    <span>{d}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- How it works ---------------- */}
      <section className="l-section" id="how">
        <div className="landing-container">
          <div className="section-head reveal">
            <span className="section-kicker">How it works</span>
            <h2>
              Up and running in <span className="text-gradient">under a minute.</span>
            </h2>
          </div>
          <div className="steps">
            {[
              { icon: UserPlus, t: "Create your account", d: "Pick your language and profile — student, professional or living on your own." },
              { icon: MessageSquare, t: "Just talk to SAATHI", d: "Type or speak what you need. SAATHI plans it and asks before saving." },
              { icon: BellRing, t: "Stay on track, stay safe", d: "Get timely reminders, routine nudges, and SOS whenever you need help." },
            ].map(({ icon: Icon, t, d }, i) => (
              <div className="step reveal" style={{ "--d": `${i * 0.12}s` }} key={t}>
                <div className="step-num">
                  <Icon size={34} />
                </div>
                <h3>{t}</h3>
                <p>{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- Safety ---------------- */}
      <section className="l-section" id="safety">
        <div className="landing-container">
          <div className="safety-panel reveal">
            <div>
              <span className="section-kicker">Safety & privacy first</span>
              <h2 style={{ fontSize: "clamp(1.8rem, 3.2vw, 2.5rem)", margin: "0 0 0.8rem", lineHeight: 1.15 }}>
                Help is always <span className="text-gradient">one tap away.</span>
              </h2>
              <p style={{ color: "var(--text-secondary)", margin: 0 }}>
                Consent-based check-ins, confirmation before any alert goes out, and private, isolated accounts.
              </p>
              <ul className="check-list">
                <li>
                  <CheckCircle2 size={18} /> SOS with live GPS link to trusted contacts by email & WhatsApp
                </li>
                <li>
                  <CheckCircle2 size={18} /> Nearby hospitals, police & fire stations instantly
                </li>
                <li>
                  <CheckCircle2 size={18} /> Per-contact delivery status & duplicate protection
                </li>
                <li>
                  <CheckCircle2 size={18} /> Argon2 password hashing & JWT-secured sessions
                </li>
              </ul>
            </div>
            <div className="sos-demo" aria-hidden="true">
              <div className="sos-orb">
                <span className="ring3" />
                SOS
              </div>
              <div className="sos-chip c1">
                <MapPin size={15} color="var(--amber)" /> Location shared
              </div>
              <div className="sos-chip c2">
                <CheckCircle2 size={15} color="var(--success)" /> Email delivered · 3/3
              </div>
              <div className="sos-chip c3">
                <ShieldCheck size={15} color="var(--teal)" /> Nearest hospital · 1.2 km
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- Final CTA ---------------- */}
      <section className="l-section" style={{ paddingTop: "2rem" }}>
        <div className="landing-container">
          <div className="final-cta reveal">
            <StarField />
            <div style={{ position: "relative", display: "grid", placeItems: "center" }}>
              <SaathiMascot size={150} />
              <h2>SAATHI AI</h2>
              <p>Har din ka smart saathi — your companion for every day.</p>
              <Link to="/register" className="btn btn-primary btn-lg">
                <span>Start free with SAATHI AI</span>
                <ArrowRight size={18} />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="l-footer">
        <div className="landing-container l-footer-inner">
          <div className="l-brand">
            <div className="brand-mark" style={{ width: 32, height: 32, fontSize: "0.9rem" }}>
              S
            </div>
            <span>© {new Date().getFullYear()} SAATHI AI · Because everyone deserves a safer, smarter life.</span>
          </div>
          <div style={{ display: "flex", gap: "1.2rem" }}>
            <Link to="/login">Log in</Link>
            <Link to="/register">Create account</Link>
            <a href="#safety">Privacy & safety</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
