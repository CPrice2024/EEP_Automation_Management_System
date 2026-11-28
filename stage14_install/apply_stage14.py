"""Add Stage 14 navigation to the known Stage 13 EEP-SEMS frontend layout."""
from pathlib import Path
import datetime
import shutil
import sys

root=Path(sys.argv[1]).resolve()
app=root/'frontend/src/App.tsx'
css=root/'frontend/src/NavigationEnhancement.css'
component=root/'frontend/src/FieldOperations.tsx'
for path in (app,css,component):
    if not path.is_file():
        raise SystemExit(f'Missing prerequisite: {path}. Nothing changed.')
s=app.read_text(encoding='utf-8')
style=css.read_text(encoding='utf-8')
if 'EEP_STAGE14_FIELD_OPERATIONS' in s:
    print('Stage 14 frontend already installed. No changes.')
    sys.exit(0)
anchors=["import ResponseMonitoring from './ResponseMonitoring'", "  response: { title:", "    response:'response', 'response-monitoring':'response',", 'id="response-page"><ResponseMonitoring /></div>']
for anchor in anchors:
    if anchor not in s:
        raise SystemExit(f'Expected Stage 13 layout anchor missing: {anchor}; nothing changed. Upload App.tsx for an exact compatible patch.')
nav_anchor="        <a className={`nav-link ${page==='response'?'active':''}`}"
if nav_anchor not in s:
    raise SystemExit('Expected Stage 13 response nav link missing; nothing changed.')
s="import FieldOperations from './FieldOperations'\n"+s
s=s.replace('  response: { title:', "  fieldops: { title: 'Field operations map', subtitle: 'Spatial QC candidates and dispatch planning', section: 'Field operations' },\n  response: { title:",1)
s=s.replace("    response:'response', 'response-monitoring':'response',", "    fieldops:'fieldops', 'field-operations':'fieldops',\n    response:'response', 'response-monitoring':'response',",1)
s=s.replace(nav_anchor,"        {/* EEP_STAGE14_FIELD_OPERATIONS */}\n        <a className={`nav-link ${page==='fieldops'?'active':''}`} aria-current={page==='fieldops'?'page':undefined} href=\"#fieldops\">Field operations map</a>\n"+nav_anchor,1)
anchor='<div className="nav-module" id="response-page"><ResponseMonitoring /></div>'
s=s.replace(anchor,anchor+'\n        <div className="nav-module" id="fieldops-page"><FieldOperations /></div>',1)
style+='\n/* EEP_STAGE14_FIELD_OPERATIONS */\n.eep-paged[data-page="fieldops"] #fieldops-page{display:block!important}\n'
stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(app,app.with_name('App_before_stage14_'+stamp+'.tsx.bak'))
shutil.copy2(css,css.with_name('NavigationEnhancement_before_stage14_'+stamp+'.css.bak'))
app.write_text(s,encoding='utf-8')
css.write_text(style,encoding='utf-8')
print('Stage 14 frontend navigation installed. Open #fieldops')
