import { useText } from '../../app/language'
import { Camera, FileUp, LoaderCircle, ScanText, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ErrorNotice } from '../../components/common/ui'
import { useDocumentScanner } from '../../hooks/useDocumentScanner'
import type { Capabilities } from '../../services/intakeApi'
import type { ScanResult } from '../../services/ocrApi'
import type { FormContext } from '../../services/voiceApi'
import { CameraCapture } from './CameraCapture'
import { DocumentReview } from './DocumentReview'

export function DocumentScanner({ capability, onScanned, context }: {
  capability?: Capabilities['ocr']; onScanned: (result: ScanResult) => void; context?: () => FormContext
}) {
  const t = useText()
  const scanner = useDocumentScanner(context)
  const [consent, setConsent] = useState(false)
  const [camera, setCamera] = useState(false)
  const [language, setLanguage] = useState('eng')
  const result = scanner.scan.data
  useEffect(() => { if (result) onScanned(result) }, [result]) // eslint-disable-line react-hooks/exhaustive-deps

  if (capability && !capability.available) {
    return <p className="message warning" role="status">{t("Scan unavailable. Type the details.")} {capability.reason} Run setup_intake.bat and restart.</p>
  }
  return <div className="document-scanner">
    <label className="check-line consent">
      <input type="checkbox" checked={consent} onChange={event => {
        setConsent(event.target.checked)
        if (!event.target.checked) { setCamera(false); scanner.clear() }
      }} />
      {t("The patient agrees to the document being scanned. It is read in memory and not stored.")}
    </label>
    {!scanner.file && !camera && <div className="inline-actions">
      <label className={'button secondary' + (consent ? '' : ' disabled')} aria-disabled={!consent}>
        <FileUp size={17} />{t("Choose file (JPG, PNG, PDF)")}
        <input type="file" accept="image/jpeg,image/png,application/pdf" className="sr-only" disabled={!consent}
          onChange={event => { const file = event.target.files?.[0]; if (file) scanner.choose(file, file.name); event.target.value = '' }} />
      </label>
      <button type="button" className="button secondary" disabled={!consent} onClick={() => setCamera(true)}><Camera size={17} />{t("Use camera")}</button>
      <span className="hint">Up to {capability?.max_mb ?? 10} MB, {capability?.max_pages ?? 5} PDF pages.</span>
    </div>}
    {camera && <CameraCapture onClose={() => setCamera(false)} onCapture={blob => { setCamera(false); scanner.choose(blob, 'camera.jpg') }} />}
    {scanner.problem && <p className="message danger" role="alert">{scanner.problem}</p>}
    {scanner.file && scanner.preview && <>
      <div className="inline-actions">
        <label className="field inline-select">Document language
          <select value={language} onChange={event => setLanguage(event.target.value)}>
            {(capability?.languages ?? [{ code: 'eng', label: 'English' }]).map(option => <option key={option.code} value={option.code}>{option.label}</option>)}
          </select>
        </label>
        <button type="button" className="button primary" disabled={!consent || scanner.scan.isPending} onClick={() => scanner.scan.mutate({ language })}>
          {scanner.scan.isPending ? <LoaderCircle size={17} className="spin" /> : <ScanText size={17} />}
          {scanner.scan.isPending ? 'Reading document…' : result ? 'Scan again' : t('Read document')}</button>
        <button type="button" className="button secondary" onClick={scanner.clear}><Trash2 size={16} />{t("Remove")}</button>
      </div>
      {scanner.scan.error && <ErrorNotice error={scanner.scan.error} />}
      {result ? <DocumentReview preview={scanner.preview} kind={scanner.file.blob.type} result={result} /> :
        <figure className="document-original solo"><figcaption>Selected document</figcaption>
          {scanner.file.blob.type === 'application/pdf' ? <p className="hint">{scanner.file.name}</p> :
            <img src={scanner.preview} alt="Selected document" />}</figure>}
    </>}
  </div>
}
