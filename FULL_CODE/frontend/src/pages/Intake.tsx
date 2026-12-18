import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, ChevronRight, ClipboardPlus, FlaskConical, ShieldCheck, Siren, UserCheck } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useForm, useWatch, type FieldPath } from 'react-hook-form'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { ApiError, api, useMeta, visitChanged } from '../api'
import { ErrorNotice, FlagList, Loading, PageHeader, Panel } from '../components/ui'
import { DeviceMeasurements } from '../features/devices/DeviceMeasurements'
import { SmartIntake, type Mode } from '../features/smart-intake/SmartIntake'
import { SmartQuestions } from '../features/smart-intake/SmartQuestions'
import { useSmartIntake } from '../hooks/useSmartIntake'
import { extract, registerEmergency, type PatientSummary, type Provenance, type VerifyResult } from '../services/intakeApi'
import type { FormContext, VoiceLanguage } from '../services/voiceApi'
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
const genders = ['female', 'male', 'nonbinary', 'other', 'unspecified'] as const
const pregnancy = ['', 'unknown', 'Y', 'N'] as const
const arrivals = ['', 'walk-in', 'brought by family', 'ambulance-referred'] as const
const today = () => new Date().toISOString().slice(0, 10)

const baseSchema = z.object({
  name: z.string().trim().min(1, 'Enter a patient name or demo identifier.').max(100),
  date_of_birth: z.string().refine(value => !value || (/^\d{4}-\d{2}-\d{2}$/.test(value) && value <= today() && value >= '1900-01-01'),
    'Enter a valid date of birth that is not in the future.'),
  age: numericField('Age', 0, 125, true, true),
  age_months: numericField('Age in months', 0, 23, true),
  pregnant: z.enum(pregnancy),
  arrival_mode: z.enum(arrivals),
  gender: z.enum(genders),
  language: z.enum(['auto', 'en', 'te', 'hi', 'other']),
  complaint: z.string().max(2000),
  duration_hours: numericField('Duration', 0, 87600),
  severity: numericField('Severity', 0, 10, true),
  vitals: z.object(vitalShape), unavailable: z.array(z.enum(vitalKeys)),
  history: z.string().max(2000), conditions: z.string().max(2000),
  medications: z.string().max(2000), allergies: z.string().max(2000),
})
// Emergency intake: the patient may be unidentified, so a name is optional.
const emergencySchema = baseSchema.extend({ name: z.string().trim().max(100) })

type Form = z.infer<typeof baseSchema>
type Preview = { emergency: boolean; flags: Flag[]; rule_version: string }
type Linked = { code: string; name: string; verification: string; basis: VerifyResult['basis'] }
const asText = (number: number | null | undefined) => number == null ? '' : String(number)
const asNumber = (value: string) => value.trim() === '' ? null : Number(value)
const textFields = ['age', 'age_months', 'gender', 'pregnant', 'arrival_mode', 'complaint', 'duration_hours', 'severity',
  'history', 'conditions', 'medications', 'allergies'] as const
const identityFields = ['name', 'date_of_birth'] as const
const listFields = new Set(['conditions', 'medications', 'allergies', 'history'])

