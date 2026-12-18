import { useText } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Check, CircleCheck, Siren } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, queryString, visitChanged } from '../../services/api'
import { Empty, ErrorNotice, FlagList, formatStamp, Loading, PageHeader, Panel } from '../../components/common/ui'
import type { Alert, PageList } from '../../types'

export function AlertsPage({ nurse }: { nurse: boolean }) {
  const t = useText()
  const [acknowledged, setAcknowledged] = useState(false)
  const [page, setPage] = useState(0)
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: ['alerts', acknowledged, page],
    queryFn: () => api<PageList<Alert>>('/alerts' + queryString({ acknowledged, limit: 25, offset: page * 25 })),
    refetchInterval: 4000,
  })
  const acknowledge = useMutation({
    mutationFn: (alert: Alert) => api<Alert>('/alerts/' + alert.id + '/acknowledge', { method: 'POST' }),
    onSuccess: alert => {
      visitChanged(cache)
      void cache.invalidateQueries({ queryKey: ['visit', alert.visit_id] })
    },
  })
  const count = query.data?.total ?? 0
  return <>
    <PageHeader title={t("Emergency alerts")} />
    <Panel title={acknowledged ? t('Acknowledged alerts') : t('Active emergency alerts')}
      description={count + (count === 1 ? ' alert' : ' alerts')}
      action={<div className="segmented" aria-label="Filter emergency alerts">
        <button type="button" aria-pressed={!acknowledged} onClick={() => { setAcknowledged(false); setPage(0) }}>{t("Active")}</button>
        <button type="button" aria-pressed={acknowledged} onClick={() => { setAcknowledged(true); setPage(0) }}>{t("Acknowledged")}</button>
      </div>}>
      {query.isPending && <Loading label="Loading emergency alerts…" />}
      {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
      {acknowledge.error && <ErrorNotice error={acknowledge.error} />}
      {query.data && !query.data.items.length && <Empty title={acknowledged ? t('No acknowledged alerts') : t('No active emergency alerts')} />}
      <div className="alerts-list">
        {query.data?.items.map(alert => <article key={alert.id} className={'alert-card' + (acknowledged ? ' acknowledged' : '')}>
          <div className="alert-card-header">
            <div className={'metric-icon ' + (acknowledged ? 'green' : 'red')}>{acknowledged ? <CircleCheck size={20} /> : <Siren size={20} />}</div>
            <div><h3>{alert.name}</h3><p>{alert.patient_code} · {formatStamp(alert.created_at)}</p></div>
            <span className={'pill ' + (acknowledged ? 'green' : 'red')}>{acknowledged ? t('Acknowledged') : t('Action required')}</span>
          </div>
          <FlagList flags={alert.flags} />
          {alert.acknowledged_at && <p className="muted">{t("Acknowledged")} {formatStamp(alert.acknowledged_at)}</p>}
          <div className="inline-actions">
            <Link className="button secondary small" to={'/visits/' + alert.visit_id}>{t("Open assessment")}<ArrowRight size={16} /></Link>
            {nurse && !alert.acknowledged_at && <button type="button" className="button danger-button small"
              disabled={acknowledge.isPending} onClick={() => acknowledge.mutate(alert)}><Check size={17} />{t("Acknowledge alert")}</button>}
          </div>
        </article>)}
      </div>
      {count > 25 && <div className="panel-footer">
        <span>Page {page + 1} of {Math.ceil(count / 25)}</span>
        <div className="inline-actions">
          <button className="button secondary small" type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>{t("Previous")}</button>
          <button className="button secondary small" type="button" disabled={(page + 1) * 25 >= count} onClick={() => setPage(value => value + 1)}>{t("Next")}</button>
        </div>
      </div>}
    </Panel>
  </>
}
