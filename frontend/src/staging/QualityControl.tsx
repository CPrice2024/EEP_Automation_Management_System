import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'

type Asset = { id:string; asset_code:string; asset_type:string; substation:string; status:string }
type Page = { total:number; items:Asset[] }

export default function QualityControl() {
  const [status, setStatus] = useState('REVIEW_REQUIRED')
  const [page, setPage] = useState(0)
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    const query = new URLSearchParams({limit:'20', offset:String(page * 20)})
    if (status) query.set('status', status)
    void fetch(`/api/secure-dispatch/assets?${query}`, { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (!response.ok) throw new Error('QC records could not be loaded.')
        return await response.json() as Page
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(reason => { if (!controller.signal.aborted) setError(String(reason.message || reason)) })
    return () => controller.abort()
  }, [status, page])
  return <section className="stage2-panel"><span className="stage2-eyebrow">QUALITY CONTROL</span><h2>Asset QC status</h2>
    <p>QC status is not engineering approval.</p>
    <label>QC status<select value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}><option value="REVIEW_REQUIRED">Requires review</option><option value="PASSED">Passed</option><option value="">All statuses</option></select></label>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !data ? <LoadingSkeleton kind="table" label="Loading QC records" columns={['Asset', 'Type', 'Substation', 'QC status']} /> : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Asset</th><th scope="col">Type</th><th scope="col">Substation</th><th scope="col">QC status</th></tr></thead><tbody>{data.items.map(asset => <tr key={asset.id}><td data-label="Asset">{asset.asset_code}</td><td data-label="Type">{asset.asset_type}</td><td data-label="Substation">{asset.substation}</td><td data-label="QC status">{asset.status.replaceAll('_', ' ')}</td></tr>)}{!data.items.length && <tr><td colSpan={4}>No accessible records match this status.</td></tr>}</tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}-{page * 20 + data.items.length} of {data.total} assets.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div></>}
    <p><a href="#assets">View asset submissions</a> | <a href="#cases">View cases</a></p>
  </section>
}
