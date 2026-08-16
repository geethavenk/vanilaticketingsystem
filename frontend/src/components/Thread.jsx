import { AttachmentList } from "./AttachmentList";

/** The ticket conversation. Identical for the customer and the agent. */
export function Thread({ ticket }) {
  return (
    <div className="thread">
      {ticket.messages.map((m) => (
        <div key={m.id} className="message">
          <div className="message-head">
            <strong>{m.sender.name}</strong>
            <span className="muted">{m.sender.role}</span>
            <span className="muted">{new Date(m.created_at).toLocaleString()}</span>
          </div>
          <p>{m.body}</p>
          <AttachmentList ticketId={ticket.id} attachments={m.attachments} />
        </div>
      ))}
    </div>
  );
}
