import { apiFetch } from './client'

export type RiskTier = 'low' | 'moderate' | 'high' | 'critical'

export interface AssessmentSubmitResponse {
  id: string
  assessment_id?: string | null
  code: string
  score: number
  tier: RiskTier | string
  is_crisis: boolean
  status: string
  district: string | null
  language: string
  assigned_to?: string | null
  analysis_mode: string
  ai_available: boolean
  scoring_note?: string | null
  featureAttribution: { feature: string; contribution: number }[]
}

export interface AssessmentHistoryItem {
  id: string
  case_id: string
  case_code: string
  case_status: string
  language: string
  responses: {
    answers: string[]
    note: string
  }
  score: number
  tier: RiskTier | string
  is_crisis: boolean
  scoring_note?: string | null
  created_at: string
}

export interface AssessmentHistoryPage {
  items: AssessmentHistoryItem[]
  total: number
  limit: number
  offset: number
}

export interface JournalEntry {
  id: string
  content: string
  mood_score: number | null
  created_at: string
}

export const CHECK_IN_QUESTIONS = [
  'How have you been feeling since we last spoke?',
  'Have you felt safe in your surroundings this week?',
  'Is there anything happening right now that feels urgent?',
]

export function getTierBadgeStyle(tier: string): {
  label: string
  badgeClass: string
  barColor: string
} {
  switch (tier.toLowerCase()) {
    case 'critical':
      return {
        label: 'Critical',
        badgeClass: 'bg-[var(--color-brick)]/15 text-[var(--color-brick)] border-[var(--color-brick)]/30',
        barColor: 'var(--color-brick)',
      }
    case 'high':
      return {
        label: 'High',
        badgeClass: 'bg-[var(--color-terracotta)]/15 text-[var(--color-terracotta)] border-[var(--color-terracotta)]/30',
        barColor: 'var(--color-terracotta)',
      }
    case 'moderate':
      return {
        label: 'Moderate',
        badgeClass: 'bg-amber-500/15 text-amber-800 border-amber-500/30',
        barColor: '#D9A441',
      }
    default:
      return {
        label: 'Low',
        badgeClass: 'bg-[var(--color-sage)]/15 text-[var(--color-sage)] border-[var(--color-sage)]/30',
        barColor: 'var(--color-sage)',
      }
  }
}

export function getSupportRecommendations(tier: string, isCrisis: boolean): string[] {
  if (isCrisis || tier.toLowerCase() === 'critical') {
    return [
      'Your check-in indicates urgent distress. Please reach out to emergency or crisis support immediately if you feel unsafe.',
      'Tele-MANAS (India 24x7 Mental Health Helpline): call 14416 or 1-800-891-4416.',
      'National Emergency Number: 112 (or your local emergency services).',
      'Your check-in has been flagged for priority support team review.',
    ]
  }
  if (tier.toLowerCase() === 'high') {
    return [
      'Consider connecting with a trusted person or using Support Chat while your check-in is reviewed.',
      'If distress escalates or you feel unsafe, call Tele-MANAS at 14416 or emergency services at 112.',
      'Continue tracking how you feel in your private Journal.',
    ]
  }
  if (tier.toLowerCase() === 'moderate') {
    return [
      'Take a few minutes for a grounding break or write a reflection in your private Journal.',
      'Use Support Chat anytime you want to talk through what is on your mind.',
      'Submit another check-in if your situation changes.',
    ]
  }
  return [
    'Keep checking in regularly to track your wellbeing over time.',
    'Use your private Journal or Support Chat whenever you want a safe space to reflect.',
  ]
}

export async function fetchPatientAssessments(limit = 20, offset = 0): Promise<AssessmentHistoryPage> {
  return apiFetch<AssessmentHistoryPage>(`/patient/assessments?limit=${limit}&offset=${offset}`)
}

export async function fetchPatientAssessmentById(assessmentId: string): Promise<AssessmentHistoryItem> {
  return apiFetch<AssessmentHistoryItem>(`/patient/assessments/${encodeURIComponent(assessmentId)}`)
}

export async function fetchJournalEntries(): Promise<JournalEntry[]> {
  return apiFetch<JournalEntry[]>('/journal')
}

export async function createJournalEntry(content: string, moodScore: number | null): Promise<JournalEntry> {
  return apiFetch<JournalEntry>('/journal', {
    method: 'POST',
    body: JSON.stringify({ content, mood_score: moodScore }),
  })
}

export async function deleteJournalEntry(entryId: string): Promise<void> {
  await apiFetch<void>(`/journal/${encodeURIComponent(entryId)}`, {
    method: 'DELETE',
  })
}
