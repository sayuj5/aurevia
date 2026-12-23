import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Bell,
  Calendar,
  Circle,
  Clock,
  FileText,
  Languages,
  MapPin,
  RefreshCw,
  ShieldAlert,
  UserCheck,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { fetchCases, tierMeta, type Tier } from '../api/cases'
import { IS_DEMO_MODE } from '../api/client'
import { fetchAlerts, fetchFollowUps } from '../api/staffWorkflow'
import { TideLine } from '../components/TideLine'
import { useTriageWebSocket } from '../hooks/useTriageWebSocket'
import { useStore } from '../store/useStore'

type FilterKey = Tier | 'all' | 'unassigned'

function formatTimestamp(iso?: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function Dashboard() {
  const liveStatus = useTriageWebSocket()
  const user = useStore((s) => s.user)
  const isAdmin = user?.role === 'admin'
  const [filter, setFilter] = useState<FilterKey>('all')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [nowMs] = useState(() => Date.now())

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['cases'],
    queryFn: fetchCases,
  })
  const { data: newAlertsPage } = useQuery({
    queryKey: ['alerts', 'new'],
    queryFn: () => fetchAlerts({ status: 'new', limit: 20 }),
    enabled: !IS_DEMO_MODE,
  })
  const { data: followUpsPage } = useQuery({
    queryKey: ['followups', 'scheduled'],
    queryFn: () => fetchFollowUps({ status: 'scheduled', limit: 20 }),
    enabled: !IS_DEMO_MODE,
  })

  const cases = useStore((s) => s.cases)
  const setCases = useStore((s) => s.setCases)

  useEffect(() => {
    if (data) setCases(data)
  }, [data, setCases])

  const unassignedCount = cases.filter((c) => !c.assignedTo).length
  const criticalOrHighCount = cases.filter(
    (c) => c.tier === 'critical' || c.tier === 'high'
  ).length
  const openCount = cases.filter((c) => c.status === 'open').length

  const filtered = cases.filter((c) => {
    if (filter === 'all') return true
    if (filter === 'unassigned') return !c.assignedTo
    return c.tier === filter
  })

  const selected = filtered.find((c) => c.id === selectedId) ?? filtered[0] ?? cases[0]

  if (isLoading) {
    return (
      <div className="p-6 md:p-10 space-y-4" aria-busy="true">
        <div className="h-20 rounded-2xl bg-white/50 animate-pulse border border-[var(--color-border)]" />
        <div className="h-96 rounded-2xl bg-white/50 animate-pulse border border-[var(--color-border)]" />
      </div>
    )
  }

  if (isError) {
    return (
      <div className="p-6 md:p-10">
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-[var(--color-brick)]" />
            <p className="text-sm text-[var(--color-ink)]">Unable to load the case queue.</p>
          </div>
          <button
            onClick={() => void refetch()}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium hover:border-[var(--color-sage)]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        </div>
      </div>
    )
  }

  if (cases.length === 0) {
    return (
      <div className="p-6 md:p-10">
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-10 text-center max-w-lg mx-auto mt-10">
          <h1 className="font-display text-xl text-[var(--color-ink)] mb-2">
            {isAdmin ? 'No cases submitted yet' : 'No cases assigned to you yet'}
          </h1>
          <p className="text-sm text-[var(--color-ink-soft)]">
            {isAdmin
              ? 'Submitted patient check-ins will appear here for triage and assignment.'
              : 'Cases assigned to your account by an administrator will appear here.'}
          </p>
        </div>
      </div>
    )
  }

  const filterOptions: FilterKey[] = isAdmin
    ? ['all', 'unassigned', 'critical', 'high', 'moderate', 'low']
    : ['all', 'critical', 'high', 'moderate', 'low']

  return (
    <div className="min-h-screen bg-[var(--color-paper)] flex flex-col">
      <header className="border-b border-[var(--color-border)] px-6 md:px-10 py-4 flex flex-wrap items-center justify-between gap-4 bg-white/60 backdrop-blur sticky top-0 z-10">
        <div>
          <span className="font-display text-lg text-[var(--color-ink)]">Case Triage Queue</span>
          <p className="text-xs text-[var(--color-ink-soft)]">
            {isAdmin ? 'All submitted cases across Aurevia' : 'Cases assigned to you'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <span className="flex items-center gap-1.5 text-[var(--color-ink-soft)]">
            <Circle
              className={`w-2 h-2 ${
                liveStatus === 'live'
                  ? 'fill-[var(--color-sage)] text-[var(--color-sage)]'
                  : 'fill-[var(--color-ink-soft)] text-[var(--color-ink-soft)]'
              }`}
            />
            {liveStatus === 'live'
              ? 'Live'
              : liveStatus === 'connecting'
                ? 'Connecting…'
                : 'Offline'}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-white border border-[var(--color-border)] font-medium">
            Total: {cases.length}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-[var(--color-brick)]/10 text-[var(--color-brick)] font-medium">
            High / Critical: {criticalOrHighCount}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-[var(--color-sage)]/10 text-[var(--color-sage)] font-medium">
            Open: {openCount}
          </span>
          <Link
            to="/notifications"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[var(--color-brick)]/10 text-[var(--color-brick)] font-medium hover:bg-[var(--color-brick)]/20"
          >
            <Bell className="w-3 h-3" /> New Alerts: {newAlertsPage?.total ?? 0}
          </Link>
          {isAdmin && (
            <span className="px-2.5 py-1 rounded-full bg-[var(--color-terracotta)]/15 text-[var(--color-terracotta)] font-medium">
              Unassigned: {unassignedCount}
            </span>
          )}
        </div>
      </header>

      <div className="grid lg:grid-cols-[380px_1fr] flex-1">
        <div className="border-r border-[var(--color-border)] flex flex-col">
          <div className="flex gap-1.5 p-3 border-b border-[var(--color-border)] overflow-x-auto">
            {filterOptions.map((key) => (
              <button
                key={key}
                onClick={() => setFilter(key)}
                className={`px-3 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition-colors ${
                  filter === key
                    ? 'bg-[var(--color-ink)] text-white'
                    : 'bg-white text-[var(--color-ink-soft)] hover:bg-[var(--color-paper-dim)]'
                }`}
              >
                {key === 'all'
                  ? 'All'
                  : key === 'unassigned'
                    ? `Unassigned (${unassignedCount})`
                    : tierMeta[key].label}
              </button>
            ))}
          </div>

          <div className="overflow-y-auto flex-1">
            {filtered.length === 0 ? (
              <p className="p-6 text-xs text-[var(--color-ink-soft)] text-center">
                No cases match this filter.
              </p>
            ) : (
              filtered
                .slice()
                .sort((a, b) => b.score - a.score)
                .map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setSelectedId(c.id)}
                    className={`w-full text-left p-4 border-b border-[var(--color-border)] transition-colors ${
                      selected?.id === c.id ? 'bg-white' : 'hover:bg-white/60'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono text-sm font-medium text-[var(--color-ink)]">
                        {c.code}
                      </span>
                      <span className="text-[11px] capitalize text-[var(--color-ink-soft)]">
                        {c.status.replace('_', ' ')}
                      </span>
                    </div>
                    <TideLine score={c.score} tier={c.tier} size="sm" />
                    <div className="flex items-center justify-between text-[11px] text-[var(--color-ink-soft)] mt-2">
                      <span>{c.assigned_to_name ?? (c.assignedTo ? 'Assigned' : 'Unassigned')}</span>
                      <span>{formatTimestamp(c.created_at)}</span>
                    </div>
                  </button>
                ))
            )}
          </div>
        </div>

        {selected && (
          <div className="p-6 md:p-10 space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2.5 mb-2">
                  <span className="font-display text-2xl text-[var(--color-ink)]">
                    {selected.code}
                  </span>
                  <span
                    className="text-xs font-medium px-2.5 py-0.5 rounded-full text-white"
                    style={{ backgroundColor: tierMeta[selected.tier].color }}
                  >
                    {tierMeta[selected.tier].label} ({selected.score}/100)
                  </span>
                  <span className="text-xs capitalize px-2.5 py-0.5 rounded-full border border-[var(--color-border)] bg-white text-[var(--color-ink-soft)]">
                    {selected.status.replace('_', ' ')}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--color-ink-soft)]">
                  <span className="flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" /> {selected.district}
                  </span>
                  <span className="flex items-center gap-1">
                    <Languages className="w-3.5 h-3.5" /> {selected.language}
                  </span>
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5" /> Created {formatTimestamp(selected.created_at)}
                  </span>
                  <span className="flex items-center gap-1">
                    <UserCheck className="w-3.5 h-3.5" />{' '}
                    {selected.assigned_to_name ?? (selected.assignedTo ? 'Assigned' : 'Unassigned')}
                    {selected.assigned_to_active === false && (
                      <span className="ml-1 px-2 py-0.5 rounded-full bg-[var(--color-brick)]/15 text-[var(--color-brick)] text-[10px] font-medium">
                        Inactive staff
                      </span>
                    )}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {isAdmin && (
                  <Link
                    to="/cases"
                    className="inline-flex items-center gap-1.5 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-sage)]"
                  >
                    Manage assignment
                  </Link>
                )}
                <Link
                  to={`/cases/${selected.id}/report`}
                  className="inline-flex items-center gap-2 rounded-full bg-[var(--color-ink)] text-white px-5 py-2 text-xs font-medium hover:bg-[var(--color-sage)] transition-colors"
                >
                  <FileText className="w-3.5 h-3.5" /> View Case & History{' '}
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>

            {selected.is_crisis && (
              <div className="rounded-2xl border border-[var(--color-brick)]/40 bg-[var(--color-brick)]/10 p-4 flex items-start gap-3">
                <ShieldAlert className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
                <div className="text-xs text-[var(--color-ink)]">
                  <p className="font-semibold text-[var(--color-brick)]">Crisis Flagged</p>
                  <p className="mt-0.5">
                    This case triggered a crisis escalation indicator in the latest assessment.
                  </p>
                </div>
              </div>
            )}

            <div className="grid sm:grid-cols-3 gap-4">
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
                <p className="text-xs text-[var(--color-ink-soft)] mb-1">Latest Risk Score</p>
                <p className="font-mono text-2xl font-medium text-[var(--color-ink)]">
                  {selected.score}/100
                </p>
              </div>
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
                <p className="text-xs text-[var(--color-ink-soft)] mb-1">Submitted Check-ins</p>
                <p className="font-mono text-2xl font-medium text-[var(--color-ink)]">
                  {selected.assessment_count ?? 0}
                </p>
              </div>
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
                <p className="text-xs text-[var(--color-ink-soft)] mb-1">Last Updated</p>
                <p className="text-sm font-medium text-[var(--color-ink)]">
                  {formatTimestamp(selected.updated_at ?? selected.created_at)}
                </p>
              </div>
            </div>

            {selected.scoring_note && (
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5">
                <h3 className="text-xs font-medium uppercase tracking-wide text-[var(--color-ink-soft)] mb-2">
                  Automated Scoring Note
                </h3>
                <p className="text-sm text-[var(--color-ink)] leading-relaxed">
                  {selected.scoring_note}
                </p>
              </div>
            )}

            {selected.featureAttribution.length > 0 && (
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5 space-y-3">
                <h3 className="text-xs font-medium uppercase tracking-wide text-[var(--color-ink-soft)]">
                  Signal Contribution Breakdown
                </h3>
                <div className="space-y-2.5">
                  {selected.featureAttribution.map((f) => (
                    <div key={f.feature} className="flex items-center justify-between text-xs">
                      <span className="text-[var(--color-ink)]">{f.feature}</span>
                      <span className="font-mono text-[var(--color-ink-soft)]">
                        +{Math.round(f.contribution * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {!IS_DEMO_MODE && followUpsPage && (
              <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-medium uppercase tracking-wide text-[var(--color-ink-soft)] flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-[var(--color-sage)]" /> Scheduled Follow-ups ({followUpsPage.total})
                  </h3>
                </div>
                {followUpsPage.items.length === 0 ? (
                  <p className="text-xs text-[var(--color-ink-soft)]">No scheduled follow-ups.</p>
                ) : (
                  <div className="space-y-2">
                    {followUpsPage.items.slice(0, 5).map((f) => {
                      const isOverdue = new Date(f.scheduled_for).getTime() < nowMs
                      return (
                        <div
                          key={f.id}
                          className="flex flex-wrap items-center justify-between gap-2 text-xs rounded-xl border border-[var(--color-border)] bg-white/80 px-3.5 py-2.5"
                        >
                          <div className="flex items-center gap-2">
                            <Link
                              to={`/cases/${f.case_id}/report`}
                              className="font-mono font-medium text-[var(--color-ink)] hover:text-[var(--color-sage)] hover:underline"
                            >
                              {f.case_code ?? f.case_id}
                            </Link>
                            {isOverdue && (
                              <span className="px-2 py-0.5 rounded-full bg-[var(--color-brick)]/15 text-[var(--color-brick)] text-[10px] font-medium">
                                Overdue
                              </span>
                            )}
                          </div>
                          <span className="text-[var(--color-ink-soft)]">
                            {formatTimestamp(f.scheduled_for)}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
