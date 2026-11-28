import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'

type Summary = { cases:number; surveyors:number; assets:number; review:number; tasks:number; progress:number; overdue:number }
const sources = [
  '/api/secure-dispatch/cases?limit=1', '/api/secure-dispatch/surveyors?limit=1',
  '/api/secure-dispatch/assets?limit=1', '/api/secure-dispatch/assets?limit=1&status=REVIEW_REQUIRED',
  '/api/secure-dispatch/tasks?limit=1', '/api/secure-dispatch/tasks?limit=1&status=IN_PROGRESS',
  '/api/secure-dispatch/tasks?limit=1&overdue=true',
]

export default function Reports() {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setSummary(null); setError('')
    void Promise.all(sources.map(async url => {
      const response = await fetch(url, {credentials:'same-origin', cache:'no-store', signal:controller.signal})
      if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
      if (!response.ok) throw new Error('Report could not be loaded. Please try again.')
      const body = await response.json() as {total:number}
      if (!Number.isSafeInteger(body.total) || body.total < 0) throw new Error('Report data is unavailable.')
      return body.total
    })).then(([cases, surveyors, assets, review, tasks, progress, overdue]) => {
      if (!controller.signal.aborted) setSummary({cases, surveyors, assets, review, tasks, progress, overdue})
    }).catch(reason => { if (!controller.signal.aborted) setError(String(reason.message || reason)) })
    return () => controller.abort()
  }, [refresh])
  const rows = summary ? [
    ['Cases', summary.cases], ['Surveyors', summary.surveyors], ['Case-linked assets', summary.assets],
    ['Assets requiring QC review', summary.review], ['Tasks', summary.tasks],
    ['Tasks in progress', summary.progress], ['Overdue tasks', summary.overdue],
  ] as const : []
  function downloadSummary() {
    if (!summary) return
    const lines = [
      ['Report', 'Sample workspace summary'],
      ['Generated UTC', new Date().toISOString()],
      ['Notice', 'Sample data; not engineering approval'],
      ['Measure', 'Count'],
      ...rows.map(([label, count]) => [label, String(count)]),
    ]
    const csv = lines.map(row => row.map(value => `"${value.replaceAll('"', '""')}"`).join(',')).join('\r\n')
    const url = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url; link.download = 'sample-workspace-summary.csv'; document.body.appendChild(link); link.click(); link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <section className="stage2-panel"><div className="stage2-title"><div><span className="stage2-eyebrow">REPORTS</span><h2>Workspace summary</h2><p>Counts for records available to your account.</p></div><button className="stage2-button-secondary" type="button" onClick={() => setRefresh(value => value + 1)}>Refresh</button></div>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !summary ? <LoadingSkeleton kind="table" label="Loading report" columns={['Measure', 'Count']} /> : <div className="stage2-table-scroll"><table><thead><tr><th scope="col">Measure</th><th scope="col">Count</th></tr></thead><tbody>{rows.map(([label, count]) => <tr key={label}><td data-label="Measure">{label}</td><td data-label="Count">{count.toLocaleString()}</td></tr>)}</tbody></table></div>}
    <button className="stage2-button-secondary" type="button" disabled={!summary} onClick={downloadSummary}>Download sample summary (CSV)</button>
    <p>Counts may change while loading. Overdue tasks may overlap other statuses; QC status is not engineering acceptance.</p><p>Sample data; not an engineering report.</p>
  </section>
}
