import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, PhoneCall, Siren } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { formatTime, Modal } from '../../components/ui'
import { conditionLabels, raiseEmergency, type EmergencyCondition } from '../../services/intakeApi'

/** Nurse quick registration: one tap records an emergency request. Nothing else is required. */
export function QuickRegistration({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const key = useRef(crypto.randomUUID())
  const [conditions, setConditions] = useState<EmergencyCondition[]>([])
  const [location, setLocation] = useState('')
  const send = useMutation({
    mutationFn: () => raiseEmergency({ conditions, location, request_key: key.current }),
    onSuccess: () => void cache.invalidateQueries({ queryKey: ['emergency-requests'] }),
  })
  const toggle = (item: EmergencyCondition) => setConditions(list => list.includes(item) ? list.filter(x => x !== item) : [...list, item])
  const done = send.data?.request
  return <Modal title="Emergency assistance" onClose={onClose}>
    {done ? <div className="stack-tight" role="status">
      <p className="message danger"><Siren size={18} /><span>Emergency request <strong>{done.reference}</strong> saved at {formatTime(done.created_at)}. It is on the emergency board of every signed-in nurse workspace (refreshed every 3 seconds).</span></p>
      <p className="hint">This is a request for immediate assessment, not a triage decision. Complete the intake when the patient is stable.</p>
      <div className="modal-actions">
        <button type="button" className="button secondary" onClick={onClose}>Close</button>
        <button type="button" className="button primary" onClick={() => { onClose(); navigate('/intake?emergency=' + done.reference) }}>
          Start emergency intake<ArrowRight size={17} /></button>
      </div>
    </div> : <form className="stack-tight" onSubmit={event => { event.preventDefault(); send.mutate() }}>
      <p>No registration, identity, documents or voice needed. Select anything that applies (optional).</p>
      <div className="choice-grid">{(Object.keys(conditionLabels) as EmergencyCondition[]).map(item =>
        <label key={item} className={'check-tile' + (conditions.includes(item) ? ' selected' : '')}>
          <input type="checkbox" checked={conditions.includes(item)} onChange={() => toggle(item)} />{conditionLabels[item]}</label>)}</div>
      <label className="field">Location (optional)<input value={location} onChange={event => setLocation(event.target.value)} maxLength={120} placeholder="e.g. OPD waiting area, bench 3" /></label>
      {send.error && <div className="message danger" role="alert"><PhoneCall size={18} />
        <span><strong>The request was NOT recorded.</strong> Call for help immediately using the emergency bell or phone, then try again.</span></div>}
      <div className="modal-actions">
        <button type="button" className="button secondary" onClick={onClose}>Cancel</button>
        <button className="button danger-solid" disabled={send.isPending}><Siren size={18} />{send.isPending ? 'Sending…' : 'Send emergency alert'}</button>
      </div>
    </form>}
  </Modal>
}
