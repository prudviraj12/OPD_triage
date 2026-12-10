import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, ClipboardPlus, Eye, EyeOff, LockKeyhole, ShieldCheck, Siren, UsersRound } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api } from '../api'
import { Brand } from '../components/Brand'
import { ErrorNotice } from '../components/ui'
import { notice, type Staff } from '../types'

const loginSchema = z.object({
  username: z.string().trim().min(1, 'Enter your username.').max(64),
  password: z.string().min(1, 'Enter your password.').max(128),
})
type Credentials = z.infer<typeof loginSchema>
const demo = { username: 'demo.nurse', password: 'TriageDemo!26' }

export function LoginPage({ error }: { error?: unknown }) {
  const management = useLocation().state?.from?.startsWith('/management')
  const account = management ? { ...demo, username: 'demo.management' } : demo
  const cache = useQueryClient()
  const [visible, setVisible] = useState(false)
  const { register, handleSubmit, reset, formState: { errors } } = useForm<Credentials>({
    resolver: zodResolver(loginSchema),
  })
  const login = useMutation({
    mutationFn: (data: Credentials) => api<Staff>('/auth/login', { method: 'POST', data }),
    onSuccess: staff => { cache.setQueryData(['staff'], staff) },
  })
  return <main className="login-page">
    <div className="login-layout">
      <section className="login-brand-panel">
        <a href="/" aria-label="OPD Triage overview"><Brand /></a>
        <div className="login-brand-copy">
          <h1>{management ? 'Hospital operations.' : 'The clinical workspace.'}</h1>
          <p>{management ? "Review visit volumes, waiting times and department activity." : "Record intake, review emergency alerts and manage the patient queue."}</p>
          {!management && <ul>
            <li><ClipboardPlus size={19} />Patient intake and vital signs</li>
            <li><Siren size={19} />Independent emergency alerts</li>
            <li><UsersRound size={19} />Nurse-reviewed patient priorities</li>
          </ul>}
        </div>
        <div className="login-event">Zenith 2K26 <span>·</span> Team M1887 <span>·</span> Healthcare-01</div>
      </section>
      <section className="login-form-panel">
        <div className="login-form-content">
          <div className="login-lock"><LockKeyhole size={22} /></div>
          <h2>Staff sign in</h2>
          <p className="login-caption">Sign in to {management ? 'hospital operations' : 'the nurse workspace'}.</p>
          {login.error ? <ErrorNotice error={login.error} /> : error != null ? <ErrorNotice error={error} /> : null}
          <form className="stack" onSubmit={handleSubmit(data => login.mutate(data))} noValidate>
            <label className="field">Username
              <input autoComplete="username" placeholder="Enter username" {...register('username')} aria-invalid={!!errors.username} />
              {errors.username && <span className="field-error">{errors.username.message}</span>}
            </label>
            <label className="field">Password
              <span className="input-trailing">
                <input type={visible ? 'text' : 'password'} autoComplete="current-password" placeholder="Enter password"
                  {...register('password')} aria-invalid={!!errors.password} />
                <button type="button" className="icon-button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(value => !value)}>
                  {visible ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </span>
              {errors.password && <span className="field-error">{errors.password.message}</span>}
            </label>
            <button className="button primary login-submit" disabled={login.isPending}>{login.isPending ? 'Signing in…' : 'Sign in'}<ArrowRight size={17} /></button>
          </form>
          <div className="demo-login">
            <div className="demo-login-title"><ShieldCheck size={18} /><strong>Demonstration account</strong></div>
            <button className="button secondary small" type="button" disabled={login.isPending} onClick={() => { reset(account); login.mutate(account) }}>Sign in as demo {management ? 'manager' : 'nurse'}</button>
          </div>
        </div>
      </section>
    </div>
    <p className="login-notice">{notice}</p>
  </main>
}
