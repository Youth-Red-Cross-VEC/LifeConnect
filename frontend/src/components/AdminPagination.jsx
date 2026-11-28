export default function AdminPagination({ page, setPage, totalPages, isLoading, error, maxPage }) {
  return <nav aria-label="Record pages" className="page-controls">
    <button type="button" disabled={isLoading || page <= 1} onClick={() => setPage(page - 1)}>Previous page</button>
    <span aria-live="polite">Page {page}{totalPages !== null && page <= totalPages ? ` of ${totalPages}` : ""}</span>
    <button type="button" disabled={isLoading || Boolean(error) || totalPages === null || page >= totalPages || page >= maxPage} onClick={() => setPage(page + 1)}>Next page</button>
  </nav>;
}
