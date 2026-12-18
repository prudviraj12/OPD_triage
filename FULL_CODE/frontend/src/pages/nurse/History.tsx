import { useText } from '../../app/language'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, ChevronDown, ClipboardPlus, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, queryString } from '../../services/api'
import { Empty, ErrorNotice, formatStamp, LevelPill, Loading, PageHeader, Panel, StatusPill } from '../../components/common/ui'
import { sources, vitalFields, type PatientHistory, type PatientListItem } from '../../types'

export function HistoryPage({ nurse }: { nurse: boolean }) {
  const { code } = useParams()
  return code ? <PatientRecord code={code} nurse={nurse} /> : <PatientDirectory />
}

function PatientDirectory() {
  const t = useText()
  const [search, setSearch] = useState('')
  const deferred = useDeferredValue(search.trim())
  const query = useQuery({
    queryKey: ['patients', deferred],
    queryFn: () => api<{ items: PatientListItem[] }>('/patients' + queryString({ q: deferred })),
  })
  return <>
    <PageHeader title={t("Patient history")} />
    <Panel title={t("Find a patient")}>
      <div className="directory-search">
        <label className="field">{t("Search patient history")}<span className="input-leading"><Search size={18} /><input
          placeholder={t("Enter a patient name or ID")} maxLength={100} value={search} onChange={event => setSearch(event.target.value)} /></span></label>
      </div>
      {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
      {query.isPending && <Loading label="Loading patient records…" />}
      {query.data && (query.data.items.length ? <div className="table-scroll">
        <table className="data-table">
          <thead><tr><th>{t("Patient")}</th><th>{t("Patient ID")}</th><th>{t("Visits")}</th><th>{t("Last visit")}</th><th><span className="sr-only">{t("Details")}</span></th></tr></thead>
          <tbody>{query.data.items.map(person => <tr key={person.code}>
            <td><Link className="patient-name" to={'/history/' + person.code}>{person.name}</Link></td><td>{person.code}</td>
            <td>{person.visit_count}</td><td>{person.last_visit ? formatStamp(person.last_visit) : '—'}</td>
            <td><Link className="icon-button" to={'/history/' + person.code} aria-label={'View history for ' + person.name}><ArrowRight size={17} /></Link></td>
          </tr>)}</tbody>
        </table>
      </div> : <Empty title={t("No patients found")} description="Search with a different name or patient ID." />)}
    </Panel>
  </>
}

function PatientRecord({ code, nurse }: { code: string; nurse: boolean }) {
  const t = useText()
  const query = useQuery({
    queryKey: ['history', code], queryFn: () => api<PatientHistory>('/patients/' + encodeURIComponent(code)),
  })
  const patient = query.data
  return <>
    <Link className="back-link" to="/history"><ArrowLeft size={16} />{t("Find a patient")}</Link>
    <PageHeader title={patient?.name ?? 'Patient history'} description={patient?.code}
      actions={nurse && patient && <Link className="button primary" to={'/intake?patient=' + encodeURIComponent(code)}><ClipboardPlus size={17} />{t("New visit")}</Link>} />
    {query.error && <ErrorNotice error={query.error} retry={() => void query.refetch()} />}
    {query.isPending && <Loading label="Loading visit history…" />}
    {patient && <Panel title={t("Visit history")} description={patient.visits.length + ' recorded visits'}>
      {!patient.visits.length && <Empty title="No previous visits" />}
      <div className="visit-history">
        {patient.visits.map((visit, index) => <details key={visit.id} className="history-visit" open={index === 0 || undefined}>
          <summary><div><strong>Visit #{visit.id}</strong><small>{formatStamp(visit.arrival)}</small></div>
            <LevelPill level={visit.priority} emergency={visit.status === 'emergency_assessment_required'} />
            <StatusPill status={visit.status} /><ChevronDown size={18} />
          </summary>
          <div className="history-content">
            <Link className="text-link" to={'/visits/' + visit.id}>{t("Open visit assessment")}<ArrowRight size={16} /></Link>
            <h3>{t("Nurse decisions")}</h3>
            {visit.decisions.length ? visit.decisions.map(decision =>
              <div key={decision.id} className="timeline-item"><div className="line-label">
                <LevelPill level={decision.priority} /><strong>{decision.department}</strong>
                <span className="pill neutral">{decision.action === 'approve' ? 'Approved' : decision.action === 'override' ? 'Changed' : 'Nurse assessment'}</span>
              </div><p>{decision.nurse} · Revision {decision.revision} · {formatStamp(decision.created_at)}</p>
                {decision.reason && <p>{decision.reason}</p>}</div>,
            ) : <p className="muted">No nurse decision has been saved for this visit.</p>}
            <h3>{t("Previous assessments")}</h3>
            {visit.reassessments.map(snapshot => <div className="timeline-item" key={snapshot.revision}>
              <div className="line-label"><strong>{t("Screening")} {snapshot.revision}</strong><span className="muted">{formatStamp(snapshot.created_at)}</span></div>
              <blockquote>{snapshot.intake.complaint}</blockquote>
              <dl className="mini-vitals">
                {vitalFields.map(field => <div key={field.key}><dt>{t(field.label)}</dt><dd>{snapshot.intake.vitals[field.key] == null ?
                  snapshot.intake.vitals.unavailable.includes(field.key) ? t('Unavailable') : t('Missing') :
                  snapshot.intake.vitals[field.key] + ' ' + field.unit}</dd></div>)}
              </dl>
              {snapshot.assessments.length ? snapshot.assessments.map(assessment => <div className="history-assessment" key={assessment.id}>
                <div className="line-label"><strong>{assessment.priority != null ? t('Triage suggestion') : t(sources[assessment.source] ?? 'Nurse assessment needed')}</strong>
                  {assessment.priority != null && <LevelPill level={assessment.priority} />}
                  {assessment.department && <span>{assessment.department}</span>}</div>
                <p>{formatStamp(assessment.created_at)} · {assessment.status === 'abstained' ? t('Assess the patient now') : t('Suggestion recorded')}</p>
                {assessment.reasons.length > 0 && <p>{assessment.reasons.map(reason => t(reason)).join(' ')}</p>}
              </div>) : <p className="muted">No recommendation was recorded for this intake revision.</p>}
            </div>)}
          </div>
        </details>)}
      </div>
    </Panel>}
  </>
}
