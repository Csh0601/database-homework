<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { ChevronLeft, ChevronRight, ZoomIn } from 'lucide-vue-next'
import { SZU_CAMPUS_PHOTOS } from '../../utils/szuCampusPhotos'
import { prefersReducedMotion } from '../../composables/useMotion'

const SVG_W = 640
const SVG_H = 500
const CX = 387.6
const CY = 198.1
const R0 = 22.0
const B = 0.168
const PHI0 = -0.32
const THETA_END = 5.15 * Math.PI
const PHOTO_SPAN = 3.35 * Math.PI
const CHAMBER_COUNT = 12
const D_THETA = PHOTO_SPAN / CHAMBER_COUNT
const THETA_PHOTO_START = THETA_END - PHOTO_SPAN
const INNER_CHAMBER_COUNT = 8

const ORDERED_PHOTO_IDS = [
  'szu-10',
  'szu-09',
  'szu-08',
  'szu-07',
  'szu-04',
  'szu-11',
  'szu-06',
  'szu-02',
  'szu-05',
  'szu-12',
  'szu-01',
  'szu-03',
]

const orderedPhotos = ORDERED_PHOTO_IDS.map(
  (id) => SZU_CAMPUS_PHOTOS.find((p) => p.id === id) || SZU_CAMPUS_PHOTOS[0],
)

const spiralRadius = (theta) => R0 * Math.exp(B * theta)
const innerWallRadius = (theta) => {
  const prevTurn = theta - 2 * Math.PI
  return prevTurn > 0 ? R0 * Math.exp(B * prevTurn) : 5.5
}
const polarPoint = (r, theta) => {
  const ang = theta + PHI0
  return { x: CX + r * Math.cos(ang), y: CY + r * Math.sin(ang) }
}
const fmt = (n) => Number(n).toFixed(2)

function buildChamberGeometry(t0, t1, arcSteps = 14) {
  const ptsSample = []
  const outerPts = []
  const innerPts = []

  for (let i = 0; i <= arcSteps; i += 1) {
    const th = t0 + ((t1 - t0) * i) / arcSteps
    const pOut = polarPoint(spiralRadius(th), th)
    const pIn = polarPoint(innerWallRadius(th), th)
    outerPts.push(pOut)
    innerPts.push(pIn)
    ptsSample.push(pOut, pIn)
  }

  const rMid0 = Math.sqrt(innerWallRadius(t0) * spiralRadius(t0))
  const rMid1 = Math.sqrt(innerWallRadius(t1) * spiralRadius(t1))
  const ctrl0 = polarPoint(rMid0 * 1.02, t0 - 0.13)
  const ctrl1 = polarPoint(rMid1 * 1.02, t1 - 0.13)
  ptsSample.push(ctrl0, ctrl1)

  const cmds = [`M ${fmt(outerPts[0].x)} ${fmt(outerPts[0].y)}`]
  for (let i = 1; i < outerPts.length; i += 1) {
    cmds.push(`L ${fmt(outerPts[i].x)} ${fmt(outerPts[i].y)}`)
  }
  const lastIn = innerPts[innerPts.length - 1]
  cmds.push(`Q ${fmt(ctrl1.x)} ${fmt(ctrl1.y)} ${fmt(lastIn.x)} ${fmt(lastIn.y)}`)
  for (let i = innerPts.length - 2; i >= 0; i -= 1) {
    cmds.push(`L ${fmt(innerPts[i].x)} ${fmt(innerPts[i].y)}`)
  }
  cmds.push(`Q ${fmt(ctrl0.x)} ${fmt(ctrl0.y)} ${fmt(outerPts[0].x)} ${fmt(outerPts[0].y)}`, 'Z')

  let minX = Infinity
  let maxX = -Infinity
  let minY = Infinity
  let maxY = -Infinity
  for (const p of ptsSample) {
    if (p.x < minX) minX = p.x
    if (p.x > maxX) maxX = p.x
    if (p.y < minY) minY = p.y
    if (p.y > maxY) maxY = p.y
  }

  const midTheta = (t0 + t1) / 2
  const midAngle = midTheta + PHI0
  const centerPt = polarPoint((innerWallRadius(midTheta) + spiralRadius(midTheta)) / 2, midTheta)
  const pad = 6

  return {
    pathD: cmds.join(' '),
    bbox: {
      x: Number((minX - pad).toFixed(2)),
      y: Number((minY - pad).toFixed(2)),
      w: Number((maxX - minX + pad * 2).toFixed(2)),
      h: Number((maxY - minY + pad * 2).toFixed(2)),
    },
    centerPt,
    cutDx: Number((Math.cos(midAngle) * 3.2).toFixed(2)),
    cutDy: Number((Math.sin(midAngle) * 3.2).toFixed(2)),
    hoverDx: Number((Math.cos(midAngle) * 10.2).toFixed(2)),
    hoverDy: Number((Math.sin(midAngle) * 10.2).toFixed(2)),
  }
}

const photoChambers = orderedPhotos.map((photo, idx) => {
  const t0 = THETA_PHOTO_START + idx * D_THETA
  return {
    idx,
    stepNum: String(idx + 1).padStart(2, '0'),
    clipId: `szu-conch-clip-${idx + 1}`,
    photo,
    ...buildChamberGeometry(t0, t0 + D_THETA, 16),
  }
})

const innerGoldChambers = Array.from({ length: INNER_CHAMBER_COUNT }, (_, idx) => {
  const dt = THETA_PHOTO_START / INNER_CHAMBER_COUNT
  const geom = buildChamberGeometry(idx * dt, (idx + 1) * dt, 10)
  return {
    key: `inner-${idx}`,
    idx,
    opacity: Number((0.18 + (idx / INNER_CHAMBER_COUNT) * 0.34).toFixed(2)),
    pathD: geom.pathD,
  }
})

const spiralSpinePathD = (() => {
  const totalSteps = 180
  const cmds = []
  for (let i = 0; i <= totalSteps; i += 1) {
    const th = (THETA_END * i) / totalSteps
    const p = polarPoint(spiralRadius(th) + 4.8, th)
    cmds.push(`${i === 0 ? 'M' : 'L'} ${fmt(p.x)} ${fmt(p.y)}`)
  }
  return cmds.join(' ')
})()

const isUnfurled = ref(false)
const isSettled = ref(false)
const isReplaying = ref(false)
const activeChamberIdx = ref(CHAMBER_COUNT - 1)
const hoveredChamberIdx = ref(-1)

const lightboxOpen = ref(false)
const lightboxIdx = ref(CHAMBER_COUNT - 1)
const lightboxImgLoaded = ref(false)
const lightboxCloseBtnRef = ref(null)
const filmstripRef = ref(null)

let lastFocusedElement = null
let savedBodyOverflow = ''
let hasBodyScrollLock = false
let lightboxTouchStartX = null
let lightboxTouchStartY = null

const preloadedImageCache = new Map()
let unfurlTimer = null
let settleTimer = null
let replayTimer = null

