import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  Bell,
  Calendar,
  Check,
  CheckCheck,
  Clock,
  Lock,
  NotebookPen,
  Plus,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { fetchCaseAssessments, fetchCaseById, tierMeta } from '../api/cases'
import { IS_DEMO_MODE } from '../api/client'
import { CHECK_IN_QUESTIONS, getTierBadgeStyle } from '../api/patient'
import {
  createCaseNote,
  createFollowUp,
  fetchAlerts,
  fetchCaseNotes,
  fetchFollowUps,
  updateAlertStatus,
  updateCaseNote,
  updateFollowUp,
  type FollowUpStatus,
} from '../api/staffWorkflow'
import { useStore } from '../store/useStore'

function formatTimestamp(iso?: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function ReportView() {
  const { id } = useParams()
  const queryClient = useQueryClient()
  const user = useStore((s) => s.user)
  const cases = useStore((s) => s.cases)
  const cached = cases.find((item) => item.id === id)
  const canAccessNotes =
    user?.role === 'counselor' || user?.role === 'doctor' || user?.role === 'admin'

  const [followUpDate, setFollowUpDate] = useState('')
  const [followUpNotes, setFollowUpNotes] = useState('')
  const [noteContent, setNoteContent] = useState('')
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null)
  const [editingNoteContent, setEditingNoteContent] = useState('')
  const [workflowError, setWorkflowError] = useState('')

  const { data: fetched, isLoading, isError } = useQuery({
    queryKey: ['case', id],
    queryFn: () => fetchCaseById(id!),
    enabled: Boolean(id) && !cached,
  })

  const {
    data: historyPage,
    isLoading: isHistoryLoading,
    isError: isHistoryError,
  } = useQuery({
    queryKey: ['case-assessments', id],
    queryFn: () => fetchCaseAssessments(id!, 25, 0),
    enabled: Boolean(id) && !IS_DEMO_MODE,
  })

  const { data: alertsPage, isLoading: isAlertsLoading } = useQuery({
    queryKey: ['alerts', 'case', id],
    queryFn: () => fetchAlerts({ case_id: id!, limit: 25 }),
    enabled: Boolean(id) && !IS_DEMO_MODE,
  })

  const { data: followUpsPage, isLoading: isFollowUpsLoading } = useQuery({
    queryKey: ['followups', 'case', id],
    queryFn: () => fetchFollowUps({ case_id: id!, limit: 25 }),
    enabled: Boolean(id) && !IS_DEMO_MODE,
  })

  const {
    data: notesPage,
    isLoading: isNotesLoading,
    isError: isNotesError,
  } = useQuery({
    queryKey: ['case-notes', id],
    queryFn: () => fetchCaseNotes(id!, 25, 0),
    enabled: Boolean(id) && canAccessNotes && !IS_DEMO_MODE,
  })

  const c = cached ?? fetched

  if (isLoading && !c) {
    return <div className="p-10 text-sm text-[var(--color-ink-soft)]">Loading report…</div>
  }

  if (isError || !c) {
    return (
      <div className="p-10 text-sm text-[var(--color-brick)]">
        Case report not found or unauthorized.
      </div>
    )
  }

  const maxContribution = Math.max(0.01, ...c.featureAttribution.map((f) => f.contribution))

  const handleAlertTransition = async (alertId: string, status: 'acknowledged' | 'resolved') => {
    setWorkflowError('')
    try {
      await updateAlertStatus(alertId, status)
      await queryClient.invalidateQueries({ queryKey: ['alerts'] })
    } catch (err) {
      setWorkflowError(err instanceof Error ? err.message : 'Failed to update alert.')
    }
  }

  const handleCreateFollowUp = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !followUpDate) return
    setWorkflowError('')
    try {
      await createFollowUp({
        case_id: id,
        scheduled_for: new Date(followUpDate).toISOString(),
        notes: followUpNotes.trim() || undefined,
      })
      setFollowUpDate('')
      setFollowUpNotes('')
      await queryClient.invalidateQueries({ queryKey: ['followups'] })
    } catch (err) {
      setWorkflowError(err instanceof Error ? err.message : 'Failed to schedule follow-up.')
    }
  }

  const handleFollowUpStatus = async (followupId: string, status: FollowUpStatus) => {
    setWorkflowError('')
    try {
      await updateFollowUp(followupId, { status })
      await queryClient.invalidateQueries({ queryKey: ['followups'] })
    } catch (err) {
      setWorkflowError(err instanceof Error ? err.message : 'Failed to update follow-up.')
    }
  }

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !noteContent.trim()) return
    setWorkflowError('')
    try {
      await createCaseNote(id, noteContent.trim())
      setNoteContent('')
      await queryClient.invalidateQueries({ queryKey: ['case-notes', id] })
    } catch (err) {
      setWorkflowError(err instanceof Error ? err.message : 'Failed to save clinical note.')
    }
  }

  const handleSaveNoteEdit = async (noteId: string) => {
    if (!id || !editingNoteContent.trim()) return
    setWorkflowError('')
    try {
      await updateCaseNote(noteId, editingNoteContent.trim())
      setEditingNoteId(null)
      setEditingNoteContent('')
      await queryClient.invalidateQueries({ queryKey: ['case-notes', id] })
    } catch (err) {
      setWorkflowError(err instanceof Error ? err.message : 'Failed to update clinical note.')
    }
  }

  return (
    <div className="p-6 md:p-10 max-w-4xl space-y-6">
      <Link
        to="/cases"
        className="inline-flex items-center gap-2 text-sm text-[var(--color-ink-soft)] hover:text-[var(--color-ink)]"
      >
        <ArrowLeft className="w-4 h-4" /> Back to case management
      </Link>

      <div>
        <div className="flex items-center gap-2 mb-1">
          <Sparkles className="w-5 h-5 text-[var(--color-sage)]" />
          <h1 className="font-display text-2xl">Case Triage Report</h1>
        </div>
        <p className="text-sm text-[var(--color-ink-soft)]">
          Case {c.code} · Status: <span className="capitalize">{c.status.replace('_', ' ')}</span> ·
          Assigned: {c.assigned_to_name ?? (c.assignedTo ? 'Assigned' : 'Unassigned')}
        </p>
      </div>

      {workflowError && (
        <div className="rounded-xl border border-[var(--color-brick)]/30 bg-[var(--color-brick)]/10 px-4 py-2.5 text-xs text-[var(--color-brick)]">
          {workflowError}
        </div>
      )}

      {c.is_crisis && (
        <div className="rounded-2xl border border-[var(--color-brick)]/40 bg-[var(--color-brick)]/10 p-4 flex items-start gap-3">
          <ShieldAlert className="w-5 h-5 text-[var(--color-brick)] shrink-0 mt-0.5" />
          <div className="text-xs text-[var(--color-ink)]">
            <p className="font-semibold text-[var(--color-brick)]">Crisis Indicator Active</p>
            <p className="mt-0.5">
              This case has an active crisis flag from its latest triage assessment.
            </p>
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6 space-y-3">
        <div className="flex items-center justify-between">
          <span className="font-mono text-3xl font-medium">
            {c.score}
            <span className="text-base text-[var(--color-ink-soft)]">/100</span>
          </span>
          <span
            className="text-xs font-medium px-3 py-1 rounded-full text-white"
            style={{ backgroundColor: tierMeta[c.tier].color }}
          >
            {tierMeta[c.tier].label} risk
          </span>
        </div>
        {c.scoring_note && (
          <p className="text-xs text-[var(--color-ink-soft)] bg-[var(--color-paper-dim)]/70 rounded-xl p-3">
            {c.scoring_note}
          </p>
        )}
      </div>

      {c.featureAttribution.length > 0 && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6">
          <h2 className="text-sm font-medium mb-1">Feature Contribution Breakdown</h2>
          <p className="text-xs text-[var(--color-ink-soft)] mb-5">
            Relative contribution to the automated triage score.
          </p>

          <div className="flex flex-col gap-4">
            {c.featureAttribution
              .slice()
              .sort((a, b) => b.contribution - a.contribution)
              .map((f) => (
                <div key={f.feature}>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="text-sm">{f.feature}</span>
                    <span className="font-mono text-xs text-[var(--color-ink-soft)]">
                      +{Math.round(f.contribution * 100)}%
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-[var(--color-paper-dim)] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[var(--color-sage)]"
                      style={{ width: `${(f.contribution / maxContribution) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Case Alerts Section */}
      {!IS_DEMO_MODE && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6 space-y-4">
          <h2 className="text-sm font-medium text-[var(--color-ink)] flex items-center gap-2">
            <Bell className="w-4 h-4 text-[var(--color-brick)]" /> Alerts ({alertsPage?.total ?? 0})
          </h2>
          {isAlertsLoading ? (
            <p className="text-xs text-[var(--color-ink-soft)]">Loading alerts…</p>
          ) : !alertsPage || alertsPage.items.length === 0 ? (
            <p className="text-xs text-[var(--color-ink-soft)]">No alerts recorded for this case.</p>
          ) : (
            <div className="space-y-2.5">
              {alertsPage.items.map((alert) => (
                <div
                  key={alert.id}
                  className="rounded-xl border border-[var(--color-border)] bg-white/80 p-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="capitalize font-medium text-[var(--color-ink)]">
                        {alert.tier} · {alert.status}
                      </span>
                      <span className="text-[var(--color-ink-soft)]">
                        {formatTimestamp(alert.created_at)}
                      </span>
                    </div>
                    <p className="text-xs text-[var(--color-ink-soft)]">{alert.message}</p>
                  </div>
                  <div className="flex gap-2">
                    {alert.status === 'new' && (
                      <button
                        onClick={() => void handleAlertTransition(alert.id, 'acknowledged')}
                        className="inline-flex items-center gap-1 rounded-full border border-[var(--color-border)] bg-white px-3 py-1 text-xs font-medium hover:border-[var(--color-sage)]"
                      >
                        <Check className="w-3 h-3" /> Acknowledge
                      </button>
                    )}
                    {(alert.status === 'new' || alert.status === 'acknowledged') && (
                      <button
                        onClick={() => void handleAlertTransition(alert.id, 'resolved')}
                        className="inline-flex items-center gap-1 rounded-full bg-[var(--color-ink)] text-white px-3 py-1 text-xs font-medium hover:bg-[var(--color-sage)]"
                      >
                        <CheckCheck className="w-3 h-3" /> Resolve
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Follow-ups Section */}
      {!IS_DEMO_MODE && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6 space-y-4">
          <h2 className="text-sm font-medium text-[var(--color-ink)] flex items-center gap-2">
            <Clock className="w-4 h-4 text-[var(--color-sage)]" /> Follow-ups (
            {followUpsPage?.total ?? 0})
          </h2>

          <form onSubmit={handleCreateFollowUp} className="grid sm:grid-cols-[1fr_1fr_auto] gap-2.5">
            <input
              type="datetime-local"
              value={followUpDate}
              onChange={(e) => setFollowUpDate(e.target.value)}
              required
              className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
            />
            <input
              type="text"
              value={followUpNotes}
              onChange={(e) => setFollowUpNotes(e.target.value)}
              placeholder="Optional follow-up purpose…"
              maxLength={1000}
              className="rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-xs outline-none focus:border-[var(--color-sage)]"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 rounded-full bg-[var(--color-ink)] text-white px-4 py-2 text-xs font-medium hover:bg-[var(--color-sage)]"
            >
              <Plus className="w-3.5 h-3.5" /> Schedule
            </button>
          </form>

          {isFollowUpsLoading ? (
            <p className="text-xs text-[var(--color-ink-soft)]">Loading follow-ups…</p>
          ) : !followUpsPage || followUpsPage.items.length === 0 ? (
            <p className="text-xs text-[var(--color-ink-soft)]">No follow-ups scheduled yet.</p>
          ) : (
            <div className="space-y-2.5">
              {followUpsPage.items.map((f) => (
                <div
                  key={f.id}
                  className="rounded-xl border border-[var(--color-border)] bg-white/80 p-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-medium text-[var(--color-ink)]">
                        {formatTimestamp(f.scheduled_for)}
                      </span>
                      <span className="capitalize px-2 py-0.5 rounded-full bg-[var(--color-paper-dim)] text-[var(--color-ink-soft)]">
                        {f.status}
                      </span>
                      {f.created_by_name && (
                        <span className="text-[var(--color-ink-soft)]">by {f.created_by_name}</span>
                      )}
                    </div>
                    {f.notes && <p className="text-xs text-[var(--color-ink-soft)]">{f.notes}</p>}
                  </div>

                  {f.status === 'scheduled' && (
                    <div className="flex gap-1.5">
                      <button
                        onClick={() => void handleFollowUpStatus(f.id, 'completed')}
                        className="rounded-full border border-[var(--color-border)] bg-white px-2.5 py-1 text-[11px] font-medium hover:border-[var(--color-sage)]"
                      >
                        Complete
                      </button>
                      <button
                        onClick={() => void handleFollowUpStatus(f.id, 'missed')}
                        className="rounded-full border border-[var(--color-border)] bg-white px-2.5 py-1 text-[11px] font-medium hover:border-[var(--color-terracotta)]"
                      >
                        Missed
                      </button>
                      <button
                        onClick={() => void handleFollowUpStatus(f.id, 'cancelled')}
                        className="rounded-full border border-[var(--color-border)] bg-white px-2.5 py-1 text-[11px] font-medium hover:border-[var(--color-brick)]"
                      >
                        Cancel
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Clinical Interaction Notes Section */}
      {!IS_DEMO_MODE && (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6 space-y-4">
          <h2 className="text-sm font-medium text-[var(--color-ink)] flex items-center gap-2">
            <NotebookPen className="w-4 h-4 text-[var(--color-sage)]" /> Clinical Interaction Notes
          </h2>

          {!canAccessNotes ? (
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-paper-dim)]/60 p-4 flex items-center gap-2.5 text-xs text-[var(--color-ink-soft)]">
              <Lock className="w-4 h-4 shrink-0" />
              <span>
                Clinical interaction notes are restricted to assigned counselors, doctors, and administrators.
              </span>
            </div>
          ) : (
            <>
              <form onSubmit={handleCreateNote} className="space-y-2.5">
                <textarea
                  value={noteContent}
                  onChange={(e) => setNoteContent(e.target.value)}
                  placeholder="Record a clinical interaction note (never visible to patients)…"
                  maxLength={5000}
                  className="w-full min-h-24 rounded-xl border border-[var(--color-border)] bg-white p-3 text-xs outline-none focus:border-[var(--color-sage)]"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={!noteContent.trim()}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[var(--color-ink)] text-white px-4 py-2 text-xs font-medium hover:bg-[var(--color-sage)] disabled:opacity-50"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add Note
                  </button>
                </div>
              </form>

              {isNotesLoading ? (
                <p className="text-xs text-[var(--color-ink-soft)]">Loading clinical notes…</p>
              ) : isNotesError ? (
                <p className="text-xs text-[var(--color-brick)]">
                  Unable to load clinical notes for this case.
                </p>
              ) : !notesPage || notesPage.items.length === 0 ? (
                <p className="text-xs text-[var(--color-ink-soft)]">No clinical notes recorded yet.</p>
              ) : (
                <div className="space-y-3">
                  {notesPage.items.map((note) => {
                    const canEdit = user?.role === 'admin' || user?.id === note.author_id
                    const isEditing = editingNoteId === note.id
                    return (
                      <div
                        key={note.id}
                        className="rounded-xl border border-[var(--color-border)] bg-white/80 p-4 space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--color-ink-soft)]">
                          <span>
                            <strong className="text-[var(--color-ink)]">
                              {note.author_name ?? 'Staff'}
                            </strong>{' '}
                            ({note.author_role ?? 'staff'}) · {formatTimestamp(note.created_at)}
                          </span>
                          {canEdit && !isEditing && (
                            <button
                              onClick={() => {
                                setEditingNoteId(note.id)
                                setEditingNoteContent(note.content)
                              }}
                              className="text-[var(--color-sage)] hover:underline"
                            >
                              Edit
                            </button>
                          )}
                        </div>
                        {isEditing ? (
                          <div className="space-y-2">
                            <textarea
                              value={editingNoteContent}
                              onChange={(e) => setEditingNoteContent(e.target.value)}
                              className="w-full min-h-20 rounded-xl border border-[var(--color-border)] bg-white p-2.5 text-xs outline-none focus:border-[var(--color-sage)]"
                            />
                            <div className="flex gap-2 justify-end">
                              <button
                                onClick={() => setEditingNoteId(null)}
                                className="text-xs text-[var(--color-ink-soft)] px-3 py-1"
                              >
                                Cancel
                              </button>
                              <button
                                onClick={() => void handleSaveNoteEdit(note.id)}
                                className="rounded-full bg-[var(--color-ink)] text-white px-3 py-1 text-xs font-medium"
                              >
                                Save
                              </button>
                            </div>
                          </div>
                        ) : (
                          <p className="text-xs text-[var(--color-ink)] whitespace-pre-wrap">
                            {note.content}
                          </p>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Assessment History Section */}
      <div className="rounded-2xl border border-[var(--color-border)] bg-white/70 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-medium text-[var(--color-ink)]">
            Assessment History {historyPage ? `(${historyPage.total})` : ''}
          </h2>
        </div>

        {isHistoryLoading ? (
          <p className="text-xs text-[var(--color-ink-soft)]">Loading assessment history…</p>
        ) : isHistoryError ? (
          <p className="text-xs text-[var(--color-brick)]">
            Unable to load assessment history for this case.
          </p>
        ) : !historyPage || historyPage.items.length === 0 ? (
          <p className="text-xs text-[var(--color-ink-soft)]">No assessments recorded for this case.</p>
        ) : (
          <div className="space-y-4">
            {historyPage.items.map((item) => {
              const badge = getTierBadgeStyle(item.tier)
              return (
                <div
                  key={item.id}
                  className="rounded-xl border border-[var(--color-border)] bg-white/80 p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs text-[var(--color-ink-soft)]">
                      <Calendar className="w-3.5 h-3.5" /> {formatTimestamp(item.created_at)}
                    </span>
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${badge.badgeClass}`}
                    >
                      {badge.label} · {item.score}/100
                    </span>
                  </div>

                  {item.scoring_note && (
                    <p className="text-xs text-[var(--color-ink-soft)]">{item.scoring_note}</p>
                  )}

                  {item.responses.answers.length > 0 && (
                    <div className="space-y-2 pt-1">
                      {item.responses.answers.map((ans, idx) => (
                        <div key={idx} className="text-xs">
                          <p className="font-medium text-[var(--color-ink-soft)]">
                            {CHECK_IN_QUESTIONS[idx] ?? `Response ${idx + 1}`}
                          </p>
                          <p className="text-[var(--color-ink)] whitespace-pre-wrap mt-0.5">
                            {ans}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {item.responses.note && (
                    <div className="text-xs border-t border-[var(--color-border)] pt-2">
                      <p className="font-medium text-[var(--color-ink-soft)]">Urgent Note</p>
                      <p className="text-[var(--color-ink)] whitespace-pre-wrap mt-0.5">
                        {item.responses.note}
                      </p>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      <p className="text-xs text-[var(--color-ink-soft)]">
        This report supports a counsellor&apos;s judgment. It does not replace clinical assessment.
      </p>
    </div>
  )
}
