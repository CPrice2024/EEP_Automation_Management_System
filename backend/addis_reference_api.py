"""Read-only reference API for imported Addis Ababa power data. No existing EEP-SEMS tables modified."""
from fastapi import APIRouter, HTTPException, Query
from pathlib import Path
import sqlite3, json

router = APIRouter(prefix='/api/reference-addis', tags=['Addis Ababa Reference Data'])
DB = Path(__file__).with_name('addis_power_reference.db')

def connect():
    if not DB.exists():
        raise HTTPException(503, 'Reference database not installed')
    conn = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def page(table, limit, offset, where='', args=()):
    with connect() as con:
        total = con.execute('SELECT count(*) FROM '+table+(' WHERE '+where if where else ''), args).fetchone()[0]
        items = [dict(r) for r in con.execute('SELECT * FROM '+table+(' WHERE '+where if where else '')+' ORDER BY source_row LIMIT ? OFFSET ?', (*args,limit,offset))]
        for r in items:
            if 'source_json' in r: r['source']=json.loads(r.pop('source_json'))
        return {'total': total, 'limit': limit, 'offset': offset, 'items':items, 'reference_status':'UNVERIFIED'}

@router.get('/status')
def status():
    with connect() as con:
        m=dict(con.execute('SELECT key,value FROM source_meta').fetchall())
        return {'source':m['filename'],'sha256':m['sha256'],'status':'UNVERIFIED','substations':con.execute('SELECT count(*) FROM ref_substations').fetchone()[0],'towers':con.execute('SELECT count(*) FROM ref_towers').fetchone()[0],'reference_lines':con.execute('SELECT count(*) FROM ref_lines').fetchone()[0],'review_findings':con.execute('SELECT count(*) FROM import_exceptions').fetchone()[0],'policy':m['import_policy']}

@router.get('/substations')
def substations(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
    return page('ref_substations',limit,offset)

@router.get('/towers')
def towers(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0),line_key:str|None=None,barcode:str|None=None):
    conditions=[]; args=[]
    if line_key:conditions.append('ref_line_key=?');args.append(line_key)
    if barcode:conditions.append('barcode=?');args.append(barcode)
    return page('ref_towers',limit,offset,' AND '.join(conditions),tuple(args))

@router.get('/lines')
def lines(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
    with connect() as con:
        data=[dict(r) for r in con.execute('SELECT * FROM ref_lines ORDER BY ref_line_key LIMIT ? OFFSET ?',(limit,offset))]
        for r in data:r['source']=json.loads(r.pop('source_json'))
        return {'total':con.execute('SELECT count(*) FROM ref_lines').fetchone()[0],'items':data,'limit':limit,'offset':offset}

@router.get('/exceptions')
def exceptions(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0),code:str|None=None):
    with connect() as con:
        clause=' WHERE issue_code=?' if code else ''
        args=(code,) if code else ()
        return {'total':con.execute('SELECT count(*) FROM import_exceptions'+clause,args).fetchone()[0],'items':[dict(r) for r in con.execute('SELECT * FROM import_exceptions'+clause+' ORDER BY id LIMIT ? OFFSET ?',(*args,limit,offset))],'limit':limit,'offset':offset}

@router.get('/geojson')
def geojson(kind:str=Query('substation',pattern='^(substation|tower)$'),limit:int=Query(500,ge=1,le=5000),offset:int=Query(0,ge=0)):
    table='ref_substations' if kind=='substation' else 'ref_towers'
    with connect() as con:
        data=con.execute(f'SELECT * FROM {table} ORDER BY source_row LIMIT ? OFFSET ?',(limit,offset)).fetchall()
        feats=[]
        for r in data:
            z=dict(r)
            if z['latitude'] is None or z['longitude'] is None:continue
            source=json.loads(z.pop('source_json'))
            properties={k:v for k,v in z.items() if k not in ('latitude','longitude')}
            properties['source_row']=r['source_row']
            feats.append({'type':'Feature','geometry':{'type':'Point','coordinates':[r['longitude'],r['latitude']]},'properties':properties})
        return {'type':'FeatureCollection','features':feats,'reference_status':'UNVERIFIED','source_coordinate_crs':'WGS84 assumed from lon/lat; not verified against authoritative metadata'}
