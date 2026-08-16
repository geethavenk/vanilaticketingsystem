import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../context/auth";
import { Banner, PriorityBadge, StatusBadge } from "../components";

const TABS = [
  { key: "untriaged", label: "Needs triage", query: "?untriaged=true" },
  { key: "mine", label: "Assigned to me", query: "?mine=true" },
  { key: "all", label: "All tickets", query: "" },
];

export default function AdminQueue() {
  const { isAdmin } = useAuth();
  const [tab, setTab] = useState(isAdmin ? "untriaged" : "mine");
  // Data is tagged with the tab it belongs to, so switching tabs shows the
  // loading state without a synchronous reset — and a slow response for the
  // previous tab can't paint over the current one.
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const query = TABS.find((t) => t.key === tab).query;
    api
      .tickets(query)
      .then((tickets) => !cancelled && setData({ tab, tickets }))
      .catch((err) => !cancelled && setError(err));
    return () => {
      cancelled = true;
    };
  }, [tab, reloadToken]);

  const tickets = data?.tab === tab ? data.tickets : null;
  const refresh = useCallback(() => setReloadToken((n) => n + 1), []);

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

      {!tickets ? (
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
    </div>
  );
}
