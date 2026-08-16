import { StatusBadge } from "./Badges";

/** The audit trail — who moved the ticket, when, and why. */
export function History({ history }) {
  if (!history?.length) return <p className="muted">No changes yet.</p>;
  return (
    <ol className="history">
      {history.map((h) => (
        <li key={h.id}>
          <StatusBadge status={h.to_status} />
          <span className="muted">
            by {h.actor.name} · {new Date(h.changed_at).toLocaleString()}
            {h.note ? ` · ${h.note}` : ""}
          </span>
        </li>
      ))}
    </ol>
  );
}
