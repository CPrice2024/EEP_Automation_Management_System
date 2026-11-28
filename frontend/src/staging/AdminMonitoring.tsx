import { useEffect, useState } from 'react'

type Summary = { total: number; inProgress: number; submitted: number; overdue: number }

export default function AdminMonitoring({ revision }: { revision: number }) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    setSummary(null); setError(false)
    const queries = ['', '&status=IN_PROGRESS', '&status=SUBMITTED_FOR_VERIFICATION', '&overdue=true']
    void Promise.all(queries.map(async query => {
      const response = await fetch(`/api/secure-dispatch/tasks?limit=1${query}`, {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
      })
      if (!response.ok) throw new Error('Task summary unavailable')
      return (await response.json() as { total: number }).total
    })).then(([total, inProgress, submitted, overdue]) => {
      if (!controller.signal.aborted) setSummary({ total, inProgress, submitted, overdue })
    }).catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => controller.abort()
  }, [revision])

  const stats = [
    { label: 'Total tasks', value: summary?.total },
    { label: 'In progress', value: summary?.inProgress },
    { label: 'Submitted for review', value: summary?.submitted },
    { label: 'Overdue', value: summary?.overdue },
  ]
  return <section className="stage2-panel stage2-monitoring" aria-label="Surveying task summary">
    <div className="stage2-section-heading"><div><span className="stage2-eyebrow">SURVEYING OVERSIGHT</span><h2>Surveying task status</h2><p>Monitor recorded task progress and follow up on overdue work.</p></div></div>
    {error ? <p className="stage2-error" role="alert">Task summary could not be loaded. Refresh the page to try again.</p> : <div className="stage2-monitoring-stats">{stats.map(stat => <div key={stat.label}><span>{stat.label}</span><strong>{stat.value == null ? '—' : stat.value.toLocaleString()}</strong></div>)}</div>}
    <p>These are task counts, not overall project completion. Submitted work is not engineering approval.</p>
    <div className="stage2-monitoring-links"><a href="#tasks">View surveyor activity →</a><a href="#administration">Manage IT Support →</a></div>
  </section>
}
