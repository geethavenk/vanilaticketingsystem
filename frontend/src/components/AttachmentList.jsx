import { downloadAttachment } from "../lib/api";

/** Attachments are fetched with the auth header, never linked directly —
 *  the API re-checks ticket ownership on every download. */
export function AttachmentList({ ticketId, attachments }) {
  if (!attachments?.length) return null;
  return (
    <ul className="attachments">
      {attachments.map((a) => (
        <li key={a.id}>
          <button
            type="button"
            className="link"
            onClick={() => downloadAttachment(ticketId, a)}
          >
            📎 {a.filename}
          </button>
          <span className="muted"> ({Math.ceil(a.size_bytes / 1024)} KB)</span>
        </li>
      ))}
    </ul>
  );
}
