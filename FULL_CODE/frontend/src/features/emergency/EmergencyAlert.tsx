import { useEffect } from 'react'
import { api } from '../../services/api'
import { useText } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, ClipboardPlus, Siren } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ErrorNotice, waitingLabel } from '../../components/common/ui'
import { acknowledgeEmergency, emergencyFeed, resolveEmergency, type EmergencyRequest } from '../../services/intakeApi'

/** Global board of open emergency requests in the staff workspace. Polls every 3 s. One banner per
 *  request until acknowledged — repeated patient presses increase a counter, not new alerts. */
export function EmergencyAlert({ nurse }: { nurse: boolean }) {
  const t = useText()
  const cache = useQueryClient()
  const feed = useQuery({ queryKey: ['emergency-requests'], queryFn: () => emergencyFeed(), refetchInterval: 3000 })
  const refresh = () => void cache.invalidateQueries({ queryKey: ['emergency-requests'] })
  const acknowledge = useMutation({ mutationFn: acknowledgeEmergency, onSuccess: refresh })
  const resolve = useMutation({
    mutationFn: ({ reference, resolution }: { reference: string; resolution: 'linked_visit' | 'duplicate' | 'no_assistance_needed' }) =>
      resolveEmergency(reference, resolution), onSuccess: refresh,
  })
  // Effects run after the board renders. A dropped GET or an observer
  // viewing the feed cannot report delivery. Retry on the next poll.
  useEffect(() => {
    if (!nurse || feed.isError) return
    for (const item of feed.data?.items ?? []) {
      if (!item.first_seen_at && !item.resolved_at) {
        void api('/emergency/requests/' + item.reference + '/received', {
          method: 'POST', signal: AbortSignal.timeout(8000),
        }).catch(() => { /* Leave delivery pending until a successful receipt. */ })
      }
    }
  }, [nurse, feed.data, feed.dataUpdatedAt, feed.isError])
  if (feed.isError) return <div className="message danger" role="alert"><Siren size={18} />{t("Emergency requests could not be loaded. Check the connection — patients may be waiting for help.")}</div>
  const items = feed.data?.items ?? []
  if (!items.length) return null
  return <section className="emergency-board" aria-label="Emergency assistance requests" aria-live="assertive">
    {items.map(item => <Request key={item.reference} item={item} nurse={nurse}
      onAcknowledge={() => acknowledge.mutate(item.reference)}
      onResolve={resolution => resolve.mutate({ reference: item.reference, resolution })}
      busy={acknowledge.isPending || resolve.isPending} />)}
    {(acknowledge.error || resolve.error) && <ErrorNotice error={acknowledge.error ?? resolve.error} />}
  </section>
}

function Request({ item, nurse, onAcknowledge, onResolve, busy }: {
  item: EmergencyRequest; nurse: boolean; busy: boolean; onAcknowledge: () => void
  onResolve: (r: 'linked_visit' | 'duplicate' | 'no_assistance_needed') => void
}) {
  const t = useText()
  const acknowledged = !!item.acknowledged_at
  return <article className={'emergency-banner request' + (acknowledged ? ' acknowledged' : '')} role={acknowledged ? undefined : 'alert'}>
    <div className="emergency-icon"><Siren size={22} /></div>
    <div className="request-body">
      <strong>{acknowledged ? t('Emergency request in progress') : t('EMERGENCY ASSISTANCE REQUESTED')} · {item.reference}</strong>
      <p>{item.source === 'patient_portal' ? t('Patient asked for help') : t('Raised by nurse')}
        {' · waiting '}{waitingLabel(Math.floor(item.waiting_seconds / 60))}
        {item.repeat_count > 0 && <> · pressed again {item.repeat_count}×</>}
        {item.location && <> · {item.location}</>}
        {acknowledged && item.acknowledged_by && <> · acknowledged by {item.acknowledged_by}</>}</p>
      {item.conditions.length > 0 && <p>{item.conditions.map(c => t(c.label)).join(' · ')}</p>}
      {item.visit && <p>Linked visit: <Link className="text-link" to={'/visits/' + item.visit.id}>{item.visit.patient_code}</Link></p>}
      <strong>{t("Assess now. Triage still required.")}</strong>
    </div>
    {nurse && <div className="request-actions">
      {!acknowledged && <button type="button" className="button danger-solid small" disabled={busy} onClick={onAcknowledge}><Check size={16} />{t("Acknowledge")}</button>}
      {!item.visit && <Link className="button secondary small" to={'/intake?emergency=' + item.reference}><ClipboardPlus size={16} />{t("Complete intake")}</Link>}
      {item.visit && <button type="button" className="button secondary small" disabled={busy} onClick={() => onResolve('linked_visit')}>{t("Close (visit linked)")}</button>}
      <details className="more-actions"><summary>{t("More")}</summary>
        <button type="button" className="text-button" onClick={() => onResolve('duplicate')}>{t("Duplicate request")}</button>
        <button type="button" className="text-button" onClick={() => onResolve('no_assistance_needed')}>{t("No assistance needed")}</button>
      </details>
    </div>}
  </article>
}
