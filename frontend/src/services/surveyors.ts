import { request } from './api'
import type { Page, Surveyor } from '../types/workspace'

export function listSurveyors(): Promise<Page<Surveyor>> {
  return request('/api/secure-dispatch/surveyors?limit=100')
}
