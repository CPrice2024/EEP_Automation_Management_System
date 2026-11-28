import { useEffect, useState } from 'react'
import { Activity, AlertCircle, ArrowRight, ClipboardList, Database, UsersRound } from 'lucide-react'

type Summary = { assets: number; review: number; tasks: number; progress: number; submitted: number; overdue: number }
type Props = { enabled: boolean; revision: number; cases: number | null; surveyors: number | null; onRefresh: () => void; loading: boolean }

const sources = [
  '/api/secure-dispatch/assets?limit=1', '/api/secure-dispatch/assets?limit=1&status=REVIEW_REQUIRED',
  '/api/secure-dispatch/tasks?limit=1', '/api/secure-dispatch/tasks?limit=1&status=IN_PROGRESS',
  '/api/secure-dispatch/tasks?limit=1&status=SUBMITTED_FOR_VERIFICATION', '/api/secure-dispatch/tasks?limit=1&overdue=true',
]
const format = (value: number | null | undefined) => value == null ? '—' : value.toLocaleString()

export default function OverviewInsights({ enabled, revision, cases, surveyors, onRefresh, loading }: Props) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    setSummary(null); setError('')
    void Promise.all(sources.map(async url => {
      const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
      if (!response.ok) throw new Error('Overview metrics could not be loaded. Please refresh.')
      const body = await response.json() as { total: number }
      if (!Number.isSafeInteger(body.total) || body.total < 0) throw new Error('Overview metrics are unavailable.')
      return body.total
    })).then(([assets, review, tasks, progress, submitted, overdue]) => {
      if (!controller.signal.aborted) setSummary({ assets, review, tasks, progress, submitted, overdue })
    }).catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Overview metrics are unavailable.') })
    return () => controller.abort()
  }, [enabled, revision])

  const cards = [
    { label: 'Accessible cases', value: cases, icon: ClipboardList, tone: 'blue', href: '#cases' },
    { label: 'Surveyors', value: surveyors, icon: UsersRound, tone: 'teal', href: '#surveyors' },
    { label: 'Accessible assets', value: summary?.assets, icon: Database, tone: 'violet', href: '#assets' },
    { label: 'Tasks', value: summary?.tasks, icon: Activity, tone: 'amber', href: '#tasks' },
  ]
  const bars = [
    { label: 'In progress', count: summary?.progress, className: 'progress' },
    { label: 'Submitted for review', count: summary?.submitted, className: 'submitted' },
  ]
  const consistentTasks = !!summary && summary.progress + summary.submitted <= summary.tasks
  const otherTasks = summary && consistentTasks ? summary.tasks - summary.progress - summary.submitted : null
  const progressAngle = summary && summary.tasks > 0 && consistentTasks ? summary.progress / summary.tasks * 100 : 0
  const submittedAngle = summary && summary.tasks > 0 && consistentTasks ? (summary.progress + summary.submitted) / summary.tasks * 100 : 0
  const reviewPercent = summary && summary.assets > 0 && summary.review <= summary.assets ? Math.round(summary.review / summary.assets * 100) : null
  return <>
    <div className="overview-metrics-heading"><div><span className="stage2-eyebrow">WORKSPACE SNAPSHOT</span><h2>At a glance</h2></div><button type="button" className="stage2-button-secondary" disabled={loading} onClick={onRefresh}>Refresh overview</button></div>
    {error && <p className="stage2-error" role="alert">{error}</p>}
    {!summary && !error && <p className="overview-loading" role="status">Loading overview metrics…</p>}
    <div className="overview-kpi-grid">{cards.map(({ label, value, icon: Icon, tone, href }) => <a href={href} className="overview-kpi" key={label}>
      <span className={`overview-kpi-icon ${tone}`}><Icon size={19} aria-hidden="true" /></span><span className="overview-kpi-label">{label}</span><strong>{format(value)}</strong><ArrowRight className="overview-kpi-arrow" size={16} aria-hidden="true" />
    </a>)}</div>
    <div className="overview-analysis-grid">
      <section className="overview-analysis-card"><div className="overview-card-heading"><div><span className="stage2-eyebrow">FIELD OPERATIONS</span><h2>Task status</h2></div><a href="#tasks">View tasks <ArrowRight size={14} aria-hidden="true" /></a></div>
        {summary && consistentTasks && summary.tasks > 0 && <div className="overview-chart-layout"><div className="overview-donut" role="img" aria-label={`${summary.tasks} total tasks: ${summary.progress} in progress, ${summary.submitted} submitted for review, ${otherTasks} in other statuses`} style={{ background: `conic-gradient(#006d92 0% ${progressAngle}%, #9aa0a5 ${progressAngle}% ${submittedAngle}%, #d6dade ${submittedAngle}% 100%)` }}><div><strong>{format(summary.tasks)}</strong><span>total tasks</span></div></div><div className="overview-chart-legend"><div><i className="progress" />In progress <strong>{format(summary.progress)}</strong></div><div><i className="submitted" />Submitted <strong>{format(summary.submitted)}</strong></div><div><i className="other" />Other statuses <strong>{format(otherTasks)}</strong></div></div></div>}
        {summary && !consistentTasks && <p className="overview-note">Counts changed during loading. Refresh to update the chart.</p>}
        <div className="overview-bar-list">{bars.map(item => <div className="overview-bar-row" key={item.label}><div><span>{item.label}</span><strong>{format(item.count)}</strong></div><div className="overview-bar-track" aria-hidden="true"><span className={item.className} style={{ width: summary && summary.tasks > 0 && consistentTasks && item.count != null ? `${item.count / summary.tasks * 100}%` : '0%' }} /></div></div>)}</div>
        {summary?.tasks === 0 && <p className="overview-empty">No tasks are available yet.</p>}
        <p className="overview-note">Submitted ≠ engineering approval.</p>
      </section>
      <section className="overview-analysis-card"><div className="overview-card-heading"><div><span className="stage2-eyebrow">NEEDS ATTENTION</span><h2>Follow-up</h2></div><AlertCircle size={19} aria-hidden="true" /></div>
        <a className="overview-attention" href="#tasks"><span className="overview-attention-icon amber"><Activity size={18} aria-hidden="true" /></span><span><strong>Overdue tasks</strong></span><b>{format(summary?.overdue)}</b></a>
        <a className="overview-attention" href="#qc"><span className="overview-attention-icon violet"><AlertCircle size={18} aria-hidden="true" /></span><span><strong>Assets requiring QC review</strong></span><b>{format(summary?.review)}</b></a>
        <div className="overview-qc-progress"><div><span>QC review required</span><strong>{reviewPercent == null ? '—' : `${reviewPercent}%`}</strong></div><div className="overview-bar-track" aria-hidden="true"><span className="review" style={{ width: `${reviewPercent ?? 0}%` }} /></div><small>{format(summary?.review)} of {format(summary?.assets)} assets</small></div>
        <p className="overview-note">QC status is not structural verification.</p>
      </section>
    </div>
  </>
}
