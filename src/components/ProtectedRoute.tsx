import { Navigate, Outlet, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useStore } from '../store/useStore'

type AllowedRole = 'counselor' | 'doctor' | 'police' | 'citizen' | 'admin'

interface ProtectedRouteProps {
  allowedRoles?: AllowedRole[]
  children?: ReactNode
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const user = useStore((state) => state.user)
  const isAuthenticated = useStore((state) => state.isAuthenticated)
  const isHydrating = useStore((state) => state.isHydrating)
  const location = useLocation()

  if (isHydrating) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F6F8F7] text-[#5B6862] text-sm">
        Verifying session…
      </div>
    )
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (user.mustChangePassword && location.pathname !== '/change-password') {
    return <Navigate to="/change-password" replace />
  }

  if (allowedRoles && (!user.role || !allowedRoles.includes(user.role))) {
    return <Navigate to={user.role === 'citizen' ? '/patient/dashboard' : '/dashboard'} replace />
  }

  return children ? <>{children}</> : <Outlet />
}
