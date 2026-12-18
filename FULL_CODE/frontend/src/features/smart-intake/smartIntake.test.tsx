import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { microphoneError, voiceSupport } from '../../hooks/useVoiceRecorder'
import { validateDocument } from '../../hooks/useDocumentScanner'
import { useSmartIntake } from '../../hooks/useSmartIntake'
import { flatten, mergeList } from '../../pages/nurse/Intake'
import type { Analysis, FieldRow } from '../../services/intakeApi'
import { VerificationPanel } from './VerificationPanel'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const row = (field: string, value: string, extra: Partial<FieldRow> = {}): FieldRow => ({
  field, label: field, value, list: false, options: [{ value, display: value, needs_review: false, sources: [{ source: 'voice', evidence: value, confidence: 0.9, notes: [] }] }],
  needs_review: false, confidence: 0.9, sources: ['voice'], current: null, status: 'new', reason: null, ...extra,
})
const analysis = (fields: FieldRow[]): Analysis => ({
  fields, historical: [{ field: 'vitals.spo2', label: 'Oxygen saturation', value: 91, display: '91 %', temporal: 'historical', source: 'ocr', evidence: 'SpO2 91%', confidence: null, notes: [] }],
  not_found: [], document: {}, symptoms: [], statements: [],
  emergency: { emergency: false, flags: [], rule_version: 'test', includes_unverified: true }, disclaimer: '',
})

describe('voice input fallbacks', () => {
  it('explains blocked and missing microphones', () => {
    expect(microphoneError(new DOMException('x', 'NotAllowedError'))).toMatch(/blocked/)
    expect(microphoneError(new DOMException('x', 'NotFoundError'))).toMatch(/No microphone/)
    expect(microphoneError(new Error('other'))).toMatch(/type the details/i)
  })

  it('reports unsupported browsers instead of showing a dead button', () => {
    vi.stubGlobal('MediaRecorder', undefined)
    const support = voiceSupport()
    expect(support.supported).toBe(false)
    expect(support.reason).toMatch(/Type the details/)
  })
})

describe('document validation', () => {
  it('accepts only JPG, PNG and PDF within the size limit', () => {
    expect(validateDocument(new Blob(['x'], { type: 'image/png' }))).toBeNull()
    expect(validateDocument(new Blob(['x'], { type: 'image/gif' }))).toMatch(/JPG, PNG or PDF/)
    expect(validateDocument(new Blob([], { type: 'application/pdf' }))).toMatch(/empty/)
    expect(validateDocument(new Blob([new Uint8Array(11 * 1024 * 1024)], { type: 'image/jpeg' }))).toMatch(/larger/)
  })
})

describe('nurse verification', () => {
  it('pre-accepts nothing and records provenance only for accepted or edited values', () => {
    const { result } = renderHook(() => useSmartIntake())
    const rows = [row('age', '45'), row('complaint', 'stomach pain'), row('gender', 'male')]
    act(() => result.current.load('voice', analysis(rows)))
    const s = result.current.suggestions!
    expect(Object.values(s.decisions).every(d => d.action === 'reject')).toBe(true)
    expect(result.current.verified(rows, s.decisions, 'voice')).toEqual({})

    let applied: Record<string, string> = {}
    act(() => {
      applied = result.current.verified(rows, { age: { action: 'accept', value: '45' }, complaint: { action: 'edit', value: 'abdominal pain' },
        gender: { action: 'reject', value: 'male' } }, 'voice')
    })
    expect(applied).toEqual({ age: '45', complaint: 'abdominal pain' })
    expect(result.current.provenance.age).toMatchObject({ source: 'voice', status: 'accepted', confidence: 0.9 })
    expect(result.current.provenance.complaint).toMatchObject({ status: 'edited', confidence: null })
    expect(result.current.provenance.gender).toBeUndefined()
  })

  it('shows historical vitals separately and never offers them for the form', () => {
    const onApply = vi.fn()
    const rows = [row('age', '45')]
    render(<VerificationPanel suggestions={{ origin: 'ocr', analysis: analysis(rows), decisions: { age: { action: 'accept', value: '45' } } }}
      onDecide={() => {}} onApply={onApply} onDiscard={() => {}} />)
    expect(screen.getByText(/not current/i)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /accept/i })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /apply verified details/i }))
    expect(onApply).toHaveBeenCalledTimes(1)
  })
})

describe('form helpers', () => {
  it('keeps items typed after the suggestion was made', () => {
    expect(mergeList('asthma; gout', 'asthma; diabetes')).toBe('asthma; diabetes; gout')
    expect(mergeList('', 'diabetes')).toBe('diabetes')
  })

  it('omits defaults and unavailable vitals from the form snapshot', () => {
    const snapshot = flatten({
      name: 'x', date_of_birth: '', age: '45', age_months: '', pregnant: '', arrival_mode: '', gender: 'unspecified', language: 'en',
      complaint: 'pain', duration_hours: '', severity: '', history: '', conditions: '', medications: '', allergies: '',
      vitals: { systolic: '120', diastolic: '', heart_rate: '', respiratory_rate: '', temperature: '', spo2: '97' }, unavailable: ['spo2'],
    })
    expect(snapshot).toEqual({ name: 'x', age: '45', complaint: 'pain', 'vitals.systolic': '120' })
  })
})
