import { useEffect, useState } from 'react'

type Totals = { total: number; assigned: number; inProgress: number; submitted: number; overdue: number }

export default function ResponseMonitoring({ revision }: { revision: number }) {
  const [totals, setTotals] = useState<Totals | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    setTotals(null); setError(false)
    const filters = ['', '&status=ASSIGNED', '&status=IN_PROGRESS', '&status=SUBMITTED_FOR_VERIFICATION', '&overdue=true']
    void Promise.all(filters.map(async filter => {
      const response = await fetch(`/api/secure-dispatch/tasks?limit=1${filter}`, {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
      })
      if (!response.ok) throw new Error('Tasks unavailable')
      return (await response.json() as { total: number }).total
    })).then(([total, assigned, inProgress, submitted, overdue]) => {
      if (!controller.signal.aborted) setTotals({ total, assigned, inProgress, submitted, overdue })
    }).catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => controller.abort()
  }, [revision])
  const rows = [
    ['All tasks', totals?.total], ['Assigned', totals?.assigned],
    ['In progress', totals?.inProgress], ['Submitted for review', totals?.submitted],
    ['Overdue', totals?.overdue],
  ] as const
  return <section className="stage2-panel"><span className="stage2-eyebrow">FIELD OPERATIONS</span><h2>Response monitoring</h2>
    <p>Task progress for the cases and surveyors available to your account.</p>
    {error ? <p className="stage2-error" role="alert">Unable to load task counts. Check your connection and ask the administrator to assign your team or region.</p> : <div className="stage2-monitoring-stats">{rows.map(([label, value]) => <div key={label}><span>{label}</span><strong>{value == null ? '—' : value.toLocaleString()}</strong></div>)}</div>}
    <p>Overdue may overlap with other statuses. Submitted tasks still require review; this is not engineering approval.</p><a href="#tasks">View and filter surveyor tasks →</a>
  </section>
}
