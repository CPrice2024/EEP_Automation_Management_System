import { useState, type FormEvent } from 'react'
import { ClipboardList } from 'lucide-react'
import { request } from '../../services/api'
import type { Case, Surveyor } from '../../types/workspace'

export default function AssignmentDemo({ cases, surveyors, csrf, onAssigned, loading, loadError, samplePersistent }: { cases: Case[]; surveyors: Surveyor[]; csrf: string; onAssigned: () => void; loading: boolean; loadError: string; samplePersistent: boolean }) {
  const [caseId, setCaseId] = useState('')
  const [surveyorId, setSurveyorId] = useState('')
  const [due, setDue] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  async function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const deadline = new Date(due)
      if (Number.isNaN(deadline.getTime()) || deadline.getTime() <= Date.now()) throw new Error('Choose a future deadline.')
      await request('/api/preview/assignments', { method:'POST', csrf,
        body:{ case_id:caseId, surveyor_id:surveyorId, due_at:deadline.toISOString() } })
      setNotice('Sample task assigned.'); setCaseId(''); setSurveyorId(''); setDue(''); onAssigned()
    } catch { setError('Assignment failed. Check the case, surveyor, scope and deadline.') }
    finally { setBusy(false) }
  }
  return <section className="stage2-panel" id="assignment"><div className="stage2-section-heading"><span className="stage2-section-icon"><ClipboardList size={19} aria-hidden="true" /></span><div><span className="stage2-eyebrow">FIELD OPERATIONS</span><h2>Surveyor dispatch</h2><p>Review accessible cases and assign sample tasks. {samplePersistent ? 'Sample changes persist in the Atlas test namespace.' : 'Changes are discarded when the preview stops.'}</p></div></div>
    {loading ? <p role="status">Loading dispatch records…</p> : loadError ? <p className="stage2-error" role="alert">Dispatch records could not be loaded. Check your assigned scope and connection, then refresh.</p> : <div className="stage2-dispatch-summary"><div><span>Accessible cases</span><strong>{cases.length}</strong></div><div><span>Open cases</span><strong>{cases.filter(item => item.status === 'OPEN').length}</strong></div><div><span>Active surveyors</span><strong>{surveyors.filter(item => item.active).length}</strong></div></div>}
    <p>Counts use the first 100 accessible cases and surveyors. A case and surveyor must share an assigned scope.</p>
    {error && <p className="stage2-error" role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {!loading && !loadError && !cases.some(item => item.status === 'OPEN') && <p>No accessible open cases are available to assign.</p>}
    {!loading && !loadError && !surveyors.some(item => item.active) && <p>No accessible active surveyors are available to assign.</p>}
    <form onSubmit={assign}><label>Open case<select required value={caseId} onChange={event => setCaseId(event.target.value)}><option value="">Choose a case</option>{cases.filter(item => item.status === 'OPEN').map(item => <option key={item.case_id} value={item.case_id}>{item.title}</option>)}</select></label>
    <label>Active surveyor<select required value={surveyorId} onChange={event => setSurveyorId(event.target.value)}><option value="">Choose a surveyor</option>{surveyors.filter(item => item.active).map(item => <option key={item.staff_id} value={item.staff_id}>{item.display_name}</option>)}</select></label>
    <label>Deadline<input required type="datetime-local" value={due} onChange={event => setDue(event.target.value)} /></label><button disabled={busy || loading || !!loadError}>Assign sample task</button></form><p><a href="#cases">View cases</a> · <a href="#tasks">View assigned tasks</a> · <a href="#response">Response monitoring</a></p>
  </section>
}
