import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../context/auth";
import {
  Banner,
  History,
  PriorityBadge,
  ReplyBox,
  StatusBadge,
  Thread,
} from "../components";

// Mirrors the server-side transition map. The server is the authority —
// this only decides which buttons are worth showing.
const NEXT_STATUS = {
  ASSIGNED: ["IN_PROGRESS"],
  IN_PROGRESS: ["RESOLVED"],
  REOPENED: ["IN_PROGRESS"],
};

const PRIORITIES = ["low", "medium", "high", "urgent"];

export default function AdminTicket() {
  const { id } = useParams();
  const { isAdmin } = useAuth();
  const [ticket, setTicket] = useState(null);
  const [reference, setReference] = useState({ categories: [], teams: [], agents: [] });
  const [categoryId, setCategoryId] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .ticket(id)
      .then((t) => {
        setTicket(t);
        // Seed the triage form with the category the customer chose.
        setCategoryId(String(t.category.id));
      })
      .catch(setError);
  }, [id]);

  useEffect(load, [load]);

  useEffect(() => {
    Promise.all([api.categories(), api.teams(), api.agents()])
      .then(([categories, teams, agents]) =>
        setReference({ categories, teams, agents })
      )
      .catch(setError);
  }, []);

  async function act(fn) {
    setBusy(true);
    setError(null);
    try {
      setTicket(await fn());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  if (error && !ticket) return <Banner error={error} />;
  if (!ticket) return <p className="muted">Loading…</p>;

  const needsTriage = ticket.status === "NEW";

  return (
    <div>
      <div className="page-head">
        <h1>
          #{ticket.id} {ticket.subject}
        </h1>
        <StatusBadge status={ticket.status} />
      </div>

      <dl className="facts">
        <div>
          <dt>Requester</dt>
          <dd>
            {ticket.requester.name}
            <div className="muted">{ticket.requester.email}</div>
          </dd>
        </div>
        <div>
          <dt>Category</dt>
          <dd>{ticket.category.name}</dd>
        </div>
        <div>
          <dt>Priority</dt>
          <dd>
            <PriorityBadge priority={ticket.priority} />
          </dd>
        </div>
        <div>
          <dt>Team</dt>
          <dd>{ticket.team?.name || <span className="muted">—</span>}</dd>
        </div>
        <div>
          <dt>Assignee</dt>
          <dd>{ticket.assignee?.name || <span className="muted">unassigned</span>}</dd>
        </div>
      </dl>

      <Banner error={error} />

      {needsTriage && isAdmin && (
        <form
          className="card highlight"
          onSubmit={(e) => {
            e.preventDefault();
            const form = new FormData(e.target);
            act(() =>
              api.triage(ticket.id, {
                category_id: Number(form.get("category_id")),
                priority: form.get("priority"),
                team_id: Number(form.get("team_id")),
              })
            );
          }}
        >
          <h3>Triage this ticket</h3>
          <p className="muted">
            Confirm the category, set a priority, and route it to the team that owns it.
          </p>
          <div className="row">
            <label>
              Category
              {/* Controlled: the options arrive after the first render, and an
                  uncontrolled defaultValue would silently fall back to the
                  first option — i.e. quietly recategorise the ticket. */}
              <select
                name="category_id"
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
              >
                {reference.categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Priority
              <select name="priority" defaultValue="medium">
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Team
              <select name="team_id" required defaultValue="">
                <option value="" disabled>
                  Choose…
                </option>
                {reference.teams.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button type="submit" disabled={busy}>
            {busy ? "Saving…" : "Triage and route"}
          </button>
        </form>
      )}

      {needsTriage && !isAdmin && (
        <div className="card">
          <p className="muted">
            This ticket hasn’t been triaged yet. An admin needs to categorise and route
            it first.
          </p>
        </div>
      )}

      {!needsTriage && (
        <div className="card">
          <h3>Work this ticket</h3>
          <div className="row">
            {isAdmin && (
              <label>
                Assign to
                <select
                  value={ticket.assignee?.id || ""}
                  disabled={busy}
                  onChange={(e) =>
                    act(() => api.assign(ticket.id, Number(e.target.value)))
                  }
                >
                  <option value="" disabled>
                    Choose an agent…
                  </option>
                  {reference.agents.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <div className="row">
            {(NEXT_STATUS[ticket.status] || []).map((next) => (
              <button
                key={next}
                disabled={busy}
                onClick={() => act(() => api.setStatus(ticket.id, next))}
              >
                Mark {next.replace("_", " ").toLowerCase()}
              </button>
            ))}
            {!NEXT_STATUS[ticket.status] && (
              <p className="muted">No further action — waiting on the customer.</p>
            )}
          </div>
        </div>
      )}

      <h2>Conversation</h2>
      <Thread ticket={ticket} />

      <ReplyBox
        busy={busy}
        onSend={(form, reset) =>
          act(async () => {
            const updated = await api.addMessage(ticket.id, form);
            reset();
            return updated;
          })
        }
      />

      <h2>Status history</h2>
      <History history={ticket.history} />
    </div>
  );
}
