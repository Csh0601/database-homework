import { watch, onMounted, onBeforeUnmount, onScopeDispose, getCurrentScope, getCurrentInstance } from 'vue'
import { clampNumber } from '../utils/format.js'
import { prefersReducedMotion } from './useMotion.js'

const FRAME_MS = 16.667
const REST_GLARE_ANGLE = 118

const canUseFineMotion = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(hover: hover) and (pointer: fine)').matches &&
  !prefersReducedMotion()

export function usePrecisionTilt(cardRef, options = {}) {
  const maxDeg = clampNumber(Number(options.maxDeg ?? 2.2) || 0, 0, 3.2, 0)
  const perspective = Math.max(600, Number(options.perspective ?? 1100) || 1100)
  const damping = clampNumber(Number(options.damping ?? 0.16) || 0.16, 0.05, 0.5, 0.16)
  const returnDamping = clampNumber(
    Number(options.returnDamping ?? Math.max(0.08, damping * 0.72)) || 0.11,
    0.04,
    0.45,
    0.11,
  )
  const glareMaxOpacity = clampNumber(Number(options.glareMaxOpacity ?? 1), 0, 1, 1)

  let el = null
  let rect = null
  let rectDirty = true
  let ro = null
  let rafId = 0
  let lastTime = 0
  let hovered = false
  let disposed = false
  let scrollOn = false

  let curRx = 0
  let curRy = 0
  let tRx = 0
  let tRy = 0
  let curGx = 50
  let curGy = 50
  let tGx = 50
  let tGy = 50
  let curGa = 0
  let tGa = 0
  let curAngle = REST_GLARE_ANGLE
  let tAngle = REST_GLARE_ANGLE

  const markDirty = () => {
    rectDirty = true
  }

  const flushGlare = (node) => {
    const gx = `${curGx.toFixed(1)}%`
    const gy = `${curGy.toFixed(1)}%`
    node.style.setProperty('--gx', gx)
    node.style.setProperty('--gy', gy)
    node.style.setProperty('--glare-x', gx)
    node.style.setProperty('--glare-y', gy)
    node.style.setProperty('--tilt-glare-opacity', curGa.toFixed(3))
    node.style.setProperty('--glare-angle', `${curAngle.toFixed(1)}deg`)
  }

  const clearStyle = (node) => {
    if (!node) return
    node.style.transform = ''
    node.style.willChange = ''
    node.style.setProperty('--tilt-glare-opacity', '0')
  }

  const stopRaf = () => {
    if (rafId && typeof window !== 'undefined') {
      window.cancelAnimationFrame(rafId)
      rafId = 0
    }
    lastTime = 0
  }

  const ensureRect = () => {
    if (!el) return null
    if (rectDirty || !rect) {
      rect = el.getBoundingClientRect()
      rectDirty = false
    }
    return rect
  }

  const tick = (now) => {
    rafId = 0
    if (disposed || !el) {
      lastTime = 0
      return
    }
    if (prefersReducedMotion()) {
      hovered = false
      curRx = 0
      curRy = 0
      curGa = 0
      curGx = 50
      curGy = 50
      curAngle = REST_GLARE_ANGLE
      lastTime = 0
      flushGlare(el)
      clearStyle(el)
      return
    }

    const dt = lastTime ? clampNumber(now - lastTime, 4, 48, FRAME_MS) : FRAME_MS
    lastTime = now
    const scale = dt / FRAME_MS
    const activeRate = hovered ? damping : returnDamping
    const alpha = 1 - Math.pow(1 - activeRate, scale)
    const glareAlpha = 1 - Math.pow(1 - (tGa >= curGa ? damping : returnDamping), scale)

    curRx += (tRx - curRx) * alpha
    curRy += (tRy - curRy) * alpha
    curGx += (tGx - curGx) * alpha
    curGy += (tGy - curGy) * alpha
    curGa += (tGa - curGa) * glareAlpha
    curAngle += (tAngle - curAngle) * alpha

    flushGlare(el)

    if (!hovered && Math.abs(curRx) < 0.008 && Math.abs(curRy) < 0.008 && curGa < 0.004) {
      curRx = 0
      curRy = 0
      curGa = 0
      curGx = 50
      curGy = 50
      curAngle = REST_GLARE_ANGLE
      lastTime = 0
      flushGlare(el)
      clearStyle(el)
      return
    }

    el.style.transform = `perspective(${perspective}px) rotateX(${curRx.toFixed(3)}deg) rotateY(${curRy.toFixed(3)}deg)`

    if (
      hovered &&
      Math.abs(tRx - curRx) < 0.005 &&
      Math.abs(tRy - curRy) < 0.005 &&
      Math.abs(tGx - curGx) < 0.15 &&
      Math.abs(tGy - curGy) < 0.15 &&
      Math.abs(tGa - curGa) < 0.004 &&
      Math.abs(tAngle - curAngle) < 0.15
    ) {
      lastTime = 0
      return
    }

    rafId = window.requestAnimationFrame(tick)
  }

  const wake = () => {
    if (!rafId && !disposed && typeof window !== 'undefined') {
      lastTime = 0
      rafId = window.requestAnimationFrame(tick)
    }
  }

  const updateTarget = (e) => {
    const r = ensureRect()
    if (!r || r.width <= 0 || r.height <= 0) return
    const nx = clampNumber((e.clientX - r.left) / r.width, 0, 1, 0.5)
    const ny = clampNumber((e.clientY - r.top) / r.height, 0, 1, 0.5)
    const dx = nx - 0.5
    const dy = ny - 0.5
    tRx = -dy * 2 * maxDeg
    tRy = dx * 2 * maxDeg
    tGx = nx * 100
    tGy = ny * 100
    tGa = glareMaxOpacity
    tAngle = REST_GLARE_ANGLE + dx * 28 - dy * 12
  }

  const onEnter = (e) => {
    if (!el || prefersReducedMotion()) return
    rectDirty = true
    hovered = true
    el.style.willChange = 'transform'
    updateTarget(e)
    if (curGa < 0.01) {
      curGx = tGx
      curGy = tGy
      curAngle = tAngle
    }
    wake()
  }

  const onMove = (e) => {
    if (!el || prefersReducedMotion()) return
    hovered = true
    updateTarget(e)
    wake()
  }

  const onLeave = () => {
    hovered = false
    tRx = 0
    tRy = 0
    tGx = 50
    tGy = 50
    tGa = 0
    tAngle = REST_GLARE_ANGLE
    wake()
  }

  const toggleEvents = (node, on) => {
    const fn = on ? 'addEventListener' : 'removeEventListener'
    const opt = on ? { passive: true } : undefined
    node[fn]('pointerenter', onEnter, opt)
    node[fn]('pointermove', onMove, opt)
    node[fn]('pointerleave', onLeave, opt)
    node[fn]('pointercancel', onLeave, opt)
  }

  const unbind = () => {
    stopRaf()
    hovered = false
    curRx = 0
    curRy = 0
    tRx = 0
    tRy = 0
    curGa = 0
    tGa = 0
    if (el) {
      toggleEvents(el, false)
      clearStyle(el)
      el = null
    }
    if (ro) {
      ro.disconnect()
      ro = null
    }
    rect = null
    rectDirty = true
  }

  const bind = (node) => {
    if (disposed || maxDeg <= 0 || !canUseFineMotion() || node === el) return
    unbind()
    if (!node) return
    el = node
    toggleEvents(el, true)
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(markDirty)
      ro.observe(el)
    }
    if (!scrollOn) {
      window.addEventListener('scroll', markDirty, { passive: true, capture: true })
      scrollOn = true
    }
  }

  const cleanup = () => {
    if (disposed) return
    disposed = true
    unbind()
    if (scrollOn) {
      window.removeEventListener('scroll', markDirty, { capture: true })
      scrollOn = false
    }
  }

  const stopWatch = watch(() => cardRef?.value, bind)
  if (getCurrentInstance()) onMounted(() => bind(cardRef?.value))
  const stop = () => {
    stopWatch()
    cleanup()
  }
  if (getCurrentInstance()) onBeforeUnmount(stop)
  if (getCurrentScope()) onScopeDispose(stop)
  return { stop }
}
