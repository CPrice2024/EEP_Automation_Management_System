import {useEffect,useMemo,useState} from 'react'
import './AddisReferenceRegistry.css'

type Kind='substations'|'towers'|'lines'|'exceptions'
type Status={source:string;status:string;substations:number;towers:number;reference_lines:number;review_findings:number;policy:string}
type Result={total:number;limit:number;offset:number;items:Record<string,any>[];reference_status?:string}
const ROOT='/api/reference-addis'
const heading:Record<Kind,[string,string]>={
 substations:['Substation Registry','31 imported reference stations, including their original attributes'],
 towers:['Transmission Tower Registry','2,628 imported towers and their source transmission-line references'],
 lines:['Transmission Network','48 line groupings inferred from the imported tower register'],
 exceptions:['Engineering QC Review','Import exceptions requiring engineering investigation, not automatic dispatch']
}
const stringify=(v:unknown):string=>v===null||v===undefined||v===''?'—':typeof v==='object'?JSON.stringify(v):String(v)
const get=async<T,>(path:string):Promise<T>=>{const r=await fetch(path,{cache:'no-store'});if(!r.ok)throw new Error(`${r.status}: ${await r.text()}`);return r.json()}
const fields:Record<Kind,string[]>={
 substations:['substation_guid','substation_name','eep_region','latitude','longitude'],
 towers:['barcode','tower_number','ref_line_key','ref_line_name','latitude','longitude'],
 lines:['ref_line_key','ref_line_name','source_tower_count','from_substation_guid','to_substation_guid'],
 exceptions:['entity_type','source_row','issue_code','field_name','severity','observed_value']
}
const names:Record<string,string>={substation_guid:'Substation ID',substation_name:'Substation',eep_region:'EEP region',latitude:'Latitude',longitude:'Longitude',barcode:'Barcode',tower_number:'Tower no.',ref_line_key:'Line ID',ref_line_name:'Transmission line',source_tower_count:'Towers in dataset',from_substation_guid:'From station ID',to_substation_guid:'To station ID',entity_type:'Asset class',source_row:'Source row',issue_code:'Finding',field_name:'Field',severity:'Severity',observed_value:'Observed value'}
const labels=(k:string)=>names[k]||k.replaceAll('_',' ')

