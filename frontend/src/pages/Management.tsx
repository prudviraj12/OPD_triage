import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AnalyticsPage, EvaluationPage } from './Analytics'
import { Brand } from '../components/Brand'
import { ErrorNotice } from '../components/ui'
import { api } from '../api'
import { notice, type Staff } from '../types'
import './portals.css'
export default function Management({ staff }: { staff: Staff }) {
  const evaluation = useLocation().pathname === '/management/evaluation'
  const cache = useQueryClient(),
    navigate = useNavigate()
  const logout = useMutation({
    mutationFn: () => api('/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      cache.clear()
      cache.setQueryData(['staff'], null)
      navigate('/', { replace: true })
    },
  })
  return (
    <div className="portal">
      <header>
        <Link to="/">
          <Brand />
        </Link>
        <span>{staff.name}</span>
        <button onClick={() => logout.mutate()} disabled={logout.isPending}>
          Sign out
        </button>
      </header>
      <main className="management">
        <nav aria-label="Management">
          <NavLink end to="/management">
            Operations
          </NavLink>
          <NavLink to="/management/evaluation">Model evaluation</NavLink>
          {staff.role !== 'management' && <Link to="/workspace">Nurse workspace</Link>}
        </nav>
        {logout.error && <ErrorNotice error={logout.error} />}
        {evaluation ? <EvaluationPage /> : <AnalyticsPage management />}
        <footer>{notice}</footer>
      </main>
    </div>
  )
}
