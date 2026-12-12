import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, User, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import AuthVisual from "../components/landing/AuthVisual";
import { useParallax } from "../components/landing/motion";
import "../styles/landing.css";

const STRENGTH_COLORS = ["#fb7185", "#fbbf24", "#a3e635", "#34d399"];

function passwordScore(pw) {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw) || pw.length >= 14) score += 1;
  return score;
}

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const shellRef = useParallax();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    preferred_language: "en",
    timezone: "Asia/Kolkata",
    living_situation: "Living independently",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const score = passwordScore(form.password);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    setSubmitting(true);
    try {
      await register(form);
      navigate("/dashboard");
    } catch (err) {
      setError(err.response?.data?.detail || "Registration failed. Please check your details.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-shell" ref={shellRef}>
      <AuthVisual
        title="Meet your new saathi."
        subtitle="One companion for routines, medicines, family and safety — in English or Telugu."
      />

      <div className="auth-form-side">
        <div className="auth-card" style={{ maxWidth: "480px" }}>
          <Link to="/" className="btn btn-ghost btn-sm" style={{ marginLeft: "-0.6rem" }}>
            <ArrowLeft size={15} />
            <span>Back to home</span>
          </Link>

          <h1>Create your account</h1>
          <p className="subtitle">Free forever for personal use. Takes under a minute.</p>

          {error && <div className="alert alert-error">{error}</div>}

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="reg-name">Full Name</label>
              <div className="input-icon">
                <User size={17} />
                <input
                  id="reg-name"
                  type="text"
                  className="form-control"
                  required
                  autoComplete="name"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  placeholder="Asha Rao"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="reg-email">Email</label>
              <div className="input-icon">
                <Mail size={17} />
                <input
                  id="reg-email"
                  type="email"
                  className="form-control"
                  required
                  autoComplete="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="asha@example.com"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="reg-password">Password (min 8 characters)</label>
              <div className="input-icon">
                <Lock size={17} />
                <input
                  id="reg-password"
                  type={showPassword ? "text" : "password"}
                  className="form-control"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  placeholder="Choose a strong password"
                  style={{ paddingRight: "2.6rem" }}
                />
                <button
                  type="button"
                  className="pw-toggle"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
              {form.password && (
                <div className="pw-strength" aria-hidden="true">
                  {[0, 1, 2, 3].map((i) => (
                    <i key={i} style={i < score ? { background: STRENGTH_COLORS[score - 1] } : undefined} />
                  ))}
                </div>
              )}
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="reg-lang">Language</label>
                <select
                  id="reg-lang"
                  className="form-control"
                  value={form.preferred_language}
                  onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                >
                  <option value="en">English</option>
                  <option value="te">Telugu (Phase 2 Voice)</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="reg-living">Profile</label>
                <select
                  id="reg-living"
                  className="form-control"
                  value={form.living_situation}
                  onChange={(e) => setForm({ ...form, living_situation: e.target.value })}
                >
                  <option value="Living independently">Living independently</option>
                  <option value="Student away from home">Student away from home</option>
                  <option value="Working professional">Working professional</option>
                  <option value="Senior living independently">Living on my own</option>
                </select>
              </div>
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: "100%", padding: "0.8rem", marginTop: "0.2rem" }}
              disabled={submitting}
            >
              {submitting ? <span className="spinner" /> : <UserPlus size={17} />}
              <span>{submitting ? "Creating account..." : "Create Account"}</span>
            </button>
          </form>

          <p style={{ marginTop: "1.4rem", marginBottom: 0, fontSize: "0.9rem", color: "var(--text-secondary)", textAlign: "center" }}>
            Already have an account?{" "}
            <Link to="/login" style={{ color: "var(--amber)", fontWeight: 700 }}>
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
