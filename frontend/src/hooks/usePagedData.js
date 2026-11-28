import { useCallback, useState } from "react";
import { useApiData } from "./useApiData";
import { LoadError } from "../services/unwrap";
import { errorText } from "../services/requests";

// Existing admin collections expose either page/page_size or limit/offset.
export function usePagedData(fetchPage, { offsetBased = false, itemsKey = "items" } = {}) {
  const [page, setCurrentPage] = useState(1);
  const [filterKey, setFilterKey] = useState("{}");
  const load = useCallback(async (signal) => {
    const result = await fetchPage({ ...JSON.parse(filterKey), ...(offsetBased
      ? { limit: 25, offset: (page - 1) * 25 } : { page, page_size: 25 }) }, signal);
    if (!Array.isArray(result?.[itemsKey]) || !Number.isFinite(result.total)) {
      throw new LoadError(errorText(result, "Unable to load records."));
    }
    return { items: result[itemsKey], total: result.total };
  }, [fetchPage, filterKey, page, offsetBased, itemsKey]);
  const state = useApiData(load, { initial: { items: [], total: 0 }, errorMessage: "Unable to load records. Please retry." });
  const setPage = next => setCurrentPage(next);
  const search = values => {
    const nextKey = JSON.stringify(Object.fromEntries(Object.entries(values).sort(([a], [b]) => a.localeCompare(b))));
    if (nextKey === filterKey && page === 1) {
      if (state.error) state.reload();
      return;
    }
    setCurrentPage(1);
    setFilterKey(nextKey);
  };
  const refreshAfterRemoval = () => {
    if (state.data.items.length === 1 && page > 1) setPage(page - 1);
    else state.reload();
  };
  return { ...state, page, setPage, search, refreshAfterRemoval,
    totalPages: state.isLoading || state.error ? null : Math.max(1, Math.ceil(state.data.total / 25)),
    maxPage: offsetBased ? 40001 : 100000 };
}
