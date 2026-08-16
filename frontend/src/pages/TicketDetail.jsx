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

/** Customer-facing view of one ticket: the thread, the status, and the
 *  two actions a requester is allowed — confirm the fix, or reopen. */
export default function TicketDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [ticket, setTicket] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api.ticket(id).then(setTicket).catch(setError);
  }, [id]);

  useEffect(load, [load]);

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

  const isRequester = ticket.requester.id === user?.id;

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
          <dd>{ticket.team?.name || <span className="muted">not routed yet</span>}</dd>
        </div>
        <div>
          <dt>Raised</dt>
          <dd>{new Date(ticket.created_at).toLocaleString()}</dd>
        </div>
      </dl>

      <Banner error={error} />

      {ticket.status === "RESOLVED" && isRequester && (
        <div className="card highlight">
          <h3>Support marked this resolved</h3>
          <p>Did this fix your problem?</p>
          <div className="row">
            <button
              disabled={busy}
              onClick={() => act(() => api.setStatus(ticket.id, "CLOSED"))}
            >
              Yes, close it
            </button>
            <button
              className="secondary"
              disabled={busy}
              onClick={() =>
                act(() => api.setStatus(ticket.id, "REOPENED", "Customer reopened"))
              }
            >
              No, reopen
            </button>
          </div>
        </div>
      )}

      {ticket.status === "CLOSED" && isRequester && (
        <div className="card">
          <p className="muted">This ticket is closed.</p>
          <button
            className="secondary"
            disabled={busy}
            onClick={() =>
              act(() => api.setStatus(ticket.id, "REOPENED", "Customer reopened"))
            }
          >
            Reopen it
          </button>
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
