import { useCallback, useEffect, useRef, useState } from 'react'

export type RecorderState = 'idle' | 'requesting' | 'recording' | 'stopped' | 'error'
export const MAX_SECONDS = 90

const TYPES = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/webm', 'audio/mp4']

export function voiceSupport(): { supported: boolean; reason?: string } {
  if (typeof window === 'undefined') return { supported: false, reason: 'Voice input is unavailable.' }
  if (!window.isSecureContext) {
    return { supported: false, reason: 'Open this page over HTTPS or on localhost to use the microphone. Type the details if recording is unavailable.' }
  }
  if (!navigator.mediaDevices?.getUserMedia || typeof window.MediaRecorder === 'undefined') {
    return { supported: false, reason: 'This browser does not support voice recording. Type the details instead.' }
  }
  return { supported: true }
}

export function microphoneError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return 'Microphone access was blocked. Allow the microphone in the browser settings, or type the details.'
  }
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No microphone was found. Type the details instead.'
  if (name === 'NotReadableError') return 'The microphone is being used by another application. Close it, or type the details.'
  return 'The microphone could not be started. Type the details instead.'
}

/** Records audio with MediaRecorder, exposing elapsed time and a live input level for the indicator. */
export function useVoiceRecorder() {
  const [state, setState] = useState<RecorderState>('idle')
  const [seconds, setSeconds] = useState(0)
  const [level, setLevel] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [blob, setBlob] = useState<Blob | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const chunks = useRef<Blob[]>([])
  const cancelled = useRef(false)
  const timer = useRef<number | undefined>(undefined)
  const frame = useRef<number | undefined>(undefined)
  const audioContext = useRef<AudioContext | null>(null)

  const release = useCallback(() => {
    window.clearInterval(timer.current)
    if (frame.current) cancelAnimationFrame(frame.current)
    stream.current?.getTracks().forEach(track => track.stop())
    stream.current = null
    void audioContext.current?.close().catch(() => undefined)
    audioContext.current = null
    setLevel(0)
  }, [])

  useEffect(() => () => { cancelled.current = true; recorder.current?.state === 'recording' && recorder.current.stop(); release() }, [release])

  const start = useCallback(async () => {
    const support = voiceSupport()
    if (!support.supported) { setError(support.reason!); setState('error'); return }
    setError(null); setBlob(null); setSeconds(0); chunks.current = []; cancelled.current = false
    setState('requesting')
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } })
      if (cancelled.current) { media.getTracks().forEach(track => track.stop()); return }
      stream.current = media
      const mimeType = TYPES.find(type => MediaRecorder.isTypeSupported(type))
      const instance = new MediaRecorder(media, mimeType ? { mimeType } : undefined)
      recorder.current = instance
      instance.onerror = () => {
        cancelled.current = true
        release()
        setError('Recording failed. Check microphone permissions or type the details.')
        setState('error')
      }
      instance.ondataavailable = event => { if (event.data.size) chunks.current.push(event.data) }
      instance.onstop = () => {
        release()
        if (cancelled.current) { setState('idle'); return }
        if (!chunks.current.length) {
          setError('No audio was captured. Try again or type the details.')
          setState('error')
          return
        }
        setBlob(new Blob(chunks.current, { type: instance.mimeType || 'audio/webm' }))
        setState('stopped')
      }
      try {
        const context = new AudioContext()
        audioContext.current = context
        const analyser = context.createAnalyser()
        analyser.fftSize = 512
        context.createMediaStreamSource(media).connect(analyser)
        const data = new Uint8Array(analyser.fftSize)
        const tick = () => {
          analyser.getByteTimeDomainData(data)
          let sum = 0
          for (const value of data) sum += ((value - 128) / 128) ** 2
          setLevel(Math.min(1, Math.sqrt(sum / data.length) * 4))
          frame.current = requestAnimationFrame(tick)
        }
        tick()
      } catch { /* level meter is optional */ }
      instance.start(250)
      const began = Date.now()
      timer.current = window.setInterval(() => {
        const elapsed = Math.floor((Date.now() - began) / 1000)
        setSeconds(elapsed)
        if (elapsed >= MAX_SECONDS && instance.state === 'recording') instance.stop()
      }, 250)
      setState('recording')
    } catch (problem) {
      release()
      setError(microphoneError(problem))
      setState('error')
    }
  }, [release])

  const stop = useCallback(() => { if (recorder.current?.state === 'recording') recorder.current.stop() }, [])
  const cancel = useCallback(() => {
    cancelled.current = true
    if (recorder.current?.state === 'recording') recorder.current.stop()
    else { release(); setState('idle') }
    setBlob(null); setSeconds(0)
  }, [release])
  const reset = useCallback(() => { setBlob(null); setSeconds(0); setError(null); setState('idle') }, [])

  return { state, seconds, level, error, blob, start, stop, cancel, reset }
}
