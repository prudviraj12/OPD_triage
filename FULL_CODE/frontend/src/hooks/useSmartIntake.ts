import { useCallback, useState } from 'react'
import type { Analysis, FieldRow, Provenance, Source } from '../services/intakeApi'

export type Decision = { action: 'accept' | 'reject' | 'edit'; value: string }
export type Suggestions = { origin: Source; analysis: Analysis; decisions: Record<string, Decision> }

/** Tracks AI suggestions, the nurse's decision per field, and provenance for the saved intake. */
export function useSmartIntake() {
  const [suggestions, setSuggestions] = useState<Suggestions | null>(null)
  const [provenance, setProvenance] = useState<Record<string, Provenance>>({})

  const load = useCallback((origin: Source, analysis: Analysis) => {
    const decisions: Record<string, Decision> = {}
    for (const row of analysis.fields) {
      // Nothing is pre-accepted. Rows that already match need no action.
      if (row.status !== 'matches') decisions[row.field] = { action: 'reject', value: row.value }
    }
    setSuggestions({ origin, analysis, decisions })
  }, [])

  const decide = useCallback((field: string, decision: Decision) => {
    setSuggestions(current => current && { ...current, decisions: { ...current.decisions, [field]: decision } })
  }, [])

  const record = useCallback((field: string, source: Source, status: Provenance['status'], confidence?: number | null) => {
    setProvenance(current => ({ ...current, [field]: { field, source, status, confidence: confidence ?? null } }))
  }, [])

  /** Returns the values the nurse verified and records their provenance. */
  const verified = useCallback((rows: FieldRow[], decisions: Record<string, Decision>, origin: Source) => {
    const applied: Record<string, string> = {}
    for (const row of rows) {
      const decision = decisions[row.field]
      if (!decision || decision.action === 'reject' || !decision.value.trim()) continue
      applied[row.field] = decision.value.trim()
      const edited = decision.action === 'edit' && decision.value.trim() !== row.value
      const source = (row.sources[0] ?? origin) as Source
      record(row.field, source, edited ? 'edited' : 'accepted', edited ? null : row.confidence)
    }
    return applied
  }, [record])

  return { suggestions, setSuggestions, load, decide, verified, provenance, record, clear: () => setSuggestions(null) }
}
