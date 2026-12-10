import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowRight, ShieldAlert } from 'lucide-react'
import { api } from '../api'
import { Brand } from '../components/Brand'
import { ErrorNotice, Loading } from '../components/ui'
import { statusLabels, notice, type Status } from '../types'
import './portals.css'

type Receipt = { token: string; status: Status; department: string | null }
type Result = { visit: Receipt | null }
export default function Patient() {
  const cache = useQueryClient()
  const key = ['my-check-in']
  const current = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api<Result>('/check-in', { signal }),
    refetchInterval: (query) => (query.state.data?.visit ? 5000 : false),
    staleTime: 0,
    gcTime: 0,
  })
  const submit = useMutation({
    mutationFn: async (form: FormData) => {
      await api('/check-in/session', { method: 'POST' })
      return api<Result>('/check-in', {
        method: 'POST',
        data: {
          name: form.get('name'),
          age: Number(form.get('age')),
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
    },
  })
  const receipt = current.data?.visit
  return (
    <div className="portal">
      <header>
        <Link to="/">
          <Brand />
        </Link>
        <Link to="/">Home</Link>
      </header>
      <main className="checkin">
        <h1>{receipt ? 'Your visit' : 'Patient check-in'}</h1>
        <p>If you have urgent symptoms or feel worse, speak to staff immediately.</p>
        <div className="patient-warning">
          <ShieldAlert size={18} />
          Research prototype. Use fictional details.
        </div>
        {current.isPending ? (
          <Loading />
        ) : current.isError ? (
          <ErrorNotice error={current.error} retry={() => void current.refetch()} />
        ) : receipt ? (
          <section className="receipt">
            <span>Registration token</span>
            <h2>{receipt.token}</h2>
            <dl>
              <dt>Visit status</dt>
              <dd>{statusLabels[receipt.status]}</dd>
              {receipt.department && (
                <>
                  <dt>Nurse-confirmed department</dt>
                  <dd>{receipt.department}</dd>
                </>
              )}
            </dl>
            <p>
              {receipt.status === 'emergency_assessment_required'
                ? 'Show your token to a nurse immediately.'
                : receipt.status === 'completed'
                  ? 'This visit is complete.'
                  : 'Show this token at reception. Staff will guide you to your next step.'}
            </p>
            <small>This browser can display your visit for 24 hours.</small>
            <button
              className="button secondary"
              disabled={forget.isPending}
              onClick={() => forget.mutate()}
            >
              Clear visit from this browser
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
              Name
              <input name="name" maxLength={100} required autoComplete="off" />
            </label>
            <label className="field">
              Age in years
              <input name="age" type="number" min="0" max="125" required />
            </label>
            <label className="field">
              Complaint language
              <select name="language">
                <option value="en">English</option>
                <option value="te">తెలుగు · Telugu</option>
                <option value="hi">हिन्दी · Hindi</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label className="field">
              What brings you in today?
              <textarea name="complaint" maxLength={2000} rows={4} required />
            </label>
            {submit.error && <ErrorNotice error={submit.error} />}
            <button className="button primary" disabled={submit.isPending}>
              {submit.isPending ? 'Checking in…' : 'Check in'}
              <ArrowRight size={17} />
            </button>
          </form>
        )}
        <footer>{notice}</footer>
      </main>
    </div>
  )
}
