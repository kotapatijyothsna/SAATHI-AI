import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CalendarPlus,
  Car,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileWarning,
  Plus,
  ShieldCheck,
  UserCheck,
  XCircle,
} from "lucide-react";
import ConfirmDetailsModal from "../components/ConfirmDetailsModal";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

const STATUS_TABS = [
  "all",
  "proposed",
  "awaiting_approval",
  "accepted",
  "in_progress",
  "completed",
  "failed",
  "cancelled",
];

function badgeClass(status) {
  if (status === "completed" || status === "accepted") return "badge-success";
  if (status === "awaiting_approval" || status === "in_progress") return "badge-warning";
  if (status === "failed" || status === "cancelled") return "badge-danger";
  return "badge-primary";
}

export default function TasksPage() {
  const { t } = useAccessibility();
  const [tasks, setTasks] = useState([]);
  const [members, setMembers] = useState([]);
  const [services, setServices] = useState([]);
  const [statusFilter, setStatusFilter] = useState("all");
  const [serviceType, setServiceType] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    title: "",
    description: "",
    task_type: "appointment",
    due_at: "",
    location_name: "",
    location_address: "",
    documents_text: "ID proof, previous prescriptions, lab reports",
    transport_plan: "",
    contact_details: "",
    questions_text: "Ask about follow-up date and diet precautions",
    transport_provider: "",
    estimated_cost: "",
    cancellation_policy: "",
    follow_up_date: "",
    follow_up_notes: "",
    create_follow_up_reminder: false,
    requires_approval: true,
    assigned_member_id: "",
  });

  const loadAll = useCallback(async () => {
    try {
      const [taskRes, memRes, svcRes] = await Promise.all([
        api.get("/tasks"),
        api.get("/family/members"),
        api.get("/assistance/services", { params: { service_type: serviceType } }),
      ]);
      setTasks(taskRes.data);
      setMembers(memRes.data.filter((m) => m.invite_status !== "revoked"));
      setServices(svcRes.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load care tasks.");
    } finally {
      setLoading(false);
    }
  }, [serviceType]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSelectService = (svc) => {
    setForm((prev) => ({
      ...prev,
      transport_provider: svc.provider_name,
      estimated_cost: svc.estimated_cost,
      cancellation_policy: svc.cancellation_policy,
      transport_plan: `${svc.provider_name} (${svc.eta_or_window})`,
    }));
    setNotice(`Selected ${svc.provider_name}. Review cost & cancellation terms and confirm before saving.`);
  };

  const handleRequestCreate = (e) => {
    e.preventDefault();
    setError("");
    setConfirmOpen(true);
  };

  const handleConfirmSave = async () => {
    setSubmitting(true);
    setError("");
    try {
      const docs = form.documents_text
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const questions = form.questions_text
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);

      await api.post("/tasks", {
        title: form.title.trim(),
        description: form.description.trim() || null,
        task_type: form.task_type,
        due_at: form.due_at ? new Date(form.due_at).toISOString() : null,
        follow_up_date: form.follow_up_date || null,
        follow_up_notes: form.follow_up_notes.trim() || null,
        create_follow_up_reminder: Boolean(form.create_follow_up_reminder && form.follow_up_date),
        location_name: form.location_name.trim() || null,
        location_address: form.location_address.trim() || null,
        checklist: {
          documents: docs,
          transport: form.transport_plan.trim(),
          contact_details: form.contact_details.trim(),
          clinician_questions: questions,
          checked_items: [],
        },
        transport_provider: form.transport_provider.trim() || null,
        estimated_cost: form.estimated_cost.trim() || null,
        cancellation_policy: form.cancellation_policy.trim() || null,
        requires_approval: form.requires_approval,
        assigned_member_id: form.assigned_member_id ? Number(form.assigned_member_id) : null,
      });

      setConfirmOpen(false);
      setNotice("Care task & appointment checklist created (logged in Audit Log).");
      setForm({
        ...form,
        title: "",
        description: "",
        due_at: "",
        location_name: "",
        location_address: "",
        transport_provider: "",
        estimated_cost: "",
        cancellation_policy: "",
        follow_up_date: "",
        follow_up_notes: "",
        create_follow_up_reminder: false,
        assigned_member_id: "",
      });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create care task.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleChecklistItem = async (task, itemLabel) => {
    const checked = new Set(task.checklist?.checked_items || []);
    if (checked.has(itemLabel)) checked.delete(itemLabel);
    else checked.add(itemLabel);
    try {
      await api.put(`/tasks/${task.id}`, {
        checklist: {
          ...task.checklist,
          checked_items: Array.from(checked),
        },
      });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update checklist.");
    }
  };

  const handleApprove = async (taskId, decision) => {
    try {
      await api.post(`/tasks/${taskId}/approve`, { decision });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update approval.");
    }
  };

  const handleRespond = async (taskId, decision) => {
    try {
      await api.post(`/tasks/${taskId}/respond`, { decision });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not respond to assignment.");
    }
  };

  const handleStatusChange = async (taskId, nextStatus) => {
    const reason = nextStatus === "failed" ? window.prompt("Reason for failure (optional):") || "Task failed" : null;
    try {
      await api.patch(`/tasks/${taskId}/status`, { status: nextStatus, reason });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not change status.");
    }
  };

  const handleReportInaccuracy = async (task) => {
    const note = window.prompt(`Describe inaccuracy or correction needed for "${task.title}":`);
    if (!note || !note.trim()) return;
    try {
      await api.put(`/tasks/${task.id}`, { inaccuracy_note: note.trim() });
      await api.post("/family/corrections", {
        object_type: "care_task",
        object_id: task.id,
        correction_note: note.trim(),
      });
      setNotice("Correction note logged.");
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not log correction.");
    }
  };

  const visible = tasks.filter((item) => (statusFilter === "all" ? true : item.status === statusFilter));

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
          {t("Care Tasks, Appointment Checklists & Transport", "కేర్ పనులు, ఆసుపత్రి చెక్‌లిస్ట్ & ప్రయాణ సహాయం")}
        </h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          {t(
            "Prepare hospital visits, review transparent transport costs/cancellation policies, schedule follow-ups, and track every task lifecycle state.",
            "డాక్టర్ అపాయింట్‌మెంట్ డాక్యుమెంట్లు, ప్రయాణ ఖర్చు వివరాలు, ఫాలో-అప్ మరియు టాస్క్ స్థితిని ట్రాక్ చేయండి."
          )}
        </p>
      </div>

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <ConfirmDetailsModal
        open={confirmOpen}
        title={t("Confirm Care Task / Appointment Details", "కేర్ పని వివరాలను నిర్ధారించండి")}
        submitting={submitting}
        items={[
          { label: "Title", value: form.title },
          { label: "Type", value: form.task_type },
          { label: "Date & Time", value: form.due_at ? new Date(form.due_at).toLocaleString() : "Flexible" },
          { label: "Location / Address", value: [form.location_name, form.location_address].filter(Boolean).join(" — ") },
          { label: "Transport Provider", value: form.transport_provider || "None selected" },
          { label: "Estimated Cost", value: form.estimated_cost || "—" },
          { label: "Follow-up Date", value: form.follow_up_date || "None" },
        ]}
        onConfirm={handleConfirmSave}
        onCancel={() => setConfirmOpen(false)}
      />

      <div className="grid-2" style={{ alignItems: "start", marginBottom: "1.25rem" }}>
        {/* Create Care Task & Appointment Preparation Checklist */}
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: "1rem" }}>
            <ClipboardList size={18} style={{ verticalAlign: "text-bottom", marginRight: "0.4rem" }} />
            New Care Task / Appointment Prep
          </h3>
          <form onSubmit={handleRequestCreate}>
            <div className="form-group">
              <label className="form-label" htmlFor="ct-title">Task / Appointment Title</label>
              <input
                id="ct-title"
                type="text"
                className="form-control"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., Cardiology Checkup at Apollo"
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-type">Task Type</label>
                <select
                  id="ct-type"
                  className="form-control"
                  value={form.task_type}
                  onChange={(e) => setForm({ ...form, task_type: e.target.value })}
                >
                  <option value="appointment">Appointment</option>
                  <option value="follow_up">Follow-up Visit</option>
                  <option value="transport">Transport</option>
                  <option value="medication">Medication Refill</option>
                  <option value="household">Household Support</option>
                  <option value="general">General</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-due">Date & Time</label>
                <input
                  id="ct-due"
                  type="datetime-local"
                  className="form-control"
                  value={form.due_at}
                  onChange={(e) => setForm({ ...form, due_at: e.target.value })}
                />
              </div>
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-loc">Clinic / Place Name</label>
                <input
                  id="ct-loc"
                  type="text"
                  className="form-control"
                  value={form.location_name}
                  onChange={(e) => setForm({ ...form, location_name: e.target.value })}
                  placeholder="e.g., City Hospital"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-addr">Address</label>
                <input
                  id="ct-addr"
                  type="text"
                  className="form-control"
                  value={form.location_address}
                  onChange={(e) => setForm({ ...form, location_address: e.target.value })}
                  placeholder="Street / Landmark"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="ct-docs">Preparation Checklist — Documents (comma-separated)</label>
              <input
                id="ct-docs"
                type="text"
                className="form-control"
                value={form.documents_text}
                onChange={(e) => setForm({ ...form, documents_text: e.target.value })}
              />
            </div>

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-contact">Clinic / Helper Contact Details</label>
                <input
                  id="ct-contact"
                  type="text"
                  className="form-control"
                  value={form.contact_details}
                  onChange={(e) => setForm({ ...form, contact_details: e.target.value })}
                  placeholder="e.g., Reception +91..."
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-assign">Offer to Family Member (requires acceptance)</label>
                <select
                  id="ct-assign"
                  className="form-control"
                  value={form.assigned_member_id}
                  onChange={(e) => setForm({ ...form, assigned_member_id: e.target.value })}
                >
                  <option value="">Unassigned (Self)</option>
                  {members.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} ({m.role})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="ct-questions">Questions for Clinician (one per line)</label>
              <textarea
                id="ct-questions"
                rows={2}
                className="form-control"
                value={form.questions_text}
                onChange={(e) => setForm({ ...form, questions_text: e.target.value })}
              />
            </div>

            {form.transport_provider && (
              <div className="alert alert-info" style={{ fontSize: "0.84rem" }}>
                <Car size={16} style={{ flexShrink: 0 }} />
                <div>
                  <strong>Selected Transport/Service:</strong> {form.transport_provider} · Cost:{" "}
                  {form.estimated_cost} · Policy: {form.cancellation_policy}
                </div>
              </div>
            )}

            <div className="grid-2" style={{ gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-followup">Follow-up Date (optional)</label>
                <input
                  id="ct-followup"
                  type="date"
                  className="form-control"
                  value={form.follow_up_date}
                  onChange={(e) => setForm({ ...form, follow_up_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ct-fn">Follow-up Notes</label>
                <input
                  id="ct-fn"
                  type="text"
                  className="form-control"
                  value={form.follow_up_notes}
                  onChange={(e) => setForm({ ...form, follow_up_notes: e.target.value })}
                  placeholder="e.g., Repeat blood test"
                />
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", marginBottom: "1rem" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.88rem" }}>
                <input
                  type="checkbox"
                  checked={form.create_follow_up_reminder}
                  onChange={(e) => setForm({ ...form, create_follow_up_reminder: e.target.checked })}
                />
                <span>Also schedule a Follow-up Reminder at 9:00 AM on follow-up date</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.88rem" }}>
                <input
                  type="checkbox"
                  checked={form.requires_approval}
                  onChange={(e) => setForm({ ...form, requires_approval: e.target.checked })}
                />
                <span>Require explicit approval before starting / booking</span>
              </label>
            </div>

            <button type="submit" className="btn btn-primary elderly-btn">
              <Plus size={16} />
              <span>Review & Create Task</span>
            </button>
          </form>
        </div>

        {/* Transparent Transport & Local Service Discovery */}
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Car size={18} color="var(--teal)" />
              <h3 className="card-title">Transport & Service Discovery</h3>
            </div>
            <select
              aria-label="Filter transport and service type"
              className="form-control"
              style={{ width: "auto" }}
              value={serviceType}
              onChange={(e) => setServiceType(e.target.value)}
            >
              <option value="all">All Services</option>
              <option value="cab">Local Cab</option>
              <option value="auto">Local Auto</option>
              <option value="hospital_shuttle">Hospital Shuttle</option>
              <option value="pharmacy_delivery">Pharmacy Delivery</option>
              <option value="home_helper">Home Helper</option>
            </select>
          </div>

          <p style={{ margin: "0 0 0.75rem", fontSize: "0.84rem", color: "var(--text-secondary)" }}>
            Transparent provider verification scope, estimated cost, and cancellation terms. Selecting a service attaches
            it as a proposal requiring explicit approval.
          </p>

          <div className="item-list">
            {services.map((svc) => (
              <div key={svc.provider_id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.4rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                  <strong>{svc.provider_name}</strong>
                  <span className="badge badge-teal">{svc.estimated_cost}</span>
                </div>
                <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                  <div><strong>Verification:</strong> {svc.verification_scope}</div>
                  <div><strong>ETA:</strong> {svc.eta_or_window} · <strong>Cancellation:</strong> {svc.cancellation_policy}</div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  style={{ alignSelf: "flex-start" }}
                  onClick={() => handleSelectService(svc)}
                >
                  Attach to Appointment Form
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Care Tasks Lifecycle Board */}
      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <h3 className="card-title">Care Tasks & Appointment Preparation ({visible.length})</h3>
          <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
            {STATUS_TABS.map((st) => (
              <button
                key={st}
                type="button"
                className={`btn btn-sm ${statusFilter === st ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setStatusFilter(st)}
              >
                {st.replace("_", " ")}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <p style={{ color: "var(--text-muted)" }}>Loading care tasks...</p>
        ) : visible.length === 0 ? (
          <p style={{ color: "var(--text-muted)", margin: 0 }}>No tasks in this state.</p>
        ) : (
          <div className="item-list">
            {visible.map((task) => (
              <div key={task.id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.6rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "0.5rem" }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "1.02rem" }}>{task.title}</div>
                    <div style={{ fontSize: "0.83rem", color: "var(--text-secondary)" }}>
                      Type: {task.task_type}
                      {task.due_at ? ` · Due: ${new Date(task.due_at).toLocaleString()}` : ""}
                      {task.location_name ? ` · ${task.location_name}` : ""}
                      {task.location_address ? ` (${task.location_address})` : ""}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                    <span className={`badge ${badgeClass(task.status)}`}>Status: {task.status}</span>
                    <span className="badge badge-neutral">Approval: {task.approval_state}</span>
                    {task.assigned_member_name && (
                      <span className="badge badge-teal">
                        Offered to {task.assigned_member_name} ({task.assigned_status})
                      </span>
                    )}
                  </div>
                </div>

                {task.transport_provider && (
                  <div style={{ fontSize: "0.84rem", background: "var(--bg-subtle)", padding: "0.5rem 0.75rem", borderRadius: "var(--radius-sm)" }}>
                    <strong>Transport:</strong> {task.transport_provider} ({task.booking_status}) · Cost:{" "}
                    {task.estimated_cost} · Cancellation: {task.cancellation_policy}
                  </div>
                )}

                {(task.checklist?.documents?.length > 0 || task.checklist?.clinician_questions?.length > 0) && (
                  <div style={{ fontSize: "0.84rem", background: "var(--bg-subtle)", padding: "0.6rem 0.75rem", borderRadius: "var(--radius-sm)" }}>
                    <strong>Preparation Checklist:</strong>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.65rem", marginTop: "0.35rem" }}>
                      {(task.checklist.documents || []).map((doc) => {
                        const checked = (task.checklist.checked_items || []).includes(doc);
                        return (
                          <label key={doc} style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => handleToggleChecklistItem(task, doc)}
                            />
                            <span style={{ textDecoration: checked ? "line-through" : "none" }}>{doc}</span>
                          </label>
                        );
                      })}
                    </div>
                    {task.checklist.clinician_questions?.length > 0 && (
                      <div style={{ marginTop: "0.35rem", color: "var(--text-secondary)" }}>
                        <strong>Questions for clinician:</strong> {task.checklist.clinician_questions.join(" | ")}
                      </div>
                    )}
                  </div>
                )}

                {task.follow_up_date && (
                  <div style={{ fontSize: "0.82rem", color: "var(--primary)" }}>
                    <CalendarPlus size={14} style={{ verticalAlign: "text-bottom", marginRight: "0.25rem" }} />
                    Follow-up scheduled: {task.follow_up_date}
                    {task.follow_up_notes ? ` — ${task.follow_up_notes}` : ""}
                  </div>
                )}

                {task.inaccuracy_note && (
                  <div className="alert alert-warning" style={{ marginBottom: 0, fontSize: "0.82rem" }}>
                    <FileWarning size={15} />
                    <span>Correction flagged: {task.inaccuracy_note}</span>
                  </div>
                )}

                <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                  {task.approval_state === "pending" && (
                    <>
                      <button type="button" className="btn btn-teal btn-sm" onClick={() => handleApprove(task.id, "approve")}>
                        <ShieldCheck size={14} />
                        <span>Approve</span>
                      </button>
                      <button type="button" className="btn btn-danger btn-sm" onClick={() => handleApprove(task.id, "reject")}>
                        <XCircle size={14} />
                        <span>Reject</span>
                      </button>
                    </>
                  )}
                  {task.assigned_status === "offered" && (
                    <>
                      <button type="button" className="btn btn-primary btn-sm" onClick={() => handleRespond(task.id, "accept")}>
                        <UserCheck size={14} />
                        <span>Accept Assignment</span>
                      </button>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleRespond(task.id, "decline")}>
                        <span>Decline</span>
                      </button>
                    </>
                  )}
                  {task.status !== "in_progress" && task.status !== "completed" && task.status !== "cancelled" && (
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleStatusChange(task.id, "in_progress")}>
                      <Clock size={14} />
                      <span>Start</span>
                    </button>
                  )}
                  {task.status !== "completed" && task.status !== "cancelled" && (
                    <button type="button" className="btn btn-teal btn-sm" onClick={() => handleStatusChange(task.id, "completed")}>
                      <CheckCircle2 size={14} />
                      <span>Complete</span>
                    </button>
                  )}
                  {task.status !== "failed" && task.status !== "completed" && (
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleStatusChange(task.id, "failed")}>
                      <AlertTriangle size={14} />
                      <span>Mark Failed</span>
                    </button>
                  )}
                  {task.status !== "cancelled" && task.status !== "completed" && (
                    <button type="button" className="btn btn-danger btn-sm" onClick={() => handleStatusChange(task.id, "cancelled")}>
                      <span>Cancel</span>
                    </button>
                  )}
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => handleReportInaccuracy(task)}>
                    Report Inaccuracy
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
