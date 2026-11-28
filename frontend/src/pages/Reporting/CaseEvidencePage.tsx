import { useState } from 'react'
import CaseHistory from '../../staging/CaseHistory'
import type { Case } from '../../types/workspace'

export default function CaseEvidencePage({ cases, loading, error, revision }: { cases: Case[]; loading: boolean; error: string; revision: number }) {
  const [selected, setSelected] = useState('')
  return <section className="stage2-panel"><span className="stage2-eyebrow">REPORTS</span><h2>Case evidence</h2>
    <p>View evidence references recorded in case history. This does not verify evidence or grant engineering approval.</p>
    {loading ? <p role="status">Loading cases…</p> : error ? <p className="stage2-error" role="alert">Cases could not be loaded. Check your assigned scope and connection.</p> : <>
      <label>Case<select value={selected} onChange={event => setSelected(event.target.value)}><option value="">Choose a case</option>{cases.map(item => <option key={item.case_id} value={item.case_id}>{item.title}</option>)}</select></label>
      {!cases.length && <p>No accessible cases.</p>}
      <small>Showing up to 100 cases. Evidence references are recorded values; attachments are not stored here.</small>
      {selected && <CaseHistory key={`${selected}:${revision}`} caseId={selected} onClose={() => setSelected('')} />}
    </>}
  </section>
}
