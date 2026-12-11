export const vitalFields = [
  { key: 'systolic', label: 'Systolic BP', unit: 'mmHg', min: 0, max: 350, step: 1 },
  { key: 'diastolic', label: 'Diastolic BP', unit: 'mmHg', min: 0, max: 250, step: 1 },
  { key: 'heart_rate', label: 'Heart rate', unit: 'bpm', min: 0, max: 350, step: 1 },
  { key: 'respiratory_rate', label: 'Respiratory rate', unit: 'breaths/min', min: 0, max: 150, step: 1 },
  { key: 'temperature', label: 'Temperature', unit: '°C', min: 0, max: 999, step: 0.1 },
  { key: 'spo2', label: 'Oxygen saturation', unit: '%', min: 0, max: 999, step: 0.1 },
] as const

export type VitalKey = typeof vitalFields[number]['key']
export type Vitals = Record<VitalKey, number | null> & { unavailable: VitalKey[] }
export type Language = 'auto' | 'en' | 'te' | 'hi' | 'other'
export type Gender = 'female' | 'male' | 'nonbinary' | 'other' | 'unspecified'
export type Status = 'awaiting_assessment' | 'emergency_assessment_required' | 'manual_review_required' |
  'awaiting_consultation' | 'under_consultation' | 'completed'
export type Staff = { username: string; name: string; role: 'nurse' | 'observer' | 'management' }
export type Flag = { id: string; message: string; reading?: string }
export type Alert = {
  id: number; visit_id: number; patient_code: string; name: string; flags: Flag[]
  created_at: string; acknowledged_at: string | null
}
export type Intake = {
  age_months?: number | null; pregnant?: 'Y' | 'N' | 'unknown' | null; arrival_mode?: 'walk-in' | 'brought by family' | 'ambulance-referred' | null
  age: number; gender: Gender; language: Language; complaint: string
  duration_hours: number | null; severity: number | null; vitals: Vitals
  history: string; conditions: string; medications: string; allergies: string
}
export type DemoScenario = 'model_unavailable' | 'emergency_override'
export type DemoCase = {
  key: string; title: string; description: string
  data: Intake & { name: string; demo_scenario: DemoScenario | null }
}
export type Symptom = { key: string; label: string; state: 'present' | 'negated' | 'uncertain' }
export type Assessment = {
  id: number; created_at: string; status: 'abstained' | 'suggested' | 'emergency'
  priority: number | null; department: string | null; source: string
  missing: { field: string; label: string; state: 'unavailable' | 'missing' }[]
  flags: Flag[]; reasons: string[]; symptoms: Symptom[]; confirmed_symptoms: string[] | null
  audit?: Record<string,{raw:number|string|null;value:number|null;status:string}>; red_flags?:string[]; model_priority?:number
  features: string[]; language: string; nlp_mode: string; scores: { triage: number; department: number } | null
}
export type Decision = {
  id: number; action: 'approve' | 'override' | 'manual'; revision: number; priority: number
  department: string; nurse: string; reason: string; assessment_id: number | null; created_at: string
}
export type Visit = {
  id: number; patient_code: string; name: string; arrival: string; status: Status; revision: number
  priority: number | null; department: string | null; consultation_at: string | null; completed_at: string | null
}
export type VisitDetail = Visit & {
  intake: Intake; assessment: Assessment | null; alerts: Alert[]; decisions: Decision[]
}
export type QueueRow = Visit & { queue_priority: number | null; age: number; language: Language; has_open_alert: boolean; waiting_minutes: number }
export type PatientListItem = { code: string; name: string; created_at: string; visit_count: number; last_visit: string | null }
export type PatientHistory = {
  code: string; name: string; created_at: string
  visits: (VisitDetail & { reassessments: { revision: number; intake: Intake; created_at: string; assessments: Assessment[] }[] })[]
}
export type PageList<T> = { items: T[]; total: number }
export type Meta = {
  levels: Record<number, string>; statuses: Record<Status, string>; departments: string[]
  symptoms: Record<string, string>; notice: string; demo_enabled: boolean; database: string
}
export type DashboardData = {
  counts: Record<'total' | 'waiting' | 'emergency' | 'manual' | 'consultation' | 'completed' | 'assessed', number>
  queue: PageList<QueueRow>; alerts: Alert[]; open_alerts: number
  triage: Record<string, number>; departments: Record<string, number>; updated_at: string
  activity: { id: number; visit_id: number; name: string; created_at: string; label: string }[]
}
export type AnalyticsData = {
  queue_now: Partial<Record<Status, number>>
  total: number; triage: Record<string, number>; departments: Record<string, number>
  volume: { date: string; visits: number }[]
  waiting: { median_minutes: number | null; longest_minutes: number | null; visits: number }
  emergency_alerts: number; manual_reviews: number
}
export type ClassMetrics = {
  accuracy: number; precision_macro: number; recall_macro: number; f1_macro: number
  labels: (string | number)[]; confusion_matrix: number[][]
}
export type Evaluation = {
  targets: { emergency_recall: number; triage_accuracy: number; department_accuracy: number; response_ms: number }
  model_status: 'trained' | 'unavailable'; official_evaluated: boolean; configured_nlp: string
  report: {
    created_at: string
    dataset: { source: 'synthetic' | 'official'; file: string; size: number; split: Record<string, number>; duplicates_removed: number }
    metrics: {
      records: number; baseline_triage_accuracy: number; triage: ClassMetrics; department: ClassMetrics
      emergency: { reference_level_1_count: number; model_recall: number | null; rules_recall: number | null; system_recall: number | null }
      under_triage_rate: number; over_triage_rate: number; abstention_rate: number
      system_latency: { p50_ms: number; p95_ms: number }; model_latency: { p50_ms: number; p95_ms: number }
      languages: Record<string, {
        records: number; model_triage_accuracy: number; model_department_accuracy: number
        abstention_rate: number; system_emergency_recall: number | null
      }>
      rules_version: string; nlp_mode: string; latency_scope: string
    }
  } | null
}

export const statusLabels: Record<Status, string> = {
  awaiting_assessment: 'Awaiting assessment',
  emergency_assessment_required: 'Emergency assessment required',
  manual_review_required: 'Manual review required',
  awaiting_consultation: 'Awaiting consultation',
  under_consultation: 'Under consultation',
  completed: 'Completed',
}
export const languages: Record<string, string> = {
  auto: 'Detect automatically', en: 'English', te: 'Telugu', hi: 'Hindi', other: 'Other', mixed: 'Mixed language',
}
export const nlpLabels: Record<string, string> = {
  demo_lexicon: 'Multilingual demo matcher',
  local_transformers: 'Local multilingual Transformers',
  fallback_after_nlp_failure: 'Demo matcher after NLP failure',
}
export const sources: Record<string, string> = {
  emergency_rules: 'Independent emergency rules',
  manual_review: 'Manual clinical review',
  synthetic_demo_model: 'Synthetic demo classifiers',
  official_dataset_model: 'Official dataset classifiers',
}
export const notice = 'Research and hackathon prototype. Not clinically validated. All recommendations require assessment by qualified medical staff.'
