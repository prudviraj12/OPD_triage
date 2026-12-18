import { useText } from '../../app/language'
import { LanguagePicker } from '../../app/language'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AnalyticsPage, EvaluationPage } from './Analytics'
import { Brand } from '../../components/layout/Brand'
import { ErrorNotice } from '../../components/common/ui'
import { api } from '../../services/api'
import { notice, type Staff } from '../../types'
import '../../styles/portals.css'
export default function Management({ staff }: { staff: Staff }) {
  const t = useText()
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
          <LanguagePicker />
        <Link to="/">
          <Brand />
        </Link>
        <span>{staff.name}</span>
        <button onClick={() => logout.mutate()} disabled={logout.isPending}>
          {t("Sign out")}
        </button>
      </header>
      <main className="management">
        <nav aria-label={t("Management")}>
          <NavLink end to="/management">
            {t("Operations")}
          </NavLink>
          <NavLink to="/management/evaluation">{t("Model evaluation")}</NavLink>
        </nav>
        {logout.error && <ErrorNotice error={logout.error} />}
        {evaluation ? <EvaluationPage /> : <AnalyticsPage management />}
        <footer>{t(notice)}</footer>
      </main>
    </div>
  )
}
