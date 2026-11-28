import { useEffect, useMemo, useState } from 'react'
import './AssetIntelligence.css'

type Asset = {id:string;asset_code:string;asset_type:string;substation:string;bay_code:string|null;voltage_kv:number|null;latitude:number|null;longitude:number|null;status:string;issues:string[];review_status?:string;created_at?:string;updated_at?:string}
type Acceptance = {submission_id:string;asset_code:string;acceptance_state:string;relationship_qc:string;evidence_state:string;attribute_qc:string;priority:string;blocking_reasons:string[];advisory_reasons:string[];needs_field_revisit:boolean;source_system?:string;source_globalid?:string}
type DispatchCase = {case_id:string;submission_id:string;rule_code:string;title:string;category:string;priority:string;status:string;assignee_name?:string|null;due_at?:string|null;overdue?:number|boolean}
type ApiState<T> = {data:T;error:string}

async function readJson<T>(path:string):Promise<T>{const response=await fetch(path,{cache:'no-store'});if(!response.ok)throw new Error(`${path}: HTTP ${response.status}`);return response.json() as Promise<T>}
function Badge({value}:{value:string}){const warning=/PENDING|REQUIRED|OPEN|OVERDUE|MISMATCH|UNVERIFIED|REJECT|ERROR|HIGH/i.test(value);return <span className={`ai-badge ${warning?'ai-warning':'ai-normal'}`}>{value.replaceAll('_',' ')}</span>}
function Lines({items,empty}:{items:string[];empty:string}){return items.length?<ul className="ai-list">{items.map((item,i)=><li key={`${i}-${item}`}>{item}</li>)}</ul>:<p className="ai-muted">{empty}</p>}

