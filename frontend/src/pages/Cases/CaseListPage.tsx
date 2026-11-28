import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import CaseHistory from '../../staging/CaseHistory'
import type { Case } from '../../types/workspace'

type Props = { cases: Case[]; loading: boolean; error: string; selectedCase: string | null; setSelectedCase: (id: string | null) => void; revision: number; hidden: boolean }
export default function CaseListPage({ cases, loading, error, selectedCase, setSelectedCase, revision, hidden }: Props) {
  return <div className="stage2-page" hidden={hidden}><section className="stage2-panel"><h2>Cases</h2><p>Cases available within your assigned team or region.</p>{loading ? <LoadingSkeleton kind="list" label="Loading cases" /> : error ? <p className="stage2-error" role="alert">Cases could not be loaded. Ask your administrator to assign your team or region, then refresh.</p> : <><ul>{cases.map(item => <li key={item.case_id}><strong>{item.title}</strong><small> {item.category} · {item.status} · {item.case_id}</small></li>)}{!cases.length && <li>No accessible cases.</li>}</ul><label>View case history<select value={selectedCase || ''} onChange={event => setSelectedCase(event.target.value || null)}><option value="">Choose a case</option>{cases.map(item => <option key={item.case_id} value={item.case_id}>{item.title}</option>)}</select></label>{selectedCase && <CaseHistory key={`cases:${selectedCase}:${revision}`} caseId={selectedCase} onClose={() => setSelectedCase(null)} />}</>}<small>Showing up to 100 cases.</small></section></div>
}
