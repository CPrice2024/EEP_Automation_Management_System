import {useEffect,useState} from 'react'
import './ReconciliationWorkspace.css'

type Row={submission_id:string;asset_code:string;asset_type:string;submitted_substation:string;match_status:string;match_type:string;reference_key:string;reference_name:string;recommended_action:string}
type Summary={live_submissions:number;reference_substations:number;reference_towers:number;submissions_screened:number;candidate_rows:number;by_status:Record<string,number>;note:string}
const ROOT='/api/reconciliation'
async function get<T>(url:string):Promise<T>{const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error(`${r.status} ${await r.text()}`);return r.json()}
export default function ReconciliationWorkspace(){
 const [summary,setSummary]=useState<Summary|null>(null)
 const [rows,setRows]=useState<Row[]>([])
 const [error,setError]=useState('')
 const [filter,setFilter]=useState('ALL')
 const [busy,setBusy]=useState(false)
 const [refresh,setRefresh]=useState(0)
 useEffect(()=>{let active=true;setBusy(true);setError('');Promise.all([get<Summary>(`${ROOT}/summary`),get<{items:Row[]}>(`${ROOT}/submissions?limit=500`)]).then(([s,r])=>{if(active){setSummary(s);setRows(r.items)}}).catch(e=>{if(active)setError(String(e))}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[refresh])
 const results=filter==='ALL'?rows:rows.filter(r=>r.match_status===filter)
 return <div className="recon15"><header><div><small>ENGINEERING INTELLIGENCE · ADDIS REFERENCE</small><h2>Cross-dataset reconciliation</h2><p>Compare current submissions with the unverified Addis power reference workbook.</p></div><button onClick={()=>setRefresh(n=>n+1)} disabled={busy}>Refresh</button></header>
 <div className="recon15-note"><strong>Advisory / read-only.</strong> A candidate match is not an accepted asset or an approved identity. No ArcGIS edits, automatic merges or field dispatches are performed.</div>
 {error&&<p className="recon15-error">API connection error: {error}. Verify FastAPI and /api/reconciliation/status.</p>}
 <section className="recon15-metrics"><article><b>{summary?.live_submissions??'—'}</b><span>Current submissions</span></article><article><b>{summary?.reference_substations??'—'}</b><span>Reference stations</span></article><article><b>{summary?.reference_towers?.toLocaleString()??'—'}</b><span>Reference towers</span></article><article><b>{summary?.candidate_rows??'—'}</b><span>Reconciliation results</span></article></section>
 <div className="recon15-tools"><label>Match status <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All results</option>{Object.keys(summary?.by_status||{}).map(s=><option value={s} key={s}>{s} ({summary?.by_status[s]})</option>)}</select></label><a href={`${ROOT}/export.csv`}>Export review CSV</a><a href="#ref-qc">Reference QC findings</a></div>
 <div className="recon15-scroll"><table><thead><tr><th>Submitted asset</th><th>Asset class</th><th>Submitted station</th><th>Match status</th><th>Reference ID</th><th>Review action</th></tr></thead><tbody>{results.map((r,i)=><tr key={`${r.submission_id}-${r.reference_key}-${i}`}><td>{r.asset_code}</td><td>{r.asset_type}</td><td>{r.submitted_substation}</td><td><span className="recon15-pill">{r.match_status.replaceAll('_',' ')}</span></td><td>{r.reference_key||'—'}</td><td>{r.recommended_action}</td></tr>)}{!results.length&&<tr><td colSpan={6}>{busy?'Loading…':'No results for this filter.'}</td></tr>}</tbody></table></div>
 <footer>{summary?.note||'Unlinked reference towers are not evidence of missing field assets.'} <a href="#intelligence">Asset Intelligence</a> · <a href="#ref-towers">Tower registry</a></footer>
 </div>
}
