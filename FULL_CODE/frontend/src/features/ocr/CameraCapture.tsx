import { useText } from '../../app/language'
import { Camera, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { microphoneError } from '../../hooks/useVoiceRecorder'

/** Live camera capture to JPEG. Falls back to the device camera picker when getUserMedia is unavailable. */
export function CameraCapture({ onCapture, onClose }: { onCapture: (blob: Blob) => void; onClose: () => void }) {
  const t = useText()
  const video = useRef<HTMLVideoElement>(null)
  const [error, setError] = useState<string | null>(null)
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let closed = false
    let stream: MediaStream | undefined
    if (!navigator.mediaDevices?.getUserMedia || !window.isSecureContext) {
      setError('Live camera is unavailable here. Use “Choose file” to take or select a photo.')
      return
    }
    navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 } } })
      .then(async media => {
        if (closed) { media.getTracks().forEach(track => track.stop()); return }
        stream = media
        if (video.current) { video.current.srcObject = media; await video.current.play(); if (!closed) setReady(true) }
      })
      .catch(problem => setError(microphoneError(problem).replace('microphone', 'camera').replace('Microphone', 'Camera')
        .replace('type the details', 'choose a file')))
    return () => { closed = true; stream?.getTracks().forEach(track => track.stop()) }
  }, [])

  function capture() {
    const element = video.current
    if (!element) return
    const canvas = document.createElement('canvas')
    canvas.width = element.videoWidth
    canvas.height = element.videoHeight
    canvas.getContext('2d')?.drawImage(element, 0, 0)
    canvas.toBlob(blob => { if (blob) onCapture(blob) }, 'image/jpeg', 0.92)
  }

  return <div className="camera-capture">
    {error ? <p className="message warning" role="status">{error}</p> :
      <video ref={video} playsInline muted aria-label="Camera preview" />}
    <div className="inline-actions">
      {!error && <button type="button" className="button primary" disabled={!ready} onClick={capture}><Camera size={18} />{t("Capture photo")}</button>}
      <button type="button" className="button secondary" onClick={onClose}><X size={16} />Close camera</button>
    </div>
    <p className="hint">Place the document flat, fill the frame, and avoid shadows and glare.</p>
  </div>
}
