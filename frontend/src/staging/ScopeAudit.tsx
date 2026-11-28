import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'

type Page<T> = { total: number; items: T[] }
type ScopeEvent = { id: string; actor_id: string; action: string; scope_id: string; subject_id: string; created_at: number }

export default function ScopeAudit() {
  const [page, setPage] = useState(0)
  const [version, setVersion] = useState(0)
  const [data, setData] = useState<Page<ScopeEvent> | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    void fetch(`/api/secure-dispatch/scope-audit?limit=20&offset=${page * 20}`,
      { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('Unable to load access history.')
        const result = await response.json() as Page<ScopeEvent>
        if (!controller.signal.aborted) setData(result)
      }).catch(() => { if (!controller.signal.aborted) setError('Unable to load access history.') })
    return () => controller.abort()
  }, [page, version])
  return <section aria-label="Access change history"><h3>Access change history</h3>
    <p>Events show the account ID that made each change.</p><button type="button" onClick={() => setVersion(value => value + 1)}>Refresh history</button>
    {error ? <p className="stage2-error" role="alert">{error}</p> : !data ? <LoadingSkeleton kind="list" label="Loading history" /> : <>
      <ul>{data.items.map(event => <li key={event.id}><strong>{event.action.replaceAll('_', ' ')}</strong><small>{new Date(event.created_at * 1000).toLocaleString()} · Account: {event.actor_id}</small><small>Scope: {event.scope_id} · Record: {event.subject_id}</small></li>)}{!data.items.length && <li>No access changes recorded.</li>}</ul>
      <p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} events.</p>
      <div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div>
    </>}
  </section>
}
