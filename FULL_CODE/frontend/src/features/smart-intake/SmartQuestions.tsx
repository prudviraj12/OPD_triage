import { useText } from '../../app/language'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CircleHelp, Siren } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { FlagList } from '../../components/common/ui'
import { getQuestions, type Question } from '../../services/intakeApi'
import type { Transcription } from '../../services/voiceApi'
import { VoiceRecorder } from '../voice/VoiceRecorder'

type Answer = (field: string, value: string) => void

/** Asks only the relevant missing questions, one at a time, from the approved templates. */
export function SmartQuestions({ values, language, onAnswer, onUnavailableVitals, onFocusVitals, voiceConsent }: {
  values: Record<string, unknown>; language: string; onAnswer: Answer
  onUnavailableVitals: () => void; onFocusVitals: () => void; voiceConsent: boolean
}) {
  const t = useText()
  const [done, setDone] = useState<string[]>([])
  const deferred = useDeferredValue(JSON.stringify(values))
  const query = useQuery({
    queryKey: ['intake-questions', deferred, done, language],
    queryFn: ({ signal }) => getQuestions(JSON.parse(deferred), done, language, signal),
    placeholderData: previous => previous,
  })
  const data = query.data
  const question = data?.questions[0]
  const skip = () => question && setDone(list => [...list, question.id])
  const percent = data ? Math.round(100 * data.progress.done / Math.max(1, data.progress.total)) : 0
  return <section className="panel smart-questions" aria-labelledby="questions-title">
    <div className="panel-heading"><div><h2 id="questions-title">{t("Next questions")}</h2>
      </div></div>
    <div className="panel-body stack-tight">
      {data?.emergency.emergency && <div className="emergency-banner in-form" role="alert">
        <div className="emergency-icon"><Siren size={20} /></div>
        <div><strong>{t("Emergency signs — assess before continuing")}</strong><FlagList flags={data.emergency.flags} /></div></div>}
      {data && <div className="progress" aria-label={`Intake progress ${data.progress.done} of ${data.progress.total}`}>
        <div className="progress-track"><span style={{ width: percent + '%' }} /></div>
        <small>{data.progress.done} of {data.progress.total} answered</small></div>}
      {query.isError && <p className="message warning">{t("Questions are unavailable. Complete the form directly.")}</p>}
      {data && !question && <p className="message info">{t("All relevant questions are answered. Review and save.")}</p>}
      {question && <QuestionCard key={question.id} question={question} onDone={skip} onAnswer={onAnswer}
        onUnavailableVitals={onUnavailableVitals} onFocusVitals={onFocusVitals} voiceConsent={voiceConsent} />}
    </div>
  </section>
}

function QuestionCard({ question, onAnswer, onDone, onUnavailableVitals, onFocusVitals, voiceConsent }: {
  question: Question; onAnswer: Answer; onDone: () => void; onUnavailableVitals: () => void
  onFocusVitals: () => void; voiceConsent: boolean
}) {
  const t = useText()
  const [text, setText] = useState('')
  const [unit, setUnit] = useState(24)
  const answer = (value: string) => { if (value.trim()) { onAnswer(question.field, value.trim()); onDone() } }
  const unable = () => { if (question.unknown_value) onAnswer(question.field, question.unknown_value); onDone() }
  const heard = (result: Transcription) => setText(previous => (previous ? previous + ' ' : '') + result.text)
  return <div className="question-card">
    <p className="question-text" id={'q-' + question.id}><CircleHelp size={17} />{question.text}</p>
    {question.text !== question.text_en && <p className="hint">{question.text_en}</p>}
    {question.input === 'choice' && <div className="choice-grid">
      {question.options?.map(option => <button key={option.value} type="button" className="button secondary"
        onClick={() => answer(option.value)}>{option.text}</button>)}</div>}
    {question.input === 'scale' && <div className="scale-grid" role="group" aria-labelledby={'q-' + question.id}>
      {Array.from({ length: 11 }, (_, n) => <button key={n} type="button" className="button secondary" onClick={() => answer(String(n))}>{n}</button>)}</div>}
    {question.input === 'vitals' && <div className="choice-grid">
      <button type="button" className="button secondary" onClick={() => { onFocusVitals(); onDone() }}>{t("Enter readings now")}</button>
      <button type="button" className="button secondary" onClick={() => { onUnavailableVitals(); onDone() }}>{t("Not available yet")}</button></div>}
    {['text', 'number', 'duration'].includes(question.input) && <form className="answer-row" onSubmit={event => {
      event.preventDefault()
      answer(question.input === 'duration' ? String(Number(text) * unit) : text)
    }}>
      <input aria-labelledby={'q-' + question.id} value={text} onChange={event => setText(event.target.value)}
        type={question.input === 'text' ? 'text' : 'number'} min={question.min ?? 0} max={question.max} step="any"
        inputMode={question.input === 'text' ? 'text' : 'decimal'} />
      {question.input === 'duration' && <select aria-label="Unit" value={unit} onChange={event => setUnit(Number(event.target.value))}>
        <option value={1}>hours</option><option value={24}>days</option><option value={168}>weeks</option></select>}
      {question.voice && question.input === 'text' && <VoiceRecorder mode="staff" compact consentGiven={voiceConsent}
        label="Answer by voice" onTranscribed={heard} />}
      <button className="button primary small" disabled={!text.trim()}><ArrowRight size={15} />{t("Save")}</button>
    </form>}
    {question.quick && <div className="chip-row">{question.quick.map(item =>
      <button key={item} type="button" className="chip" onClick={() => setText(t => t ? t + ', ' + item : item)}>{item}</button>)}</div>}
    <div className="inline-actions">
      {question.none_value && <button type="button" className="text-button" onClick={() => answer(question.none_value!)}>{t("None")}</button>}
      <button type="button" className="text-button" onClick={unable}>{t("Unable to answer")}</button>
    </div>
  </div>
}
