import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { FlagList, LevelPill, StatusPill, waitingLabel } from './ui'
import { numericField } from '../../pages/nurse/Intake'

afterEach(cleanup)

describe('assessment and queue indicators', () => {
  it('keeps manual review separate from confirmed Level 5', () => {
    render(<><StatusPill status="manual_review_required" /><LevelPill level={null} /></>)
    expect(screen.getByText('Nurse review needed')).toBeTruthy()
    expect(screen.queryByText('Level 5')).toBeNull()
  })

  it('shows the independent rule priority and the measured reading', () => {
    render(<><LevelPill level={2} emergency /><FlagList flags={[{ id: 'spo2', message: 'Demo oxygen reading', reading: '88%' }]} /></>)
    expect(screen.getByText('Level 2 · Alert')).toBeTruthy()
    expect(screen.getByText(/88%/)).toBeTruthy()
  })

  it('formats a wait over one hour', () => {
    expect(waitingLabel(75)).toBe('1 hr 15 min')
  })
})

describe('intake validation', () => {
  it('preserves a missing optional reading and rejects invalid readings', () => {
    const saturation = numericField('Oxygen saturation', 0, 100)
    expect(saturation.safeParse('').success).toBe(true)
    expect(saturation.safeParse('98.5').success).toBe(true)
    expect(saturation.safeParse('100.1').success).toBe(false)
  })

  it('requires age in whole years', () => {
    const age = numericField('Age', 0, 125, true, true)
    expect(age.safeParse('').success).toBe(false)
    expect(age.safeParse('2.5').success).toBe(false)
    expect(age.safeParse('0').success).toBe(true)
  })
})

it('shows readable warnings without losing readings or extra clinical text', () => {
  render(<FlagList flags={[
    { id: 'RF_CHEST_PAIN_CARDIAC', message: 'RF_CHEST_PAIN_CARDIAC', reading: '85/55 mmHg' },
    { id: 'RF_RESP_DISTRESS', message: 'Resp distress' },
    { id: 'RF_ALTERED_SENSORIUM', message: 'Additional clinical evidence' },
  ]} />)
  expect(screen.getByText(/Chest pain, possible cardiac cause/).textContent).toContain('85/55 mmHg')
  expect(screen.getByText('Respiratory distress')).toBeTruthy()
  expect(screen.getByText('Additional clinical evidence')).toBeTruthy()
})
