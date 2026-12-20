import { mockCases, tierMeta, type CaseRecord, type Tier } from '../data/mockCases'
import { apiFetch, IS_DEMO_MODE } from './client'

export type { CaseRecord, Tier }
export { tierMeta }

export async function fetchCases(): Promise<CaseRecord[]> {
  if (IS_DEMO_MODE) {
    return mockCases
  }
  return apiFetch<CaseRecord[]>('/cases')
}

export async function fetchCaseById(caseId: string): Promise<CaseRecord> {
  if (IS_DEMO_MODE) {
    const found = mockCases.find((c) => c.id === caseId)
    if (!found) throw new Error('Case not found')
    return found
  }
  return apiFetch<CaseRecord>(`/cases/${encodeURIComponent(caseId)}`)
}

export async function updateCaseApi(
  caseId: string,
  payload: { status?: CaseRecord['status']; assigned_to?: string }
): Promise<CaseRecord> {
  return apiFetch<CaseRecord>(`/cases/${encodeURIComponent(caseId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}
