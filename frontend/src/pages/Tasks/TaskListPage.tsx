import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import { useEffect, useState, type FormEvent } from 'react'
import { ClipboardList } from 'lucide-react'
import { request } from '../../services/api'
import type { Surveyor, Page, Task } from '../../types/workspace'

const progressActions: Record<string, { action: string; label: string }[]> = {
  ASSIGNED: [{ action: 'ACKNOWLEDGE', label: 'Record acknowledgment' }, { action: 'CANCEL', label: 'Cancel task' }],
  ACKNOWLEDGED: [{ action: 'START', label: 'Record work started' }, { action: 'CANCEL', label: 'Cancel task' }],
  IN_PROGRESS: [{ action: 'SUBMIT', label: 'Submit for review' }, { action: 'HOLD', label: 'Put on hold' }, { action: 'CANCEL', label: 'Cancel task' }],
  ON_HOLD: [{ action: 'RESUME', label: 'Resume work' }, { action: 'CANCEL', label: 'Cancel task' }],
}

function SampleProgress({ task, csrf, onUpdated }: { task: Task; csrf: string; onUpdated: () => void }) {
  const [evidence, setEvidence] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const actions = progressActions[task.task_status]
  const [action, setAction] = useState(actions[0].action)
  const [note, setNote] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (action === 'CANCEL' && !window.confirm('Cancel this sample task?')) return
    setBusy(true); setError('')
    try {
      await request('/api/preview/task-progress', { method:'POST', csrf,
        body:{ task_id:task.task_id, action, evidence, note } })
      onUpdated()
    } catch { setError('Update failed. Check access, task status, reason and evidence.') }
    finally { setBusy(false) }
  }
  return <form onSubmit={submit}><p>Record reported progress for this sample task.</p>
    <label>Action<select value={action} onChange={event => { setAction(event.target.value); setNote(''); setEvidence('') }}>{actions.map(item => <option key={item.action} value={item.action}>{item.label}</option>)}</select></label>
    {action === 'SUBMIT' && <label>Evidence reference<input required maxLength={500} value={evidence} onChange={event => setEvidence(event.target.value)} /></label>}
    {['HOLD', 'RESUME', 'CANCEL'].includes(action) && <label>Reason<input required maxLength={1200} value={note} onChange={event => setNote(event.target.value)} /></label>}
    {error && <p className="stage2-error" role="alert">{error}</p>}<button disabled={busy}>Record action</button></form>
}

export default function TaskRegister({ surveyors, assignmentDemo, csrf, revision, onUpdated }: { surveyors: Surveyor[]; assignmentDemo: boolean; csrf: string; revision: number; onUpdated: () => void }) {
  const [page, setPage] = useState(0)
  const [surveyor, setSurveyor] = useState('')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [overdue, setOverdue] = useState(false)
  const [data, setData] = useState<Page<Task> | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const selected = surveyors.find(person => person.staff_id === surveyor)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError('')
    const query = new URLSearchParams({ limit: '20', offset: String(page * 20) })
    if (surveyor) query.set('surveyor_id', surveyor)
    if (status) query.set('status', status)
    if (search.trim()) query.set('q', search.trim())
    if (overdue) query.set('overdue', 'true')
    void fetch(`/api/secure-dispatch/tasks?${query}`,
      { credentials: 'same-origin', cache: 'no-store', signal: controller.signal })
      .then(async response => {
        if (response.status === 401) throw new Error('Your session has expired. Sign in again to view tasks.')
        if (response.status === 403) throw new Error('Your account needs an assigned team or region. Ask an administrator for access.')
        if (!response.ok) throw new Error('Unable to load tasks. Check your connection and try again.')
        const result = await response.json() as Page<Task>
        if (!controller.signal.aborted) setData(result)
      }).catch((err: unknown) => { if (!controller.signal.aborted) setError(err instanceof Error ? err.message : 'Unable to load tasks. Check your connection and try again.') })
    return () => controller.abort()
  }, [page, surveyor, status, search, overdue, revision, retry])
  return <section className="stage2-panel" id="tasks"><div className="stage2-section-heading"><span className="stage2-section-icon"><ClipboardList size={19} aria-hidden="true" /></span><div><span className="stage2-eyebrow">FIELD OPERATIONS</span><h2>Surveyor tasks</h2><p>Earlier assignment names have not been verified.</p></div></div>
    <div className="stage2-filters">
    <label>Surveyor<select value={surveyor} onChange={event => { setSurveyor(event.target.value); setPage(0) }}><option value="">All accessible surveyors</option>{surveyors.map(person => <option key={person.staff_id} value={person.staff_id}>{person.display_name}</option>)}</select></label>
    <label>Search task or case title or ID<input maxLength={100} value={search} onChange={event => { setSearch(event.target.value); setPage(0) }} /></label>
    <label>Task status<select value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}><option value="">All statuses</option><option value="ASSIGNED">Assigned</option><option value="ACKNOWLEDGED">Acknowledged</option><option value="IN_PROGRESS">In progress</option><option value="ON_HOLD">On hold</option><option value="CANCELLED">Cancelled</option><option value="SUBMITTED_FOR_VERIFICATION">Submitted for review</option><option value="REWORK_REQUIRED">Rework required</option><option value="DEMO_VERIFIED_CLOSED">Demo closed</option></select></label>
    <label className="stage2-checkbox"><input type="checkbox" checked={overdue} onChange={event => { setOverdue(event.target.checked); setPage(0) }} /> Overdue only</label>
    </div>
    {selected && <div><h3>{selected.display_name}</h3><p>Phone: {selected.phone || 'Not recorded'} · Team: {selected.team || 'Not recorded'} · Status: {selected.active ? 'Active' : 'Inactive'}</p><small>Surveyor ID: {selected.staff_id}</small></div>}
    {error ? <div><p className="stage2-error" role="alert">{error}</p><button className="stage2-button-secondary" type="button" onClick={() => setRetry(value => value + 1)}>Try again</button></div> : !data ? <LoadingSkeleton kind="list" label="Loading tasks" /> : <>
      <ul>{data.items.map(task => <li key={task.task_id}><strong>{task.task_status.replaceAll('_', ' ')}</strong><small>Case: {task.case_title || task.case_id} · Surveyor: {task.surveyor_name || task.surveyor_id}</small>{(task.asset_code || task.asset_substation) && <small>Asset: {[task.asset_code, task.asset_substation].filter(Boolean).join(' · ')}</small>}<small>Due: {task.due_at} · Recorded assignment by: {task.assigned_by}</small>{assignmentDemo && progressActions[task.task_status] && <SampleProgress key={`${task.task_id}:${task.task_status}`} task={task} csrf={csrf} onUpdated={onUpdated} />}</li>)}{!data.items.length && <li>No accessible tasks.</li>}</ul>
      <p>Showing {data.items.length ? page * 20 + 1 : 0}–{page * 20 + data.items.length} of {data.total} tasks.</p>
      <div className="stage2-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><button type="button" disabled={(page + 1) * 20 >= data.total} onClick={() => setPage(value => value + 1)}>Next</button></div>
    </>}</section>
}
