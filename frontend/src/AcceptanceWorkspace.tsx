import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertCircle, ArrowUpRight, CheckCircle2, ClipboardList, Download, FileCheck2, Filter, MapPin, RefreshCcw, Search, ShieldAlert, Users, X } from 'lucide-react'
import './AcceptanceWorkspace.css'

type Acceptance = {
  submission_id: string
  asset_code: string
  asset_type: string
  substation: string
  bay_code: string | null
  attribute_qc: string
  existing_review: string
  relationship_qc: string
  evidence_state: string
  acceptance_state: string
  priority: string
  blocking_reasons: string[]
  advisory_reasons: string[]
  needs_field_revisit: boolean
  source_system: string
  source_globalid: string
  last_updated_at: string
}
type AcceptanceSummary = {
  generated_at_utc: string
  total_assets: number
  acceptance_states: Record<string, number>
  relationship_states: Record<string, number>
  evidence_states: Record<string, number>
  field_revisit_candidates: number
  engineering_acceptance_issued: boolean
  notice: string
}
const stateLabel: Record<string,string> = {
  ACCEPTANCE_READY:'Ready for review', REFERENCE_PENDING:'Reference pending',
  CORRECTION_REQUIRED:'Correction required', EVIDENCE_PENDING:'Evidence pending',
  REVIEW_PENDING:'Review pending', NOT_EVALUATED:'Not evaluated',
}
const toLabel = (s:string) => stateLabel[s] || s.replaceAll('_',' ').toLowerCase()
const safeDate = (value?:string) => {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}
const tagClass = (status:string) => {
  if (status === 'ACCEPTANCE_READY' || status === 'PASSED') return 'ok'
  if (status === 'CORRECTION_REQUIRED' || status === 'RELATIONSHIP_MISMATCH') return 'bad'
  return 'pending'
}

