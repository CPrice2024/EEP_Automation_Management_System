import { useEffect, useState } from 'react'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import { request } from '../../services/api'
import { loadAssetPages } from './gisMapData'

type Submission = { id: string; asset_code: string; substation: string; status: string; linked_reference_id: string | null }
type Reference = { id: string; asset_code: string; substation: string; source_type?: string }
type Page = { items: Submission[]; total: number }

export default function SurveyReconciliation({ csrf }: { csrf: string }) {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<Page | null>(null)
  const [references, setReferences] = useState<Reference[]>([])
  const [selected, setSelected] = useState<Record<string, string>>({})
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    const get = async <T,>(url: string): Promise<T> => {
      const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      if (!response.ok) throw new Error('Reconciliation data could not be loaded.')
      return await response.json() as T
    }
    void Promise.all([
      get<Page>(`/api/secure-dispatch/survey-reconciliation?limit=20&offset=${page * 20}`),
      loadAssetPages<Reference>((offset, limit) => get(`/api/secure-dispatch/assets?asset_type=substation&limit=${limit}&offset=${offset}`)),
    ]).then(([submissions, assets]) => {
      if (!controller.signal.aborted) {
        if (assets.total > assets.items.length) throw new Error('The reference list is incomplete; try again or contact an administrator.')
        setReferences(assets.items.filter(item => item.source_type === 'ADDIS_UNVERIFIED_REFERENCE'))
        setData(submissions)
        setSelected(Object.fromEntries(submissions.items.map(item => [item.id, item.linked_reference_id || ''])))
      }
    }).catch(reason => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Reconciliation data could not be loaded.') })
    return () => controller.abort()
  }, [page, revision])

  async function save(submission: Submission) {
    const referenceId = selected[submission.id]
    if (!referenceId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await request('/api/secure-dispatch/survey-reconciliation', { method: 'POST', csrf, body: { submission_id: submission.id, reference_id: referenceId } })
      setNotice('Reference link saved. Engineering verification is still required.')
      setRevision(value => value + 1)
    } catch { setError('The link could not be saved. Check your access and try again.') }
    finally { setBusy(false) }
  }

  return <section className="stage2-panel"><span className="stage2-eyebrow">SURVEY123</span><h2>Match survey submissions</h2>
    <p>Choose the reference substation for each submission. A saved link does not verify either record.</p>
    {error && <p className="stage2-error" role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {!data && !error ? <LoadingSkeleton kind="table" label="Loading survey submissions" columns={['Submission', 'Reference', 'Action']} /> : data && <>
      <div className="stage2-table-scroll"><table><thead><tr><th>Survey submission</th><th>Reference substation</th><th>Action</th></tr></thead><tbody>
        {data.items.map(item => <tr key={item.id}><td data-label="Survey submission"><strong>{item.substation || 'Unnamed substation'}</strong><small>{item.asset_code} · {item.status.replaceAll('_', ' ')}</small></td><td data-label="Reference substation"><select aria-label={`Reference for ${item.asset_code}`} value={selected[item.id] || ''} onChange={event => setSelected(current => ({ ...current, [item.id]: event.target.value }))}><option value="">Choose a reference</option>{references.map(ref => <option key={ref.id} value={ref.id}>{ref.asset_code} · {ref.substation}</option>)}</select></td><td data-label="Action"><button type="button" disabled={busy || !selected[item.id] || selected[item.id] === item.linked_reference_id} onClick={() => void save(item)}>{item.linked_reference_id ? 'Update link' : 'Save link'}</button></td></tr>)}
        {!data.items.length && <tr><td colSpan={3}>No Survey123 substation submissions.</td></tr>}
      </tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} submissions.</p><div className="stage2-actions"><button type="button" disabled={page === 0 || busy} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total || busy} onClick={() => setPage(value => value + 1)}>Next</button></div>
    </>}
  </section>
}
