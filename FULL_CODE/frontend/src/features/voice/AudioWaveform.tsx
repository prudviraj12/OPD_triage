/** Live microphone input level (functional indicator, not decoration). */
export function AudioWaveform({ level, active }: { level: number; active: boolean }) {
  const bars = 12
  return <div className="level-meter" role="meter" aria-label="Microphone input level" aria-valuemin={0} aria-valuemax={100}
    aria-valuenow={Math.round(level * 100)}>
    {Array.from({ length: bars }, (_, index) => {
      const threshold = (index + 1) / bars
      return <span key={index} className={active && level >= threshold * 0.9 ? 'on' : ''} />
    })}
  </div>
}
