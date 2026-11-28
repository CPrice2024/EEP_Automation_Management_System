import { ReconciliationWorkspace, QCRouting, AssetIntelligence, AcceptanceWorkspace } from './pages/Engineering'
import { SurveyorRegistry } from './pages/Surveyors'
import { LegacyTaskRegister as TaskRegister } from './pages/Tasks'
import { ReferenceRegistry as AddisReferenceRegistry, RelationshipRegistry } from './pages/Assets'
import { FieldOperations, LegacyResponseMonitoring as ResponseMonitoring, DispatchControl } from './pages/FieldOperations'
import './NavigationEnhancement.css'
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import { Activity, AlertTriangle, CheckCircle2, Database, RefreshCw, Send, ShieldCheck } from 'lucide-react'
import './App.css'

type Submission = {
  id: string
  asset_code: string
  asset_type: string
  substation: string
  bay_code: string | null
  voltage_kv: number | null
  latitude: number | null
  longitude: number | null
  status: string
  issues: string[]
  created_at: string
  review_status?: string
}
type Summary = { total: number; passed: number; review_required: number; approved?: number }
type Audit = {id:string; event_type:string; actor:string; comment:string; created_at:string}
type FormState = {
  asset_code: string; asset_type: string; substation: string; bay_code: string
  voltage_kv: string; latitude: string; longitude: string
}
const sample: FormState = { asset_code: '', asset_type: 'equipment', substation: 'Kality I', bay_code: '', voltage_kv: '132', latitude: '8.8840929', longitude: '38.7578446' }
const optionalNumber = (value: string): number | null => value.trim() === '' ? null : Number(value)
const validCoordinates = (s: Submission): s is Submission & { latitude: number; longitude: number } =>
  !(s.latitude === 0 && s.longitude === 0) &&
  typeof s.latitude === 'number' && Number.isFinite(s.latitude) && s.latitude >= -90 && s.latitude <= 90 &&
  typeof s.longitude === 'number' && Number.isFinite(s.longitude) && s.longitude >= -180 && s.longitude <= 180

// EEP_NAV_V1 - page-level navigation; hash URLs work with Vite and browser back/forward.
const NAV_PAGES = {
  overview: { title: 'Operations overview', subtitle: 'System health and asset QC indicators', section: 'Monitoring' },
  assets: { title: 'Asset submissions', subtitle: 'Search and review source-linked engineering records', section: 'Data management' },
  map: { title: 'Geographic review', subtitle: 'Explore collected asset locations and spatial QC', section: 'Data management' },
  submit: { title: 'Test submission', subtitle: 'Create a local demonstration record', section: 'Data management' },
  review: { title: 'Supervisor review', subtitle: 'Review corrections, decisions and audit evidence', section: 'Quality assurance' },
  acceptance: { title: 'Engineering acceptance', subtitle: 'Engineering readiness and QC exception screening', section: 'Quality assurance' },
  relationships: { title: 'Asset relationships', subtitle: 'Substation and Bay reference registry', section: 'Quality assurance' },
  dispatch: { title: 'Surveyor dispatch', subtitle: 'QC cases, assignments, responses and deadlines', section: 'Field operations' },
  surveyors: { title: 'Surveyor registry', subtitle: 'Review existing dispatch personnel and assigned cases', section: 'Surveyor management' },
  tasks: { title: 'Task register', subtitle: 'Review dispatch cases, assignments and event history', section: 'Task management' },
  fieldops: { title: 'Field operations map', subtitle: 'Spatial QC candidates and dispatch planning', section: 'Field operations' },
  response: { title: 'Response monitoring', subtitle: 'Surveyor accountability, SLA and evidence register', section: 'Field operations' },
  routing: { title: 'QC case routing', subtitle: 'Preview engineering findings and prepare unassigned response cases', section: 'Field operations' },
  intelligence: { title: 'Asset intelligence', subtitle: 'Source-linked engineering QC, acceptance and responsible cases', section: 'Quality assurance' },
  'ref-substations': { title: 'Substation registry', subtitle: 'Addis power reference inventory', section: 'Reference assets' },
  'ref-towers': { title: 'Transmission towers', subtitle: 'Read-only tower master register', section: 'Reference assets' },
  'ref-network': { title: 'Transmission network', subtitle: 'Tower-derived line relationships', section: 'Reference assets' },
  reconciliation: { title: 'Asset reconciliation', subtitle: 'Compare imported assets against Survey123 submissions', section: 'Engineering intelligence' },
  'ref-qc': { title: 'Reference QC findings', subtitle: 'Engineering reference exceptions', section: 'Reference assets' },
  reports: { title: 'Reports and governance', subtitle: 'Engineering reporting and reference evidence', section: 'Management' },
} as const

