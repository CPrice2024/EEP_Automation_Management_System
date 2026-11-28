"""Safe, idempotent adapter for known Stage 11 paged navigation. No database changes."""
from pathlib import Path
import datetime,shutil,sys
root=Path(sys.argv[1]).resolve()
app=root/'frontend/src/App.tsx';css=root/'frontend/src/NavigationEnhancement.css';comp=root/'frontend/src/QCRouting.tsx'
if not all(p.exists() for p in (app,css,comp)):raise SystemExit('Missing Stage 11 frontend or Stage 12 components; no source changes made')
s=app.read_text(encoding='utf-8')
if 'EEP_STAGE12_QC_ROUTING' in s: print('Stage 12 frontend already installed');sys.exit(0)
required=["import AssetIntelligence from './AssetIntelligence'",'EEP_STAGE11_ASSET_INTELLIGENCE',"  intelligence: { title:",'<div className="nav-module" id="intelligence-page">']
if any(x not in s for x in required):raise SystemExit('Stage 11 paged navigation not found; no changes made')
nav='        <a className={`nav-link ${page===\'intelligence\'?\'active\':\'\'}`'
if nav not in s:raise SystemExit('Expected navigation link missing; no changes made')
s="import QCRouting from './QCRouting'\n"+s
s=s.replace("  intelligence: { title:","  routing: { title: 'QC case routing', subtitle: 'Preview engineering findings and prepare unassigned response cases', section: 'Field operations' },\n  intelligence: { title:",1)
# avoid brittle hash alias mapping: add routing resolution to existing alias parser safely
anchor="    intelligence:'intelligence', 'asset-intelligence':'intelligence', 'qc-queue':'intelligence',"
if anchor in s:s=s.replace(anchor,"    routing:'routing', 'qc-routing':'routing',\n"+anchor,1)
else:raise SystemExit('Unexpected routing parser: no changes made')
s=s.replace(nav,"        {/* EEP_STAGE12_QC_ROUTING */}\n        <a className={`nav-link ${page==='routing'?'active':''}`} aria-current={page==='routing'?'page':undefined} href=\"#routing\">QC case routing</a>\n"+nav,1)
anchor='        <div className="nav-module" id="intelligence-page"><AssetIntelligence /></div>'
if anchor not in s:raise SystemExit('Missing intelligence page module; no changes made')
s=s.replace(anchor,anchor+'\n        <div className="nav-module" id="routing-page"><QCRouting /></div>',1)
style='\n/* EEP_STAGE12_QC_ROUTING */\n.eep-paged[data-page="routing"] #routing-page{display:block!important}\n'
ts=datetime.datetime.now().strftime('%Y%m%d_%H%M%S');shutil.copy2(app,app.with_name(f'App_before_stage12_{ts}.tsx.bak'));shutil.copy2(css,css.with_name(f'NavigationEnhancement_before_stage12_{ts}.css.bak'))
app.write_text(s,encoding='utf-8');css.write_text(css.read_text(encoding='utf-8')+style,encoding='utf-8')
print('Stage 12 frontend navigation installed; backups created. Open http://localhost:5173/#routing')