export default function AssetIntelligence(){
 const [assets,setAssets]=useState<ApiState<Asset[]>>({data:[],error:''})
 const [acceptance,setAcceptance]=useState<ApiState<Acceptance[]>>({data:[],error:''})
 const [dispatch,setDispatch]=useState<ApiState<DispatchCase[]>>({data:[],error:''})
 const [selected,setSelected]=useState<string>('')
 const [term,setTerm]=useState('')
 const [onlyAction,setOnlyAction]=useState(false)
 const [busy,setBusy]=useState(false)
 const [loaded,setLoaded]=useState(false)
 async function refresh(){
  setBusy(true)
  const [a,b,c]=await Promise.allSettled([readJson<Asset[]>('/api/submissions'),readJson<Acceptance[]>('/api/acceptance/records'),readJson<DispatchCase[]>('/api/dispatch/cases')])
  setAssets(a.status==='fulfilled'?{data:Array.isArray(a.value)?a.value:[],error:''}:{data:[],error:String(a.reason)})
  setAcceptance(b.status==='fulfilled'?{data:Array.isArray(b.value)?b.value:[],error:''}:{data:[],error:String(b.reason)})
  setDispatch(c.status==='fulfilled'?{data:Array.isArray(c.value)?c.value:[],error:''}:{data:[],error:String(c.reason)})
  setBusy(false);setLoaded(true)
 }
 useEffect(()=>{void refresh()},[])
 const acceptanceMap=useMemo(()=>new Map(acceptance.data.map(r=>[r.submission_id,r])),[acceptance.data])
 const caseMap=useMemo(()=>{const m=new Map<string,DispatchCase[]>();dispatch.data.forEach(c=>m.set(c.submission_id,[...(m.get(c.submission_id)||[]),c]));return m},[dispatch.data])
 const needsAction=(a:Asset)=>{const s=acceptanceMap.get(a.id);return a.status!=='PASSED'||(s? s.acceptance_state!=='ACCEPTANCE_READY':true)||Boolean((caseMap.get(a.id)||[]).some(c=>!c.status.includes('CLOSED')))}
 const candidates=useMemo(()=>assets.data.filter(a=>(!term||`${a.asset_code} ${a.substation} ${a.asset_type} ${a.bay_code||''}`.toLowerCase().includes(term.toLowerCase()))&&(!onlyAction||needsAction(a))),[assets.data,term,onlyAction,acceptanceMap,caseMap])
 const current=assets.data.find(a=>a.id===selected)||candidates[0]
 const qc=current?acceptanceMap.get(current.id):undefined
 const cases=current?caseMap.get(current.id)||[]:[]
 const countAction=assets.data.filter(needsAction).length
 return <section className="ai-workspace" aria-label="Asset intelligence and QC action queue">
  <div className="ai-heading"><div><p className="ai-eyebrow">STAGE 11 / READ-ONLY ENGINEERING WORKSPACE</p><h2>Asset intelligence & action queue</h2><p>One source-linked view of field records, acceptance screening, and dispatch responsibility.</p></div><button type="button" onClick={()=>void refresh()} disabled={busy}>{busy?'Refreshing…':'Refresh data'}</button></div>
  <div className="ai-kpis"><div><strong>{!loaded||assets.error?'—':assets.data.length}</strong><span>Source submissions</span></div><div><strong>{!loaded||assets.error||acceptance.error||dispatch.error?'—':countAction}</strong><span>Need assessment or action</span></div><div><strong>{!loaded||dispatch.error?'—':dispatch.data.length}</strong><span>Dispatch cases</span></div><div><strong>{!loaded||dispatch.error?'—':dispatch.data.filter(c=>Boolean(c.overdue)).length}</strong><span>Overdue cases</span></div></div>
  {assets.error&&<p className="ai-error">Asset source unavailable: {assets.error}</p>}
  {acceptance.error&&<p className="ai-notice">Acceptance API unavailable; showing source QC only. {acceptance.error}</p>}
  {dispatch.error&&<p className="ai-notice">Dispatch API unavailable; assignment information cannot be confirmed. {dispatch.error}</p>}
  <div className="ai-grid">
   <div className="ai-panel ai-browser"><div className="ai-panel-head"><h3>Asset queue</h3><span>{candidates.length} shown</span></div><label className="ai-search">Search by asset, substation, bay or type<input value={term} onChange={e=>setTerm(e.target.value)} placeholder="Search assets…"/></label><label className="ai-check"><input type="checkbox" checked={onlyAction} onChange={e=>setOnlyAction(e.target.checked)}/> Require attention</label>
    <div className="ai-items">{candidates.map(a=>{const state=acceptanceMap.get(a.id);return <button type="button" key={a.id} onClick={()=>setSelected(a.id)} className={`ai-item ${current?.id===a.id?'ai-selected':''}`}><span><b>{a.asset_code}</b><small>{a.substation} · {a.bay_code||'Bay unspecified'}</small></span><Badge value={state?.acceptance_state||a.status}/></button>})}{loaded&&candidates.length===0&&<p className="ai-muted">No matching records. Clear the search or attention filter.</p>}</div>
   </div>
   <div className="ai-panel ai-detail">
    {!current?<div className="ai-empty">{loaded?'No asset is available for inspection.':'Loading source records…'}</div>:<>
     <div className="ai-panel-head"><div><p className="ai-eyebrow">SOURCE RECORD</p><h3>{current.asset_code}</h3></div><Badge value={qc?.acceptance_state||'NOT_EVALUATED'}/></div>
     <div className="ai-fields"><div><span>Asset type</span><strong>{current.asset_type}</strong></div><div><span>Substation</span><strong>{current.substation}</strong></div><div><span>Bay</span><strong>{current.bay_code||'Missing'}</strong></div><div><span>Voltage</span><strong>{current.voltage_kv??'Unknown'} kV</strong></div><div><span>Basic QC</span><Badge value={current.status}/></div><div><span>Existing review</span><Badge value={current.review_status||'NOT_REVIEWED'}/></div><div><span>Relationship QC</span><Badge value={qc?.relationship_qc||'NOT_EVALUATED'}/></div><div><span>Evidence</span><Badge value={qc?.evidence_state||'NOT_EVALUATED'}/></div><div><span>Location (WGS84)</span><strong>{current.latitude??'—'}, {current.longitude??'—'}</strong></div><div><span>Source GlobalID</span><strong className="ai-mono">{qc?.source_globalid||'Not linked / unavailable'}</strong></div></div>
     <div className="ai-section"><h4>Blocking findings</h4><Lines items={[...(current.issues||[]),...(qc?.blocking_reasons||[])]} empty="No blocking findings returned by the available APIs. This does not certify engineering validity."/></div>
     <div className="ai-section"><h4>Reference and evidence advisories</h4><Lines items={qc?.advisory_reasons||[]} empty="No advisory details returned; a missing acceptance response is not a pass."/></div>
     <div className="ai-section"><h4>Assigned correction and dispatch cases</h4>{dispatch.error?<p className="ai-muted">Dispatch information is unavailable; linked cases cannot be confirmed.</p>:cases.length?cases.map(c=><div className="ai-case" key={c.case_id}><div><strong>{c.rule_code} · {c.title}</strong><p>{c.category} · Priority {c.priority} · {c.assignee_name||'Unassigned'}</p><small>{c.due_at?`Due: ${new Date(c.due_at).toLocaleString()}`:'No deadline assigned'}{c.overdue?' · OVERDUE':''}</small></div><Badge value={c.status}/></div>):<p className="ai-muted">No dispatch case linked to this submission. This does not mean the asset needs no further work.</p>}</div>
     <div className="ai-links"><a href="#acceptance">Open acceptance</a><a href="#review">Supervisor review</a><a href="#dispatch">Dispatch control</a><a href="#relationships">Reference registry</a></div>
    </>}
   </div>
  </div>
  <p className="ai-footer">Read-only Stage 11: no asset modifications, no automatic field dispatch, no engineering certification. Data reflects the latest successful fetch from your local backend.</p>
 </section>
}
