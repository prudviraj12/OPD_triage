import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Activity, BarChart3, ChevronDown, ChevronLeft, ChevronRight, ClipboardPlus, Database, FlaskConical,
  HeartPulse, History, Hospital, Info, LayoutDashboard, ListOrdered, LogOut, Menu, Siren, X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, useMeta } from '../api'
import { notice, type Alert, type PageList, type Staff } from '../types'
import { avatarLetters, ErrorNotice } from './ui'

const workItems = [
  { to: '/', title: 'Dashboard', icon: LayoutDashboard },
  { to: '/intake', title: 'New patient', icon: ClipboardPlus },
  { to: '/queue', title: 'Patient queue', icon: ListOrdered },
  { to: '/alerts', title: 'Emergency centre', icon: Siren },
  { to: '/history', title: 'Patient history', icon: History },
]
const insightItems = [
  { to: '/analytics', title: 'Analytics', icon: BarChart3 },
  { to: '/evaluation', title: 'Model evaluation', icon: FlaskConical },
]

export function Brand({ compact = false }: { compact?: boolean }) {
  return <span className="brand">
    <span className="brand-icon"><HeartPulse size={23} strokeWidth={2.4} /></span>
    {!compact && <span><strong>OPD Triage</strong><small>Nurse workspace</small></span>}
  </span>
}

export function Shell({ staff }: { staff: Staff }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(false)
  const openMenu = useRef<HTMLButtonElement>(null)
  const closeMenu = useRef<HTMLButtonElement>(null)
  const location = useLocation()
  const navigate = useNavigate()
  const cache = useQueryClient()
  const meta = useMeta()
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
      <div className="nav-label">{label}</div>
      {items.filter(item => item.to !== '/intake' || staff.role === 'nurse').map(item =>
        <NavLink key={item.to} to={item.to} end={item.to === '/'} title={item.title}
          onClick={() => setMobile(false)}
          className={({ isActive }) => 'nav-item' + (isActive ? ' active' : '')}>
          <item.icon size={18} /><span>{item.title}</span>
          {item.to === '/alerts' && open > 0 && <small className="nav-alert" aria-label={open + ' open alerts'}>{open}</small>}
        </NavLink>,
      )}
    </div>
  }

  return <div className={'app-shell' + (collapsed ? ' collapsed' : '') + (mobile ? ' mobile-open' : '')}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    {mobile && <button type="button" className="scrim" aria-label="Close navigation" onClick={() => setMobile(false)} />}
    <aside className="sidebar">
      <div className="sidebar-brand">
        <Link to="/" aria-label="OPD Triage home" onClick={() => setMobile(false)}><Brand /></Link>
        <button ref={closeMenu} type="button" className="icon-button mobile-close" aria-label="Close navigation"
          onClick={() => { setMobile(false); openMenu.current?.focus() }}><X size={19} /></button>
      </div>
      <nav aria-label="Staff navigation">
        {navGroup('Workspace', workItems)}
        {navGroup('Insights', insightItems)}
      </nav>
      <div className="sidebar-bottom">
        <div className="workspace-db"><Database size={16} /><span>{meta.data?.database === 'postgresql' ? 'PostgreSQL' : meta.data?.database === 'sqlite' ? 'SQLite demo' : 'Local database'}</span></div>
        <button type="button" className="sidebar-toggle" onClick={() => setCollapsed(value => !value)}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={!collapsed}>
          {collapsed ? <ChevronRight size={18} /> : <><ChevronLeft size={18} /><span>Collapse sidebar</span></>}
        </button>
      </div>
    </aside>
    <div className="app-body">
      <header className="app-header">
        <div className="header-breadcrumb">
          <button ref={openMenu} type="button" className="icon-button mobile-menu" aria-label="Open navigation" aria-expanded={mobile} onClick={() => setMobile(true)}><Menu size={21} /></button>
          <Hospital size={17} className="breadcrumb-icon" /><span className="breadcrumb-root">Outpatient Department</span>
          <ChevronRight size={14} className="breadcrumb-chevron" /><strong>{section ?? 'Workspace'}</strong>
        </div>
        <div className="header-actions">
          <span className="header-demo"><Activity size={15} />Demo environment</span>
          <details className="profile">
            <summary aria-label="Staff account">
              <span className="staff-avatar">{avatarLetters(staff.name)}</span>
              <span className="profile-name"><strong>{staff.name}</strong><small>{staff.role === 'nurse' ? 'OPD nurse' : 'Observer'}</small></span>
              <ChevronDown size={15} />
            </summary>
            <div className="profile-menu">
              <span className="muted">{staff.username}</span>
              <button type="button" className="button secondary small" disabled={logout.isPending} onClick={() => logout.mutate()}><LogOut size={15} /> Sign out</button>
              {logout.error && <ErrorNotice error={logout.error} />}
            </div>
          </details>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="main-content">
        <div className="prototype-notice"><Info size={15} /> <span>{notice}</span></div>
        <Outlet />
        <footer className="app-footer"><span>OPD Triage Assistant</span><span>Zenith 2K26 · M1887 · MLR Institute of Technology</span></footer>
      </main>
    </div>
  </div>
}
