"""Stage 14: read-only geographic field-operations planning for EEP-SEMS.

Uses Stage 10 dispatch and submissions from existing SQLite database.
No assignment, routing, ArcGIS write-back, authentication or production approval.
"""
import csv
import io
import json
import math
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from relationship_registry import conn
from stage10_dispatch import db_init

router = APIRouter(prefix='/api/field-operations', tags=['Stage 14 - Field Operations Map (DEMO)'])

# Broad Ethiopia coordinate screen only. Not a substation/premises boundary check.
ETHIOPIA_BBOX = (3.0, 15.2, 32.5, 48.2) # min lat, max lat, min lon, max lon
CLOSED_STATES = {'DEMO_VERIFIED_CLOSED'}


def valid_coordinate(lat, lon):
    try:
        a=float(lat); b=float(lon)
        return (math.isfinite(a) and math.isfinite(b) and (a,b)!=(0.0,0.0)
                and ETHIOPIA_BBOX[0]<=a<=ETHIOPIA_BBOX[1]
                and ETHIOPIA_BBOX[2]<=b<=ETHIOPIA_BBOX[3])
    except (ValueError, TypeError):
        return False


def _rows():
    db_init()
    with conn() as db:
        records=db.execute('''
        SELECT c.case_id,c.submission_id,c.rule_code,c.title,c.category,c.priority,c.status,
               c.created_at,c.updated_at,c.source_globalid,c.source_layer,
               s.asset_code,s.asset_type,s.substation,s.bay_code,s.latitude,s.longitude,
               t.task_id,t.surveyor_id,t.due_at,t.assigned_at,
               u.display_name AS assignee_name,u.team AS assignee_team
        FROM sems_dispatch_cases c
        LEFT JOIN submissions s ON s.id=c.submission_id
        LEFT JOIN sems_dispatch_tasks t ON t.case_id=c.case_id
        LEFT JOIN sems_dispatch_staff u ON u.staff_id=t.surveyor_id
        ORDER BY c.created_at DESC
        ''').fetchall()
    now=datetime.now(timezone.utc)
    out=[]
    for r in records:
        d=dict(r)
        # No inference that desk-review or unassigned tasks are approved field deployments.
        is_field=d['category']=='FIELD_REVISIT'
        location_ok=valid_coordinate(d['latitude'],d['longitude'])
        try:
            due=datetime.fromisoformat(d['due_at'].replace('Z','+00:00')).astimezone(timezone.utc) if d['due_at'] else None
        except (ValueError, TypeError):
            due=None
        d['overdue']=bool(due and now>due and d['status'] not in CLOSED_STATES)
        d['location_valid']=location_ok
        d['field_visit_candidate']=is_field
        d['map_eligible']=is_field and location_ok
        d['latitude']=float(d['latitude']) if location_ok else None
        d['longitude']=float(d['longitude']) if location_ok else None
        d['location_note']=('Broad coordinate screen passed; site not verified' if location_ok
                            else 'Missing, invalid, or outside Ethiopia screening bounds')
        d['dispatch_authorized']=False
        out.append(d)
    return out


@router.get('/status')
def status():
    return {'stage':14,'read_only':True,'authenticated':False,'arcgis_writeback':False,
            'route_optimization':False,'automatic_dispatch':False,'location_screen':'broad Ethiopia bbox only',
            'notice':'Points are source-submitted approximate coordinates, not verified facility locations. No field assignment authorization.'}


@router.get('/summary')
def summary():
    rows=_rows(); field=[r for r in rows if r['field_visit_candidate']]
    return {'total_cases':len(rows),'field_revisit_candidates':len(field),
            'mapped_field_candidates':sum(r['map_eligible'] for r in rows),
            'unmapped_field_candidates':sum(not r['map_eligible'] for r in field),
            'non_field_review_cases':len(rows)-len(field),
            'unassigned_field_candidates':sum(not r['task_id'] for r in field),
            'overdue_field_candidates':sum(r['overdue'] for r in field),
            'by_priority':dict(Counter(r['priority'] for r in field)),
            'not_authorized_dispatch':True,'demo_only':True}


@router.get('/cases')
def cases(category: str = Query(default='ALL', pattern='^(ALL|FIELD_REVISIT|DESK_REVIEW|REFERENCE_REVIEW)$'),
          mapped: str = Query(default='ALL', pattern='^(ALL|MAPPED|UNMAPPED)$')):
    rows=_rows()
    if category!='ALL':rows=[r for r in rows if r['category']==category]
    if mapped=='MAPPED':rows=[r for r in rows if r['map_eligible']]
    if mapped=='UNMAPPED':rows=[r for r in rows if not r['map_eligible']]
    return rows


@router.get('/geojson')
def geojson():
    rows=[r for r in _rows() if r['map_eligible']]
    return {'type':'FeatureCollection','features':[
        {'type':'Feature','id':r['case_id'],'geometry':{'type':'Point','coordinates':[r['longitude'],r['latitude']]},
         'properties':{k:r[k] for k in ('case_id','submission_id','asset_code','substation','category',
              'priority','status','assignee_name','due_at','overdue','rule_code','location_note')}}
        for r in rows],
        'metadata':{'crs':'EPSG:4326','coordinate_order':'longitude,latitude',
                    'screening':'broad Ethiopia bounding box, not verified site',
                    'scope':'FIELD_REVISIT candidates only; not dispatch authorization'}}


@router.get('/export.csv')
def export():
    rows=_rows()
    cols=['case_id','asset_code','submission_id','substation','bay_code','category','priority','status',
          'assignee_name','due_at','overdue','latitude','longitude','map_eligible','location_note','rule_code']
    buf=io.StringIO(); writer=csv.DictWriter(buf,fieldnames=cols,extrasaction='ignore')
    writer.writeheader(); writer.writerows(rows)
    return StreamingResponse(iter([buf.getvalue().encode('utf-8-sig')]),media_type='text/csv; charset=utf-8',
                             headers={'Content-Disposition':'attachment; filename="EEP_SEMS_Stage14_Field_Operations.csv"',
                                      'Cache-Control':'no-store'})
