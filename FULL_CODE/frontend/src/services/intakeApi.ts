import { api } from '../api'
import type { Flag, VisitDetail } from '../types'

export type Source = 'voice' | 'ocr' | 'manual' | 'history' | 'device' | 'question'
export type SourceEvidence = { source: Source; evidence: string; confidence: number | null; notes: string[] }
export type FieldOption = { value: string; display: string; sources: SourceEvidence[]; needs_review: boolean }
export type FieldRow = {
  field: string; label: string; value: string; list: boolean; options: FieldOption[]
  needs_review: boolean; confidence: number | null; sources: Source[]
  current: string | null; status: 'new' | 'matches' | 'addition' | 'conflict'; reason: string | null
}
export type HistoricalItem = {
  field: string; label: string; value: number; display: string; temporal: string; document_date?: string
} & SourceEvidence
export type SymptomMention = { key: string; label: string; state: 'present' | 'negated' | 'uncertain' | 'past' | 'family'; source: Source; evidence: string; approximate: boolean }
export type EmergencyPreview = { emergency: boolean; flags: Flag[]; rule_version: string; includes_unverified: boolean }
export type Analysis = {
  fields: FieldRow[]; historical: HistoricalItem[]; not_found: { field: string; label: string }[]
  document: { document_date?: string }; symptoms: SymptomMention[]
  statements: { kind: string; label: string; source: Source; evidence: string }[]
  emergency: EmergencyPreview; disclaimer: string
}
export type Capability = { available: boolean; reason: string | null }
export type Capabilities = {
  voice: Capability & { loaded: boolean; device: string | null; model: string }
  ocr: Capability & { languages: { code: string; label: string }[]; max_mb: number; max_pages: number }
  manual: { available: true }
}
export type Question = {
  id: string; field: string; input: 'text' | 'number' | 'duration' | 'scale' | 'choice' | 'vitals'
  text: string; text_en: string; voice?: boolean; min?: number; max?: number
  options?: { value: string; text: string }[]; quick?: string[]; none_value?: string; unknown_value?: string
}
export type QuestionSet = { emergency: EmergencyPreview; questions: Question[]; progress: { done: number; total: number }; version: string }
export type Provenance = { field: string; source: Source; status: 'accepted' | 'edited' | 'entered'; confidence?: number | null }

export const getCapabilities = () => api<Capabilities>('/intake/capabilities')
export const extract = (data: {
  sources?: { source: 'voice' | 'ocr' | 'manual'; text: string; edited?: boolean }[]
  structured?: { field: string; value: string; source: 'history' | 'device'; note?: string }[]
  current?: Record<string, string>; verified?: string[]
}) => api<Analysis>('/intake/extract', { method: 'POST', data })
export const getQuestions = (values: unknown, done: string[], language: string, signal?: AbortSignal) =>
  api<QuestionSet>('/intake/questions', { method: 'POST', data: { values, done, language }, signal })

// Returning patients
export type VerifyResult = { verification: string; basis: 'date_of_birth' | 'name_only'; expires_in: number; method: string }
export type HistoryItem = { value: string; recorded_at: string; visit_id: number }
export type PatientSummary = {
  code: string
  demographics: { name: string; date_of_birth: string | null; age: number | null; age_basis: string | null; gender: string | null; gender_recorded_at: string | null }
  history: Record<'conditions' | 'medications' | 'allergies' | 'history', HistoryItem[]>
  visits: { id: number; arrival: string; status: string; department: string | null }[]
  excluded: string[]
}
export const verifyPatient = (code: string, data: { date_of_birth?: string; name?: string; method: string }) =>
  api<VerifyResult>('/patients/' + encodeURIComponent(code) + '/verify', { method: 'POST', data })
export const patientSummary = (code: string, verification: string) =>
  api<PatientSummary>('/patients/' + encodeURIComponent(code) + '/summary', { method: 'POST', data: { verification } })
export const updateBirthDate = (code: string, verification: string, date_of_birth: string) =>
  api<{ code: string }>('/patients/' + encodeURIComponent(code) + '/demographics', { method: 'PATCH', data: { verification, date_of_birth } })

// Emergency assistance
export type EmergencyCondition = 'unable_to_speak' | 'unconscious' | 'unknown_identity' | 'no_documents' | 'alone' | 'severe_pain'
export const conditionLabels: Record<EmergencyCondition, string> = {
  unable_to_speak: 'Unable to speak', unconscious: 'Unconscious or unresponsive', unknown_identity: 'Identity unknown',
  no_documents: 'No medical documents', alone: 'No family member present', severe_pain: 'Severe pain or distress',
}
export type EmergencyRequest = {
  reference: string; source: 'patient_portal' | 'nurse'; conditions: { id: string; label: string }[]
  location: string; repeat_count: number; created_at: string; last_pressed_at: string
  first_seen_at: string | null; acknowledged_at: string | null; acknowledged_by: string | null
  resolved_at: string | null; resolution: string | null; waiting_seconds: number
  visit: { id: number; status: string; patient_code: string; name: string; identity_status: string } | null
}
export type PatientHelpStatus = {
  reference: string; created_at: string; staff_notified: boolean; staff_notified_at: string | null
  acknowledged: boolean; resolved: boolean
}
export const raiseEmergency = (data: { conditions: EmergencyCondition[]; location: string; request_key: string }) =>
  api<{ request: EmergencyRequest; created: boolean }>('/emergency/requests', { method: 'POST', data, signal: AbortSignal.timeout(10000) })
export const emergencyFeed = (includeResolved = false) =>
  api<{ items: EmergencyRequest[]; unacknowledged: number }>('/emergency/requests' + (includeResolved ? '?include_resolved=true' : ''))
export const acknowledgeEmergency = (reference: string) =>
  api<EmergencyRequest>('/emergency/requests/' + reference + '/acknowledge', { method: 'POST' })
export const resolveEmergency = (reference: string, resolution: 'linked_visit' | 'duplicate' | 'no_assistance_needed') =>
  api<EmergencyRequest>('/emergency/requests/' + reference + '/resolve', { method: 'POST', data: { resolution } })
export const registerEmergency = (reference: string, data: unknown) =>
  api<VisitDetail & { already_registered: boolean }>('/emergency/requests/' + reference + '/register', { method: 'POST', data })
export const reconcileEmergency = (reference: string, patient_code: string, verification: string) =>
  api<VisitDetail>('/emergency/requests/' + reference + '/reconcile', { method: 'POST', data: { patient_code, verification } })

// Devices
export type DeviceReading = {
  id: number; device_id: string; device_type: string; device_label: string; kind: string; value: number; unit: string
  raw_value: number; raw_unit: string; measured_at: string; age_seconds: number; fresh: boolean; synthetic: boolean; status: string
}
export const deviceReadings = () => api<{ items: DeviceReading[] }>('/devices/readings')
export const simulateDevice = (device_type: string) => api<{ items: DeviceReading[] }>('/devices/simulate', { method: 'POST', data: { device_type } })
export const reviewReading = (id: number, action: 'confirm' | 'reject') =>
  api<DeviceReading>('/devices/readings/' + id + '/review', { method: 'POST', data: { action } })
