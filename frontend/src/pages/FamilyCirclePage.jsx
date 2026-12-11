import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  History,
  MessageSquare,
  Plus,
  Shield,
  ShieldOff,
  UserPlus,
  Users,
} from "lucide-react";
import { useAccessibility } from "../context/AccessibilityContext";
import api from "../services/api";

const ALL_SCOPES = ["reminders", "medications", "checkins", "location", "tasks", "summaries"];
const ALL_ROLES = ["view", "approve", "coordinate", "emergency_contact"];

export default function FamilyCirclePage() {
  const { t } = useAccessibility();
  const [tab, setTab] = useState("circle");
  const [members, setMembers] = useState([]);
  const [linkedElders, setLinkedElders] = useState([]);
  const [selectedElderId, setSelectedElderId] = useState("");
  const [summaryPeriod, setSummaryPeriod] = useState("daily");
  const [summary, setSummary] = useState(null);
  const [messages, setMessages] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [elderTasks, setElderTasks] = useState([]);
  const [inviteCodeInput, setInviteCodeInput] = useState("");
  const [msgText, setMsgText] = useState("");
  const [msgShared, setMsgShared] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [inviteForm, setInviteForm] = useState({
    name: "",
    email: "",
    phone: "",
    relationship_label: "Daughter",
    role: "view",
    escalation_order: 1,
    availability_preferences: "Evenings & Weekends",
    data_scopes: ["checkins", "tasks", "summaries"],
  });

  const activeOwnerParam = selectedElderId ? { owner_user_id: Number(selectedElderId) } : {};

  const loadData = useCallback(async () => {
    try {
      const [memRes, linkRes, sumRes, msgRes, logRes] = await Promise.all([
        api.get("/family/members"),
        api.get("/family/linked-elders"),
        api.get("/family/summary", { params: { period: summaryPeriod, ...activeOwnerParam } }),
        api.get("/family/messages", { params: activeOwnerParam }),
        api.get("/audit-logs", { params: activeOwnerParam }),
      ]);
      setMembers(memRes.data);
      setLinkedElders(linkRes.data);
      setSummary(sumRes.data);
      setMessages(msgRes.data);
      setAuditLogs(logRes.data);
      if (selectedElderId) {
        const tRes = await api.get("/tasks", { params: { owner_user_id: Number(selectedElderId) } }).catch(() => ({ data: [] }));
        setElderTasks(tRes.data || []);
      } else {
        setElderTasks([]);
      }
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load family circle data.");
    }
  }, [selectedElderId, summaryPeriod]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const toggleInviteScope = (scope) => {
    setInviteForm((prev) => ({
      ...prev,
      data_scopes: prev.data_scopes.includes(scope)
        ? prev.data_scopes.filter((s) => s !== scope)
        : [...prev.data_scopes, scope],
    }));
  };

  const handleInvite = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      const { data } = await api.post("/family/invites", inviteForm);
      setNotice(`Invite created for ${data.name}. Share invite code: ${data.invite_code}`);
      setInviteForm({
        name: "",
        email: "",
        phone: "",
        relationship_label: "Daughter",
        role: "view",
        escalation_order: 1,
        availability_preferences: "Evenings & Weekends",
        data_scopes: ["checkins", "tasks", "summaries"],
      });
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not send invite.");
    }
  };

  const handleAcceptInvite = async (e) => {
    e.preventDefault();
    if (!inviteCodeInput.trim()) return;
    setError("");
    setNotice("");
    try {
      const { data } = await api.post("/family/invites/accept", { invite_code: inviteCodeInput.trim() });
      setNotice(`Joined family circle! Role: ${data.role}`);
      setInviteCodeInput("");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not accept invite code.");
    }
  };

  const handleRevokePermission = async (permId) => {
    try {
      await api.post(`/family/permissions/${permId}/revoke`);
      setNotice("Permission revoked immediately.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not revoke permission.");
    }
  };

  const handleGrantScope = async (memberId, scope, role) => {
    try {
      await api.post(`/family/members/${memberId}/permissions`, { data_scope: scope, action_scope: role });
      setNotice(`Granted ${scope} (${role}) access.`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not grant permission.");
    }
  };

  const handleRevokeMember = async (memberId) => {
    try {
      await api.post(`/family/members/${memberId}/revoke`);
      setNotice("Family member access revoked.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not revoke member.");
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!msgText.trim()) return;
    try {
      await api.post(
        "/family/messages",
        {
          content: msgText.trim(),
          message_type: "message",
          shared_with_family: msgShared,
        },
        { params: activeOwnerParam }
      );
      setMsgText("");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not send message.");
    }
  };

  const handleCaregiverRespond = async (taskId, decision) => {
    try {
      await api.post(`/tasks/${taskId}/respond`, { decision }, { params: activeOwnerParam });
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update task response.");
    }
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", flexWrap: "wrap", gap: "1rem", marginBottom: "1.25rem" }}>
        <div>
          <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>
            {t("Family Circle, Permissions & Audit Log", "కుటుంబ సర్కిల్, అనుమతులు & ఆడిట్ లాగ్")}
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            {t(
              "Invite-based family circle with role-based permissions, consented daily/weekly summaries, messaging, and full task audit logs.",
              "పాత్ర ఆధారిత అనుమతులతో కుటుంబ సభ్యులను ఆహ్వానించండి, సారాంశాలను షేర్ చేయండి మరియు ఆడిట్ లాగ్ చూడండి."
            )}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
          <button type="button" className={`btn btn-sm ${tab === "circle" ? "btn-primary" : "btn-secondary"}`} onClick={() => setTab("circle")}>
            <Users size={14} /> <span>Family Circle ({members.length})</span>
          </button>
          <button type="button" className={`btn btn-sm ${tab === "summaries" ? "btn-primary" : "btn-secondary"}`} onClick={() => setTab("summaries")}>
            <MessageSquare size={14} /> <span>Summaries & Messages</span>
          </button>
          <button type="button" className={`btn btn-sm ${tab === "caregiver" ? "btn-primary" : "btn-secondary"}`} onClick={() => setTab("caregiver")}>
            <ClipboardCheck size={14} /> <span>Caregiver Portal ({linkedElders.length})</span>
          </button>
          <button type="button" className={`btn btn-sm ${tab === "audit" ? "btn-primary" : "btn-secondary"}`} onClick={() => setTab("audit")}>
            <History size={14} /> <span>Audit Log ({auditLogs.length})</span>
          </button>
        </div>
      </div>

      {notice && <div className="alert alert-success">{notice}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      {tab === "circle" && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: "1rem" }}>
              <UserPlus size={18} style={{ verticalAlign: "text-bottom", marginRight: "0.4rem" }} />
              Invite Family Member
            </h3>
            <form onSubmit={handleInvite}>
              <div className="grid-2" style={{ gap: "0.75rem" }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-name">Full Name</label>
                  <input id="fm-name" className="form-control" required value={inviteForm.name} onChange={(e) => setInviteForm({ ...inviteForm, name: e.target.value })} />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-email">Email (matches their login)</label>
                  <input id="fm-email" type="email" className="form-control" required value={inviteForm.email} onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })} />
                </div>
              </div>

              <div className="grid-2" style={{ gap: "0.75rem" }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-rel">Relationship</label>
                  <input id="fm-rel" className="form-control" value={inviteForm.relationship_label} onChange={(e) => setInviteForm({ ...inviteForm, relationship_label: e.target.value })} />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-role">Permission Role</label>
                  <select id="fm-role" className="form-control" value={inviteForm.role} onChange={(e) => setInviteForm({ ...inviteForm, role: e.target.value })}>
                    {ALL_ROLES.map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid-2" style={{ gap: "0.75rem" }}>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-order">Escalation Priority (1 = First)</label>
                  <input id="fm-order" type="number" min={1} max={20} className="form-control" value={inviteForm.escalation_order} onChange={(e) => setInviteForm({ ...inviteForm, escalation_order: Number(e.target.value) })} />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="fm-avail">Availability Window</label>
                  <input id="fm-avail" className="form-control" value={inviteForm.availability_preferences} onChange={(e) => setInviteForm({ ...inviteForm, availability_preferences: e.target.value })} />
                </div>
              </div>

              <div className="form-group">
                <span className="form-label">Consented Data Scopes</span>
                <div style={{ display: "flex", gap: "0.65rem", flexWrap: "wrap" }}>
                  {ALL_SCOPES.map((sc) => (
                    <label key={sc} style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.86rem" }}>
                      <input type="checkbox" checked={inviteForm.data_scopes.includes(sc)} onChange={() => toggleInviteScope(sc)} />
                      <span>{sc}</span>
                    </label>
                  ))}
                </div>
              </div>

              <button type="submit" className="btn btn-primary">
                <Plus size={16} /> <span>Create Invite</span>
              </button>
            </form>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: "1rem" }}>Invited & Active Family Circle</h3>
            {members.length === 0 ? (
              <p style={{ color: "var(--text-muted)", margin: 0 }}>No family circle invites yet.</p>
            ) : (
              <div className="item-list">
                {members.map((m) => (
                  <div key={m.id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.45rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.4rem" }}>
                      <div>
                        <strong>{m.name}</strong> ({m.relationship_label || "Family"}) · {m.email}
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          Invite Code: <code>{m.invite_code}</code> · Priority #{m.escalation_order} · {m.availability_preferences || "Anytime"}
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                        <span className="badge badge-primary">{m.role}</span>
                        <span className={`badge ${m.invite_status === "accepted" ? "badge-success" : m.invite_status === "revoked" ? "badge-danger" : "badge-warning"}`}>
                          {m.invite_status}
                        </span>
                      </div>
                    </div>

                    <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", alignItems: "center" }}>
                      {m.active_permissions.map((p) => (
                        <button
                          key={p.id}
                          type="button"
                          className="btn btn-secondary btn-sm"
                          style={{ fontSize: "0.75rem", padding: "0.2rem 0.5rem" }}
                          onClick={() => handleRevokePermission(p.id)}
                          title="Click to revoke this permission"
                        >
                          <Shield size={12} /> <span>{p.data_scope} ({p.action_scope}) ×</span>
                        </button>
                      ))}
                    </div>

                    {m.invite_status !== "revoked" && (
                      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                        {ALL_SCOPES.filter((s) => !m.active_permissions.some((p) => p.data_scope === s)).map((missing) => (
                          <button
                            key={missing}
                            type="button"
                            className="btn btn-ghost btn-sm"
                            style={{ fontSize: "0.74rem" }}
                            onClick={() => handleGrantScope(m.id, missing, m.role)}
                          >
                            + Grant {missing}
                          </button>
                        ))}
                        <button type="button" className="btn btn-danger btn-sm" onClick={() => handleRevokeMember(m.id)}>
                          <ShieldOff size={13} /> <span>Revoke All</span>
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "summaries" && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Consented {summaryPeriod === "weekly" ? "Weekly" : "Daily"} Summary</h3>
              <select
                aria-label="Summary period"
                className="form-control"
                style={{ width: "auto" }}
                value={summaryPeriod}
                onChange={(e) => setSummaryPeriod(e.target.value)}
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            </div>
            {summary && (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
                <div className="alert alert-info" style={{ marginBottom: 0 }}>
                  {summary.notice}
                </div>
                {summary.reminders_summary && (
                  <div className="item-row">
                    <span>Reminders</span>
                    <strong>{summary.reminders_summary.completed} done / {summary.reminders_summary.upcoming} upcoming</strong>
                  </div>
                )}
                {summary.medications_summary && (
                  <div className="item-row">
                    <span>Active Medication Notes</span>
                    <strong>{summary.medications_summary.active_notes} ({summary.medications_summary.names.join(", ") || "none"})</strong>
                  </div>
                )}
                {summary.checkins_summary && (
                  <div className="item-row">
                    <span>Safety Check-ins</span>
                    <strong>{summary.checkins_summary.confirmed} confirmed / {summary.checkins_summary.missed} missed</strong>
                  </div>
                )}
                {summary.tasks_summary && (
                  <div className="item-row">
                    <span>Care Tasks</span>
                    <strong>{summary.tasks_summary.completed} completed / {summary.tasks_summary.awaiting_approval} awaiting approval</strong>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>Family Messages & Check-in Notes</h3>
            <form onSubmit={handleSendMessage} style={{ marginBottom: "1rem" }}>
              <div className="form-group">
                <input
                  type="text"
                  className="form-control"
                  value={msgText}
                  onChange={(e) => setMsgText(e.target.value)}
                  placeholder="Write a quick family update or check-in note..."
                />
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
                <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.85rem" }}>
                  <input type="checkbox" checked={msgShared} onChange={(e) => setMsgShared(e.target.checked)} />
                  <span>Share with Family Circle</span>
                </label>
                <button type="submit" className="btn btn-primary btn-sm">Send Message</button>
              </div>
            </form>

            <div className="item-list">
              {messages.length === 0 ? (
                <p style={{ color: "var(--text-muted)", margin: 0 }}>No family messages yet.</p>
              ) : (
                messages.map((msg) => (
                  <div key={msg.id} className="item-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                    <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
                      <strong>{msg.sender_name}</strong>
                      <span className="badge badge-neutral">{msg.message_type}</span>
                      {!msg.shared_with_family && <span className="badge badge-warning">Private</span>}
                    </div>
                    <span>{msg.content}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "caregiver" && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>Accept a Family Invite</h3>
            <form onSubmit={handleAcceptInvite} style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
              <input
                type="text"
                className="form-control"
                value={inviteCodeInput}
                onChange={(e) => setInviteCodeInput(e.target.value)}
                placeholder="Enter invite code (e.g. SAATHI-1234ABCD)"
              />
              <button type="submit" className="btn btn-teal">Join Circle</button>
            </form>

            <h4 style={{ margin: "0 0 0.5rem" }}>Older Adults You Support</h4>
            {linkedElders.length === 0 ? (
              <p style={{ color: "var(--text-muted)", margin: 0 }}>No accepted family links yet.</p>
            ) : (
              <div className="item-list">
                {linkedElders.map((link) => (
                  <button
                    key={link.family_member_id}
                    type="button"
                    className={`item-row ${Number(selectedElderId) === link.owner_user_id ? "completed" : ""}`}
                    style={{ textAlign: "left", cursor: "pointer" }}
                    onClick={() => setSelectedElderId(String(link.owner_user_id))}
                  >
                    <div>
                      <strong>{link.owner_name}</strong> ({link.relationship_label || link.role})
                      <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        Scopes: {link.active_scopes.join(", ") || "none"}
                      </div>
                    </div>
                    <span className="badge badge-primary">View</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: "0.75rem" }}>
              {selectedElderId ? "Caregiver Shared Task Board" : "Select an older adult to view consented tasks"}
            </h3>
            {elderTasks.length === 0 ? (
              <p style={{ color: "var(--text-muted)", margin: 0 }}>No consented tasks visible.</p>
            ) : (
              <div className="item-list">
                {elderTasks.map((tk) => (
                  <div key={tk.id} className="item-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "0.4rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap" }}>
                      <strong>{tk.title}</strong>
                      <span className="badge badge-primary">{tk.status}</span>
                    </div>
                    {tk.assigned_status === "offered" && (
                      <div style={{ display: "flex", gap: "0.4rem" }}>
                        <button type="button" className="btn btn-teal btn-sm" onClick={() => handleCaregiverRespond(tk.id, "accept")}>
                          <CheckCircle2 size={14} /> Accept Task
                        </button>
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCaregiverRespond(tk.id, "decline")}>
                          <AlertTriangle size={14} /> Decline
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "audit" && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Accountability Audit Log</h3>
            <span className="badge badge-neutral">{auditLogs.length} events</span>
          </div>
          {auditLogs.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No audit entries recorded yet.</p>
          ) : (
            <div className="item-list">
              {auditLogs.map((log) => (
                <div key={log.id} className="item-row" style={{ flexWrap: "wrap" }}>
                  <div>
                    <strong>{log.actor_name}</strong> ({log.actor_role}) ·{" "}
                    <span className="badge badge-primary">{log.action}</span>{" "}
                    <span className="badge badge-neutral">{log.object_type}{log.object_id ? ` #${log.object_id}` : ""}</span>
                    {log.reason && <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>{log.reason}</div>}
                  </div>
                  <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
