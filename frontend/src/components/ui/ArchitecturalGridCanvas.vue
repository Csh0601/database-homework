<template>
  <canvas ref="canvasRef" class="arch-grid-canvas" aria-hidden="true" />
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  step: { type: Number, default: 54 },
  accentColor: { type: String, default: '#182F53' },
  brassColor: { type: String, default: '#CFAF70' },
  interactive: { type: Boolean, default: true },
})

const canvasRef = ref(null)
const PULSE_N = 4, P_STRIDE = 6
const pulses = new Float32Array(PULSE_N * P_STRIDE)
const nearBuf = new Float32Array(128)

let ctx = null, width = 0, height = 0, dpr = 1, cols = 0, rows = 0, ox = 0, oy = 0
let gridPts = new Float32Array(0)
let rafId = 0, lastTs = 0, ro = null, io = null, rect = null, rectDirty = true
let isVisible = true, isHidden = false, reducedMotion = false, finePointer = false
let ptrActive = false, ptrTx = -9999, ptrTy = -9999, ptrX = -9999, ptrY = -9999, ptrAlpha = 0

function initPulse(slot, spread) {
  const b = slot * P_STRIDE, axis = slot % 2
  const span = axis === 0 ? width : height, len = 46 + (slot * 13) % 36
  pulses[b] = axis
  pulses[b + 1] = Math.floor(Math.random() * Math.max(1, axis === 0 ? rows : cols))
  pulses[b + 2] = spread ? Math.random() * (span + len) - len : -len - Math.random() * 140
  pulses[b + 3] = 28 + (slot * 7) % 18
  pulses[b + 4] = len
  pulses[b + 5] = slot % 2
}

function rebuildGrid() {
  const canvas = canvasRef.value
  if (!canvas) return
  const host = canvas.parentElement || canvas
  width = Math.max(1, Math.floor(host.clientWidth || canvas.clientWidth || 300))
  height = Math.max(1, Math.floor(host.clientHeight || canvas.clientHeight || 150))
  dpr = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = Math.floor(width * dpr); canvas.height = Math.floor(height * dpr)
  ctx = canvas.getContext('2d', { alpha: true })
  if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  const step = Math.max(24, props.step || 54)
  cols = Math.floor(width / step) + 1; rows = Math.floor(height / step) + 1
  ox = ((width - (cols - 1) * step) * 0.5) | 0; oy = ((height - (rows - 1) * step) * 0.5) | 0
  gridPts = new Float32Array(cols * rows * 2)
  for (let r = 0, p = 0; r < rows; r++) {
    const y = oy + r * step
    for (let c = 0; c < cols; c++) { gridPts[p++] = ox + c * step; gridPts[p++] = y }
  }
  for (let i = 0; i < PULSE_N; i++) initPulse(i, true)
  rectDirty = true
}

function drawFrame(dt) {
  if (!ctx || width <= 0 || height <= 0) return
  const step = Math.max(24, props.step || 54)
  ctx.clearRect(0, 0, width, height)

  const targetA = props.interactive && finePointer && !reducedMotion && ptrActive ? 1 : 0
  ptrAlpha += (targetA - ptrAlpha) * 0.16
  if (ptrAlpha > 0.005) { ptrX += (ptrTx - ptrX) * 0.2; ptrY += (ptrTy - ptrY) * 0.2 } else { ptrAlpha = 0 }

  ctx.beginPath()
  for (let c = 0; c < cols; c++) { const x = ox + c * step + 0.5; ctx.moveTo(x, 0); ctx.lineTo(x, height) }
  for (let r = 0; r < rows; r++) { const y = oy + r * step + 0.5; ctx.moveTo(0, y); ctx.lineTo(width, y) }
  ctx.strokeStyle = 'rgba(226, 232, 240, 0.055)'; ctx.lineWidth = 1; ctx.stroke()

  const rad = step * 2.5, radSq = rad * rad, nearSq = (step * 1.15) ** 2, hasPtr = ptrAlpha > 0.01
  const cMin = hasPtr ? Math.max(0, Math.floor((ptrX - rad - ox) / step)) : 1
  const cMax = hasPtr ? Math.min(cols - 1, Math.ceil((ptrX + rad - ox) / step)) : 0
  const rMin = hasPtr ? Math.max(0, Math.floor((ptrY - rad - oy) / step)) : 1
  const rMax = hasPtr ? Math.min(rows - 1, Math.ceil((ptrY + rad - oy) / step)) : 0
  ctx.beginPath()
  for (let r = 0; r < rows; r++) {
    const inR = hasPtr && r >= rMin && r <= rMax
    for (let c = 0; c < cols; c++) {
      if (inR && c >= cMin && c <= cMax) continue
      const idx = (r * cols + c) * 2
      ctx.rect(gridPts[idx] - 0.75, gridPts[idx + 1] - 0.75, 1.5, 1.5)
    }
  }
  ctx.fillStyle = 'rgba(226, 232, 240, 0.15)'; ctx.fill()

  if (hasPtr && cMin <= cMax && rMin <= rMax) {
    let nearLen = 0
    ctx.beginPath()
    for (let r = rMin; r <= rMax; r++) {
      for (let c = cMin; c <= cMax; c++) {
        const idx = (r * cols + c) * 2, bx = gridPts[idx], by = gridPts[idx + 1]
        const dx = bx - ptrX, dy = by - ptrY, d2 = dx * dx + dy * dy
        if (d2 >= radSq) { ctx.moveTo(bx - 1, by); ctx.lineTo(bx + 1, by); continue }
        const dist = Math.sqrt(d2) || 1, fall = 1 - dist / rad
        const disp = Math.min(6, fall * fall * 6 * ptrAlpha)
        const px = bx + (dx / dist) * disp, py = by + (dy / dist) * disp
        if (d2 < nearSq && nearLen + 2 <= nearBuf.length) {
          nearBuf[nearLen++] = px; nearBuf[nearLen++] = py
        } else {
          ctx.moveTo(px - 2.5, py); ctx.lineTo(px + 2.5, py); ctx.moveTo(px, py - 2.5); ctx.lineTo(px, py + 2.5)
        }
      }
    }
    ctx.strokeStyle = `rgba(241, 245, 249, ${(0.34 * ptrAlpha).toFixed(3)})`; ctx.lineWidth = 1; ctx.stroke()
    if (nearLen > 0) {
      ctx.beginPath()
      for (let i = 0; i < nearLen; i += 2) {
        const px = nearBuf[i], py = nearBuf[i + 1]
        ctx.moveTo(px - 3.5, py); ctx.lineTo(px + 3.5, py); ctx.moveTo(px, py - 3.5); ctx.lineTo(px, py + 3.5)
      }
      ctx.strokeStyle = props.brassColor; ctx.globalAlpha = 0.62 * ptrAlpha; ctx.lineWidth = 1; ctx.stroke(); ctx.globalAlpha = 1
    }
  }

  for (let colorIdx = 0; colorIdx < 2; colorIdx++) {
    ctx.beginPath()
    for (let i = 0; i < PULSE_N; i++) {
      const b = i * P_STRIDE
      if (pulses[b + 5] !== colorIdx) continue
      const axis = pulses[b], span = axis === 0 ? width : height
      if (dt > 0) { pulses[b + 2] += pulses[b + 3] * dt; if (pulses[b + 2] > span + 80) initPulse(i, false) }
      const pos = pulses[b + 2], len = pulses[b + 4]
      if (pos + len < 0 || pos > span) continue
      const p0 = Math.max(0, pos), p1 = Math.min(span, pos + len)
      if (axis === 0) { const y = oy + pulses[b + 1] * step + 0.5; ctx.moveTo(p0, y); ctx.lineTo(p1, y) }
      else { const x = ox + pulses[b + 1] * step + 0.5; ctx.moveTo(x, p0); ctx.lineTo(x, p1) }
    }
    ctx.strokeStyle = colorIdx === 0 ? props.accentColor : props.brassColor
    ctx.globalAlpha = 0.52; ctx.lineWidth = 1.25; ctx.stroke()
  }
  ctx.globalAlpha = 1
}

