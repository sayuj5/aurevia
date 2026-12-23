import { mockCases, tierMeta, type CaseRecord, type Tier } from '../data/mockCases'
import { apiFetch, IS_DEMO_MODE } from './client'
import type { AssessmentHistoryPage } from './patient'

export type { CaseRecord, Tier }
export { tierMeta }

export interface BackendCaseResponse {
  id: string
  assessment_id?: string | null
  code: string
  score: number
  tier: string
  is_crisis: boolean
  status: string
  district: string | null
  language: string
  assigned_to: string | null
  assigned_to_name?: string | null
  assigned_to_active?: boolean | null
  assessment_count?: number
  created_at?: string | null
  updated_at?: string | null
  scoring_note?: string | null
  featureAttribution: { feature: string; contribution: number }[]
}

export interface StaffMember {
  id: string
  email: string
  display_name: string | null
  role: string
}

function normalizeTier(tier: string): Tier {
  const lower = tier.toLowerCase()
  if (lower === 'critical' || lower === 'high' || lower === 'moderate' || lower === 'low') {
    return lower
  }
  return 'low'
}

function normalizeStatus(status: string): CaseRecord['status'] {
  if (status === 'in_review' || status === 'closed' || status === 'open') {
    return status
  }
  return 'open'
}

export function normalizeBackendCase(c: BackendCaseResponse): CaseRecord {
  const tier = normalizeTier(c.tier)
  const status = normalizeStatus(c.status)
  const timestamp = c.updated_at || c.created_at || ''
  return {
    id: c.id,
    code: c.code,
    score: c.score,
    tier,
    trend: 'flat',
    lastUpdate: timestamp ? new Date(timestamp).toLocaleDateString() : '—',
    district: c.district || 'Unassigned',
    signals: { nlp: 0, vocal: 0, caseHistory: 0 },
    summary: c.scoring_note || 'No automated summary recorded.',
    language: c.language || 'en',
    awaitingReview: status === 'open' && (tier === 'critical' || tier === 'high'),
    status,
    assignedTo: c.assigned_to ?? null,
    lat: Number.NaN,
    lng: Number.NaN,
    featureAttribution: c.featureAttribution ?? [],
    is_crisis: c.is_crisis,
    assigned_to_name: c.assigned_to_name ?? null,
    assigned_to_active: c.assigned_to_active ?? null,
    assessment_count: c.assessment_count ?? 0,
    created_at: c.created_at ?? null,
    updated_at: c.updated_at ?? null,
    scoring_note: c.scoring_note ?? null,
  }
}

export async function fetchCases(): Promise<CaseRecord[]> {
  if (IS_DEMO_MODE) {
    return mockCases
  }
  const rows = await apiFetch<BackendCaseResponse[]>('/cases')
  return rows.map(normalizeBackendCase)
}

export async function fetchCaseById(caseId: string): Promise<CaseRecord> {
  if (IS_DEMO_MODE) {
    const found = mockCases.find((c) => c.id === caseId)
    if (!found) throw new Error('Case not found')
    return found
  }
  const row = await apiFetch<BackendCaseResponse>(`/cases/${encodeURIComponent(caseId)}`)
  return normalizeBackendCase(row)
}

export async function fetchCaseAssessments(
  caseId: string,
  limit = 25,
  offset = 0
): Promise<AssessmentHistoryPage> {
  return apiFetch<AssessmentHistoryPage>(
    `/cases/${encodeURIComponent(caseId)}/assessments?limit=${limit}&offset=${offset}`
  )
}

export async function fetchStaffMembers(): Promise<StaffMember[]> {
  return apiFetch<StaffMember[]>('/users/staff')
}

export async function updateCaseApi(
  caseId: string,
  payload: { status?: CaseRecord['status']; assigned_to?: string }
): Promise<CaseRecord> {
  const row = await apiFetch<BackendCaseResponse>(`/cases/${encodeURIComponent(caseId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
  return normalizeBackendCase(row)
}
