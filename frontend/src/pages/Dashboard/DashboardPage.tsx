import { LayoutDashboard } from 'lucide-react'
import CaseHistory from '../../staging/CaseHistory'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import type { Case, Session, Surveyor } from '../../types/workspace'
import OverviewInsights from './OverviewInsights'
import './Overview.css'

type Props = { session: Session; cases: Case[]; surveyors: Surveyor[]; loading: boolean; error: string; totals: { cases: number; surveyors: number } | null; selectedCase: string | null; setSelectedCase: (id: string | null) => void; revision: number; hidden: boolean; onRefresh: () => void }
export default function DashboardPage({ session, cases, surveyors, loading, error, totals, selectedCase, setSelectedCase, revision, hidden, onRefresh }: Props) {
  return <div className="stage2-page" hidden={hidden}>
    <section className="overview-page-title" id="overview"><div><span className="stage2-eyebrow">WORKSPACE OVERVIEW</span><h1>{session.role === 'ADMIN' ? 'Administration overview' : 'Operations overview'}</h1></div><span className="stage2-preview-badge"><span aria-hidden="true" /> Staging workspace</span></section>
    <OverviewInsights enabled={!hidden} revision={revision} cases={totals?.cases ?? null} surveyors={totals?.surveyors ?? null} onRefresh={onRefresh} loading={loading} />
    <details className="stage2-panel overview-records"><summary><LayoutDashboard size={19} aria-hidden="true" /><span>Scoped operations</span></summary>
    {loading ? <LoadingSkeleton kind="list" label="Loading workspace records" /> : error ? <p className="stage2-error" role="alert">{error.includes('(403)') ? 'Your account needs a team or region assigned. Ask an administrator to assign your scope, then refresh.' : 'Unable to load records. Check your connection and try again.'}</p> : <div className="stage2-columns"><div><h3>Cases</h3><ul>{cases.slice(0, 5).map(item => <li key={item.case_id}>{item.title}<small>{item.category} · {item.status} · {item.case_id}</small></li>)}{!cases.length && <li>No accessible cases.</li>}</ul></div><div><h3>Surveyors</h3><div className="stage2-table-scroll"><table><thead><tr><th scope="col">Name</th><th scope="col">Phone</th><th scope="col">Team</th></tr></thead><tbody>{surveyors.slice(0, 5).map(item => <tr key={item.staff_id}><td data-label="Name">{item.display_name}<small>{item.staff_id}</small></td><td data-label="Phone">{item.phone || 'Not recorded'}</td><td data-label="Team">{item.team || 'Not recorded'}</td></tr>)}{!surveyors.length && <tr><td colSpan={3}>No accessible surveyors.</td></tr>}</tbody></table></div></div></div>}
    {!loading && !error && <><label>View case history<select value={selectedCase || ''} onChange={event => setSelectedCase(event.target.value || null)}><option value="">Choose a case</option>{cases.map(item => <option key={item.case_id} value={item.case_id}>{item.title} · {item.case_id}</option>)}</select></label>{selectedCase && <CaseHistory key={`${selectedCase}:${revision}`} caseId={selectedCase} onClose={() => setSelectedCase(null)} />}</>}
    <small>Showing the first five cases and surveyors.</small></details></div>
}
