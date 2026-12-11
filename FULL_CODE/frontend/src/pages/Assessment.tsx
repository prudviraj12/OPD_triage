import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Activity, ArrowLeft, Check, CircleCheck, ClipboardCheck, ClipboardEdit, History, Languages,
  RotateCcw, ShieldAlert, Siren, Stethoscope,
} from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api, useMeta, visitChanged } from '../api'
import { ErrorNotice, FlagList, formatStamp, LevelPill, Loading, Modal, PageHeader, Panel, StatusPill } from '../components/ui'
import {
  languages, sources, vitalFields, type Alert, type Assessment, type Meta, type Status, type VisitDetail,
} from '../types'

type Review = { action: 'approve' | 'override' | 'manual'; priority?: number; department?: string; reason?: string }
const measurementNames: Record<string,string> = {bp_systolic:'Systolic BP',bp_diastolic:'Diastolic BP',temp_c:'Temperature',pulse_bpm:'Pulse',spo2_pct:'Oxygen saturation'}
type AssessmentRequest = { confirmed_symptoms?: string[]; retry?: boolean }

export function AssessmentPage({ nurse }: { nurse: boolean }) {
  const id = Number(useParams().id)
  const location = useLocation()
  const cache = useQueryClient()
  const meta = useMeta()
  const [dialog, setDialog] = useState<'decision' | 'complete' | null>(null)
  const attempted = useRef('')
  const query = useQuery({
    queryKey: ['visit', id], queryFn: () => api<VisitDetail>('/visits/' + id), refetchInterval: 4000,
  })
  const data = query.data
  const path = '/visits/' + id
  const save = (updated: VisitDetail) => { visitChanged(cache, updated); setDialog(null) }
  const run = useMutation({
    mutationFn: (fields: AssessmentRequest) => api<VisitDetail>(path + '/assess', {
      method: 'POST', data: { revision: data?.revision, ...fields },
    }),
    onSuccess: save,
  })
  const decision = useMutation({
    mutationFn: (fields: Review) => api<VisitDetail>(path + '/decision', {
      method: 'POST', data: { revision: data?.revision, assessment_id: data?.assessment?.id, ...fields },
    }),
    onSuccess: save,
  })
  const acknowledge = useMutation({
    mutationFn: (alertId: number) => api<Alert>('/alerts/' + alertId + '/acknowledge', { method: 'POST' }),
    onSuccess: () => { void query.refetch(); visitChanged(cache) },
  })
  const status = useMutation({
    mutationFn: (value: Status) => api<VisitDetail>(path + '/status', { method: 'PATCH', data: { status: value } }),
    onSuccess: save,
  })
  useEffect(() => {
    if (!data || !nurse || data.assessment || data.priority !== null || location.state?.assess !== true) return
    const key = id + '/' + data.revision
    if (attempted.current !== key) {
      attempted.current = key
      run.mutate({})
    }
  }, [data, id, location.state, nurse, run.mutate])

  if (query.isPending) return <Loading label="Loading the patient assessment…" />
  if (!data) return <ErrorNotice error={query.error} retry={() => void query.refetch()} />
  const decisionSaved = data.priority != null
  const latestDecision = data.decisions.find(item => item.revision === data.revision)
  const editable = nurse && data.status !== 'completed'
  const assessment = data.assessment
  const openAlerts = data.alerts.filter(alert => !alert.acknowledged_at)
  const noticeStatus = query.error || run.error || decision.error || status.error || acknowledge.error
  return <>
    <Link className="back-link" to="/queue"><ArrowLeft size={16} />Patient queue</Link>
    <PageHeader title={data.name} description={<>
      <span>{data.patient_code}</span><span className="date-dot" /><span>{data.intake.age} years</span><StatusPill status={data.status} />
    </>} actions={<>
      <Link to={'/history/' + data.patient_code} className="button secondary"><History size={17} />History</Link>
      {editable && <Link to={path + '/update'} className="button secondary"><RotateCcw size={17} />Reassess</Link>}
    </>} />
    {noticeStatus && <ErrorNotice error={noticeStatus} />}
    {data.status === 'emergency_assessment_required' && <section className="emergency-banner in-form" role="alert">
      <span className="emergency-icon"><Siren size={24} /></span>
      <div><strong>Emergency assessment required</strong><p>The assessment escalated this visit for immediate nurse assessment.</p>
        {assessment && <FlagList flags={assessment.flags} />}</div>
      <LevelPill level={assessment?.priority ?? null} emergency />
    </section>}
    <div className="assessment-grid">
      <div className="stack">
        <Panel title="Patient complaint" description={<span>{formatStamp(data.arrival)} · Intake revision {data.revision}</span>}>
          <div className="panel-body">
            <blockquote className="complaint-text" dir="auto">{data.intake.complaint}</blockquote>
            <div className="line-label tag-line">
              <span className="pill neutral"><Languages size={14} />{languages[assessment?.language ?? data.intake.language] ?? 'Language unspecified'}</span>
              <span className="pill neutral">Duration {data.intake.duration_hours == null ? 'missing' : data.intake.duration_hours + ' hr'}</span>
              <span className="pill neutral">Severity {data.intake.severity == null ? 'missing' : data.intake.severity + '/10'}</span>
            </div>
          </div>
        </Panel>
        <Panel title="Vital signs" action={<Activity size={20} className="muted" />}>
          <dl className="reading-grid">
            {vitalFields.map(field => <div className="reading" key={field.key}>
              <dt>{field.label}</dt>
              <dd>{data.intake.vitals[field.key] == null ?
                <span className="reading-missing">{data.intake.vitals.unavailable.includes(field.key) ? 'Unavailable' : 'Missing'}</span> :
                <>{data.intake.vitals[field.key]} <small>{field.unit}</small></>}
              </dd>
            </div>)}
          </dl>
        </Panel>
        <Panel title="Extracted symptoms" description={assessment?.nlp_mode === 'fallback_after_nlp_failure' ? 'Language processing is limited. Review each symptom.' : undefined}>
          {assessment ? <Symptoms key={assessment.id} assessment={assessment} catalogue={meta.data?.symptoms}
            editable={editable && !decisionSaved && assessment.status !== 'emergency'} pending={run.isPending}
            confirm={symptoms => run.mutate({ confirmed_symptoms: symptoms })} /> :
            <div className="panel-body muted">Extracted symptoms appear after the assessment runs.</div>}
        </Panel>
        <Panel title="Medical history">
          <dl className="history-grid">
            {([
              ['History', data.intake.history], ['Existing conditions', data.intake.conditions],
              ['Current medications', data.intake.medications], ['Known allergies', data.intake.allergies],
              ['Age in months', data.intake.age_months?.toString()], ['Pregnancy', data.intake.pregnant], ['Arrival mode',data.intake.arrival_mode],
              ['Sex', data.intake.gender[0].toUpperCase() + data.intake.gender.slice(1)],
            ]).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value || 'Not recorded'}</dd></div>)}
          </dl>
        </Panel>
      </div>
      <div className="stack">
        {openAlerts.length > 0 && <Panel title="Active emergency alerts" description="Acknowledge each alert after reviewing the flagged findings.">
          <div className="stack panel-body">
            {openAlerts.map(alert => <div key={alert.id} className="assessment-alert">
              <p>{formatStamp(alert.created_at)}</p><FlagList flags={alert.flags} />
              {editable && <button type="button" className="button danger-button small" disabled={acknowledge.isPending} onClick={() => acknowledge.mutate(alert.id)}>
                <Check size={17} />Acknowledge alert
              </button>}
            </div>)}
          </div>
        </Panel>}
        <Panel title="Triage recommendation" description={assessment && sources[assessment.source]}>
          {run.isPending && !assessment && <Loading label="Assessing the complaint…" />}
          {!assessment && !run.isPending && <div className="panel-body stack">
            <p className="muted">Emergency checks have run. Continue with symptom extraction and model assessment.</p>
            {editable && !decisionSaved && <button type="button" className="button primary" onClick={() => run.mutate({})}><ClipboardCheck size={17} />Run assessment</button>}
          </div>}
          {assessment && <div className="panel-body recommendation">
            {assessment.priority != null ? <div className={'recommendation-level ' + (assessment.status === 'emergency' ? 'emergency-rec' : '')}>
              <LevelPill level={assessment.priority} emergency={assessment.status === 'emergency'} />
              <strong>{meta.data?.levels[assessment.priority] ?? 'Level ' + assessment.priority}</strong>
              <div><Stethoscope size={17} />{assessment.department}</div>
            </div> : <div className="review-callout"><ShieldAlert size={21} /><strong>Manual clinical assessment required.</strong></div>}
            {!!assessment.red_flags?.length && <p><strong>Official red flags</strong><br/>{assessment.red_flags.join(', ')}</p>}
            {assessment.audit && <details className="inline-details"><summary>Measurement checks</summary>
              <dl className="detail-list">{Object.entries(assessment.audit).map(([key,item]) =>
                <div key={key}><dt>{measurementNames[key]}</dt><dd>{item.raw ?? 'Unavailable'} · {item.status}{item.status === 'converted' ? ' → ' + item.value + ' °C' : ''}</dd></div>)}</dl>
            </details>}
            {assessment.reasons.length > 0 && <ul className="reason-list">{assessment.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
            {assessment.missing.length > 0 && <details className="inline-details" open={assessment.status === 'abstained' || undefined}>
              <summary>Missing data ({assessment.missing.length})</summary>
              <ul>{assessment.missing.map(field => <li key={field.field}>{field.label} · {field.state}</li>)}</ul>
            </details>}
            {assessment.scores && <details className="inline-details">
              <summary>Model scores</summary>
              <dl className="model-scores"><div><dt>Triage</dt><dd>{assessment.scores.triage.toFixed(3)}</dd></div>
                <div><dt>Department</dt><dd>{assessment.scores.department.toFixed(3)}</dd></div></dl>
              <p>Raw classifier scores. Clinical probabilities have not been calibrated.</p>
            </details>}
            {assessment.features.length > 0 && <details className="inline-details">
              <summary>Inputs used in this assessment</summary>
              <ul>{assessment.features.map(feature => <li key={feature}>{feature}</li>)}</ul>
            </details>}
            {editable && !decisionSaved && assessment.status === 'abstained' &&
              <button className="text-button" type="button" disabled={run.isPending}
                onClick={() => run.mutate({ retry: true, confirmed_symptoms: assessment.confirmed_symptoms ?? undefined })}>
                <RotateCcw size={15} />{run.isPending ? 'Rechecking…' : 'Retry assessment'}
              </button>}
          </div>}
        </Panel>
        <Panel title="Nurse decision" description={decisionSaved ? 'Current confirmed priority and department' : 'Review the intake before confirming queue placement.'}>
          <div className="panel-body stack">
            {latestDecision && <div className="saved-decision">
              <div className="line-label"><CircleCheck size={18} /><LevelPill level={latestDecision.priority} /><strong>{latestDecision.department}</strong></div>
              <p>{latestDecision.nurse} · {formatStamp(latestDecision.created_at)}</p>
              {latestDecision.reason && <p>{latestDecision.reason}</p>}
            </div>}
            {editable && <div className="inline-actions">
              {!decisionSaved && assessment?.priority != null &&
                <button type="button" className="button primary" onClick={() => decision.mutate({ action: 'approve' })}
                  disabled={decision.isPending || run.isPending}><Check size={17} />Approve recommendation</button>}
              <button type="button" className="button secondary" onClick={() => setDialog('decision')}
                disabled={decision.isPending || run.isPending}><ClipboardEdit size={17} />
                {assessment?.priority != null || decisionSaved ? 'Override or correct' : 'Enter manual decision'}
              </button>
            </div>}
            {data.status === 'awaiting_consultation' && editable && <button type="button" className="button primary"
              disabled={status.isPending} onClick={() => status.mutate('under_consultation')}><Stethoscope size={17} />Start consultation</button>}
            {data.status === 'under_consultation' && editable && <div className="inline-actions">
              <button type="button" className="button primary" onClick={() => setDialog('complete')}><CircleCheck size={17} />Mark completed</button>
              <button type="button" className="button secondary" disabled={status.isPending}
                onClick={() => status.mutate('awaiting_consultation')}>Return to waiting</button>
            </div>}
          </div>
        </Panel>
      </div>
    </div>
    {dialog === 'decision' && <DecisionDialog data={data} meta={meta.data} openAlerts={openAlerts.length > 0}
      pending={decision.isPending} error={decision.error} onClose={() => { if (!decision.isPending) setDialog(null) }}
      submit={fields => decision.mutate(fields)} />}
    {dialog === 'complete' && <Modal title="Complete this visit?" onClose={() => { if (!status.isPending) setDialog(null) }}>
      <p>The visit will be marked completed and kept in patient history.</p>
      {status.error && <ErrorNotice error={status.error} />}
      <div className="modal-actions"><button className="button secondary" type="button" disabled={status.isPending} onClick={() => setDialog(null)}>Cancel</button>
        <button className="button primary" type="button" disabled={status.isPending} onClick={() => status.mutate('completed')}>Complete visit</button></div>
    </Modal>}
  </>
}

function Symptoms({ assessment, catalogue, editable, pending, confirm }: {
  assessment: Assessment; catalogue?: Record<string, string>; editable: boolean; pending: boolean; confirm: (items: string[]) => void
}) {
  const [selected, setSelected] = useState(assessment.confirmed_symptoms ?? assessment.symptoms.filter(item => item.state === 'present').map(item => item.key))
  const toggle = (key: string) => setSelected(current => current.includes(key) ? current.filter(item => item !== key) : [...current, key])
  const recognised = new Set(assessment.symptoms.map(item => item.key))
  const extras = Object.entries(catalogue ?? {}).filter(([key]) => !recognised.has(key))
  return <div className="panel-body stack">
    {!assessment.symptoms.length && <p className="muted">No symptoms were matched in the original complaint.</p>}
    <div className="symptom-list">
      {assessment.symptoms.map(item => <label key={item.key} className="symptom-option">
        {editable && <input type="checkbox" checked={selected.includes(item.key)} onChange={() => toggle(item.key)} />}
        <span>{item.label}</span><span className={'pill ' + (item.state === 'present' ? 'teal' : item.state === 'uncertain' ? 'purple' : 'neutral')}>
          {item.state === 'present' ? 'Detected' : item.state === 'uncertain' ? 'Uncertain' : 'Negated'}
        </span>
      </label>)}
    </div>
    {assessment.confirmed_symptoms !== null && <p className="muted">Confirmed by nurse: {assessment.confirmed_symptoms.map(key => catalogue?.[key] ?? key).join(', ') || 'none'}</p>}
    {editable && <>
      <details className="inline-details"><summary>Additional symptoms</summary>
        <div className="extra-symptoms">
          {extras.map(([key, label]) => <label className="check-line" key={key}><input type="checkbox" checked={selected.includes(key)} onChange={() => toggle(key)} />{label}</label>)}
        </div>
      </details>
      <div><button type="button" className="button secondary small" disabled={pending} onClick={() => confirm(selected)}>
        <Check size={16} />{pending ? 'Saving confirmation…' : 'Confirm selected symptoms'}
      </button></div>
    </>}
  </div>
}

function DecisionDialog({ data, meta, openAlerts, pending, error, onClose, submit }: {
  data: VisitDetail; meta?: Meta; openAlerts: boolean; pending: boolean; error: unknown; onClose: () => void; submit: (fields: Review) => void
}) {
  const [priority, setPriority] = useState(data.priority ?? data.assessment?.priority ?? 0)
  const [department, setDepartment] = useState(data.department ?? data.assessment?.department ?? '')
  const [reason, setReason] = useState('')
  const valid = priority > 0 && !!department && !!reason.trim() && (!openAlerts || priority === data.assessment?.priority && department === data.assessment?.department)
  const action = data.priority != null || data.assessment?.priority != null ? 'override' : 'manual'
  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (valid && !pending) submit({ action, priority, department, reason: reason.trim() })
  }
  return <Modal title={action === 'override' ? 'Override or correct recommendation' : 'Record manual clinical assessment'} onClose={onClose}>
    <form className="stack" onSubmit={onSubmit}>
      {openAlerts && <div className="message warning">Acknowledge open alerts before changing the emergency priority or department.</div>}
      {error != null && <ErrorNotice error={error} />}
      <label className="field">Confirmed priority<select required value={priority} onChange={event => setPriority(Number(event.target.value))}>
        <option value={0}>Select a level</option>{[1, 2, 3, 4, 5].map(level => <option key={level} value={level}>Level {level} · {meta?.levels[level]}</option>)}
      </select></label>
      <label className="field">Confirmed department<select required value={department} onChange={event => setDepartment(event.target.value)}>
        <option value="">Select a department</option>{meta?.departments.map(name => <option key={name}>{name}</option>)}
      </select></label>
      <label className="field">Reason for this decision<textarea required maxLength={1000} rows={3} value={reason}
        placeholder="Record your clinical assessment or rationale" onChange={event => setReason(event.target.value)} /></label>
      <div className="modal-actions">
        <button className="button secondary" type="button" onClick={onClose} disabled={pending}>Cancel</button>
        <button className="button primary" type="submit" disabled={!valid || pending}>{pending ? 'Saving…' : 'Save nurse decision'}</button>
      </div>
    </form>
  </Modal>
}
