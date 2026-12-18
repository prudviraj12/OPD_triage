import { useText } from '../../app/language'
import { LanguagePicker } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BarChart3, ChevronDown, ChevronLeft, ChevronRight, ClipboardPlus,
  History, Hospital, Info, LayoutDashboard, ListOrdered, LogOut, Menu, Siren, X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Brand } from './Brand'
import { EmergencyAlert } from '../../features/emergency/EmergencyAlert'
import { EmergencyButton } from '../../features/emergency/EmergencyButton'
import { api } from '../../services/api'
import { notice, type Alert, type PageList, type Staff } from '../../types'
import { avatarLetters, ErrorNotice } from '../common/ui'

const workItems = [
  { to: '/workspace', title: 'Dashboard', icon: LayoutDashboard },
  { to: '/intake', title: 'New patient', icon: ClipboardPlus },
  { to: '/queue', title: 'Patient queue', icon: ListOrdered },
  { to: '/alerts', title: 'Emergency alerts', icon: Siren },
  { to: '/history', title: 'Patient history', icon: History },
]
const insightItems = [
  { to: '/analytics', title: 'Reports', icon: BarChart3 },
]

export function Shell({ staff }: { staff: Staff }) {
  const t = useText()
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(false)
  const openMenu = useRef<HTMLButtonElement>(null)
  const closeMenu = useRef<HTMLButtonElement>(null)
  const location = useLocation()
  const navigate = useNavigate()
  const cache = useQueryClient()

  const active = useQuery({
    queryKey: ['alerts', 'count'],
    queryFn: () => api<PageList<Alert>>('/alerts?acknowledged=false&limit=1'),
    refetchInterval: 4000,
  })
  const open = active.data?.total ?? 0
  const logout = useMutation({
    mutationFn: () => api<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => { cache.clear(); cache.setQueryData(['staff'], null); navigate('/login', { replace: true }) },
  })
  useEffect(() => { window.scrollTo(0, 0) }, [location.pathname])
  useEffect(() => {
    if (!mobile) return
    closeMenu.current?.focus()
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobile(false)
        openMenu.current?.focus()
      }
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [mobile])
  const section = location.pathname.startsWith('/visits/') ? 'Patient assessment' :
    [...workItems, ...insightItems].find(item => location.pathname === item.to || location.pathname.startsWith(item.to + '/'))?.title

  function navGroup(label: string, items: typeof workItems) {
    return <div className="nav-group">
      <div className="nav-label">{t(label)}</div>
      {items.filter(item => item.to !== '/intake' || staff.role === 'nurse').map(item =>
        <NavLink key={item.to} to={item.to} end={item.to === '/workspace'} title={t(item.title)} aria-label={t(item.title)}
          onClick={() => setMobile(false)}
          className={({ isActive }) => 'nav-item' + (isActive ? ' active' : '')}>
          <item.icon size={18} /><span>{t(item.title)}</span>
          {item.to === '/alerts' && open > 0 && <small className="nav-alert" aria-label={open + ' open alerts'}>{open}</small>}
        </NavLink>,
      )}
    </div>
  }

  return <div className={'app-shell' + (collapsed ? ' collapsed' : '') + (mobile ? ' mobile-open' : '')}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    {mobile && <button type="button" className="scrim" aria-label={t("Close navigation")} onClick={() => setMobile(false)} />}
    <aside className="sidebar">
      <div className="sidebar-brand">
        <Link to="/" aria-label="OPD Triage overview" onClick={() => setMobile(false)}><Brand /></Link>
        <button ref={closeMenu} type="button" className="icon-button mobile-close" aria-label={t("Close navigation")}
          onClick={() => { setMobile(false); openMenu.current?.focus() }}><X size={19} /></button>
      </div>
      <nav aria-label="Staff navigation">
        {navGroup('Workspace', workItems)}
        {navGroup('Insights', insightItems)}
      </nav>
      <div className="sidebar-bottom">
        <button type="button" className="sidebar-toggle" onClick={() => setCollapsed(value => !value)}
          aria-label={collapsed ? t('Expand sidebar') : t('Collapse sidebar')} aria-expanded={!collapsed}>
          {collapsed ? <ChevronRight size={18} /> : <><ChevronLeft size={18} /><span>{t("Collapse sidebar")}</span></>}
        </button>
      </div>
    </aside>
    <div className="app-body">
      <header className="app-header">
        <div className="header-breadcrumb">
          <button ref={openMenu} type="button" className="icon-button mobile-menu" aria-label={t("Open navigation")} aria-expanded={mobile} onClick={() => setMobile(true)}><Menu size={21} /></button>
          <Hospital size={17} className="breadcrumb-icon" /><span className="breadcrumb-root">{t("Outpatient Department")}</span>
          <ChevronRight size={14} className="breadcrumb-chevron" /><strong>{t(section ?? 'Workspace')}</strong>
        </div>
        <div className="header-actions">
          <LanguagePicker />
          {staff.role === 'nurse' && <EmergencyButton />}
          <details className="profile">
            <summary aria-label="Staff account">
              <span className="staff-avatar">{avatarLetters(staff.name)}</span>
              <span className="profile-name"><strong>{staff.name}</strong><small>{staff.role === 'nurse' ? t('OPD nurse') : t('Observer')}</small></span>
              <ChevronDown size={15} />
            </summary>
            <div className="profile-menu">
              <span className="muted">{staff.username}</span>
              <button type="button" className="button secondary small" disabled={logout.isPending} onClick={() => logout.mutate()}><LogOut size={15} /> {t("Sign out")}</button>
              {logout.error && <ErrorNotice error={logout.error} />}
            </div>
          </details>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="main-content">
        {(staff.role === 'nurse' || staff.role === 'observer') && <EmergencyAlert nurse={staff.role === 'nurse'} />}
        <Outlet />
        <footer className="app-footer"><span className="foot-notice"><Info size={14} />{t(notice)}</span></footer>
      </main>
    </div>
  </div>
}