const stopLoop = () => { if (rafId) { window.cancelAnimationFrame(rafId); rafId = 0 } }
const startLoop = () => {
  if (rafId || reducedMotion || !isVisible || isHidden) return
  lastTs = performance.now()
  const stepFrame = (now) => {
    rafId = 0
    if (!isVisible || isHidden || reducedMotion) return
    const dt = Math.min(0.05, Math.max(0, (now - lastTs) / 1000))
    lastTs = now; drawFrame(dt)
    rafId = window.requestAnimationFrame(stepFrame)
  }
  rafId = window.requestAnimationFrame(stepFrame)
}

const markRectDirty = () => { rectDirty = true }
const onPointerMove = (e) => {
  if (!props.interactive || !finePointer || reducedMotion || !canvasRef.value) return
  if (rectDirty || !rect) { rect = canvasRef.value.getBoundingClientRect(); rectDirty = false }
  const x = e.clientX - rect.left, y = e.clientY - rect.top
  if (x >= -120 && y >= -120 && x <= rect.width + 120 && y <= rect.height + 120) {
    if (!ptrActive && ptrAlpha < 0.01) { ptrX = x; ptrY = y }
    ptrTx = x; ptrTy = y; ptrActive = true
  } else { ptrActive = false }
}
const onPointerLeave = () => { ptrActive = false }
const onVisibility = () => { isHidden = document.hidden; isHidden ? stopLoop() : startLoop() }

watch(() => props.step, () => { rebuildGrid(); if (reducedMotion) drawFrame(0) })

onMounted(() => {
  if (typeof window === 'undefined') return
  reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  finePointer = window.matchMedia?.('(hover: hover) and (pointer: fine)').matches ?? false
  isHidden = document.hidden
  rebuildGrid(); drawFrame(0)
  const canvas = canvasRef.value
  if (canvas && typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => { rebuildGrid(); drawFrame(0) })
    ro.observe(canvas.parentElement || canvas)
  }
  if (canvas && typeof IntersectionObserver !== 'undefined') {
    io = new IntersectionObserver((es) => { isVisible = Boolean(es[0]?.isIntersecting); isVisible ? startLoop() : stopLoop() }, { threshold: 0.01 })
    io.observe(canvas)
  }
  document.addEventListener('visibilitychange', onVisibility)
  if (finePointer && !reducedMotion) {
    window.addEventListener('pointermove', onPointerMove, { passive: true })
    document.addEventListener('pointerleave', onPointerLeave, { passive: true })
    window.addEventListener('scroll', markRectDirty, { passive: true, capture: true })
  }
  if (!reducedMotion) startLoop()
})

onBeforeUnmount(() => {
  stopLoop()
  ro?.disconnect(); ro = null
  io?.disconnect(); io = null
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('pointermove', onPointerMove)
  document.removeEventListener('pointerleave', onPointerLeave)
  window.removeEventListener('scroll', markRectDirty, { capture: true })
  ctx = null; rect = null
})
</script>

<style scoped>
.arch-grid-canvas {
  position: absolute; inset: 0; width: 100%; height: 100%;
  display: block; pointer-events: none; contain: strict;
}
</style>
