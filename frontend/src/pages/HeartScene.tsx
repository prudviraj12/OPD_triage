import { useEffect, useRef } from 'react'

type Point = [number, number, number]
const tau = Math.PI * 2

// Latitude bands describe the ventricle. Swept tubes form the large vessels.
function geometry() {
  const bands: Point[][] = []
  for (let i = 1; i < 92; i++) {
    const u = i / 92
    const radius = Math.pow(Math.sin(Math.PI * u), 0.69) * (0.53 + u * 0.65)
    const ring: Point[] = []
    for (let j = 0; j <= 144; j++) {
      const a = (tau * j) / 144
      const groove = 1 - 0.09 * Math.pow(Math.cos(a + u * 3), 14)
      ring.push([
        radius * groove * Math.cos(a) + 0.46 * (1 - u) ** 2 - 0.16 * u,
        1.28 - u * 2.08 + 0.1 * Math.sin(a + u * 3) * radius,
        0.7 * radius * Math.sin(a),
      ])
    }
    bands.push(ring)
  }
  function vessel(path: (t: number) => Point, radius: number, n: number) {
    for (let i = 0; i <= n; i++) {
      const t = i / n
      const [x, y, z] = path(t)
      const next = path(t + 0.001)
      const angle = Math.atan2(next[1] - y, next[0] - x) + Math.PI / 2
      const ring: Point[] = []
      for (let j = 0; j <= 52; j++) {
        const a = (tau * j) / 52,
          r = radius * (1 - 0.14 * t) * (1 + 0.045 * Math.cos(a * 5))
        ring.push([
          x + r * Math.cos(a) * Math.cos(angle),
          y + r * Math.cos(a) * Math.sin(angle),
          z + r * Math.sin(a),
        ])
      }
      bands.push(ring)
    }
  }
  vessel(
    (t) => [
      -0.22 + 0.9 * t,
      -0.45 - 1.95 * t * (1 - t) - 0.32 * Math.sin(Math.PI * t) - 0.16 * t,
      -0.14 + 0.18 * Math.sin(t * Math.PI),
    ],
    0.245,
    57,
  )
  vessel((t) => [-0.25 - 0.19 * t, -0.42 - 0.65 * t, 0.22 - 0.15 * t], 0.17, 32)
  vessel(
    (t) => [
      -0.22 + 0.96 * t,
      -0.4 - 0.38 * Math.sin((t * Math.PI) / 2),
      0.38 + 0.12 * Math.sin(t * Math.PI),
    ],
    0.176,
    45,
  )
  for (let k = 0; k < 3; k++)
    vessel(
      (t) => [0.035 + k * 0.16 + (k - 1) * 0.1 * t, -1.13 - (0.28 - 0.045 * k) * t, -0.09],
      0.077,
      14,
    )
  return bands
}

// The projection and depth lighting run on the GPU in a single point draw.
const vertexSource = `
attribute vec3 point;
uniform float yaw;
uniform float scale;
uniform vec2 viewport;
varying float light;
void main() {
  float x = point.x * cos(yaw) - point.z * sin(yaw);
  float depth = point.z * cos(yaw) + point.x * sin(yaw);
  float lens = 3.8 / (3.8 - depth);
  vec2 projected = vec2(x * .98 - point.y * .18, -point.y * .98 - x * .18);
  gl_Position = vec4(vec2(-.02, -.06) + projected * scale * lens * 2.0 / viewport, 0., 1.);
  gl_PointSize = max(1., scale * .0068 * lens);
  light = clamp((depth + .8) * .45 + .22 - x * .25 - point.y * .11, 0., 1.);
}`
const fragmentSource = `
precision mediump float;
varying float light;
void main() {
  gl_FragColor = vec4(mix(vec3(.14,.39,.66),vec3(.83,.98,1.),light),.13+.76*light);
}`

