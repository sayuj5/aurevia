import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Bell, Check, CheckCheck, RefreshCw } from 'lucide-react'
import { IS_DEMO_MODE } from '../api/client'
import { fetchAlerts, updateAlertStatus, type AlertItem } from '../api/staffWorkflow'
import { getTierBadgeStyle } from '../api/patient'
import { useStore } from '../store/useStore'

type StatusFilter = 'all' | 'new' | 'acknowledged' | 'resolved'

function formatTimestamp(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function Notifications() {
  const queryClient = useQueryClient()
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [actionError, setActionError] = useState('')
  const [updatingId, setUpdatingId] = useState<string | null>(null)

  const demoItems = useStore((s) => s.notifications)
  const markAllRead = useStore((s) => s.markAllNotificationsRead)

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['alerts', statusFilter],
    queryFn: () =>
      fetchAlerts({
        status: statusFilter === 'all' ? undefined : statusFilter,
        limit: 50,
      }),
    enabled: !IS_DEMO_MODE,
  })

  const handleTransition = async (alert: AlertItem, nextStatus: 'acknowledged' | 'resolved') => {
    setActionError('')
    setUpdatingId(alert.id)
    try {
      await updateAlertStatus(alert.id, nextStatus)
      await queryClient.invalidateQueries({ queryKey: ['alerts'] })
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to update alert.')
    } finally {
      setUpdatingId(null)
    }
  }

  if (IS_DEMO_MODE) {
    const unreadCount = demoItems.filter((n) => !n.read).length
    return (
      <div className="p-6 md:p-10 max-w-3xl space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="font-display text-2xl">Alerts & Notifications (Demo)</h1>
          {unreadCount > 0 && (
            <button onClick={markAllRead} className="text-xs text-[var(--color-sage)] font-medium">
              Mark all as read
            </button>
          )}
        </div>
        {demoItems.map((n) => (
          <div key={n.id} className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="font-mono text-xs">{n.caseCode}</p>
            <p className="text-sm text-[var(--color-ink)] mt-1">{n.message}</p>
          </div>
        ))}
      </div>
    )
  }

  const alerts = data?.items ?? []

  return (
    <div className="p-6 md:p-10 max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl text-[var(--color-ink)]">Alerts & Escalations</h1>
          <p className="text-sm text-[var(--color-ink-soft)]">
            High and critical risk alerts for cases you are authorized to review.
          </p>
        </div>
        <button
          onClick={() => void refetch()}
          className="inline-flex items-center gap-1.5 rounded-full border border-[var(--color-border)] bg-white px-3.5 py-1.5 text-xs font-medium hover:border-[var(--color-sage)]"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {(['all', 'new', 'acknowledged', 'resolved'] as const).map((statusKey) => (
          <button
            key={statusKey}
            onClick={() => setStatusFilter(statusKey)}
            className={`px-3 py-1.5 rounded-full text-xs font-medium capitalize transition-colors ${
              statusFilter === statusKey
                ? 'bg-[var(--color-ink)] text-white'
                : 'bg-white text-[var(--color-ink-soft)] border border-[var(--color-border)]'
            }`}
          >
            {statusKey}
          </button>
        ))}
      </div>

      {actionError && (
        <div className="rounded-xl border border-[var(--color-brick)]/30 bg-[var(--color-brick)]/10 px-4 py-2.5 text-xs text-[var(--color-brick)]">
          {actionError}
        </div>
      )}

      {isLoading ? (
        <div className="space-y-3" aria-busy="true">
          <div className="h-24 rounded-2xl bg-white/50 animate-pulse border border-[var(--color-border)]" />
          <div className="h-24 rounded-2xl bg-white/50 animate-pulse border border-[var(--color-border)]" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-5 h-5 text-[var(--color-brick)]" />
            <p className="text-sm text-[var(--color-ink)]">Unable to load alerts.</p>
          </div>
          <button
            onClick={() => void refetch()}
            className="text-xs font-medium text-[var(--color-sage)] hover:underline"
          >
            Retry
          </button>
        </div>
      ) : alerts.length === 0 ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-8 text-center">
          <Bell className="w-7 h-7 text-[var(--color-sage)] mx-auto mb-2" />
          <p className="text-sm text-[var(--color-ink-soft)]">
            No {statusFilter === 'all' ? '' : `${statusFilter} `}alerts found.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((alert) => {
            const tierStyle = getTierBadgeStyle(alert.tier)
            const isBusy = updatingId === alert.id
            return (
              <div
                key={alert.id}
                className={`rounded-2xl border p-5 space-y-3 ${
                  alert.status === 'new'
                    ? 'border-[var(--color-brick)]/40 bg-white'
                    : 'border-[var(--color-border)] bg-white/65'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/cases/${alert.case_id}/report`}
                      className="font-mono text-sm font-medium text-[var(--color-ink)] hover:text-[var(--color-sage)] hover:underline"
                    >
                      {alert.case_code ?? alert.case_id}
                    </Link>
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${tierStyle.badgeClass}`}
                    >
                      {tierStyle.label}
                    </span>
                    <span className="text-[11px] capitalize px-2 py-0.5 rounded-full bg-[var(--color-paper-dim)] text-[var(--color-ink-soft)]">
                      {alert.status}
                    </span>
                  </div>
                  <span className="text-xs text-[var(--color-ink-soft)]">
                    {formatTimestamp(alert.created_at)}
                  </span>
                </div>

                <p className="text-sm text-[var(--color-ink)]">{alert.message}</p>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <Link
                    to={`/cases/${alert.case_id}/report`}
                    className="text-xs font-medium text-[var(--color-sage)] hover:underline"
                  >
                    Open case report
                  </Link>

                  <div className="flex gap-2">
                    {alert.status === 'new' && (
                      <button
                        disabled={isBusy}
                        onClick={() => void handleTransition(alert, 'acknowledged')}
                        className="inline-flex items-center gap-1 rounded-full border border-[var(--color-border)] bg-white px-3 py-1.5 text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-sage)] disabled:opacity-50"
                      >
                        <Check className="w-3.5 h-3.5" /> Acknowledge
                      </button>
                    )}
                    {(alert.status === 'new' || alert.status === 'acknowledged') && (
                      <button
                        disabled={isBusy}
                        onClick={() => void handleTransition(alert, 'resolved')}
                        className="inline-flex items-center gap-1 rounded-full bg-[var(--color-ink)] text-white px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-sage)] disabled:opacity-50"
                      >
                        <CheckCheck className="w-3.5 h-3.5" /> Resolve
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
