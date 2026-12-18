import { RotateCcw, Sparkles } from 'lucide-react'
import { useState } from 'react'
import type { Transcription } from '../../services/voiceApi'

const names: Record<string, string> = { en: 'English', hi: 'Hindi', te: 'Telugu' }

/** Shows the transcript for correction before anything is extracted from an edited version. */
export function TranscriptReview({ result, onAnalyse, onRetry, analysing }: {
  result: Transcription; onAnalyse: (text: string, edited: boolean) => void; onRetry: () => void; analysing: boolean
}) {
  const [text, setText] = useState(result.text)
  const warnings = result.quality?.warnings ?? result.warnings ?? []
  const lowConfidence = (result.segments ?? []).filter(segment => segment.confidence < 0.6)
  const edited = text.trim() !== result.text.trim()
  return <div className="transcript-review">
    <div className="line-label">
      <strong>Transcript</strong>
      {result.language && <span className="pill neutral">{names[result.language] ?? result.language}
        {result.language_basis === 'redetected_telugu' ? ' (re-detected)' : ''}</span>}
      {result.mixed_language && <span className="pill blue">Mixed language</span>}
      <span className="muted">{result.duration_seconds.toFixed(1)} s audio · {(result.latency_ms / 1000).toFixed(1)} s to transcribe</span>
    </div>
    {warnings.map(warning => <p key={warning} className="message warning" role="status">{warning}</p>)}
    {result.no_speech ? <p className="message danger" role="alert">No speech was recognised. Record again, or type the details.</p> : <>
      <label className="field">Check and correct the transcript
        <textarea rows={4} value={text} onChange={event => setText(event.target.value)} maxLength={8000} />
      </label>
      {lowConfidence.length > 0 && <p className="hint">Low-confidence parts: {lowConfidence.map(s => '“' + s.text + '”').join(', ')}</p>}
    </>}
    <div className="inline-actions">
      <button type="button" className="button secondary small" onClick={onRetry}><RotateCcw size={15} />Record again</button>
      {!result.no_speech && edited && <button type="button" className="button primary small" disabled={analysing || !text.trim()}
        onClick={() => onAnalyse(text, true)}><Sparkles size={15} />{analysing ? 'Extracting…' : 'Extract from corrected transcript'}</button>}
    </div>
  </div>
}
