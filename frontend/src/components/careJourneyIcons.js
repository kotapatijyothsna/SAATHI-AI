import {
  Brain,
  HeartHandshake,
  HeartPulse,
  Pill,
  Sparkles,
  Stethoscope,
  Sun,
  Users,
} from "lucide-react";

export const CATEGORY_ICON_MAP = {
  Stethoscope,
  Pill,
  Brain,
  Sun,
  HeartHandshake,
  Sparkles,
  Users,
  HeartPulse,
};

export function getCategoryIcon(iconName) {
  return CATEGORY_ICON_MAP[iconName] || HeartPulse;
}

export function journeyStatusBadge(status) {
  if (status === "completed") return "badge-success";
  if (status === "paused") return "badge-warning";
  if (status === "cancelled") return "badge-neutral";
  if (status === "active") return "badge-primary";
  return "badge-neutral";
}

export function priorityBadge(priority) {
  if (priority === "high") return "badge-warning";
  if (priority === "low") return "badge-neutral";
  return "badge-teal";
}
