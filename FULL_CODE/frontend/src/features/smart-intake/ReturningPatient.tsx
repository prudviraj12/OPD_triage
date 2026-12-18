import { useText } from '../../app/language'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Search, ShieldCheck, UserCheck } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { api, queryString } from '../../services/api'
import { ErrorNotice, formatDay, formatStamp } from '../../components/common/ui'
import { patientSummary, verifyPatient, type PatientSummary, type VerifyResult } from '../../services/intakeApi'
import type { PatientListItem } from '../../types'

const methods = { id_card: 'Identity document checked', verbal: 'Verbal confirmation by patient',
  family: 'Confirmed by accompanying family member', staff_known: 'Known to staff' }

/** Find → verify identity → show history (clearly historical) → use for this visit. */
export function ReturningPatient({ code: preset, onVerified }: {
  code?: string; onVerified: (code: string, verification: VerifyResult, summary: PatientSummary) => void
}) {
  const t = useText()
  const [search, setSearch] = useState('')
  const [code, setCode] = useState(preset ?? '')
  const deferred = useDeferredValue(search.trim())
  const results = useQuery({
    queryKey: ['patients', 'returning', deferred], enabled: !preset && deferred.length >= 2,
    queryFn: () => api<{ items: PatientListItem[] }>('/patients' + queryString({ q: deferred, limit: 8 })),
  })
  return <div className="returning-patient">
    {!code ? <>
      <label className="field">{t("Patient ID or name")}<span className="input-leading"><Search size={18} />
        <input value={search} onChange={event => setSearch(event.target.value)} placeholder="e.g. OPD-1A2B3C or a name" maxLength={100} /></span>
      </label>
      {results.error && <ErrorNotice error={results.error} />}
      {results.data && (results.data.items.length ? <ul className="result-list">
        {results.data.items.map(person => <li key={person.code}><button type="button" className="case-choice" onClick={() => setCode(person.code)}>
          <UserCheck size={17} /><span><strong>{person.code}</strong> · {person.visit_count} visits
            {person.last_visit && <> · last {formatDay(person.last_visit)}</>}</span></button></li>)}
      </ul> : <p className="hint">No matching patient. Register as a new patient.</p>)}
      <p className="hint">Names are hidden until identity is verified. Select by patient ID.</p>
    </> : <Verify code={code} onBack={preset ? undefined : () => setCode('')} onVerified={onVerified} />}
  </div>
}

function Verify({ code, onBack, onVerified }: { code: string; onBack?: () => void; onVerified: (c: string, v: VerifyResult, s: PatientSummary) => void }) {
  const t = useText()
  const [birth, setBirth] = useState('')
  const [name, setName] = useState('')
  const [method, setMethod] = useState('id_card')
  const verify = useMutation({
    mutationFn: async () => {
      const verification = await verifyPatient(code, { date_of_birth: birth || undefined, name, method })
      return { verification, summary: await patientSummary(code, verification.verification) }
    },
  })
  const data = verify.data
  if (data) return <Summary code={code} summary={data.summary} verification={data.verification}
    onUse={() => onVerified(code, data.verification, data.summary)} />
  return <form className="stack-tight" onSubmit={event => { event.preventDefault(); verify.mutate() }}>
    <p><ShieldCheck size={16} className="inline-icon" /> Verify identity for <strong>{code}</strong> before viewing or using history.</p>
    <div className="form-grid">
      <label className="field">{t("Date of birth")}<input type="date" value={birth} max={new Date().toISOString().slice(0, 10)} onChange={event => setBirth(event.target.value)} /></label>
      <label className="field">Full name (if no date of birth on record)<input value={name} maxLength={100} onChange={event => setName(event.target.value)} /></label>
      <label className="field">{t("How was identity confirmed?")}<select value={method} onChange={event => setMethod(event.target.value)}>
        {Object.entries(methods).map(([key, label]) => <option key={key} value={key}>{t(label)}</option>)}</select></label>
    </div>
    {verify.error && <ErrorNotice error={verify.error} />}
    <div className="inline-actions">
      <button className="button primary" disabled={verify.isPending || (!birth && !name.trim())}><ShieldCheck size={17} />{verify.isPending ? 'Verifying…' : t('Verify identity')}</button>
      {onBack && <button type="button" className="button secondary" onClick={onBack}>{t("Choose another patient")}</button>}
    </div>
  </form>
}

function Summary({ code, summary, verification, onUse }: { code: string; summary: PatientSummary; verification: VerifyResult; onUse: () => void }) {
  const t = useText()
  const sections = [['conditions', 'Previous conditions'], ['allergies', 'Previously recorded allergies'],
    ['medications', 'Previous medications'], ['history', 'Medical history']] as const
  return <div className="patient-summary">
    <p className={'message ' + (verification.basis === 'name_only' ? 'warning' : 'info')}>
      <ShieldCheck size={17} />Identity verified ({verification.basis === 'name_only' ? 'name only — no date of birth on record; add it after checking' : 'date of birth'}).
    </p>
    <dl className="detail-list">
      <div><dt>{t("Name")}</dt><dd>{summary.demographics.name} · {code}</dd></div>
      {summary.demographics.date_of_birth && <div><dt>{t("Date of birth")}</dt><dd>{summary.demographics.date_of_birth} (age {summary.demographics.age})</dd></div>}
    </dl>
    <h4>Historical information — confirm each item is still correct</h4>
    {sections.map(([key, title]) => summary.history[key].length > 0 && <div key={key}><strong>{title}</strong>
      <ul>{summary.history[key].map(item => <li key={item.value}>{item.value} <span className="muted">· recorded {formatDay(item.recorded_at)}</span></li>)}</ul></div>)}
    <details><summary>Previous visits ({summary.visits.length})</summary>
      <ul>{summary.visits.map(visit => <li key={visit.id}>{formatStamp(visit.arrival)} · {visit.department ?? 'No department'}</li>)}</ul></details>
    <p className="hint">Not reused: previous {summary.excluded.join(', ')}. Record them fresh for this visit.</p>
    <button type="button" className="button primary" onClick={onUse}><UserCheck size={17} />{t("Use this record")}</button>
  </div>
}
