import { useMutation } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { ACCEPTED, MAX_MB, scanDocument } from '../services/ocrApi'
import type { FormContext } from '../services/voiceApi'

export function validateDocument(file: Blob): string | null {
  if (!ACCEPTED.includes(file.type)) return 'Choose a JPG, PNG or PDF file.'
  if (file.size > MAX_MB * 1024 * 1024) return `The file is larger than ${MAX_MB} MB.`
  if (!file.size) return 'The file is empty.'
  return null
}

/** Holds the selected document locally (preview only — never stored server-side) and runs OCR. */
export function useDocumentScanner(context?: () => FormContext) {
  const [file, setFile] = useState<{ blob: Blob; name: string } | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const scan = useMutation({ mutationFn: ({ language }: { language: string }) => scanDocument(file!.blob, file!.name, language, context?.()) })

  useEffect(() => {
    if (!file) { setPreview(null); return }
    const url = URL.createObjectURL(file.blob)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function choose(blob: Blob, name: string) {
    const invalid = validateDocument(blob)
    setProblem(invalid)
    scan.reset()
    setFile(invalid ? null : { blob, name })
  }
  function clear() { setFile(null); setProblem(null); scan.reset() }
  return { file, preview, problem, choose, clear, scan }
}
