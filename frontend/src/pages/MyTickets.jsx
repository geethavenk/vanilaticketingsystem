import { Link } from "react-router-dom";
import { usePagedTickets } from "../lib/usePagedTickets";
import { Banner, LoadMore, PriorityBadge, StatusBadge } from "../components";

export default function MyTickets() {
  // Explicitly "raised by me" — staff have a separate queue view.
  const {
    items: tickets,
    total,
    error,
    loading,
    loadingMore,
    hasMore,
    loadMore,
  } = usePagedTickets("?raised_by_me=true", "mine");

  if (error) return <Banner error={error} />;
  if (loading) return <p className="muted">Loading…</p>;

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

      <LoadMore
        shown={tickets.length}
        total={total}
        hasMore={hasMore}
        loading={loadingMore}
        onLoadMore={loadMore}
      />
    </div>
  );
}
