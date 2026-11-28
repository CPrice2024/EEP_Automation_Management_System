from pathlib import Path
import sys,re,shutil,datetime
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
p=root/'frontend'/'src'/'App.tsx'; css=root/'frontend'/'src'/'NavigationEnhancement.css'
if not p.exists(): raise SystemExit('App.tsx not found. Run from project root.')
s=p.read_text(encoding='utf-8')
if 'EEP_NAV_V1' in s: print('Navigation enhancement already installed.');sys.exit(0)
required=['<AcceptanceWorkspace />','<RelationshipRegistry />','<DispatchControl />','<aside className="sidebar">','<main className="main-content" id="overview">','<section className="metrics">','id="mapping"','id="new-submission"','id="records"','id="review"']
missing=[x for x in required if x not in s]
if missing: raise SystemExit('Navigation patch safely stopped. Missing expected Stage 10 anchors: '+', '.join(missing))
backup=p.with_name('App_before_navigation_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.tsx.bak')
shutil.copy2(p,backup)
# Keep existing imports and components; add navigation state and styling.
s="import './NavigationEnhancement.css'\n"+s
needle='export default function App() {'
new='''// EEP_NAV_V1 - page-level navigation; hash URLs work with Vite and browser back/forward.
const NAV_PAGES = {
  overview: { title: 'Operations overview', subtitle: 'System health and asset QC indicators', section: 'Monitoring' },
  assets: { title: 'Asset submissions', subtitle: 'Search and review source-linked engineering records', section: 'Data management' },
  map: { title: 'Geographic review', subtitle: 'Explore collected asset locations and spatial QC', section: 'Data management' },
  submit: { title: 'Test submission', subtitle: 'Create a local demonstration record', section: 'Data management' },
  review: { title: 'Supervisor review', subtitle: 'Review corrections, decisions and audit evidence', section: 'Quality assurance' },
  acceptance: { title: 'Engineering acceptance', subtitle: 'Engineering readiness and QC exception screening', section: 'Quality assurance' },
  relationships: { title: 'Asset relationships', subtitle: 'Substation and Bay reference registry', section: 'Quality assurance' },
  dispatch: { title: 'Surveyor dispatch', subtitle: 'QC cases, assignments, responses and deadlines', section: 'Field operations' },
  reports: { title: 'Reports and governance', subtitle: 'Engineering reporting and reference evidence', section: 'Management' },
} as const

type NavPage = keyof typeof NAV_PAGES
function pageFromHash(): NavPage {
  const raw = window.location.hash.replace(/^#/, '').toLowerCase()
  const aliases: Record<string, NavPage> = {
    overview:'overview', records:'assets', assets:'assets', mapping:'map', map:'map',
    'new-submission':'submit', submit:'submit', review:'review',
    'acceptance-workspace':'acceptance', acceptance:'acceptance',
    'relationship-registry':'relationships', relationships:'relationships',
    'dispatch-control':'dispatch', dispatch:'dispatch',
    reports:'reports', governance:'reports'
  }
  return aliases[raw] ?? 'overview'
}

export default function App() {
  const [page, setPage] = useState<NavPage>(pageFromHash)
  useEffect(() => {
    const handler = () => {setPage(pageFromHash());window.scrollTo({top:0,behavior:'auto'})}
    window.addEventListener('hashchange',handler)
    return () => window.removeEventListener('hashchange',handler)
  }, [])
'''
assert s.count(needle)==1
s=s.replace(needle,new)
# If selected from record, navigate automatically to review.
s=s.replace('async function loadHistory(id:string) {\n    setChosen(id)','async function loadHistory(id:string) {\n    window.location.hash = "#review"\n    setChosen(id)')
start=s.index('      <aside className="sidebar">')
end=s.index('      <main className="main-content" id="overview">', start)
nav='''      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand"><span className="brand-mark"><Activity size={22}/></span><div><strong>EEP–SEMS</strong><small>Engineering Intelligence</small></div></div>
        <div className="nav-section">MONITORING</div>
        <a className={`nav-link ${page==='overview'?'active':''}`} aria-current={page==='overview'?'page':undefined} href="#overview"><Activity size={18}/> Overview</a>
        <div className="nav-section">ASSET DATA</div>
        <a className={`nav-link ${page==='assets'?'active':''}`} aria-current={page==='assets'?'page':undefined} href="#assets"><Database size={18}/> Asset submissions</a>
        <a className={`nav-link ${page==='map'?'active':''}`} aria-current={page==='map'?'page':undefined} href="#map"><MapPinned size={18}/> Geographic review</a>
        <a className={`nav-link ${page==='submit'?'active':''}`} aria-current={page==='submit'?'page':undefined} href="#submit"><Send size={18}/> Test submission</a>
        <div className="nav-section">QUALITY & GOVERNANCE</div>
        <a className={`nav-link ${page==='review'?'active':''}`} aria-current={page==='review'?'page':undefined} href="#review"><ShieldCheck size={18}/> Supervisor review</a>
        <a className={`nav-link ${page==='acceptance'?'active':''}`} aria-current={page==='acceptance'?'page':undefined} href="#acceptance"><CheckCircle2 size={18}/> Engineering acceptance</a>
        <a className={`nav-link ${page==='relationships'?'active':''}`} aria-current={page==='relationships'?'page':undefined} href="#relationships"><Database size={18}/> Asset relationships</a>
        <div className="nav-section">FIELD OPERATIONS</div>
        <a className={`nav-link ${page==='dispatch'?'active':''}`} aria-current={page==='dispatch'?'page':undefined} href="#dispatch"><Send size={18}/> Surveyor dispatch</a>
        <div className="nav-section">MANAGEMENT</div>
        <a className={`nav-link ${page==='reports'?'active':''}`} aria-current={page==='reports'?'page':undefined} href="#reports"><Activity size={18}/> Reports & evidence</a>
        <div className="sidebar-bottom"><span className="connection-dot"/> Local demonstration <small>Not production authenticated</small></div>
      </aside>
'''
s=s[:start]+nav+s[end:]
s=s.replace('<div className="app-shell">','<div className="app-shell eep-paged" data-page={page}>',1)
s=s.replace('<main className="main-content" id="overview">','<main className="main-content" id="workspace">',1)
old='<header className="topbar"><div><div className="eyebrow">ELECTRICAL ASSET REGISTRATION</div><h1>Data Quality Control Center</h1><p>Monitor submissions, investigate QC exceptions, and inspect locations.</p></div>'
new='<header className="topbar"><div><div className="eyebrow">EEP–SEMS / {NAV_PAGES[page].section}</div><h1>{NAV_PAGES[page].title}</h1><p>{NAV_PAGES[page].subtitle}</p></div>'
if old not in s: raise SystemExit('Unexpected topbar format. No source modifications made.')
s=s.replace(old,new,1)
s=s.replace('<section className="metrics">','<section className="metrics" id="overview-panel">',1)
s=s.replace('<section className="two-column">','<section className="two-column" id="asset-tools">',1)
s=s.replace('<AcceptanceWorkspace />','<div className="nav-module" id="acceptance-page"><AcceptanceWorkspace /></div>',1)
s=s.replace('<RelationshipRegistry />','<div className="nav-module" id="relationships-page"><RelationshipRegistry /></div>',1)
s=s.replace('<DispatchControl />','<div className="nav-module" id="dispatch-page"><DispatchControl /></div>',1)
# Key remount prevents blank tile layout when Leaflet was initially hidden in another page.
s=s.replace('<MapContainer center={[8.98, 38.76]}','<MapContainer key={page} center={[8.98, 38.76]}',1)
reports='''        <section className="nav-report-panel" id="reports-page" aria-label="Reports and evidence">
          <div className="nav-report-header"><h2>Engineering reports & governance</h2><p>Access live backend exports. Reports remain separate from authoritative ArcGIS asset records.</p></div>
          <div className="nav-report-grid">
            <a href="/api/acceptance/export.csv" className="nav-report-link">Acceptance register CSV <span>Stage 9</span></a>
            <a href="/api/engineering-report/csv" className="nav-report-link">Engineering QC CSV <span>Stage 7</span></a>
            <a href="/api/governance/export.csv" className="nav-report-link">Evidence verification register <span>Stage 8</span></a>
            <a href="/api/dispatch/export.csv" className="nav-report-link">Dispatch case export <span>Stage 10 — verify endpoint in API docs</span></a>
            <a href="/docs" className="nav-report-link">API documentation <span>Backend</span></a>
          </div>
          <p className="nav-report-note">A 404 means the corresponding backend route is unavailable; no report counts are fabricated.</p>
        </section>
'''
s=s.replace('        <footer>',reports+'        <footer>',1)
p.write_text(s,encoding='utf-8')
css.write_text('''/* EEP_NAV_V1 -- scoped navigation layer. Does not modify existing styles. */
.eep-paged .sidebar {height:100vh;position:sticky;top:0;overflow-y:auto;overflow-x:hidden;gap:0;padding-top:22px;padding-bottom:14px}
.eep-paged .sidebar .brand {padding-bottom:18px}
.eep-paged .sidebar .nav-section {margin-top:11px;padding:9px 14px 5px;font-size:10px;letter-spacing:1.15px}
.eep-paged .sidebar .nav-link {padding:9px 12px;margin-bottom:2px;min-height:39px;font-size:12px;border-left:3px solid transparent;transition:background .14s}
.eep-paged .sidebar .nav-link.active {border-left-color:#3ed3bc;background:#23415c;color:white;font-weight:700}
.eep-paged .sidebar .nav-link:focus-visible {outline:2px solid #5eead4;outline-offset:-2px}
.eep-paged .sidebar-bottom {margin-top:18px}
.eep-paged .main-content {margin:0 auto;width:calc(100% - 238px);max-width:none;min-height:100vh}
.eep-paged .main-content > .metrics,
.eep-paged .main-content > .two-column,
.eep-paged .main-content > .records,
.eep-paged .main-content > .reviewer-panel,
.eep-paged .main-content > .nav-module,
.eep-paged .main-content > .nav-report-panel {display:none !important}
.eep-paged[data-page="overview"] .main-content > .metrics {display:grid !important}
.eep-paged[data-page="overview"] .main-content > .two-column,
.eep-paged[data-page="map"] .main-content > .two-column,
.eep-paged[data-page="submit"] .main-content > .two-column {display:grid !important;grid-template-columns:minmax(0,1fr)}
.eep-paged[data-page="overview"] #new-submission,
.eep-paged[data-page="map"] #new-submission,
.eep-paged[data-page="submit"] #mapping {display:none !important}
.eep-paged[data-page="assets"] .main-content > .records {display:block !important}
.eep-paged[data-page="review"] .main-content > .reviewer-panel {display:block !important}
.eep-paged[data-page="acceptance"] #acceptance-page,
.eep-paged[data-page="relationships"] #relationships-page,
.eep-paged[data-page="dispatch"] #dispatch-page {display:block !important}
.eep-paged[data-page="reports"] #reports-page {display:block !important}
.eep-paged .main-content > .topbar {align-items:center}
.eep-paged .map-wrap {min-height:490px}
.eep-paged .main-content > footer {margin-top:30px}
.nav-report-panel{border:1px solid #e5eaf1;border-radius:14px;background:#fff;padding:25px}
.nav-report-header h2{margin:0 0 8px;font-size:20px}
.nav-report-header p,.nav-report-note{color:#61758d;font-size:13px}
.nav-report-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:13px;margin-top:20px}
.nav-report-link{background:#f6f9fc;border:1px solid #dfe7ef;padding:19px;border-radius:11px;text-decoration:none;color:#1c465c;font-weight:700;display:flex;justify-content:space-between;flex-direction:column;gap:13px}
.nav-report-link:hover{border-color:#168e95;background:#eefaf8}
.nav-report-link span{color:#70839b;font-size:11px;font-weight:500}
@media(max-width:1000px){.eep-paged .sidebar{min-width:190px;width:190px}.eep-paged .main-content{width:calc(100% - 190px);padding:23px}}
@media(max-width:700px){.eep-paged{display:block}.eep-paged .sidebar{width:100%;height:auto;max-height:245px;position:relative;overflow-y:auto}.eep-paged .sidebar .brand{padding-bottom:6px}.eep-paged .sidebar .nav-section{margin-top:4px}.eep-paged .sidebar .nav-link{display:inline-flex;margin-right:5px}.eep-paged .sidebar-bottom{display:none}.eep-paged .main-content{width:100%;padding:18px}.eep-paged .main-content > .topbar{flex-direction:column}.eep-paged .main-content > .topbar .header-side{flex-wrap:wrap}}
''',encoding='utf-8')
print('Navigation enhancement installed. App backup:',backup.name)
