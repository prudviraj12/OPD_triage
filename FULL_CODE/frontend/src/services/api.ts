import { useQuery, type QueryClient } from '@tanstack/react-query'
import type { Meta, Staff, VisitDetail } from '../types'

export class ApiError extends Error {
  status: number
  issues: { field: string; message: string }[]

  constructor(status: number, message: string, issues: ApiError['issues'] = []) {
    super(message)
    this.status = status
    this.issues = issues
  }
}

export async function api<T>(path: string, options: { method?: string; data?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method: options.method, signal: options.signal, credentials: 'same-origin',
      headers: options.data === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: options.data === undefined ? undefined : JSON.stringify(options.data),
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'Check your connection and try again.')
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    throw new ApiError(response.status, body?.message ?? 'Could not complete this step. Try again.', body?.issues)
  }
  return body as T
}

/** Multipart upload (audio, documents). Never sets Content-Type so the browser adds the boundary. */
export async function upload<T>(path: string, form: FormData, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api' + path, { method: 'POST', body: form, signal, credentials: 'same-origin' })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'Connection lost. Type the details.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    throw new ApiError(response.status, body?.message ?? 'Cannot read the file. Type the details.', body?.issues)
  }
  return body as T
}

// A first visit can start check-in, voice and help concurrently. Serialize cookie
// creation across same-origin tabs so they cannot overwrite each other's session.
let opening: Promise<void> | undefined
export function ensurePatientSession() {
  if (!opening) {
    const signal = AbortSignal.timeout(10000)
    const open = () => api<void>('/check-in/session', { method: 'POST', signal })
    async function establish() {
      if (navigator.locks) await navigator.locks.request('opd-patient-session', { signal }, open)
      else await open()
    }
    opening = establish().finally(() => { opening = undefined })
  }
  return opening
}

export const getStaff = () => api<Staff>('/auth/me')
export const getMeta = () => api<Meta>('/meta')
export const useMeta = () => useQuery({ queryKey: ['meta'], queryFn: getMeta, staleTime: 60000 })

export function visitChanged(cache: QueryClient, visit?: VisitDetail) {
  if (visit) cache.setQueryData(['visit', visit.id], visit)
  for (const key of ['queue', 'dashboard', 'alerts', 'analytics', 'patients', 'history', 'emergency-requests']) {
    void cache.invalidateQueries({ queryKey: [key] })
  }
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 503) {
    if (error.message.startsWith('Document scanning is unavailable')) return 'Scan unavailable. Type the details.'
    if (/speech model|setup_intake|whisper/i.test(error.message)) return 'Voice unavailable. Type the details.'
  }
  return error instanceof Error ? error.message : typeof error === 'string' ? error : 'Something went wrong. Try again.'
}

export function queryString(values: Record<string, string | number | boolean | undefined>): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  return '?' + params.toString()
}
