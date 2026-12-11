import { useCallback, useEffect, useState } from "react";
import { Edit2, Plus, Shield, Trash2, Users } from "lucide-react";
import api from "../services/api";

export default function TrustedContactsPage() {
  const [contacts, setContacts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({
    name: "",
    relationship_label: "",
    phone: "",
    email: "",
    notify_consent: false,
    is_primary: false,
  });

  const loadContacts = useCallback(async () => {
    try {
      const { data } = await api.get("/safety/contacts");
      setContacts(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load trusted contacts.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadContacts();
  }, [loadContacts]);

  const resetForm = () => {
    setEditingId(null);
    setForm({
      name: "",
      relationship_label: "",
      phone: "",
      email: "",
      notify_consent: false,
      is_primary: false,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const payload = {
      name: form.name,
      relationship_label: form.relationship_label || null,
      phone: form.phone || null,
      email: form.email || null,
      notify_consent: form.notify_consent,
      is_primary: form.is_primary,
    };
    try {
      if (editingId) {
        await api.put(`/safety/contacts/${editingId}`, payload);
      } else {
        await api.post("/safety/contacts", payload);
      }
      resetForm();
      loadContacts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save trusted contact.");
    }
  };

  const startEdit = (c) => {
    setEditingId(c.id);
    setForm({
      name: c.name,
      relationship_label: c.relationship_label || "",
      phone: c.phone || "",
      email: c.email || "",
      notify_consent: c.notify_consent,
      is_primary: c.is_primary,
    });
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/safety/contacts/${id}`);
      if (editingId === id) resetForm();
      loadContacts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete trusted contact.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Trusted Contacts</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Manage family members or friends and explicitly control who has notification consent.
        </p>
      </div>

      <div className="alert alert-info">
        <Shield size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Consent Control:</strong> SAATHI AI never notifies a contact unless{" "}
          <strong>Notification Consent</strong> is explicitly enabled below.
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingId ? "Edit Trusted Contact" : "Add Trusted Contact"}
          </h3>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="tc-name">Full Name</label>
              <input
                id="tc-name"
                type="text"
                className="form-control"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g., Lakshmi Rao"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="tc-rel">Relationship</label>
                <input
                  id="tc-rel"
                  type="text"
                  className="form-control"
                  value={form.relationship_label}
                  onChange={(e) => setForm({ ...form, relationship_label: e.target.value })}
                  placeholder="Mother / Sister / Friend"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="tc-phone">Phone (optional)</label>
                <input
                  id="tc-phone"
                  type="text"
                  className="form-control"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  placeholder="+91 ..."
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="tc-email">Email (for optional Resend check-in alerts)</label>
              <input
                id="tc-email"
                type="email"
                className="form-control"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="contact@example.com"
              />
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="tc-consent"
                type="checkbox"
                checked={form.notify_consent}
                onChange={(e) => setForm({ ...form, notify_consent: e.target.checked })}
              />
              <label htmlFor="tc-consent" className="form-label" style={{ margin: 0 }}>
                Grant explicit notification consent for unconfirmed check-ins
              </label>
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="tc-primary"
                type="checkbox"
                checked={form.is_primary}
                onChange={(e) => setForm({ ...form, is_primary: e.target.checked })}
              />
              <label htmlFor="tc-primary" className="form-label" style={{ margin: 0 }}>
                Mark as primary contact
              </label>
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary">
                <Plus size={16} />
                <span>{editingId ? "Save Contact" : "Add Contact"}</span>
              </button>
              {editingId && (
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Users size={18} color="var(--primary)" />
              <h3 className="card-title">Your Contacts ({contacts.length})</h3>
            </div>
          </div>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading contacts...</p>
          ) : contacts.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No trusted contacts added yet.</p>
          ) : (
            <div className="item-list">
              {contacts.map((c) => (
                <div key={c.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {c.name}{" "}
                      {c.is_primary && <span className="badge badge-primary">Primary</span>}{" "}
                      <span className={`badge ${c.notify_consent ? "badge-teal" : "badge-neutral"}`}>
                        {c.notify_consent ? "Consent Granted" : "No Notify Consent"}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                      {c.relationship_label || "Contact"}
                      {c.phone ? ` · ${c.phone}` : ""}
                      {c.email ? ` · ${c.email}` : ""}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => startEdit(c)}
                      aria-label={`Edit ${c.name}`}
                    >
                      <Edit2 size={15} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDelete(c.id)}
                      aria-label={`Delete ${c.name}`}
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