export default function AcceptanceWorkspace() {
  const [records, setRecords] = useState<Acceptance[]>([])
  const [summary, setSummary] = useState<AcceptanceSummary|null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('ALL')
  const [tab, setTab] = useState<'ACCEPTANCE'|'DISPATCH'>('ACCEPTANCE')
  const [selected, setSelected] = useState<Acceptance|null>(null)
  const [updatedAt, setUpdatedAt] = useState('')

  const reload = useCallback(async () => {
    setLoading(true)
    try {
      const [a,b] = await Promise.all([
        fetch('/api/acceptance/records',{cache:'no-store'}),
        fetch('/api/acceptance/summary',{cache:'no-store'}),
      ])
      if (!a.ok || !b.ok) throw new Error(`Stage 9 endpoints unavailable (HTTP ${!a.ok ? a.status : b.status}). Confirm stage9_router is registered in backend/main.py.`)
      const data:unknown = await a.json()
      const counts:unknown = await b.json()
      if (!Array.isArray(data) || !counts || typeof counts!=='object') throw new Error('Unexpected Stage 9 API response.')
      setRecords(data as Acceptance[])
      setSummary(counts as AcceptanceSummary)
      setError('')
      setUpdatedAt(new Date().toLocaleTimeString())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load Stage 9 acceptance data')
    } finally {setLoading(false)}
  },[])
  useEffect(()=>{void reload()},[reload])

  const base = useMemo(()=>tab==='DISPATCH'?records.filter(r=>r.needs_field_revisit):records,[records,tab])
  const filtered = useMemo(()=>base.filter(r=>
    (status==='ALL' || r.acceptance_state===status) &&
    `${r.asset_code} ${r.asset_type} ${r.substation} ${r.bay_code||''} ${r.source_globalid||''}`.toLowerCase().includes(search.trim().toLowerCase())
  ),[base,status,search])
  const stateCount = (name:string)=>summary?.acceptance_states[name]||0
  const pending = summary ? summary.total_assets-stateCount('ACCEPTANCE_READY')-stateCount('CORRECTION_REQUIRED') : 0
  return <section className="ea-workspace" id="acceptance-workspace" aria-label="Engineering acceptance workspace">
    <div className="ea-heading">
      <div>
        <p className="ea-kicker">EEP–SEMS / STAGE 9</p>
        <h2>Engineering acceptance & field operations</h2>
        <p>Evidence-led asset screening and field revisit planning, linked to your existing QC engine.</p>
      </div>
      <div className="ea-toolbar">
        <span className="ea-chip">ADVISORY SCREENING</span>
        <button className="ea-button" type="button" disabled={loading} onClick={()=>void reload()}><RefreshCcw size={16}/> {loading?'Loading…':'Refresh'}</button>
      </div>
    </div>
    <div className="ea-disclaimer"><ShieldAlert size={18}/><span>Existing local QC approval is <strong>not</strong> formal engineering acceptance. Draft registry references remain unverified, and the frontend does not edit source ArcGIS records.</span></div>
    {error && <div className="ea-error" role="alert"><AlertCircle size={18}/><span>{error}</span><button type="button" onClick={()=>void reload()}>Retry</button></div>}
    <div className="ea-kpis">
      <div className="ea-kpi"><div className="ea-icon gray"><ClipboardList size={19}/></div><span>Assets assessed</span><strong>{summary?.total_assets ?? '—'}</strong><small>From Stage 9 backend</small></div>
      <div className="ea-kpi"><div className="ea-icon red"><ShieldAlert size={19}/></div><span>Corrections required</span><strong>{summary ? stateCount('CORRECTION_REQUIRED') : '—'}</strong><small>Blocking QC issues</small></div>
      <div className="ea-kpi"><div className="ea-icon yellow"><FileCheck2 size={19}/></div><span>Awaiting verification</span><strong>{summary ? pending : '—'}</strong><small>Reference, evidence or review</small></div>
      <div className="ea-kpi"><div className="ea-icon teal"><MapPin size={19}/></div><span>Field revisit candidates</span><strong>{summary?.field_revisit_candidates ?? '—'}</strong><small>Not yet dispatched</small></div>
    </div>
    <div className="ea-sectionbar">
      <div className="ea-tabs" role="tablist" aria-label="Acceptance views">
        <button type="button" role="tab" aria-selected={tab==='ACCEPTANCE'} className={tab==='ACCEPTANCE'?'active':''} onClick={()=>{setTab('ACCEPTANCE');setStatus('ALL')}}><FileCheck2 size={16}/> Acceptance register</button>
        <button type="button" role="tab" aria-selected={tab==='DISPATCH'} className={tab==='DISPATCH'?'active':''} onClick={()=>{setTab('DISPATCH');setStatus('ALL')}}><Users size={16}/> Field revisit planning</button>
      </div>
      <div className="ea-export">
        <a href={tab==='ACCEPTANCE'?'/api/acceptance/export.csv':'/api/acceptance/field-revisit-candidates.csv'} download className="ea-button"><Download size={15}/> Export CSV</a>
      </div>
    </div>
    {tab==='DISPATCH' && <div className="ea-plan-note"><MapPin size={18}/><div><strong>Stage 10 preparation — not live dispatch.</strong><p>These are candidates identified by field-data QC rules. Assignments, surveyor identity, acknowledgment, deadlines and response tracking will be activated only after authenticated Stage 10 APIs are implemented.</p></div></div>}
    <div className="ea-panel">
      <div className="ea-paneltop"><div><h3>{tab==='DISPATCH'?'Field revisit candidate queue':'Asset acceptance register'}</h3><p>{loading?'Loading live data…':`${filtered.length} of ${base.length} records shown`} {updatedAt&&`· Updated ${updatedAt}`}</p></div>
        <div className="ea-filters"><label className="ea-search"><Search size={15}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Asset, station, bay…" aria-label="Search assets"/></label><label className="ea-select"><Filter size={15}/><select aria-label="Acceptance status" value={status} onChange={e=>setStatus(e.target.value)}><option value="ALL">All decisions</option>{['CORRECTION_REQUIRED','REFERENCE_PENDING','EVIDENCE_PENDING','REVIEW_PENDING','ACCEPTANCE_READY'].map(s=><option key={s} value={s}>{toLabel(s)}</option>)}</select></label></div>
      </div>
      <div className="ea-table-wrap"><table className="ea-table"><thead><tr><th>Asset</th><th>Substation / bay</th><th>Attribute QC</th><th>Relationship</th><th>Acceptance</th><th>Priority</th><th>Details</th></tr></thead><tbody>{filtered.map(r=><tr key={r.submission_id}><td><strong>{r.asset_code}</strong><small>{r.asset_type}</small></td><td>{r.substation||'—'}<small>{r.bay_code||'No bay linked'}</small></td><td><span className={`ea-tag ${tagClass(r.attribute_qc)}`}>{toLabel(r.attribute_qc)}</span></td><td><span className={`ea-tag ${tagClass(r.relationship_qc)}`}>{toLabel(r.relationship_qc)}</span></td><td><span className={`ea-tag ${tagClass(r.acceptance_state)}`}>{toLabel(r.acceptance_state)}</span></td><td><span className={`ea-priority ${r.priority?.toLowerCase()}`}>{r.priority||'—'}</span></td><td><button className="ea-open" type="button" onClick={()=>setSelected(r)}>Inspect <ArrowUpRight size={14}/></button></td></tr>)}{!filtered.length&&<tr><td className="ea-empty" colSpan={7}>{loading?'Loading records…':error?'No data available while API is unavailable.':tab==='DISPATCH'?'No GPS/field revisit candidates from current Stage 9 checks.':'No records match your filters.'}</td></tr>}</tbody></table></div>
      <div className="ea-panelbottom"><span><CheckCircle2 size={15}/> Reports are read-only; source changes remain in Survey123 / ArcGIS.</span><span>Updated from Stage 9 API</span></div>
    </div>
    <div className="ea-next"><div><strong>Next: Surveyor Responsibility & Response Control</strong><p>QC case → named assignee → acknowledgment → response deadline → source correction → independent verification → closure.</p></div><span className="ea-next-pill">STAGE 10 PLANNED</span></div>
    {selected && <div className="ea-overlay" role="presentation" onMouseDown={()=>setSelected(null)}><aside className="ea-drawer" role="dialog" aria-modal="true" aria-label={`Acceptance details for ${selected.asset_code}`} onMouseDown={e=>e.stopPropagation()}><div className="ea-drawerhead"><div><span className="ea-kicker">ENGINEERING ACCEPTANCE / DETAIL</span><h3>{selected.asset_code}</h3></div><button type="button" aria-label="Close details" onClick={()=>setSelected(null)}><X size={20}/></button></div><div className="ea-drawerbody"><span className={`ea-tag ${tagClass(selected.acceptance_state)}`}>{toLabel(selected.acceptance_state)}</span><dl className="ea-details">{[['Substation',selected.substation],['Bay',selected.bay_code],['Asset class',selected.asset_type],['Attribute QC',selected.attribute_qc],['Local review',selected.existing_review],['Relationship',selected.relationship_qc],['Evidence',selected.evidence_state],['Source system',selected.source_system],['Source GlobalID',selected.source_globalid],['Last updated',safeDate(selected.last_updated_at)]].map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value||'—'}</dd></div>)}</dl><h4>Blocking reasons</h4>{selected.blocking_reasons?.length?<ul className="ea-reasons critical">{selected.blocking_reasons.map((x,i)=><li key={i}>{x}</li>)}</ul>:<p className="ea-muted">No blocking issues reported.</p>}<h4>Advisory / pending checks</h4>{selected.advisory_reasons?.length?<ul className="ea-reasons">{selected.advisory_reasons.map((x,i)=><li key={i}>{x}</li>)}</ul>:<p className="ea-muted">No advisories reported.</p>}<div className="ea-disclaimer mini"><ShieldAlert size={16}/><span>{selected.needs_field_revisit?'Flagged as a candidate for field investigation, not an assigned task.':'No automatic field revisit flag for this record.'}</span></div></div></aside></div>}
  </section>
}
