import { useEffect, useState } from 'react'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'

type Kind = 'transmission_line' | 'reference_qc' | 'reconciliation'
type RecordItem = { record_id: string; asset_id: string; label: string; detail: string; status: string }
type Page = { total: number; items: RecordItem[] }
const titles: Record<Kind, string> = { transmission_line: 'Transmission lines', reference_qc: 'Reference QC', reconciliation: 'Reconciliation' }

export default function ReferenceReviewPage({ kind }: { kind: Kind }) {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    void fetch(`/api/secure-dispatch/reference-review/${kind}?limit=20&offset=${page * 20}`, { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (response.status === 404 || response.status === 423 || response.status === 503) throw new Error('Sample reference records are unavailable in this preview dataset.')
        if (!response.ok) throw new Error('Records could not be loaded. Please try again.')
        return await response.json() as Page
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Records could not be loaded.') })
    return () => controller.abort()
  }, [kind, page, retry])
  return <section className="stage2-panel"><span className="stage2-eyebrow">REFERENCE REVIEW</span><h2>{titles[kind]}</h2>
    <p>Sample records linked to accessible assets. References and candidate matches are unverified; no automatic approval or merge occurs.</p>
    {error ? <div><p className="stage2-error" role="alert">{error}</p><button className="stage2-button-secondary" type="button" onClick={() => setRetry(value => value + 1)}>Try again</button></div>
      : !data ? <LoadingSkeleton kind="table" label={`Loading ${titles[kind].toLowerCase()}`} columns={['Reference', 'Asset ID', 'Details', 'Status']} />
      : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Reference</th><th scope="col">Asset ID</th><th scope="col">Details</th><th scope="col">Status</th></tr></thead><tbody>
        {data.items.map(item => <tr key={item.record_id}><td data-label="Reference">{item.label}</td><td data-label="Asset ID">{item.asset_id}</td><td data-label="Details">{item.detail}</td><td data-label="Status">{item.status.replaceAll('_', ' ')}</td></tr>)}
        {!data.items.length && <tr><td colSpan={4}>No accessible sample records.</td></tr>}
      </tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} records.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div></>}
  </section>
}
