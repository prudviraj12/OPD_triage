import { warningLabel } from '../../constants/warnings'
import { useText } from '../../app/language'
import { AlertCircle, ArrowDown, ArrowRight, ArrowUpRight, CircleCheck, ClipboardList, Clock3, LoaderCircle, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../../services/api'
import { statusLabels, type Flag, type Status } from '../../types'

const timeZone = 'Asia/Kolkata'
const dayFormat = new Intl.DateTimeFormat('en-IN', { timeZone, day: 'numeric', month: 'short', year: 'numeric' })
const timeFormat = new Intl.DateTimeFormat('en-IN', { timeZone, hour: 'numeric', minute: '2-digit' })
const longFormat = new Intl.DateTimeFormat('en-IN', { timeZone, weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
export const formatDay = (date: string) => dayFormat.format(new Date(date))
export const formatTime = (date: string) => timeFormat.format(new Date(date))
export const formatStamp = (date: string) => formatDay(date) + ' · ' + formatTime(date)
export const todayLabel = () => longFormat.format(new Date())
export const percentage = (value: number | null | undefined) => value == null ? '—' : (value * 100).toFixed(1) + '%'
export const waitingLabel = (mins: number) => mins < 60 ? mins + ' min' : Math.floor(mins / 60) + ' hr ' + (mins % 60) + ' min'
export const avatarLetters = (name: string) => name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase()

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1>{description && <div className="page-description">{description}</div>}</div>
    {actions && <div className="heading-actions">{actions}</div>}
  </div>
}

export function Panel({ title, description, action, children, className = '' }: {
  title: string; description?: ReactNode; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <div className="panel-heading">
      <div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}
    </div>
    {children}
  </section>
}

export function Loading({ label = 'Loading workspace…' }: { label?: string }) {
  const t = useText()
  return <div role="status" className="state-block"><LoaderCircle className="spin" size={21} />{t(label)}</div>
}

export function ErrorNotice({ error, retry }: { error: unknown; retry?: () => void }) {
  const t = useText()
  return <div className="message danger" role="alert">
    <AlertCircle size={18} /><span>{t(errorMessage(error))}</span>
    {retry && <button type="button" className="text-button" onClick={retry}>{t("Try again")}</button>}
  </div>
}

export function Empty({ title, description, children }: { title: string; description?: string; children?: ReactNode }) {
  return <div className="state-block empty-state">
    <div className="empty-icon"><ClipboardList size={23} /></div><strong>{title}</strong>
    {description && <span>{description}</span>}{children}
  </div>
}

const statusTone: Record<Status, string> = {
  awaiting_assessment: 'neutral', emergency_assessment_required: 'red', manual_review_required: 'purple',
  awaiting_consultation: 'blue', under_consultation: 'teal', completed: 'green',
}
const levelTone = ['', 'red', 'orange', 'yellow', 'green', 'blue']

export function StatusPill({ status, compact = false }: { status: Status; compact?: boolean }) {
  const t = useText()
  const label = compact && status === 'emergency_assessment_required' ? 'Emergency assessment' :
    compact && status === 'manual_review_required' ? 'Nurse review' : statusLabels[status]
  const Icon = status === 'completed' ? CircleCheck : status === 'emergency_assessment_required' ? TriangleAlert : Clock3
  return <span className={'pill ' + statusTone[status]}><Icon size={13} />{t(label)}</span>
}

export function LevelPill({ level, emergency = false }: { level: number | null; emergency?: boolean }) {
  const t = useText()
  const priority = level
  if (priority === null) return <span className="muted queue-pending">—</span>
  const Icon = priority === 1 ? TriangleAlert : priority === 5 ? ArrowDown : ArrowUpRight
  return <span className={'pill ' + levelTone[priority]}><Icon size={13} />{t("Level")} {priority}{emergency && ' · Alert'}</span>
}

export function FlagList({ flags }: { flags: Flag[] }) {
  const t = useText()
  return <ul className="flag-list">{flags.map(flag =>
    <li key={flag.id}>{t(warningLabel(flag.id, flag.message))}{flag.reading && <strong> · {flag.reading}</strong>}</li>,
  )}</ul>
}

export function TextLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link to={to} className="text-link">{children}<ArrowRight size={15} /></Link>
}

export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const element = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = element.current
    dialog?.showModal()
    return () => { dialog?.close() }
  }, [])
  return <dialog ref={element} className="modal" aria-labelledby="modal-title"
    onCancel={event => { event.preventDefault(); onClose() }}>
    <h2 id="modal-title">{title}</h2>
    {children}
  </dialog>
}