function preloadPhotoByIndex(idx) {
  if (typeof window === 'undefined' || typeof Image === 'undefined') return
  const src = photoChambers[idx]?.photo?.src
  if (!src || preloadedImageCache.has(src)) return
  const img = new Image()
  img.decoding = 'async'
  img.src = src
  preloadedImageCache.set(src, img)
}

function preloadAdjacentPhotos(centerIdx) {
  for (const offset of [0, 1, -1, 2, -2]) {
    preloadPhotoByIndex((centerIdx + offset + CHAMBER_COUNT) % CHAMBER_COUNT)
  }
}

const focusedChamber = computed(() => {
  const targetIdx = hoveredChamberIdx.value >= 0 ? hoveredChamberIdx.value : activeChamberIdx.value
  return photoChambers[targetIdx] || photoChambers[CHAMBER_COUNT - 1]
})

const lightboxChamber = computed(
  () => photoChambers[lightboxIdx.value] || photoChambers[CHAMBER_COUNT - 1],
)

function syncLightboxLoadState(idx) {
  const src = photoChambers[idx]?.photo?.src
  const cached = src ? preloadedImageCache.get(src) : null
  lightboxImgLoaded.value = Boolean(cached && cached.complete && cached.naturalWidth > 0)
}

function chamberStyle(chamber) {
  const isFocused =
    hoveredChamberIdx.value === chamber.idx ||
    (hoveredChamberIdx.value < 0 && activeChamberIdx.value === chamber.idx)
  return {
    '--stagger-ms': `${chamber.idx * 34}ms`,
    '--tx': `${isFocused ? chamber.hoverDx : chamber.cutDx}px`,
    '--ty': `${isFocused ? chamber.hoverDy : chamber.cutDy}px`,
    '--origin-x': `${CX}px`,
    '--origin-y': `${CY}px`,
    '--piece-cx': `${fmt(chamber.centerPt.x)}px`,
    '--piece-cy': `${fmt(chamber.centerPt.y)}px`,
  }
}

function handleChamberHover(idx) {
  hoveredChamberIdx.value = idx
  preloadPhotoByIndex(idx)
}

function triggerSpiralUnfurl() {
  if (prefersReducedMotion()) {
    isUnfurled.value = true
    isSettled.value = true
    return
  }
  if (isReplaying.value) return
  isReplaying.value = true
  isSettled.value = false
  isUnfurled.value = false

  if (unfurlTimer) clearTimeout(unfurlTimer)
  if (settleTimer) clearTimeout(settleTimer)
  if (replayTimer) clearTimeout(replayTimer)

  unfurlTimer = setTimeout(() => {
    isUnfurled.value = true
    unfurlTimer = null
  }, 120)

  settleTimer = setTimeout(() => {
    isSettled.value = true
    settleTimer = null
  }, 840)

  replayTimer = setTimeout(() => {
    isReplaying.value = false
    replayTimer = null
  }, 860)
}

function lockBodyScroll() {
  if (typeof document === 'undefined' || hasBodyScrollLock) return
  savedBodyOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  hasBodyScrollLock = true
}

function unlockBodyScroll() {
  if (typeof document === 'undefined' || !hasBodyScrollLock) return
  document.body.style.overflow = savedBodyOverflow
  hasBodyScrollLock = false
}

function scrollActiveThumbIntoView() {
  nextTick(() => {
    filmstripRef.value
      ?.querySelector('[aria-current="true"]')
      ?.scrollIntoView({ inline: 'nearest', block: 'nearest' })
  })
}

function openPhotoLightbox(idx) {
  const safeIdx =
    typeof idx === 'number' && idx >= 0 && idx < CHAMBER_COUNT ? idx : focusedChamber.value.idx
  activeChamberIdx.value = safeIdx
  lightboxIdx.value = safeIdx
  syncLightboxLoadState(safeIdx)
  preloadAdjacentPhotos(safeIdx)
  isUnfurled.value = true
  isSettled.value = true
  if (typeof document !== 'undefined') lastFocusedElement = document.activeElement
  lightboxOpen.value = true
  lockBodyScroll()
  nextTick(() => {
    lightboxCloseBtnRef.value?.focus({ preventScroll: true })
    scrollActiveThumbIntoView()
  })
}

function resetLightboxTouch() {
  lightboxTouchStartX = null
  lightboxTouchStartY = null
}

function handleLightboxTouchStart(e) {
  if (!lightboxOpen.value || e.touches?.length !== 1) {
    resetLightboxTouch()
    return
  }
  lightboxTouchStartX = e.touches[0].clientX
  lightboxTouchStartY = e.touches[0].clientY
}

function handleLightboxTouchEnd(e) {
  if (!lightboxOpen.value || lightboxTouchStartX === null || lightboxTouchStartY === null) {
    resetLightboxTouch()
    return
  }
  const touch = e.changedTouches?.[0]
  if (!touch) {
    resetLightboxTouch()
    return
  }
  const dx = touch.clientX - lightboxTouchStartX
  const dy = touch.clientY - lightboxTouchStartY
  resetLightboxTouch()
  if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy)) {
    stepLightbox(dx < 0 ? 1 : -1)
  }
}

function closePhotoLightbox() {
  if (!lightboxOpen.value) return
  resetLightboxTouch()
  lightboxOpen.value = false
  unlockBodyScroll()
  const el = lastFocusedElement
  lastFocusedElement = null
  if (el && typeof el.focus === 'function') {
    nextTick(() => {
      try {
        el.focus({ preventScroll: true })
      } catch {}
    })
  }
}

function selectLightboxChamber(idx) {
  if (idx < 0 || idx >= CHAMBER_COUNT) return
  if (lightboxIdx.value !== idx) syncLightboxLoadState(idx)
  lightboxIdx.value = idx
  activeChamberIdx.value = idx
  preloadAdjacentPhotos(idx)
  scrollActiveThumbIntoView()
}

function stepLightbox(delta) {
  selectLightboxChamber((lightboxIdx.value + delta + CHAMBER_COUNT) % CHAMBER_COUNT)
}

function stepChamber(delta) {
  const next = (activeChamberIdx.value + delta + CHAMBER_COUNT) % CHAMBER_COUNT
  activeChamberIdx.value = next
  preloadPhotoByIndex(next)
}

watch([lightboxOpen, lightboxIdx], ([open, idx]) => {
  if (open) preloadAdjacentPhotos(idx)
})

function handleLightboxKeydown(e) {
  if (!lightboxOpen.value) return
  if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    closePhotoLightbox()
  } else if (e.key === 'ArrowLeft') {
    e.preventDefault()
    e.stopPropagation()
    stepLightbox(-1)
  } else if (e.key === 'ArrowRight') {
    e.preventDefault()
    e.stopPropagation()
    stepLightbox(1)
  } else if (e.key === 'Home') {
    e.preventDefault()
    e.stopPropagation()
    selectLightboxChamber(0)
  } else if (e.key === 'End') {
    e.preventDefault()
    e.stopPropagation()
    selectLightboxChamber(CHAMBER_COUNT - 1)
  }
}

