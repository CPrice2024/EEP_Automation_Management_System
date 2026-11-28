import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { AlertTriangle, ClipboardList, Download, RefreshCw, ShieldAlert, UserRoundPlus, Users, Clock3, CheckCircle2, Activity } from 'lucide-react'
import './DispatchControl.css'

type Staff = { staff_id:string; display_name:string; role:string; team:string; active:number }
type Case = { case_id:string; submission_id:string; rule_code:string; title:string; category:string; priority:string; status:string; asset_code:string|null; substation:string|null; bay_code:string|null; assignee_name:string|null; surveyor_id:string|null; task_id:string|null; due_at:string|null; overdue:number }
type Acceptance = { submission_id:string; asset_code:string; acceptance_state:string; needs_field_revisit:boolean; blocking_reasons:string[]; advisory_reasons:string[]; priority:string; source_globalid:string; source_system:string }
type Event = { event_id:string; event_type:string; actor:string; note:string; evidence_reference:string; event_at:string }
type Summary = {total_cases:number;by_status:Record<string,number>;overdue:number;unassigned:number}
type Status = {writes_enabled:boolean;demo_mode:boolean;authenticated:boolean;notice:string}

const format = (value?:string|null) => value ? new Date(value).toLocaleString() : '—'
const actionByState:Record<string,{action:string;label:string}[]> = {
  ASSIGNED:[{action:'ACKNOWLEDGE',label:'Acknowledge'}],
  ACKNOWLEDGED:[{action:'START',label:'Start work'}],
  IN_PROGRESS:[{action:'SUBMIT',label:'Submit evidence'}],
  SUBMITTED_FOR_VERIFICATION:[{action:'RETURN_FOR_REWORK',label:'Request rework'},{action:'DEMO_VERIFY_CLOSE',label:'Demo close'}],
  REWORK_REQUIRED:[{action:'START',label:'Resume work'}],
}
const api = async <T,>(url:string, opts?:RequestInit):Promise<T> => {
  const response=await fetch(url,{cache:'no-store',...opts})
  if (!response.ok) {
    let detail = `HTTP ${response.status}`
    try { const body=await response.json(); detail=body.detail || detail } catch { /* use status */ }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return response.json() as Promise<T>
}

export default function DispatchControl() {
  const [cases,setCases]=useState<Case[]>([])
  const [people,setPeople]=useState<Staff[]>([])
  const [acceptance,setAcceptance]=useState<Acceptance[]>([])
  const [summary,setSummary]=useState<Summary|null>(null)
  const [config,setConfig]=useState<Status|null>(null)
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [selected,setSelected]=useState<Case|null>(null)
  const [history,setHistory]=useState<Event[]>([])
  const [filter,setFilter]=useState('ALL')
  const [staffName,setStaffName]=useState('')
  const [staffTeam,setStaffTeam]=useState('')
  const [staffPhone,setStaffPhone]=useState('')
  const [candidate,setCandidate]=useState('')
  const [ruleCode,setRuleCode]=useState('FIELD-VERIFY')
  const [caseTitle,setCaseTitle]=useState('Field investigation / correction required')
  const [category,setCategory]=useState('FIELD_REVISIT')
  const [assignee,setAssignee]=useState('')
  const [dueAt,setDueAt]=useState('')
  const [actor,setActor]=useState('Demo coordinator')
  const [note,setNote]=useState('')
  const [evidence,setEvidence]=useState('')

  const refresh=useCallback(async()=>{
    setLoading(true)
    try {
      const [c,p,s,conf,a]=await Promise.all([
        api<Case[]>('/api/dispatch/cases'),api<Staff[]>('/api/dispatch/staff'),
        api<Summary>('/api/dispatch/summary'),api<Status>('/api/dispatch/status'),
        api<Acceptance[]>('/api/acceptance/records'),
      ])
      setCases(c);setPeople(p);setSummary(s);setConfig(conf);setAcceptance(a);setError('')
    } catch(e) {setError(e instanceof Error ? e.message : 'Unable to load dispatch data')}
    finally {setLoading(false)}
  },[])
  useEffect(()=>{void refresh()},[refresh])
  const filtered=useMemo(()=>cases.filter(c=>filter==='ALL'||(filter==='OVERDUE'?c.overdue===1:c.status===filter)),[cases,filter])
  const selectedCurrent=cases.find(c=>c.case_id===selected?.case_id) || null
  const openDetails=async(c:Case)=>{
    setSelected(c);setHistory([]);setNotice('');setNote('');setEvidence('')
    try{setHistory(await api<Event[]>(`/api/dispatch/cases/${c.case_id}/events`))}
    catch(e){setError(e instanceof Error?e.message:'Could not load events')}
  }
  const post=async(url:string,body:object,success:string)=>{
    setBusy(true);setError('');setNotice('')
    try {
      await api(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
      setNotice(success);await refresh()
      if(selected) setHistory(await api<Event[]>(`/api/dispatch/cases/${selected.case_id}/events`))
    } catch(e){setError(e instanceof Error?e.message:'Request failed')}
    finally{setBusy(false)}
  }
  const createPerson=(e:FormEvent)=>{e.preventDefault();void post('/api/dispatch/staff',{display_name:staffName,role:'SURVEYOR',team:staffTeam,phone:staffPhone},'Demo surveyor registered.')}
  const createCase=(e:FormEvent)=>{
    e.preventDefault()
    const asset=acceptance.find(a=>a.submission_id===candidate)
    if(!asset){setError('Choose an asset first');return}
    void post('/api/dispatch/cases',{submission_id:candidate,rule_code:ruleCode,title:caseTitle,category,priority:asset.priority==='HIGH'?'HIGH':'MEDIUM',source_globalid:asset.source_globalid||'',source_layer:asset.source_system||'',actor},'QC case created. Assign a surveyor to begin.')
  }
  const assignCase=(e:FormEvent)=>{
    e.preventDefault()
    if(!selectedCurrent)return
    const dt=new Date(dueAt)
    if(Number.isNaN(dt.getTime())){setError('Enter a valid response deadline');return}
    void post(`/api/dispatch/cases/${selectedCurrent.case_id}/assign`,{surveyor_id:assignee,assigned_by:actor,due_at:dt.toISOString(),response_channel:'PORTAL',note},'Demo dispatch assignment created.')
  }
  const change=(action:string)=>{
    if(!selectedCurrent)return
    void post(`/api/dispatch/cases/${selectedCurrent.case_id}/transition`,{action,actor,note,evidence_reference:evidence},'Case updated; review the audit history.')
  }
  return <section className="dc-workspace" id="dispatch-control" aria-label="Surveyor dispatch control">
    <div className="dc-head"><div><p className="dc-eyebrow">EEP–SEMS / STAGE 10</p><h2>Surveyor responsibility & response control</h2><p>Connect engineering QC exceptions to accountable field actions and response evidence.</p></div>
      <div className="dc-actions"><button type="button" onClick={()=>void refresh()} disabled={loading}><RefreshCw size={15}/> Refresh</button><a href="/api/dispatch/export.csv"><Download size={15}/> Export CSV</a></div></div>
    <div className="dc-warning"><ShieldAlert size={19}/><span><strong>LOCAL DEMONSTRATION — NOT AUTHENTICATED.</strong> Actor names are unverified; dispatch does not send messages or change Survey123, ArcGIS or engineering approvals. Writes are {config?.writes_enabled?'enabled for testing':'disabled'}.</span></div>
    {error && <div className="dc-error"><AlertTriangle size={17}/>{error}</div>}
    {notice && <div className="dc-notice"><CheckCircle2 size={17}/>{notice}</div>}
    <div className="dc-stats">
      <div><ClipboardList size={19}/><strong>{summary?.total_cases??'—'}</strong><span>QC cases</span></div>
      <div><Users size={19}/><strong>{cases.filter(x=>x.task_id).length}</strong><span>Assigned</span></div>
      <div><Clock3 size={19}/><strong>{summary?.overdue??'—'}</strong><span>Past deadline</span></div>
      <div><Activity size={19}/><strong>{cases.filter(x=>x.status==='SUBMITTED_FOR_VERIFICATION').length}</strong><span>For verification</span></div>
    </div>
    <div className="dc-grid">
      <div className="dc-panel"><h3>1. Register demo surveyor</h3><p>Names are test labels, not authenticated employee accounts.</p>
        <form onSubmit={createPerson}><label>Full name<input required minLength={2} value={staffName} onChange={e=>setStaffName(e.target.value)} placeholder="Surveyor name"/></label>
        <label>Team / region<input value={staffTeam} onChange={e=>setStaffTeam(e.target.value)} placeholder="Addis Ababa pilot"/></label>
        <label>Phone number<input type="tel" maxLength={30} value={staffPhone} onChange={e=>setStaffPhone(e.target.value)} placeholder="Phone number"/></label>
        <button disabled={busy||!config?.writes_enabled}><UserRoundPlus size={15}/> Add surveyor</button></form>
      </div>
      <div className="dc-panel"><h3>2. Open QC case</h3><p>Choose an existing Stage 9 asset. Reference-only issues generally require desk review, not a field visit.</p>
        <form onSubmit={createCase}><label>Asset / acceptance state<select required value={candidate} onChange={e=>setCandidate(e.target.value)}><option value="">Choose asset</option>{acceptance.map(a=><option key={a.submission_id} value={a.submission_id}>{a.asset_code} · {a.acceptance_state}</option>)}</select></label>
        <label>Issue code<input required value={ruleCode} onChange={e=>setRuleCode(e.target.value)} /></label>
        <label>Case description<input required minLength={6} value={caseTitle} onChange={e=>setCaseTitle(e.target.value)}/></label>
        <label>Action category<select value={category} onChange={e=>setCategory(e.target.value)}><option value="FIELD_REVISIT">Field revisit</option><option value="DESK_REVIEW">Desk review</option><option value="REFERENCE_REVIEW">Reference review</option></select></label>
        <button disabled={busy||!config?.writes_enabled}>Create planning case</button></form>
      </div>
    </div>
    <div className="dc-panel dc-tablepanel"><div className="dc-listhead"><div><h3>3. Dispatch case register</h3><p>One case per asset + issue code; all task events are retained.</p></div><label>Filter <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All cases</option><option value="OPEN">Unassigned</option><option value="ASSIGNED">Assigned</option><option value="ACKNOWLEDGED">Acknowledged</option><option value="IN_PROGRESS">In progress</option><option value="SUBMITTED_FOR_VERIFICATION">For verification</option><option value="REWORK_REQUIRED">Rework</option><option value="DEMO_VERIFIED_CLOSED">Demo closed</option><option value="OVERDUE">Overdue</option></select></label></div>
      <div className="dc-scroll"><table><thead><tr><th>Asset</th><th>Case / issue</th><th>Priority</th><th>Assigned surveyor</th><th>Deadline</th><th>Status</th><th></th></tr></thead><tbody>
        {filtered.map(c=><tr key={c.case_id}><td><strong>{c.asset_code||c.submission_id}</strong><small>{c.substation||'—'} / {c.bay_code||'—'}</small></td><td>{c.title}<small>{c.rule_code} · {c.category}</small></td><td>{c.priority}</td><td>{c.assignee_name||'Not assigned'}</td><td className={c.overdue?'dc-late':''}>{format(c.due_at)}{c.overdue?' · overdue':''}</td><td><span className="dc-status">{c.status.replaceAll('_',' ')}</span></td><td><button type="button" className="dc-link" onClick={()=>void openDetails(c)}>Manage</button></td></tr>)}
        {!filtered.length&&<tr><td colSpan={7} className="dc-empty">No matching cases. Open a test QC case from the asset register above.</td></tr>}
      </tbody></table></div>
    </div>
    {selectedCurrent&&<div className="dc-overlay" role="presentation" onClick={()=>setSelected(null)}><div className="dc-drawer" role="dialog" aria-modal="true" aria-label="Case management" onClick={e=>e.stopPropagation()}>
      <div className="dc-drawerhead"><div><p className="dc-eyebrow">CASE MANAGEMENT / DEMO</p><h3>{selectedCurrent.asset_code||selectedCurrent.submission_id}</h3><small>{selectedCurrent.title}</small></div><button onClick={()=>setSelected(null)} aria-label="Close drawer">✕</button></div>
      <div className="dc-drawerbody"><p className="dc-state">Status: <strong>{selectedCurrent.status.replaceAll('_',' ')}</strong></p>
        <label>Demo acting user<input value={actor} onChange={e=>setActor(e.target.value)} minLength={2}/></label>
        <label>Comment / review reason<textarea rows={3} value={note} onChange={e=>setNote(e.target.value)} placeholder="Reason, action taken, or verification outcome"/></label>
        {selectedCurrent.status==='OPEN'&&<form onSubmit={assignCase} className="dc-stack"><h4>Assign to surveyor</h4><label>Surveyor<select required value={assignee} onChange={e=>setAssignee(e.target.value)}><option value="">Choose</option>{people.filter(p=>p.active&&p.role==='SURVEYOR').map(p=><option key={p.staff_id} value={p.staff_id}>{p.display_name} · {p.team||'Unassigned team'}</option>)}</select></label><label>Deadline (local time)<input required type="datetime-local" value={dueAt} onChange={e=>setDueAt(e.target.value)}/></label><button disabled={busy||!config?.writes_enabled}>Assign task (demo)</button></form>}
        {selectedCurrent.status==='IN_PROGRESS'&&<label>Evidence or corrected source reference<input value={evidence} onChange={e=>setEvidence(e.target.value)} placeholder="ArcGIS GlobalID, attachment reference or document ID"/></label>}
        <div className="dc-buttons">{(actionByState[selectedCurrent.status]||[]).map(a=><button key={a.action} type="button" onClick={()=>change(a.action)} disabled={busy||!config?.writes_enabled|| (a.action==='SUBMIT'&&!evidence.trim()) || (['RETURN_FOR_REWORK','DEMO_VERIFY_CLOSE'].includes(a.action)&&!note.trim())}>{a.label}</button>)}</div>
        <h4>Recorded event history</h4><ol className="dc-events">{history.map(ev=><li key={ev.event_id}><strong>{ev.event_type.replaceAll('_',' ')}</strong><small>{ev.actor} · {format(ev.event_at)}</small>{ev.note&&<p>{ev.note}</p>}{ev.evidence_reference&&<p>Evidence: {ev.evidence_reference}</p>}</li>)}{!history.length&&<li>No events found</li>}</ol>
      </div></div></div>}
  </section>
}
