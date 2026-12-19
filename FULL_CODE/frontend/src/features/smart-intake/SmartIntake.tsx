import { useText } from '../../app/language'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Keyboard, Mic, ScanText, UserRoundSearch } from 'lucide-react'
import { useState } from 'react'
import { ErrorNotice } from '../../components/common/ui'
import type { useSmartIntake } from '../../hooks/useSmartIntake'
import { extract, getCapabilities, type PatientSummary, type VerifyResult } from '../../services/intakeApi'
import type { FormContext, Transcription, VoiceLanguage } from '../../services/voiceApi'
import { EmergencyButton } from '../emergency/EmergencyButton'
import { DocumentScanner } from '../ocr/DocumentScanner'
import { TranscriptReview } from '../voice/TranscriptReview'
import { VoiceRecorder } from '../voice/VoiceRecorder'
import { ReturningPatient } from './ReturningPatient'
import { VerificationPanel } from './VerificationPanel'

export type Mode = 'voice' | 'scan' | 'manual' | 'returning'

/** The five intake options. None is required: manual entry and emergency assistance always work. */
export function SmartIntake({ smart, context, onApply, onManual, language, voiceConsent, setVoiceConsent,
  returningCode, onReturning, initialMode = 'manual', allowReturning = true }: {
  smart: ReturnType<typeof useSmartIntake>; context: () => FormContext; onApply: (values: Record<string, string>) => void
  onManual: () => void; language: VoiceLanguage; voiceConsent: boolean; setVoiceConsent: (value: boolean) => void
  returningCode?: string; onReturning: (code: string, verification: VerifyResult, summary: PatientSummary) => void
  initialMode?: Mode; allowReturning?: boolean
}) {
  const t = useText()
  const [mode, setMode] = useState<Mode>(initialMode)
  const [transcript, setTranscript] = useState<Transcription | null>(null)
  const capabilities = useQuery({ queryKey: ['intake-capabilities'], queryFn: getCapabilities, staleTime: 30000 })
  const reanalyse = useMutation({
    mutationFn: (text: string) => extract({ sources: [{ source: 'voice', text, edited: true }], ...context() }),
    onSuccess: analysis => smart.load('voice', analysis),
  })
  const options = [
    { key: 'voice', title: 'Voice intake', hint: 'Speak in English, Telugu or Hindi', icon: Mic,
      off: capabilities.data && !capabilities.data.voice.available },
    { key: 'scan', title: 'Scan document', hint: 'Prescription, report, referral', icon: ScanText,
      off: capabilities.data && !capabilities.data.ocr.available },
    { key: 'manual', title: 'Manual entry', hint: 'Type directly into the form', icon: Keyboard, off: false },
    ...(allowReturning ? [{ key: 'returning', title: 'Returning patient', hint: 'Verify identity, reuse history', icon: UserRoundSearch, off: false }] : []),
  ] as const

  const suggestions = smart.suggestions
  return <section className="smart-intake" aria-label="Intake options">
    <div className="intake-options" role="tablist" aria-label="Choose how to record the intake">
      {options.map(option => <button key={option.key} type="button" role="tab" aria-selected={mode === option.key}
        className={'intake-option' + (mode === option.key ? ' active' : '')}
        onClick={() => { setMode(option.key as Mode); if (option.key === 'manual') onManual() }}>
        <option.icon size={24} /><strong>{t(option.title)}</strong>
        <small>{option.off ? t('Unavailable — use manual entry') : t(option.hint)}</small>
      </button>)}
      <EmergencyButton variant="tile" />
    </div>
    {capabilities.error && <p className="message warning">Type the details if voice or scan is unavailable.</p>}
    {mode === 'voice' && <div className="panel option-panel" role="tabpanel" aria-label={t("Voice intake")}>
      {capabilities.data && !capabilities.data.voice.available ?
        <p className="message warning">{t("Voice unavailable. Type the details.")} {capabilities.data.voice.reason}</p> : <>
        <label className="check-line consent"><input type="checkbox" checked={voiceConsent} onChange={event => setVoiceConsent(event.target.checked)} />
          {t("The patient agrees to voice recording. Audio is transcribed on this hospital server and not stored.")}</label>
        <p className="hint">Example: “Patient is 45 years old, male, diabetic, complaining of stomach pain since yesterday.”</p>
        <VoiceRecorder mode="staff" language={language} consentGiven={voiceConsent} context={context} label={t("Start recording")}
          onTranscribed={result => { setTranscript(result); if (result.analysis) smart.load('voice', result.analysis) }} />
        {transcript && <TranscriptReview key={transcript.text + transcript.latency_ms} result={transcript} analysing={reanalyse.isPending}
          onRetry={() => { setTranscript(null); smart.clear() }} onAnalyse={text => reanalyse.mutate(text)} />}
        {reanalyse.error && <ErrorNotice error={reanalyse.error} />}
      </>}
    </div>}
    {mode === 'scan' && <div className="panel option-panel" role="tabpanel" aria-label={t("Scan document")}>
      <DocumentScanner capability={capabilities.data?.ocr} context={context} onScanned={result => smart.load('ocr', result.analysis)} />
    </div>}
    {mode === 'returning' && <div className="panel option-panel" role="tabpanel" aria-label={t("Returning patient")}>
      <ReturningPatient code={returningCode} onVerified={onReturning} />
    </div>}
    {suggestions && <VerificationPanel suggestions={suggestions} onDecide={smart.decide} onDiscard={smart.clear}
      onApply={() => { onApply(smart.verified(suggestions.analysis.fields, suggestions.decisions, suggestions.origin)); smart.clear() }} />}
  </section>
}
