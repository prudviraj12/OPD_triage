import { useText } from '../../app/language'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, FlaskConical, MonitorSmartphone, X } from 'lucide-react'
import { ErrorNotice } from '../../components/common/ui'
import { deviceReadings, reviewReading, simulateDevice, type DeviceReading } from '../../services/intakeApi'

const SIMULATORS = [['bp_monitor', 'BP monitor'], ['pulse_oximeter', 'Pulse oximeter'], ['thermometer', 'Thermometer']] as const
const kinds: Record<string, string> = { systolic: 'Systolic BP', diastolic: 'Diastolic BP', heart_rate: 'Heart rate', spo2: 'SpO₂', temperature: 'Temperature', respiratory_rate: 'Respiratory rate' }

/** Pending device readings. A reading reaches the form only after the nurse confirms it. */
export function DeviceMeasurements({ onUse, demo }: { onUse: (reading: DeviceReading) => void; demo: boolean }) {
  const t = useText()
  const cache = useQueryClient()
  const readings = useQuery({ queryKey: ['device-readings'], queryFn: deviceReadings, refetchInterval: 5000 })
  const refresh = () => void cache.invalidateQueries({ queryKey: ['device-readings'] })
  const simulate = useMutation({ mutationFn: simulateDevice, onSuccess: refresh })
  const review = useMutation({
    mutationFn: ({ reading, action }: { reading: DeviceReading; action: 'confirm' | 'reject' }) => reviewReading(reading.id, action),
    onSuccess: reading => { if (reading.status === 'confirmed') onUse(reading); refresh() },
  })
  const items = readings.data?.items ?? []
  return <details className="device-panel">
    <summary><MonitorSmartphone size={17} />{t("Device readings")}{items.length > 0 && <span className="pill blue">{items.length} waiting</span>}</summary>
    <p className="hint">Readings from connected devices appear here for confirmation. No physical device has been tested with this prototype.</p>
    {demo && <div className="inline-actions"><span className="pill yellow"><FlaskConical size={13} />Practice readings</span>
      {SIMULATORS.map(([type, label]) => <button key={type} type="button" className="button secondary small"
        disabled={simulate.isPending} onClick={() => simulate.mutate(type)}>Simulate {t(label)}</button>)}</div>}
    {(simulate.error || review.error) && <ErrorNotice error={simulate.error ?? review.error} />}
    {items.length > 0 && <ul className="reading-list">{items.map(reading => <li key={reading.id} className={reading.fresh ? '' : 'stale'}>
      <div><strong>{kinds[reading.kind] ?? reading.kind}: {reading.value} {reading.unit}</strong>
        {reading.raw_unit !== reading.unit && <span className="muted"> (device sent {reading.raw_value} {reading.raw_unit})</span>}
        <small>{reading.synthetic ? 'DEMO · ' : ''}{reading.device_label} {reading.device_id} · measured {Math.round(reading.age_seconds / 60)} min ago</small>
        {!reading.fresh && <small className="field-error">Older than 10 minutes — measure again.</small>}</div>
      <div className="inline-actions">
        <button type="button" className="button primary small" disabled={!reading.fresh || review.isPending}
          onClick={() => review.mutate({ reading, action: 'confirm' })}><Check size={15} />{t("Confirm and use")}</button>
        <button type="button" className="button secondary small" disabled={review.isPending}
          onClick={() => review.mutate({ reading, action: 'reject' })}><X size={15} />{t("Reject")}</button>
      </div>
    </li>)}</ul>}
  </details>
}
