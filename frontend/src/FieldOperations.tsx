import { useEffect, useMemo, useState } from 'react'
import './FieldOperations.css'

type Summary = {total_cases:number;field_revisit_candidates:number;mapped_field_candidates:number;unmapped_field_candidates:number;non_field_review_cases:number;unassigned_field_candidates:number;overdue_field_candidates:number}
type Case = {case_id:string;submission_id:string;asset_code:string|null;substation:string|null;rule_code:string;title:string;category:string;priority:string;status:string;assignee_name:string|null;due_at:string|null;overdue:boolean;map_eligible:boolean;location_valid:boolean;latitude:number|null;longitude:number|null;location_note:string;dispatch_authorized:boolean}
async function get<T>(path:string):Promise<T> { const response=await fetch(path,{cache:'no-store'});if(!response.ok)throw Error(`${response.status} ${await response.text()}`);return response.json() }
const PRIORITY:Record<string,number>={CRITICAL:0,HIGH:1,MEDIUM:2,LOW:3}
export default function FieldOperations(){
 const [summary,setSummary]=useState<Summary|null>(null)
 const [cases,setCases]=useState<Case[]>([])
 const [selected,setSelected]=useState('')
 const [filter,setFilter]=useState('FIELD_REVISIT')
 const [search,setSearch]=useState('')
 const [error,setError]=useState('')
 const [loading,setLoading]=useState(false)
 async function reload(){setLoading(true);setError('');try{const [s,c]=await Promise.all([get<Summary>('/api/field-operations/summary'),get<Case[]>('/api/field-operations/cases')]);setSummary(s);setCases(c)}catch(e){setError(String(e))}finally{setLoading(false)}}
 useEffect(()=>{void reload()},[])
 const rows=useMemo(()=>cases.filter(x=>(filter==='ALL'||x.category===filter)&&`${x.asset_code||''} ${x.substation||''} ${x.rule_code} ${x.assignee_name||''}`.toLowerCase().includes(search.toLowerCase())).sort((a,b)=>(PRIORITY[a.priority]??9)-(PRIORITY[b.priority]??9)),[cases,filter,search])
 const visibleMap=rows.filter(x=>x.map_eligible&&x.latitude!==null&&x.longitude!==null)
 const active=rows.find(x=>x.case_id===selected)??rows[0]
 // Geographic scatter plot: no invented streets, route distances or background maps.
 const lats=visibleMap.map(x=>x.latitude as number),lons=visibleMap.map(x=>x.longitude as number)
 const loLat=Math.min(...lats,8), hiLat=Math.max(...lats,10),loLon=Math.min(...lons,37),hiLon=Math.max(...lons,40)
 const ypad=Math.max((hiLat-loLat)*.15,.015), xpad=Math.max((hiLon-loLon)*.15,.015)
 const plotX=(lon:number)=>40+((lon-(loLon-xpad))/((hiLon+xpad)-(loLon-xpad)))*560
 const plotY=(lat:number)=>305-((lat-(loLat-ypad))/((hiLat+ypad)-(loLat-ypad)))*275
 return <section className="fo14">
  <header><div><small>STAGE 14 · FIELD OPERATIONS · READ-ONLY</small><h2>Geographic dispatch planning</h2><p>Review source-linked field QC cases by location, priority and assignment. Supervisor dispatch remains in Stage 10.</p></div><button type="button" disabled={loading} onClick={()=>void reload()}>{loading?'Refreshing…':'Refresh'}</button></header>
  <div className="fo14-warning">Planning view only. Coordinates are submitted survey values screened against broad Ethiopia bounds—not verified substation locations. No driving routes, real-time tracking or authorized field dispatch.</div>
  <div className="fo14-kpis">{([['All QC cases',summary?.total_cases],['Field candidates',summary?.field_revisit_candidates],['Mapped candidates',summary?.mapped_field_candidates],['Missing / invalid GPS',summary?.unmapped_field_candidates],['Unassigned field cases',summary?.unassigned_field_candidates],['Overdue field cases',summary?.overdue_field_candidates]] as const).map(([name,value])=><article key={name}><b>{value??'—'}</b><span>{name}</span></article>)}</div>
  {error&&<div className="fo14-error">Backend unavailable: {error}. Start FastAPI on port 8000 and confirm Stage 14 is installed.</div>}
  <div className="fo14-toolbar"><label>Case type <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="FIELD_REVISIT">Field revisit candidates</option><option value="ALL">All cases (map plots field only)</option><option value="DESK_REVIEW">Desk reviews</option><option value="REFERENCE_REVIEW">Reference reviews</option></select></label><label>Search <input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Asset, substation, surveyor…"/></label><a href="/api/field-operations/export.csv">Export case CSV</a><a href="/api/field-operations/geojson" download="EEP_Field_Candidates.geojson">Export GeoJSON</a><a href="#dispatch">Open dispatch control</a></div>
  <div className="fo14-columns"><div className="fo14-map"><div className="fo14-boxheading"><h3>Geographic case distribution</h3><small>WGS 84 point plot · not a basemap</small></div><svg viewBox="0 0 640 335" role="img" aria-label="Longitude-latitude point distribution of submitted field revisit candidates">
   <rect x="40" y="30" width="560" height="275" fill="none" stroke="currentColor" opacity=".28"/>
   {[0,.25,.5,.75,1].map(t=><g key={t}><line x1={40+t*560} y1="30" x2={40+t*560} y2="305" stroke="currentColor" opacity=".10"/><line x1="40" y1={30+t*275} x2="600" y2={30+t*275} stroke="currentColor" opacity=".10"/></g>)}
   {visibleMap.map(x=><g key={x.case_id} onClick={()=>setSelected(x.case_id)} className="fo14-point" role="button" tabIndex={0} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setSelected(x.case_id)}}} aria-label={`Select ${x.asset_code||x.case_id}`}><circle cx={plotX(x.longitude as number)} cy={plotY(x.latitude as number)} r={x.case_id===active?.case_id?9:6} fill={x.overdue?'#bd4a3a':x.priority==='CRITICAL'?'#bd4a3a':'#167f83'} stroke="white" strokeWidth="2"/><title>{x.asset_code||x.case_id} · {x.priority} · {x.substation||'Unspecified substation'}</title></g>)}
   <text x="320" y="329" textAnchor="middle" fontSize="11" fill="currentColor">Longitude (°E)</text><text x="13" y="170" transform="rotate(-90 13 170)" textAnchor="middle" fontSize="11" fill="currentColor">Latitude (°N)</text>
  </svg>{visibleMap.length===0&&<p className="fo14-empty">No field revisit cases with usable source coordinates. Unmapped cases remain in the worklist below.</p>}
  <small>{visibleMap.length} plotted candidate(s); coincident coordinates may overlap. No road routing or inferred positions.</small></div>
  <aside className="fo14-detail"><h3>Selected case</h3>{active?<><b>{active.asset_code||'Asset not found'}</b><dl><dt>Issue</dt><dd>{active.rule_code}</dd><dt>Substation</dt><dd>{active.substation||'Unspecified'}</dd><dt>Priority</dt><dd>{active.priority}</dd><dt>Category</dt><dd>{active.category}</dd><dt>Status</dt><dd>{active.status}</dd><dt>Surveyor</dt><dd>{active.assignee_name||'Not assigned'}</dd><dt>Due</dt><dd>{active.due_at?new Date(active.due_at).toLocaleString():'No deadline'}</dd><dt>Coordinates</dt><dd>{active.map_eligible?`${active.latitude?.toFixed(6)}, ${active.longitude?.toFixed(6)}`:'Missing or invalid'}</dd></dl><p className="fo14-small">{active.location_note}</p>{active.map_eligible&&<a href={`https://www.openstreetmap.org/?mlat=${active.latitude}&mlon=${active.longitude}#map=16/${active.latitude}/${active.longitude}`} target="_blank" rel="noopener noreferrer">View submitted point in OpenStreetMap</a>}</>:<p>Select a QC case to view its fieldwork information.</p>}</aside></div>
  <div className="fo14-table"><h3>QC case worklist ({rows.length})</h3><table><thead><tr><th>Asset / issue</th><th>Category</th><th>Priority</th><th>Location</th><th>Surveyor</th><th>Deadline</th></tr></thead><tbody>{rows.map(x=><tr key={x.case_id} onClick={()=>setSelected(x.case_id)} className={active?.case_id===x.case_id?'fo14-active':''}><td><b>{x.asset_code||'Unknown asset'}</b><small>{x.rule_code}</small></td><td>{x.category.replaceAll('_',' ')}</td><td>{x.priority}</td><td>{x.map_eligible?'Coordinate screened':'Unmapped / desk review'}</td><td>{x.assignee_name||'Unassigned'}</td><td>{x.due_at?new Date(x.due_at).toLocaleDateString():'—'}{x.overdue?' · overdue':''}</td></tr>)}{!rows.length&&<tr><td colSpan={6}>No cases match the selected filters. This does not certify the asset inventory.</td></tr>}</tbody></table></div>
 </section>
}
