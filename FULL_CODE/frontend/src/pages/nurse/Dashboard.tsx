import { warningLabel } from '../../constants/warnings'
import { useText } from '../../app/language'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CircleCheck, ClipboardCheck, ClipboardList, Clock3, Plus, Siren, Stethoscope, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, useMeta } from '../../services/api'
import { QueueTable } from '../../features/queue/QueueTable'
import { Empty, ErrorNotice, formatTime, Loading, PageHeader, Panel, TextLink, todayLabel } from '../../components/common/ui'
import type { DashboardData } from '../../types'

const indicators = [
  { key: 'total', label: 'Patients today', icon: UsersRound, color: 'blue' },
  { key: 'waiting', label: 'Waiting now', icon: Clock3, color: 'teal' },
  { key: 'emergency', label: 'Emergency cases', icon: Siren, color: 'red' },
  { key: 'manual', label: 'Nurse review', icon: ClipboardList, color: 'purple' },
  { key: 'consultation', label: 'In consultation', icon: Stethoscope, color: 'orange' },
  { key: 'completed', label: 'Completed today', icon: CircleCheck, color: 'green' },
] as const

export function Dashboard({ nurse }: { nurse: boolean }) {
  const t = useText()
  const meta = useMeta()
  const query = useQuery({
    queryKey: ['dashboard'], queryFn: () => api<DashboardData>('/dashboard'), refetchInterval: 4000,
  })
  const data = query.data
  return <>
    <PageHeader title={t("Dashboard")} description={<><span>{todayLabel()}</span></>}
      actions={nurse && <Link to="/intake" className="button primary"><Plus size={19} />{t("New patient")}</Link>} />
    {query.isPending && <Loading label="Loading the dashboard…" />}
    {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
    {data && <>
      {data.open_alerts > 0 && <section className="emergency-banner" role="status">
        <div className="emergency-icon"><Siren size={22} /></div>
        <div><strong>{t("Active emergency alerts")} · {data.open_alerts}</strong>
          <p>{t("Acknowledge each alert after reviewing the flagged findings.")}</p></div>
        <Link to="/alerts" className="button danger-button small">{t("View alerts")}<ArrowRight size={16} /></Link>
      </section>}
      <div className="metric-grid">
        {indicators.map(item => <div className="metric-card" key={item.key}>
          <span className={'metric-icon ' + item.color}><item.icon size={19} /></span>
          <span className="metric-label">{t(item.label)}</span>
          <strong>{data.counts[item.key]}</strong>
        </div>)}
      </div>
      <div className="dashboard-grid">
        <div className="stack">
          <Panel title={t("Waiting patients")} description={data.queue.total + ' waiting · ordered by clinical priority'}
            action={<TextLink to="/queue">{t("View queue")}</TextLink>}>
            <QueueTable rows={data.queue.items} compact />
            <div className="panel-footer"><span><span className="dot teal-dot" />Updated {formatTime(data.updated_at)}</span><span>{data.counts.assessed} assessed today</span></div>
          </Panel>
          <Panel title={t("Patients by department")} description="Nurse-confirmed assignments today" action={<TextLink to="/analytics">{t("Reports")}</TextLink>}>
            {Object.keys(data.departments).length ? <div className="department-list">
              {Object.entries(data.departments).sort((a, b) => b[1] - a[1]).map(([name, total]) =>
                <div key={name}><span><Stethoscope size={16} />{name}</span><strong>{total}</strong></div>,
              )}
            </div> : <Empty title="No departments assigned today" />}
          </Panel>
        </div>
        <div className="stack">
          <Panel title={t("Recent alerts")} action={<Link className="icon-button" to="/alerts" aria-label="Open emergency alerts"><ArrowRight size={17} /></Link>}>
            {data.alerts.length ? <div className="recent-alerts">
              {data.alerts.map(alert => <Link key={alert.id} to={'/visits/' + alert.visit_id} className="recent-alert">
                <span className={'recent-icon ' + (alert.acknowledged_at ? 'green' : 'red')}>
                  {alert.acknowledged_at ? <CircleCheck size={17} /> : <Siren size={17} />}
                </span>
                <span><strong>{alert.name}</strong><small>{alert.flags[0] && t(warningLabel(alert.flags[0].id, alert.flags[0].message))}</small>
                  <span className="alert-time">{formatTime(alert.created_at)} · {alert.acknowledged_at ? t('Acknowledged') : 'Needs acknowledgement'}</span></span>
              </Link>)}
            </div> : <Empty title="No emergency alerts" />}
          </Panel>
          <Panel title={t("Patients by level")} description="Confirmed priorities today">
            <div className="distribution">
              {Object.entries(data.triage).map(([level, total]) => <div className="distribution-row" key={level}>
                <span className={'level-dot level-' + level} /><span className="distribution-label">
                  {t("Level")} {level} <small>{t(meta.data?.levels[Number(level)] ?? '')}</small></span>
                <strong>{total}</strong>
              </div>)}
            </div>
          </Panel>
          <Panel title={t("Recent activity")}>
            {data.activity?.length ? <div className="recent-alerts">
              {data.activity.map(event => <Link key={event.id} to={'/visits/' + event.visit_id} className="recent-alert">
                <span className="recent-icon teal"><ClipboardCheck size={16} /></span>
                <span><strong>{event.name}</strong><small>{event.label} · {formatTime(event.created_at)}</small></span>
              </Link>)}
            </div> : <Empty title="No visit activity today" />}
          </Panel>
        </div>
      </div>
    </>}
  </>
}
