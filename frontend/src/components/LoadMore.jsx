/** "Showing 25 of 312" plus the button to fetch the next page. */
export function LoadMore({ shown, total, hasMore, loading, onLoadMore }) {
  if (!total) return null;
  return (
    <div className="load-more">
      <span className="muted">
        Showing {shown} of {total}
      </span>
      {hasMore && (
        <button className="secondary" disabled={loading} onClick={onLoadMore}>
          {loading ? "Loading…" : "Load more"}
        </button>
      )}
    </div>
  );
}
