import { Siren } from 'lucide-react'
import { useState } from 'react'
import { QuickRegistration } from './QuickRegistration'

/** Always-visible emergency button for the nurse workspace header and intake options. */
export function EmergencyButton({ variant = 'header' }: { variant?: 'header' | 'tile' }) {
  const [open, setOpen] = useState(false)
  return <>
    <button type="button" className={variant === 'tile' ? 'intake-option emergency' : 'button danger-solid emergency-header-button'}
      onClick={() => setOpen(true)} aria-haspopup="dialog">
      <Siren size={variant === 'tile' ? 24 : 17} />
      {variant === 'tile' ? <><strong>Emergency assistance</strong><small>Alert staff now — no form</small></> : <span>Emergency</span>}
    </button>
    {open && <QuickRegistration onClose={() => setOpen(false)} />}
  </>
}
