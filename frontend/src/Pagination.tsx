type Props = { page: number; pages: number; total: number; onChange: (page: number) => void }

export default function Pagination({ page, pages, total, onChange }: Props) {
  return <nav className="register-pagination" aria-label="Results pages">
    <span>{total} {total === 1 ? 'result' : 'results'} · Page {page} of {pages}</span>
    <button type="button" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</button>
    <button type="button" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</button>
  </nav>
}
