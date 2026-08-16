/** Shared reply box — same for customers and agents (RULES.md: one code path). */
export function ReplyBox({ onSend, busy }) {
  return (
    <form
      className="card"
      onSubmit={(e) => {
        e.preventDefault();
        const form = new FormData(e.target);
        onSend(form, () => e.target.reset());
      }}
    >
      <h3>Reply</h3>
      <textarea name="body" required rows={4} placeholder="Write a message…" />
      <label className="file-label">
        Attach files
        <input type="file" name="files" multiple />
      </label>
      <button type="submit" disabled={busy}>
        {busy ? "Sending…" : "Send reply"}
      </button>
    </form>
  );
}