onMounted(() => {
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleLightboxKeydown)
  }
  preloadAdjacentPhotos(CHAMBER_COUNT - 1)
  if (prefersReducedMotion()) {
    isUnfurled.value = true
    isSettled.value = true
    return
  }
  unfurlTimer = setTimeout(() => {
    isUnfurled.value = true
    unfurlTimer = null
  }, 90)
  settleTimer = setTimeout(() => {
    isSettled.value = true
    settleTimer = null
  }, 810)
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleLightboxKeydown)
  }
  unlockBodyScroll()
  if (unfurlTimer) clearTimeout(unfurlTimer)
  if (settleTimer) clearTimeout(settleTimer)
  if (replayTimer) clearTimeout(replayTimer)
  preloadedImageCache.clear()
})
</script>

<template>
  <div class="conch-gallery-shell" aria-label="深圳大学与人工智能学院海螺螺旋实景画廊">
    <div class="conch-svg-stage">
      <svg
        class="conch-svg"
        :class="{
          'is-unfurled': isUnfurled,
          'is-settled': isSettled,
          'has-hover': hoveredChamberIdx >= 0,
        }"
        :viewBox="`0 0 ${SVG_W} ${SVG_H}`"
        role="img"
        aria-label="由12块深圳大学与人工智能学院校园实景照片拼构而成的海螺螺旋，点击任意切片可放大查看高清原图"
      >
        <defs>
          <clipPath
            v-for="ch in photoChambers"
            :id="ch.clipId"
            :key="ch.clipId"
            clipPathUnits="userSpaceOnUse"
          >
            <path :d="ch.pathD" />
          </clipPath>

          <radialGradient id="szu-conch-pearl-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#FFF7E2" stop-opacity="0.96" />
            <stop offset="55%" stop-color="#E3B767" stop-opacity="0.72" />
            <stop offset="100%" stop-color="#7A0C35" stop-opacity="0" />
          </radialGradient>
        </defs>

        <circle :cx="CX" :cy="CY" r="214" class="conch-orbit-ring" aria-hidden="true" />
        <circle :cx="CX" :cy="CY" r="132" class="conch-orbit-ring is-inner" aria-hidden="true" />

        <path
          :d="spiralSpinePathD"
          pathLength="100"
          class="conch-spine-glow"
          aria-hidden="true"
        />
        <path
          :d="spiralSpinePathD"
          pathLength="100"
          class="conch-spine-line"
          aria-hidden="true"
        />

        <g class="conch-inner-core-group" aria-hidden="true">
          <path
            v-for="ic in innerGoldChambers"
            :key="ic.key"
            :d="ic.pathD"
            class="conch-inner-chamber"
            :style="{
              '--inner-op': ic.opacity,
              '--inner-delay': `${ic.idx * 24}ms`,
              '--origin-x': `${CX}px`,
              '--origin-y': `${CY}px`,
            }"
          />
        </g>

        <g class="conch-photo-chambers">
          <g
            v-for="ch in photoChambers"
            :key="ch.photo.id"
            class="conch-chamber-piece"
            :class="{
              'is-active':
                hoveredChamberIdx === ch.idx ||
                (hoveredChamberIdx < 0 && activeChamberIdx === ch.idx),
            }"
            :style="chamberStyle(ch)"
            role="button"
            tabindex="0"
            :aria-label="`螺壳切片 ${ch.stepNum}：${ch.photo.title}（${ch.photo.campus}），点击放大查看高清大图`"
            @mouseenter="handleChamberHover(ch.idx)"
            @mouseleave="hoveredChamberIdx = -1"
            @focus="handleChamberHover(ch.idx)"
            @blur="hoveredChamberIdx = -1"
            @click="openPhotoLightbox(ch.idx)"
            @keydown.enter.prevent="openPhotoLightbox(ch.idx)"
            @keydown.space.prevent="openPhotoLightbox(ch.idx)"
          >
            <g class="chamber-lift-layer">
              <path :d="ch.pathD" class="chamber-backing" />

              <g :clip-path="`url(#${ch.clipId})`">
                <image
                  :href="ch.photo.src"
                  :x="ch.bbox.x"
                  :y="ch.bbox.y"
                  :width="ch.bbox.w"
                  :height="ch.bbox.h"
                  preserveAspectRatio="xMidYMid slice"
                  class="chamber-photo-img"
                />
                <path :d="ch.pathD" class="chamber-glaze" />
              </g>

              <path :d="ch.pathD" class="chamber-rim-glow" aria-hidden="true" />
              <path :d="ch.pathD" class="chamber-border" />

              <text
                v-if="ch.idx >= 5"
                :x="ch.centerPt.x"
                :y="ch.centerPt.y"
                text-anchor="middle"
                dominant-baseline="central"
                class="chamber-num-tag"
              >
                {{ ch.stepNum }}
              </text>
            </g>
          </g>
        </g>

        <g
          class="conch-pearl-trigger"
          :class="{ 'is-replaying': isReplaying }"
          :style="{ '--origin-x': `${CX}px`, '--origin-y': `${CY}px` }"
          role="button"
          tabindex="0"
          aria-label="点击海螺中心重新展开螺旋"
          @click="triggerSpiralUnfurl"
          @keydown.enter.prevent="triggerSpiralUnfurl"
          @keydown.space.prevent="triggerSpiralUnfurl"
        >
          <circle :cx="CX" :cy="CY" r="24" fill="url(#szu-conch-pearl-glow)" class="pearl-ambient-glow" />
          <circle :cx="CX" :cy="CY" r="10.5" class="pearl-pulse-ring" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="10.5" class="pearl-pulse-ring is-delayed" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="14.5" class="pearl-rotary-ring" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="9.5" class="pearl-core-outer" />
          <circle :cx="CX" :cy="CY" r="4.2" class="pearl-core-dot" />
        </g>
      </svg>
    </div>

    <div v-if="focusedChamber" class="conch-caption-dock">
      <button
        type="button"
        class="dock-preview-trigger"
        :aria-label="`点击放大预览：${focusedChamber.photo.title}`"
        :title="`${focusedChamber.photo.title}（${focusedChamber.photo.campus}）· 点击放大预览高清大图`"
        @click="openPhotoLightbox(focusedChamber.idx)"
      >
        <div class="dock-thumb-frame">
          <Transition name="dock-thumb-fade">
            <img
              :key="focusedChamber.photo.id"
              :src="focusedChamber.photo.src"
              :alt="focusedChamber.photo.title"
              class="dock-thumb-img"
              decoding="async"
            />
          </Transition>
          <span class="dock-step-badge tabular-nums">{{ focusedChamber.stepNum }}/12</span>
          <span class="dock-zoom-mask" aria-hidden="true">
            <ZoomIn :size="14" />
          </span>
        </div>

        <div class="dock-copy">
          <Transition name="dock-copy-fade" mode="out-in">
            <div :key="focusedChamber.photo.id" class="dock-copy-inner">
              <div class="dock-meta-top">
                <span class="dock-campus-line truncate" :title="focusedChamber.photo.campus">
                  {{ focusedChamber.photo.campus }}
                </span>
              </div>
              <div class="dock-title-line truncate" :title="focusedChamber.photo.title">
                {{ focusedChamber.photo.title }}
              </div>
            </div>
          </Transition>
        </div>
      </button>

      <div class="dock-nav-btns" role="group" aria-label="切换或放大螺壳切片照片">
        <button
          type="button"
          class="dock-zoom-btn"
          aria-label="放大预览当前校园照片"
          title="放大看大图"
          @click="openPhotoLightbox(focusedChamber.idx)"
        >
          <ZoomIn :size="14" aria-hidden="true" />
          <span>放大</span>
        </button>
        <button
          type="button"
          class="dock-arrow-btn"
          aria-label="上一张校园照片"
          title="上一张校园照片"
          @click="stepChamber(-1)"
        >
          <ChevronLeft :size="16" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="dock-arrow-btn"
          aria-label="下一张校园照片"
          title="下一张校园照片"
          @click="stepChamber(1)"
        >
          <ChevronRight :size="16" aria-hidden="true" />
        </button>
      </div>
    </div>

    <Teleport to="body">
      <Transition name="conch-lightbox">
        <div
          v-if="lightboxOpen && lightboxChamber"
          class="conch-lightbox-backdrop"
          role="dialog"
          aria-modal="true"
          :aria-label="`${lightboxChamber.photo.title}（第 ${lightboxChamber.stepNum} 张，共 12 张高清实景大图）`"
          @click.self="closePhotoLightbox"
        >
          <span class="lightbox-progress-rail" aria-hidden="true">
            <span
              class="lightbox-progress-fill"
              :style="{ transform: `scaleX(${(lightboxIdx + 1) / CHAMBER_COUNT})` }"
            />
          </span>

          <div class="conch-lightbox-panel" @click.self="closePhotoLightbox">
            <header class="lightbox-header">
              <div class="lightbox-header-left">
                <span class="lightbox-index-badge tabular-nums">
                  {{ lightboxChamber.stepNum }} / 12
                </span>
                <span class="lightbox-campus-pill" :title="lightboxChamber.photo.campus">
                  {{ lightboxChamber.photo.campus }}
                </span>
              </div>

              <button
                ref="lightboxCloseBtnRef"
                type="button"
                class="lightbox-close-btn"
                aria-label="关闭大图预览 (Esc)"
                title="关闭大图 (Esc)"
                @click="closePhotoLightbox"
              >
                <span class="lightbox-close-symbol" aria-hidden="true">×</span>
                <span>关闭大图</span>
                <kbd class="lightbox-esc-kbd" translate="no">ESC</kbd>
              </button>
            </header>

            <div class="lightbox-stage" @click.self="closePhotoLightbox">
              <button
                type="button"
                class="lightbox-nav-btn is-prev"
                aria-label="上一张高清大图 (左方向键)"
                title="上一张 (←)"
                @click.stop="stepLightbox(-1)"
              >
                <ChevronLeft :size="28" :stroke-width="2.2" aria-hidden="true" />
              </button>

              <figure
                class="lightbox-figure"
                :class="{ 'is-loading': !lightboxImgLoaded }"
                @touchstart.passive="handleLightboxTouchStart"
                @touchend.passive="handleLightboxTouchEnd"
                @touchcancel.passive="resetLightboxTouch"
              >
                <span v-if="!lightboxImgLoaded" class="lightbox-loading-bar" aria-hidden="true" />
                <Transition name="lightbox-photo">
                  <img
                    :key="lightboxChamber.photo.id"
                    :src="lightboxChamber.photo.src"
                    :alt="lightboxChamber.photo.title"
                    class="lightbox-main-img"
                    :class="{ 'is-loaded': lightboxImgLoaded }"
                    draggable="false"
                    decoding="async"
                    @load="lightboxImgLoaded = true"
                    @error="lightboxImgLoaded = true"
                  />
                </Transition>
              </figure>

              <button
                type="button"
                class="lightbox-nav-btn is-next"
                aria-label="下一张高清大图 (右方向键)"
                title="下一张 (→)"
                @click.stop="stepLightbox(1)"
              >
                <ChevronRight :size="28" :stroke-width="2.2" aria-hidden="true" />
              </button>
            </div>

            <div class="lightbox-caption">
              <Transition name="lightbox-caption-fade" mode="out-in">
                <div :key="lightboxChamber.photo.id" class="lightbox-caption-inner">
                  <h2 class="lightbox-photo-title" :title="lightboxChamber.photo.title">
                    {{ lightboxChamber.photo.title }}
                  </h2>
                  <p class="lightbox-photo-subtitle" :title="lightboxChamber.photo.subtitle">
                    {{ lightboxChamber.photo.subtitle }}
                  </p>
                </div>
              </Transition>
            </div>

            <nav
              ref="filmstripRef"
              class="lightbox-filmstrip"
              aria-label="12 张深圳大学与人工智能学院校园实景大图快速切换"
            >
              <button
                v-for="ch in photoChambers"
                :key="`film-${ch.photo.id}`"
                type="button"
                class="lightbox-thumb-btn"
                :class="{ 'is-current': lightboxIdx === ch.idx }"
                :aria-label="`第 ${ch.stepNum} 张：${ch.photo.title}`"
                :aria-current="lightboxIdx === ch.idx ? 'true' : undefined"
                :title="`${ch.stepNum} · ${ch.photo.title}`"
                @click="selectLightboxChamber(ch.idx)"
              >
                <img
                  :src="ch.photo.src"
                  :alt="ch.photo.title"
                  class="lightbox-thumb-img"
                  loading="lazy"
                  decoding="async"
                />
                <span class="lightbox-thumb-num tabular-nums">{{ ch.stepNum }}</span>
              </button>
            </nav>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style scoped>
