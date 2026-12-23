import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Calendar, RefreshCw, ShieldAlert } from 'lucide-react'
import {
  CHECK_IN_QUESTIONS,
  fetchPatientAssessmentById,
  getSupportRecommendations,
  getTierBadgeStyle,
  type AssessmentHistoryItem,
} from '../api/patient'

function formatDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

export function PatientAssessmentDetail() {
  const { id } = useParams<{ id: string }>()
  const [item, setItem] = useState<AssessmentHistoryItem | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDetail = useCallback(async () => {
    if (!id) {
      setError('Missing assessment identifier.')
      setIsLoading(false)
      return
    }
    setError('')
    setIsLoading(true)
    try {
      const data = await fetchPatientAssessmentById(id)
      setItem(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load assessment details.')
    } finally {
      setIsLoading(false)
    }
  }, [id])

  useEffect(() => {
    if (!id) return
    let active = true
    fetchPatientAssessmentById(id)
      .then((data) => {
        if (!active) return
        setItem(data)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Unable to load assessment details.')
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [id])

  if (isLoading) {
    return (
      <div className="p-6 md:p-10 max-w-3xl mx-auto space-y-4" aria-busy="true">
        <div className="h-8 w-40 rounded-lg bg-white/60 animate-pulse" />
        <div className="h-64 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse" />
      </div>
    )
  }

  if (error || !item) {
    return (
      <div className="p-6 md:p-10 max-w-3xl mx-auto space-y-4">
        <Link
          to="/patient/dashboard"
          className="inline-flex items-center gap-2 text-sm text-[var(--color-ink-soft)] hover:text-[var(--color-ink)]"
        >
          <ArrowLeft className="w-4 h-4" /> Back to dashboard
        </Link>
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
            <div>
              <h1 className="text-sm font-semibold text-[var(--color-ink)]">Unable to view assessment</h1>
              <p className="text-xs text-[var(--color-ink-soft)] mt-1">{error || 'Assessment not found.'}</p>
            </div>
          </div>
          <button
            onClick={() => void loadDetail()}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium hover:border-[var(--color-sage)]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      </div>
    )
  }

  const tierStyle = getTierBadgeStyle(item.tier)
  const recommendations = getSupportRecommendations(item.tier, item.is_crisis)
  const showCrisis = item.is_crisis || item.tier === 'critical' || item.tier === 'high'

  return (
    <div className="p-6 md:p-10 max-w-3xl mx-auto space-y-6">
      <Link
        to="/patient/dashboard"
        className="inline-flex items-center gap-2 text-sm text-[var(--color-ink-soft)] hover:text-[var(--color-ink)]"
      >
        <ArrowLeft className="w-4 h-4" /> Back to dashboard
      </Link>

      <div className="rounded-2xl border border-[var(--color-border)] bg-white/80 p-6 md:p-8 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[var(--color-sage)]">
              Check-in Details · {item.case_code}
            </p>
            <h1 className="font-display text-2xl text-[var(--color-ink)] mt-1">
              Assessment Summary
            </h1>
            <p className="inline-flex items-center gap-1.5 text-xs text-[var(--color-ink-soft)] mt-2">
              <Calendar className="w-3.5 h-3.5" /> {formatDate(item.created_at)}
            </p>
          </div>

          <span
            className={`inline-flex items-center px-3.5 py-1.5 rounded-full text-xs font-semibold border ${tierStyle.badgeClass}`}
          >
            {tierStyle.label} · {item.score}/100
          </span>
        </div>

        {showCrisis && (
          <div className="rounded-xl border border-[var(--color-brick)]/40 bg-[var(--color-brick)]/10 p-4 flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
            <div className="text-xs text-[var(--color-ink)] space-y-1">
              <p className="font-semibold text-[var(--color-brick)]">Crisis & Urgent Support</p>
              <p>
                If you are in immediate distress, call Tele-MANAS at <span className="font-mono font-semibold">14416</span> or emergency services at{' '}
                <span className="font-mono font-semibold">112</span>.
              </p>
            </div>
          </div>
        )}

        {item.scoring_note && (
          <div className="rounded-xl bg-[var(--color-paper-dim)]/75 p-4 space-y-1">
            <p className="text-xs font-medium text-[var(--color-ink)]">Scoring Explanation</p>
            <p className="text-xs text-[var(--color-ink-soft)]">{item.scoring_note}</p>
            <p className="text-[11px] text-[var(--color-ink-soft)] pt-1">
              This automated score supports triage and is not a clinical diagnosis.
            </p>
          </div>
        )}

        {/* Submitted Responses */}
        <div className="space-y-3">
          <h2 className="text-sm font-medium text-[var(--color-ink)]">Your Submitted Responses</h2>
          {item.responses.answers.length === 0 && !item.responses.note ? (
            <p className="text-xs text-[var(--color-ink-soft)]">No written responses were recorded.</p>
          ) : (
            <div className="space-y-3">
              {item.responses.answers.map((answer, idx) => (
                <div key={idx} className="rounded-xl border border-[var(--color-border)] bg-white/70 p-4">
                  <p className="text-xs font-medium text-[var(--color-ink-soft)] mb-1">
                    {CHECK_IN_QUESTIONS[idx] ?? `Response ${idx + 1}`}
                  </p>
                  <p className="text-sm text-[var(--color-ink)] whitespace-pre-wrap">{answer}</p>
                </div>
              ))}
              {item.responses.note && (
                <div className="rounded-xl border border-[var(--color-border)] bg-white/70 p-4">
                  <p className="text-xs font-medium text-[var(--color-ink-soft)] mb-1">
                    Additional Urgent Note
                  </p>
                  <p className="text-sm text-[var(--color-ink)] whitespace-pre-wrap">
                    {item.responses.note}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Recommendations */}
        <div className="space-y-2 pt-2 border-t border-[var(--color-border)]">
          <h2 className="text-sm font-medium text-[var(--color-ink)]">Recommended Next Steps</h2>
          <ul className="space-y-1.5 text-xs text-[var(--color-ink-soft)] list-disc pl-4">
            {recommendations.map((rec, i) => (
              <li key={i}>{rec}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}
