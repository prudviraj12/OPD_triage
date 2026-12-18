import { useEffect, useRef, type RefObject } from 'react'

type Pt = [number, number]
const mix = (a: number, b: number, t: number) => a + (b - a) * t
const smooth = (n: number) => {
  const t = Math.max(0, Math.min(1, n))
  return t * t * (3 - 2 * t)
}
const targets: Pt[] = [
  [130, 160],
  [390, 105],
  [430, 230],
  [200, 340],
  [360, 405],
  [105, 465],
]
const gateways: Pt[] = [
  [125, 310],
  [265, 115],
  [420, 310],
]
const roleFor = [0, 1, 1, 0, 2, 2]
function station(lane: number, progress: number): Pt {
  const end = gateways[roleFor[lane]],
    t = smooth(progress - 5)
  return [mix(targets[lane][0], end[0], t), mix(targets[lane][1], end[1], t)]
}
function polygon(ctx: CanvasRenderingContext2D, points: Pt[], fill: string) {
  ctx.beginPath()
  points.forEach(([x, y], i) => {
    if (i) ctx.lineTo(x, y)
    else ctx.moveTo(x, y)
  })
  ctx.closePath()
  ctx.fillStyle = fill
  ctx.fill()
  ctx.strokeStyle = '#668277'
  ctx.lineWidth = 0.85
  ctx.stroke()
}
function ward(ctx: CanvasRenderingContext2D, x: number, y: number, lane: number) {
  const depth = 16 + (lane % 3) * 5,
    width = 29 + (lane % 2) * 6
  const a: Pt = [x - width, y],
    b: Pt = [x, y + 16],
    c: Pt = [x + width, y],
    d: Pt = [x, y - 16]
  polygon(ctx, [a, b, [b[0], b[1] + depth], [a[0], a[1] + depth]], '#a2b5a7')
  polygon(ctx, [b, c, [c[0], c[1] + depth], [b[0], b[1] + depth]], '#7f9e90')
  polygon(ctx, [a, b, c, d], '#eef1e3')
  for (let i = 1; i <= 4; i++) {
    const wx = x - width + (i * width) / 5,
      wy = y + (i * 16) / 5 + 6
    polygon(
      ctx,
      [
        [wx, wy],
        [wx + 3, wy + 1.6],
        [wx + 3, wy + 6],
        [wx, wy + 4.5],
      ],
      '#40665c',
    )
  }
  ctx.fillStyle = '#607d6e'
  ctx.fillRect(x - 5, y - 1, 10, 2)
  ctx.fillRect(x - 1, y - 5, 2, 10)
}
const places = [
  'Reception',
  'Nurse station',
  'Emergency alerts',
  'Patient queue',
  'Consultation',
  'Operations',
]
function ribbon(t: number, lane: number, p: number): Pt {
  const angle = (lane * Math.PI) / 3 + t * 1.4 + p * 0.3,
    r = 20 + 290 * t * t
  const x = 265 + Math.cos(angle) * r,
    y = 235 + Math.sin(angle) * r + 42 * Math.sin(t * 3)
  const record: Pt = [80 + t * 365, 110 + lane * 49 + Math.sin(2 * Math.PI * t + lane) * 13]
  const branch: Pt = [70 + t * 370, 245 + Math.sin(t * Math.PI * 0.83) * (lane - 2.5) * 58]
  const node = station(lane, p),
    end: Pt = [mix(262, node[0], t), mix(270, node[1], t)]
  const a = smooth(p - 2),
    b = smooth(p - 3),
    c = smooth(p - 4)
  return [
    mix(mix(mix(x, record[0], a), branch[0], b), end[0], c),
    mix(mix(mix(y, record[1], a), branch[1], b), end[1], c),
  ]
}
export default function CareAtlas({
  timeline,
  reduced,
  pathFocus,
  level,
}: {
  timeline: RefObject<number>
  reduced: boolean
  pathFocus: number
  level: number
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    let frame = 0,
      last = 0
    function draw(now: number) {
      frame = 0
      if (!canvas || !ctx || document.hidden) return
      const p = timeline.current
      if (p < 1.15) return
      if (!reduced && now - last < 32) {
        frame = requestAnimationFrame(draw)
        return
      }
      last = now
      const w = canvas.width,
        h = canvas.height,
        scale = Math.min(w / 550, h / 560)
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, w, h)
      ctx.translate(w / 2 - 270 * scale, h / 2 - 270 * scale)
      ctx.scale(scale, scale)
      const dark = p < 2.55,
        ink = dark ? '#eed4c9' : '#295f58',
        flow = dark ? '#ffc4a6' : '#0b776b'
      const time = reduced ? 0 : now * 0.0001
      if (p < 3) {
        ctx.strokeStyle = dark ? '#f4a4a5' : '#637e72'
        ctx.lineWidth = 0.8
        for (let j = 0; j < 36; j++) {
          const depth = (j / 36 + time * 0.09) % 1
          const radius = 15 + 365 * depth ** 2
          ctx.globalAlpha = (1 - smooth(p - 2)) * (0.14 + 0.48 * depth)
          ctx.beginPath()
          for (let i = 0; i <= 96; i++) {
            const a = (i / 96) * Math.PI * 2
            const r = radius * (1 + 0.052 * Math.sin(5 * a + depth * 9))
            const x = 265 + r * Math.cos(a),
              y = 235 + 42 * Math.sin(depth * 3) + r * 0.85 * Math.sin(a)
            if (i === 0) ctx.moveTo(x, y)
            else ctx.lineTo(x, y)
          }
          ctx.stroke()
        }
      }
      const map = smooth(p - 4)
      for (let lane = 0; lane < 6; lane++) {
        const selected = p > 5.6 && pathFocus === roleFor[lane]
        ctx.lineWidth = selected ? 3 : 1.25
        ctx.globalAlpha = p > 5.6 && pathFocus >= 0 && !selected ? 0.25 : 0.72
        ctx.strokeStyle = p > 3.75 && p < 4.65 && lane < 2 ? '#944b41' : ink
        ctx.beginPath()
        for (let j = 0; j <= 60; j++) {
          const [x, y] = ribbon(j / 60, lane, p)
          if (!j) ctx.moveTo(x, y)
          else ctx.lineTo(x, y)
        }
        ctx.stroke()
        for (let k = 0; k < 4; k++) {
          const [x, y] = ribbon((time + k / 4 + lane * 0.16) % 1, lane, p)
          ctx.fillStyle = flow
          ctx.globalAlpha = 0.8
          ctx.beginPath()
          ctx.arc(x, y, k === 0 ? 3.5 : 2, 0, Math.PI * 2)
          ctx.fill()
        }
        if (map > 0) {
          const [x, y] = station(lane, p)
          ctx.globalAlpha = map
          // Extruded rooms align with the same endpoints as the incoming patient paths.
          if (p > 5.6 && [2, 3, 5].includes(lane)) continue
          ward(ctx, x, y, lane)
          ctx.fillStyle = '#233f38'
          ctx.textAlign = 'center'
          ctx.font = '13px system-ui'
          ctx.fillText(
            p > 5.6 ? ['Patient', 'Nurse', 'Management'][roleFor[lane]] : places[lane],
            x,
            y + 58,
          )
        }
      }
      if (p >= 2.65 && p < 4.85) {
        const labels =
          p < 3.7
            ? ['Complaint', 'Language', 'Symptoms', 'Symptoms denied', 'History', 'Vitals']
            : [
                'Safety rules',
                'Emergency alert',
                'Nurse review',
                'Suggested level',
                'Department',
                'Nurse review',
              ]
        ctx.globalAlpha = smooth((p - 2.65) * 3) * (1 - smooth((p - 4.5) * 3))
        ctx.font = '13px monospace'
        ctx.textAlign = 'left'
        ctx.fillStyle = '#234a41'
        labels.forEach((label, i) => {
          const [x, y] = ribbon(p < 3.7 ? 0.12 : 0.76, i, p)
          ctx.fillText(label, x, y - 8)
        })
      }
      if (p > 3.75 && p < 4.8) {
        ctx.globalAlpha = smooth((p - 3.75) * 4) * (1 - smooth((p - 4.45) * 3))
        ctx.fillStyle = '#24473f'
        ctx.font = '14px system-ui'
        ctx.textAlign = 'center'
        ctx.fillText('Nurse-confirmed priority', 270, 454)
        for (let i = 1; i <= 5; i++) {
          ctx.fillStyle = i === level ? '#315d4e' : '#b6c7ba'
          ctx.beginPath()
          ctx.arc(150 + i * 40, 484, i === level ? 16 : 12, 0, Math.PI * 2)
          ctx.fill()
          ctx.fillStyle = i === level ? 'white' : '#2c4840'
          ctx.fillText(String(i), 150 + i * 40, 489)
        }
      }
      ctx.globalAlpha = 1
      if (!reduced && p < 5.99) frame = requestAnimationFrame(draw)
    }
    const wake = () => {
      if (!frame) frame = requestAnimationFrame(draw)
    }
    const resize = new ResizeObserver(() => {
      const dpr = Math.min(devicePixelRatio, 1.5)
      canvas.width = canvas.clientWidth * dpr
      canvas.height = canvas.clientHeight * dpr
      wake()
    })
    resize.observe(canvas)
    window.addEventListener('scroll', wake, { passive: true })
    document.addEventListener('visibilitychange', wake)
    wake()
    return () => {
      cancelAnimationFrame(frame)
      resize.disconnect()
      window.removeEventListener('scroll', wake)
      document.removeEventListener('visibilitychange', wake)
    }
  }, [timeline, reduced, pathFocus, level])
  return <canvas className="care-atlas" aria-hidden="true" ref={ref} />
}
