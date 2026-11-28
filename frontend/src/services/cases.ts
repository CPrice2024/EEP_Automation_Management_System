import { request } from './api'
import type { Case, Page } from '../types/workspace'

export function listCases(): Promise<Page<Case>> {
  return request('/api/secure-dispatch/cases?limit=100')
}
