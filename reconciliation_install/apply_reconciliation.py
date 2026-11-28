"""Fail-closed additive patch for known Stage 14 + Addis registry layout."""
from pathlib import Path
import sys, shutil,datetime
root=Path(sys.argv[1]).resolve()
main=root/'backend/main.py';app=root/'frontend/src/App.tsx';css=root/'frontend/src/NavigationEnhancement.css'
for p in [main,app,css,root/'backend/stage_reconciliation.py',root/'frontend/src/ReconciliationWorkspace.tsx']:
    if not p.is_file():raise SystemExit(f'Missing required file: {p}. No project source modified.')
m=main.read_text(encoding='utf-8'); a=app.read_text(encoding='utf-8'); styles=css.read_text(encoding='utf-8')
marker='EEP_RECONCILIATION_V1'
if marker in a and 'include_router(reconciliation_router)' in m:
    print('Reconciliation already installed: no changes.');sys.exit(0)
if marker in a or 'include_router(reconciliation_router)' in m:
    raise SystemExit('Partial previous installation: check App.tsx and main.py manually; no changes made.')
anchors=["import AddisReferenceRegistry from './AddisReferenceRegistry'", "  'ref-qc': { title:", "    'ref-network':'ref-network','ref-qc':'ref-qc',",'        <div className="nav-section">ADDIS POWER REFERENCE</div>','<div className="nav-module" id="ref-qc-page"><AddisReferenceRegistry kind="exceptions" /></div>']
for x in anchors:
    if a.count(x)!=1:raise SystemExit(f'Incompatible navigation anchor {x!r}: found {a.count(x)}. No changes made.')
if 'app = FastAPI(' not in m and 'app=FastAPI(' not in m:
    raise SystemExit('main.py does not contain recognized FastAPI instance; no changes made')
a="import ReconciliationWorkspace from './ReconciliationWorkspace'\n"+a
a=a.replace("  'ref-qc': { title:","  reconciliation: { title: 'Asset reconciliation', subtitle: 'Compare imported assets against Survey123 submissions', section: 'Engineering intelligence' },\n  'ref-qc': { title:",1)
a=a.replace("    'ref-network':'ref-network','ref-qc':'ref-qc',", "    reconciliation:'reconciliation', 'asset-reconciliation':'reconciliation',\n    'ref-network':'ref-network','ref-qc':'ref-qc',",1)
nav='        <div className="nav-section">ADDIS POWER REFERENCE</div>'
a=a.replace(nav,"        {/* EEP_RECONCILIATION_V1 */}\n        <a className={`nav-link ${page==='reconciliation'?'active':''}`} href=\"#reconciliation\" aria-current={page==='reconciliation'?'page':undefined}>Asset reconciliation</a>\n"+nav,1)
view='<div className="nav-module" id="ref-qc-page"><AddisReferenceRegistry kind="exceptions" /></div>'
a=a.replace(view,view+'\n        <div className="nav-module" id="reconciliation-page"><ReconciliationWorkspace /></div>',1)
styles+='\n/* EEP_RECONCILIATION_V1 */\n.eep-paged[data-page="reconciliation"] #reconciliation-page{display:block!important}\n'
m+='\n# EEP_RECONCILIATION_V1: advisory, read-only cross-dataset matching\nfrom stage_reconciliation import router as reconciliation_router\napp.include_router(reconciliation_router)\n'
stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
for p in [main,app,css]:shutil.copy2(p,p.with_name(p.name+f'.before_reconciliation_{stamp}.bak'))
for p,data in [(main,m),(app,a),(css,styles)]:p.write_text(data,encoding='utf-8')
print('Reconciliation installed. Read-only API /api/reconciliation/status and page #reconciliation')
print('Backup timestamp:',stamp)
