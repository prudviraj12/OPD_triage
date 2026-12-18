import { useText } from '../../app/language'
import { CheckCheck, History, Siren } from 'lucide-react'
import { FlagList } from '../../components/common/ui'
import type { Decision, Suggestions } from '../../hooks/useSmartIntake'
import { ExtractedField } from './ExtractedFields'

const stateLabels = { present: 'Present', negated: 'Denied', uncertain: 'Uncertain', past: 'Past', family: 'Family history' }
const stateTone = { present: 'red', negated: 'green', uncertain: 'yellow', past: 'neutral', family: 'neutral' }

/** Review of every proposed value before anything reaches the form. Nothing is applied automatically. */
export function VerificationPanel({ suggestions, onDecide, onApply, onDiscard }: {
  suggestions: Suggestions; onDecide: (field: string, d: Decision) => void
  onApply: () => void; onDiscard: () => void
}) {
  const t = useText()
  const { analysis, decisions } = suggestions
  const pending = analysis.fields.filter(row => row.status !== 'matches')
  const chosen = pending.filter(row => decisions[row.field]?.action && decisions[row.field].action !== 'reject').length
  return <section className="verification-panel" aria-labelledby="verification-title">
    <div className="line-label"><h3 id="verification-title">{t("Check suggested details")}</h3>
      <span className="muted">{chosen} of {pending.length} selected</span></div>
    {analysis.emergency.emergency && <div className="emergency-banner in-form" role="alert">
      <div className="emergency-icon"><Siren size={22} /></div>
      <div><strong>{t("Possible emergency signs — assess now")}</strong><FlagList flags={analysis.emergency.flags} />
        <p>Detected in unverified {suggestions.origin === 'ocr' ? 'document text' : 'speech'}. {t("Do not wait for data entry.")}</p></div>
    </div>}
    <p className="hint">{t("Check each suggestion before use.")}</p>
    {pending.length === 0 && !analysis.fields.length && <p className="message warning">No intake details were recognised. Continue with manual entry.</p>}
    <ul className="extracted-list">
      {analysis.fields.map(row => <ExtractedField key={row.field} row={row} decision={decisions[row.field]}
        onDecide={decision => onDecide(row.field, decision)} />)}
    </ul>
    {analysis.symptoms.length > 0 && <div className="symptom-mentions">
      <h4>Symptoms mentioned</h4>
      <ul className="tag-list">{analysis.symptoms.map((symptom, index) => <li key={symptom.key + index}>
        <span className={'pill ' + stateTone[symptom.state]}>{t(stateLabels[symptom.state])}</span> {symptom.label}
        {symptom.approximate && <span className="muted"> (approximate match)</span>}</li>)}</ul>
    </div>}
    {analysis.statements.length > 0 && <ul className="statement-list">
      {analysis.statements.map((statement, index) => <li key={index}>{statement.label}</li>)}</ul>}
    {analysis.historical.length > 0 && <div className="historical-box">
      <h4><History size={16} />Historical measurements — not current, not applied</h4>
      <ul>{analysis.historical.map((item, index) => <li key={index}>{t(item.label)}: <strong>{item.display}</strong>
        <span className="muted"> · {item.temporal === 'reported' ? 'reported by patient' : 'from document'}
          {item.document_date ? ' dated ' + item.document_date : ''}</span></li>)}</ul>
      <p className="hint">{t("Measure current vital signs now. Historical readings stay in the document only.")}</p>
    </div>}
    {analysis.not_found.length > 0 && <p className="hint">Not mentioned (ask or record as unavailable — never assumed normal):{' '}
      {analysis.not_found.map(item => item.label).join(', ')}.</p>}
    <div className="inline-actions sticky-actions">
      <button type="button" className="button primary" disabled={!chosen} onClick={onApply}><CheckCheck size={17} />{t("Apply verified details (")}{chosen})</button>
      <button type="button" className="button secondary" onClick={onDiscard}>{t("Discard suggestions")}</button>
    </div>
  </section>
}
