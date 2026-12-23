import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Calendar,
  ClipboardCheck,
  MessageCircle,
  PhoneCall,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react'
import {
  fetchPatientAssessments,
  getSupportRecommendations,
  getTierBadgeStyle,
  type AssessmentHistoryItem,
} from '../api/patient'
import { useStore } from '../store/useStore'

function formatDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

export function PatientDashboard() {
  const user = useStore((s) => s.user)
  const [items, setItems] = useState<AssessmentHistoryItem[]>([])
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const loadHistory = useCallback(async () => {
    setError('')
    setIsLoading(true)
    try {
      const page = await fetchPatientAssessments(25, 0)
      setItems(page.items)
      setTotal(page.total)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load your check-in history.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    fetchPatientAssessments(25, 0)
      .then((page) => {
        if (!active) return
        setItems(page.items)
        setTotal(page.total)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Unable to load your check-in history.')
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const latest = items[0] ?? null
  const latestTier = latest ? getTierBadgeStyle(latest.tier) : null
  const showUrgentBanner = Boolean(
    latest && (latest.is_crisis || latest.tier === 'critical' || latest.tier === 'high')
  )
  const recommendations = latest ? getSupportRecommendations(latest.tier, latest.is_crisis) : []

  return (
    <div className="p-6 md:p-10 max-w-5xl mx-auto space-y-6">
      {/* Welcome header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[var(--color-sage)] mb-1">
            Patient Portal
          </p>
          <h1 className="font-display text-2xl md:text-3xl text-[var(--color-ink)]">
            Welcome back{user?.email ? `, ${user.email.split('@')[0]}` : ''}
          </h1>
          <p className="text-sm text-[var(--color-ink-soft)] mt-1">
            Your check-ins, private journal, and support tools in one place.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <Link
            to="/assessment"
            className="inline-flex items-center gap-2 rounded-full bg-[var(--color-ink)] text-white px-5 py-2.5 text-sm font-medium hover:bg-[var(--color-sage)] transition-colors"
          >
            <ClipboardCheck className="w-4 h-4" /> Start New Check-in
          </Link>
        </div>
      </div>

      {/* Urgent support banner when latest check-in is high/critical */}
      {showUrgentBanner && latest && (
        <div className="rounded-2xl border border-[var(--color-brick)]/40 bg-[var(--color-brick)]/10 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
            <div>
              <h2 className="text-sm font-semibold text-[var(--color-brick)]">
                Immediate Support Available
              </h2>
              <p className="text-xs text-[var(--color-ink)] mt-1 leading-relaxed">
                Your latest check-in indicated elevated distress. If you feel unsafe right now, please call Tele-MANAS at{' '}
                <span className="font-mono font-semibold">14416</span> or emergency services at{' '}
                <span className="font-mono font-semibold">112</span>.
              </p>
            </div>
          </div>
          <Link
            to="/chat"
            className="shrink-0 inline-flex items-center gap-1.5 rounded-full bg-[var(--color-brick)] text-white px-4 py-2 text-xs font-medium hover:opacity-90"
          >
            Open Support Chat <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      {/* Quick navigation cards */}
      <div className="grid sm:grid-cols-3 gap-4">
        <Link
          to="/assessment"
          className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5 hover:border-[var(--color-sage)] transition-colors group"
        >
          <div className="flex items-center justify-between mb-2">
            <ClipboardCheck className="w-5 h-5 text-[var(--color-sage)]" />
            <ArrowRight className="w-4 h-4 text-[var(--color-ink-soft)] group-hover:translate-x-0.5 transition-transform" />
          </div>
          <h3 className="font-medium text-sm text-[var(--color-ink)]">New Check-in</h3>
          <p className="text-xs text-[var(--color-ink-soft)] mt-1">
            Share how you are feeling today in English, Hindi, or Bengali.
          </p>
        </Link>

        <Link
          to="/journal"
          className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5 hover:border-[var(--color-sage)] transition-colors group"
        >
          <div className="flex items-center justify-between mb-2">
            <BookOpen className="w-5 h-5 text-[var(--color-sage)]" />
            <ArrowRight className="w-4 h-4 text-[var(--color-ink-soft)] group-hover:translate-x-0.5 transition-transform" />
          </div>
          <h3 className="font-medium text-sm text-[var(--color-ink)]">Private Journal</h3>
          <p className="text-xs text-[var(--color-ink-soft)] mt-1">
            Record private reflections and mood notes anytime.
          </p>
        </Link>

        <Link
          to="/chat"
          className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5 hover:border-[var(--color-sage)] transition-colors group"
        >
          <div className="flex items-center justify-between mb-2">
            <MessageCircle className="w-5 h-5 text-[var(--color-sage)]" />
            <ArrowRight className="w-4 h-4 text-[var(--color-ink-soft)] group-hover:translate-x-0.5 transition-transform" />
          </div>
          <h3 className="font-medium text-sm text-[var(--color-ink)]">Support Chat</h3>
          <p className="text-xs text-[var(--color-ink-soft)] mt-1">
            Talk with the Aurevia wellness companion in a safe space.
          </p>
        </Link>
      </div>

      {/* Loading skeleton */}
      {isLoading && (
        <div className="space-y-4" aria-busy="true" aria-label="Loading check-in history">
          <div className="h-36 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse" />
          <div className="h-48 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse" />
        </div>
      )}

      {/* Error state */}
      {!isLoading && error && (
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
            <div>
              <h2 className="text-sm font-semibold text-[var(--color-ink)]">Could not load check-in history</h2>
              <p className="text-xs text-[var(--color-ink-soft)] mt-1">{error}</p>
            </div>
          </div>
          <button
            onClick={() => void loadHistory()}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-sage)]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      )}

      {/* Empty state */}
      {!isLoading && !error && items.length === 0 && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-8 text-center">
          <ClipboardCheck className="w-8 h-8 text-[var(--color-sage)] mx-auto mb-3" />
          <h2 className="font-display text-xl text-[var(--color-ink)]">No check-ins yet</h2>
          <p className="text-sm text-[var(--color-ink-soft)] max-w-md mx-auto mt-2 mb-6">
            When you complete your first check-in, your summary, risk indicator, and history will appear here.
          </p>
          <Link
            to="/assessment"
            className="inline-flex items-center gap-2 rounded-full bg-[var(--color-ink)] text-white px-6 py-2.5 text-sm font-medium hover:bg-[var(--color-sage)] transition-colors"
          >
            Start your first check-in <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      )}

      {/* Latest check-in summary + History */}
      {!isLoading && !error && latest && latestTier && (
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Latest check-in card */}
          <div className="lg:col-span-2 rounded-2xl border border-[var(--color-border)] bg-white/75 p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[var(--color-sage)]">
                  Latest Check-in
                </p>
                <h2 className="font-display text-xl text-[var(--color-ink)] mt-0.5">
                  Reference {latest.case_code}
                </h2>
              </div>
              <span
                className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium border ${latestTier.badgeClass}`}
              >
                {latestTier.label} ({latest.score}/100)
              </span>
            </div>

            <div className="flex flex-wrap gap-4 text-xs text-[var(--color-ink-soft)]">
              <span className="inline-flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5" /> {formatDate(latest.created_at)}
              </span>
              <span className="capitalize">Status: {latest.case_status.replace('_', ' ')}</span>
            </div>

            {latest.scoring_note && (
              <p className="text-xs text-[var(--color-ink-soft)] bg-[var(--color-paper-dim)]/70 rounded-xl px-3.5 py-2.5">
                {latest.scoring_note}
              </p>
            )}

            <div className="space-y-1.5">
              <p className="text-xs font-medium text-[var(--color-ink)]">Recommended next steps</p>
              <ul className="space-y-1 text-xs text-[var(--color-ink-soft)] list-disc pl-4">
                {recommendations.map((rec, i) => (
                  <li key={i}>{rec}</li>
                ))}
              </ul>
            </div>

            <div className="pt-2 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border)]">
              <p className="text-[11px] text-[var(--color-ink-soft)]">
                Automated triage score only — not a clinical diagnosis.
              </p>
              <Link
                to={`/patient/assessments/${latest.id}`}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-sage)] hover:underline"
              >
                View full details <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

          {/* Emergency & Support Card */}
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/75 p-6 space-y-3">
            <div className="flex items-center gap-2 text-[var(--color-ink)]">
              <PhoneCall className="w-4 h-4 text-[var(--color-sage)]" />
              <h2 className="font-medium text-sm">Emergency & Support</h2>
            </div>
            <p className="text-xs text-[var(--color-ink-soft)] leading-relaxed">
              Confidential crisis support is available 24/7 if you ever need immediate help.
            </p>
            <div className="rounded-xl bg-[var(--color-paper-dim)]/70 p-3 space-y-1.5 text-xs">
              <p className="font-medium text-[var(--color-ink)]">Tele-MANAS (24/7)</p>
              <p className="font-mono text-[var(--color-sage)]">14416 / 1-800-891-4416</p>
              <p className="font-medium text-[var(--color-ink)] pt-1">Emergency Services</p>
              <p className="font-mono text-[var(--color-brick)]">112</p>
            </div>
          </div>
        </div>
      )}

      {/* Previous Check-in History Table */}
      {!isLoading && !error && items.length > 0 && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/75 overflow-hidden">
          <div className="px-6 py-4 border-b border-[var(--color-border)] flex items-center justify-between">
            <h2 className="font-medium text-sm text-[var(--color-ink)]">
              Check-in History ({total})
            </h2>
          </div>
          <div className="divide-y divide-[var(--color-border)]">
            {items.map((item) => {
              const style = getTierBadgeStyle(item.tier)
              return (
                <div
                  key={item.id}
                  className="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-white/60 transition-colors"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-medium text-[var(--color-ink)]">
                        {item.case_code}
                      </span>
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${style.badgeClass}`}
                      >
                        {style.label} · {item.score}/100
                      </span>
                      <span className="text-[11px] capitalize text-[var(--color-ink-soft)]">
                        {item.case_status.replace('_', ' ')}
                      </span>
                    </div>
                    <p className="text-xs text-[var(--color-ink-soft)]">
                      {formatDate(item.created_at)}
                    </p>
                  </div>

                  <Link
                    to={`/patient/assessments/${item.id}`}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-sage)] hover:underline shrink-0"
                  >
                    View details <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
