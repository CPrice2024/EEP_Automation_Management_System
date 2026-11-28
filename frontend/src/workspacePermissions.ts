export type WorkspacePage = 'overview' | 'assets' | 'substations' | 'towers' | 'transmission-lines' | 'reference-qc' | 'reconciliation' | 'asset-relationships' | 'qc' | 'queue' | 'map' | 'gis-map' | 'cases' | 'surveyors' | 'tasks' | 'response' | 'assignment' | 'reports' | 'evidence' | 'modules' | 'administration' | 'security'

const sharedPages: readonly WorkspacePage[] = [
  'overview', 'assets', 'substations', 'towers', 'transmission-lines', 'reference-qc', 'reconciliation', 'asset-relationships', 'qc', 'queue', 'map', 'gis-map', 'cases', 'surveyors',
  'tasks', 'response', 'assignment', 'reports', 'evidence', 'modules', 'security',
]

/** Navigation visibility only; the API remains responsible for authorization. */
export function canOpenWorkspacePage(role: string, page: WorkspacePage, sampleDispatch: boolean): boolean {
  if (role !== 'ADMIN' && role !== 'IT_SUPPORT') return false
  if (page === 'administration') return role === 'ADMIN'
  if (page === 'assignment' && !sampleDispatch) return false
  return sharedPages.includes(page)
}
