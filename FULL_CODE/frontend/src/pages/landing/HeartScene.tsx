import { useEffect, useRef, type RefObject } from 'react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

export default function HeartScene({
  timeline,
  focus,
}: {
  timeline: RefObject<number>
  focus: RefObject<number>
}) {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const node = host.current
    if (!node) return
    let disposed = false,
      frame = 0,
      loaded = false
    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: 'low-power',
        failIfMajorPerformanceCaveat: true,
      })
    } catch {
      return
    }
    renderer.setPixelRatio(Math.min(devicePixelRatio, innerWidth < 700 ? 1.25 : 1.65))
    renderer.setClearColor(0, 0)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    node.appendChild(renderer.domElement)
    const scene = new THREE.Scene(),
      camera = new THREE.PerspectiveCamera(32, 1, 0.01, 30)
    const rig = new THREE.Group()
    scene.add(rig)
    scene.add(new THREE.HemisphereLight(0xffebdc, 0x523a42, 1.9))
    const key = new THREE.DirectionalLight(0xffefdf, 3)
    key.position.set(-3, 4, 4)
    scene.add(key)
    const rim = new THREE.DirectionalLight(0xadd8d4, 2)
    rim.position.set(4, 2, -2)
    scene.add(rim)
    let targetYaw = 0,
      pointerYaw = 0
    const point = (event: PointerEvent) => {
      targetYaw = (event.clientX / innerWidth - 0.5) * 0.18
    }
    window.addEventListener('pointermove', point, { passive: true })
    const cut = new THREE.Plane(new THREE.Vector3(0.22, -0.96, 0.13).normalize(), 3)
    renderer.localClippingEnabled = true
    const line = new THREE.MeshBasicMaterial({
      color: 0x8c3845,
      wireframe: true,
      transparent: true,
      opacity: 0,
      depthWrite: false,
    })
    const resources = new Set<THREE.Material | THREE.Texture | THREE.BufferGeometry>()
    const size = new ResizeObserver(() => {
      const { width, height } = node.getBoundingClientRect()
      renderer.setSize(width, height, false)
      camera.aspect = width / Math.max(height, 1)
      camera.updateProjectionMatrix()
    })
    size.observe(node)
    const materials: THREE.MeshStandardMaterial[] = []
    function render(now: number) {
      frame = 0
      if (!node || disposed || document.hidden || timeline.current > 2.12 || !loaded) return
      const p = Math.max(0, timeline.current),
        f = focus.current
      const breath = Math.pow(Math.max(0, Math.sin(now * 0.0054)), 12) * 0.017
      rig.scale.set(1 + breath, 1 - breath * 0.4, 1 + breath)
      pointerYaw += (targetYaw - pointerYaw) * 0.06
      key.position.x = -3 + p * 1.65
      rim.intensity = 2 + p * 0.45
      rig.rotation.set(0.05 + p * 0.15, -0.23 + p * 0.56 + f * 0.08 + pointerYaw, -0.09 + p * 0.11)
      const distance = (4.9 - 1.1 * p - 0.47 * p * p) * Math.max(1, 0.85 / camera.aspect)
      camera.position.set(0.08 * p, 0.14 * p + (f === 1 ? 0.12 : 0), distance)
      camera.lookAt(0, p * 0.23, 0)
      const dissolve = THREE.MathUtils.smoothstep(p, 1.18, 1.91)
      for (const mat of materials) mat.opacity = 1 - dissolve
      cut.constant = 2.3 - 3.2 * dissolve
      line.opacity = 0.35 * Math.sin(dissolve * Math.PI)
      renderer.render(scene, camera)
      node.dataset.ready = 'true'
      frame = requestAnimationFrame(render)
    }
    const wake = () => {
      if (!frame && !disposed) frame = requestAnimationFrame(render)
    }
    const lost = () => {
      delete node.dataset.ready
      cancelAnimationFrame(frame)
      frame = 0
      loaded = false
    }
    renderer.domElement.addEventListener('webglcontextlost', lost)
    const abort = new AbortController()
    fetch('/models/heart.glb', { signal: abort.signal })
      .then((response) => {
        if (!response.ok) throw Error()
        return response.arrayBuffer()
      })
      .then((bytes) => new GLTFLoader().parseAsync(bytes, '/'))
      .then((model) => {
        const object = model.scene
        const bounds = new THREE.Box3().setFromObject(object)
        const pivot = new THREE.Group()
        pivot.add(object)
        const centre = bounds.getCenter(new THREE.Vector3())
        object.position.sub(centre)
        pivot.scale.setScalar(2.15 / bounds.getSize(new THREE.Vector3()).y)
        const meshes: THREE.Mesh[] = []
        object.traverse((child) => {
          if (child instanceof THREE.Mesh) meshes.push(child)
        })
        for (const mesh of meshes) {
          resources.add(mesh.geometry)
          for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
            resources.add(material)
            for (const value of Object.values(material))
              if (value instanceof THREE.Texture) resources.add(value)
            if (material instanceof THREE.MeshStandardMaterial) {
              material.transparent = true
              material.clippingPlanes = [cut]
              materials.push(material)
            }
          }
          if (!disposed) mesh.add(new THREE.Mesh(mesh.geometry, line))
        }
        if (disposed) {
          resources.forEach((resource) => resource.dispose())
          return
        }
        rig.add(pivot)
        loaded = true
        wake()
      })
      .catch(() => {})
    window.addEventListener('scroll', wake, { passive: true })
    document.addEventListener('visibilitychange', wake)
    return () => {
      window.removeEventListener('pointermove', point)
      disposed = true
      abort.abort()
      cancelAnimationFrame(frame)
      size.disconnect()
      window.removeEventListener('scroll', wake)
      document.removeEventListener('visibilitychange', wake)
      renderer.domElement.removeEventListener('webglcontextlost', lost)
      resources.forEach((resource) => resource.dispose())
      line.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [timeline, focus])
  return <div className="heart-render" ref={host} aria-hidden="true" />
}
