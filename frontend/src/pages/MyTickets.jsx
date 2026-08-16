import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Banner, PriorityBadge, StatusBadge } from "../components";

export default function MyTickets() {
  const [tickets, setTickets] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    // Explicitly "raised by me" — staff have a separate queue view.
    api.tickets("?raised_by_me=true").then(setTickets).catch(setError);
  }, []);

  if (error) return <Banner error={error} />;
  if (!tickets) return <p className="muted">Loading…</p>;

  return (
    <div>
      <div className="page-head">
        <h1>My tickets</h1>
        <Link className="button" to="/tickets/new">
          Raise a ticket
        </Link>
      </div>

      {tickets.length === 0 ? (
        <p className="muted">
          You haven’t raised any tickets yet.{" "}
          <Link to="/tickets/new">Raise your first one</Link>.
        </p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Subject</th>
              <th>Category</th>
              <th>Status</th>
              <th>Priority</th>
              <th>Updated</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((t) => (
              <tr key={t.id}>
                <td>{t.id}</td>
                <td>
                  <Link to={`/tickets/${t.id}`}>{t.subject}</Link>
                </td>
                <td>{t.category.name}</td>
                <td>
                  <StatusBadge status={t.status} />
                </td>
                <td>
                  <PriorityBadge priority={t.priority} />
                </td>
                <td className="muted">{new Date(t.updated_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
