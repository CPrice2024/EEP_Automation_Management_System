import { lazy, Suspense, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Activity, ClipboardList, UserRound, LayoutDashboard, MapPinned, Settings2, UsersRound } from 'lucide-react'
import { ScopedResponseMonitoring as ResponseMonitoring } from './pages/FieldOperations'
import { AssetSubmissions, GeographicReview, SubstationsPage, TowersPage, AssetRelationshipsPage } from './pages/Assets'
import ReferenceReviewPage from './pages/Assets/ReferenceReviewPage'
import SurveyReconciliation from './pages/Assets/SurveyReconciliation'
import { QualityControl } from './pages/Engineering'
import { WorkspaceReport as Reports } from './pages/Reporting'
import CaseEvidencePage from './pages/Reporting/CaseEvidencePage'
import { CaseQueue, CaseListPage } from './pages/Cases'
import { SurveyorListPage } from './pages/Surveyors'
import DashboardPage from './pages/Dashboard/DashboardPage'
import { listCases } from './services/cases'
import { listSurveyors } from './services/surveyors'
import './Stage2Access.css'
import MainLayout from './components/Layout/MainLayout'
import Header from './components/Layout/Header'
import SubstationDiagram from './components/Assets/SubstationDiagram'
import OwnerCredit from './components/Layout/OwnerCredit'
import { LoadingSkeleton } from './components/Shared/LoadingSkeleton'
import { TaskListPage as TaskRegister, TaskAssignmentPage as AssignmentDemo } from './pages/Tasks'
import AdminWorkspace from './pages/Administration/UsersPage'
import SecurityControls from './pages/Account/SecurityPage'
import { request } from './services/api'
import type { Session, Case, Surveyor } from './types/workspace'
import { canOpenWorkspacePage, type WorkspacePage } from './workspacePermissions'
import ownerLogo from './assets/environiqa-logo-black.png'
const GISOperationsMap = lazy(() => import('./pages/Assets/GISOperationsMap'))

function readWorkspacePage(): WorkspacePage {
  const name = window.location.hash.slice(1).toLowerCase()
  return (['overview', 'assets', 'substations', 'towers', 'transmission-lines', 'reference-qc', 'reconciliation', 'asset-relationships', 'qc', 'queue', 'map', 'gis-map', 'cases', 'surveyors', 'tasks', 'response', 'assignment', 'reports', 'evidence', 'modules', 'administration', 'security'] as const).find(page => page === name) || 'overview'
}

