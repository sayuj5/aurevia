import { useEffect } from 'react'
import { useStore } from '../store/useStore';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  FolderKanban,
  BarChart3,
  Map,
  Bell,
  ShieldCheck,
  LogOut,
  ClipboardCheck,
  BookOpen,
  MessageCircle,
  History,
} from 'lucide-react'
import { useAuth } from '../lib/auth'
import { IS_DEMO_MODE } from '../api/client'
import { mockNotifications } from '../data/mockUsers'
const NAV_ITEMS = [
  { to: '/patient/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['citizen'] },
  { to: '/assessment', label: 'New Check-in', icon: ClipboardCheck, roles: ['citizen'] },
  { to: '/journal', label: 'Journal', icon: BookOpen, roles: ['citizen'] },
  { to: '/chat', label: 'Support Chat', icon: MessageCircle, roles: ['citizen'] },
  { to: '/dashboard', label: 'Triage Queue', icon: LayoutDashboard, roles: ['counselor', 'doctor', 'police', 'admin'] },
  { to: '/cases', label: 'Case Management', icon: FolderKanban, roles: ['counselor', 'doctor', 'police', 'admin'] },
  { to: '/analytics', label: 'Analytics', icon: BarChart3, roles: ['counselor', 'doctor', 'police', 'admin'] },
  { to: '/map', label: 'Incident Map', icon: Map, roles: ['counselor', 'doctor', 'police', 'admin'] },
  { to: '/notifications', label: 'Notifications', icon: Bell, roles: ['counselor', 'doctor', 'police', 'admin'] },
  { to: '/admin', label: 'Admin', icon: ShieldCheck, roles: ['admin'] },
  { to: '/admin/audit-logs', label: 'Audit Logs', icon: History, roles: ['admin'] },
]

export function AppShell() {
  const notifications = useStore((state) => state.notifications);
  const setNotifications = useStore((state) => state.setNotifications)
  const latestAlert = notifications[0];
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation();
  const isMainPage = location.pathname === '/' || location.pathname === '/dashboard';
  const unread = notifications.filter((n) => !n.read).length

  useEffect(() => {
    if (IS_DEMO_MODE && notifications.length === 0) setNotifications(mockNotifications)
  }, [notifications.length, setNotifications])

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  const visibleNavItems = NAV_ITEMS.filter((item) => user?.role && item.roles.includes(user.role))

  return (
    <div className="min-h-screen bg-[var(--color-paper)] flex flex-col md:flex-row">
      {/* Mobile Header & Navigation */}
      <header className="md:hidden border-b border-[var(--color-border)] bg-white/60 px-4 py-3 space-y-2.5">
        <div className="flex items-center justify-between">
          <img src="/aurevia-logo.png" alt="Aurevia" className="h-9 w-auto object-contain" />
          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 text-xs text-[var(--color-ink-soft)] hover:text-[var(--color-brick)]"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign out
          </button>
        </div>
        <nav className="flex items-center gap-1.5 overflow-x-auto pb-1">
          {visibleNavItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-[var(--color-ink)] text-white'
                    : 'bg-white/70 text-[var(--color-ink-soft)] border border-[var(--color-border)]'
                }`
              }
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </NavLink>
          ))}
        </nav>
      </header>

      <aside className="hidden md:flex w-60 shrink-0 border-r border-[var(--color-border)] bg-white/40 flex-col">
        <div className="px-5 py-6 flex items-center gap-2">
          <img src="/aurevia-logo.png" alt="Aurevia" className="h-16 w-auto object-contain" />
          
          {/* Minimalist Bottom-Center Pill Alert */}
          {isMainPage && latestAlert && !latestAlert.read && (
            <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 animate-in fade-in slide-in-from-bottom-4 duration-500 ease-out">
              <div className="flex items-center gap-2.5 bg-white/60 backdrop-blur-md border border-red-400/40 shadow-[0_4px_20px_rgba(239,68,68,0.15)] px-4 py-2 rounded-full w-max max-w-[450px]">
                <span className="flex h-2 w-2 shrink-0 rounded-full bg-red-600 animate-pulse shadow-[0_0_5px_rgba(220,38,38,0.8)]"></span>
                <p className="text-xs font-semibold text-red-950 truncate">
                  <span className="font-bold mr-1 text-red-700">Alert:</span>
                  {latestAlert.message || 'Immediate review required.'}
                </p>
              </div>
            </div>
          )}
        </div>
        <nav className="flex-1 px-3 flex flex-col gap-1">
          {NAV_ITEMS.filter((item) => user?.role && item.roles.includes(user.role)).map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors relative ${
                  isActive
                    ? 'bg-[var(--color-ink)] text-white'
                    : 'text-[var(--color-ink-soft)] hover:bg-[var(--color-paper-dim)]'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              {label}
              {label === 'Notifications' && unread > 0 && (
                <span className="ml-auto bg-[var(--color-brick)] text-white text-[10px] font-semibold rounded-full w-4 h-4 flex items-center justify-center">
                  {unread}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="px-5 py-4 border-t border-[var(--color-border)]">
          <p className="text-sm font-medium">{user?.email ?? 'Guest'}</p>
          <p className="text-xs text-[var(--color-ink-soft)] mb-3">{user?.role ?? ''}</p>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 text-xs text-[var(--color-ink-soft)] hover:text-[var(--color-brick)] transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign out
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0">
        <Outlet />
      </div>
    </div>
  )
}