export default function HeartScene() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    function initialise() {
      if (!canvas || motion.matches) return
      const gl = canvas.getContext('webgl', {
        alpha: true,
        antialias: false,
        depth: false,
        powerPreference: 'low-power',
        failIfMajorPerformanceCaveat: true,
      })
      if (!gl) return
      const program = gl.createProgram()
      if (!program) return
      for (const [type, source] of [
        [gl.VERTEX_SHADER, vertexSource],
        [gl.FRAGMENT_SHADER, fragmentSource],
      ] as const) {
        const shader = gl.createShader(type)
        if (!shader) {
          gl.deleteProgram(program)
          return
        }
        gl.shaderSource(shader, source)
        gl.compileShader(shader)
        gl.attachShader(program, shader)
        gl.deleteShader(shader)
      }
      gl.linkProgram(program)
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        gl.deleteProgram(program)
        return
      }
      gl.useProgram(program)
      const compact = canvas.clientWidth < 440
      const vertices = new Float32Array(
        geometry()
          .filter((_, i) => !compact || i % 3 !== 0)
          .flat(2),
      )
      const buffer = gl.createBuffer()
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
      gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW)
      const position = gl.getAttribLocation(program, 'point')
      gl.enableVertexAttribArray(position)
      gl.vertexAttribPointer(position, 3, gl.FLOAT, false, 0, 0)
      const yawLocation = gl.getUniformLocation(program, 'yaw')
      const viewport = gl.getUniformLocation(program, 'viewport')
      const scale = gl.getUniformLocation(program, 'scale')
      gl.enable(gl.BLEND)
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
      let frame = 0,
        visible = false,
        last = 0,
        yaw = 0,
        target = 0
      const draw = (now: number) => {
        if (!visible || document.hidden || gl.isContextLost()) return
        if (now - last >= 32 || !last) {
          last = now
          yaw += (target - yaw) * 0.12
          gl.clear(gl.COLOR_BUFFER_BIT)
          gl.uniform1f(yawLocation, -0.34 + yaw + Math.sin(now * 0.00023) * 0.09)
          gl.drawArrays(gl.POINTS, 0, vertices.length / 3)
          canvas.dataset.ready = 'true'
        }
        frame = requestAnimationFrame(draw)
      }
      const refresh = () => {
        cancelAnimationFrame(frame)
        last = 0
        draw(performance.now())
      }
      const resize = new ResizeObserver(() => {
        const ratio = Math.min(devicePixelRatio, 1.5)
        canvas.width = Math.max(1, Math.round(canvas.clientWidth * ratio))
        canvas.height = Math.max(1, Math.round(canvas.clientHeight * ratio))
        gl.viewport(0, 0, canvas.width, canvas.height)
        gl.uniform2f(viewport, canvas.width, canvas.height)
        gl.uniform1f(scale, Math.min(canvas.width * 0.36, canvas.height * 0.31))
        refresh()
      })
      resize.observe(canvas)
      const observer = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting
        refresh()
      })
      observer.observe(canvas)
      const move = (event: PointerEvent) => {
        target = (event.clientX / window.innerWidth - 0.5) * 0.55
      }
      const lost = () => {
        cancelAnimationFrame(frame)
        delete canvas.dataset.ready
      }
      canvas.addEventListener('webglcontextlost', lost)
      window.addEventListener('pointermove', move)
      document.addEventListener('visibilitychange', refresh)
      return () => {
        cancelAnimationFrame(frame)
        resize.disconnect()
        observer.disconnect()
        window.removeEventListener('pointermove', move)
        document.removeEventListener('visibilitychange', refresh)
        canvas.removeEventListener('webglcontextlost', lost)
        delete canvas.dataset.ready
        gl.deleteBuffer(buffer)
        gl.deleteProgram(program)
      }
    }
    let cleanup = initialise()
    const update = () => {
      cleanup?.()
      cleanup = initialise()
    }
    motion.addEventListener('change', update)
    return () => {
      motion.removeEventListener('change', update)
      cleanup?.()
    }
  }, [])
  return <canvas ref={ref} aria-hidden="true" />
}
