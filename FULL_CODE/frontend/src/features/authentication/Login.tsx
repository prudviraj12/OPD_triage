import { useText } from '../../app/language'
import { LanguagePicker } from '../../app/language'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Eye, EyeOff, LockKeyhole, ShieldCheck } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api } from '../../services/api'
import { Brand } from '../../components/layout/Brand'
import { ErrorNotice } from '../../components/common/ui'
import { notice, type Staff } from '../../types'

const loginSchema = z.object({
  username: z.string().trim().min(1, 'Enter your username.').max(64),
  password: z.string().min(1, 'Enter your password.').max(128),
})
type Credentials = z.infer<typeof loginSchema>
// The local demo password is generated at setup (or set as OPD_DEMO_PASSWORD) and handed to the
// dev server by start.bat. No password is stored in the source; without one the demo buttons are hidden.
const demoPassword = import.meta.env.VITE_OPD_DEMO_PASSWORD as string | undefined
const demo = { username: 'demo.nurse', password: demoPassword ?? '' }

export function LoginPage({ error }: { error?: unknown }) {
  const t = useText()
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
          <h1>{management ? 'Hospital operations.' : 'OPD triage'}</h1>

        </div>

      </section>
      <section className="login-form-panel">
        <div className="login-form-content">
          <LanguagePicker />
          <div className="login-lock"><LockKeyhole size={22} /></div>
          <h2>{t("Staff sign in")}</h2>

          {login.error ? <ErrorNotice error={login.error} /> : error != null ? <ErrorNotice error={error} /> : null}
          <form className="stack" onSubmit={handleSubmit(data => login.mutate(data))} noValidate>
            <label className="field">{t("Username")}
              <input autoComplete="username" placeholder={t("Enter username")} {...register('username')} aria-invalid={!!errors.username} />
              {errors.username && <span className="field-error">{t(errors.username.message ?? '')}</span>}
            </label>
            <label className="field">{t("Password")}
              <span className="input-trailing">
                <input type={visible ? 'text' : 'password'} autoComplete="current-password" placeholder={t("Enter password")}
                  {...register('password')} aria-invalid={!!errors.password} />
                <button type="button" className="icon-button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(value => !value)}>
                  {visible ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </span>
              {errors.password && <span className="field-error">{t(errors.password.message ?? '')}</span>}
            </label>
            <button className="button primary login-submit" disabled={login.isPending}>{login.isPending ? 'Signing in…' : t('Sign in')}<ArrowRight size={17} /></button>
          </form>
          {demoPassword && <div className="demo-login">
            <div className="demo-login-title"><ShieldCheck size={18} /><strong>{t("Demonstration account")}</strong></div>
            <button className="button secondary small" type="button" disabled={login.isPending} onClick={() => { reset(account); login.mutate(account) }}>{management ? t('Sign in as demo manager') : t('Sign in as demo nurse')}</button>
          </div>}
        </div>
      </section>
    </div>
    <p className="login-notice">{t(notice)}</p>
  </main>
}
