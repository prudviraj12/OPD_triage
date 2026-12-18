import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleCheck, Hand, LoaderCircle, PhoneCall } from 'lucide-react'
import { api } from '../../api'
import type { PatientHelpStatus } from '../../services/intakeApi'

type Mine = { request: PatientHelpStatus | null }

/** Patient portal: one large button. No form, no identity. Shows "staff notified" only after the
 *  server confirms a nurse workspace has received the request. */
export function PatientHelp() {
  const cache = useQueryClient()
  const mine = useQuery({
    queryKey: ['my-help'], queryFn: () => api<Mine>('/check-in/emergency'),
    refetchInterval: query => query.state.data?.request && !query.state.data.request.resolved ? 3000 : false,
  })
  const ask = useMutation({
    mutationFn: async () => {
      await api('/check-in/session', { method: 'POST' })
      return api<{ request: PatientHelpStatus; created: boolean }>('/check-in/emergency', { method: 'POST', data: {} })
    },
    onSuccess: result => cache.setQueryData(['my-help'], { request: result.request }),
  })
  const request = mine.data?.request
  const active = request && !request.resolved
  return <section className="patient-help" aria-live="assertive">
    {!active && <button type="button" className="help-button" disabled={ask.isPending} onClick={() => ask.mutate()}>
      {ask.isPending ? <LoaderCircle className="spin" size={30} /> : <Hand size={30} />}
      <span><strong>{ask.isPending ? 'Sending…' : 'I need help now'}</strong>
        <small>Severe pain, can't breathe, can't fill the form — press here. No details needed.</small></span>
    </button>}
    {ask.error && <div className="help-status failed" role="alert"><PhoneCall size={22} />
      <div><strong>Your request could not be sent.</strong><p>Tell any staff member or call out for help NOW. Do not wait at this screen.</p>
        <button type="button" className="button secondary small" onClick={() => ask.mutate()}>Try again</button></div></div>}
    {active && <div className={'help-status ' + (request.staff_notified ? 'notified' : 'sent')} role="status">
      {request.staff_notified ? <CircleCheck size={24} /> : <LoaderCircle size={24} className="spin" />}
      <div>
        <strong>{request.acknowledged ? 'A nurse is coming to you.' : request.staff_notified ? 'Nurses have received your request.' :
          'Request saved. Waiting for the nurse station to receive it…'}</strong>
        <p>Reference <strong>{request.reference}</strong>. Stay where you are. {!request.staff_notified && 'If nobody comes within a minute, tell any staff member.'}</p>
        {mine.isError && <p>Connection lost. Tell any staff member that you need help.</p>}
      </div>
    </div>}
  </section>
}
