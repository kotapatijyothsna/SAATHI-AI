import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    preferred_language: "en",
    timezone: "Asia/Kolkata",
    living_situation: "Living independently",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "1.5rem",
      }}
    >
      <div className="card" style={{ width: "100%", maxWidth: "460px", padding: "2rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", marginBottom: "1.5rem" }}>
          <div className="brand-mark">S</div>
          <div>
            <div className="brand-title">Create SAATHI AI Account</div>
            <div className="brand-sub">Your personalized AI life companion</div>
          </div>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-name">Full Name</label>
            <input
              id="reg-name"
              type="text"
              className="form-control"
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              placeholder="Asha Rao"
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="reg-email">Email</label>
            <input
              id="reg-email"
              type="email"
              className="form-control"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="asha@example.com"
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="reg-password">Password (min 8 characters)</label>
            <input
              id="reg-password"
              type="password"
              className="form-control"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Choose a strong password"
            />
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
                <option value="Senior living independently">Senior living independently</option>
              </select>
            </div>
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            <UserPlus size={16} />
            <span>{submitting ? "Creating account..." : "Create Account"}</span>
          </button>
        </form>

        <p style={{ marginTop: "1.25rem", marginBottom: 0, fontSize: "0.88rem", color: "var(--text-secondary)", textAlign: "center" }}>
          Already have an account?{" "}
          <Link to="/login" style={{ color: "var(--primary)", fontWeight: 600 }}>
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