function defaults(name = '', data?: Partial<Intake>): Form {
  return {
    age_months: asText(data?.age_months), pregnant: data?.pregnant ?? '', arrival_mode: data?.arrival_mode ?? '',
    name, date_of_birth: '', age: asText(data?.age), gender: data?.gender ?? 'unspecified', language: data?.language ?? 'auto',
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

/** Flat snapshot of what the form holds, keyed like the extraction fields ("vitals.spo2"). Defaults are omitted. */
export function flatten(values: Form): Record<string, string> {
  const flat: Record<string, string> = {}
  for (const key of identityFields) {
    const value = String(values[key] ?? '').trim()
    if (value) flat[key] = value
  }
  for (const key of textFields) {
    const value = String(values[key] ?? '').trim()
    if (value && !(key === 'gender' && value === 'unspecified')) flat[key] = value
  }
  for (const key of vitalKeys) {
    const value = (values.vitals[key] ?? '').trim()
    if (value && !values.unavailable.includes(key)) flat['vitals.' + key] = value
  }
  return flat
}

const items = (value: string) => value.split(/[;,\n]+/).map(item => item.trim()).filter(Boolean)
const norm = (value: string) => value.replace(/\s+/g, ' ').trim().toLowerCase()

/** Keeps anything typed into a list field after the suggestion was computed. */
export function mergeList(current: string, proposed: string) {
  const have = new Set(items(proposed).map(norm))
  const extra = items(current).filter(item => !have.has(norm(item)))
  return [proposed, ...extra].filter(Boolean).join('; ')
}

export function IntakePage({ revise = false }: { revise?: boolean }) {
  const { id } = useParams()
  const [params] = useSearchParams()
  const returning = revise ? null : params.get('patient')
  const emergency = revise ? null : params.get('emergency')
  const visit = useQuery({
    queryKey: ['visit', Number(id)], queryFn: () => api<VisitDetail>('/visits/' + id), enabled: revise,
  })
  // Only the name is used. Earlier clinical details are offered after identity verification.
  const patient = useQuery({
    queryKey: ['history', returning], queryFn: () => api<PatientHistory>('/patients/' + encodeURIComponent(returning!)),
    enabled: !!returning,
  })
  if (revise && visit.isPending || !!returning && patient.isPending) return <Loading label="Loading intake details…" />
  if (revise && visit.error) return <ErrorNotice error={visit.error} retry={() => void visit.refetch()} />
  if (returning && patient.error) return <ErrorNotice error={patient.error} retry={() => void patient.refetch()} />
  return <IntakeForm key={visit.data ? 'revision-' + visit.data.id : emergency ? 'emergency-' + emergency : returning ?? 'new'}
    visit={revise ? visit.data : undefined} returning={returning ?? undefined} emergency={emergency ?? undefined}
    initial={visit.data && revise ? defaults(visit.data.name, visit.data.intake) : defaults(patient.data?.name)} />
}

function IntakeForm({ initial, visit, returning, emergency }: { initial: Form; visit?: VisitDetail; returning?: string; emergency?: string }) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const meta = useMeta()
  const smart = useSmartIntake()
  const requestKey = useRef<string | null>(null)
  const applied = useRef<Record<string, string>>({})
  const [caseKey, setCaseKey] = useState('')
  const [scenario, setScenario] = useState<DemoScenario | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [previewError, setPreviewError] = useState(false)
  const [voiceConsent, setVoiceConsent] = useState(false)
  const [linked, setLinked] = useState<Linked | null>(null)
  const [historyError, setHistoryError] = useState<unknown>(null)
  const { register, control, reset, setValue, setError, getValues, setFocus, handleSubmit, formState: { errors, dirtyFields } } = useForm<Form>({
    defaultValues: initial, resolver: zodResolver(emergency ? emergencySchema : baseSchema),
  })
  const watched = useWatch({ control })
  const [complaint, language, vitals, unavailable, age, months, pregnant] = useWatch({
    control, name: ['complaint', 'language', 'vitals', 'unavailable', 'age', 'age_months', 'pregnant'],
  })
  const cases = useQuery({
    queryKey: ['demo-cases'], queryFn: () => api<{ items: DemoCase[] }>('/demo-cases'),
    enabled: !visit && !returning && !emergency && meta.data?.demo_enabled === true,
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
        method: 'POST', signal: controller.signal, data: { age: asNumber(age), age_months: asNumber(months), pregnant: pregnant || null, complaint: complaint.slice(0, 2000), language, vitals: available },
      }).then(data => {
        setPreview(data); setPreviewError(false)
      }).catch(() => {
        if (!controller.signal.aborted) setPreviewError(true)
      })
    }, 180)
    return () => { clearTimeout(timer); controller.abort() }
  }, [complaint, language, vitals, unavailable, age, months, pregnant])

  /** Fields the nurse typed or verified: AI suggestions for them are shown as conflicts, never applied silently. */
  const verifiedFields = useCallback(() => {
    const touched = Object.keys(smart.provenance)
    for (const key of [...identityFields, ...textFields]) if (dirtyFields[key]) touched.push(key)
    for (const key of vitalKeys) if (dirtyFields.vitals?.[key]) touched.push('vitals.' + key)
    return [...new Set(touched)]
  }, [dirtyFields, smart.provenance])
  const context = useCallback((): FormContext => ({ current: flatten(getValues()), verified: verifiedFields() }), [getValues, verifiedFields])

  const setField = (field: string, value: string) => {
    const options = { shouldDirty: true, shouldValidate: true }
    if (field.startsWith('vitals.')) {
      const key = field.slice(7) as VitalKey
      if (!vitalKeys.includes(key)) return false
      setValue('unavailable', getValues('unavailable').filter(item => item !== key), options)
      setValue(('vitals.' + key) as FieldPath<Form>, value, options)
    } else if (field === 'name' || field === 'date_of_birth') {
      // Identity fields only for a new registration; an existing record's identity is never changed here.
      if (visit || returning || linked) return false
      if (field === 'date_of_birth' && !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
      setValue(field, value, options)
    } else if (field === 'gender') {
      if (!(genders as readonly string[]).includes(value)) return false
      setValue('gender', value as Form['gender'], options)
    } else if (field === 'pregnant') {
      if (!(pregnancy as readonly string[]).includes(value)) return false
      setValue('pregnant', value as Form['pregnant'], options)
    } else if (field === 'arrival_mode') {
      if (!(arrivals as readonly string[]).includes(value)) return false
      setValue('arrival_mode', value as Form['arrival_mode'], options)
    } else if ((textFields as readonly string[]).includes(field)) {
      const next = listFields.has(field) ? mergeList(String(getValues(field as FieldPath<Form>) ?? ''), value) : value
      setValue(field as FieldPath<Form>, next, options)
    } else return false
    applied.current[field] = field.startsWith('vitals.') || field === 'name' || field === 'date_of_birth' || field === 'gender' || field === 'pregnant' || field === 'arrival_mode' ? value
      : String(getValues(field as FieldPath<Form>) ?? '')
    return true
  }
  const applyVerified = (values: Record<string, string>) => { for (const [field, value] of Object.entries(values)) setField(field, value) }

  const applyHistory = async (code: string, verification: VerifyResult, summary: PatientSummary) => {
    setHistoryError(null)
    setLinked({ code, name: summary.demographics.name, verification: verification.verification, basis: verification.basis })
    if (!visit && !returning) setValue('name', summary.demographics.name, { shouldDirty: true })
    const structured: { field: string; value: string; source: 'history'; note?: string }[] = []
    for (const key of ['conditions', 'medications', 'allergies', 'history'] as const) {
      for (const item of summary.history[key]) structured.push({ field: key, value: item.value, source: 'history', note: 'Recorded ' + item.recorded_at.slice(0, 10) })
    }
    if (summary.demographics.gender) structured.push({ field: 'gender', value: summary.demographics.gender, source: 'history' })
    if (summary.demographics.age != null) structured.push({ field: 'age', value: String(summary.demographics.age), source: 'history', note: 'Calculated from date of birth' })
    if (!structured.length) return
    try {
      smart.load('history', await extract({ structured, ...context() }))
    } catch (error) { setHistoryError(error) }
  }

  const provenance = (values: Form): Provenance[] => {
    const flat = flatten(values)
    const list: Provenance[] = Object.values(smart.provenance).filter(item => item.field in flat).map(item =>
      item.status === 'accepted' && applied.current[item.field] !== undefined && norm(applied.current[item.field]) !== norm(flat[item.field])
        ? { ...item, status: 'edited', confidence: null } : item)
    const known = new Set(list.map(item => item.field))
    for (const field of verifiedFields()) {
      if (!known.has(field) && field in flat) list.push({ field, source: 'manual', status: 'entered', confidence: null })
    }
    return list.slice(0, 60)
  }

  const submit = useMutation({
    mutationFn: (values: Form) => {
      const data = { ...payload(values), provenance: provenance(values) }
      if (visit) return api<VisitDetail>('/visits/' + visit.id + '/reassess', { method: 'POST', data: { ...data, revision: visit.revision } })
      requestKey.current ??= crypto.randomUUID()
      const newVisit = { ...data, request_key: requestKey.current }
      if (emergency) return registerEmergency(emergency, {
        ...newVisit, name: linked ? '' : values.name,
        ...(linked ? { patient_code: linked.code, verification: linked.verification } : {}),
      })
      const code = returning ?? linked?.code
      if (code) return api<VisitDetail>('/patients/' + encodeURIComponent(code) + '/visits', { method: 'POST', data: newVisit })
      return api<VisitDetail>('/patients', { method: 'POST', data: {
        ...newVisit, name: values.name, date_of_birth: values.date_of_birth || null, demo_scenario: scenario,
      } })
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
  const fixedName = !!visit || !!returning || !!linked
  const newPatient = !visit && !returning && !linked
  const initialMode: Mode = returning ? 'returning' : 'manual'
  const voiceLanguage: VoiceLanguage = language === 'other' ? 'auto' : language
  const noteFields = [
    { key: 'history', title: 'Medical history' }, { key: 'conditions', title: 'Existing conditions' },
    { key: 'medications', title: 'Current medications' }, { key: 'allergies', title: 'Known allergies' },
  ] as const
  const questionValues = { ...flatten(getValues()), vitals: Object.fromEntries(vitalKeys.flatMap(key =>
    (watched.vitals?.[key] ?? '').trim() ? [[key, watched.vitals?.[key]]] : [])), unavailable: watched.unavailable ?? [] }

  return <>
    <Link to={back} className="back-link"><ArrowLeft size={16} />{visit ? 'Back to assessment' : returning ? 'Back to history' : 'Back to queue'}</Link>
    <PageHeader title={visit ? 'Reassess patient' : emergency ? 'Emergency intake ' + emergency : returning ? 'Register returning patient' : 'New patient'}
      description={visit ? 'Update the intake. Previous measurements and decisions stay in visit history.' : emergency ?
        'Assess the patient first. Record what is known; identity and history can be completed later.' :
        'Record the complaint and available measurements for nurse assessment.'} />
    {emergency && <div className="message danger" role="status"><Siren size={18} />
      Emergency request {emergency}. The patient may stay unidentified — the record can be reconciled with an existing patient later.
      Estimate the age if it is unknown.</div>}
    {preview?.emergency && <section className="emergency-banner in-form" role="alert">
      <div className="emergency-icon"><Siren size={23} /></div>
      <div><strong>Emergency assessment required</strong><FlagList flags={preview.flags} /><p>Review immediately. Saving the intake records this emergency alert.</p></div>
    </section>}
    {previewError && <div className="message warning" role="status"><Siren size={18} />Live emergency check unavailable. Review the readings. Saving also runs the server safety check.</div>}
    {submit.error && <ErrorNotice error={submit.error} />}
    {!visit && <SmartIntake smart={smart} context={context} onApply={applyVerified} onManual={() => setFocus('complaint')}
      language={voiceLanguage} voiceConsent={voiceConsent} setVoiceConsent={setVoiceConsent}
      returningCode={returning} onReturning={(code, verification, summary) => void applyHistory(code, verification, summary)}
      initialMode={initialMode} allowReturning={!linked || !!returning} />}
    {historyError != null && <ErrorNotice error={historyError} />}
    {linked && <div className="message info" role="status"><UserCheck size={18} />
      Identity verified for {linked.code} ({linked.basis === 'date_of_birth' ? 'date of birth matched' : 'name matched — no date of birth on record'}).
      {emergency ? ' This emergency visit will be linked to that patient.' : ' The visit will be added to that record.'}
      {!visit && !returning && <button type="button" className="button secondary small" onClick={() => setLinked(null)}>Unlink</button>}</div>}
    <div className="intake-grid">
      <form id="intake-form" className="stack" noValidate onSubmit={handleSubmit(values => submit.mutate(values))}>
        <Panel title="Patient and complaint" description={fixedName ? 'Existing patient record' : emergency ? 'Leave the name empty if the patient is not identified.' : 'A patient ID is generated when you save.'}>
          <div className="form-grid">
            <label className="field">Patient name or demo identifier {!emergency && <span className="required"> *</span>}
              <input maxLength={100} placeholder={emergency ? 'Unknown — leave empty' : 'Enter a fictional name'} readOnly={fixedName}
                {...register('name')} aria-invalid={!!errors.name} />
              {errors.name && <span className="field-error">{errors.name.message}</span>}
            </label>
            {newPatient && <label className="field">Date of birth (optional)
              <input type="date" max={today()} min="1900-01-01" {...register('date_of_birth')} aria-invalid={!!errors.date_of_birth} />
              <span className="hint">Used to verify identity on return visits.</span>
              {errors.date_of_birth && <span className="field-error">{errors.date_of_birth.message}</span>}
            </label>}
            <label className="field">Age <span className="required"> *</span>
              <input type="number" min="0" max="125" step="1" placeholder="Years" {...register('age')} aria-invalid={!!errors.age} />
              {errors.age && <span className="field-error">{errors.age.message}</span>}
            </label>
            {age !== '' && Number(age) < 2 && <label className="field">Completed age in months<input type="number" min="0" max="23" {...register('age_months')} /></label>}
            <label className="field">Pregnancy status<select {...register('pregnant')}><option value="">Not recorded</option><option value="Y">Pregnant</option><option value="N">No</option><option value="unknown">Unknown</option></select></label>
            <label className="field">Arrival mode<select {...register('arrival_mode')}><option value="">Not recorded</option>{arrivals.filter(Boolean).map(x => <option key={x}>{x}</option>)}</select></label>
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
        <div id="vitals-panel">
        <Panel title="Vital signs" description="Measure now. Values from documents or earlier visits are never used as current readings.">
          <div className="form-grid vital-grid">
            {vitalFields.map(field => <div className="vital-input" key={field.key}>
              <label className="field">{field.label}<span className="input-unit">
                <input type="number" inputMode="decimal" placeholder="—" min={field.min} max={field.max} step={field.step}
                  disabled={unavailable.includes(field.key)} {...register(('vitals.' + field.key) as FieldPath<Form>)}
                  aria-invalid={!!errors.vitals?.[field.key]} />
                <span>{field.unit}</span></span>
                {smart.provenance['vitals.' + field.key]?.source === 'device' && <span className="hint">From device (nurse confirmed)</span>}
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
          <DeviceMeasurements demo={meta.data?.demo_enabled === true} onUse={reading => {
            if (setField('vitals.' + reading.kind, String(reading.value))) smart.record('vitals.' + reading.kind, 'device', 'accepted', null)
          }} />
        </Panel>
        </div>
        <Panel title="Medical history (optional)">
          <div className="form-grid">
            {noteFields.map(field => <label className="field" key={field.key}>{field.title}
              <textarea rows={2} maxLength={2000} {...register(field.key)} placeholder="Record relevant details" />
              {smart.provenance[field.key] && <span className="hint">Includes verified {smart.provenance[field.key].source === 'history' ? 'earlier-visit' : smart.provenance[field.key].source} details</span>}
              {errors[field.key] && <span className="field-error">{errors[field.key]?.message}</span>}
            </label>)}
          </div>
        </Panel>
        <div className="form-actions">
          <Link to={back} className="button secondary">Cancel</Link>
          <button className="button primary" disabled={submit.isPending}>
            {submit.isPending ? 'Saving intake…' : visit ? 'Save reassessment' : emergency ? 'Save emergency intake and assess' : 'Save patient and assess'}<ArrowRight size={18} />
          </button>
        </div>
      </form>
      <aside className="intake-aside stack">
        <SmartQuestions values={questionValues} language={voiceLanguage === 'auto' ? 'en' : voiceLanguage} voiceConsent={voiceConsent}
          onAnswer={(field, value) => { if (setField(field, value)) smart.record(field, 'question', 'entered', null) }}
          onUnavailableVitals={() => {
            const values = getValues()
            setValue('unavailable', vitalKeys.filter(key => values.unavailable.includes(key) || !(values.vitals[key] ?? '').trim()), { shouldDirty: true })
          }}
          onFocusVitals={() => { document.getElementById('vitals-panel')?.scrollIntoView({ block: 'start' }); setFocus('vitals.systolic' as FieldPath<Form>) }} />
        {cases.isEnabled && <details className="panel demo-cases" open={window.matchMedia('(min-width: 1081px)').matches || undefined}>
          <summary>Fictional demo cases</summary>
          <div className="case-picker">
            {cases.isPending && <Loading label="Loading demo cases…" />}
            {cases.error && <ErrorNotice error={cases.error} retry={() => void cases.refetch()} />}
            {cases.data?.items.map(item => <button key={item.key} type="button" className={'case-choice' + (caseKey === item.key ? ' selected' : '')}
              aria-pressed={caseKey === item.key} onClick={() => {
                reset(defaults(item.data.name, item.data)); setCaseKey(item.key); setScenario(item.data.demo_scenario)
                smart.clear(); applied.current = {}; setLinked(null)
              }}>
              <span className={'case-icon ' + (['emergency', 'override'].includes(item.key) ? 'red' : 'teal')}>
                {['emergency', 'override'].includes(item.key) ? <Siren size={16} /> : <FlaskConical size={16} />}
              </span><span>{item.title}</span><ChevronRight size={16} />
            </button>)}
            {chosen && <div className="message info"><ClipboardPlus size={17} />{chosen.description}</div>}
          </div>
        </details>}
        <div className="guide-card"><ShieldCheck size={19} /><div><strong>Independent safety check</strong><p>Emergency flags appear during intake. AI suggestions are applied only after nurse verification. The nurse reviews model suggestions after saving.</p></div></div>
      </aside>
    </div>
  </>
}
