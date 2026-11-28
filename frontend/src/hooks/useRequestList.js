import { useCallback, useState } from "react";
import { useApiData } from "./useApiData";
import { unwrapList } from "../services/unwrap";

export const REQUEST_PAGE_SIZE = 25;

export function useRequestList(fetchPage, offsetBased = false) {
  const [page, setPage] = useState(1);
  const load = useCallback(async (signal) => unwrapList(await fetchPage(offsetBased
      ? { limit: REQUEST_PAGE_SIZE, offset: (page - 1) * REQUEST_PAGE_SIZE }
      : { page, page_size: REQUEST_PAGE_SIZE }, signal), "Unable to load requests."), [fetchPage, page, offsetBased]);
  const state = useApiData(load, { initial: [], errorMessage: "Unable to load requests. Please retry." });
  function refreshAfterRemoval() {
    if (state.data.length === 1 && page > 1) setPage(page - 1);
    else state.reload();
  }
  return { ...state, page, previous: () => setPage(Math.max(1, page - 1)),
    next: () => setPage(page + 1), refreshAfterRemoval,
    hasNext: state.data.length === REQUEST_PAGE_SIZE, maxPage: offsetBased ? 40001 : 100000 };
}
