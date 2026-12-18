import { useSyncExternalStore } from 'react'
import { terms } from '../constants/terms'

const key = 'opd.ui.language'
let saved: string | null = null
try { saved = localStorage.getItem(key) } catch { /* Storage is optional on shared devices. */ }
let current = saved === 'te' || saved === 'hi' ? saved : 'en'
document.documentElement.lang = current
const listeners = new Set<() => void>()
function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}
const snapshot = () => current

// Match known system messages only. Preserve unfamiliar clinical warnings verbatim.
const messages = new Map([
  ['The AI assistant is busy. Continue with manual entry or try again shortly.', 'Type the details or try again shortly.'],
  ['Provide a manual decision for an assessment that abstained.', 'Set triage'],
  ['A nurse decision and acknowledgement of emergency alerts are required before consultation.', 'Save decision before consultation. Acknowledge emergency alerts first.'],
  ['Some words have low recognition confidence. Check the transcript before applying it.', 'Check unclear words before use.'],
  ['Low recognition confidence. Treat every value as uncertain and check the original.', 'All readings are uncertain. Check the original.'],
  ['Model unavailable. Send to nurse now.', 'No suggestion available. Assess now.'],
])

// Only translate interface labels. Never translate patient text or change submitted values.
export function useText() {
  const language = useSyncExternalStore(subscribe, snapshot)
  return (text: string) => {
    const label = messages.get(text) ?? text
    if (language === 'en') return label
    const pair = terms.get(label.trim())
    return pair ? label.replace(label.trim(), pair[language === 'te' ? 0 : 1]) : label
  }
}

export function LanguagePicker() {
  const language = useSyncExternalStore(subscribe, snapshot)
  return <select className="ui-language" aria-label="Display language / భాష / भाषा" value={language}
    onChange={event => {
      current = event.target.value
      document.documentElement.lang = current
      try { localStorage.setItem(key, current) } catch { /* Keep the selection in memory. */ }
      listeners.forEach(listener => listener())
    }}>
    <option value="en">English</option>
    <option value="te">తెలుగు</option>
    <option value="hi">हिन्दी</option>
  </select>
}
