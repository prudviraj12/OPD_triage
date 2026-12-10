import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Filter, Plus, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, queryString, useMeta } from '../api'
import { QueueTable } from '../components/QueueTable'
import { ErrorNotice, Loading, PageHeader, Panel } from '../components/ui'
import { statusLabels, type PageList, type QueueRow } from '../types'

const pageSize = 25
const defaults = { priority: '', department: '', status: '', sort: 'priority', scope: 'waiting' }

export function QueuePage({ nurse }: { nurse: boolean }) {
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
    <PageHeader title="Patient queue" description="Review waiting patients and track consultation status."
      actions={nurse && <Link to="/intake" className="button primary"><Plus size={19} />New patient</Link>} />
    <Panel title="Queue filters" action={<button type="button" className="text-button" onClick={() => {
      setFilters(defaults); setSearch(''); setPage(0)
    }}>Clear filters</button>}>
      <div className="filters">
        <label className="field filter-search">Search patients<span className="input-leading"><Search size={17} />
          <input placeholder="Name or patient ID" value={search} maxLength={100}
            onChange={event => { setSearch(event.target.value); setPage(0) }} /></span></label>
        <label className="field">Priority<select value={filters.priority} onChange={event => update('priority', event.target.value)}>
          <option value="">All priorities</option>{[1, 2, 3, 4, 5].map(level => <option key={level} value={level}>Level {level}</option>)}
        </select></label>
        <label className="field">Department<select value={filters.department} onChange={event => update('department', event.target.value)}>
          <option value="">All departments</option>{meta.data?.departments.map(name => <option key={name}>{name}</option>)}
        </select></label>
        <label className="field">Status<select value={filters.status} onChange={event => update('status', event.target.value)}>
          <option value="">Any status</option>{Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <label className="field">Sort by<select value={filters.sort} onChange={event => update('sort', event.target.value)}>
          <option value="priority">Clinical priority</option><option value="oldest">Oldest arrival</option><option value="newest">Newest arrival</option>
        </select></label>
      </div>
    </Panel>
    <Panel title="Patients" description={count + (count === 1 ? ' visit' : ' visits')}
      action={<div className="segmented" aria-label="Queue scope">
        <button type="button" aria-pressed={filters.scope === 'waiting'} onClick={() => { update('scope', 'waiting'); update('status', '') }}><Filter size={15} />Waiting</button>
        <button type="button" aria-pressed={filters.scope === 'all'} onClick={() => { update('scope', 'all'); update('status', '') }}>All visits</button>
      </div>} className="page-panel">
      {results.error && <ErrorNotice error={results.error} retry={() => void results.refetch()} />}
      {results.isPending && <Loading label="Loading the queue…" />}
      {results.data && <QueueTable rows={results.data.items} />}
      {count > pageSize && <div className="panel-footer">
        <span>{Math.min(page * pageSize + 1, count)}–{Math.min((page + 1) * pageSize, count)} of {count} visits</span>
        <div className="inline-actions">
          <button className="button secondary small" type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button>
          <button className="button secondary small" type="button" disabled={(page + 1) * pageSize >= count} onClick={() => setPage(value => value + 1)}>Next</button>
        </div>
      </div>}
    </Panel>
  </>
}
