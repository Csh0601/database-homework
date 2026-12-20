import { watch, onMounted, onBeforeUnmount, onScopeDispose, getCurrentScope, getCurrentInstance } from 'vue'
import { clampNumber } from '../utils/format.js'
import { prefersReducedMotion } from './useMotion.js'

const FRAME_MS = 16.667

const canUseFineMotion = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(hover: hover) and (pointer: fine)').matches &&
  !prefersReducedMotion()

const isPlainOptions = (val) =>
  Boolean(val) && typeof val === 'object' && !('value' in val)

export function useDraftingSpotlight(hostRef, overlayRef, options = {}) {
  const hasOverlayRef = !isPlainOptions(overlayRef)
  const resolvedOverlayRef = hasOverlayRef ? overlayRef : null
  const resolvedOptions = hasOverlayRef ? options : overlayRef

  const damping = clampNumber(Number(resolvedOptions?.damping ?? 0.16) || 0.16, 0.05, 0.6, 0.16)
  const fadeDamping = clampNumber(
    Number(resolvedOptions?.fadeDamping ?? damping * 0.72) || damping * 0.72,
    0.04,
    0.5,
    0.12,
  )
  const activeOpacity = clampNumber(Number(resolvedOptions?.activeOpacity ?? 1), 0, 1, 1)

  let hostEl = null
  let rect = null
  let rectDirty = true
  let ro = null
  let rafId = 0
  let lastTime = 0
  let curX = 0
  let curY = 0
  let tx = 0
  let ty = 0
  let curA = 0
  let ta = 0
  let disposed = false
  let scrollOn = false

  const markDirty = () => {
    rectDirty = true
  }

  const getOverlay = () => resolvedOverlayRef?.value || hostEl

  const ensureRect = () => {
    if (!hostEl) return null
    if (rectDirty || !rect) {
      rect = hostEl.getBoundingClientRect()
      rectDirty = false
    }
    return rect
  }

  const flush = (el) => {
    const xPx = `${curX.toFixed(1)}px`
    const yPx = `${curY.toFixed(1)}px`
    el.style.setProperty('--mx', xPx)
    el.style.setProperty('--my', yPx)
    el.style.setProperty('--spot-x', xPx)
    el.style.setProperty('--spot-y', yPx)
    el.style.setProperty('--spot-opacity', curA.toFixed(3))
  }

  const resetOverlay = (el) => {
    if (!el) return
    el.style.setProperty('--spot-opacity', '0')
  }

  const stopRaf = () => {
    if (rafId && typeof window !== 'undefined') {
      window.cancelAnimationFrame(rafId)
      rafId = 0
    }
    lastTime = 0
  }

  const tick = (now) => {
    rafId = 0
    if (disposed) return
    const overlay = getOverlay()
    if (!overlay) {
      lastTime = 0
      return
    }
    if (prefersReducedMotion()) {
      curA = 0
      ta = 0
      lastTime = 0
      resetOverlay(overlay)
      return
    }

    const dt = lastTime ? clampNumber(now - lastTime, 4, 48, FRAME_MS) : FRAME_MS
    lastTime = now
    const scale = dt / FRAME_MS
    const posAlpha = 1 - Math.pow(1 - damping, scale)
    const opacityRate = ta >= curA ? damping : fadeDamping
    const opacityAlpha = 1 - Math.pow(1 - opacityRate, scale)

    curX += (tx - curX) * posAlpha
    curY += (ty - curY) * posAlpha
    curA += (ta - curA) * opacityAlpha

    if (
      Math.abs(tx - curX) < 0.2 &&
      Math.abs(ty - curY) < 0.2 &&
      Math.abs(ta - curA) < 0.004
    ) {
      curX = tx
      curY = ty
      curA = ta
      lastTime = 0
      flush(overlay)
      return
    }

    flush(overlay)
    rafId = window.requestAnimationFrame(tick)
  }

  const wake = () => {
    if (!rafId && !disposed && typeof window !== 'undefined') {
      lastTime = 0
      rafId = window.requestAnimationFrame(tick)
    }
  }

  const onEnter = (e) => {
    if (prefersReducedMotion()) return
    rectDirty = true
    const r = ensureRect()
    if (!r) return
    tx = e.clientX - r.left
    ty = e.clientY - r.top
    if (curA < 0.01) {
      curX = tx
      curY = ty
    }
    ta = activeOpacity
    wake()
  }

  const onMove = (e) => {
    if (prefersReducedMotion()) return
    const r = ensureRect()
    if (!r) return
    tx = e.clientX - r.left
    ty = e.clientY - r.top
    ta = activeOpacity
    wake()
  }

  const onLeave = () => {
    ta = 0
    if (curA > 0.002) {
      wake()
    } else {
      curA = 0
      resetOverlay(getOverlay())
    }
  }

  const toggleHostEvents = (el, on) => {
    const fn = on ? 'addEventListener' : 'removeEventListener'
    const opt = on ? { passive: true } : undefined
    el[fn]('pointerenter', onEnter, opt)
    el[fn]('pointermove', onMove, opt)
    el[fn]('pointerleave', onLeave, opt)
    el[fn]('pointercancel', onLeave, opt)
  }

  const unbind = () => {
    stopRaf()
    curA = 0
    ta = 0
    resetOverlay(getOverlay())
    if (hostEl) {
      toggleHostEvents(hostEl, false)
      hostEl = null
    }
    if (ro) {
      ro.disconnect()
      ro = null
    }
    rect = null
    rectDirty = true
  }

  const bind = (el) => {
    if (disposed || !canUseFineMotion() || el === hostEl) return
    unbind()
    if (!el) return
    hostEl = el
    toggleHostEvents(hostEl, true)
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(markDirty)
      ro.observe(hostEl)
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

  const stopWatch = watch(() => hostRef?.value, bind)
  if (getCurrentInstance()) onMounted(() => bind(hostRef?.value))
  const stop = () => {
    stopWatch()
    cleanup()
  }
  if (getCurrentInstance()) onBeforeUnmount(stop)
  if (getCurrentScope()) onScopeDispose(stop)
  return { stop }
}
