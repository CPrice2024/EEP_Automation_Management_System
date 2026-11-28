import { useEffect, useState, type FormEvent } from 'react'

type Station = { substation_guid:string;substation_code:string;name:string;eep_region:string;reference_status:string }
type Bay = {bay_guid:string;substation_guid:string;substation_name:string;bay_code:string;bay_type:string;voltage_kv:number|null;reference_status:string}
type Preview = {submission_id:string;asset_code:string;current_qc_status:string;current_review_status:string;relationship_status:string;messages:string[];candidate_bay_guid?:string}
type Submission = {id:string;asset_code:string}
const styles = {
  input: { padding:'10px', border:'1px solid #cbd5e1',borderRadius:7,minWidth:130,flex:'1 1 150px' } as const,
  button: { padding:'10px 14px',border:'1px solid #9ac6d5',borderRadius:7,background:'#e9f6fb',cursor:'pointer',fontWeight:600 } as const,
  section: {background:'#fff',padding:22,border:'1px solid #e1e8ef',borderRadius:14,marginTop:20} as const,
  row: {display:'flex',flexWrap:'wrap' as const,gap:10,marginTop:12,alignItems:'center'} as const,
}

export default function RelationshipRegistry() {
  const [stations,setStations]=useState<Station[]>([])
  const [bays,setBays]=useState<Bay[]>([])
  const [previews,setPreviews]=useState<Preview[]>([])
  const [submissions,setSubmissions]=useState<Submission[]>([])
  const [notice,setNotice]=useState('')
  const [loading,setLoading]=useState(false)
  const [code,setCode]=useState('')
  const [name,setName]=useState('')
  const [region,setRegion]=useState('')
  const [station,setStation]=useState('')
  const [bayCode,setBayCode]=useState('')
  const [bayType,setBayType]=useState('LINE')
  const [voltage,setVoltage]=useState('')
  const [asset,setAsset]=useState('')
  const [bay,setBay]=useState('')
  async function refresh(){
    setLoading(true)
    try {
      const [r,p,s]=await Promise.all([fetch('/api/relationships/registry'),fetch('/api/relationships/qc-preview'),fetch('/api/submissions')])
      if(!r.ok||!p.ok||!s.ok) throw new Error('Stage 6 API unavailable. Restart FastAPI and check its startup logs.')
      const registry=await r.json()
      setStations(registry.substations);setBays(registry.bays)
      setPreviews(await p.json());setSubmissions((await s.json()).map((a:Submission)=>({id:a.id,asset_code:a.asset_code})))
    }catch(e){setNotice(e instanceof Error ? e.message : String(e))}
    finally {setLoading(false)}
  }
  useEffect(()=>{void refresh()},[])
  async function send(path:string,payload:object){
    try {
      const r=await fetch('/api/relationships/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
      const data=await r.json()
      if(!r.ok) throw new Error(typeof data.detail==='string'?data.detail:`HTTP ${r.status}`)
      setNotice('Saved as DRAFT. This does not verify an EEP engineering relationship.')
      await refresh()
      return true
    }catch(e){setNotice(e instanceof Error ? e.message : String(e));return false}
  }
  async function saveStation(e:FormEvent){e.preventDefault();if(await send('substations',{code,name,eep_region:region})){setCode('');setName('');setRegion('')}}
  async function saveBay(e:FormEvent){e.preventDefault();if(await send('bays',{substation_guid:station,bay_code:bayCode,bay_type:bayType,voltage_kv:voltage?Number(voltage):null})){setBayCode('');setVoltage('')}}
  async function saveLink(e:FormEvent){e.preventDefault();if(await send('links',{submission_id:asset,bay_guid:bay})){setAsset('');setBay('')}}
  return <section id="relationship-registry" style={{marginTop:24}}>
    <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',gap:12,flexWrap:'wrap'}}>
      <div><h2 style={{margin:0,color:'#18314e'}}>Stage 6 · Substation / Bay Relationship Registry</h2><p style={{color:'#66758a',margin:'5px 0'}}>Separate DRAFT reference tables. Existing QC and approvals are unchanged.</p></div>
      <button style={styles.button} type="button" disabled={loading} onClick={()=>void refresh()}>{loading?'Loading…':'Refresh references'}</button>
    </div>
    {notice&&<p role="status" style={{padding:12,background:'#fff4dd',borderRadius:8}}>{notice}</p>}
    <div style={styles.section}><h3 style={{margin:0}}>1 · Add a draft substation</h3>
      <form style={styles.row} onSubmit={saveStation}>
        <input style={styles.input} required value={code} onChange={e=>setCode(e.target.value)} placeholder="Reference code (e.g. DEMO-SS-01)" aria-label="Substation code" />
        <input style={styles.input} required value={name} onChange={e=>setName(e.target.value)} placeholder="Substation name (e.g. Kality I)" aria-label="Substation name" />
        <input style={styles.input} value={region} onChange={e=>setRegion(e.target.value)} placeholder="EEP region (optional)" aria-label="EEP region" />
        <button style={styles.button} type="submit">Add DRAFT substation</button>
      </form>
      <p style={{fontSize:13,color:'#64748b'}}>Do not enter invented EEP GUIDs. New rows use locally generated IDs and remain unverified.</p>
    </div>
    <div style={styles.section}><h3 style={{margin:0}}>2 · Add a draft bay to a substation</h3>
      <form style={styles.row} onSubmit={saveBay}>
        <select style={styles.input} value={station} required onChange={e=>setStation(e.target.value)} aria-label="Parent substation"><option value="">Select parent substation</option>{stations.map(s=><option key={s.substation_guid} value={s.substation_guid}>{s.name} — {s.substation_code}</option>)}</select>
        <input style={styles.input} required value={bayCode} onChange={e=>setBayCode(e.target.value)} placeholder="Bay code" aria-label="Bay code" />
        <select style={styles.input} value={bayType} onChange={e=>setBayType(e.target.value)} aria-label="Bay type">{['LINE','TRANSFORMER','BUS_COUPLER','BUS_SECTION','FEEDER','OTHER'].map(x=><option key={x} value={x}>{x.replaceAll('_',' ')}</option>)}</select>
        <input style={styles.input} type="number" step="any" min="0.001" value={voltage} onChange={e=>setVoltage(e.target.value)} placeholder="Voltage kV (optional)" aria-label="Bay voltage" />
        <button style={styles.button} type="submit">Add DRAFT bay</button>
      </form>
    </div>
    <div style={styles.section}><h3 style={{margin:0}}>3 · Link existing submission to a draft bay</h3>
      <form style={styles.row} onSubmit={saveLink}>
        <select style={styles.input} required value={asset} onChange={e=>setAsset(e.target.value)} aria-label="Asset submission"><option value="">Select asset</option>{submissions.map(s=><option key={s.id} value={s.id}>{s.asset_code}</option>)}</select>
        <select style={styles.input} required value={bay} onChange={e=>setBay(e.target.value)} aria-label="Registry bay"><option value="">Select matching bay</option>{bays.map(b=><option key={b.bay_guid} value={b.bay_guid}>{b.substation_name} / {b.bay_code}</option>)}</select>
        <button style={styles.button} type="submit">Save DRAFT link</button>
      </form>
      <p style={{fontSize:13,color:'#64748b'}}>The API rejects links when the submission's substation or bay code differs from the selected registry record.</p>
    </div>
    <div style={styles.section}><h3 style={{marginTop:0}}>Draft reference inventory</h3>
      <p>{stations.length} substations · {bays.length} bays · All unverified</p>
      <div style={{overflowX:'auto'}}><table style={{width:'100%',borderCollapse:'collapse'}}><thead><tr><th style={{textAlign:'left'}}>Substation</th><th style={{textAlign:'left'}}>Bay</th><th style={{textAlign:'left'}}>Bay type</th><th style={{textAlign:'left'}}>Voltage</th><th>Status</th></tr></thead><tbody>
        {bays.map(b=><tr key={b.bay_guid}><td>{b.substation_name}</td><td>{b.bay_code}</td><td>{b.bay_type}</td><td>{b.voltage_kv??'—'}</td><td>DRAFT</td></tr>)}
        {!bays.length&&<tr><td colSpan={5}>No bays registered. Create one only from known test or approved reference data.</td></tr>}
      </tbody></table></div>
    </div>
    <div style={styles.section}><h3 style={{marginTop:0}}>Relationship QC preview (advisory)</h3>
      <div style={{overflowX:'auto'}}><table style={{width:'100%',borderCollapse:'collapse'}}><thead><tr><th style={{textAlign:'left'}}>Asset</th><th style={{textAlign:'left'}}>Stage 5 QC</th><th style={{textAlign:'left'}}>Relationship review</th><th style={{textAlign:'left'}}>Detail</th></tr></thead><tbody>
        {previews.map(p=><tr key={p.submission_id}><td>{p.asset_code}</td><td>{p.current_qc_status}</td><td>{p.relationship_status}</td><td>{p.messages.join('; ')}</td></tr>)}
        {!previews.length&&<tr><td colSpan={4}>No submissions available</td></tr>}
      </tbody></table></div>
      <p style={{fontSize:13,color:'#64748b'}}>REFERENCE_DATA_PENDING is not a passing engineering verdict. No Stage 5 approvals are modified by this preview.</p>
    </div>
  </section>
}
