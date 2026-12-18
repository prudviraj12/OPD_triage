import { useText } from '../../app/language'
import { LanguagePicker } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ShieldAlert } from 'lucide-react'
import { ensurePatientSession, api } from '../../services/api'
import { Brand } from '../../components/layout/Brand'
import { ErrorNotice, Loading } from '../../components/common/ui'
import { statusLabels, notice, type Status } from '../../types'
import { PatientHelp } from '../../features/emergency/PatientHelp'
import { VoiceRecorder } from '../../features/voice/VoiceRecorder'
import type { VoiceLanguage } from '../../services/voiceApi'
import '../../styles/portals.css'

type Receipt = { token: string; status: Status; department: string | null }
type Result = { visit: Receipt | null }
export default function Patient() {
  const t = useText()
  const cache = useQueryClient()
  const key = ['my-check-in']
  const [complaint, setComplaint] = useState('')
  const [language, setLanguage] = useState('en')
  const current = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api<Result>('/check-in', { signal }),
    refetchInterval: (query) => (query.state.data?.visit ? 5000 : false),
    staleTime: 0,
    gcTime: 0,
  })
  const submit = useMutation({
    mutationFn: async (form: FormData) => {
      await ensurePatientSession()
      return api<Result>('/check-in', {
        method: 'POST',
        data: {
          name: form.get('name'), date_of_birth: form.get('date_of_birth') || null,
          age: Number(form.get('age')),
          gender: form.get('gender'), age_months: form.get('months') ? Number(form.get('months')) : null,
          pregnant: form.get('pregnant') || null, arrival_mode: form.get('arrival_mode') || null,
          conditions: form.get('conditions'), medications: form.get('medications'),
          vitals: Object.fromEntries(['systolic','diastolic','temperature','heart_rate','spo2'].map(key => [key, form.get(key) ? Number(form.get(key)) : null])),
          language: form.get('language'),
          complaint: form.get('complaint'),
        },
      })
    },
    onSuccess: (result) => cache.setQueryData(key, result),
  })
  const forget = useMutation({
    mutationFn: () => api('/check-in/forget', { method: 'POST' }),
    onSuccess: async () => {
      await cache.cancelQueries({ queryKey: key })
      cache.setQueryData(key, { visit: null })
      await cache.resetQueries({ queryKey: ['my-help'] })
    },
  })
  const receipt = current.data?.visit
  return (
    <div className="portal">
      <header>
          <LanguagePicker />
        <Link to="/">
          <Brand />
        </Link>
        <Link to="/">{t("Home")}</Link>
      </header>
      <main className="checkin">
        <h1>{receipt ? t('Your visit') : t('Patient check-in')}</h1>
        <PatientHelp />
        <p>{t("If you have urgent symptoms or feel worse, speak to staff immediately.")}</p>
        <div className="patient-warning">
          <ShieldAlert size={18} />
          {t("Research prototype. Use fictional details.")}
        </div>
        {current.isPending ? (
          <Loading />
        ) : current.isError ? (
          <ErrorNotice error={current.error} retry={() => void current.refetch()} />
        ) : receipt ? (
          <section className="receipt">
            <span>{t("Registration token")}</span>
            <h2>{receipt.token}</h2>
            <dl>
              <dt>{t("Visit status")}</dt>
              <dd>{t(statusLabels[receipt.status])}</dd>
              {receipt.department && (
                <>
                  <dt>Nurse-confirmed department</dt>
                  <dd>{receipt.department}</dd>
                </>
              )}
            </dl>
            <p>
              {(receipt.status === 'emergency_assessment_required' || receipt.status === 'manual_review_required')
                ? t('Show your token to a nurse immediately.')
                : receipt.status === 'completed'
                  ? t('This visit is complete.')
                  : t('Show this token at reception. Staff will guide you to your next step.')}
            </p>
            <small>This browser can display your visit for 24 hours.</small>
            <button
              className="button secondary"
              disabled={forget.isPending}
              onClick={() => forget.mutate()}
            >
              {t("Clear visit from this browser")}
            </button>
            {forget.error && <ErrorNotice error={forget.error} />}
          </section>
        ) : (
          <form
            className="patient-form"
            onSubmit={(e) => {
              e.preventDefault()
              submit.mutate(new FormData(e.currentTarget))
            }}
          >
            <label className="field">
              {t("Name")}
              <input name="name" maxLength={100} required autoComplete="off" />
            </label>
            <label className="field">
              {t("Age in years")}
              <input name="age" type="number" min="0" max="125" required />
            </label>
            <label className="field">{t("Date of birth (optional)")}<input name="date_of_birth" type="date" min="1900-01-01" max={new Date().toISOString().slice(0, 10)} /></label>
            <label className="field">{t("Age in months if under two")}<input name="months" type="number" min="0" max="23" /></label>
            <label className="field">{t("Sex")}<select name="gender"><option value="unspecified">{t("Not recorded")}</option><option value="female">{t("Female")}</option><option value="male">{t("Male")}</option><option value="other">{t("Other")}</option></select></label>
            <label className="field">{t("Pregnancy status")}<select name="pregnant"><option value="">{t("Not recorded")}</option><option value="Y">{t("Pregnant")}</option><option value="N">{t("No")}</option><option value="unknown">{t("Unknown")}</option></select></label>
            <label className="field">{t("Arrival mode")}<select name="arrival_mode"><option value="">{t("Select")}</option>{['walk-in','brought by family','ambulance-referred'].map(x => <option key={x}>{x}</option>)}</select></label>
            <details><summary>{t("Available measurements and medical history")}</summary>
              {Object.entries({systolic:'Systolic BP (mmHg)',diastolic:'Diastolic BP (mmHg)',temperature:'Temperature (°C)',heart_rate:'Pulse (beats/min)',spo2:'Oxygen saturation (%)'}).map(([key,label]) => <label key={key} className="field">{t(label)}<input name={key} type="number" step="any" /></label>)}
              <label className="field">{t("Known conditions")}<input name="conditions" maxLength={2000} /></label><label className="field">{t("Current medications")}<input name="medications" maxLength={2000} /></label>
            </details>
            <label className="field">
              {t("Complaint language")}
              <select name="language" value={language} onChange={event => setLanguage(event.target.value)}>
                <option value="en">English</option>
                <option value="te">తెలుగు · Telugu</option>
                <option value="hi">हिन्दी · Hindi</option>
                <option value="other">{t("Other")}</option>
              </select>
            </label>
            <label className="field">
              {t("What brings you in today?")}
              <textarea name="complaint" maxLength={2000} rows={4} value={complaint} onChange={event => setComplaint(event.target.value)} />
            </label>
            <VoiceRecorder mode="patient" label={t("Speak instead of typing")} language={(language === 'other' ? 'auto' : language) as VoiceLanguage}
              onTranscribed={result => { if (!result.no_speech && result.text) setComplaint(text => (text ? text + ' ' : '') + result.text.trim()) }} />
            <small className="hint">Check the text above after speaking and correct it if needed.</small>
            {submit.error && <ErrorNotice error={submit.error} />}
            <button className="button primary" disabled={submit.isPending}>
              {submit.isPending ? 'Checking in…' : t('Check in')}
              <ArrowRight size={17} />
            </button>
          </form>
        )}
        <footer>{t(notice)}</footer>
      </main>
    </div>
  )
}
