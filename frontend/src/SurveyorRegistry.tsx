import { useCallback, useEffect, useMemo, useState } from 'react'
import Pagination from './Pagination'
import './SurveyorRegistry.css'

type Surveyor = { staff_id: string; display_name: string; role: string; team: string; active: number; phone?: string }
type DispatchCase = { case_id: string; surveyor_id: string | null; title: string; status: string; asset_code: string | null; substation: string | null; due_at: string | null; overdue: number }

async function read<T>(url: string): Promise<T> {
  const response = await fetch(url, { cache: 'no-store' })
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  return response.json() as Promise<T>
}

export default function SurveyorRegistry() {
  const [staff, setStaff] = useState<Surveyor[]>([])
  const [cases, setCases] = useState<DispatchCase[]>([])
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('ACTIVE')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [people, tasks] = await Promise.all([read<Surveyor[]>('/api/dispatch/staff'), read<DispatchCase[]>('/api/dispatch/cases')])
      setStaff(people.filter(person => person.role === 'SURVEYOR'))
      setCases(tasks)
      setError('')
    } catch (err) {
      setStaff([]); setCases([]); setSelected(null)
      setError(err instanceof Error ? err.message : 'Unable to load surveyor data')
    } finally { setLoading(false) }
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  const visible = useMemo(() => staff.filter(person => {
    const matchesStatus = status === 'ALL' || (status === 'ACTIVE' ? !!person.active : !person.active)
    return matchesStatus && `${person.display_name} ${person.team} ${person.staff_id}`.toLowerCase().includes(query.trim().toLowerCase())
  }), [staff, query, status])
  const pages = Math.max(1, Math.ceil(visible.length / 20))
  const currentPage = Math.min(page, pages)
  const pageItems = visible.slice((currentPage - 1) * 20, currentPage * 20)
  const person = staff.find(item => item.staff_id === selected)
  const assigned = cases.filter(item => item.surveyor_id === selected)
  return <section className="surveyors" aria-label="Surveyor registry">
    <div className="surveyors-header"><div><h2>Surveyor registry</h2><p>Existing dispatch personnel and assigned cases.</p></div><button type="button" onClick={() => void refresh()} disabled={loading}>Refresh</button></div>
    <p className="surveyors-notice">Local demonstration data. Personnel names and assignments are not verified identities. Manage demo dispatch in <a href="#dispatch">Surveyor dispatch</a>.</p>
    {error && <p className="surveyors-error" role="alert">Unable to load the registry: {error}</p>}
    <div className="surveyors-tools"><label>Search surveyors<input value={query} onChange={event => { setQuery(event.target.value); setPage(1) }} placeholder="Name, team or ID" /></label><label>Status<select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option><option value="ALL">All</option></select></label></div>
    {loading ? <p role="status">Loading surveyors…</p> : <div className="surveyors-grid"><div className="surveyors-table"><table><thead><tr><th>Surveyor</th><th>Phone</th><th>Team</th><th>Status</th><th>Assigned cases</th><th>Overdue</th><th></th></tr></thead><tbody>{pageItems.map(item => {
      const tasks = cases.filter(task => task.surveyor_id === item.staff_id)
      return <tr key={item.staff_id}><td>{item.display_name}</td><td>{item.phone || 'Not recorded'}</td><td>{item.team || 'Not recorded'}</td><td>{item.active ? 'Active' : 'Inactive'}</td><td>{tasks.length}</td><td>{tasks.filter(task => task.overdue).length}</td><td><button type="button" onClick={() => setSelected(item.staff_id)} aria-label={`View ${item.display_name}`}>View</button></td></tr>
    })}{visible.length === 0 && <tr><td colSpan={7}>{error ? 'Surveyor data is unavailable.' : 'No surveyors match the selected filters.'}</td></tr>}</tbody></table><Pagination page={currentPage} pages={pages} total={visible.length} onChange={setPage} /></div>
    <aside className="surveyors-detail" aria-label="Surveyor details">{person ? <><h3>{person.display_name}</h3><dl><dt>Surveyor ID</dt><dd>{person.staff_id}</dd><dt>Team</dt><dd>{person.team || 'Not recorded'}</dd><dt>Status</dt><dd>{person.active ? 'Active' : 'Inactive'}</dd></dl><h4>Assigned cases ({assigned.length})</h4>{assigned.length ? <ul>{assigned.map(task => <li key={task.case_id}><strong>{task.title}</strong><span>{task.asset_code || 'Asset not recorded'} · {task.substation || 'Location not recorded'}</span><span>{task.status.replaceAll('_', ' ')}{task.overdue ? ' · Overdue' : ''}</span></li>)}</ul> : <p>No assigned cases.</p>}<a href="#dispatch">Open dispatch case register</a></> : <p>Select a surveyor to view their existing assignments.</p>}</aside></div>}
  </section>
}
