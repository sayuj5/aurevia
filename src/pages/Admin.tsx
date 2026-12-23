import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  Check,
  Copy,
  RefreshCw,
  ShieldAlert,
  UserPlus,
  Users,
  X,
} from 'lucide-react'
import {
  createAdminStaff,
  fetchAdminOverview,
  fetchAdminStaff,
  updateAdminStaffStatus,
  type StaffAccount,
  type StaffRole,
} from '../api/admin'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'

export function Admin() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all')
  const [offset, setOffset] = useState(0)
  const limit = 15

  const [actionError, setActionError] = useState('')
  const [actionSuccess, setActionSuccess] = useState('')

  // Create staff modal state
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [newName, setNewName] = useState('')
  const [newEmail, setNewEmail] = useState('')
  const [newRole, setNewRole] = useState<StaffRole>('counselor')
  const [isCreating, setIsCreating] = useState(false)
  const [createError, setCreateError] = useState('')
  const [createdTempPassword, setCreatedTempPassword] = useState<string | null>(null)
  const [createdEmail, setCreatedEmail] = useState('')
  const [copiedTemp, setCopiedTemp] = useState(false)

  // Deactivation confirmation modal state
  const [confirmDeactivate, setConfirmDeactivate] = useState<StaffAccount | null>(null)
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false)

  const {
    data: overview,
    isLoading: isOverviewLoading,
    isError: isOverviewError,
    refetch: refetchOverview,
  } = useQuery({
    queryKey: ['admin-overview'],
    queryFn: fetchAdminOverview,
  })

  const {
    data: staffPage,
    isLoading: isStaffLoading,
    isError: isStaffError,
    refetch: refetchStaff,
  } = useQuery({
    queryKey: ['admin-staff', roleFilter, statusFilter, search, offset],
    queryFn: () =>
      fetchAdminStaff({
        role: roleFilter || undefined,
        is_active:
          statusFilter === 'all' ? undefined : statusFilter === 'active',
        search: search.trim() || undefined,
        limit,
        offset,
      }),
  })

  const handleRefreshAll = () => {
    void refetchOverview()
    void refetchStaff()
  }

  const closeCreateModal = () => {
    setShowCreateModal(false)
    setNewName('')
    setNewEmail('')
    setNewRole('counselor')
    setCreateError('')
    setCreatedTempPassword(null)
    setCreatedEmail('')
    setCopiedTemp(false)
  }

  const handleCreateStaff = async (e: React.FormEvent) => {
    e.preventDefault()
    if (isCreating) return
    if (!newName.trim() || !newEmail.trim()) {
      setCreateError('Name and email are required.')
      return
    }
    setCreateError('')
    setIsCreating(true)
    try {
      const res = await createAdminStaff({
        display_name: newName.trim(),
        email: newEmail.trim().toLowerCase(),
        role: newRole,
      })
      setCreatedTempPassword(res.temporary_password)
      setCreatedEmail(res.user.email)
      await queryClient.invalidateQueries({ queryKey: ['admin-staff'] })
      await queryClient.invalidateQueries({ queryKey: ['admin-overview'] })
      await queryClient.invalidateQueries({ queryKey: ['staff-members'] })
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Unable to create staff account.')
    } finally {
      setIsCreating(false)
    }
  }

  const handleCopyPassword = async () => {
    if (!createdTempPassword) return
    try {
      await navigator.clipboard.writeText(createdTempPassword)
      setCopiedTemp(true)
    } catch {
      // ignore clipboard errors
    }
  }

  const handleStatusChange = async (account: StaffAccount, nextActive: boolean) => {
    if (isUpdatingStatus) return
    setActionError('')
    setActionSuccess('')
    setIsUpdatingStatus(true)
    try {
      const updated = await updateAdminStaffStatus(account.id, nextActive)
      setActionSuccess(
        `${updated.display_name || updated.email} has been ${
          updated.is_active ? 'activated' : 'deactivated'
        }.`
      )
      setConfirmDeactivate(null)
      await queryClient.invalidateQueries({ queryKey: ['admin-staff'] })
      await queryClient.invalidateQueries({ queryKey: ['admin-overview'] })
      await queryClient.invalidateQueries({ queryKey: ['staff-members'] })
      await queryClient.invalidateQueries({ queryKey: ['cases'] })
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to update staff status.')
    } finally {
      setIsUpdatingStatus(false)
    }
  }

  const staffItems = staffPage?.items ?? []
  const staffTotal = staffPage?.total ?? 0

  return (
    <div className="p-6 md:p-10 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl text-[var(--color-ink)]">Admin Operations</h1>
          <p className="text-sm text-[var(--color-ink-soft)]">
            Operational overview and verified staff lifecycle management.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleRefreshAll}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--color-border)] bg-white px-4 py-2 text-xs font-medium hover:border-[var(--color-sage)]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-2 bg-[var(--color-ink)] text-white px-4 py-2 rounded-full text-xs font-medium hover:bg-[var(--color-sage)] transition-colors"
          >
            <UserPlus className="w-4 h-4" /> Provision Staff
          </button>
        </div>
      </div>

      {/* Operational Overview */}
      {isOverviewLoading ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, idx) => (
            <div
              key={idx}
              className="h-24 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse"
            />
          ))}
        </div>
      ) : isOverviewError ? (
        <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-5 flex items-center justify-between">
          <span className="text-xs text-[var(--color-brick)] flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> Unable to load operational overview.
          </span>
          <button onClick={() => void refetchOverview()} className="text-xs text-[var(--color-sage)]">
            Retry
          </button>
        </div>
      ) : overview ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Total Users</p>
            <p className="font-mono text-2xl font-medium mt-1">{overview.total_users}</p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Active Staff</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-sage)] mt-1">
              {overview.active_staff}
            </p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Inactive Staff</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-ink-soft)] mt-1">
              {overview.inactive_staff}
            </p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Total Cases</p>
            <p className="font-mono text-2xl font-medium mt-1">{overview.total_cases}</p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Unassigned Cases</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-terracotta)] mt-1">
              {overview.unassigned_cases}
            </p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Cases w/ Inactive Staff</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-brick)] mt-1">
              {overview.cases_assigned_to_inactive_staff}
            </p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">New Alerts</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-brick)] mt-1">
              {overview.new_alerts}
            </p>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-4">
            <p className="text-xs text-[var(--color-ink-soft)]">Overdue Follow-ups</p>
            <p className="font-mono text-2xl font-medium text-[var(--color-terracotta)] mt-1">
              {overview.overdue_followups}
            </p>
          </div>
        </div>
      ) : null}

      {/* Staff Directory */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg text-[var(--color-ink)] flex items-center gap-2">
            <Users className="w-4 h-4 text-[var(--color-sage)]" /> Staff Directory ({staffTotal})
          </h2>
        </div>

        <div className="grid sm:grid-cols-3 gap-3">
          <Input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setOffset(0)
            }}
            placeholder="Search by name or email…"
          />
          <select
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value)
              setOffset(0)
            }}
            className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
          >
            <option value="">All staff roles</option>
            <option value="counselor">Counselor</option>
            <option value="doctor">Doctor</option>
            <option value="police">Police</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as 'all' | 'active' | 'inactive')
              setOffset(0)
            }}
            className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
          >
            <option value="all">All statuses</option>
            <option value="active">Active only</option>
            <option value="inactive">Inactive only</option>
          </select>
        </div>

        {actionError && (
          <div className="rounded-xl border border-[var(--color-brick)]/30 bg-[var(--color-brick)]/10 px-4 py-2.5 text-xs text-[var(--color-brick)]">
            {actionError}
          </div>
        )}
        {actionSuccess && (
          <div className="rounded-xl border border-[var(--color-sage)]/30 bg-[var(--color-sage)]/10 px-4 py-2.5 text-xs text-[var(--color-sage)]">
            {actionSuccess}
          </div>
        )}

        {isStaffLoading ? (
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center text-sm text-[var(--color-ink-soft)]">
            Loading staff directory…
          </div>
        ) : isStaffError ? (
          <div className="rounded-2xl border border-[var(--color-brick)]/30 bg-white/80 p-6 text-center text-xs text-[var(--color-brick)]">
            Unable to load staff accounts.
          </div>
        ) : staffItems.length === 0 ? (
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center text-sm text-[var(--color-ink-soft)]">
            No staff accounts match the current filters.
          </div>
        ) : (
          <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--color-border)] text-left text-xs text-[var(--color-ink-soft)] uppercase tracking-wide">
                  <th className="px-5 py-3 font-medium">Name</th>
                  <th className="px-5 py-3 font-medium">Email</th>
                  <th className="px-5 py-3 font-medium">Role</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Created</th>
                  <th className="px-5 py-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {staffItems.map((u) => (
                  <tr key={u.id} className="border-b border-[var(--color-border)] last:border-0">
                    <td className="px-5 py-3 font-medium text-[var(--color-ink)]">
                      {u.display_name || '—'}
                    </td>
                    <td className="px-5 py-3 text-[var(--color-ink-soft)] text-xs">{u.email}</td>
                    <td className="px-5 py-3">
                      <span className="text-xs capitalize px-2.5 py-0.5 rounded-full bg-[var(--color-paper-dim)] text-[var(--color-ink)]">
                        {u.role}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <span
                        className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${
                          u.is_active
                            ? 'bg-[var(--color-sage)]/15 text-[var(--color-sage)]'
                            : 'bg-[var(--color-brick)]/15 text-[var(--color-brick)]'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-xs text-[var(--color-ink-soft)]">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3">
                      {u.is_active ? (
                        <button
                          disabled={isUpdatingStatus}
                          onClick={() => setConfirmDeactivate(u)}
                          className="text-xs font-medium text-[var(--color-brick)] hover:underline disabled:opacity-50"
                        >
                          Deactivate
                        </button>
                      ) : (
                        <button
                          disabled={isUpdatingStatus}
                          onClick={() => void handleStatusChange(u, true)}
                          className="text-xs font-medium text-[var(--color-sage)] hover:underline disabled:opacity-50"
                        >
                          Activate
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {staffTotal > limit && (
          <div className="flex items-center justify-between text-xs text-[var(--color-ink-soft)]">
            <span>
              Showing {offset + 1}–{Math.min(offset + limit, staffTotal)} of {staffTotal}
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
                disabled={offset + limit >= staffTotal}
                onClick={() => setOffset((o) => o + limit)}
                className="rounded-full border border-[var(--color-border)] bg-white px-3.5 py-1.5 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Create Staff Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-white p-6 space-y-5 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg text-[var(--color-ink)]">
                {createdTempPassword ? 'Staff Account Created' : 'Provision Staff Account'}
              </h2>
              <button onClick={closeCreateModal} className="text-[var(--color-ink-soft)] hover:text-[var(--color-ink)]">
                <X className="w-4 h-4" />
              </button>
            </div>

            {createdTempPassword ? (
              <div className="space-y-4">
                <div className="rounded-xl border border-[var(--color-terracotta)]/40 bg-[var(--color-terracotta)]/10 p-3.5 flex items-start gap-2.5 text-xs text-[var(--color-ink)]">
                  <ShieldAlert className="w-4 h-4 text-[var(--color-terracotta)] shrink-0 mt-0.5" />
                  <p>
                    Deliver this temporary password securely to <strong>{createdEmail}</strong>. It will{' '}
                    <strong>not</strong> be shown again after you close this dialog. They will be required to change it on first login.
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-paper-dim)]/60 p-3 flex items-center justify-between gap-2">
                  <code className="font-mono text-xs break-all text-[var(--color-ink)]">
                    {createdTempPassword}
                  </code>
                  <button
                    type="button"
                    onClick={() => void handleCopyPassword()}
                    className="shrink-0 inline-flex items-center gap-1 rounded-full border border-[var(--color-border)] bg-white px-3 py-1 text-xs font-medium"
                  >
                    {copiedTemp ? <Check className="w-3.5 h-3.5 text-[var(--color-sage)]" /> : <Copy className="w-3.5 h-3.5" />}
                    {copiedTemp ? 'Copied' : 'Copy'}
                  </button>
                </div>

                <div className="flex justify-end">
                  <Button onClick={closeCreateModal}>Done</Button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleCreateStaff} className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="staff-name">Full Name</Label>
                  <Input
                    id="staff-name"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    placeholder="Dr. Meera Nair"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="staff-email">Email</Label>
                  <Input
                    id="staff-email"
                    type="email"
                    value={newEmail}
                    onChange={(e) => setNewEmail(e.target.value)}
                    placeholder="staff@aurevia.org"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="staff-role">Role</Label>
                  <select
                    id="staff-role"
                    value={newRole}
                    onChange={(e) => setNewRole(e.target.value as StaffRole)}
                    className="w-full rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-sm outline-none focus:border-[var(--color-sage)]"
                  >
                    <option value="counselor">Counselor</option>
                    <option value="doctor">Doctor</option>
                    <option value="police">Police</option>
                  </select>
                </div>
                <p className="text-[11px] text-[var(--color-ink-soft)]">
                  A one-time cryptographically random temporary password will be generated for first-time login.
                </p>

                {createError && <p className="text-xs text-[var(--color-brick)]">{createError}</p>}

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={closeCreateModal}
                    className="px-4 py-2 text-xs text-[var(--color-ink-soft)]"
                  >
                    Cancel
                  </button>
                  <Button type="submit" disabled={isCreating}>
                    {isCreating ? 'Creating…' : 'Create Staff Account'}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Deactivate Confirmation Modal */}
      {confirmDeactivate && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-white p-6 space-y-4 shadow-xl">
            <h2 className="font-display text-lg text-[var(--color-ink)]">Deactivate Staff Account?</h2>
            <p className="text-xs text-[var(--color-ink-soft)] leading-relaxed">
              Deactivating <strong>{confirmDeactivate.display_name || confirmDeactivate.email}</strong> will immediately revoke their API and WebSocket access and block new case assignments. Existing cases and clinical records will be preserved.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConfirmDeactivate(null)}
                className="px-4 py-2 text-xs text-[var(--color-ink-soft)]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isUpdatingStatus}
                onClick={() => void handleStatusChange(confirmDeactivate, false)}
                className="rounded-full bg-[var(--color-brick)] text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
              >
                {isUpdatingStatus ? 'Deactivating…' : 'Confirm Deactivate'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