export default function AddisReferenceRegistry({kind}:{kind:Kind}){
 const [status,setStatus]=useState<Status|null>(null)
 const [data,setData]=useState<Result|null>(null)
 const [offset,setOffset]=useState(0)
 const [selected,setSelected]=useState<string>('')
 const [search,setSearch]=useState('')
 const [exactBarcode,setExactBarcode]=useState('')
 const [lineFilter,setLineFilter]=useState('')
 const [issueFilter,setIssueFilter]=useState('')
 const [loading,setLoading]=useState(false)
 const [error,setError]=useState('')
 const pageSize=kind==='towers'?100:kind==='exceptions'?50:100
 const [reloadKey,setReloadKey]=useState(0)
 useEffect(()=>{let alive=true;get<Status>(`${ROOT}/status`).then(s=>{if(alive)setStatus(s)}).catch(e=>{if(alive)setError(String(e))});return()=>{alive=false}},[reloadKey])
 useEffect(()=>{setOffset(0);setSelected('');setSearch('');setExactBarcode('');setLineFilter('');setIssueFilter('')},[kind])
 useEffect(()=>{
  let alive=true;setLoading(true);setError('')
  const q=new URLSearchParams({limit:String(pageSize),offset:String(offset)})
  if(kind==='towers'&&exactBarcode.trim())q.set('barcode',exactBarcode.trim())
  if(kind==='towers'&&lineFilter.trim())q.set('line_key',lineFilter.trim())
  if(kind==='exceptions'&&issueFilter.trim())q.set('code',issueFilter.trim())
  get<Result>(`${ROOT}/${kind}?${q}`).then(v=>{if(alive){setData(v);setSelected('')}}).catch(e=>{if(alive){setData(null);setError(String(e))}}).finally(()=>{if(alive)setLoading(false)})
  return()=>{alive=false}
 },[kind,offset,pageSize,exactBarcode,lineFilter,issueFilter,reloadKey])
 const rows=useMemo(()=> (data?.items||[]).filter(row=>!search.trim()||Object.values(row).some(value=>value!==null&&typeof value!=='object'&&String(value).toLowerCase().includes(search.trim().toLowerCase()))),[data,search])
 const key=(row:Record<string,any>)=>String(row.source_row??row.ref_line_key??row.id??'')
 const chosen=rows.find(r=>key(r)===selected)??rows[0]
 const canBack=offset>0,canNext=offset+pageSize<(data?.total??0)
 const geoKind=kind==='substations'?'substation':'tower'
 return <section className="ar15">
  <header className="ar15-head"><div><small>ADDIS ABABA POWER DATABASE · READ ONLY</small><h2>{heading[kind][0]}</h2><p>{heading[kind][1]}</p></div><button type="button" onClick={()=>setReloadKey(v=>v+1)} disabled={loading}>{loading?'Loading…':'Refresh records'}</button></header>
  <div className="ar15-alert"><strong>UNVERIFIED REFERENCE DATA.</strong> Source values are preserved from addis_ababa_power_database.xlsx; not EEP-certified. Existing Survey123 submissions, reviews, approvals and assignments are unchanged.</div>
  <div className="ar15-metrics">
   {[['Substations',status?.substations],['Towers',status?.towers],['Referenced lines',status?.reference_lines],['Review findings',status?.review_findings]].map(([label,n])=><article key={label}><b>{typeof n==='number'?n.toLocaleString():'—'}</b><span>{label}</span></article>)}
  </div>
  <nav className="ar15-tabs" aria-label="Reference dataset pages"><a href="#ref-substations" className={kind==='substations'?'is-active':''}>Substations</a><a href="#ref-towers" className={kind==='towers'?'is-active':''}>Towers</a><a href="#ref-network" className={kind==='lines'?'is-active':''}>Network</a><a href="#ref-qc" className={kind==='exceptions'?'is-active':''}>QC findings</a></nav>
  <div className="ar15-toolbar">
   <label>Find in current page<input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search displayed records" /></label>
   {kind==='towers'&&<><label>Exact barcode<input value={exactBarcode} onChange={e=>{setOffset(0);setExactBarcode(e.target.value)}} placeholder="e.g. EEP00059903"/></label><label>Line ID<input value={lineFilter} onChange={e=>{setOffset(0);setLineFilter(e.target.value)}} placeholder="e.g. TL-001"/></label></>}
   {kind==='exceptions'&&<label>Exact issue code<input value={issueFilter} onChange={e=>{setOffset(0);setIssueFilter(e.target.value)}} placeholder="REFERENCE_NOT_IN_WORKBOOK"/></label>}
   {(kind==='towers'||kind==='substations')&&<a href={`${ROOT}/geojson?kind=${geoKind}&limit=5000`} target="_blank" rel="noreferrer">Open GeoJSON</a>}
  </div>
  {error&&<div className="ar15-error">Could not load reference API: {error}. Check FastAPI and /api/reference-addis/status.</div>}
  <div className="ar15-layout"><div className="ar15-table"><div className="ar15-tabletop"><b>{data?.total?.toLocaleString()??'—'} source records</b><span>{data?.total?`${offset+1}–${Math.min(offset+pageSize,data.total)} of ${data.total}`:'No data'} · local search covers current page only</span></div>
  <div className="ar15-scroll"><table><thead><tr>{fields[kind].map(k=><th key={k}>{labels(k)}</th>)}</tr></thead><tbody>{rows.map(row=><tr key={key(row)} className={key(row)===key(chosen||{})?'is-selected':''} onClick={()=>setSelected(key(row))} tabIndex={0} onKeyDown={e=>{if(e.key==='Enter')setSelected(key(row))}}>{fields[kind].map(k=><td key={k} title={stringify(row[k])}>{stringify(row[k])}</td>)}</tr>)}{!rows.length&&<tr><td colSpan={fields[kind].length}>{loading?'Loading records…':'No records match your current search.'}</td></tr>}</tbody></table></div>
  <div className="ar15-pagination"><button type="button" disabled={!canBack||loading} onClick={()=>setOffset(o=>Math.max(0,o-pageSize))}>Previous</button><span>Page {Math.floor(offset/pageSize)+1} of {Math.max(1,Math.ceil((data?.total||0)/pageSize))}</span><button type="button" disabled={!canNext||loading} onClick={()=>setOffset(o=>o+pageSize)}>Next</button></div></div>
  <aside className="ar15-detail"><h3>Source record details</h3>{chosen?<><div className="ar15-detail-id">{stringify(chosen.substation_name||chosen.barcode||chosen.ref_line_name||chosen.issue_code)}</div><span className="ar15-tag">UNVERIFIED</span><dl>{Object.entries(chosen).filter(([k])=>k!=='source'&&k!=='source_json').map(([k,v])=><div key={k}><dt>{labels(k)}</dt><dd>{stringify(v)}</dd></div>)}</dl>{chosen.source&&<details><summary>Full original workbook fields ({Object.keys(chosen.source).length})</summary><dl>{Object.entries(chosen.source).map(([k,v])=><div key={k}><dt>{labels(k)}</dt><dd>{stringify(v)}</dd></div>)}</dl></details>}{kind==='exceptions'&&<p className="ar15-callout">Finding requires reviewer assessment. Do not create a field dispatch solely from this reference-data exception.</p>}{(kind==='substations'||kind==='towers')&&typeof chosen.latitude==='number'&&typeof chosen.longitude==='number'&&<a href={`https://www.openstreetmap.org/?mlat=${chosen.latitude}&mlon=${chosen.longitude}#map=14/${chosen.latitude}/${chosen.longitude}`} target="_blank" rel="noopener noreferrer">Inspect source coordinate ↗</a>}</>:<p>Select a source record to inspect its complete values.</p>}</aside></div>
  <footer className="ar15-footer">Read-only reference inventory. Network line groupings are derived from tower references, not surveyed line geometries. Duplicate barcodes and missing endpoint references need authoritative engineering reconciliation. <a href="#intelligence">Asset Intelligence</a> · <a href="#dispatch">Dispatch Control</a></footer>
 </section>
}
