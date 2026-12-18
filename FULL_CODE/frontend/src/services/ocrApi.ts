import { upload } from '../api'
import type { Analysis } from './intakeApi'
import type { FormContext } from './voiceApi'

export type OcrLine = { text: string; confidence: number | null; uncertain_words: string[]; unreadable: boolean }
export type OcrPage = {
  index: number; method: 'ocr' | 'text_layer'; text: string; lines: OcrLine[]; steps: string[]
  rotation?: number; deskew_angle?: number
  quality: { mean_confidence: number | null; blurred: boolean; blur_score?: number; uncertain_fraction?: number | null }
}
export type ScanResult = {
  kind: 'jpeg' | 'png' | 'pdf'; pages: OcrPage[]; text: string; warnings: string[]; unreadable: boolean
  latency_ms: number; language: string; analysis: Analysis
}
export const ACCEPTED = ['image/jpeg', 'image/png', 'application/pdf']
export const MAX_MB = 10

export function scanDocument(file: Blob, name: string, language: string, context?: FormContext, signal?: AbortSignal) {
  const form = new FormData()
  form.append('document', file, name)
  form.append('language', language)
  form.append('consent', 'true')
  if (context) { form.append('current', JSON.stringify(context.current)); form.append('verified', JSON.stringify(context.verified)) }
  return upload<ScanResult>('/ocr/scan', form, signal)
}
