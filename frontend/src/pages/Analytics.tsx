import { useQuery } from '@tanstack/react-query'
import { Activity, ChartNoAxesCombined, Clock3, Database, FlaskConical, Gauge, ShieldAlert, Siren, UsersRound } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Empty, ErrorNotice, formatDay, formatStamp, Loading, PageHeader, Panel, percentage } from '../components/ui'
import levels from '../../../backend/app/services/triage_labels.json'
import { statusLabels, type Status, languages, nlpLabels, type AnalyticsData, type ClassMetrics, type Evaluation } from '../types'

const palette = ['#dc4a54', '#e87d37', '#ca9719', '#30966d', '#4e78d6']

export function AnalyticsPage({management = false}: {management?: boolean} = {}) {
  const [days, setDays] = useState(7)

  const query = useQuery({
    queryKey: ['analytics', days], queryFn: () => api<AnalyticsData>('/analytics?days=' + days), refetchInterval: 10000,
  })
  const data = query.data
  return <>
    <PageHeader title={management ? "Hospital operations" : "Analytics"} description="Service activity calculated from stored fictional visits."
      actions={<label className="inline-select">Period <select value={days} onChange={event => setDays(Number(event.target.value))}>
        <option value={7}>Last 7 days</option><option value={14}>Last 14 days</option><option value={30}>Last 30 days</option>
      </select></label>} />
    {query.isPending && <Loading label="Calculating visit activity…" />}
    {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
    {data && <>
      <div className="summary-grid">
        <Summary icon={<UsersRound size={19} />} tone="blue" label="Registered visits" value={data.total} />
        <Summary icon={<Clock3 size={19} />} tone="teal" label="Median wait to consultation" value={data.waiting.median_minutes == null ? '—' : data.waiting.median_minutes + ' min'} />
        <Summary icon={<Siren size={19} />} tone="red" label="Emergency alerts created" value={data.emergency_alerts} />
        <Summary icon={<ShieldAlert size={19} />} tone="purple" label="Visits sent to manual review" value={data.manual_reviews} />
      </div>
      <div className="chart-grid">
        <Panel title="Patient volume" description="Visits registered each day, India Standard Time">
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
        <Panel title="Triage distribution" description="Nurse-confirmed priorities">
          <div className="chart-body" aria-label="Bar chart of confirmed triage levels">
            <ResponsiveContainer width="100%" height={244}>
              <BarChart data={Object.entries(data.triage).map(([level, count]) => ({ label: 'Level ' + level, count, level }))} margin={{ left: 0, right: 16, top: 9, bottom: 4 }}>
                <CartesianGrid vertical={false} stroke="#e8edf2" /><XAxis dataKey="label" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} width={34} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip />
                <Bar dataKey="count" name="Confirmed visits" maxBarSize={34} radius={[5, 5, 0, 0]} isAnimationActive={false}>
                  {palette.map(color => <Cell key={color} fill={color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="chart-legend">{Object.entries(data.triage).map(([level, count]) => <span key={level}>
            <span className={'level-dot level-' + level} />{levels[level as keyof typeof levels] ?? 'Level ' + level}: <strong>{count}</strong>
          </span>)}</div>
        </Panel>
        <Panel title="Department distribution" description="Visits with a confirmed department">
          {Object.keys(data.departments).length ? <div className="department-list">
            {Object.entries(data.departments).sort((a, b) => b[1] - a[1]).map(([name, total]) =>
              <div key={name}><span>{name}</span><strong>{total}</strong></div>,
            )}
          </div> : <Empty title="No confirmed departments in this period" />}
        </Panel>
        {management && <Panel title="Current queue" description="Patients waiting now, across all arrival dates">
          <dl className="detail-list">{Object.entries(data.queue_now).map(([status, count]) =>
            <div key={status}><dt>{statusLabels[status as Status]}</dt><dd>{count}</dd></div>)}</dl>
        </Panel>}
        <Panel title="Waiting times" description="Arrival to the start of consultation">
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
  return <div className="metric-card">
    <span className={'metric-icon ' + tone}>{icon}</span><span className="metric-label">{label}</span><strong>{value}</strong>
  </div>
}

export function EvaluationPage() {
  const query = useQuery({ queryKey: ['evaluation'], queryFn: () => api<Evaluation>('/model-evaluation') })
  const data = query.data
  const report = data?.report
  const metrics = report?.metrics
  return <>
    <PageHeader title="Model evaluation" description="Held-out classification results, emergency recall and abstention." />
    {query.isPending && <Loading label="Loading measured evaluation results…" />}
    {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
    {data && <>
      {!data.official_evaluated && <div className="message info evaluation-notice"><FlaskConical size={19} />
        <div><strong>Not yet evaluated on official dataset.</strong>{report && <p>Measurements below use development-only synthetic records.</p>}</div>
      </div>}
      <div className="chart-grid">
        <Panel title="Dataset and training" description="Source, holdout and current model availability">
          <dl className="detail-list">
            <div><dt><Database size={16} />Dataset</dt><dd>{report ? report.dataset.source === 'official' ? 'Organiser dataset' : 'Development-only synthetic' : 'No report available'}</dd></div>
            <div><dt>Dataset size</dt><dd>{report?.dataset.size.toLocaleString('en-IN') ?? '—'}</dd></div>
            <div><dt>Train / validation / test</dt><dd>{report ? [report.dataset.split.train, report.dataset.split.validation, report.dataset.split.test].join(' / ') : '—'}</dd></div>
            <div><dt>Model status</dt><dd>{data.model_status === 'trained' ? 'Training artifacts available' : 'Models unavailable'}</dd></div>
            <div><dt>Evaluation NLP</dt><dd>{metrics ? nlpLabels[metrics.nlp_mode] : '—'}</dd></div>
            <div><dt>Configured live NLP</dt><dd>{nlpLabels[data.configured_nlp] ?? '—'}</dd></div>
            <div><dt>Report created</dt><dd>{report ? formatStamp(report.created_at) : '—'}</dd></div>
          </dl>
        </Panel>
        <Panel title="Hackathon targets" description="Zenith 2K26 · Healthcare-01">
          <dl className="detail-list">
            <div><dt>Emergency recall</dt><dd>≥ {percentage(data.targets.emergency_recall)}</dd></div>
            <div><dt>Triage accuracy</dt><dd>≥ {percentage(data.targets.triage_accuracy)}</dd></div>
            <div><dt>Department accuracy</dt><dd>≥ {percentage(data.targets.department_accuracy)}</dd></div>
            <div><dt>Response time</dt><dd>&lt; {data.targets.response_ms / 1000} seconds</dd></div>
          </dl>
        </Panel>
      </div>
      {metrics ? <>
        <div className="summary-grid page-panel">
          <Summary icon={<ChartNoAxesCombined size={18} />} label="Triage accuracy" tone="teal" value={percentage(metrics.triage.accuracy)} />
          <Summary icon={<Activity size={18} />} label="Department accuracy" tone="blue" value={percentage(metrics.department.accuracy)} />
          <Summary icon={<Siren size={18} />} label="System emergency recall" tone="red" value={percentage(metrics.emergency.system_recall)} />
          <Summary icon={<Gauge size={18} />} label="Assessment p95 latency" tone="purple" value={metrics.system_latency.p95_ms.toFixed(1) + ' ms'} />
        </div>
        <div className="chart-grid">
          <Panel title="Safety and abstention" description={metrics.emergency.reference_level_1_count + ' reference Level 1 records in the test partition'}>
            <dl className="detail-list">
              <div><dt>Model emergency recall</dt><dd>{percentage(metrics.emergency.model_recall)}</dd></div>
              <div><dt>Independent rules emergency recall</dt><dd>{percentage(metrics.emergency.rules_recall)}</dd></div>
              <div><dt>Classifier under-triage rate</dt><dd>{percentage(metrics.under_triage_rate)}</dd></div>
              <div><dt>Classifier over-triage rate</dt><dd>{percentage(metrics.over_triage_rate)}</dd></div>
              <div><dt>System abstention rate</dt><dd>{percentage(metrics.abstention_rate)}</dd></div>
              <div><dt>Demonstration rule version</dt><dd>{metrics.rules_version}</dd></div>
            </dl>
          </Panel>
          <Panel title="Classifier metrics" description="Macro-averaged classification scores">
            <div className="table-scroll"><table className="data-table compact">
              <thead><tr><th>Metric</th><th>Triage</th><th>Department</th></tr></thead>
              <tbody>{([
                ['Precision', 'precision_macro'], ['Recall', 'recall_macro'], ['F1 score', 'f1_macro'],
              ] as const).map(([label, key]) => <tr key={key}><td>{label}</td><td>{percentage(metrics.triage[key])}</td><td>{percentage(metrics.department[key])}</td></tr>)}</tbody>
            </table></div>
            <div className="panel-body stack evaluation-detail">
              <span>Most-frequent triage baseline: <strong>{percentage(metrics.baseline_triage_accuracy)}</strong></span>
              <span>Model p50 / p95: <strong>{metrics.model_latency.p50_ms.toFixed(1)} / {metrics.model_latency.p95_ms.toFixed(1)} ms</strong></span>
              <span>System p50 / p95: <strong>{metrics.system_latency.p50_ms.toFixed(1)} / {metrics.system_latency.p95_ms.toFixed(1)} ms</strong></span>
              <small className="muted">{metrics.latency_scope}</small>
            </div>
          </Panel>
          <Confusion title="Triage confusion matrix" metrics={metrics.triage} />
          <Confusion title="Department confusion matrix" metrics={metrics.department} />
        </div>
        <Panel title="Results by complaint language" description="Performance by detected complaint language on the holdout" className="page-panel">
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Language</th><th>Records</th><th>Triage accuracy</th><th>Department accuracy</th><th>System recall</th><th>Abstention</th></tr></thead>
            <tbody>{Object.entries(metrics.languages).map(([language, result]) => <tr key={language}>
              <td>{languages[language] ?? language}</td><td>{result.records}</td><td>{percentage(result.model_triage_accuracy)}</td>
              <td>{percentage(result.model_department_accuracy)}</td><td>{percentage(result.system_emergency_recall)}</td><td>{percentage(result.abstention_rate)}</td>
            </tr>)}</tbody>
          </table></div>
        </Panel>
      </> : <Panel title="Measured results" className="page-panel"><Empty title="No local evaluation report yet" description="Train the local models to generate a measured holdout report." /></Panel>}
    </>}
  </>
}

function Confusion({ title, metrics }: { title: string; metrics: ClassMetrics }) {
  const label = (value: string | number) => typeof value === 'number' ? 'L' + value : value
  return <Panel title={title} description="Reference labels in rows, predictions in columns">
    <div className="table-scroll" tabIndex={0} aria-label={title}>
      <table className="data-table matrix">
        <thead><tr><th scope="col">Reference</th>{metrics.labels.map(value => <th key={value} scope="col">{label(value)}</th>)}</tr></thead>
        <tbody>{metrics.labels.map((value, row) => <tr key={value}><th scope="row">{label(value)}</th>{metrics.labels.map((column, index) =>
          <td key={column} className={row === index ? 'matrix-diagonal' : ''}>{metrics.confusion_matrix[row][index]}</td>,
        )}</tr>)}</tbody>
      </table>
    </div>
  </Panel>
}
