import { useEffect } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AuthProvider } from './lib/auth'
import { useStore } from './store/useStore'
import { AppShell } from './components/AppShell'
import { ProtectedRoute } from './components/ProtectedRoute'
import { Landing } from './pages/Landing'
import { Assessment } from './pages/Assessment'
import { Chat } from './pages/Chat'
import { PatientLogin } from './pages/PatientLogin'
import { PatientRegister } from './pages/PatientRegister'
import { Dashboard } from './pages/Dashboard'
import { CaseManagement } from './pages/CaseManagement'
import { ReportView } from './pages/ReportView'
import { Analytics } from './pages/Analytics'
import { MapView } from './pages/MapView'
import { Notifications } from './pages/Notifications'
import { Admin } from './pages/Admin'
import { PatientDashboard } from './pages/PatientDashboard'
import { PatientAssessmentDetail } from './pages/PatientAssessmentDetail'
import { Journal } from './pages/Journal'
import { AuditLogs } from './pages/AuditLogs'
import { ChangePassword } from './pages/ChangePassword'

export default function App() {
  const hydrateSession = useStore((state) => state.hydrateSession)

  useEffect(() => {
    void hydrateSession()
  }, [hydrateSession])

  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<PatientLogin />} />
          <Route path="/register" element={<PatientRegister />} />
          <Route element={<ProtectedRoute />}>
            <Route path="/change-password" element={<ChangePassword />} />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['citizen', 'counselor', 'doctor', 'police', 'admin']} />}>
            <Route element={<AppShell />}>
              <Route path="/assessment" element={<Assessment />} />
              <Route path="/chat" element={<Chat />} />
            </Route>
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['citizen']} />}>
            <Route element={<AppShell />}>
              <Route path="/patient/dashboard" element={<PatientDashboard />} />
              <Route path="/patient/assessments/:id" element={<PatientAssessmentDetail />} />
              <Route path="/journal" element={<Journal />} />
            </Route>
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['counselor', 'doctor', 'police', 'admin']} />}>
            <Route element={<AppShell />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/cases" element={<CaseManagement />} />
              <Route path="/cases/:id/report" element={<ReportView />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/map" element={<MapView />} />
              <Route path="/notifications" element={<Notifications />} />
            </Route>
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['admin']} />}>
            <Route element={<AppShell />}>
              <Route path="/admin" element={<Admin />} />
              <Route path="/admin/audit-logs" element={<AuditLogs />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
