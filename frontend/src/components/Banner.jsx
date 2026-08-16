/** Error/notice strip. Accepts an Error, a string, or children. */
export function Banner({ error, children }) {
  const message = error?.message || error || children;
  if (!message) return null;
  return <div className="banner">{message}</div>;
}
