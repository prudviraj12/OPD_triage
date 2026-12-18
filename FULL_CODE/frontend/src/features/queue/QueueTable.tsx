import { useText } from '../../app/language'
import { ChevronRight, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { QueueRow } from '../../types'
import { avatarLetters, formatStamp, Empty, LevelPill, StatusPill, waitingLabel } from '../../components/common/ui'

export function QueueTable({ rows, compact = false }: { rows: QueueRow[]; compact?: boolean }) {
  const t = useText()
  if (!rows.length) return <Empty title="No patients in this view" description="Change the filters or register a new patient." />
  return <div className="table-scroll" tabIndex={0} aria-label="Patient priority table">
    <table className={'data-table queue-table' + (compact ? ' compact' : '')} role="table">
      <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col">{t("Patient")}</th><th role="columnheader" scope="col">{t("Priority")}</th><th role="columnheader" scope="col">{t("Department")}</th>
        <th role="columnheader" scope="col">{t("Wait")}</th><th role="columnheader" scope="col">{t("Status")}</th><th role="columnheader" scope="col"><span className="sr-only">Open visit</span></th></tr></thead>
      <tbody role="rowgroup">{rows.map(row => {
        const emergency = row.status === 'emergency_assessment_required'
        return <tr key={row.id} role="row" className={emergency ? 'emergency-row' : undefined}>
          <td role="cell"><div className="patient-cell">
            <span className={'patient-avatar avatar-' + (row.id % 4)} aria-hidden="true">{avatarLetters(row.name)}</span>
            <span><Link className="patient-name" to={'/visits/' + row.id}>{row.name}</Link><small>{row.patient_code} · {row.age} yr</small>{!compact && <small>Arrived {formatStamp(row.arrival)}</small>}</span>
          </div></td>
          <td role="cell">{row.priority == null && row.queue_priority != null && <small>{t("Suggested")} </small>}<LevelPill level={row.queue_priority ?? row.priority} emergency={emergency} /></td>
          <td role="cell">{row.department ?? <span className="muted">—</span>}</td>
          <td role="cell" className="wait-cell"><span className="queue-mobile-label" aria-hidden="true">{t("Wait")} </span>{waitingLabel(row.waiting_minutes)}</td>
          <td role="cell"><StatusPill status={row.status} compact={compact} /></td>
          <td role="cell"><Link className="icon-button" to={'/visits/' + row.id} aria-label={'Open assessment for ' + row.name}>
            {row.has_open_alert && <TriangleAlert className="row-alert" size={15} />}<ChevronRight size={17} />
          </Link></td>
        </tr>
      })}</tbody>
    </table>
  </div>
}
