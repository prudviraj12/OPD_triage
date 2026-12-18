import { useText } from './language'
import { lazy, Suspense } from 'react'
import { useLocation } from 'react-router-dom'

const Landing = lazy(() => import('../pages/landing/Landing'))
const Patient = lazy(() => import('../pages/patient/Patient'))
const Workspace = lazy(() => import('./Workspace'))

export function App() {
  const t = useText()
  const location = useLocation()
  return <Suspense fallback={<main className="boot" role="status">{t("Loading")}</main>}>
    {location.pathname === '/' ? <Landing /> : location.pathname.replace(/\/$/, '') === '/patient' ? <Patient /> : <Workspace />}
  </Suspense>
}
