import type { ScanResult } from '../../services/ocrApi'

function Highlighted({ text, uncertain }: { text: string; uncertain: string[] }) {
  if (!uncertain.length) return <>{text}</>
  const flagged = new Set(uncertain)
  return <>{text.split(' ').map((word, index) => <span key={index}>{index > 0 && ' '}
    {flagged.has(word) ? <mark className="uncertain" title="Low recognition confidence">{word}</mark> : word}</span>)}</>
}

/** The original document next to the recognised text, with uncertain and unreadable parts marked. */
export function DocumentReview({ preview, kind, result }: { preview: string; kind: string; result: ScanResult }) {
  return <div className="document-review">
    <figure className="document-original">
      <figcaption>Original document</figcaption>
      {kind === 'application/pdf' ? <object data={preview} type="application/pdf" aria-label="Original PDF">
        <p className="hint">PDF preview unavailable in this browser.</p></object> : <img src={preview} alt="Uploaded document" />}
    </figure>
    <div className="document-text">
      <div className="line-label"><strong>Recognised text</strong>
        <span className="muted">{(result.latency_ms / 1000).toFixed(1)} s</span></div>
      {result.warnings.map(warning => <p key={warning} className={'message ' + (result.unreadable ? 'danger' : 'warning')} role="status">{warning}</p>)}
      {result.pages.map(page => <section key={page.index} aria-label={'Page ' + page.index}>
        <p className="hint">Page {page.index} · {page.method === 'text_layer' ? 'digital text (no OCR needed)' :
          'OCR' + (page.quality.mean_confidence != null ? ', mean confidence ' + Math.round(page.quality.mean_confidence * 100) + '%' : '')}
          {page.steps.length > 0 && page.method === 'ocr' && <> · {page.steps.slice(1).join(', ')}</>}</p>
        <ol className="ocr-lines">
          {page.lines.map((line, index) => <li key={index} className={line.unreadable ? 'unreadable' : ''}>
            <Highlighted text={line.text} uncertain={line.uncertain_words} />
            {line.unreadable && <span className="pill red">Unreadable</span>}
          </li>)}
          {!page.lines.length && <li className="unreadable">No text found on this page.</li>}
        </ol>
      </section>)}
    </div>
  </div>
}
