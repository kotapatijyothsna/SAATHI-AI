import { useCallback, useEffect, useState } from "react";
import { Brain, Edit2, Lock, Plus, Trash2 } from "lucide-react";
import api from "../services/api";

export default function MemoryPage() {
  const [consent, setConsent] = useState(false);
  const [memories, setMemories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ category: "preference", key: "", value: "" });

  const loadMemories = useCallback(async () => {
    try {
      const { data } = await api.get("/memory");
      setConsent(Boolean(data.memory_consent));
      setMemories(data.memories || []);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load personal memory.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMemories();
  }, [loadMemories]);

  const toggleConsent = async () => {
    setError("");
    try {
      const { data } = await api.patch("/memory/consent", { memory_consent: !consent });
      setConsent(Boolean(data.memory_consent));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update memory consent.");
    }
  };

  const resetForm = () => {
    setEditingId(null);
    setForm({ category: "preference", key: "", value: "" });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      if (editingId) {
        await api.put(`/memory/${editingId}`, form);
      } else {
        await api.post("/memory", { ...form, user_approved: true });
      }
      resetForm();
      loadMemories();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save memory.");
    }
  };

  const startEdit = (m) => {
    setEditingId(m.id);
    setForm({ category: m.category, key: m.key, value: m.value });
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/memory/${id}`);
      if (editingId === id) resetForm();
      loadMemories();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete memory.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Consent-Based Personal Memory</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Control what preferences SAATHI AI remembers to personalize your routines and replies.
        </p>
      </div>

      <div className="card" style={{ marginBottom: "1.25rem", display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
          <Lock size={20} color={consent ? "var(--teal)" : "var(--text-muted)"} />
          <div>
            <strong>Personal Memory Consent: {consent ? "Enabled" : "Disabled"}</strong>
            <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
              When disabled, SAATHI AI will not save or read personal preferences into AI prompts.
            </div>
          </div>
        </div>
        <button
          type="button"
          className={`btn ${consent ? "btn-secondary" : "btn-teal"}`}
          onClick={toggleConsent}
        >
          {consent ? "Turn Off Memory Consent" : "Enable Memory Consent"}
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingId ? "Edit Saved Preference" : "Save Approved Preference"}
          </h3>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="mem-cat">Category</label>
              <select
                id="mem-cat"
                className="form-control"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              >
                <option value="preference">General Preference</option>
                <option value="language">Preferred Language</option>
                <option value="routine">Routine Preference</option>
                <option value="household">Household Preference</option>
                <option value="social">Social Preference</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="mem-key">Preference Name</label>
              <input
                id="mem-key"
                type="text"
                className="form-control"
                required
                value={form.key}
                onChange={(e) => setForm({ ...form, key: e.target.value })}
                placeholder="e.g., morning_wake_time or preferred_tea"
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="mem-val">Value</label>
              <input
                id="mem-val"
                type="text"
                className="form-control"
                required
                value={form.value}
                onChange={(e) => setForm({ ...form, value: e.target.value })}
                placeholder="e.g., 6:30 AM, prefers gentle reminders"
              />
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary" disabled={!consent && !editingId}>
                <Plus size={16} />
                <span>{editingId ? "Update Memory" : "Save Memory"}</span>
              </button>
              {editingId && (
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
              )}
            </div>
            {!consent && !editingId && (
              <p style={{ fontSize: "0.82rem", color: "var(--warning)", marginBottom: 0, marginTop: "0.6rem" }}>
                Enable Personal Memory Consent above before adding new memories.
              </p>
            )}
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Brain size={18} color="var(--primary)" />
              <h3 className="card-title">Saved Memories ({memories.length})</h3>
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading memories...</p>
          ) : memories.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No memories stored. Everything you approve appears here and can be edited or deleted anytime.
            </p>
          ) : (
            <div className="item-list">
              {memories.map((m) => (
                <div key={m.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {m.key}{" "}
                      <span className="badge badge-neutral">{m.category}</span>
                    </div>
                    <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
                      {m.value}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => startEdit(m)}
                      aria-label={`Edit ${m.key}`}
                    >
                      <Edit2 size={15} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDelete(m.id)}
                      aria-label={`Delete ${m.key}`}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
