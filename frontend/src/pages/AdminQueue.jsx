import { useState } from "react";
import { Link } from "react-router-dom";
import { usePagedTickets } from "../lib/usePagedTickets";
import { useAuth } from "../context/auth";
import { Banner, LoadMore, PriorityBadge, StatusBadge } from "../components";

const TABS = [
  { key: "untriaged", label: "Needs triage", query: "?untriaged=true" },
  { key: "mine", label: "Assigned to me", query: "?mine=true" },
  { key: "all", label: "All tickets", query: "" },
];

export default function AdminQueue() {
  const { isAdmin } = useAuth();
  const [tab, setTab] = useState(isAdmin ? "untriaged" : "mine");

  // Keyed on the tab: switching starts a fresh list, and a slow response for
  // the previous tab is discarded rather than painting over the current one.
  const {
    items: tickets,
    total,
    error,
    loading,
    loadingMore,
    hasMore,
    loadMore,
    refresh,
  } = usePagedTickets(TABS.find((t) => t.key === tab).query, tab);

  return (
    <div>
      <div className="page-head">
        <h1>Support queue</h1>
        <button className="secondary" onClick={refresh}>
          Refresh
        </button>
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.key}
            className={t.key === tab ? "tab active" : "tab"}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <Banner error={error} />

      {loading ? (
        <p className="muted">Loading…</p>
      ) : tickets.length === 0 ? (
        <p className="muted">Nothing here.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Subject</th>
              <th>Requester</th>
              <th>Category</th>
              <th>Status</th>
              <th>Priority</th>
              <th>Team</th>
              <th>Assignee</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((t) => (
              <tr key={t.id}>
                <td>{t.id}</td>
                <td>
                  <Link to={`/admin/tickets/${t.id}`}>{t.subject}</Link>
                </td>
                <td>{t.requester.name}</td>
                <td>{t.category.name}</td>
                <td>
                  <StatusBadge status={t.status} />
                </td>
                <td>
                  <PriorityBadge priority={t.priority} />
                </td>
                <td>{t.team?.name || <span className="muted">—</span>}</td>
                <td>{t.assignee?.name || <span className="muted">—</span>}</td>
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
