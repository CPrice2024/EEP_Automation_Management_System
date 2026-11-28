"""Validate and patch Stage 14 EEP navigation; never modify backend/database."""
from pathlib import Path
import shutil,datetime,sys
root=Path(sys.argv[1]).resolve()
app=root/'frontend/src/App.tsx'
css=root/'frontend/src/NavigationEnhancement.css'
component=root/'frontend/src/AddisReferenceRegistry.tsx'
for p in (app,css,component):
 if not p.is_file():raise SystemExit(f'Missing prerequisite: {p}; no files modified.')
s=app.read_text(encoding='utf-8'); styles=css.read_text(encoding='utf-8')
if 'EEP_ADDIS_REGISTRY_V1' in s:
 print('Addis Registry already installed; nothing changed.');sys.exit(0)
anchors=["import FieldOperations from './FieldOperations'", "  reports: { title:","    reports:'reports', governance:'reports'",'        <div className="nav-section">QUALITY & GOVERNANCE</div>','<div className="nav-module" id="fieldops-page"><FieldOperations /></div>',"const NAV_PAGES = {", "type NavPage = keyof typeof NAV_PAGES"]
for a in anchors:
 if s.count(a)!=1:raise SystemExit(f'Incompatible layout; expected one anchor {a!r}, found {s.count(a)}. No changes made.')
s="import AddisReferenceRegistry from './AddisReferenceRegistry'\n"+s
s=s.replace("  reports: { title:","  'ref-substations': { title: 'Substation registry', subtitle: 'Addis power reference inventory', section: 'Reference assets' },\n  'ref-towers': { title: 'Transmission towers', subtitle: 'Read-only tower master register', section: 'Reference assets' },\n  'ref-network': { title: 'Transmission network', subtitle: 'Tower-derived line relationships', section: 'Reference assets' },\n  'ref-qc': { title: 'Reference QC findings', subtitle: 'Engineering reference exceptions', section: 'Reference assets' },\n  reports: { title:",1)
s=s.replace("    reports:'reports', governance:'reports'", "    'ref-substations':'ref-substations','ref-towers':'ref-towers',\n    'ref-network':'ref-network','ref-qc':'ref-qc',\n    reports:'reports', governance:'reports'",1)
nav='        <div className="nav-section">QUALITY & GOVERNANCE</div>'
s=s.replace(nav,'''        {/* EEP_ADDIS_REGISTRY_V1 */}
        <div className="nav-section">ADDIS POWER REFERENCE</div>
        <a className={`nav-link ${page==='ref-substations'?'active':''}`} href="#ref-substations" aria-current={page==='ref-substations'?'page':undefined}>Substation registry</a>
        <a className={`nav-link ${page==='ref-towers'?'active':''}`} href="#ref-towers" aria-current={page==='ref-towers'?'page':undefined}>Transmission towers</a>
        <a className={`nav-link ${page==='ref-network'?'active':''}`} href="#ref-network" aria-current={page==='ref-network'?'page':undefined}>Transmission network</a>
        <a className={`nav-link ${page==='ref-qc'?'active':''}`} href="#ref-qc" aria-current={page==='ref-qc'?'page':undefined}>Reference QC findings</a>
'''+nav,1)
module='<div className="nav-module" id="fieldops-page"><FieldOperations /></div>'
s=s.replace(module,module+'''
        <div className="nav-module" id="ref-substations-page"><AddisReferenceRegistry kind="substations" /></div>
        <div className="nav-module" id="ref-towers-page"><AddisReferenceRegistry kind="towers" /></div>
        <div className="nav-module" id="ref-network-page"><AddisReferenceRegistry kind="lines" /></div>
        <div className="nav-module" id="ref-qc-page"><AddisReferenceRegistry kind="exceptions" /></div>''',1)
styles+='''
/* EEP_ADDIS_REGISTRY_V1 - reference dataset workspaces */
.eep-paged[data-page="ref-substations"] #ref-substations-page,
.eep-paged[data-page="ref-towers"] #ref-towers-page,
.eep-paged[data-page="ref-network"] #ref-network-page,
.eep-paged[data-page="ref-qc"] #ref-qc-page {display:block!important}
'''
stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(app,app.with_name(f'App_before_addis_{stamp}.tsx.bak'))
shutil.copy2(css,css.with_name(f'NavigationEnhancement_before_addis_{stamp}.css.bak'))
app.write_text(s,encoding='utf-8');css.write_text(styles,encoding='utf-8')
print('Addis reference registry frontend installed. Four pages: #ref-substations, #ref-towers, #ref-network, #ref-qc')
