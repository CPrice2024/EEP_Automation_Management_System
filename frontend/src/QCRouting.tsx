import {useEffect,useState} from 'react'
import './QCRouting.css'

type Candidate={submission_id:string;asset_code:string;substation:string;bay_code:string;rule_code:string;issue:string;title:string;suggested_team:string;category:string;priority:string;recommended_action:string;status:string;existing_case_id:string|null;existing_case_status:string|null}
type Preview={total_candidates:number;new_candidates:number;existing_cases:number;by_category:Record<string,number>;cases:Candidate[];notice:string}
type RunResult={dry_run:boolean;created_count:number;skipped_existing:number;would_create:number;notice:string}
async function json<T>(url:string,init?:RequestInit):Promise<T>{const r=await fetch(url,{cache:'no-store',...init});if(!r.ok){let message=await r.text();throw Error(`${r.status}: ${message.slice(0,250)}`)}return await r.json() as T}
export default function QCRouting(){
 const [data,setData]=useState<Preview|null>(null)
 const [includeRefs,setIncludeRefs]=useState(true)
 const [loading,setLoading]=useState(false)
 const [message,setMessage]=useState('')
 const [error,setError]=useState('')
 const [demoWrites,setDemoWrites]=useState(false)
 const [filter,setFilter]=useState('ALL')
 async function refresh(){setLoading(true);setError('');try{const [p,s]=await Promise.all([json<Preview>(`/api/routing/preview?include_reference_gaps=${includeRefs}`),json<{writes_enabled:boolean}>('/api/routing/status')]);setData(p);setDemoWrites(s.writes_enabled)}catch(e){setError(String(e))}finally{setLoading(false)}}
 useEffect(()=>{void refresh()},[includeRefs])
 async function create(){if(!window.confirm('Create unassigned Stage 10 planning cases for NEW QC candidates? No surveyor will be assigned or notified.'))return;setLoading(true);setError('');try{const r=await json<RunResult>('/api/routing/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({include_reference_gaps:includeRefs,dry_run:false})});setMessage(`Created ${r.created_count} planning case(s); skipped ${r.skipped_existing} existing case(s).`);await refresh()}catch(e){setError(String(e))}finally{setLoading(false)}}
 const rows=(data?.cases||[]).filter(r=>filter==='ALL'||r.status===filter)
 return <section className="qc12-root">
  <header className="qc12-header"><div><span className="qc12-eyebrow">STAGE 12 · PLANNING ONLY</span><h2>QC case routing</h2><p>Turn engineering findings into an actionable supervisor inbox—without automatic dispatch.</p></div><button onClick={()=>void refresh()} disabled={loading}>{loading?'Loading…':'Refresh'}</button></header>
  <div className="qc12-alert">Suggested teams are <b>not authenticated assignees</b>. A supervisor must inspect each case, select a real surveyor or data steward, and authorize fieldwork. Draft reference gaps are desk reviews.</div>
  <div className="qc12-kpis"><div><b>{data?.total_candidates??'—'}</b><span>Total findings</span></div><div><b>{data?.new_candidates??'—'}</b><span>New candidates</span></div><div><b>{data?.existing_cases??'—'}</b><span>Existing cases</span></div><div><b>{data?.by_category?.FIELD_REVISIT||0}</b><span>Potential field revisits</span></div></div>
  <div className="qc12-toolbar"><label><input type="checkbox" checked={includeRefs} onChange={e=>setIncludeRefs(e.target.checked)} /> Include reference-data desk reviews</label><label>Show <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All findings</option><option value="NEW">New only</option><option value="EXISTING">Already tracked</option></select></label><a href={`/api/routing/export.csv?include_reference_gaps=${includeRefs}`}>Export CSV</a><button disabled={loading||!demoWrites||!data?.new_candidates} onClick={()=>void create()}>Generate unassigned cases</button></div>
  {!demoWrites&&<p className="qc12-note">Case generation is disabled. It requires the local-only STAGE10_DEMO_WRITES=1 test setting; read-only preview remains available.</p>}
  {message&&<p className="qc12-success">{message}</p>}{error&&<p className="qc12-error">{error}</p>}
  <div className="qc12-tablewrap"><table><thead><tr><th>Asset</th><th>QC issue</th><th>Suggested owner</th><th>Response</th><th>Priority</th><th>Status</th></tr></thead><tbody>{rows.map(r=><tr key={`${r.submission_id}:${r.rule_code}`}><td><b>{r.asset_code}</b><small>{r.substation} · {r.bay_code||'No bay'}</small></td><td><b>{r.rule_code}</b><small title={r.issue}>{r.issue||'Rule requires review'}</small></td><td>{r.suggested_team.replaceAll('_',' ')}</td><td>{r.category.replaceAll('_',' ')}<small>{r.recommended_action}</small></td><td>{r.priority}</td><td><span className={`qc12-pill ${r.status==='NEW'?'qc12-new':''}`}>{r.status}</span>{r.existing_case_status&&<small>{r.existing_case_status}</small>}</td></tr>)}{!rows.length&&<tr><td colSpan={6}>No findings for the current selection. This does not certify asset validity.</td></tr>}</tbody></table></div>
  <footer><a href="#dispatch">Open dispatch control →</a> <a href="#intelligence">Inspect asset intelligence →</a><p>Planning records only. No ArcGIS edits, verified staff identity, official engineering sign-off, or automatic field assignment.</p></footer>
 </section>
}
