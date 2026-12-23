import { apiFetch } from './client'

export type AlertStatus = 'new' | 'acknowledged' | 'resolved'
export type FollowUpStatus = 'scheduled' | 'completed' | 'cancelled' | 'missed'

export interface AlertItem {
  id: string
  case_id: string
  case_code?: string | null
  assessment_id?: string | null
  tier: string
  status: AlertStatus | string
  message: string
  is_read: boolean
  acknowledged_by?: string | null
  acknowledged_at?: string | null
  resolved_by?: string | null
  resolved_at?: string | null
  created_at: string
}

export interface AlertPage {
  items: AlertItem[]
  total: number
  limit: number
  offset: number
}

export interface FollowUpItem {
  id: string
  case_id: string
  case_code?: string | null
  created_by?: string | null
  created_by_name?: string | null
  scheduled_for: string
  status: FollowUpStatus | string
  notes?: string | null
  created_at: string
  updated_at?: string | null
}

export interface FollowUpPage {
  items: FollowUpItem[]
  total: number
  limit: number
  offset: number
}

export interface ClinicalNoteItem {
  id: string
  case_id: string
  author_id: string
  author_name?: string | null
  author_role?: string | null
  content: string
  created_at: string
  updated_at: string
}

export interface ClinicalNotePage {
  items: ClinicalNoteItem[]
  total: number
  limit: number
  offset: number
}

export async function fetchAlerts(params?: {
  status?: string
  tier?: string
  case_id?: string
  limit?: number
  offset?: number
}): Promise<AlertPage> {
  const qs = new URLSearchParams()
  if (params?.status) qs.set('status', params.status)
  if (params?.tier) qs.set('tier', params.tier)
  if (params?.case_id) qs.set('case_id', params.case_id)
  qs.set('limit', String(params?.limit ?? 50))
  qs.set('offset', String(params?.offset ?? 0))
  return apiFetch<AlertPage>(`/alerts?${qs.toString()}`)
}

export async function updateAlertStatus(
  alertId: string,
  status: 'acknowledged' | 'resolved'
): Promise<AlertItem> {
  return apiFetch<AlertItem>(`/alerts/${encodeURIComponent(alertId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export async function fetchFollowUps(params?: {
  status?: string
  case_id?: string
  limit?: number
  offset?: number
}): Promise<FollowUpPage> {
  const qs = new URLSearchParams()
  if (params?.status) qs.set('status', params.status)
  if (params?.case_id) qs.set('case_id', params.case_id)
  qs.set('limit', String(params?.limit ?? 50))
  qs.set('offset', String(params?.offset ?? 0))
  return apiFetch<FollowUpPage>(`/followups?${qs.toString()}`)
}

export async function createFollowUp(payload: {
  case_id: string
  scheduled_for: string
  notes?: string
}): Promise<FollowUpItem> {
  return apiFetch<FollowUpItem>('/followups', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function updateFollowUp(
  followupId: string,
  payload: {
    status?: FollowUpStatus
    scheduled_for?: string
    notes?: string
  }
): Promise<FollowUpItem> {
  return apiFetch<FollowUpItem>(`/followups/${encodeURIComponent(followupId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export async function fetchCaseNotes(caseId: string, limit = 50, offset = 0): Promise<ClinicalNotePage> {
  return apiFetch<ClinicalNotePage>(
    `/cases/${encodeURIComponent(caseId)}/notes?limit=${limit}&offset=${offset}`
  )
}

export async function createCaseNote(caseId: string, content: string): Promise<ClinicalNoteItem> {
  return apiFetch<ClinicalNoteItem>(`/cases/${encodeURIComponent(caseId)}/notes`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

export async function updateCaseNote(noteId: string, content: string): Promise<ClinicalNoteItem> {
  return apiFetch<ClinicalNoteItem>(`/notes/${encodeURIComponent(noteId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ content }),
  })
}
