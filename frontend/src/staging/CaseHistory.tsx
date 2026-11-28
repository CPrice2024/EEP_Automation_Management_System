import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'

type Page<T> = { total: number; items: T[] }
type CaseEvent = { event_id: string; event_type: string; actor: string | null; note: string | null; evidence_reference: string | null; event_at: string }

export default function CaseHistory({ caseId, onClose }: { caseId: string; onClose: () => void }) {
  const [page, setPage] = useState(0)
  const [history, setHistory] = useState<Page<CaseEvent> | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setHistory(null); setError('')
    void fetch(`/api/secure-dispatch/cases/${encodeURIComponent(caseId)}/events?limit=20&offset=${page * 20}`,
      { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('Unable to load case history.')
        const result = await response.json() as Page<CaseEvent>
        if (!controller.signal.aborted) setHistory(result)
      }).catch(() => { if (!controller.signal.aborted) setError('Unable to load case history.') })
    return () => controller.abort()
  }, [caseId, page])
  return <section aria-label="Case history"><h3>Case history</h3><p>Case ID: {caseId}</p>
    <p>Names recorded in earlier events have not been verified.</p>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !history ? <LoadingSkeleton kind="list" label="Loading history" /> : <>
      <ul>{history.items.map(event => <li key={event.event_id}><strong>{event.event_type}</strong><small>{event.event_at} · Recorded actor: {event.actor || 'Not recorded'}</small>{event.note && <p>{event.note}</p>}{event.evidence_reference && <small>Evidence reference: {event.evidence_reference}</small>}</li>)}{!history.items.length && <li>No events recorded.</li>}</ul>
      <p>Showing {history.items.length ? page * 20 + 1 : 0}–{page * 20 + history.items.length} of {history.total} events.</p>
      <div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= history.total} onClick={() => setPage(value => value + 1)}>Next</button></div>
    </>}<button type="button" onClick={onClose}>Close history</button></section>
}
