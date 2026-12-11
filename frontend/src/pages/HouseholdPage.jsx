import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, Plus, ShoppingCart, Trash2, Wrench } from "lucide-react";
import api from "../services/api";

export default function HouseholdPage() {
  const [tasks, setTasks] = useState([]);
  const [shopping, setShopping] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [shopForm, setShopForm] = useState({ name: "", quantity: "1", category: "groceries" });
  const [taskForm, setTaskForm] = useState({
    title: "",
    category: "chore",
    due_date: "",
    is_recurring: false,
    recurrence_pattern: "weekly",
    notes: "",
  });

  const loadAll = useCallback(async () => {
    try {
      const [tasksRes, shopRes] = await Promise.all([
        api.get("/household/tasks"),
        api.get("/household/shopping"),
      ]);
      setTasks(tasksRes.data);
      setShopping(shopRes.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load household data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleAddShopping = async (e) => {
    e.preventDefault();
    if (!shopForm.name.trim()) return;
    try {
      await api.post("/household/shopping", shopForm);
      setShopForm({ name: "", quantity: "1", category: "groceries" });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add shopping item.");
    }
  };

  const handleToggleShopping = async (item) => {
    try {
      await api.put(`/household/shopping/${item.id}`, { is_purchased: !item.is_purchased });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update shopping item.");
    }
  };

  const handleDeleteShopping = async (id) => {
    try {
      await api.delete(`/household/shopping/${id}`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete shopping item.");
    }
  };

  const handleAddTask = async (e) => {
    e.preventDefault();
    if (!taskForm.title.trim()) return;
    try {
      await api.post("/household/tasks", {
        ...taskForm,
        due_date: taskForm.due_date || null,
        recurrence_pattern: taskForm.is_recurring ? taskForm.recurrence_pattern : null,
        notes: taskForm.notes || null,
      });
      setTaskForm({
        title: "",
        category: "chore",
        due_date: "",
        is_recurring: false,
        recurrence_pattern: "weekly",
        notes: "",
      });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add household task.");
    }
  };

  const handleToggleTask = async (task) => {
    try {
      await api.put(`/household/tasks/${task.id}`, { is_completed: !task.is_completed });
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update household task.");
    }
  };

  const handleDeleteTask = async (id) => {
    try {
      await api.delete(`/household/tasks/${id}`);
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete household task.");
    }
  };

  return (
    <div>
      <div style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: "0 0 0.25rem", fontSize: "1.5rem" }}>Household Management</h1>
        <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
          Manage groceries, shopping lists, cleaning schedules, chores, and bills.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2" style={{ alignItems: "start" }}>
        {/* Shopping List */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <ShoppingCart size={18} color="var(--teal)" />
              <h3 className="card-title">Shopping & Groceries</h3>
            </div>
            <span className="badge badge-teal">
              {shopping.filter((i) => !i.is_purchased).length} remaining
            </span>
          </div>

          <form onSubmit={handleAddShopping} style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
            <input
              type="text"
              className="form-control"
              style={{ flex: "2 1 160px" }}
              placeholder="Item (e.g., Milk, Rice)"
              required
              value={shopForm.name}
              onChange={(e) => setShopForm({ ...shopForm, name: e.target.value })}
            />
            <input
              type="text"
              className="form-control"
              style={{ flex: "1 1 80px" }}
              placeholder="Qty"
              value={shopForm.quantity}
              onChange={(e) => setShopForm({ ...shopForm, quantity: e.target.value })}
            />
            <button type="submit" className="btn btn-teal">
              <Plus size={16} />
              <span>Add</span>
            </button>
          </form>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading shopping list...</p>
          ) : shopping.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>Your shopping list is empty.</p>
          ) : (
            <div className="item-list">
              {shopping.map((item) => (
                <div key={item.id} className={`item-row ${item.is_purchased ? "completed" : ""}`}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.2rem" }}
                      onClick={() => handleToggleShopping(item)}
                      aria-label={`Toggle ${item.name}`}
                    >
                      {item.is_purchased ? (
                        <CheckCircle2 size={19} color="var(--teal)" />
                      ) : (
                        <Circle size={19} color="var(--text-muted)" />
                      )}
                    </button>
                    <div>
                      <span
                        style={{
                          fontWeight: 600,
                          textDecoration: item.is_purchased ? "line-through" : "none",
                        }}
                      >
                        {item.name}
                      </span>{" "}
                      <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                        ({item.quantity})
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDeleteShopping(item.id)}
                    aria-label={`Delete ${item.name}`}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Chores, Cleaning & Bills */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Wrench size={18} color="var(--primary)" />
              <h3 className="card-title">Chores, Cleaning & Bills</h3>
            </div>
            <span className="badge badge-primary">
              {tasks.filter((t) => !t.is_completed).length} pending
            </span>
          </div>

          <form onSubmit={handleAddTask} style={{ marginBottom: "1rem" }}>
            <div className="form-group">
              <input
                type="text"
                className="form-control"
                placeholder="Task (e.g., Pay electricity bill, Clean kitchen)"
                required
                value={taskForm.title}
                onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })}
              />
            </div>

            <div className="grid-2" style={{ gap: "0.6rem", marginBottom: "0.75rem" }}>
              <select
                className="form-control"
                value={taskForm.category}
                onChange={(e) => setTaskForm({ ...taskForm, category: e.target.value })}
              >
                <option value="chore">Chore</option>
                <option value="cleaning">Cleaning</option>
                <option value="bill">Bill</option>
                <option value="grocery">Grocery Run</option>
                <option value="maintenance">Maintenance</option>
              </select>
              <input
                type="date"
                className="form-control"
                value={taskForm.due_date}
                onChange={(e) => setTaskForm({ ...taskForm, due_date: e.target.value })}
              />
            </div>

            <button type="submit" className="btn btn-primary">
              <Plus size={16} />
              <span>Add Household Task</span>
            </button>
          </form>

          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading household tasks...</p>
          ) : tasks.length === 0 ? (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>No household tasks added yet.</p>
          ) : (
            <div className="item-list">
              {tasks.map((task) => (
                <div key={task.id} className={`item-row ${task.is_completed ? "completed" : ""}`}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "0.2rem" }}
                      onClick={() => handleToggleTask(task)}
                      aria-label={`Toggle ${task.title}`}
                    >
                      {task.is_completed ? (
                        <CheckCircle2 size={19} color="var(--teal)" />
                      ) : (
                        <Circle size={19} color="var(--text-muted)" />
                      )}
                    </button>
                    <div>
                      <div
                        style={{
                          fontWeight: 600,
                          textDecoration: task.is_completed ? "line-through" : "none",
                        }}
                      >
                        {task.title}
                      </div>
                      <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        <span className="badge badge-neutral" style={{ marginRight: "0.4rem" }}>
                          {task.category}
                        </span>
                        {task.due_date ? `Due ${task.due_date}` : "No due date"}
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDeleteTask(task.id)}
                    aria-label={`Delete ${task.title}`}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
