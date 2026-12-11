import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, ChevronRight, ClipboardPlus, FlaskConical, ShieldCheck, Siren } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useForm, useWatch, type FieldPath } from 'react-hook-form'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { ApiError, api, useMeta, visitChanged } from '../api'
import { ErrorNotice, FlagList, Loading, PageHeader, Panel } from '../components/ui'
import { languages, vitalFields, type DemoCase, type DemoScenario, type Flag, type Intake, type PatientHistory, type VisitDetail, type VitalKey } from '../types'

export function numericField(label: string, min: number, max: number, integer = false, required = false) {
  return z.string().refine(value => {
    if (!value.trim()) return !required
    const number = Number(value)
    return Number.isFinite(number) && (!integer || Number.isInteger(number)) && number >= min && number <= max
  }, label + ' must be ' + (integer ? 'a whole number ' : '') + 'between ' + min + ' and ' + max + '.')
}

const vitalKeys = ['systolic', 'diastolic', 'heart_rate', 'respiratory_rate', 'temperature', 'spo2'] as const
const vitalShape = Object.fromEntries(vitalFields.map(field =>
  [field.key, numericField(field.label, field.min, field.max)],
)) as Record<VitalKey, ReturnType<typeof numericField>>

const formSchema = z.object({
  name: z.string().trim().min(1, 'Enter a patient name or demo identifier.').max(100),
  age: numericField('Age', 0, 125, true, true),
  age_months: numericField('Age in months', 0, 23, true),
  pregnant: z.enum(['', 'unknown','Y','N']),
  arrival_mode: z.enum(['','walk-in','brought by family','ambulance-referred']),
  gender: z.enum(['female', 'male', 'nonbinary', 'other', 'unspecified']),
  language: z.enum(['auto', 'en', 'te', 'hi', 'other']),
  complaint: z.string().max(2000),
  duration_hours: numericField('Duration', 0, 87600),
  severity: numericField('Severity', 0, 10, true),
  vitals: z.object(vitalShape), unavailable: z.array(z.enum(vitalKeys)),
  history: z.string().max(2000), conditions: z.string().max(2000),
  medications: z.string().max(2000), allergies: z.string().max(2000),
})

type Form = z.infer<typeof formSchema>
type Preview = { emergency: boolean; flags: Flag[]; rule_version: string }
const asText = (number: number | null | undefined) => number == null ? '' : String(number)
const asNumber = (value: string) => value.trim() === '' ? null : Number(value)

function defaults(name = '', data?: Partial<Intake>): Form {
  return {
    age_months: asText(data?.age_months), pregnant: data?.pregnant ?? '', arrival_mode: data?.arrival_mode ?? '',
    name, age: asText(data?.age), gender: data?.gender ?? 'unspecified', language: data?.language ?? 'auto',
    complaint: data?.complaint ?? '', duration_hours: asText(data?.duration_hours), severity: asText(data?.severity),
    vitals: Object.fromEntries(vitalKeys.map(key => [key, asText(data?.vitals?.[key])])) as Record<VitalKey, string>,
    unavailable: data?.vitals?.unavailable ?? [], history: data?.history ?? '', conditions: data?.conditions ?? '',
    medications: data?.medications ?? '', allergies: data?.allergies ?? '',
  }
}

function payload(values: Form): Intake {
  const vitals = Object.fromEntries(vitalKeys.map(key =>
    [key, values.unavailable.includes(key) ? null : asNumber(values.vitals[key])],
  )) as Record<VitalKey, number | null>
  return {
    age_months: Number(values.age) < 2 ? asNumber(values.age_months) : null, pregnant: values.pregnant || null, arrival_mode: values.arrival_mode || null,
    age: Number(values.age), gender: values.gender, language: values.language, complaint: values.complaint,
    duration_hours: asNumber(values.duration_hours), severity: asNumber(values.severity),
    vitals: { ...vitals, unavailable: values.unavailable },
    history: values.history, conditions: values.conditions, medications: values.medications, allergies: values.allergies,
  }
}

