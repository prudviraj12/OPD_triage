import { useText } from '../../app/language'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Filter, Plus, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, queryString, useMeta } from '../../services/api'
import { QueueTable } from '../../features/queue/QueueTable'
import { ErrorNotice, Loading, PageHeader, Panel } from '../../components/common/ui'
import { statusLabels, type PageList, type QueueRow } from '../../types'

const pageSize = 25
const defaults = { priority: '', department: '', status: '', sort: 'priority', scope: 'waiting' }

export function QueuePage({ nurse }: { nurse: boolean }) {
  const t = useText()
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState(defaults)
  const [page, setPage] = useState(0)
  const query = useDeferredValue(search.trim())
  const meta = useMeta()
  const results = useQuery({
    queryKey: ['queue', query, filters, page], placeholderData: keepPreviousData,
    queryFn: () => api<PageList<QueueRow>>('/queue' + queryString({ ...filters, q: query, offset: page * pageSize, limit: pageSize })),
    refetchInterval: 4000,
  })
  const update = (key: keyof typeof defaults, value: string) => {
    setFilters(current => ({ ...current, [key]: value }))
    setPage(0)
  }
  const count = results.data?.total ?? 0
  return <>
    <PageHeader title={t("Patient queue")}
      actions={nurse && <Link to="/intake" className="button primary"><Plus size={19} />{t("New patient")}</Link>} />
    <Panel title={t("Queue filters")} action={<button type="button" className="text-button" onClick={() => {
      setFilters(defaults); setSearch(''); setPage(0)
    }}>{t("Clear filters")}</button>}>
      <div className="filters">
        <label className="field filter-search">{t("Search patients")}<span className="input-leading"><Search size={17} />
          <input placeholder={t("Name or patient ID")} value={search} maxLength={100}
            onChange={event => { setSearch(event.target.value); setPage(0) }} /></span></label>
        <label className="field">{t("Priority")}<select value={filters.priority} onChange={event => update('priority', event.target.value)}>
          <option value="">{t("All priorities")}</option>{[1, 2, 3, 4, 5].map(level => <option key={level} value={level}>{t("Level")} {level}</option>)}
        </select></label>
        <label className="field">{t("Department")}<select value={filters.department} onChange={event => update('department', event.target.value)}>
          <option value="">{t("All departments")}</option>{meta.data?.departments.map(name => <option key={name}>{name}</option>)}
        </select></label>
        <label className="field">{t("Status")}<select value={filters.status} onChange={event => update('status', event.target.value)}>
          <option value="">{t("Any status")}</option>{Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{t(label)}</option>)}
        </select></label>
        <label className="field">{t("Sort by")}<select value={filters.sort} onChange={event => update('sort', event.target.value)}>
          <option value="priority">{t("Clinical priority")}</option><option value="oldest">{t("Oldest arrival")}</option><option value="newest">{t("Newest arrival")}</option>
        </select></label>
      </div>
    </Panel>
    <Panel title={t("Patients")} description={count + (count === 1 ? ' visit' : ' visits')}
      action={<div className="segmented" aria-label="Queue scope">
        <button type="button" aria-pressed={filters.scope === 'waiting'} onClick={() => { update('scope', 'waiting'); update('status', '') }}><Filter size={15} />{t("Waiting")}</button>
        <button type="button" aria-pressed={filters.scope === 'all'} onClick={() => { update('scope', 'all'); update('status', '') }}>{t("All visits")}</button>
      </div>} className="page-panel">
      {results.error && <ErrorNotice error={results.error} retry={() => void results.refetch()} />}
      {results.isPending && <Loading label="Loading the queue…" />}
      {results.data && <QueueTable rows={results.data.items} />}
      {count > pageSize && <div className="panel-footer">
        <span>{Math.min(page * pageSize + 1, count)}–{Math.min((page + 1) * pageSize, count)} of {count} visits</span>
        <div className="inline-actions">
          <button className="button secondary small" type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>{t("Previous")}</button>
          <button className="button secondary small" type="button" disabled={(page + 1) * pageSize >= count} onClick={() => setPage(value => value + 1)}>{t("Next")}</button>
        </div>
      </div>}
    </Panel>
  </>
}
