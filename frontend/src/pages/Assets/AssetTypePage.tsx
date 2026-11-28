import { useEffect, useState } from 'react'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'

type Substation = { id: string; asset_code: string; substation: string; voltage_kv: number | null; voltage_source?: string; status: string; source_type?: string }
type Page = { total: number; items: Substation[] }

export default function AssetTypePage({ kind }: { kind: 'substation' | 'tower' }) {
  const title = kind === 'tower' ? 'Towers' : 'Substations'
  const singular = kind === 'tower' ? 'tower' : 'substation'
  const [page, setPage] = useState(0)
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    void fetch(`/api/secure-dispatch/assets?asset_type=${kind}&limit=20&offset=${page * 20}`,
      { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
        if (!response.ok) throw new Error(`${title} could not be loaded. Please try again.`)
        return await response.json() as Page
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : `${title} could not be loaded.`) })
    return () => controller.abort()
  }, [page, retry, kind, title])

  return <section className="stage2-panel"><span className="stage2-eyebrow">ASSET MANAGEMENT</span><h2>{title}</h2>
    <p>Read-only records within your access scope. Reference locations are unverified.</p>
    {error ? <div><p className="stage2-error" role="alert">{error}</p><button className="stage2-button-secondary" type="button" onClick={() => setRetry(value => value + 1)}>Try again</button></div>
      : !data ? <LoadingSkeleton kind="table" label={`Loading ${title.toLowerCase()}`} columns={['Asset code', 'Substation', 'Voltage', 'Status', 'Source']} />
      : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Asset code</th><th scope="col">Substation</th><th scope="col">Voltage</th><th scope="col">Status</th><th scope="col">Source</th></tr></thead><tbody>
        {data.items.map(item => <tr key={item.id}><td data-label="Asset code">{item.asset_code}</td><td data-label="Substation">{item.substation || 'Not recorded'}</td><td data-label="Voltage">{item.voltage_kv == null ? 'Not recorded' : `${item.voltage_kv} kV`}{item.voltage_source === 'reference_remarks' && <small> From unverified reference remarks</small>}</td><td data-label="Status">{item.status.replaceAll('_', ' ')}</td><td data-label="Source">{item.source_type === 'ADDIS_UNVERIFIED_REFERENCE' ? 'Addis reference' : 'Submission'}</td></tr>)}
        {!data.items.length && <tr><td colSpan={5}>No accessible {singular} records.</td></tr>}
      </tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} {title.toLowerCase()}.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div></>}
  </section>
}