export function IntakePage({ revise = false }: { revise?: boolean }) {
  const { id } = useParams()
  const [params] = useSearchParams()
  const returning = revise ? null : params.get('patient')
  const visit = useQuery({
    queryKey: ['visit', Number(id)], queryFn: () => api<VisitDetail>('/visits/' + id), enabled: revise,
  })
  const patient = useQuery({
    queryKey: ['history', returning], queryFn: () => api<PatientHistory>('/patients/' + encodeURIComponent(returning!)),
    enabled: !!returning,
  })
  if (revise && visit.isPending || !!returning && patient.isPending) return <Loading label="Loading intake details…" />
  if (revise && visit.error) return <ErrorNotice error={visit.error} retry={() => void visit.refetch()} />
  if (returning && patient.error) return <ErrorNotice error={patient.error} retry={() => void patient.refetch()} />
  const prior = patient.data?.visits[0]?.intake
  return <IntakeForm key={visit.data ? 'revision-' + visit.data.id : returning ?? 'new'} visit={revise ? visit.data : undefined}
    returning={returning ?? undefined} initial={visit.data && revise ? defaults(visit.data.name, visit.data.intake) :
      defaults(patient.data?.name, prior && {
        age: prior.age, gender: prior.gender, language: prior.language, history: prior.history,
        conditions: prior.conditions, medications: prior.medications, allergies: prior.allergies,
      })} />
}

