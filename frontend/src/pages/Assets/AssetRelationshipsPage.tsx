import { useEffect, useState } from 'react'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'

type Relationship = { relationship_guid: string; from_asset_guid: string; to_asset_guid: string; relationship_type: string; verification_status: string }
type Page = { total: number; items: Relationship[] }

export default function AssetRelationshipsPage() {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    void fetch(`/api/secure-dispatch/asset-relationships?limit=20&offset=${page * 20}`, { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (response.status === 404 || response.status === 423 || response.status === 503) throw new Error('Relationships are not available in this preview dataset.')
        if (!response.ok) throw new Error('Relationships could not be loaded. Please try again.')
        return await response.json() as Page
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Relationships could not be loaded.') })
    return () => controller.abort()
  }, [page, retry])
  return <section className="stage2-panel"><span className="stage2-eyebrow">ASSET MANAGEMENT</span><h2>Asset relationships</h2>
    <p>Read-only sample relationships. Links are unverified and are not engineering approval.</p>
    {error ? <div><p className="stage2-error" role="alert">{error}</p><button className="stage2-button-secondary" type="button" onClick={() => setRetry(value => value + 1)}>Try again</button></div>
      : !data ? <LoadingSkeleton kind="table" label="Loading asset relationships" columns={['From asset ID', 'To asset ID', 'Relationship', 'Status']} />
      : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">From asset ID</th><th scope="col">To asset ID</th><th scope="col">Relationship</th><th scope="col">Status</th></tr></thead><tbody>
        {data.items.map(item => <tr key={item.relationship_guid}><td data-label="From asset ID">{item.from_asset_guid}</td><td data-label="To asset ID">{item.to_asset_guid}</td><td data-label="Relationship">{item.relationship_type.replaceAll('_', ' ')}</td><td data-label="Status">{item.verification_status.replaceAll('_', ' ')}</td></tr>)}
        {!data.items.length && <tr><td colSpan={4}>No accessible relationships.</td></tr>}
      </tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} relationships.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div></>}
  </section>
}
