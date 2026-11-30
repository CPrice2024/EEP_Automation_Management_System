export type Session = { user_id: string; role: 'ADMIN' | 'IT_SUPPORT'; csrf_token: string }
export type Account = { id: string; username: string; role: string; active: number }
export type Case = { case_id: string; title: string; status: string; category: string }
export type Surveyor = { staff_id: string; display_name: string; team: string; active: number; phone?: string }
export type Scope = { id: string; kind: string; label: string }
export type Page<T> = { total: number; items: T[] }
export type Task = { task_id: string; case_id: string; surveyor_id: string; assigned_by: string; due_at: string; task_status: string; case_title?: string | null; surveyor_name?: string | null; asset_code?: string | null; asset_substation?: string | null }
