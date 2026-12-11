import { useCallback, useEffect, useState } from "react";
import { Plus, Shield, Users } from "lucide-react";
import EmergencyContactCard from "../components/EmergencyContactCard";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

export default function TrustedContactsPage() {
  const { t } = useAccessibility();
  const [contacts, setContacts] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({
    name: "",
    relationship_label: "",
    phone: "",
    email: "",
    preferred_channels: "email",
    notify_consent: false,
    is_primary: false,
  });

  const loadContacts = useCallback(async () => {
    try {
      const [cRes, delRes] = await Promise.all([
        api.get("/safety/contacts"),
        api.get("/safety/delivery-status"),
      ]);
      setContacts(cRes.data);
      setDeliveries(delRes.data);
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
      preferred_channels: "email",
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
      preferred_channels: form.preferred_channels,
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

  const handleToggleConsent = async (contact) => {
    if (
      contact.notify_consent &&
      !window.confirm(`Turn off alerts for ${contact.name}? They will NOT get SOS or check-in emails.`)
    ) {
      return;
    }
    try {
      await api.put(`/safety/contacts/${contact.id}`, {
        notify_consent: !contact.notify_consent,
      });
      loadContacts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update email consent.");
    }
  };

  const startEdit = (c) => {
    setEditingId(c.id);
    setForm({
      name: c.name,
      relationship_label: c.relationship_label || "",
      phone: c.phone || "",
      email: c.email || "",
      preferred_channels: c.preferred_channels || "email",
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

  const latestByContact = (contactId) =>
    deliveries.find((d) => d.trusted_contact_id === contactId) || null;

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Trusted Contacts (Email & WhatsApp)", "నమ్మకమైన వ్యక్తులు (ఇమెయిల్ & వాట్సాప్)")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Add trusted contacts, choose Email or WhatsApp Cloud API channels, verify details, and manage consent.",
            "నమ్మకమైన వారి వివరాలు, Email లేదా WhatsApp అనుమతులు నిర్వహించండి."
          )}
        </p>
      </div>

      <div className="alert alert-info">
        <Shield size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Consent Control:</strong> SAATHI AI only sends automatic safety check-in and SOS
          notifications (via Resend Email and/or official WhatsApp Business Cloud API) to contacts
          with <strong>Notification Consent</strong> enabled.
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
                <label className="form-label" htmlFor="tc-phone">Mobile Number (for WhatsApp Cloud API, with country code)</label>
                <input
                  id="tc-phone"
                  type="text"
                  className="form-control"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  placeholder="+919876543210"
                />
              </div>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="tc-email">Email (for Resend email notifications)</label>
                <input
                  id="tc-email"
                  type="email"
                  className="form-control"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="contact@example.com"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="tc-chan">Preferred Notification Channels</label>
                <select
                  id="tc-chan"
                  className="form-control"
                  value={form.preferred_channels}
                  onChange={(e) => setForm({ ...form, preferred_channels: e.target.value })}
                >
                  <option value="email">Email Only</option>
                  <option value="whatsapp">WhatsApp Only</option>
                  <option value="both">Both Email & WhatsApp</option>
                </select>
              </div>
            </div>

            <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: "0.6rem" }}>
              <input
                id="tc-consent"
                type="checkbox"
                checked={form.notify_consent}
                onChange={(e) => setForm({ ...form, notify_consent: e.target.checked })}
              />
              <label htmlFor="tc-consent" className="form-label" style={{ margin: 0 }}>
                Send SOS & check-in alerts to this person (turn on alerts)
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

        <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          <div className="card" style={{ paddingBottom: "0.9rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Users size={18} color="var(--primary)" />
              <h3 className="card-title">Your Trusted Contacts ({contacts.length})</h3>
            </div>
          </div>

          {loading ? (
            <div className="card">Loading contacts...</div>
          ) : contacts.length === 0 ? (
            <div className="card">
              <p style={{ color: "var(--text-muted)", margin: 0 }}>
                No trusted contacts added yet. Add a family member or friend on the left.
              </p>
            </div>
          ) : (
            contacts.map((c) => (
              <EmergencyContactCard
                key={c.id}
                contact={c}
                latestDelivery={latestByContact(c.id)}
                onToggleConsent={handleToggleConsent}
                onVerified={() => loadContacts()}
                onTestEmailSent={() => loadContacts()}
                onEdit={startEdit}
                onDelete={handleDelete}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
}
