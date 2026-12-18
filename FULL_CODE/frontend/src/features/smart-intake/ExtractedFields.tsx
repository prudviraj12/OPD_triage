import { Check, Pencil, X } from 'lucide-react'
import type { Decision } from '../../hooks/useSmartIntake'
import type { FieldRow } from '../../services/intakeApi'

const statusPill: Record<FieldRow['status'], [string, string]> = {
  new: ['blue', 'New'], conflict: ['red', 'Conflict'], addition: ['purple', 'Adds items'], matches: ['green', 'Already in form'],
}
const sourceNames: Record<string, string> = { voice: 'Voice', ocr: 'Document', manual: 'Typed text', history: 'Previous visit', device: 'Device', question: 'Question' }

/** One proposed field: value, where it came from, why, and the nurse's accept / edit / reject choice. */
export function ExtractedField({ row, decision, onDecide }: { row: FieldRow; decision?: Decision; onDecide: (d: Decision) => void }) {
  const [tone, label] = statusPill[row.status]
  const action = decision?.action ?? 'reject'
  const multiple = !row.list && row.options.length > 1
  const notes = [...new Set(row.options.flatMap(option => option.sources.flatMap(source => source.notes)))]
  return <li className={'extracted-field status-' + row.status + (action !== 'reject' ? ' chosen' : '')}>
    <div className="extracted-head">
      <strong>{row.label}</strong>
      <span className={'pill ' + tone}>{label}</span>
      {row.needs_review && <span className="pill yellow">Check</span>}
      {row.confidence != null && <span className="muted" title="Recognition confidence reported by the speech/OCR model">
        {Math.round(row.confidence * 100)}% recognition confidence</span>}
    </div>
    {row.current && row.status !== 'matches' && <p className="current-value">In form now: <strong>{row.current}</strong></p>}
    {row.reason && <p className="hint">{row.reason}</p>}
    {row.status === 'matches' ? <p className="proposed">{row.value}</p> : multiple ? <fieldset className="option-choice">
      <legend className="sr-only">Choose a value for {row.label}</legend>
      {row.options.map(option => <label key={option.value} className="check-line">
        <input type="radio" name={'choice-' + row.field} checked={action !== 'reject' && decision?.value === option.value}
          onChange={() => onDecide({ action: 'accept', value: option.value })} />
        {option.display} <span className="muted">({option.sources.map(s => sourceNames[s.source]).join(', ')})</span>
      </label>)}
      <label className="check-line"><input type="radio" name={'choice-' + row.field} checked={action === 'reject'}
        onChange={() => onDecide({ action: 'reject', value: row.value })} />{row.current ? 'Keep current value' : 'Leave empty'}</label>
    </fieldset> : action === 'edit' ? <label className="field">Corrected value
      <input value={decision?.value ?? row.value} maxLength={2000} autoFocus
        onChange={event => onDecide({ action: 'edit', value: event.target.value })} />
    </label> : <p className="proposed">{row.value}</p>}
    {notes.map(note => <p key={note} className="hint">{note}</p>)}
    <details className="evidence">
      <summary>Source: {row.sources.map(source => sourceNames[source] ?? source).join(', ')}</summary>
      <ul>{row.options.flatMap(option => option.sources.map((source, index) =>
        <li key={option.value + index}><span className="muted">{sourceNames[source.source]}:</span> “{source.evidence}”</li>))}</ul>
    </details>
    {row.status !== 'matches' && !multiple && <div className="decision-buttons" role="group" aria-label={'Decision for ' + row.label}>
      <button type="button" className="button small secondary" aria-pressed={action === 'accept'}
        onClick={() => onDecide({ action: 'accept', value: row.value })}><Check size={15} />Accept</button>
      <button type="button" className="button small secondary" aria-pressed={action === 'edit'}
        onClick={() => onDecide({ action: 'edit', value: decision?.value ?? row.value })}><Pencil size={15} />Edit</button>
      <button type="button" className="button small secondary" aria-pressed={action === 'reject'}
        onClick={() => onDecide({ action: 'reject', value: row.value })}><X size={15} />Reject</button>
    </div>}
  </li>
}
