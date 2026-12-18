import { useText } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleCheck, Hand, LoaderCircle, PhoneCall } from 'lucide-react'
import { ensurePatientSession, api } from '../../services/api'
import type { PatientHelpStatus } from '../../services/intakeApi'

type Mine = { request: PatientHelpStatus | null }
const helpKey = ['my-help']

function verified(status: PatientHelpStatus) {
  if (!/^EMR-[A-Z0-9]{6}$/.test(status?.reference) ||
      typeof status.resolved !== 'boolean' || typeof status.acknowledged !== 'boolean' ||
      typeof status.staff_notified !== 'boolean' ||
      (status.acknowledged && !status.staff_notified) ||
      status.staff_notified !== Boolean(status.staff_notified_at)) {
    throw new Error('Cannot verify emergency request')
  }
  return status
}

/** Patient portal: one large button. No form, no identity. Shows "staff notified" only after the
 *  server confirms a nurse workspace has received the request. */
export function PatientHelp() {
  const t = useText()
  const cache = useQueryClient()
  const mine = useQuery({
    queryKey: helpKey, gcTime: 0, staleTime: 0,
    queryFn: async ({ signal }) => {
      const result = await api<Mine>('/check-in/emergency', { signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]) })
      const previous = cache.getQueryData<Mine>(helpKey)?.request
      if (previous && !previous.resolved && !result.request) throw new Error('Session lost')
      return { request: result.request === null ? null : verified(result.request) }
    },
    refetchInterval: query => query.state.data?.request && !query.state.data.request.resolved ? 3000 : false,
  })
  const ask = useMutation({
    networkMode: 'always',
    mutationFn: async () => {
      await ensurePatientSession()
      const result = await api<Mine>('/check-in/emergency', {
        method: 'POST', data: {}, signal: AbortSignal.timeout(10000),
      })
      if (!result.request) throw new Error('Missing emergency reference')
      return verified(result.request)
    },
    onSuccess: async request => {
      await cache.cancelQueries({ queryKey: helpKey })
      cache.setQueryData(helpKey, { request })
    },
    // The server may have committed before a connection failed. Recover the
    // same session's request without automatically submitting another one.
    onError: () => { void mine.refetch() },
  })
  const request = mine.data?.request
  const active = request && !request.resolved
  return <section className="patient-help" aria-live="assertive">
    {!active && !ask.error && <button type="button" className="help-button" disabled={ask.isPending} onClick={() => ask.mutate()}>
      {ask.isPending ? <LoaderCircle className="spin" size={30} /> : <Hand size={30} />}
      <span><strong>{ask.isPending ? t('Sending…') : t('I need help now')}</strong>
        <small>{t("Severe pain, can't breathe, can't fill the form — press here. No details needed.")}</small></span>
    </button>}
    {ask.error && !active && <div className="help-status failed" role="alert"><PhoneCall size={22} />
      <div><strong>{t("We could not confirm your request.")}</strong><p>{t("Tell any staff member or call out for help NOW. Do not wait at this screen.")}</p>
        <button type="button" className="button secondary small" disabled={ask.isPending} onClick={() => ask.mutate()}>{t("Try again")}</button></div></div>}
    {active && <div className={'help-status ' + (request.staff_notified ? 'notified' : 'sent')} role="status">
      {request.staff_notified ? <CircleCheck size={24} /> : <LoaderCircle size={24} className="spin" />}
      <div>
        <strong>{request.acknowledged ? t('A nurse acknowledged your request.') : request.staff_notified ? t('Nurses have received your request.') :
          t('Request saved. Waiting for the nurse station to receive it…')}</strong>
        <p>Reference <strong>{request.reference}</strong>. Stay where you are.</p>
        {!request.acknowledged && <p>{t('If nobody comes within a minute, tell any staff member.')}</p>}
        {mine.isError && <p>{t("Connection lost. Tell any staff member that you need help.")}</p>}
      </div>
    </div>}
  </section>
}