function IntakeForm({ initial, visit, returning }: { initial: Form; visit?: VisitDetail; returning?: string }) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const meta = useMeta()
  const requestKey = useRef<string | null>(null)
  const [caseKey, setCaseKey] = useState('')
  const [scenario, setScenario] = useState<DemoScenario | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [previewError, setPreviewError] = useState(false)
  const { register, control, reset, setValue, setError, handleSubmit, formState: { errors } } = useForm<Form>({
    defaultValues: initial, resolver: zodResolver(formSchema),
  })
  const [complaint, language, vitals, unavailable, age, months, pregnancy] = useWatch({
    control, name: ['complaint', 'language', 'vitals', 'unavailable', 'age', 'age_months', 'pregnant'],
  })
  const cases = useQuery({
    queryKey: ['demo-cases'], queryFn: () => api<{ items: DemoCase[] }>('/demo-cases'),
    enabled: !visit && !returning && meta.data?.demo_enabled === true,
  })
  const chosen = cases.data?.items.find(item => item.key === caseKey)
  useEffect(() => {
    const available = Object.fromEntries(vitalFields.flatMap(field => {
      const value = asNumber(vitals[field.key] ?? '')
      return value !== null && value >= field.min && value <= field.max && !unavailable.includes(field.key) ? [[field.key, value]] : []
    }))
    if (!complaint.trim() && !Object.keys(available).length) {
      setPreview(null)
      setPreviewError(false)
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      void api<Preview>('/intake/emergency-check', {
        method: 'POST', signal: controller.signal, data: { age: asNumber(age), age_months: asNumber(months), pregnant: pregnancy || null, complaint: complaint.slice(0, 2000), language, vitals: available },
      }).then(data => {
        setPreview(data); setPreviewError(false)
      }).catch(() => {
        if (!controller.signal.aborted) setPreviewError(true)
      })
    }, 180)
    return () => { clearTimeout(timer); controller.abort() }
  }, [complaint, language, vitals, unavailable, age, months, pregnancy])
  const submit = useMutation({
    mutationFn: (values: Form) => {
      const data = payload(values)
      if (visit) return api<VisitDetail>('/visits/' + visit.id + '/reassess', { method: 'POST', data: { ...data, revision: visit.revision } })
      requestKey.current ??= crypto.randomUUID()
      const newVisit = { ...data, request_key: requestKey.current }
      if (returning) return api<VisitDetail>('/patients/' + encodeURIComponent(returning) + '/visits', { method: 'POST', data: newVisit })
      return api<VisitDetail>('/patients', { method: 'POST', data: { ...newVisit, name: values.name, demo_scenario: scenario } })
    },
    onSuccess: data => {
      visitChanged(cache, data)
      navigate('/visits/' + data.id, { state: { assess: data.assessment === null, registered: true }, replace: !!visit })
    },
    onError: error => {
      if (error instanceof ApiError) {
        for (const issue of error.issues) {
          if (issue.field) setError(issue.field as FieldPath<Form>, { type: 'server', message: issue.message })
        }
      }
    },
  })
  const systolic = asNumber(vitals.systolic ?? '')
  const diastolic = asNumber(vitals.diastolic ?? '')
  const conflict = systolic != null && diastolic != null && systolic <= diastolic
  const back = visit ? '/visits/' + visit.id : returning ? '/history/' + encodeURIComponent(returning) : '/queue'
  const fixedName = !!visit || !!returning
  const noteFields = [
    { key: 'history', title: 'Medical history' }, { key: 'conditions', title: 'Existing conditions' },
    { key: 'medications', title: 'Current medications' }, { key: 'allergies', title: 'Known allergies' },
  ] as const

  return <>
    <Link to={back} className="back-link"><ArrowLeft size={16} />{visit ? 'Back to assessment' : returning ? 'Back to history' : 'Back to queue'}</Link>
    <PageHeader title={visit ? 'Reassess patient' : returning ? 'Register returning patient' : 'New patient'}
      description={visit ? 'Update the intake. Previous measurements and decisions stay in visit history.' :
        'Record the complaint and available measurements for nurse assessment.'} />
    {preview?.emergency && <section className="emergency-banner in-form" role="alert">
      <div className="emergency-icon"><Siren size={23} /></div>
      <div><strong>Emergency assessment required</strong><FlagList flags={preview.flags} /><p>Review immediately. Saving the intake records this emergency alert.</p></div>
    </section>}
    {previewError && <div className="message warning" role="status"><Siren size={18} />Live emergency check unavailable. Review the readings. Saving also runs the server safety check.</div>}
    {submit.error && <ErrorNotice error={submit.error} />}
    <div className="intake-grid">
      <form id="intake-form" className="stack" noValidate onSubmit={handleSubmit(values => submit.mutate(values))}>
        <Panel title="Patient and complaint" description={fixedName ? 'Existing patient record' : 'A patient ID is generated when you save.'}>
          <div className="form-grid">
            <label className="field">Patient name or demo identifier <span className="required"> *</span>
              <input maxLength={100} placeholder="Enter a fictional name" readOnly={fixedName}
                {...register('name')} aria-invalid={!!errors.name} />
              {errors.name && <span className="field-error">{errors.name.message}</span>}
            </label>
            <label className="field">Age <span className="required"> *</span>
              <input type="number" min="0" max="125" step="1" placeholder="Years" {...register('age')} aria-invalid={!!errors.age} />
              {errors.age && <span className="field-error">{errors.age.message}</span>}
            </label>
            {age !== '' && Number(age) < 2 && <label className="field">Completed age in months<input type="number" min="0" max="23" {...register('age_months')} /></label>}
            <label className="field">Pregnancy status<select {...register('pregnant')}><option value="">Not recorded</option><option value="Y">Pregnant</option><option value="N">No</option><option value="unknown">Unknown</option></select></label>
            <label className="field">Arrival mode<select {...register('arrival_mode')}><option value="">Not recorded</option>{['walk-in','brought by family','ambulance-referred'].map(x => <option key={x}>{x}</option>)}</select></label>
            <label className="field">Sex<select {...register('gender')}>
              <option value="unspecified">Unspecified</option><option value="female">Female</option><option value="male">Male</option>
              <option value="nonbinary">Nonbinary</option><option value="other">Other</option>
            </select></label>
            <label className="field">Preferred language<select {...register('language')}>
              {Object.entries(languages).filter(([key]) => key !== 'mixed').map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select></label>
            <label className="field full-field">Chief complaint
              <textarea {...register('complaint')} maxLength={2000} rows={3} aria-invalid={!!errors.complaint}
                placeholder="Enter the patient's own words in the original language" />
              {errors.complaint && <span className="field-error">{errors.complaint.message}</span>}
            </label>
            <label className="field">Symptom duration (hours)
              <input type="number" min="0" step="any" placeholder="e.g. 12" {...register('duration_hours')} aria-invalid={!!errors.duration_hours} />
              {errors.duration_hours && <span className="field-error">{errors.duration_hours.message}</span>}
            </label>
            <label className="field">Reported severity (0–10)
              <input type="number" min="0" max="10" step="1" placeholder="e.g. 4" {...register('severity')} aria-invalid={!!errors.severity} />
              {errors.severity && <span className="field-error">{errors.severity.message}</span>}
            </label>
          </div>
        </Panel>
        <Panel title="Vital signs" description="Enter a measured value or mark the reading unavailable.">
          <div className="form-grid vital-grid">
            {vitalFields.map(field => <div className="vital-input" key={field.key}>
              <label className="field">{field.label}<span className="input-unit">
                <input type="number" inputMode="decimal" placeholder="—" min={field.min} max={field.max} step={field.step}
                  disabled={unavailable.includes(field.key)} {...register(('vitals.' + field.key) as FieldPath<Form>)}
                  aria-invalid={!!errors.vitals?.[field.key]} />
                <span>{field.unit}</span></span>
                {errors.vitals?.[field.key] && <span className="field-error">{errors.vitals[field.key]?.message}</span>}
              </label>
              <label className="check-line">
                <input type="checkbox" checked={unavailable.includes(field.key)} onChange={event => {
                  const next = event.target.checked
                  setValue('unavailable', next ? [...unavailable, field.key] : unavailable.filter(key => key !== field.key))
                  if (next) setValue(('vitals.' + field.key) as FieldPath<Form>, '', { shouldValidate: true })
                }} />Unavailable<span className="sr-only">{field.label}</span>
              </label>
            </div>)}
            {conflict && <div className="message warning full-field" role="status">Systolic and diastolic blood pressure readings conflict. Recheck the measurements.</div>}
          </div>
        </Panel>
        <Panel title="Medical history (optional)">
          <div className="form-grid">
            {noteFields.map(field => <label className="field" key={field.key}>{field.title}
              <textarea rows={2} maxLength={2000} {...register(field.key)} placeholder="Record relevant details" />
              {errors[field.key] && <span className="field-error">{errors[field.key]?.message}</span>}
            </label>)}
          </div>
        </Panel>
        <div className="form-actions">
          <Link to={back} className="button secondary">Cancel</Link>
          <button className="button primary" disabled={submit.isPending}>
            {submit.isPending ? 'Saving intake…' : visit ? 'Save reassessment' : 'Save patient and assess'}<ArrowRight size={18} />
          </button>
        </div>
      </form>
      <aside className="intake-aside stack">
        {cases.isEnabled && <details className="panel demo-cases" open={window.matchMedia('(min-width: 1081px)').matches || undefined}>
          <summary>Fictional demo cases</summary>
          <div className="case-picker">
            {cases.isPending && <Loading label="Loading demo cases…" />}
            {cases.error && <ErrorNotice error={cases.error} retry={() => void cases.refetch()} />}
            {cases.data?.items.map(item => <button key={item.key} type="button" className={'case-choice' + (caseKey === item.key ? ' selected' : '')}
              aria-pressed={caseKey === item.key} onClick={() => { reset(defaults(item.data.name, item.data)); setCaseKey(item.key); setScenario(item.data.demo_scenario) }}>
              <span className={'case-icon ' + (['emergency', 'override'].includes(item.key) ? 'red' : 'teal')}>
                {['emergency', 'override'].includes(item.key) ? <Siren size={16} /> : <FlaskConical size={16} />}
              </span><span>{item.title}</span><ChevronRight size={16} />
            </button>)}
            {chosen && <div className="message info"><ClipboardPlus size={17} />{chosen.description}</div>}
          </div>
        </details>}
        <div className="guide-card"><ShieldCheck size={19} /><div><strong>Independent safety check</strong><p>Emergency flags appear during intake. The nurse reviews model suggestions after saving.</p></div></div>
      </aside>
    </div>
  </>
}
