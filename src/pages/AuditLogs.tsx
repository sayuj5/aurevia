import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, History, RefreshCw } from 'lucide-react'
import { fetchAuditLogs } from '../api/admin'

const ACTION_LABELS: Record<string, string> = {
  'staff.created': 'Staff account created',
  'staff.activated': 'Staff account activated',
  'staff.deactivated': 'Staff account deactivated',
  'staff.updated': 'Staff profile updated',
  'staff.password_changed': 'Password changed',
  'user.role_updated': 'User role updated',
  'case.assigned': 'Case assigned',
  'case.reassigned': 'Case reassigned',
  'case.unassigned': 'Case unassigned',
  'case.status_updated': 'Case status updated',
  'alert.acknowledged': 'Alert acknowledged',
  'alert.resolved': 'Alert resolved',
  'followup.created': 'Follow-up scheduled',
  'followup.completed': 'Follow-up completed',
  'followup.cancelled': 'Follow-up cancelled',
  'followup.missed': 'Follow-up marked missed',
  'followup.updated': 'Follow-up updated',
  'clinical_note.created': 'Clinical note added',
  'clinical_note.updated': 'Clinical note edited',
}

function formatDetails(details: Record<string, unknown>): string {
  const entries = Object.entries(details)
  if (entries.length === 0) return '—'
  return entries.map(([k, v]) => `${k.replace(/_/g, ' ')}: ${String(v ?? 'none')}`).join(' · ')
}

export function AuditLogs() {
  const [actionFilter, setActionFilter] = useState('')
  const [targetTypeFilter, setTargetTypeFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [offset, setOffset] = useState(0)
  const limit = 25

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['admin-audit-logs', actionFilter, targetTypeFilter, dateFrom, offset],
    queryFn: () =>
      fetchAuditLogs({
        action: actionFilter || undefined,
        target_type: targetTypeFilter || undefined,
        date_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
        limit,
        offset,
      }),
  })

  const items = data?.items ?? []
  const total = data?.total ?? 0

  return (
    <div className="p-6 md:p-10 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl text-[var(--color-ink)]">Audit Logs</h1>
          <p className="text-sm text-[var(--color-ink-soft)]">
            Append-only administrative and clinical workflow audit trail.
          </p>
        </div>
        <button
          onClick={() => void refetch()}
          className="inline-flex items-center gap-1.5 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium hover:border-[var(--color-sage)]"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="grid sm:grid-cols-3 gap-3">
        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value)
            setOffset(0)
          }}
          className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
        >
          <option value="">All actions</option>
          {Object.entries(ACTION_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>

        <select
          value={targetTypeFilter}
          onChange={(e) => {
            setTargetTypeFilter(e.target.value)
            setOffset(0)
          }}
          className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
        >
          <option value="">All target types</option>
          <option value="user">User / Staff</option>
          <option value="case">Case</option>
          <option value="alert">Alert</option>
          <option value="followup">Follow-up</option>
          <option value="clinical_note">Clinical Note</option>
        </select>

        <input
          type="date"
          value={dateFrom}
          onChange={(e) => {
            setDateFrom(e.target.value)
            setOffset(0)
          }}
          aria-label="Filter from date"
          className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
        />
      </div>

      {isLoading ? (
        <div className="h-48 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse" />
      ) : isError ? (
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm text-[var(--color-brick)]">
            <AlertTriangle className="w-4 h-4" /> Unable to load audit logs.
          </div>
          <button onClick={() => void refetch()} className="text-xs font-medium text-[var(--color-sage)]">
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-8 text-center">
          <History className="w-7 h-7 text-[var(--color-sage)] mx-auto mb-2" />
          <p className="text-sm text-[var(--color-ink-soft)]">No audit events match the current filters.</p>
        </div>
      ) : (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--color-border)] text-left text-[var(--color-ink-soft)] uppercase tracking-wide">
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-4 py-3 font-medium">Actor</th>
                <th className="px-4 py-3 font-medium">Action</th>
                <th className="px-4 py-3 font-medium">Target</th>
                <th className="px-4 py-3 font-medium">Details</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.id} className="border-b border-[var(--color-border)] last:border-0">
                  <td className="px-4 py-3 whitespace-nowrap text-[var(--color-ink-soft)]">
                    {new Date(row.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    {row.actor_name || row.actor_email || row.actor_id || 'System'}
                  </td>
                  <td className="px-4 py-3 font-medium text-[var(--color-ink)]">
                    {ACTION_LABELS[row.action] ?? row.action}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[var(--color-ink-soft)]">
                    {row.target_type}
                    {row.target_id ? `:${row.target_id.slice(0, 8)}` : ''}
                  </td>
                  <td className="px-4 py-3 text-[var(--color-ink-soft)]">{formatDetails(row.details)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {total > limit && (
        <div className="flex items-center justify-between text-xs text-[var(--color-ink-soft)]">
          <span>
            Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
          </span>
          <div className="flex gap-2">
            <button
              disabled={offset === 0}
              onClick={() => setOffset((o) => Math.max(0, o - limit))}
              className="rounded-full border border-[var(--color-border)] bg-white px-3.5 py-1.5 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              disabled={offset + limit >= total}
              onClick={() => setOffset((o) => o + limit)}
              className="rounded-full border border-[var(--color-border)] bg-white px-3.5 py-1.5 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
