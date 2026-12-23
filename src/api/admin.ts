import { apiFetch } from './client'

export type StaffRole = 'counselor' | 'doctor' | 'police'

export interface AdminOverview {
  total_users: number
  active_staff: number
  inactive_staff: number
  total_cases: number
  unassigned_cases: number
  cases_assigned_to_inactive_staff: number
  new_alerts: number
  acknowledged_alerts: number
  overdue_followups: number
}

export interface StaffAccount {
  id: string
  email: string
  display_name: string | null
  role: string
  is_active: boolean
  must_change_password: boolean
  created_at: string
  updated_at?: string | null
}

export interface StaffPage {
  items: StaffAccount[]
  total: number
  limit: number
  offset: number
}

export interface StaffCreateResponse {
  user: StaffAccount
  temporary_password: string
}

export interface AuditLogEntry {
  id: string
  actor_id: string | null
  actor_email: string | null
  actor_name: string | null
  action: string
  target_type: string
  target_id: string | null
  details: Record<string, unknown>
  created_at: string
}

export interface AuditLogPage {
  items: AuditLogEntry[]
  total: number
  limit: number
  offset: number
}

export async function fetchAdminOverview(): Promise<AdminOverview> {
  return apiFetch<AdminOverview>('/admin/overview')
}

export async function fetchAdminStaff(params?: {
  role?: string
  is_active?: boolean
  search?: string
  limit?: number
  offset?: number
}): Promise<StaffPage> {
  const qs = new URLSearchParams()
  if (params?.role) qs.set('role', params.role)
  if (params?.is_active !== undefined) qs.set('is_active', String(params.is_active))
  if (params?.search) qs.set('search', params.search)
  qs.set('limit', String(params?.limit ?? 20))
  qs.set('offset', String(params?.offset ?? 0))
  return apiFetch<StaffPage>(`/admin/staff?${qs.toString()}`)
}

export async function fetchAdminStaffDetail(userId: string): Promise<StaffAccount> {
  return apiFetch<StaffAccount>(`/admin/staff/${encodeURIComponent(userId)}`)
}

export async function createAdminStaff(payload: {
  display_name: string
  email: string
  role: StaffRole
}): Promise<StaffCreateResponse> {
  return apiFetch<StaffCreateResponse>('/admin/staff', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateAdminStaff(
  userId: string,
  payload: { display_name?: string; role?: StaffRole }
): Promise<StaffAccount> {
  return apiFetch<StaffAccount>(`/admin/staff/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export async function updateAdminStaffStatus(
  userId: string,
  is_active: boolean
): Promise<StaffAccount> {
  return apiFetch<StaffAccount>(`/admin/staff/${encodeURIComponent(userId)}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ is_active }),
  })
}

export async function fetchAuditLogs(params?: {
  action?: string
  actor_id?: string
  target_type?: string
  date_from?: string
  date_to?: string
  limit?: number
  offset?: number
}): Promise<AuditLogPage> {
  const qs = new URLSearchParams()
  if (params?.action) qs.set('action', params.action)
  if (params?.actor_id) qs.set('actor_id', params.actor_id)
  if (params?.target_type) qs.set('target_type', params.target_type)
  if (params?.date_from) qs.set('date_from', params.date_from)
  if (params?.date_to) qs.set('date_to', params.date_to)
  qs.set('limit', String(params?.limit ?? 25))
  qs.set('offset', String(params?.offset ?? 0))
  return apiFetch<AuditLogPage>(`/admin/audit-logs?${qs.toString()}`)
}

export async function changePasswordApi(payload: {
  current_password: string
  new_password: string
}): Promise<StaffAccount> {
  return apiFetch<StaffAccount>('/auth/change-password', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