function ScopedWorkspace({ session, onPasswordChanged, onLogout, busy }: { session: Session; onPasswordChanged: () => void; onLogout: () => void; busy: boolean }) {
  const subnavRef = useRef<HTMLElement | null>(null)
  const [cases, setCases] = useState<Case[]>([])
  const [surveyors, setSurveyors] = useState<Surveyor[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [selectedCase, setSelectedCase] = useState<string | null>(null)
  const [assignmentDemo, setAssignmentDemo] = useState(false)
  const [samplePersistent, setSamplePersistent] = useState(false)
  const [revision, setRevision] = useState(0)
  const [totals, setTotals] = useState<{ cases: number; surveyors: number } | null>(null)
  const [requestedPage, setRequestedPage] = useState<WorkspacePage>(readWorkspacePage)
  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [casePage, peoplePage] = await Promise.all([
        listCases(),
        listSurveyors(),
      ])
      setCases(casePage.items); setSurveyors(peoplePage.items); setTotals({ cases:casePage.total, surveyors:peoplePage.total }); setError('')
    } catch (err) { setError(String(err)); setCases([]); setSurveyors([]); setTotals(null) }
    finally { setLoading(false) }
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  useEffect(() => {
    const onPageChange = () => { setRequestedPage(readWorkspacePage()); window.scrollTo({ top:0, behavior:'auto' }) }
    window.addEventListener('hashchange', onPageChange)
    return () => window.removeEventListener('hashchange', onPageChange)
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void fetch('/api/preview/assignment-status', { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (!response.ok) return
        const status = await response.json() as { persistent?: boolean }
        if (!controller.signal.aborted) { setAssignmentDemo(true); setSamplePersistent(status.persistent === true) }
      })
      .catch(() => {})
    return () => controller.abort()
  }, [])
  const canOpen = (page: WorkspacePage) => canOpenWorkspacePage(session.role, page, assignmentDemo)
  const page = canOpen(requestedPage) ? requestedPage : 'overview'
  useEffect(() => {
    const nav = subnavRef.current
    const active = nav?.querySelector<HTMLElement>('[aria-current="page"]')
    if (!nav || !active) return
    const navBounds = nav.getBoundingClientRect()
    const linkBounds = active.getBoundingClientRect()
    if (linkBounds.left < navBounds.left || linkBounds.right > navBounds.right) {
      nav.scrollLeft += linkBounds.left - navBounds.left - (navBounds.width - linkBounds.width) / 2
    }
  }, [page])
  const sections: { id: WorkspacePage; label: string; pages: { id: WorkspacePage; label: string }[] }[] = [
    { id: 'assets', label: 'Assets', pages: [
      { id: 'assets', label: 'Submissions' }, { id: 'substations', label: 'Substations' }, { id: 'towers', label: 'Towers' }, { id: 'asset-relationships', label: 'Relationships' }, { id: 'qc', label: 'QC status' },
      { id: 'transmission-lines', label: 'Transmission lines' }, { id: 'reference-qc', label: 'Reference QC' }, { id: 'reconciliation', label: 'Reconciliation' },
      { id: 'map', label: 'Geographic review' }, { id: 'modules', label: 'Other modules' },
    ] },
    { id: 'cases', label: 'Cases', pages: [
      { id: 'cases', label: 'All cases' }, { id: 'queue', label: 'QC case queue' },
    ] },
    { id: 'surveyors', label: 'Field operations', pages: [
      { id: 'surveyors', label: 'Surveyor registry' },
      { id: 'tasks', label: session.role === 'ADMIN' ? 'Surveyor activity' : 'Tasks' },
      { id: 'response', label: 'Response monitoring' },
      ...(assignmentDemo ? [{ id: 'assignment' as const, label: 'Surveyor dispatch' }] : []),
    ] },
    { id: 'reports', label: 'Reports', pages: [
      { id: 'reports', label: 'Workspace summary' }, { id: 'evidence', label: 'Case evidence' },
    ] },
  ]
  const section = sections.find(item => item.pages.some(itemPage => itemPage.id === page && canOpen(itemPage.id)))
  const allLinks: { id: WorkspacePage; label: string; icon: typeof Activity }[] = [
    { id:'overview', label:'Overview', icon:LayoutDashboard },
    { id:'assets', label:'Assets', icon:MapPinned },
    { id:'gis-map', label:'GIS Operations Map', icon:MapPinned },
    { id:'cases', label:'Cases', icon:ClipboardList },
    { id:'surveyors', label:'Field operations', icon:UsersRound },
    { id:'reports', label:'Workspace report', icon:ClipboardList },
    { id:'administration', label:'IT Support management', icon:Settings2 },
    { id:'security', label:'Profile', icon:UserRound },
  ]
  const links = allLinks.filter(link => canOpen(link.id))
  if (!canOpen('overview')) return <section className="stage2-panel"><p role="alert">This account does not have access to this workspace.</p></section>
  return <MainLayout links={links} page={section?.id || page} onLogout={onLogout} busy={busy}>
    {section && <nav ref={subnavRef} className="stage2-subnav" aria-label={`${section.label} pages`}>{section.pages.filter(item => canOpen(item.id)).map(item =>
      <a key={item.id} href={`#${item.id}`} className={page === item.id ? 'is-active' : undefined} aria-current={page === item.id ? 'page' : undefined}>{item.label}</a>
    )}</nav>}
    <DashboardPage session={session} cases={cases} surveyors={surveyors} loading={loading} error={error} totals={totals} selectedCase={selectedCase} setSelectedCase={setSelectedCase} revision={revision} hidden={page !== 'overview'} onRefresh={() => { void refresh(); setRevision(value => value + 1) }} />
    <div className="stage2-page" hidden={page !== 'assets'}>{page === 'assets' && <AssetSubmissions />}</div>
    <div className="stage2-page" hidden={page !== 'substations'}>{page === 'substations' && <SubstationsPage />}</div>
    <div className="stage2-page" hidden={page !== 'towers'}>{page === 'towers' && <TowersPage />}</div>
    <div className="stage2-page" hidden={page !== 'asset-relationships'}>{page === 'asset-relationships' && <AssetRelationshipsPage />}</div>
    {page === 'transmission-lines' && <ReferenceReviewPage key="transmission_line" kind="transmission_line" />}
    {page === 'reference-qc' && <ReferenceReviewPage key="reference_qc" kind="reference_qc" />}
    {page === 'reconciliation' && <><ReferenceReviewPage key="reconciliation" kind="reconciliation" />{session.role === 'ADMIN' && <SurveyReconciliation csrf={session.csrf_token} />}</>}
    <div className="stage2-page" hidden={page !== 'qc'}>{page === 'qc' && <QualityControl />}</div>
    <div className="stage2-page" hidden={page !== 'queue'}>{page === 'queue' && <CaseQueue />}</div>
    <div className="stage2-page" hidden={page !== 'map'}>{page === 'map' && <GeographicReview />}</div>
    {page === 'gis-map' && <Suspense fallback={<section className="stage2-panel"><LoadingSkeleton kind="block" label="Loading GIS map" /></section>}><GISOperationsMap /></Suspense>}
    <CaseListPage cases={cases} loading={loading} error={error} selectedCase={selectedCase} setSelectedCase={setSelectedCase} revision={revision} hidden={page !== 'cases'} />
    <div className="stage2-page" hidden={page !== 'surveyors'}>{page === 'surveyors' && <SurveyorListPage surveyors={surveyors} loading={loading} error={error} assignmentDemo={assignmentDemo} samplePersistent={samplePersistent} csrf={session.csrf_token} onCreated={() => { void refresh(); setRevision(value => value + 1) }} />}</div>
    <div className="stage2-page" hidden={page !== 'tasks'}>{page === 'tasks' && <TaskRegister revision={revision} surveyors={surveyors} assignmentDemo={assignmentDemo} csrf={session.csrf_token} onUpdated={() => { void refresh(); setRevision(value => value + 1) }} />}</div>
    <div className="stage2-page" hidden={page !== 'response'}>{page === 'response' && <ResponseMonitoring revision={revision} />}</div>
    <div className="stage2-page" hidden={page !== 'reports'}>{page === 'reports' && <Reports />}</div>
    {page === 'evidence' && <div className="stage2-page"><CaseEvidencePage cases={cases} loading={loading} error={error} revision={revision} /></div>}
    <div className="stage2-page" hidden={page !== 'modules'}><section className="stage2-panel"><h2>Other project modules</h2><p>The following existing modules are not connected to this signed-in preview yet. They require secured access and integration before they can be used here.</p><div className="stage2-columns"><div><h3>Asset management</h3><ul><li>Addis reference substations, towers and transmission network</li><li>Full engineering relationship registry and QC</li></ul><h3>Field operations</h3><ul><li>QC case routing and field operations map</li></ul></div><div><h3>QC and engineering</h3><ul><li>Asset intelligence and supervisor review</li><li>Engineering acceptance</li><li>Full legacy reconciliation and reference QC</li><li>Engineering reports and reference evidence</li></ul></div></div><p>Reference records are unverified. Engineering acceptance remains disabled.</p></section></div>
    {assignmentDemo && page === 'assignment' && <div className="stage2-page"><AssignmentDemo cases={cases} surveyors={surveyors} csrf={session.csrf_token} loading={loading} loadError={error} samplePersistent={samplePersistent} onAssigned={() => { void refresh(); setRevision(value => value + 1) }} /></div>}
    {session.role === 'ADMIN' && page === 'administration' && <div className="stage2-page"><AdminWorkspace csrf={session.csrf_token} cases={cases} surveyors={surveyors} /></div>}
    {page === 'security' && <div className="stage2-page"><SecurityControls session={session} onPasswordChanged={onPasswordChanged} /></div>}</MainLayout>
}

