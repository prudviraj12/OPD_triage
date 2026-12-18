import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { ApiError, getStaff } from '../services/api'
import { Shell } from '../components/layout/Shell'
import { ErrorNotice, Loading } from '../components/common/ui'
import { AlertsPage } from '../pages/nurse/Alerts'
import { AssessmentPage } from '../pages/nurse/Assessment'
import { Dashboard } from '../pages/nurse/Dashboard'
import { HistoryPage } from '../pages/nurse/History'
import { IntakePage } from '../pages/nurse/Intake'
import { LoginPage } from '../features/authentication/Login'
import { QueuePage } from '../pages/nurse/Queue'

const Management = lazy(() => import('../pages/management/Management'))
const AnalyticsPage = lazy(() => import('../pages/management/Analytics').then(module => ({ default: module.AnalyticsPage })))

export default function Workspace() {
  const location = useLocation()
  const staff = useQuery({
    queryKey: ['staff'], queryFn: async () => {
      try { return await getStaff() }
      catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    staleTime: 60000,
  })
  if (staff.isPending) return <div className="boot"><Loading label="Opening the staff workspace…" /></div>
  if (!staff.data) {
    if (location.pathname !== '/login' && !staff.isError) {
      return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />
    }
    return <LoginPage error={staff.isError ? staff.error : undefined} />
  }
  if (location.pathname === '/login') {
    const target = location.state?.from
    const internal = typeof target === 'string' && /^\/(?![\/\\])/.test(target) && target !== '/login'
    return <Navigate to={internal ? target : '/workspace'} replace />
  }
  if (location.pathname.startsWith('/management')) return staff.data.role === 'management' ? <Management staff={staff.data} /> : <Navigate to="/workspace" replace />
  if (staff.data.role === 'management') return <Navigate to="/management" replace />
  const nurse = staff.data.role === 'nurse'
  return <Routes>
    <Route element={<Shell staff={staff.data} />}>
      <Route path="workspace" element={<Dashboard nurse={nurse} />} />
      <Route path="queue" element={<QueuePage nurse={nurse} />} />
      <Route path="intake" element={nurse ? <IntakePage /> : <ErrorNotice error="Nurse access is required." />} />
      <Route path="visits/:id" element={<AssessmentPage nurse={nurse} />} />
      <Route path="visits/:id/update" element={nurse ? <IntakePage revise /> : <ErrorNotice error="Nurse access is required." />} />
      <Route path="alerts" element={<AlertsPage nurse={nurse} />} />
      <Route path="history" element={<HistoryPage nurse={nurse} />} />
      <Route path="history/:code" element={<HistoryPage nurse={nurse} />} />
      <Route path="analytics" element={<Suspense fallback={<Loading />}><AnalyticsPage /></Suspense>} />
      <Route path="*" element={<Navigate to="/workspace" replace />} />
    </Route>
  </Routes>
}
