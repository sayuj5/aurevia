import { useEffect, useState } from 'react'
import { BookOpen, Plus, Trash2 } from 'lucide-react'
import {
  createJournalEntry,
  deleteJournalEntry,
  fetchJournalEntries,
  type JournalEntry,
} from '../api/patient'
import { Button } from '../components/ui/button'

export function Journal() {
  const [entries, setEntries] = useState<JournalEntry[]>([])
  const [content, setContent] = useState('')
  const [moodScore, setMoodScore] = useState<number | null>(5)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchJournalEntries()
      .then((data) => {
        if (!active) return
        setEntries(data)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Unable to load journal entries.')
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!content.trim() || isSaving) return
    setError('')
    setIsSaving(true)
    try {
      const created = await createJournalEntry(content.trim(), moodScore)
      setEntries((prev) => [created, ...prev])
      setContent('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save journal entry.')
    } finally {
      setIsSaving(false)
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await deleteJournalEntry(id)
      setEntries((prev) => prev.filter((item) => item.id !== id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete entry.')
    }
  }

  return (
    <div className="p-6 md:p-10 max-w-4xl mx-auto space-y-6">
      <div>
        <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-[var(--color-sage)] mb-1">
          Private Space
        </p>
        <h1 className="font-display text-2xl md:text-3xl text-[var(--color-ink)]">Personal Journal</h1>
        <p className="text-sm text-[var(--color-ink-soft)] mt-1">
          Your reflections are private to your account.
        </p>
      </div>

      <form
        onSubmit={handleSave}
        className="rounded-2xl border border-[var(--color-border)] bg-white/75 p-6 space-y-4"
      >
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Write whatever is on your mind today..."
          className="w-full min-h-32 resize-y rounded-xl border border-[var(--color-border)] bg-white/70 p-4 text-sm text-[var(--color-ink)] outline-none focus:border-[var(--color-sage)]"
        />

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 text-xs text-[var(--color-ink-soft)]">
            <label htmlFor="mood-range">Mood (1–10):</label>
            <input
              id="mood-range"
              type="range"
              min={1}
              max={10}
              value={moodScore ?? 5}
              onChange={(e) => setMoodScore(Number(e.target.value))}
              className="accent-[var(--color-sage)]"
            />
            <span className="font-mono font-medium text-[var(--color-ink)]">{moodScore ?? 5}</span>
          </div>

          <Button type="submit" disabled={isSaving || !content.trim()} className="gap-1.5 rounded-full">
            <Plus className="w-4 h-4" /> {isSaving ? 'Saving…' : 'Save Entry'}
          </Button>
        </div>

        {error && <p className="text-xs text-[var(--color-brick)]">{error}</p>}
      </form>

      {isLoading ? (
        <div className="h-32 rounded-2xl border border-[var(--color-border)] bg-white/50 animate-pulse" />
      ) : entries.length === 0 ? (
        <div className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-8 text-center">
          <BookOpen className="w-7 h-7 text-[var(--color-sage)] mx-auto mb-2" />
          <p className="text-sm text-[var(--color-ink-soft)]">No journal entries yet.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {entries.map((entry) => (
            <div
              key={entry.id}
              className="rounded-2xl border border-[var(--color-border)] bg-white/75 p-5 flex items-start justify-between gap-4"
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-3 text-xs text-[var(--color-ink-soft)]">
                  <span>{new Date(entry.created_at).toLocaleString()}</span>
                  {entry.mood_score !== null && (
                    <span className="font-mono px-2 py-0.5 rounded-full bg-[var(--color-paper-dim)] text-[var(--color-ink)]">
                      Mood {entry.mood_score}/10
                    </span>
                  )}
                </div>
                <p className="text-sm text-[var(--color-ink)] whitespace-pre-wrap">{entry.content}</p>
              </div>
              <button
                onClick={() => void handleDelete(entry.id)}
                aria-label="Delete journal entry"
                className="text-[var(--color-ink-soft)] hover:text-[var(--color-brick)] p-1"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
