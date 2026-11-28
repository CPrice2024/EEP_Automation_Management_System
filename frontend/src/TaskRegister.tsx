import { useCallback, useEffect, useMemo, useState } from 'react'
import Pagination from './Pagination'
import './SurveyorRegistry.css'

type Case = { case_id: string; title: string; rule_code: string; category: string; status: string; priority: string; asset_code: string | null; substation: string | null; assignee_name: string | null; due_at: string | null; overdue: number; task_id: string | null }
type Event = { event_id: string; event_type: string; actor: string; note: string; evidence_reference: string; event_at: string }

async function read<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { cache: 'no-store', signal })
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  return response.json() as Promise<T>
}

export default function TaskRegister() {
  const [cases, setCases] = useState<Case[]>([])
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const [events, setEvents] = useState<Event[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [eventError, setEventError] = useState('')
  const [eventsLoading, setEventsLoading] = useState(false)
  const refresh = useCallback(async () => {
    setLoading(true)
    try { setCases(await read<Case[]>('/api/dispatch/cases')); setError('') }
    catch (err) { setCases([]); setSelected(null); setEvents([]); setError(err instanceof Error ? err.message : 'Unable to load cases') }
    finally { setLoading(false) }
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  useEffect(() => {
    if (!selected) return
    const controller = new AbortController()
    void read<Event[]>(`/api/dispatch/cases/${encodeURIComponent(selected)}/events`, controller.signal)
      .then(items => { setEvents(items); setEventError(''); setEventsLoading(false) })
      .catch(err => { if (!controller.signal.aborted) { setEvents([]); setEventError(err instanceof Error ? err.message : 'Unable to load events'); setEventsLoading(false) } })
    return () => controller.abort()
  }, [selected])
  const visible = useMemo(() => cases.filter(item => {
    const matches = filter === 'ALL' || (filter === 'UNASSIGNED' ? !item.task_id : filter === 'OVERDUE' ? !!item.overdue : item.status === filter)
    return matches && `${item.title} ${item.asset_code ?? ''} ${item.assignee_name ?? ''} ${item.rule_code}`.toLowerCase().includes(search.trim().toLowerCase())
  }), [cases, search, filter])
  const pages = Math.max(1, Math.ceil(visible.length / 20))
  const currentPage = Math.min(page, pages)
  const pageItems = visible.slice((currentPage - 1) * 20, currentPage * 20)
  const chosen = cases.find(item => item.case_id === selected)
  const choose = (id: string) => { if (id !== selected) { setEvents([]); setEventError(''); setEventsLoading(true); setSelected(id) } }
  return <section className="surveyors" aria-label="Task register">
    <div className="surveyors-header"><div><h2>Task and case register</h2><p>Existing dispatch cases, assignments and recorded events.</p></div><button type="button" onClick={() => void refresh()} disabled={loading}>Refresh</button></div>
    <p className="surveyors-notice">Local demonstration data. Status and actor names are not verified. <a href="#dispatch">Manage demo cases in dispatch</a>.</p>
    {error && <p className="surveyors-error" role="alert">Unable to load cases: {error}</p>}
    <div className="surveyors-tools"><label>Search cases<input value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} placeholder="Title, asset, issue or surveyor" /></label><label>Status<select value={filter} onChange={event => { setFilter(event.target.value); setPage(1) }}><option value="ALL">All cases</option><option value="UNASSIGNED">Unassigned</option><option value="ASSIGNED">Assigned</option><option value="IN_PROGRESS">In progress</option><option value="SUBMITTED_FOR_VERIFICATION">Pending verification</option><option value="REWORK_REQUIRED">Rework required</option><option value="DEMO_VERIFIED_CLOSED">Demo closed</option><option value="OVERDUE">Overdue</option></select></label></div>
    {loading ? <p role="status">Loading cases…</p> : <div className="surveyors-grid"><div className="surveyors-table"><table><thead><tr><th>Case</th><th>Asset</th><th>Surveyor</th><th>Status</th><th>Deadline</th><th></th></tr></thead><tbody>{pageItems.map(item => <tr key={item.case_id}><td>{item.title}<small>{item.rule_code} · {item.priority}</small></td><td>{item.asset_code || 'Not recorded'}</td><td>{item.assignee_name || 'Unassigned'}</td><td>{item.status.replaceAll('_', ' ')}{item.overdue ? ' · Overdue' : ''}</td><td>{item.due_at ? new Date(item.due_at).toLocaleString() : 'Not set'}</td><td><button type="button" onClick={() => choose(item.case_id)} aria-label={`View ${item.title}`}>View</button></td></tr>)}{!visible.length && <tr><td colSpan={6}>{error ? 'Case data is unavailable.' : 'No cases match the selected filters.'}</td></tr>}</tbody></table><Pagination page={currentPage} pages={pages} total={visible.length} onChange={setPage} /></div>
    <aside className="surveyors-detail" aria-label="Case details">{chosen ? <><h3>{chosen.title}</h3><dl><dt>Case ID</dt><dd>{chosen.case_id}</dd><dt>Category</dt><dd>{chosen.category.replaceAll('_', ' ')}</dd><dt>Substation</dt><dd>{chosen.substation || 'Not recorded'}</dd><dt>Surveyor</dt><dd>{chosen.assignee_name || 'Unassigned'}</dd></dl><h4>Recorded events</h4>{eventsLoading ? <p role="status">Loading events…</p> : eventError ? <p role="alert">Unable to load events: {eventError}</p> : events.length ? <ul>{events.map(event => <li key={event.event_id}><strong>{event.event_type.replaceAll('_', ' ')}</strong><span>{event.actor} · {new Date(event.event_at).toLocaleString()}</span>{event.note && <span>{event.note}</span>}{event.evidence_reference && <span>Evidence: {event.evidence_reference}</span>}</li>)}</ul> : <p>No recorded events shown.</p>}<a href="#dispatch">Open dispatch workspace</a></> : <p>Select a case to inspect its details and recorded events.</p>}</aside></div>}
  </section>
}
