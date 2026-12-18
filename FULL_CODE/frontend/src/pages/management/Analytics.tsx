import { useText } from '../../app/language'
import { useQuery } from '@tanstack/react-query'
import { Clock3, ShieldAlert, Siren, UsersRound } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../services/api'
import { Empty, ErrorNotice, formatDay, formatStamp, Loading, PageHeader, Panel } from '../../components/common/ui'
import levels from '../../../../backend/app/services/assessments/triage_labels.json'
import { statusLabels, type Status, type AnalyticsData } from '../../types'

const palette = ['#dc4a54', '#e87d37', '#ca9719', '#30966d', '#4e78d6']

export function AnalyticsPage({management = false}: {management?: boolean} = {}) {
  const t = useText()
  const [days, setDays] = useState(7)

  const query = useQuery({
    queryKey: ['analytics', days], queryFn: () => api<AnalyticsData>('/analytics?days=' + days), refetchInterval: 10000,
  })
  const data = query.data
  return <>
    <PageHeader title={management ? t("Hospital operations") : t("Reports")} description="Fictional visits"
      actions={<label className="inline-select">{t("Period")} <select value={days} onChange={event => setDays(Number(event.target.value))}>
        <option value={7}>{t("Last 7 days")}</option><option value={14}>{t("Last 14 days")}</option><option value={30}>{t("Last 30 days")}</option>
      </select></label>} />
    {query.isPending && <Loading label="Calculating visit activity…" />}
    {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
    {data && <>
      <div className="summary-grid">
        <Summary icon={<UsersRound size={19} />} tone="blue" label={t("Registered visits")} value={data.total} />
        <Summary icon={<Clock3 size={19} />} tone="teal" label={t("Median wait to consultation")} value={data.waiting.median_minutes == null ? '—' : data.waiting.median_minutes + ' min'} />
        <Summary icon={<Siren size={19} />} tone="red" label={t("Emergency alerts created")} value={data.emergency_alerts} />
        <Summary icon={<ShieldAlert size={19} />} tone="purple" label={t("Visits sent to nurse review")} value={data.manual_reviews} />
      </div>
      <div className="chart-grid">
        <Panel title={t("Patient volume")} description="Visits registered each day, India Standard Time">
          <div className="chart-body" aria-label="Area chart of visits per day">
            <ResponsiveContainer width="100%" height={244}>
              <AreaChart data={data.volume} margin={{ left: 0, right: 16, top: 9, bottom: 4 }}>
                <CartesianGrid vertical={false} stroke="#e8edf2" /><XAxis dataKey="date" tickFormatter={date => formatDay(date).split(' ').slice(0, 2).join(' ')} minTickGap={30} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} width={34} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                <Tooltip labelFormatter={label => formatDay(String(label))} /><Area dataKey="visits" name="Visits" type="monotone" stroke="#087a74" strokeWidth={2} fill="#d8efeb" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title={t("Patients by level")} description="Nurse-confirmed priorities">
          <div className="chart-body" aria-label="Bar chart of confirmed triage levels">
            <ResponsiveContainer width="100%" height={244}>
              <BarChart data={Object.entries(data.triage).map(([level, count]) => ({ label: t('Level ') + level, count, level }))} margin={{ left: 0, right: 16, top: 9, bottom: 4 }}>
                <CartesianGrid vertical={false} stroke="#e8edf2" /><XAxis dataKey="label" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} width={34} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip />
                <Bar dataKey="count" name="Confirmed visits" maxBarSize={34} radius={[5, 5, 0, 0]} isAnimationActive={false}>
                  {palette.map(color => <Cell key={color} fill={color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="chart-legend">{Object.entries(data.triage).map(([level, count]) => <span key={level}>
            <span className={'level-dot level-' + level} />{levels[level as keyof typeof levels] ?? t('Level ') + level}: <strong>{count}</strong>
          </span>)}</div>
        </Panel>
        <Panel title={t("Patients by department")} description="Visits with a confirmed department">
          {Object.keys(data.departments).length ? <div className="department-list">
            {Object.entries(data.departments).sort((a, b) => b[1] - a[1]).map(([name, total]) =>
              <div key={name}><span>{name}</span><strong>{total}</strong></div>,
            )}
          </div> : <Empty title="No confirmed departments in this period" />}
        </Panel>
        {management && <Panel title={t("Current queue")} description="Patients waiting now, across all arrival dates">
          <dl className="detail-list">{Object.entries(data.queue_now).map(([status, count]) =>
            <div key={status}><dt>{t(statusLabels[status as Status])}</dt><dd>{count}</dd></div>)}</dl>
        </Panel>}
        <Panel title={t("Waiting times")} description="Arrival to the start of consultation">
          <dl className="reading-grid analytics-readings">
            <div className="reading"><dt>Visits with a recorded start</dt><dd>{data.waiting.visits}</dd></div>
            <div className="reading"><dt>Longest recorded wait</dt><dd>{data.waiting.longest_minutes == null ? '—' : data.waiting.longest_minutes}<small> {data.waiting.longest_minutes == null ? '' : 'min'}</small></dd></div>
            <div className="reading"><dt>Median recorded wait</dt><dd>{data.waiting.median_minutes == null ? '—' : data.waiting.median_minutes}<small> {data.waiting.median_minutes == null ? '' : 'min'}</small></dd></div>
          </dl>
        </Panel>
      </div>
    </>}
  </>
}

function Summary({ icon, tone, label, value }: { icon: ReactNode; tone: string; label: string; value: ReactNode }) {
  const t = useText()
  return <div className="metric-card">
    <span className={'metric-icon ' + tone}>{icon}</span><span className="metric-label">{t(label)}</span><strong>{value}</strong>
  </div>
}

type ScoreReport = Record<string, number>
type H1Evaluation = {
  report: {source: string; evaluated_at: string; validation: ScoreReport; baseline: ScoreReport} | null
  simulation: {labelled_holdout: {FCFS: {mean:number}; Priority:{mean:number}}} | null
}

export function EvaluationPage() {
  const t = useText()
  const query = useQuery({queryKey:['evaluation'],queryFn:() => api<H1Evaluation>('/model-evaluation')})
  if (query.isPending) return <Loading />
  if (query.error) return <ErrorNotice error={query.error} />
  const {report,simulation} = query.data!
  const metrics = {primary_score:'Official primary score',normalised_safety_score:'Normalised safety score',emergency_recall:'Emergency recall',emergency_precision:'Emergency precision',n_missed_emergencies:'Missed emergencies',department_accuracy:'Department accuracy',red_flag_micro_f1:'Red-flag micro F1',abstention_rate:'Abstention rate',n_abstain:'Visits sent to nurse review'}
  return <><PageHeader title={t("Model evaluation")} description="Chronological validation on official synthetic visits. Hidden test outcomes are unavailable." />
    {report ? <Panel title="Official baseline comparison" description={report.source + ' · August 27–29 holdout · ' + report.validation.n_scored + ' visits · evaluated ' + formatStamp(report.evaluated_at)}>
      <table className="data-table"><thead><tr><th>Metric</th><th>Official baseline</th><th>H1 assistant</th></tr></thead><tbody>
        {Object.entries(metrics).map(([key,label]) => <tr key={key}><th>{t(label)}</th><td>{Number(report.baseline[key].toFixed(4))}</td><td>{Number(report.validation[key].toFixed(4))}</td></tr>)}
      </tbody></table></Panel> : <Empty title="Holdout evaluation pending" />}
    {simulation && <Panel title="Emergency waiting time simulation" description="Mean minutes to either of two doctors for true emergencies on the labelled holdout">
      <ResponsiveContainer width="100%" height={230}><BarChart data={['FCFS','Priority'].map(name=>({name,minutes:simulation.labelled_holdout[name as 'FCFS'|'Priority'].mean}))}><XAxis dataKey="name"/><YAxis/><Tooltip/><Bar dataKey="minutes" fill="#087a74"/></BarChart></ResponsiveContainer>
    </Panel>}</>
}
