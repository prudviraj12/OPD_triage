import { api, upload } from '../api'
import type { Analysis } from './intakeApi'

export type FormContext = { current: Record<string, string>; verified: string[] }

export type VoiceLanguage = 'auto' | 'en' | 'hi' | 'te'
export type Transcription = {
  text: string; no_speech: boolean; language: string | null; language_probability?: number | null
  language_basis?: string; mixed_language?: boolean; duration_seconds: number; latency_ms: number
  segments?: { start: number; end: number; text: string; confidence: number }[]
  quality?: { warnings: string[]; snr_db_estimate?: number }; warnings?: string[]
  device?: string | null; analysis?: Analysis | null
}

/** mode 'staff' → nurse endpoint with extraction; 'patient' → check-in endpoint, transcript only. */
export async function transcribe(audio: Blob, language: VoiceLanguage, mode: 'staff' | 'patient', context?: FormContext, signal?: AbortSignal) {
  const form = new FormData()
  const extension = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'm4a' : 'webm'
  form.append('audio', audio, 'recording.' + extension)
  form.append('language', language)
  form.append('consent', 'true')
  if (context) { form.append('current', JSON.stringify(context.current)); form.append('verified', JSON.stringify(context.verified)) }
  // The patient endpoint needs the anonymous check-in session (idempotent).
  if (mode === 'patient') await api('/check-in/session', { method: 'POST', signal })
  return upload<Transcription>(mode === 'staff' ? '/voice/transcribe' : '/check-in/voice', form, signal)
}
