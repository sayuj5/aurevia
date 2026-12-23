import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { KeyRound } from 'lucide-react'
import { changePasswordApi } from '../api/admin'
import { useStore } from '../store/useStore'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'

export function ChangePassword() {
  const user = useStore((s) => s.user)
  const setMustChangePassword = useStore((s) => s.setMustChangePassword)
  const logout = useStore((s) => s.logout)
  const navigate = useNavigate()

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (isSubmitting) return
    if (newPassword.length < 8) {
      setError('New password must be at least 8 characters.')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('New passwords do not match.')
      return
    }

    setError('')
    setIsSubmitting(true)
    try {
      await changePasswordApi({
        current_password: currentPassword,
        new_password: newPassword,
      })
      setMustChangePassword(false)
      if (user?.role === 'citizen') {
        navigate('/patient/dashboard', { replace: true })
      } else {
        navigate('/dashboard', { replace: true })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update password.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--color-paper)] flex items-center justify-center px-6 py-12">
      <div className="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-white/80 p-7 space-y-5 shadow-sm">
        <div className="flex items-center gap-2.5">
          <KeyRound className="w-5 h-5 text-[var(--color-sage)]" />
          <h1 className="font-display text-xl text-[var(--color-ink)]">Update Temporary Password</h1>
        </div>
        <p className="text-xs text-[var(--color-ink-soft)] leading-relaxed">
          Your account was provisioned with a temporary password. Choose a new personal password before accessing Aurevia.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="curr-pw">Temporary / Current Password</Label>
            <Input
              id="curr-pw"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="new-pw">New Password (min 8 characters)</Label>
            <Input
              id="new-pw"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="conf-pw">Confirm New Password</Label>
            <Input
              id="conf-pw"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>

          {error && <p className="text-xs text-[var(--color-brick)]">{error}</p>}

          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              onClick={() => {
                logout()
                navigate('/login', { replace: true })
              }}
              className="text-xs text-[var(--color-ink-soft)] hover:text-[var(--color-brick)]"
            >
              Sign out
            </button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Updating…' : 'Set New Password'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}
