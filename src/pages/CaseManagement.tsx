import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { CheckCircle2, FileText } from 'lucide-react'
import {
  fetchCases,
  fetchStaffMembers,
  tierMeta,
  updateCaseApi,
  type CaseRecord,
} from '../api/cases'
import { IS_DEMO_MODE } from '../api/client'
import { mockUsers } from '../data/mockUsers'
import { useStore } from '../store/useStore'

const statusMeta: Record<CaseRecord['status'], { label: string; className: string }> = {
  open: { label: 'Open', className: 'bg-[var(--color-terracotta)]/15 text-[var(--color-terracotta)]' },
  in_review: { label: 'In review', className: 'bg-[var(--color-sage)]/15 text-[var(--color-sage)]' },
  closed: { label: 'Closed', className: 'bg-[var(--color-ink-soft)]/15 text-[var(--color-ink-soft)]' },
}

export function CaseManagement() {
  const user = useStore((s) => s.user)
  const isAdmin = user?.role === 'admin'
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['cases'],
    queryFn: fetchCases,
  })
  const { data: staffData } = useQuery({
    queryKey: ['staff-members'],
    queryFn: fetchStaffMembers,
    enabled: isAdmin && !IS_DEMO_MODE,
  })

  const [actionError, setActionError] = useState('')
  const [actionSuccess, setActionSuccess] = useState('')

  const cases = useStore((s) => s.cases)
  const setCases = useStore((s) => s.setCases)
  const updateStatus = useStore((s) => s.updateCaseStatus)
  const updateAssignee = useStore((s) => s.updateCaseAssignee)

  useEffect(() => {
    if (data) setCases(data)
  }, [data, setCases])

  const staffOptions = IS_DEMO_MODE
    ? mockUsers
        .filter((u) => u.role !== 'Admin')
        .map((u) => ({ id: u.id, email: u.name, display_name: u.name, role: u.role }))
    : staffData ?? []

  const handleStatusChange = async (caseId: string, nextStatus: CaseRecord['status']) => {
    setActionError('')
    setActionSuccess('')
    if (IS_DEMO_MODE) {
      updateStatus(caseId, nextStatus)
      return
    }
    try {
      const updated = await updateCaseApi(caseId, { status: nextStatus })
      setCases(cases.map((c) => (c.id === caseId ? updated : c)))
      setActionSuccess(`Updated status for ${updated.code} to ${nextStatus.replace('_', ' ')}.`)
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to update case status.')
      void refetch()
    }
  }

  const handleAssigneeChange = async (caseId: string, nextAssigneeId: string) => {
    setActionError('')
    setActionSuccess('')
    if (IS_DEMO_MODE) {
      updateAssignee(caseId, nextAssigneeId)
      return
    }
    try {
      const updated = await updateCaseApi(caseId, { assigned_to: nextAssigneeId })
      setCases(cases.map((c) => (c.id === caseId ? updated : c)))
      setActionSuccess(
        updated.assignedTo
          ? `Assigned ${updated.code} to ${updated.assigned_to_name ?? 'staff member'}.`
          : `Unassigned ${updated.code}.`
      )
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to assign case.')
      void refetch()
    }
  }

  return (
    <div className="p-6 md:p-10">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="font-display text-2xl">Case Management</h1>
          <p className="text-sm text-[var(--color-ink-soft)]">
            {isAdmin
              ? 'Assign cases to verified staff, update status, and review reports.'
              : 'Update status and review assessment history for your assigned cases.'}
          </p>
        </div>
      </div>

      {actionError && (
        <div className="mb-4 rounded-xl border border-[var(--color-brick)]/30 bg-[var(--color-brick)]/10 px-4 py-2.5 text-xs text-[var(--color-brick)]">
          {actionError}
        </div>
      )}

      {actionSuccess && (
        <div className="mb-4 rounded-xl border border-[var(--color-sage)]/30 bg-[var(--color-sage)]/10 px-4 py-2.5 text-xs text-[var(--color-sage)] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center text-sm text-[var(--color-ink-soft)]">
          Loading cases…
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center text-sm text-[var(--color-brick)]">
          Unable to load cases. Please check your connection and permissions.
        </div>
      ) : cases.length === 0 ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center text-sm text-[var(--color-ink-soft)]">
          No cases available.
        </div>
      ) : (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-[var(--color-border)] text-left text-xs text-[var(--color-ink-soft)] uppercase tracking-wide">
                <th className="px-5 py-3 font-medium">Case</th>
                <th className="px-5 py-3 font-medium">Tier</th>
                <th className="px-5 py-3 font-medium">District</th>
                <th className="px-5 py-3 font-medium">Status</th>
                <th className="px-5 py-3 font-medium">Assigned to</th>
                <th className="px-5 py-3 font-medium">Report</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.id} className="border-b border-[var(--color-border)] last:border-0">
                  <td className="px-5 py-3 font-mono">{c.code}</td>
                  <td className="px-5 py-3">
                    <span
                      className="text-xs font-medium px-2 py-0.5 rounded-full text-white"
                      style={{ backgroundColor: tierMeta[c.tier].color }}
                    >
                      {tierMeta[c.tier].label} ({c.score})
                    </span>
                  </td>
                  <td className="px-5 py-3 text-[var(--color-ink-soft)]">{c.district}</td>
                  <td className="px-5 py-3">
                    <select
                      value={c.status}
                      onChange={(e) =>
                        void handleStatusChange(c.id, e.target.value as CaseRecord['status'])
                      }
                      className={`text-xs font-medium rounded-full px-2.5 py-1 border-0 outline-none cursor-pointer ${statusMeta[c.status].className}`}
                    >
                      <option value="open">Open</option>
                      <option value="in_review">In review</option>
                      <option value="closed">Closed</option>
                    </select>
                  </td>
                  <td className="px-5 py-3">
                    {isAdmin ? (
                      <div className="flex flex-col gap-1">
                        <select
                          value={c.assignedTo ?? ''}
                          onChange={(e) => void handleAssigneeChange(c.id, e.target.value)}
                          className="text-xs rounded-lg border border-[var(--color-border)] bg-white px-2.5 py-1.5 outline-none focus:border-[var(--color-sage)]"
                        >
                          <option value="">Unassigned</option>
                          {c.assignedTo && c.assigned_to_active === false && (
                            <option value={c.assignedTo} disabled>
                              {c.assigned_to_name || c.assignedTo} (Inactive)
                            </option>
                          )}
                          {staffOptions.map((u) => (
                            <option key={u.id} value={u.id}>
                              {(u.display_name || u.email)} ({u.role})
                            </option>
                          ))}
                        </select>
                        {c.assigned_to_active === false && (
                          <span className="text-[10px] font-medium text-[var(--color-brick)]">
                            Assigned to inactive staff — reassign recommended
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-xs text-[var(--color-ink-soft)]">
                        {c.assigned_to_name ?? (c.assignedTo || 'Unassigned')}
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3">
                    <Link
                      to={`/cases/${c.id}/report`}
                      className="flex items-center gap-1.5 text-xs text-[var(--color-sage)] hover:text-[var(--color-ink)] font-medium"
                    >
                      <FileText className="w-3.5 h-3.5" /> View report
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
