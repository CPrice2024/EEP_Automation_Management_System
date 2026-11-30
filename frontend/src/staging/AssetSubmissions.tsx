import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'

type Asset = { id: string; asset_code: string; asset_type: string; substation: string; bay_code: string | null; status: string; source_type?: string; reference_match?: { id: string; asset_code: string; substation: string } | null }
type AssetPage = { total: number; items: Asset[] }

export default function AssetSubmissions() {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<AssetPage | null>(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    void fetch(`/api/secure-dispatch/assets?limit=20&offset=${page * 20}`, { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (!response.ok) throw new Error('Assets could not be loaded. Try again or contact your administrator.')
        return await response.json() as AssetPage
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(reason => { if (!controller.signal.aborted) setError(String(reason.message || reason)) })
    return () => controller.abort()
  }, [page, revision])
  return <section className="stage2-panel"><span className="stage2-eyebrow">ASSET MANAGEMENT</span><h2>Asset submissions</h2><button className="stage2-button-secondary" type="button" onClick={() => setRevision(value => value + 1)}>Refresh</button>
    <p>Read-only assets. IT Support sees case-linked assets within its scope.</p>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !data ? <LoadingSkeleton kind="table" label="Loading assets" columns={['Asset code', 'Type', 'Substation', 'Bay', 'QC status']} /> : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Asset code</th><th scope="col">Type</th><th scope="col">Substation</th><th scope="col">Bay</th><th scope="col">QC status</th></tr></thead><tbody>{data.items.map(asset => <tr key={asset.id}><td data-label="Asset code">{asset.asset_code}</td><td data-label="Type">{asset.asset_type}</td><td data-label="Substation">{asset.substation}{asset.source_type === 'SURVEY123' && asset.reference_match !== undefined && <><br /><small>{asset.reference_match ? `Reference match: ${asset.reference_match.substation} (${asset.reference_match.asset_code})` : 'No unique accessible reference match'}</small></>}</td><td data-label="Bay">{asset.bay_code || 'Not recorded'}</td><td data-label="QC status">{asset.status}</td></tr>)}{!data.items.length && <tr><td colSpan={5}>No accessible assets.</td></tr>}</tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} assets.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div></>}
  </section>
}
