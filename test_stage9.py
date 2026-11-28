import tempfile,sys,sqlite3,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'backend'))
import relationship_registry as rr
import stage9_acceptance as s9
import stage8_governance as s8
with tempfile.TemporaryDirectory() as tmp:
    rr.DB = Path(tmp)/'test.db'
    db=sqlite3.connect(rr.DB)
    db.execute('''CREATE TABLE submissions (id TEXT PRIMARY KEY,asset_code TEXT,asset_type TEXT,substation TEXT,bay_code TEXT,voltage_kv REAL,latitude REAL,longitude REAL,status TEXT,issues TEXT,created_at TEXT,review_status TEXT,updated_at TEXT)''')
    def add(i,code,status,issues):
        db.execute('INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',(i,code,'equipment','Kality I','BAY-02',132,8.9,38.7,status,json.dumps(issues),'2026-11-25T00:00:00Z','APPROVED','2026-11-25T00:00:00Z'))
    add('a','S123-CB-001','PASSED',[])
    add('b','EEP-CB-002','REVIEW_REQUIRED',['QC-003: Missing or invalid coordinates'])
    db.commit();db.close()
    summary=s9.acceptance_summary()
    assert summary['total_assets']==2,summary
    assert summary['acceptance_states']['REFERENCE_PENDING']==1,summary
    assert summary['acceptance_states']['CORRECTION_REQUIRED']==1,summary
    assert summary['field_revisit_candidates']==1,summary
    guid=rr.create_substation(rr.SubstationCreate(code='DEMO-KALITY',name='Kality I'))['substation_guid']
    rr.create_bay(rr.BayCreate(substation_guid=guid,bay_code='BAY-02',bay_type='FEEDER',voltage_kv=132))
    summary2=s9.acceptance_summary()
    assert summary2['acceptance_states']==summary['acceptance_states'],summary2
    result=s9.acceptance_record('a')
    assert result['acceptance_state']=='REFERENCE_PENDING' and result['evidence_state']=='EVIDENCE_NOT_REGISTERED'
    s8.setup()
    with rr.conn() as db:
        bay=db.execute('SELECT bay_guid FROM sems_bay_registry').fetchone()[0]
    for t,g in [('SUBSTATION',guid),('BAY',bay)]:
        s8.submit_evidence(s8.EvidenceInput(reference_type=t,reference_guid=g,evidence_type='DRAWING',evidence_reference='DOC-'+t,evidence_description='Demo source document reference',submitted_by='Test User'))
    result=s9.acceptance_record('a')
    assert result['evidence_state']=='EVIDENCE_SUBMITTED_UNVERIFIED',result
    assert result['acceptance_state']=='REFERENCE_PENDING',result
    with rr.conn() as db:
        assert db.execute('SELECT review_status FROM submissions WHERE id="a"').fetchone()[0]=='APPROVED'
    print('PASSED:',json.dumps(summary2,indent=2))