type NavPage = keyof typeof NAV_PAGES
const NAV_GROUPS: {label: string; pages: {page: NavPage; label: string}[]}[] = [
  {label: 'Dashboard', pages: [{page:'overview', label:'Overview'}]},
  {label: 'Asset Management', pages: [
    {page:'assets', label:'Asset submissions'}, {page:'map', label:'Geographic review'},
    {page:'submit', label:'Test submission'}, {page:'ref-substations', label:'Substations — unverified'},
    {page:'ref-towers', label:'Towers — unverified'}, {page:'ref-network', label:'Transmission network'},
    {page:'relationships', label:'Asset relationships'},
  ]},
  {label: 'Surveyor Management', pages: [
    {page:'surveyors', label:'Surveyor registry'}, {page:'dispatch', label:'Surveyor dispatch'}, {page:'response', label:'Response monitoring'},
  ]},
  {label: 'Task Management', pages: [
    {page:'tasks', label:'Task register'}, {page:'routing', label:'QC case routing'}, {page:'fieldops', label:'Field operations map'},
  ]},
  {label: 'QC & Engineering', pages: [
    {page:'intelligence', label:'Asset intelligence & QC'}, {page:'review', label:'Supervisor review'},
    {page:'acceptance', label:'Engineering acceptance'}, {page:'reconciliation', label:'Asset reconciliation'},
    {page:'ref-qc', label:'Reference QC findings'}, {page:'reports', label:'Reports & evidence'},
  ]},
]
function pageFromHash(): NavPage {
  const raw = window.location.hash.replace(/^#/, '').toLowerCase()
  const aliases: Record<string, NavPage> = {
    overview:'overview', records:'assets', assets:'assets', mapping:'map', map:'map',
    'new-submission':'submit', submit:'submit', review:'review',
    'acceptance-workspace':'acceptance', acceptance:'acceptance',
    'relationship-registry':'relationships', relationships:'relationships',
    'dispatch-control':'dispatch', dispatch:'dispatch', surveyors:'surveyors', tasks:'tasks',
    fieldops:'fieldops', 'field-operations':'fieldops',
    response:'response', 'response-monitoring':'response',
    routing:'routing', 'qc-routing':'routing',
    intelligence:'intelligence', 'asset-intelligence':'intelligence', 'qc-queue':'intelligence',
    'ref-substations':'ref-substations','ref-towers':'ref-towers',
    reconciliation:'reconciliation', 'asset-reconciliation':'reconciliation',
    'ref-network':'ref-network','ref-qc':'ref-qc',
    reports:'reports', governance:'reports'
  }
  return aliases[raw] ?? 'overview'
}

export default function App() {
  const [page, setPage] = useState<NavPage>(pageFromHash)
  useEffect(() => {
    const handler = () => {setPage(pageFromHash());window.scrollTo({top:0,behavior:'auto'})}
    window.addEventListener('hashchange',handler)
    return () => window.removeEventListener('hashchange',handler)
  }, [])

  const [rows, setRows] = useState<Submission[]>([])
  const [summary, setSummary] = useState<Summary>({ total: 0, passed: 0, review_required: 0 })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState<FormState>(sample)
  const [filter, setFilter] = useState('ALL')
  const [search, setSearch] = useState('')
  const [lastUpdated, setLastUpdated] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<string | null>(null)
  const [editForm, setEditForm] = useState<FormState>(sample)
  const [chosen, setChosen] = useState<string | null>(null)
  const [history, setHistory] = useState<Audit[]>([])
  const [reviewer, setReviewer] = useState('Demo Supervisor')
  const [comment, setComment] = useState('')
  const [actionBusy, setActionBusy] = useState(false)
  const [source, setSource] = useState<'UNKNOWN' | 'LOCAL' | 'SURVEY123'>('UNKNOWN')
  const historyRequest = useRef(0)

  const refresh = useCallback(async () => {
    setBusy(true)
    try {
      const [recordsResponse, summaryResponse] = await Promise.all([
        fetch('/api/submissions'), fetch('/api/dashboard/summary')
      ])
      if (!recordsResponse.ok || !summaryResponse.ok) throw new Error('FastAPI returned an error')
      const [records, counts]: [Submission[], Summary] = await Promise.all([recordsResponse.json(), summaryResponse.json()])
      setRows(records)
      setSummary(counts)
      setError('')
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (e) {
      setError(`Could not connect to FastAPI. Verify it is running on port 8000. ${e instanceof Error ? e.message : ''}`)
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
    const interval = window.setInterval(() => void refresh(), 15000)
    return () => window.clearInterval(interval)
  }, [refresh])

  const visible = useMemo(() => rows.filter(r =>
    (filter === 'ALL' || r.status === filter) &&
    `${r.asset_code} ${r.substation} ${r.asset_type} ${r.bay_code ?? ''}`.toLowerCase().includes(search.toLowerCase())
  ), [rows, filter, search])
  const mapped = visible.filter(validCoordinates)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setNotice('')
    try {
      const response = await fetch('/api/submissions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          asset_code: form.asset_code.trim(), asset_type: form.asset_type,
          substation: form.substation.trim(), bay_code: form.bay_code.trim(),
          voltage_kv: optionalNumber(form.voltage_kv),
          latitude: optionalNumber(form.latitude), longitude: optionalNumber(form.longitude)
        })
      })
      if (!response.ok) throw new Error(`Submission failed (HTTP ${response.status})`)
      const result: { status: string; issues: string[] } = await response.json()
      setNotice(`Saved: ${result.status}${result.issues.length ? ` — ${result.issues.join('; ')}` : ' — No QC issues'}`)
      setForm(current => ({ ...current, asset_code: '', bay_code: '' }))
      await refresh()
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Submission failed')
    } finally {
      setSaving(false)
    }
  }

  function toForm(r: Submission): FormState {
    return { asset_code:r.asset_code,asset_type:r.asset_type,substation:r.substation,
      bay_code:r.bay_code??'',voltage_kv:r.voltage_kv==null?'':String(r.voltage_kv),
      latitude:r.latitude==null?'':String(r.latitude),longitude:r.longitude==null?'':String(r.longitude)}
  }
  async function loadHistory(id:string) {
    const requestId = ++historyRequest.current
    window.location.hash = "#review"
    setChosen(id)
    setEditing(null)
    setHistory([])
    setSource('UNKNOWN')
    try {
      const [res, src] = await Promise.all([
        fetch(`/api/submissions/${encodeURIComponent(id)}/history`),
        fetch(`/api/submissions/${encodeURIComponent(id)}/provenance`),
      ])
      if (!res.ok) throw new Error(`History request failed (${res.status})`)
      if (!src.ok) throw new Error(`Source check failed (${src.status})`)
      const [events, provenance]: [Audit[], { source: string }] = await Promise.all([res.json(), src.json()])
      if (!['LOCAL', 'SURVEY123'].includes(provenance.source)) throw new Error('Source could not be verified')
      if (requestId !== historyRequest.current) return
      setHistory(events)
      setSource(provenance.source as 'LOCAL' | 'SURVEY123')
    } catch(e) { if (requestId === historyRequest.current) setNotice(`Unable to load record details: ${String(e)}`) }
  }
  async function saveCorrection(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editing || source !== 'LOCAL' || editing !== chosen) return
    setActionBusy(true)
    try {
      const res = await fetch(`/api/submissions/${editing}`,{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({actor:'Demo Surveyor',comment:'Corrected from dashboard',asset:{
          ...editForm,voltage_kv:optionalNumber(editForm.voltage_kv),
          latitude:optionalNumber(editForm.latitude),longitude:optionalNumber(editForm.longitude)}})})
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`)
      setNotice(`Correction saved — QC: ${data.status}`)
      setEditing(null)
      await refresh()
      await loadHistory(editing)
    } catch(e) { setNotice(e instanceof Error ? e.message : String(e)) }
    finally { setActionBusy(false) }
  }
  async function review(id:string, decision:'APPROVED'|'REJECTED') {
    if (!reviewer.trim()) { setNotice('Enter a demo reviewer name');return }
    setActionBusy(true)
    try {
      const res=await fetch(`/api/submissions/${id}/review`,{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({decision,reviewer,comment})})
      const data=await res.json()
      if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`)
      setNotice(`Review decision saved: ${decision}`)
      setComment('')
      await refresh()
      await loadHistory(id)
    } catch(e) {setNotice(e instanceof Error ? e.message : String(e))}
    finally {setActionBusy(false)}
  }
  async function revalidateAll() {
    if (!window.confirm('Rerun Stage 5 QC on all demo records? Failed approvals will be flagged for revalidation; audit history is preserved.')) return
    setActionBusy(true)
    try {
      const res = await fetch('/api/qc/revalidate-all', {method:'POST'})
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`)
      setNotice(`Revalidated ${data.checked} records; ${data.flagged_approvals} approved records flagged`)
      await refresh()
      if (chosen) await loadHistory(chosen)
    } catch(e) {setNotice(e instanceof Error ? e.message : String(e))}
    finally {setActionBusy(false)}
  }
  async function reopen(id:string) {
    if (!comment.trim()) {setNotice('Enter a reason for reopening in Review comment');return}
    setActionBusy(true)
    try {
      const res=await fetch(`/api/submissions/${id}/reopen`, {method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({reviewer,comment})})
      const data=await res.json()
      if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`)
      setNotice(data.source_owned ? 'Reopened: correct the record in Survey123, then allow auto-sync to update QC' : 'Reopened: use Correct fields to fix GPS and rerun QC')
      setComment('')
      await refresh()
      await loadHistory(id)
    } catch(e) {setNotice(e instanceof Error ? e.message : String(e))}
    finally {setActionBusy(false)}
  }
  const selected=rows.find(r=>r.id===chosen)

  return (
    <div className="app-shell eep-paged" data-page={page}>
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand"><span className="brand-mark"><Activity size={22}/></span><div><strong>EEP–SEMS</strong><small>Engineering Intelligence</small></div></div>
        <nav aria-label="Workspaces">
          {NAV_GROUPS.map(group => <div className="workspace-group" key={group.label}>
            <div className="nav-section">{group.label}</div>
            {group.pages.map(item => <a key={item.page} className={`nav-link ${page===item.page?'active':''}`} href={`#${item.page}`} aria-current={page===item.page?'page':undefined}>{item.label}</a>)}
          </div>)}
          <div className="workspace-group">
            <div className="nav-section">Administration</div>
            <span className="nav-unavailable">Account management unavailable</span>
          </div>
        </nav>
        <div className="sidebar-bottom"><span className="connection-dot"/> Local demonstration <small>Not production authenticated</small></div>
      </aside>
      <main className="main-content" id="workspace">
        <header className="topbar"><div><div className="eyebrow">EEP–SEMS / {NAV_PAGES[page].section}</div><h1>{NAV_PAGES[page].title}</h1><p>{NAV_PAGES[page].subtitle}</p></div><div className="header-side"><button className="secondary-button" type="button" disabled={actionBusy} onClick={()=>void revalidateAll()}><ShieldCheck size={16}/> Revalidate all QC</button><span className="demo-pill">DEMO MODE</span><button className="secondary-button" onClick={() => void refresh()} disabled={busy}><RefreshCw size={16} className={busy ? 'spin' : ''}/> Refresh</button></div></header>
        {error && <div className="error-banner"><AlertTriangle size={18}/>{error}</div>}
        <section className="metrics" id="overview-panel">
          <div className="metric"><div className="metric-icon purple"><Database size={21}/></div><span>Submissions received</span><strong>{summary.total.toLocaleString()}</strong><small>Stored in local SQLite</small></div>
          <div className="metric"><div className="metric-icon green"><CheckCircle2 size={21}/></div><span>QC passed</span><strong>{summary.passed.toLocaleString()}</strong><small>Basic demo rules only</small></div>
          <div className="metric"><div className="metric-icon amber"><AlertTriangle size={21}/></div><span>Requires review</span><strong>{summary.review_required.toLocaleString()}</strong><small>Issues detected automatically</small></div>
          <div className="metric"><div className="metric-icon blue"><ShieldCheck size={21}/></div><span>QC pass rate</span><strong>{summary.total ? `${Math.round(summary.passed / summary.total * 100)}%` : '—'}</strong><small>{summary.approved ?? 0} approved in demo register</small></div>
        </section>
        <section className="two-column" id="asset-tools">
          <div className="panel" id="mapping"><div className="panel-header"><div><h2>Asset location map</h2><p>{mapped.length} records with valid coordinates</p></div><span className="mini-tag">OSM Basemap</span></div>
            <div className="map-wrap"><MapContainer key={page} center={[8.98, 38.76]} zoom={10} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}><TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />{mapped.map(r => <CircleMarker key={r.id} center={[r.latitude, r.longitude]} radius={9} pathOptions={{ color: r.status === 'PASSED' ? '#0f8f73' : '#d38d20', weight: 2, fillColor: r.status === 'PASSED' ? '#27b494' : '#f4b95c', fillOpacity: .9 }}><Popup><strong>{r.asset_code}</strong><br/>{r.substation}<br/>{r.status}<br/>{r.issues.join('; ') || 'No QC issues'}</Popup></CircleMarker>)}</MapContainer></div>
            <div className="map-foot"><span><i className="legend-dot green-dot"/>QC passed</span><span><i className="legend-dot amber-dot"/>Needs review</span><small>Markers are submitted test records, not verified EEP assets.</small></div></div>
          <div className="panel form-panel" id="new-submission"><div className="panel-header"><div><h2>New asset submission</h2><p>Submit a test record to the Python QC engine</p></div></div><form onSubmit={submit} className="form-grid">
            <label>Asset code<input required value={form.asset_code} onChange={e=>setForm({...form,asset_code:e.target.value})} placeholder="EEP-CB-003"/></label>
            <label>Asset type<select value={form.asset_type} onChange={e=>setForm({...form,asset_type:e.target.value})}><option value="equipment">Equipment</option><option value="tower">Tower</option><option value="substation">Substation</option><option value="bay">Bay</option></select></label>
            <label>Substation<input required value={form.substation} onChange={e=>setForm({...form,substation:e.target.value})}/></label>
            <label>Bay code<input value={form.bay_code} onChange={e=>setForm({...form,bay_code:e.target.value})} placeholder="BAY-02"/></label>
            <label>Voltage (kV)<input type="number" step="any" value={form.voltage_kv} onChange={e=>setForm({...form,voltage_kv:e.target.value})}/></label>
            <label>Latitude<input type="number" step="any" value={form.latitude} onChange={e=>setForm({...form,latitude:e.target.value})}/></label>
            <label>Longitude<input type="number" step="any" value={form.longitude} onChange={e=>setForm({...form,longitude:e.target.value})}/></label>
            <button className="primary-button" type="submit" disabled={saving}><Send size={16}/>{saving ? 'Submitting...' : 'Submit and run QC'}</button>
          </form>{notice && <div className="notice" role="status">{notice}</div>}</div>
        </section>
        <section className="panel records" id="records"><div className="panel-header"><div><h2>Latest submissions</h2><p>Live data from your FastAPI / SQLite backend · Last refresh: {lastUpdated || '—'}</p></div><div className="table-tools"><input aria-label="Search submissions" placeholder="Search assets..." value={search} onChange={e=>setSearch(e.target.value)}/><select aria-label="Filter QC status" value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All statuses</option><option value="PASSED">Passed</option><option value="REVIEW_REQUIRED">Needs review</option></select></div></div>
          <div className="table-scroll"><table><thead><tr><th>Asset code</th><th>Asset type</th><th>Substation / bay</th><th>Voltage</th><th>QC status</th><th>Issues</th><th>Review</th><th>Actions</th></tr></thead><tbody>{visible.map(r=><tr key={r.id}><td className="asset-name">{r.asset_code}</td><td>{r.asset_type}</td><td>{r.substation}<small>{r.bay_code || 'No bay'}</small></td><td>{r.voltage_kv ?? '—'} kV</td><td><span className={`status ${r.status === 'PASSED' ? 'pass' : 'review'}`}>{r.status === 'PASSED' ? 'Passed' : r.status.replace('_', ' ')}</span></td><td className="issue-cell">{r.issues.length ? r.issues.join(' · ') : '—'}</td><td><span className={`status ${r.review_status==='APPROVED'?'pass':'review'}`}>{r.review_status??'PENDING'}</span></td><td><div className="action-pair"><button type="button" onClick={()=>void loadHistory(r.id)}>Review / correct</button></div></td></tr>)}{!visible.length && <tr><td colSpan={8} className="empty">No matching records. Submit an asset to start your QC dashboard.</td></tr>}</tbody></table></div></section>
        <section className="panel reviewer-panel" id="review">
          <div className="panel-header"><div><h2>Supervisor review, correction & audit</h2><p>Choose Review in the table to inspect one submitted record.</p></div><span className="mini-tag">DEMO ONLY · NO AUTHENTICATION</span></div>
          {notice && <div className="notice" role="status">{notice}</div>}
          {!selected ? <p className="review-empty">Select a record using the Review button in the submissions table.</p> : <div className="review-grid">
            <div className="review-fields">
              <h3>{selected.asset_code} — {selected.substation}</h3>
              <p>QC: <strong>{selected.status}</strong> · Decision: <strong>{selected.review_status??'PENDING'}</strong></p>
              <p><small>Source: {source === 'SURVEY123' ? 'Survey123 (edit location in ArcGIS)' : source === 'LOCAL' ? 'Local demonstration record' : 'Not verified; corrections unavailable'}</small></p>
              {selected.issues.length ? <ul>{selected.issues.map((issue,i)=><li key={i}>{issue}</li>)}</ul> : <p className="okay-message">No current QC issues.</p>}
              {editing===selected.id && source === 'LOCAL' ? <form onSubmit={saveCorrection} className="edit-grid">
                <label>Asset code<input value={editForm.asset_code} onChange={e=>setEditForm({...editForm,asset_code:e.target.value})}/></label>
                <label>Asset type<input value={editForm.asset_type} onChange={e=>setEditForm({...editForm,asset_type:e.target.value})}/></label>
                <label>Substation<input value={editForm.substation} onChange={e=>setEditForm({...editForm,substation:e.target.value})}/></label>
                <label>Bay code<input value={editForm.bay_code} onChange={e=>setEditForm({...editForm,bay_code:e.target.value})}/></label>
                <label>Voltage kV<input type="number" step="any" value={editForm.voltage_kv} onChange={e=>setEditForm({...editForm,voltage_kv:e.target.value})}/></label>
                <label>Latitude<input type="number" step="any" value={editForm.latitude} onChange={e=>setEditForm({...editForm,latitude:e.target.value})}/></label>
                <label>Longitude<input type="number" step="any" value={editForm.longitude} onChange={e=>setEditForm({...editForm,longitude:e.target.value})}/></label>
                <div className="action-pair"><button type="submit" disabled={actionBusy}>Save & rerun QC</button><button type="button" onClick={()=>setEditing(null)}>Cancel</button></div>
              </form> : <div className="review-actions">
                <label>Reviewer (demo identity)<input value={reviewer} onChange={e=>setReviewer(e.target.value)}/></label>
                <label>Review comment<input value={comment} onChange={e=>setComment(e.target.value)} placeholder="Reason for decision"/></label>
                <div className="action-pair">
                  <button type="button" disabled={actionBusy||selected.status!=='PASSED'||selected.review_status==='APPROVED'} onClick={()=>void review(selected.id,'APPROVED')}>Approve passed QC</button>
                  <button type="button" disabled={actionBusy||selected.review_status==='APPROVED'} onClick={()=>void review(selected.id,'REJECTED')}>Reject / return</button>
                  <button type="button" disabled={selected.review_status==='APPROVED'||source !== 'LOCAL'} onClick={()=>{setEditing(selected.id);setEditForm(toForm(selected))}}>Correct fields</button>
                  <button type="button" disabled={actionBusy||!['APPROVED','NEEDS_REVALIDATION'].includes(selected.review_status??'')} onClick={()=>void reopen(selected.id)}>Reopen approval</button>
                </div>
              </div>}
            </div>
            <div className="audit-panel"><h3>Audit trail</h3>{history.length ? <ol>{history.map(h=><li key={h.id}><strong>{h.event_type}</strong><small>{h.actor} · {new Date(h.created_at).toLocaleString()}</small>{h.comment && <p>{h.comment}</p>}</li>)}</ol> : <p>No audit events recorded yet for this submission.</p>}</div>
          </div>}
        </section>
        {/* EEP_STAGE11_ASSET_INTELLIGENCE */}
        <div className="nav-module" id="intelligence-page"><AssetIntelligence /></div>
        <div className="nav-module" id="routing-page"><QCRouting /></div>
        <div className="nav-module" id="response-page"><ResponseMonitoring /></div>
        <div className="nav-module" id="fieldops-page"><FieldOperations /></div>
        <div className="nav-module" id="ref-substations-page"><AddisReferenceRegistry kind="substations" /></div>
        <div className="nav-module" id="ref-towers-page"><AddisReferenceRegistry kind="towers" /></div>
        <div className="nav-module" id="ref-network-page"><AddisReferenceRegistry kind="lines" /></div>
        <div className="nav-module" id="ref-qc-page"><AddisReferenceRegistry kind="exceptions" /></div>
        <div className="nav-module" id="reconciliation-page"><ReconciliationWorkspace /></div>
        <div className="nav-module" id="acceptance-page"><AcceptanceWorkspace /></div>
        <div className="nav-module" id="dispatch-page"><DispatchControl /></div>
        <div className="nav-module" id="surveyors-page">{page === 'surveyors' && <SurveyorRegistry />}</div>
        <div className="nav-module" id="tasks-page">{page === 'tasks' && <TaskRegister />}</div>
        <div className="nav-module" id="relationships-page"><RelationshipRegistry /></div>
        <section className="nav-report-panel" id="reports-page" aria-label="Reports and evidence">
          <div className="nav-report-header"><h2>Engineering reports & governance</h2><p>Access live backend exports. Reports remain separate from authoritative ArcGIS asset records.</p></div>
          <div className="nav-report-grid">
            <a href="/api/acceptance/export.csv" className="nav-report-link">Acceptance register CSV <span>Stage 9</span></a>
            <a href="/api/engineering-report/csv" className="nav-report-link">Engineering QC CSV <span>Stage 7</span></a>
            <a href="/api/governance/export.csv" className="nav-report-link">Evidence verification register <span>Stage 8</span></a>
            <a href="/api/dispatch/export.csv" className="nav-report-link">Dispatch case export <span>Stage 10 — verify endpoint in API docs</span></a>
            <a href="/docs" className="nav-report-link">API documentation <span>Backend</span></a>
          </div>
          <p className="nav-report-note">A 404 means the corresponding backend route is unavailable; no report counts are fabricated.</p>
        </section>
        <footer>EEP–SEMS • Two-day proof of concept • Demo review identity only • No ArcGIS Enterprise write-back or production authorization</footer>
      </main>
    </div>
  )
}
