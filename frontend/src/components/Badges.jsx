export const STATUS_LABELS = {
  NEW: "New",
  TRIAGED: "Triaged",
  ASSIGNED: "Assigned",
  IN_PROGRESS: "In progress",
  RESOLVED: "Resolved",
  CLOSED: "Closed",
  REOPENED: "Reopened",
};

export function StatusBadge({ status }) {
  return (
    <span className={`badge status-${status}`}>{STATUS_LABELS[status] || status}</span>
  );
}

export function PriorityBadge({ priority }) {
  if (!priority) return <span className="badge badge-muted">unset</span>;
  return <span className={`badge priority-${priority}`}>{priority}</span>;
}
