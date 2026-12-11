import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Edit2, Info, Pill, Plus, ShieldAlert, Trash2 } from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import { playAlertSound } from "../services/soundService";
import api from "../services/api";

const FREQ_LABELS = {
  once_daily: "Once daily",
  twice_daily: "Twice daily",
  three_times_daily: "Three times daily",
  weekly: "Weekly",
  as_needed: "As needed",
};

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function MedicationsPage() {
  const { t } = useAccessibility();
  const [medications, setMedications] = useState([]);
  const [upcoming, setUpcoming] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState(null);
  const [safetyNotice, setSafetyNotice] = useState("");
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    name: "",
    tablets_per_dose: 1,
    dosage_instructions: "",
    scheduled_time: "08:00",
    frequency: "once_daily",
    start_date: todayIso(),
    end_date: "",
    notes: "",
  });

  const loadAll = useCallback(async () => {
    try {
      const [medRes, upRes, histRes] = await Promise.all([
        api.get("/medications"),
        api.get("/medications/reminders?status=upcoming"),
        api.get("/medications/history"),
      ]);
      setMedications(medRes.data);
      setUpcoming(upRes.data);
      setHistory(histRes.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load medications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const resetForm = () => {
    setEditingId(null);
    setForm({
      name: "",
      tablets_per_dose: 1,
      dosage_instructions: "",
      scheduled_time: "08:00",
      frequency: "once_daily",
      start_date: todayIso(),
      end_date: "",
      notes: "",
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSafetyNotice("");
    const payload = {
      name: form.name.trim(),
      tablets_per_dose: Number(form.tablets_per_dose),
      dosage_instructions: form.dosage_instructions.trim(),
      scheduled_time: form.scheduled_time,
      frequency: form.frequency,
      start_date: form.start_date,
      end_date: form.end_date || null,
      notes: form.notes.trim() || null,
    };
    try {
      let res;
      if (editingId) {
        res = await api.put(`/medications/${editingId}`, payload);
      } else {
        res = await api.post("/medications", payload);
      }
      if (res.data?.safety_notice) {
        setSafetyNotice(res.data.safety_notice);
      }
      resetForm();
      loadAll();
      window.dispatchEvent(new Event("saathi-notifications-updated"));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save medication note.");
    }
  };

  const startEdit = (med) => {
    setEditingId(med.id);
    setSafetyNotice("");
    setForm({
      name: med.name,
      tablets_per_dose: med.tablets_per_dose,
      dosage_instructions: med.dosage_instructions,
      scheduled_time: med.scheduled_time,
      frequency: med.frequency,
      start_date: med.start_date,
      end_date: med.end_date || "",
      notes: med.notes || "",
    });
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/medications/${id}`);
      if (editingId === id) resetForm();
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete medication.");
    }
  };

  const handleCompleteReminder = async (rem) => {
    try {
      await api.patch(`/medications/reminders/${rem.id}/complete`);
      playAlertSound(`med-done-${rem.id}`, `Completed ${rem.medication_name}`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not mark medication reminder complete.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Medication Notes & Reminders", "మందుల నోట్స్ & రిమైండర్లు")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Track your user-entered medication schedule, tablet count, and reminders.",
            "మీరు నమోదు చేసిన మందుల సమయం, టాబ్లెట్ల సంఖ్య మరియు రిమైండర్లను ఇక్కడ చూడండి."
          )}
        </p>
      </div>

      <div className="alert alert-info">
        <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <strong>Medical Safety Notice:</strong> SAATHI AI stores ONLY the tablet quantity, time,
          and instructions you enter. It never recommends medicines, calculates doses, or replaces
          advice from your healthcare professional.
        </div>
      </div>

      {safetyNotice && (
        <div className="alert alert-warning" role="status">
          <Info size={18} style={{ flexShrink: 0 }} />
          <span>{safetyNotice}</span>
        </div>
      )}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        {/* Add / Edit Medication Form */}
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            {editingId ? t("Edit Medication Note", "మందు వివరాలు మార్చండి") : t("Add Medication Note", "కొత్త మందు జోడించండి")}
          </h3>
          <form onSubmit={handleSubmit}>
            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="med-name">Medication Name</label>
                <input
                  id="med-name"
                  type="text"
                  className="form-control"
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g., Medicine A"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="med-tablets">Tablets per Dose (user-entered)</label>
                <input
                  id="med-tablets"
                  type="number"
                  min={1}
                  max={50}
                  className="form-control"
                  required
                  value={form.tablets_per_dose}
                  onChange={(e) => setForm({ ...form, tablets_per_dose: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="med-inst">User-Provided Dosage Instructions</label>
              <input
                id="med-inst"
                type="text"
                className="form-control"
                required
                value={form.dosage_instructions}
                onChange={(e) => setForm({ ...form, dosage_instructions: e.target.value })}
                placeholder="As provided by you or your healthcare professional"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="med-time">Time of Medication</label>
                <input
                  id="med-time"
                  type="time"
                  className="form-control"
                  required
                  value={form.scheduled_time}
                  onChange={(e) => setForm({ ...form, scheduled_time: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="med-freq">Frequency</label>
                <select
                  id="med-freq"
                  className="form-control"
                  value={form.frequency}
                  onChange={(e) => setForm({ ...form, frequency: e.target.value })}
                >
                  <option value="once_daily">Once daily</option>
                  <option value="twice_daily">Twice daily</option>
                  <option value="three_times_daily">Three times daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="as_needed">As needed</option>
                </select>
              </div>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="med-start">Start Date</label>
                <input
                  id="med-start"
                  type="date"
                  className="form-control"
                  required
                  value={form.start_date}
                  onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="med-end">End Date (optional)</label>
                <input
                  id="med-end"
                  type="date"
                  className="form-control"
                  value={form.end_date}
                  onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="med-notes">Additional Notes</label>
              <input
                id="med-notes"
                type="text"
                className="form-control"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                placeholder="Take after breakfast (as entered by user)"
              />
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button type="submit" className="btn btn-primary">
                <Plus size={16} />
                <span>{editingId ? "Update Medication" : "Save Medication"}</span>
              </button>
              {editingId && (
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </div>

        {/* Upcoming Medication Reminders */}
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Upcoming Medication Reminders ({upcoming.length})</h3>
          </div>
          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading schedule...</p>
          ) : upcoming.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>
              No upcoming scheduled medication reminders. Add one on the left.
            </p>
          ) : (
            <div className="item-list">
              {upcoming.map((rem) => (
                <div key={rem.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {rem.medication_name}{" "}
                      <span className="badge badge-primary">
                        {rem.tablets_per_dose} {rem.tablets_per_dose === 1 ? "tablet" : "tablets"}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                      Due: {new Date(rem.scheduled_at).toLocaleString()} · {rem.dosage_instructions}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-teal btn-sm"
                    onClick={() => handleCompleteReminder(rem)}
                  >
                    <CheckCircle2 size={15} />
                    <span>Mark Taken</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Medication Schedule & History */}
      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Saved Medication Schedule ({medications.length})</h3>
          </div>
          {medications.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>No medication notes added yet.</p>
          ) : (
            <div className="item-list">
              {medications.map((m) => (
                <div key={m.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600, display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
                      <Pill size={15} color="var(--primary)" />
                      <span>{m.name}</span>
                      <span className="badge badge-teal">
                        {m.tablets_per_dose} {m.tablets_per_dose === 1 ? "tablet/dose" : "tablets/dose"}
                      </span>
                      <span className="badge badge-neutral">
                        {m.scheduled_time} · {FREQ_LABELS[m.frequency] || m.frequency}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)", marginTop: "0.2rem" }}>
                      {m.dosage_instructions}
                      {m.notes ? ` · ${m.notes}` : ""}
                    </div>
                    <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                      Start: {m.start_date} {m.end_date ? `· End: ${m.end_date}` : ""}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.3rem" }}>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => startEdit(m)} aria-label="Edit medication">
                      <Edit2 size={14} />
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleDelete(m.id)} aria-label="Delete medication">
                      <Trash2 size={14} color="var(--danger)" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Medication Reminder History</h3>
          </div>
          {history.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>No medication reminder history yet.</p>
          ) : (
            <div className="item-list" style={{ maxHeight: "340px", overflowY: "auto" }}>
              {history.slice(0, 20).map((h) => (
                <div key={h.id} className="item-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {h.medication_name} ({h.tablets_per_dose} tablet{h.tablets_per_dose === 1 ? "" : "s"})
                    </div>
                    <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                      Scheduled: {new Date(h.scheduled_at).toLocaleString()}
                      {h.completed_at ? ` · Completed: ${new Date(h.completed_at).toLocaleString()}` : ""}
                    </div>
                  </div>
                  <span className={`badge ${h.status === "completed" ? "badge-success" : "badge-neutral"}`}>
                    {h.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
