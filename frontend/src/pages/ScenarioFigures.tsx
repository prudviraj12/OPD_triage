import { useEffect, useRef } from 'react'

export default function ScenarioFigures() {
  const count = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const node = count.current
    if (!node || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    let frame = 0
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      observer.disconnect()
      const start = performance.now()
      function update(now: number) {
        const fraction = Math.min(1, (now - start) / 650)
        node!.textContent = String(Math.round(800 * (1 - (1 - fraction) ** 3)))
        if (fraction < 1) frame = requestAnimationFrame(update)
      }
      frame = requestAnimationFrame(update)
    })
    observer.observe(node)
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [])
  return (
    <div className="scenario-figures" aria-label="Figures from the hackathon problem statement">
      <div>
        <strong aria-label="Approximately 800">
          ≈
          <span ref={count} aria-hidden="true">
            800
          </span>
        </strong>
        <span>daily OPD arrivals</span>
      </div>
      <div>
        <strong>2</strong>
        <span>available doctors</span>
      </div>
      <div>
        <strong>
          &lt;1 <small>min</small>
        </strong>
        <span>for initial screening</span>
      </div>
    </div>
  )
}
