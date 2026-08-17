import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export const PAGE_SIZE = 25;

/**
 * Load one page of tickets at a time, appending as the user asks for more.
 *
 * `key` identifies what is being listed (the queue tab, say). Changing it
 * starts a fresh list rather than appending to the previous one, and a slow
 * response for an old key is discarded so it can't paint over the new list.
 *
 * Both the current offset and the loading flags are *derived* by comparing
 * what has arrived against what was asked for — nothing is set synchronously
 * inside an effect, which would cause cascading renders.
 */
export function usePagedTickets(query, key) {
  // What the user has asked for.
  const [request, setRequest] = useState({ key, offset: 0 });
  // What has come back.
  const [loaded, setLoaded] = useState(null);
  const [error, setError] = useState(null);
  const [reloadToken, setReloadToken] = useState(0);

  // A new key means page one, without an effect to reset it.
  const offset = request.key === key ? request.offset : 0;

  useEffect(() => {
    let cancelled = false;
    const separator = query.includes("?") ? "&" : "?";

    api
      .tickets(`${query}${separator}limit=${PAGE_SIZE}&offset=${offset}`)
      .then(({ items, total }) => {
        if (cancelled) return;
        setError(null);
        setLoaded((prev) =>
          offset > 0 && prev?.key === key && prev?.token === reloadToken
            ? {
                key,
                token: reloadToken,
                offset,
                items: [...prev.items, ...items],
                total,
              }
            : { key, token: reloadToken, offset, items, total }
        );
      })
      .catch((err) => !cancelled && setError(err));

    return () => {
      cancelled = true;
    };
  }, [query, key, offset, reloadToken]);

  const fresh = loaded?.key === key && loaded?.token === reloadToken;
  const items = fresh ? loaded.items : [];
  const total = fresh ? loaded.total : 0;

  return {
    items,
    total,
    error,
    // No data for this list yet.
    loading: !fresh && !error,
    // Have a page, waiting on the next one.
    loadingMore: fresh && loaded.offset < offset,
    hasMore: fresh && items.length < total,
    loadMore: useCallback(
      () => setRequest({ key, offset: offset + PAGE_SIZE }),
      [key, offset]
    ),
    refresh: useCallback(() => {
      setRequest({ key, offset: 0 });
      setReloadToken((n) => n + 1);
    }, [key]),
  };
}
