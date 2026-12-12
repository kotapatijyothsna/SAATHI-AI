import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Lock, LogIn, Mail } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import AuthVisual from "../components/landing/AuthVisual";
import { useParallax } from "../components/landing/motion";
import "../styles/landing.css";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const shellRef = useParallax();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to sign in. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-shell" ref={shellRef}>
      <AuthVisual
        title="Welcome back, saathi."
        subtitle="Your routines, reminders and loved ones — right where you left them."
      />

      <div className="auth-form-side">
        <div className="auth-card">
          <Link to="/" className="btn btn-ghost btn-sm" style={{ marginLeft: "-0.6rem" }}>
            <ArrowLeft size={15} />
            <span>Back to home</span>
          </Link>

          <h1>Sign in</h1>
          <p className="subtitle">Continue to your SAATHI AI companion.</p>

          {error && <div className="alert alert-error">{error}</div>}

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="login-email">Email</label>
              <div className="input-icon">
                <Mail size={17} />
                <input
                  id="login-email"
                  type="email"
                  className="form-control"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="login-password">Password</label>
              <div className="input-icon">
                <Lock size={17} />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  className="form-control"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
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
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: "100%", padding: "0.8rem", marginTop: "0.4rem" }}
              disabled={submitting}
            >
              {submitting ? <span className="spinner" /> : <LogIn size={17} />}
              <span>{submitting ? "Signing in..." : "Sign in"}</span>
            </button>
          </form>

          <p style={{ marginTop: "1.4rem", marginBottom: 0, fontSize: "0.9rem", color: "var(--text-secondary)", textAlign: "center" }}>
            New to SAATHI AI?{" "}
            <Link to="/register" style={{ color: "var(--amber)", fontWeight: 700 }}>
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
