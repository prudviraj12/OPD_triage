import { useText } from '../../app/language'
import { useMutation } from '@tanstack/react-query'
import { LoaderCircle, Mic, RotateCcw, Square, X } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { MAX_SECONDS, useVoiceRecorder, voiceSupport } from '../../hooks/useVoiceRecorder'
import { transcribe, type FormContext, type Transcription, type VoiceLanguage } from '../../services/voiceApi'
import { ErrorNotice } from '../../components/common/ui'
import { AudioWaveform } from './AudioWaveform'

const LANGUAGES: { value: VoiceLanguage; label: string }[] = [
  { value: 'en', label: 'English' }, { value: 'te', label: 'తెలుగు Telugu' }, { value: 'hi', label: 'हिन्दी Hindi' },
  { value: 'auto', label: 'Detect' },
]
const clock = (s: number) => Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0')

/** compact: a single mic button (for answering one question). It requires consent already
 *  recorded by the parent (consentGiven) — consent is never assumed. */
export function VoiceRecorder({ mode, language: initial = 'auto', onTranscribed, label = 'Record voice', compact = false, consentGiven, context }: {
  mode: 'staff' | 'patient'; language?: VoiceLanguage; onTranscribed: (result: Transcription) => void
  label?: string; compact?: boolean; consentGiven?: boolean; context?: () => FormContext
}) {
  const t = useText()
  const id = useId()
  const recorder = useVoiceRecorder()
  const [ownConsent, setConsent] = useState(false)
  const external = consentGiven !== undefined
  const consent = external ? consentGiven : ownConsent
  const [language, setLanguage] = useState<VoiceLanguage>(initial)
  const support = voiceSupport()
  const send = useMutation({
    mutationFn: (blob: Blob) => transcribe(blob, language, mode, context?.()),
    onSuccess: result => { onTranscribed(result); recorder.reset() },
  })
  useEffect(() => {
    if (!consent && recorder.state !== 'idle') recorder.cancel()
  }, [consent, recorder.state, recorder.cancel])
  useEffect(() => { if (consent && recorder.state === 'stopped' && recorder.blob) send.mutate(recorder.blob) }, [recorder.state, recorder.blob]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!support.supported) return <p className="message warning" role="status">{support.reason}</p>
  const busy = recorder.state === 'requesting' || send.isPending
  return <div className={'voice-recorder' + (compact ? ' compact' : '')}>
    {!external && !compact && <label className="check-line consent">
      <input type="checkbox" checked={ownConsent} onChange={event => setConsent(event.target.checked)} />
      {mode === 'patient' ? t('I agree to record my voice. The recording is not stored.') :
        'The patient agrees to voice recording. Audio is transcribed locally and not stored.'}
    </label>}
    <div className="voice-controls">
      {!compact && <div className="segmented small" role="radiogroup" aria-label="Spoken language">
        {LANGUAGES.map(option => <button key={option.value} type="button" role="radio" aria-checked={language === option.value}
          aria-pressed={language === option.value} onClick={() => setLanguage(option.value)}>{option.label}</button>)}
      </div>}
      {recorder.state === 'recording' ? <>
        <button type="button" className="button primary record-button recording" onClick={recorder.stop} aria-describedby={id}>
          <Square size={18} />{t("Stop")}</button>
        <span id={id} className="record-time" aria-live="polite"><span className="rec-dot" aria-hidden />Recording {clock(recorder.seconds)} / {clock(MAX_SECONDS)}</span>
        <AudioWaveform level={recorder.level} active />
        <button type="button" className="button secondary small" onClick={recorder.cancel}><X size={16} />{t("Cancel")}</button>
      </> : <button type="button" className={'button record-button ' + (compact ? 'secondary small' : 'primary')} disabled={busy || !consent}
        onClick={() => { send.reset(); void recorder.start() }}
        title={!consent ? 'Record voice consent first' : undefined} aria-label={compact ? label : undefined}>
        {busy ? <LoaderCircle size={18} className="spin" /> : <Mic size={18} />}
        {!compact && (recorder.state === 'requesting' ? 'Allow microphone…' : send.isPending ? 'Transcribing…' : label)}
      </button>}
    </div>
    {language === 'auto' && !compact && <p className="hint">Automatic detection is unreliable for Telugu. Select Telugu when the patient speaks Telugu.</p>}
    {recorder.error && <p className="message danger" role="alert">{recorder.error}</p>}
    {send.error && <div className="stack-tight"><ErrorNotice error={send.error} />
      {consent && recorder.blob && <button type="button" className="button secondary small" onClick={() => send.mutate(recorder.blob!)}>
        <RotateCcw size={15} />Retry transcription</button>}</div>}
  </div>
}