export default function Stage2Access() {
  const [theme, setTheme] = useState<'day' | 'night'>(() => {
    try { return localStorage.getItem('environiqa-theme') === 'night' ? 'night' : 'day' } catch { return 'day' }
  })
  function toggleTheme() {
    setTheme(current => {
      const next = current === 'day' ? 'night' : 'day'
      try { localStorage.setItem('environiqa-theme', next) } catch { /* Storage can be unavailable. */ }
      return next
    })
  }
  const [relationshipsOpen, setRelationshipsOpen] = useState(false)
  const secure = window.location.protocol === 'https:'
  const [session, setSession] = useState<Session | null>(null)
  const [checking, setChecking] = useState(secure)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [view, setView] = useState<'login' | 'activate' | 'reset' | 'recover'>('login')
  const [code, setCode] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    if (!secure) return
    const controller = new AbortController()
    void fetch('/auth/local/session', { credentials: 'same-origin', cache: 'no-store', signal: controller.signal }).then(async response => {
      if (response.ok) setSession(await response.json() as Session)
      else if (response.status !== 401) setError(`Unable to check session (${response.status}).`)
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to check the session.') }).finally(() => { if (!controller.signal.aborted) setChecking(false) })
    return () => controller.abort()
  }, [secure])
  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try { await request('/auth/local/login', { method: 'POST', body: { username, password } }); setPassword(''); setSession(await request<Session>('/auth/local/session')) }
    catch { setPassword(''); setError('Sign-in failed. Check your credentials and try again.') }
    finally { setBusy(false) }
  }
  async function useCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const endpoint = view === 'activate' ? '/auth/local/activate' : view === 'reset' ? '/auth/local/reset' : '/auth/local/recover-admin'
      await request(endpoint,
                    { method:'POST', body:{ token:code.trim(), password } })
      setCode(''); setPassword(''); setView('login'); setNotice('Password set. Sign in with your new password.')
    } catch { setPassword(''); setError('The code could not be used. Check it or request a new one.') }
    finally { setBusy(false) }
  }
  async function logout() {
    if (!session) return
    setBusy(true); setError('')
    try { await request('/auth/local/logout', { method: 'POST', csrf: session.csrf_token }); setSession(null) }
    catch { setError('Sign-out failed. Please try again.') }
    finally { setBusy(false) }
  }
  if (!session) return <main className="stage2-shell stage2-auth-shell" data-theme={theme}>
    <div className="stage2-auth-wrap">
      <div className="stage2-auth-brand"><span className="stage2-auth-mark"><img src={ownerLogo} alt="" /></span><div><strong>Environiqa Engineering</strong><span>Engineering management</span></div></div>
      <section className="stage2-panel stage2-login" aria-labelledby="stage2-login-title">
        <span className="stage2-auth-eyebrow">WELCOME</span>
        <h1 id="stage2-login-title">{view === 'login' ? 'Sign in' : view === 'activate' ? 'Activate account' : view === 'reset' ? 'Reset password' : 'Recover administrator access'}</h1>
        <p>{view === 'login' ? 'Enter your account details to continue.' : 'Enter your code and choose a new password.'}</p>
        {!secure ? <p className="stage2-error" role="alert">HTTPS is required before signing in.</p> : checking ? <p role="status">Checking session...</p> : <>
          {error && <p className="stage2-error" role="alert">{error}</p>}{notice && <p className="stage2-auth-notice" role="status">{notice}</p>}
          {view === 'login' ? <form onSubmit={login}><label>Username or email<input required autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} /></label><label>Password<input required type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} /></label><button className="stage2-auth-submit" disabled={busy}>{busy ? 'Signing in?' : 'Sign in'}</button></form> : <form onSubmit={useCode}><label>{view === 'activate' ? 'Invitation code' : view === 'reset' ? 'Reset code' : 'Recovery code'}<input required autoComplete="off" value={code} onChange={event => setCode(event.target.value)} /></label><label>New password<input required minLength={6} maxLength={1024} type="password" autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} /></label><button className="stage2-auth-submit" disabled={busy}>{busy ? 'Please wait?' : 'Set password'}</button></form>}
          <div className="stage2-auth-links">{(['login','activate','reset','recover'] as const).filter(item => item !== view).map(item => <button key={item} type="button" onClick={() => { setView(item); setCode(''); setPassword(''); setError(''); setNotice('') }}>{item === 'login' ? 'Back to sign in' : item === 'activate' ? 'Activate account' : item === 'reset' ? 'Reset password' : 'Administrator recovery'}</button>)}</div>
        </>}
      </section>
      <p className="stage2-auth-footnote">Local staging preview - Sample accounts only</p>
      <OwnerCredit />
    </div>
  </main>
  return <main className="stage2-shell" data-theme={theme}><Header session={session} theme={theme} onToggleTheme={toggleTheme} onOpenRelationships={() => setRelationshipsOpen(true)} />
    {relationshipsOpen && <SubstationDiagram onClose={() => setRelationshipsOpen(false)} />}
    <div className="stage2-content stage2-content-workspace">{error && <p className="stage2-error" role="alert">{error}</p>}<ScopedWorkspace session={session} onLogout={() => void logout()} busy={busy} onPasswordChanged={() => { setSession(null); setNotice('Password changed. Sign in again.') }} /></div>
  </main>
}
