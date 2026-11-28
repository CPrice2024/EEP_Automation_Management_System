"""Install Stage 13 navigation additively. Validates anchors before making changes."""
from pathlib import Path
import datetime,shutil,sys
root=Path(sys.argv[1]).resolve()
app=root/'frontend/src/App.tsx';css=root/'frontend/src/NavigationEnhancement.css';comp=root/'frontend/src/ResponseMonitoring.tsx'
for p in (app,css,comp):
    if not p.exists():raise SystemExit(f'Missing {p}; frontend unchanged')
s=app.read_text(encoding='utf-8')
if 'EEP_STAGE13_RESPONSE_MONITORING' in s:
    print('Stage 13 navigation already present');sys.exit(0)
required=['EEP_STAGE12_QC_ROUTING',"import QCRouting from './QCRouting'", "  routing: { title:",'<div className="nav-module" id="routing-page"><QCRouting /></div>']
for anchor in required:
    if anchor not in s:raise SystemExit(f'Expected Stage 12 navigation missing: {anchor}; frontend unchanged')
nav='        <a className={`nav-link ${page===\'routing\'?\'active\':\'\'}`'
if nav not in s:raise SystemExit('Expected routing nav item missing; frontend unchanged')
alias="    routing:'routing', 'qc-routing':'routing',"
if alias not in s:raise SystemExit('Expected routing alias missing; frontend unchanged')
s="import ResponseMonitoring from './ResponseMonitoring'\n"+s
s=s.replace("  routing: { title:","  response: { title: 'Response monitoring', subtitle: 'Surveyor accountability, SLA and evidence register', section: 'Field operations' },\n  routing: { title:",1)
s=s.replace(alias,"    response:'response', 'response-monitoring':'response',\n"+alias,1)
s=s.replace(nav,'''        {/* EEP_STAGE13_RESPONSE_MONITORING */}
        <a className={`nav-link ${page==='response'?'active':''}`} aria-current={page==='response'?'page':undefined} href="#response">Response monitoring</a>
'''+nav,1)
anchor='<div className="nav-module" id="routing-page"><QCRouting /></div>'
s=s.replace(anchor,anchor+'\n        <div className="nav-module" id="response-page"><ResponseMonitoring /></div>',1)
style='\n/* EEP_STAGE13_RESPONSE_MONITORING */\n.eep-paged[data-page="response"] #response-page{display:block!important}\n'
now=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(app,app.with_name(f'App_before_stage13_{now}.tsx.bak'))
shutil.copy2(css,css.with_name(f'NavigationEnhancement_before_stage13_{now}.css.bak'))
app.write_text(s,encoding='utf-8');css.write_text(css.read_text(encoding='utf-8')+style,encoding='utf-8')
print('Stage 13 frontend navigation installed: #response')