.conch-gallery-shell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  width: 100%;
  min-width: 0;
  user-select: none;
}

.conch-svg-stage {
  position: relative;
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.conch-svg {
  display: block;
  width: 100%;
  max-width: 760px;
  height: auto;
  max-height: 68vh;
  overflow: visible;
}

.conch-orbit-ring {
  fill: none;
  stroke: rgba(255, 255, 255, 0.09);
  stroke-width: 1;
  stroke-dasharray: 3 6;
}

.conch-orbit-ring.is-inner {
  stroke: rgba(227, 183, 103, 0.16);
}

.conch-spine-glow {
  fill: none;
  stroke: rgba(246, 214, 142, 0.34);
  stroke-width: 4.5;
  stroke-linecap: round;
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  opacity: 0;
  transition:
    stroke-dashoffset 720ms var(--ease-out-quart),
    opacity 420ms var(--ease-out-quart);
}

.conch-svg.is-unfurled .conch-spine-glow {
  stroke-dashoffset: 0;
  opacity: 0.24;
}

.conch-svg.is-settled .conch-spine-glow {
  animation: conchSpineGlowBreathe 5.4s ease-in-out infinite;
}

.conch-spine-line {
  fill: none;
  stroke: rgba(240, 212, 152, 0.56);
  stroke-width: 1.35;
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  transition:
    stroke-dashoffset 680ms var(--ease-out-quart),
    stroke-opacity 320ms var(--ease-out-quart);
}

.conch-svg.is-unfurled .conch-spine-line {
  stroke-dashoffset: 0;
}

.conch-svg.is-settled .conch-spine-line {
  animation: conchSpineLineBreathe 5.4s ease-in-out infinite;
}

@keyframes conchSpineGlowBreathe {
  0%,
  100% {
    opacity: 0.14;
  }
  50% {
    opacity: 0.42;
  }
}

@keyframes conchSpineLineBreathe {
  0%,
  100% {
    stroke-opacity: 0.52;
  }
  50% {
    stroke-opacity: 0.88;
  }
}

.conch-inner-chamber {
  fill: rgba(227, 183, 103, var(--inner-op, 0.25));
  stroke: rgba(232, 207, 160, 0.42);
  stroke-width: 0.9;
  transform-origin: var(--origin-x) var(--origin-y);
  opacity: 0;
  transform: scale(0.72) rotate(-14deg);
  transition:
    opacity 260ms var(--ease-out-quart) var(--inner-delay, 0ms),
    transform 320ms var(--ease-out-quart) var(--inner-delay, 0ms);
}

.conch-svg.is-unfurled .conch-inner-chamber {
  opacity: 1;
  transform: scale(1) rotate(0deg);
}

.conch-chamber-piece {
  cursor: zoom-in;
  outline: none;
  transform-origin: var(--origin-x) var(--origin-y);
  opacity: 0;
  transform: translate(0px, 0px) scale(0.76) rotate(-16deg);
  transition:
    opacity 260ms var(--ease-out-quart) var(--stagger-ms, 0ms),
    transform 320ms var(--ease-out-quart) var(--stagger-ms, 0ms),
    filter 280ms var(--ease-out-quart) 0ms;
}

.conch-svg.is-unfurled .conch-chamber-piece {
  opacity: 1;
  transform: translate(var(--tx, 0px), var(--ty, 0px)) scale(1) rotate(0deg);
}

.conch-svg.is-settled .conch-chamber-piece,
.conch-svg.is-unfurled .conch-chamber-piece:hover,
.conch-svg.is-unfurled .conch-chamber-piece.is-active {
  transition:
    opacity 220ms var(--ease-out-quart) 0ms,
    transform 280ms var(--ease-out-expo) 0ms,
    filter 260ms var(--ease-out-quart) 0ms;
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) {
  filter: brightness(0.84) saturate(0.88);
}

.conch-svg.is-unfurled .conch-chamber-piece:hover,
.conch-svg.is-unfurled .conch-chamber-piece.is-active {
  filter: drop-shadow(0 0 11px rgba(227, 183, 103, 0.36)) drop-shadow(0 10px 18px rgba(10, 4, 8, 0.48));
}

.chamber-lift-layer {
  transform-origin: var(--piece-cx) var(--piece-cy);
  transform: scale(1);
  transition: transform 280ms var(--ease-out-expo);
}

.conch-svg.is-unfurled .conch-chamber-piece:hover .chamber-lift-layer,
.conch-svg.is-unfurled .conch-chamber-piece.is-active .chamber-lift-layer {
  transform: scale(1.028);
}

.chamber-backing {
  fill: #4A0822;
}

.chamber-photo-img {
  pointer-events: none;
}

.chamber-glaze {
  fill: rgba(22, 6, 14, 0.14);
  transition: fill 240ms var(--ease-out-quart);
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) .chamber-glaze {
  fill: rgba(18, 4, 11, 0.22);
}

.conch-chamber-piece:hover .chamber-glaze,
.conch-chamber-piece.is-active .chamber-glaze {
  fill: rgba(22, 6, 14, 0);
}

.chamber-rim-glow {
  fill: none;
  stroke: rgba(246, 214, 142, 0.42);
  stroke-width: 3.6;
  stroke-linejoin: round;
  opacity: 0;
  pointer-events: none;
  transition: opacity 240ms var(--ease-out-quart);
}

.conch-chamber-piece:hover .chamber-rim-glow,
.conch-chamber-piece.is-active .chamber-rim-glow {
  opacity: 1;
}

.chamber-border {
  fill: none;
  stroke: rgba(232, 207, 160, 0.42);
  stroke-width: 1.15;
  stroke-linejoin: round;
  transition:
    stroke 240ms var(--ease-out-quart),
    stroke-width 240ms var(--ease-out-quart);
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) .chamber-border {
  stroke: rgba(232, 207, 160, 0.28);
}

.conch-chamber-piece:hover .chamber-border,
.conch-chamber-piece.is-active .chamber-border {
  stroke: rgba(246, 218, 152, 0.96);
  stroke-width: 1.85;
}

.conch-chamber-piece:focus-visible .chamber-border {
  stroke: var(--brass-bright);
  stroke-width: 2.2;
}

.chamber-num-tag {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  fill: rgba(255, 252, 244, 0.94);
  paint-order: stroke;
  stroke: rgba(45, 8, 22, 0.82);
  stroke-width: 2.6px;
  pointer-events: none;
  opacity: 0.86;
  transition:
    opacity 220ms var(--ease-out-quart),
    fill 220ms var(--ease-out-quart);
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) .chamber-num-tag {
  opacity: 0.54;
}

.conch-chamber-piece:hover .chamber-num-tag,
.conch-chamber-piece.is-active .chamber-num-tag {
  opacity: 1;
  fill: #FFF3D4;
}

.conch-pearl-trigger {
  cursor: pointer;
  outline: none;
}

.pearl-ambient-glow {
  transform-origin: var(--origin-x) var(--origin-y);
  transition: transform 280ms var(--ease-out-quart), opacity 280ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-ambient-glow,
.conch-pearl-trigger:focus-visible .pearl-ambient-glow {
  transform: scale(1.16);
}

.pearl-pulse-ring {
  fill: none;
  stroke: rgba(246, 214, 142, 0.62);
  stroke-width: 1.1;
  transform-origin: var(--origin-x) var(--origin-y);
  opacity: 0;
  pointer-events: none;
  animation: pearlPulseWave 3.8s var(--ease-out-quart) infinite;
}

.pearl-pulse-ring.is-delayed {
  animation-delay: 1.9s;
}

@keyframes pearlPulseWave {
  0% {
    opacity: 0.54;
    transform: scale(1);
  }
  70% {
    opacity: 0.12;
  }
  100% {
    opacity: 0;
    transform: scale(2.16);
  }
}

.pearl-rotary-ring {
  fill: none;
  stroke: rgba(246, 214, 142, 0.54);
  stroke-width: 1.15;
  stroke-dasharray: 11 6 4 6;
  stroke-linecap: round;
  transform-origin: var(--origin-x) var(--origin-y);
  transition:
    transform 420ms var(--ease-out-expo),
    stroke 220ms var(--ease-out-quart),
    stroke-width 220ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-rotary-ring,
.conch-pearl-trigger:focus-visible .pearl-rotary-ring {
  stroke: rgba(255, 236, 188, 0.96);
  stroke-width: 1.5;
  transform: rotate(90deg) scale(1.08);
}

.conch-pearl-trigger.is-replaying .pearl-rotary-ring {
  stroke: #FFE7B3;
  stroke-width: 1.6;
  animation: pearlReplaySpin 760ms var(--ease-out-expo);
}

@keyframes pearlReplaySpin {
  0% {
    transform: rotate(0deg) scale(1.06);
  }
  100% {
    transform: rotate(360deg) scale(1);
  }
}

.pearl-core-outer {
  fill: rgba(117, 0, 50, 0.88);
  stroke: #FFE7B3;
  stroke-width: 1.8;
  transform-origin: var(--origin-x) var(--origin-y);
  transition:
    stroke-width 200ms var(--ease-out-quart),
    fill 200ms var(--ease-out-quart),
    transform 240ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-core-outer,
.conch-pearl-trigger:focus-visible .pearl-core-outer {
  fill: rgba(138, 12, 62, 0.96);
  stroke-width: 2.4;
  transform: scale(1.07);
}

.pearl-core-dot {
  fill: #FFF9EB;
  transform-origin: var(--origin-x) var(--origin-y);
  transition: transform 240ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-core-dot,
.conch-pearl-trigger:focus-visible .pearl-core-dot {
  transform: scale(1.16);
}

.conch-caption-dock {
  width: 100%;
  max-width: 680px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 16px;
  background: linear-gradient(135deg, rgba(64, 4, 28, 0.78) 0%, rgba(42, 4, 22, 0.72) 100%);
  backdrop-filter: blur(16px) saturate(135%);
  -webkit-backdrop-filter: blur(16px) saturate(135%);
  border: 1px solid rgba(246, 212, 139, 0.26);
  border-left: 3px solid #E3B767;
  box-shadow:
    inset 0 1px 0 rgba(255, 244, 218, 0.14),
    0 10px 28px -8px rgba(14, 2, 8, 0.48),
    0 2px 8px rgba(14, 2, 8, 0.22);
  transition:
    border-color 220ms var(--ease-out-quart),
    box-shadow 220ms var(--ease-out-quart);
}

.conch-caption-dock:hover {
  border-color: rgba(246, 212, 139, 0.42);
  border-left-color: #F2CC7C;
  box-shadow:
    inset 0 1px 0 rgba(255, 244, 218, 0.2),
    0 12px 32px -8px rgba(14, 2, 8, 0.56),
    0 2px 10px rgba(227, 183, 103, 0.1);
}

.dock-preview-trigger {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 14px;
  text-align: left;
  color: inherit;
  cursor: zoom-in;
}

.dock-preview-trigger:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 4px;
}

.dock-thumb-frame {
  position: relative;
  width: 96px;
  height: 60px;
  flex-shrink: 0;
  border: 1px solid rgba(255, 244, 218, 0.56);
  overflow: hidden;
  background-color: #3D0219;
  box-shadow: 0 4px 12px -4px rgba(10, 2, 6, 0.52);
  transition: border-color 200ms var(--ease-out-quart);
}

.dock-preview-trigger:hover .dock-thumb-frame {
  border-color: rgba(246, 214, 142, 0.9);
}

.dock-thumb-img {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 240ms var(--ease-out-expo);
}

.dock-preview-trigger:hover .dock-thumb-img {
  transform: scale(1.06);
}

.dock-thumb-fade-enter-active,
.dock-thumb-fade-leave-active {
  transition:
    opacity 240ms var(--ease-out-quart),
    transform 260ms var(--ease-out-quart);
}

.dock-thumb-fade-enter-from {
  opacity: 0;
  transform: scale(1.04);
}

.dock-thumb-fade-leave-to {
  opacity: 0;
  transform: scale(0.985);
}

.dock-step-badge {
  position: absolute;
  right: 0;
  bottom: 0;
  z-index: 2;
  padding: 1px 5px;
  background-color: rgba(18, 33, 56, 0.9);
  color: #FFF7E4;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
}

.dock-zoom-mask {
  position: absolute;
  inset: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: rgba(18, 4, 11, 0.42);
  color: var(--brass-bright);
  opacity: 0;
  transition: opacity 160ms var(--ease-out-quart);
}

.dock-preview-trigger:hover .dock-zoom-mask {
  opacity: 1;
}

.dock-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.dock-copy-inner {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.dock-copy-fade-enter-active {
  transition:
    opacity 160ms var(--ease-out-quart),
    transform 180ms var(--ease-out-quart);
}

.dock-copy-fade-leave-active {
  transition:
    opacity 110ms var(--ease-out-quart),
    transform 110ms var(--ease-out-quart);
}

.dock-copy-fade-enter-from {
  opacity: 0;
  transform: translateY(3px);
}

.dock-copy-fade-leave-to {
  opacity: 0;
  transform: translateY(-2px);
}

.dock-meta-top {
  display: flex;
  align-items: center;
  min-width: 0;
}

.dock-campus-line {
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 600;
  color: #F6D48B;
}

.dock-title-line {
  font-size: 16px;
  font-weight: 700;
  color: #FFFFFF;
}

.dock-nav-btns {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.dock-zoom-btn {
  height: 32px;
  padding: 0 10px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid rgba(227, 183, 103, 0.65);
  background-color: rgba(227, 183, 103, 0.2);
  color: #FFF7E5;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    color 160ms var(--ease-out-quart),
    transform 140ms var(--ease-out-quart);
}

.dock-zoom-btn:hover {
  background-color: #E3B767;
  border-color: #E3B767;
  color: #3A0018;
}

.dock-zoom-btn:active,
.dock-arrow-btn:active {
  transform: scale(0.96);
}

.dock-zoom-btn:focus-visible,
.dock-arrow-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
}

.dock-arrow-btn {
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.3);
  background-color: rgba(255, 255, 255, 0.08);
  color: #FFFFFF;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    transform 140ms var(--ease-out-quart);
}

.dock-arrow-btn:hover {
  background-color: rgba(227, 183, 103, 0.26);
  border-color: #E3B767;
}

.conch-lightbox-backdrop {
  position: fixed;
  inset: 0;
  z-index: 260;
  background: radial-gradient(circle at 50% 44%, rgba(36, 10, 24, 0.84) 0%, rgba(12, 8, 14, 0.94) 100%);
  backdrop-filter: blur(18px) saturate(125%);
  -webkit-backdrop-filter: blur(18px) saturate(125%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(14px, 2.2vh, 26px) clamp(14px, 2.8vw, 36px);
  overscroll-behavior: contain;
  user-select: none;
}

.lightbox-progress-rail {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  z-index: 6;
  background-color: rgba(232, 207, 160, 0.14);
  overflow: hidden;
  pointer-events: none;
}

.lightbox-progress-fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  background: linear-gradient(90deg, rgba(207, 175, 112, 0.72) 0%, #F5D892 100%);
  box-shadow: 0 0 10px rgba(245, 216, 146, 0.55);
  transition: transform 280ms var(--ease-out-expo);
}

.conch-lightbox-panel {
  width: 100%;
  max-width: 1220px;
  max-height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: clamp(10px, 1.5vh, 16px);
}

.lightbox-header {
  width: 100%;
  max-width: 1040px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  flex-shrink: 0;
  min-width: 0;
}

.lightbox-header-left {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.lightbox-index-badge {
  padding: 4px 11px;
  background-color: var(--accent);
  border: 1px solid rgba(207, 175, 112, 0.56);
  color: #F5E7C8;
  font-family: var(--font-mono);
  font-size: 13.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
  flex-shrink: 0;
}

.lightbox-campus-pill {
  min-width: 0;
  max-width: min(520px, 60vw);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 4px 12px;
  background-color: var(--tech-blue);
  border: 1px solid rgba(164, 188, 224, 0.34);
  color: #E8EEF7;
  font-size: 13.5px;
  font-weight: 600;
}

.lightbox-close-btn {
  height: 38px;
  padding: 0 14px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-shrink: 0;
  white-space: nowrap;
  background-color: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(207, 175, 112, 0.48);
  color: #F7F3EC;
  font-size: 13.5px;
  font-weight: 700;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-out-quart),
    border-color 180ms var(--ease-out-quart),
    color 180ms var(--ease-out-quart),
    transform 140ms var(--ease-out-quart);
}

.lightbox-close-btn:hover {
  background-color: var(--accent);
  border-color: var(--brass-bright);
  color: #FFFFFF;
}

.lightbox-close-btn:active {
  transform: scale(0.97);
}

.lightbox-close-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
}

.lightbox-close-symbol {
  font-size: 19px;
  line-height: 1;
  color: var(--brass-bright);
}

.lightbox-esc-kbd {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  padding: 2px 5px;
  border: 1px solid rgba(207, 175, 112, 0.36);
  background-color: rgba(255, 255, 255, 0.08);
  color: #F3E2BE;
}

.lightbox-stage {
  position: relative;
  width: 100%;
  min-height: 0;
  flex: 0 1 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(10px, 1.6vw, 18px);
}

.lightbox-figure {
  position: relative;
  margin: 0;
  flex: 0 1 auto;
  min-width: 0;
  max-width: calc(100% - 132px);
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  place-items: center;
  min-height: 240px;
  touch-action: pan-y;
}

.lightbox-loading-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  z-index: 4;
  overflow: hidden;
  background-color: rgba(207, 175, 112, 0.16);
}

.lightbox-loading-bar::after {
  content: '';
  position: absolute;
  inset: 0;
  width: 48%;
  background: linear-gradient(90deg, transparent 0%, #FFE4A8 50%, transparent 100%);
  box-shadow: 0 0 12px rgba(245, 216, 146, 0.65);
  will-change: transform;
  animation: lightboxShimmer 1.05s var(--ease-out-quart) infinite;
}

@keyframes lightboxShimmer {
  0% {
    transform: translateX(-110%);
  }
  100% {
    transform: translateX(220%);
  }
}

.lightbox-main-img {
  grid-area: 1 / 1;
  display: block;
  max-width: 100%;
  max-height: min(70vh, calc(100dvh - 284px));
  width: auto;
  height: auto;
  object-fit: contain;
  border: 1px solid rgba(207, 175, 112, 0.44);
  background-color: #0E0A10;
  box-shadow:
    0 24px 64px rgba(0, 0, 0, 0.68),
    0 0 0 1px rgba(255, 240, 206, 0.08);
  opacity: 0.01;
  transition: opacity 220ms var(--ease-out-quart);
}

.lightbox-main-img.is-loaded {
  opacity: 1;
}

.lightbox-photo-enter-active {
  will-change: opacity, transform;
  transition:
    opacity 240ms var(--ease-out-quart),
    transform 260ms var(--ease-out-expo);
}

.lightbox-photo-leave-active {
  position: absolute;
  pointer-events: none;
  will-change: opacity, transform;
  transition:
    opacity 180ms var(--ease-out-quart),
    transform 180ms var(--ease-out-quart);
}

.lightbox-photo-enter-from,
.lightbox-photo-leave-to {
  opacity: 0;
  transform: scale(0.985);
}

.lightbox-nav-btn {
  position: relative;
  z-index: 4;
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background-color: rgba(122, 12, 53, 0.62);
  border: 1px solid rgba(207, 175, 112, 0.48);
  color: #F7EFE2;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-out-quart),
    border-color 180ms var(--ease-out-quart),
    color 180ms var(--ease-out-quart),
    box-shadow 200ms var(--ease-out-quart),
    transform 140ms var(--ease-out-quart);
}

.lightbox-nav-btn:hover {
  background-color: var(--accent);
  border-color: var(--brass-bright);
  color: #FFFFFF;
  box-shadow:
    0 0 18px rgba(227, 183, 103, 0.24),
    0 8px 20px rgba(0, 0, 0, 0.36);
  transform: scale(1.04);
}

.lightbox-nav-btn:active {
  transform: scale(0.97);
}

.lightbox-nav-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
}

.lightbox-caption {
  width: 100%;
  max-width: 1040px;
  min-width: 0;
  flex-shrink: 0;
  padding: 10px 16px;
  background-color: rgba(24, 12, 20, 0.78);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(232, 207, 160, 0.2);
  border-left: 3px solid var(--brass-bright);
  box-shadow: inset 0 1px 0 rgba(255, 240, 206, 0.08);
  display: flex;
  flex-direction: column;
  user-select: text;
}

.lightbox-caption-inner {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.lightbox-caption-fade-enter-active {
  transition:
    opacity 180ms var(--ease-out-quart),
    transform 180ms var(--ease-out-quart);
}

.lightbox-caption-fade-leave-active {
  transition: opacity 110ms var(--ease-out-quart);
}

.lightbox-caption-fade-enter-from {
  opacity: 0;
  transform: translateY(3px);
}

.lightbox-caption-fade-leave-to {
  opacity: 0;
}

.lightbox-photo-title {
  margin: 0;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
  line-height: 1.28;
  color: #FFFFFF;
}

.lightbox-photo-subtitle {
  margin: 0;
  min-width: 0;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  font-size: 14.5px;
  line-height: 1.55;
  color: rgba(255, 245, 232, 0.88);
}

.lightbox-filmstrip {
  width: 100%;
  max-width: 1040px;
  flex-shrink: 0;
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 6px;
  padding-top: 4px;
}

.lightbox-thumb-btn {
  position: relative;
  height: 48px;
  border: 1px solid rgba(255, 244, 218, 0.18);
  background-color: #1A0E16;
  overflow: hidden;
  cursor: pointer;
  opacity: 0.56;
  transition:
    opacity 180ms var(--ease-out-quart),
    border-color 180ms var(--ease-out-quart),
    box-shadow 220ms var(--ease-out-quart),
    transform 200ms var(--ease-out-expo);
}

.lightbox-thumb-btn:hover {
  opacity: 0.94;
  border-color: rgba(227, 183, 103, 0.72);
  transform: translateY(-3px);
  box-shadow: 0 6px 14px -4px rgba(0, 0, 0, 0.56);
}

.lightbox-thumb-btn.is-current {
  opacity: 1;
  border: 2px solid #F3D287;
  transform: translateY(-4px);
  box-shadow:
    0 0 0 1px rgba(243, 210, 135, 0.4),
    0 0 16px rgba(227, 183, 103, 0.42),
    0 8px 18px -4px rgba(0, 0, 0, 0.65);
}

.lightbox-thumb-btn.is-current::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background: linear-gradient(90deg, rgba(243, 210, 135, 0.35) 0%, #FFE8B6 50%, rgba(243, 210, 135, 0.35) 100%);
  pointer-events: none;
}

.lightbox-thumb-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
  opacity: 1;
}

.lightbox-thumb-img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 240ms var(--ease-out-expo);
}

.lightbox-thumb-btn:hover .lightbox-thumb-img {
  transform: scale(1.06);
}

.lightbox-thumb-num {
  position: absolute;
  right: 0;
  bottom: 0;
  padding: 1px 4px;
  background-color: rgba(24, 47, 83, 0.88);
  color: #F4EFE6;
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  line-height: 1.2;
  transition:
    background-color 180ms var(--ease-out-quart),
    color 180ms var(--ease-out-quart);
}

.lightbox-thumb-btn.is-current .lightbox-thumb-num {
  background-color: rgba(122, 12, 53, 0.94);
  color: #FFE8B6;
}

.conch-lightbox-enter-active {
  transition: opacity 260ms var(--ease-out-quart);
}

.conch-lightbox-leave-active {
  transition: opacity 200ms var(--ease-out-quart);
}

.conch-lightbox-enter-active .conch-lightbox-panel {
  transition:
    transform 300ms var(--ease-out-expo),
    opacity 260ms var(--ease-out-quart);
}

.conch-lightbox-leave-active .conch-lightbox-panel {
  transition:
    transform 200ms var(--ease-out-quart),
    opacity 180ms var(--ease-out-quart);
}

.conch-lightbox-enter-from,
.conch-lightbox-leave-to {
  opacity: 0;
}

.conch-lightbox-enter-from .conch-lightbox-panel {
  opacity: 0;
  transform: translateY(10px) scale(0.968);
}

.conch-lightbox-leave-to .conch-lightbox-panel {
  opacity: 0;
  transform: translateY(6px) scale(0.98);
}

@media (max-width: 1280px) {
  .conch-gallery-shell {
    gap: 12px;
  }

  .conch-svg {
    max-width: 640px;
    max-height: 58vh;
  }

  .conch-caption-dock {
    max-width: 600px;
    padding: 10px 14px;
  }

  .dock-thumb-frame {
    width: 88px;
    height: 54px;
  }

  .dock-title-line {
    font-size: 15px;
  }
}

@media (max-height: 820px) {
  .lightbox-main-img {
    max-height: calc(100dvh - 244px);
  }

  .lightbox-caption {
    padding: 7px 14px;
  }

  .lightbox-caption-inner {
    gap: 3px;
  }

  .lightbox-photo-title {
    font-size: 17px;
  }

  .lightbox-photo-subtitle {
    font-size: 13px;
    line-height: 1.5;
    -webkit-line-clamp: 1;
  }

  .lightbox-thumb-btn {
    height: 40px;
  }
}

@media (max-width: 900px) {
  .lightbox-stage {
    gap: 8px;
  }

  .lightbox-figure {
    max-width: 100%;
  }

  .lightbox-nav-btn {
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    z-index: 4;
    width: 40px;
    height: 40px;
    background-color: rgba(14, 10, 16, 0.78);
  }

  .lightbox-nav-btn:hover {
    transform: translateY(-50%) scale(1.04);
  }

  .lightbox-nav-btn.is-prev {
    left: 6px;
  }

  .lightbox-nav-btn.is-next {
    right: 6px;
  }

  .lightbox-main-img {
    max-width: 100%;
    max-height: min(60vh, calc(100dvh - 260px));
  }

  .lightbox-filmstrip {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }

  .lightbox-thumb-btn {
    height: 40px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .conch-spine-glow,
  .conch-spine-line,
  .conch-inner-chamber,
  .conch-chamber-piece,
  .chamber-lift-layer,
  .chamber-rim-glow,
  .pearl-ambient-glow,
  .pearl-rotary-ring,
  .pearl-core-outer,
  .pearl-core-dot,
  .dock-thumb-img,
  .dock-thumb-fade-enter-active,
  .dock-thumb-fade-leave-active,
  .dock-copy-fade-enter-active,
  .dock-copy-fade-leave-active,
  .conch-lightbox-enter-active,
  .conch-lightbox-leave-active,
  .conch-lightbox-enter-active .conch-lightbox-panel,
  .conch-lightbox-leave-active .conch-lightbox-panel,
  .lightbox-photo-enter-active,
  .lightbox-photo-leave-active,
  .lightbox-caption-fade-enter-active,
  .lightbox-caption-fade-leave-active,
  .lightbox-progress-fill,
  .lightbox-thumb-btn,
  .lightbox-thumb-img,
  .lightbox-main-img {
    transition: none !important;
    animation: none !important;
  }

  .conch-spine-line,
  .conch-inner-chamber,
  .conch-chamber-piece,
  .lightbox-main-img {
    opacity: 1 !important;
  }

  .conch-spine-glow {
    stroke-dashoffset: 0 !important;
    opacity: 0.22 !important;
  }

  .pearl-pulse-ring,
  .lightbox-loading-bar,
  .lightbox-loading-bar::after {
    animation: none !important;
  }

  .pearl-pulse-ring {
    opacity: 0 !important;
  }

  .conch-spine-line {
    stroke-dashoffset: 0 !important;
  }

  .conch-chamber-piece {
    transform: translate(var(--tx, 0px), var(--ty, 0px)) scale(1) rotate(0deg) !important;
  }

  .chamber-lift-layer,
  .conch-inner-chamber,
  .conch-lightbox-enter-from .conch-lightbox-panel,
  .conch-lightbox-leave-to .conch-lightbox-panel,
  .lightbox-photo-enter-from,
  .lightbox-photo-leave-to,
  .dock-thumb-fade-enter-from,
  .dock-thumb-fade-leave-to,
  .dock-copy-fade-enter-from,
  .dock-copy-fade-leave-to,
  .lightbox-caption-fade-enter-from,
  .lightbox-caption-fade-leave-to {
    transform: none !important;
  }
}
</style>
