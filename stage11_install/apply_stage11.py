"""Non-destructive Stage 11 patch for an already-installed EEP_NAV_V1 App.tsx."""
import sys,shutil,datetime
from pathlib import Path
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path.cwd()
app=root/'frontend/src/App.tsx'
component=root/'frontend/src/AssetIntelligence.tsx'
css=root/'frontend/src/NavigationEnhancement.css'
if not app.exists() or not component.exists() or not css.exists():raise SystemExit('Missing App.tsx, AssetIntelligence.tsx, or NavigationEnhancement.css. Confirm package extracted at project root.')
s=app.read_text(encoding='utf-8')
if 'EEP_STAGE11_ASSET_INTELLIGENCE' in s:print('Stage 11 already installed; no change.');sys.exit(0)
required=["import './NavigationEnhancement.css'",'// EEP_NAV_V1',"  reports: { title:",'        <div className="nav-section">ASSET DATA</div>', '<div className="nav-module" id="acceptance-page">']
missing=[x for x in required if x not in s]
if missing:raise SystemExit('Stage 11 stopped: navigation structure unexpected: '+', '.join(missing))
# Assemble changed text entirely BEFORE backing up/writing source.
s="import AssetIntelligence from './AssetIntelligence'\n"+s
s=s.replace('  reports: { title:',"  intelligence: { title: 'Asset intelligence', subtitle: 'Source-linked engineering QC, acceptance and responsible cases', section: 'Quality assurance' },\n  reports: { title:",1)
s=s.replace("    reports:'reports', governance:'reports'", "    intelligence:'intelligence', 'asset-intelligence':'intelligence', 'qc-queue':'intelligence',\n    reports:'reports', governance:'reports'",1)
anchor='        <div className="nav-section">QUALITY & GOVERNANCE</div>'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\n        <a className={`nav-link ${page===\'intelligence\'?\'active\':\'\'}`} aria-current={page===\'intelligence\'?\'page\':undefined} href="#intelligence"><ShieldCheck size={18}/> Asset intelligence & QC</a>',1)
anchor='        <div className="nav-module" id="acceptance-page"><AcceptanceWorkspace /></div>'
assert s.count(anchor)==1
s=s.replace(anchor,'        {/* EEP_STAGE11_ASSET_INTELLIGENCE */}\n        <div className="nav-module" id="intelligence-page"><AssetIntelligence /></div>\n'+anchor,1)
extra='\n/* EEP_STAGE11_ASSET_INTELLIGENCE */\n.eep-paged[data-page="intelligence"] #intelligence-page{display:block!important}\n'
backup=app.with_name('App_before_stage11_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.tsx.bak')
shutil.copy2(app,backup)
cssbackup=css.with_name('NavigationEnhancement_before_stage11_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.css.bak')
shutil.copy2(css,cssbackup)
app.write_text(s,encoding='utf-8')
with css.open('a',encoding='utf-8') as f:f.write(extra)
print('Stage 11 frontend installed. Source backup:',backup.name)
print('Open: http://localhost:5173/#intelligence')
