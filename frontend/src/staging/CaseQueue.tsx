import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'
import CaseHistory from './CaseHistory'

type Case = { case_id:string; title:string; category:string; priority:string; status:string; rule_code:string }
type Page = { total:number; items:Case[] }

export default function CaseQueue() {
  const [category, setCategory] = useState('')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    const params = new URLSearchParams({ limit:'20', offset:String(page * 20) })
    if (category) params.set('category', category)
    void fetch(`/api/secure-dispatch/cases?${params}`, { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (!response.ok) throw new Error('Case queue could not be loaded.')
        return await response.json() as Page
      }).then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(reason => { if (!controller.signal.aborted) setError(String(reason.message || reason)) })
    return () => controller.abort()
  }, [category, page])
  return <section className="stage2-panel"><span className="stage2-eyebrow">QUALITY CONTROL</span><h2>QC case queue</h2>
    <p>Review existing cases in your permitted scope. This queue does not generate new findings or automatically assign surveyors.</p>
    <label>Case category<select value={category} onChange={event => { setCategory(event.target.value); setPage(0); setSelected(null) }}><option value="">All categories</option><option value="FIELD_REVISIT">Field revisit</option><option value="DESK_REVIEW">Desk review</option><option value="REFERENCE_REVIEW">Reference review</option></select></label>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !data ? <LoadingSkeleton kind="table" label="Loading cases" columns={['Case', 'Rule', 'Category', 'Priority', 'Status', 'History']} /> : <><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Case</th><th scope="col">Rule</th><th scope="col">Category</th><th scope="col">Priority</th><th scope="col">Status</th><th scope="col">History</th></tr></thead><tbody>{data.items.map(item => <tr key={item.case_id}><td data-label="Case">{item.title}</td><td data-label="Rule">{item.rule_code || 'Not recorded'}</td><td data-label="Category">{item.category.replaceAll('_',' ')}</td><td data-label="Priority">{item.priority}</td><td data-label="Status">{item.status}</td><td data-label="History"><button type="button" className="stage2-button-secondary" onClick={() => setSelected(item.case_id)}>View history</button></td></tr>)}{!data.items.length && <tr><td colSpan={6}>No accessible cases match this category.</td></tr>}</tbody></table></div><p>Showing {data.items.length ? page * 20 + 1 : 0}-{page * 20 + data.items.length} of {data.total} cases.</p><div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => { setPage(value => value - 1); setSelected(null) }}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => { setPage(value => value + 1); setSelected(null) }}>Next</button></div>{selected && <CaseHistory key={selected} caseId={selected} onClose={() => setSelected(null)} />}</>}
    <p>Case status is not engineering acceptance. Historical actor names may be unverified.</p>
  </section>
}
