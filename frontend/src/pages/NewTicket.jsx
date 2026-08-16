import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { Banner } from "../components";

export default function NewTicket() {
  const navigate = useNavigate();
  const [categories, setCategories] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.categories().then(setCategories).catch(setError);
  }, []);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const ticket = await api.createTicket(new FormData(event.target));
      navigate(`/tickets/${ticket.id}`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="narrow">
      <h1>Raise a ticket</h1>
      <Banner error={error} />
      <form className="card" onSubmit={onSubmit}>
        <label>
          What is this about?
          <select name="category_id" required defaultValue="">
            <option value="" disabled>
              Choose a category…
            </option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Subject
          <input name="subject" required maxLength={255} />
        </label>
        <label>
          Describe the problem
          <textarea name="body" required rows={6} />
        </label>
        <label className="file-label">
          Attach a screenshot or file (optional)
          <input type="file" name="files" multiple />
        </label>
        <button type="submit" disabled={busy}>
          {busy ? "Submitting…" : "Submit ticket"}
        </button>
      </form>
      <p className="muted">
        A member of our support team will review and route your ticket.
      </p>
    </div>
  );
}
