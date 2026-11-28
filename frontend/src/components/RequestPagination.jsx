export default function RequestPagination({ page, previous, next, hasNext, isLoading, error, maxPage }) {
  return <nav aria-label="Request pages" className="page-controls">
    <button type="button" disabled={isLoading || page === 1} onClick={previous}>Previous page</button>
    <span aria-live="polite">Page {page}</span>
    <button type="button" disabled={isLoading || Boolean(error) || !hasNext || page >= maxPage} onClick={next}>Next page</button>
  </nav>;
}
