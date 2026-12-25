<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { ChevronLeft, ChevronRight, RotateCcw, ZoomIn } from 'lucide-vue-next'
import { SZU_CAMPUS_PHOTOS } from '../../utils/szuCampusPhotos'
import { prefersReducedMotion } from '../../composables/useMotion'
import ConchPhotoLightbox from './ConchPhotoLightbox.vue'

const SVG_W = 640
const SVG_H = 500
const CX = 363.2
const CY = 202.1
const CORE_R = 7.2
const R0 = 34.0
const B = 0.142
const PHI0 = -0.28
const THETA_START = 0
const THETA_END = 5.0 * Math.PI
const CHAMBER_COUNT = 20
const INNER_TURN_CHAMBERS = 8
const D_THETA = (THETA_END - THETA_START) / CHAMBER_COUNT

// 20 腔全满格排布（从螺心 #01 到压轴最外圈 #20）：
// 内圈 #01-#06 精选色彩明快、构图集中的校园地标；
// 中圈 #07-#12 呈现建筑楼群、连廊与湖畔光影；
// 外圈 #13-#20 呈现最具辨识度与视觉冲击力的深大大场景与人工智能学院标志画面。
const ORDERED_PHOTO_IDS = [
  'szu-10', // 01 文山湖畔棕榈与林荫石阶
  'szu-18', // 02 丽湖校区“君子石”与草坪
  'szu-07', // 03 汇紫楼几何窗棂立面
  'szu-09', // 04 汇典楼图书馆晴日外景
  'szu-19', // 05 元平体育馆外景
  'szu-08', // 06 汇元楼广场水景与汇典楼
  'szu-17', // 07 汇元楼广场浑仪喷泉晨曦
  'szu-04', // 08 粤海—沧海跨校区连廊天桥
  'szu-06', // 09 汇星楼与荔园晴空
  'szu-11', // 10 丽湖校区正门广场暮色
  'szu-05', // 11 启明楼图书馆与镜面水景
  'szu-02', // 12 沧海校区信息与智能学科楼群
  'szu-20', // 13 荔园全景与后海天际线
  'szu-15', // 14 时光广场与汇元楼航拍
  'szu-14', // 15 沧海校区现代建筑群晴空
  'szu-16', // 16 汇元楼“脚踏实地”校训壁
  'szu-12', // 17 深圳大学校名石
  'szu-13', // 18 丽湖校区航拍璀璨夜景
  'szu-01', // 19 粤海·沧海校区航拍全景
  'szu-03', // 20 人工智能学院揭牌与具身智能
]

const orderedPhotos = ORDERED_PHOTO_IDS.map(
  (id) => SZU_CAMPUS_PHOTOS.find((p) => p.id === id) || SZU_CAMPUS_PHOTOS[0],
)

const spiralRadius = (theta) => R0 * Math.exp(B * theta)
const innerWallRadius = (theta, isFirstTurn) =>
  isFirstTurn ? CORE_R : R0 * Math.exp(B * (theta - 2 * Math.PI))
const polarPoint = (r, theta) => {
  const ang = theta + PHI0
  return { x: CX + r * Math.cos(ang), y: CY + r * Math.sin(ang) }
}
const fmt = (n) => Number(n).toFixed(2)

function buildChamberGeometry(idx, t0, t1, arcSteps = 18) {
  const isFirstTurn = idx < INNER_TURN_CHAMBERS
  const ptsSample = []
  const outerPts = []
  const innerPts = []

  for (let i = 0; i <= arcSteps; i += 1) {
    const th = t0 + ((t1 - t0) * i) / arcSteps
    const pOut = polarPoint(spiralRadius(th), th)
    const pIn = polarPoint(innerWallRadius(th, isFirstTurn), th)
    outerPts.push(pOut)
    innerPts.push(pIn)
    ptsSample.push(pOut, pIn)
  }

  // 在 0 / 2π 交界射线处采用精准径向隔膜确保第 1、8、9 腔无缝咬合；其余相邻腔室共用弯月形隔膜
  const useStraightStart = idx === 0 || idx === INNER_TURN_CHAMBERS
  const useStraightEnd = idx === INNER_TURN_CHAMBERS - 1
  const curveBias = isFirstTurn ? 0.08 : 0.12

  const rIn0 = innerWallRadius(t0, isFirstTurn)
  const rOut0 = spiralRadius(t0)
  const rIn1 = innerWallRadius(t1, isFirstTurn)
  const rOut1 = spiralRadius(t1)

  const ctrl0 = useStraightStart
    ? polarPoint((rIn0 + rOut0) / 2, t0)
    : polarPoint(Math.sqrt(rIn0 * rOut0) * 1.02, t0 - curveBias)
  const ctrl1 = useStraightEnd
    ? polarPoint((rIn1 + rOut1) / 2, t1)
    : polarPoint(Math.sqrt(rIn1 * rOut1) * 1.02, t1 - curveBias)

  ptsSample.push(ctrl0, ctrl1)

  const cmds = [`M ${fmt(outerPts[0].x)} ${fmt(outerPts[0].y)}`]
  for (let i = 1; i < outerPts.length; i += 1) {
    cmds.push(`L ${fmt(outerPts[i].x)} ${fmt(outerPts[i].y)}`)
  }
  const lastIn = innerPts[innerPts.length - 1]
  if (useStraightEnd) {
    cmds.push(`L ${fmt(lastIn.x)} ${fmt(lastIn.y)}`)
  } else {
    cmds.push(`Q ${fmt(ctrl1.x)} ${fmt(ctrl1.y)} ${fmt(lastIn.x)} ${fmt(lastIn.y)}`)
  }
  for (let i = innerPts.length - 2; i >= 0; i -= 1) {
    cmds.push(`L ${fmt(innerPts[i].x)} ${fmt(innerPts[i].y)}`)
  }
  if (useStraightStart) {
    cmds.push(`L ${fmt(outerPts[0].x)} ${fmt(outerPts[0].y)}`, 'Z')
  } else {
    cmds.push(`Q ${fmt(ctrl0.x)} ${fmt(ctrl0.y)} ${fmt(outerPts[0].x)} ${fmt(outerPts[0].y)}`, 'Z')
  }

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
  const midRIn = innerWallRadius(midTheta, isFirstTurn)
  const midROut = spiralRadius(midTheta)
  const centerPt = polarPoint((midRIn + midROut) / 2, midTheta)

  // 内圈腔室采用更紧凑裁剪边距以最大化展示实景主体细节
  const pad = isFirstTurn ? 3 : 5
  const progress = idx / (CHAMBER_COUNT - 1)
  const cutDist = 1.15 + progress * 2.05
  const hoverDist = 5.4 + progress * 5.2

  return {
    pathD: cmds.join(' '),
    bbox: {
      x: Number((minX - pad).toFixed(2)),
      y: Number((minY - pad).toFixed(2)),
      w: Number((maxX - minX + pad * 2).toFixed(2)),
      h: Number((maxY - minY + pad * 2).toFixed(2)),
    },
    centerPt,
    cutDx: Number((Math.cos(midAngle) * cutDist).toFixed(2)),
    cutDy: Number((Math.sin(midAngle) * cutDist).toFixed(2)),
    hoverDx: Number((Math.cos(midAngle) * hoverDist).toFixed(2)),
    hoverDy: Number((Math.sin(midAngle) * hoverDist).toFixed(2)),
  }
}

const photoChambers = orderedPhotos.map((photo, idx) => {
  const t0 = THETA_START + idx * D_THETA
  return {
    idx,
    stepNum: String(idx + 1).padStart(2, '0'),
    clipId: `szu-conch-clip-${idx + 1}`,
    photo,
    ...buildChamberGeometry(idx, t0, t0 + D_THETA, 18),
  }
})

const spiralSpinePathD = (() => {
  const totalSteps = 200
  const cmds = []
  for (let i = 0; i <= totalSteps; i += 1) {
    const th = THETA_START + ((THETA_END - THETA_START) * i) / totalSteps
    const p = polarPoint(spiralRadius(th) + 4.4, th)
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
const chamberEls = []

function setChamberRef(el, idx) {
  if (el) chamberEls[idx] = el
  else chamberEls[idx] = null
}

let stageTouchStartX = null
let stageTouchStartY = null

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
  for (const offset of [0, 1, -1, 2, -2, 3, -3]) {
    preloadPhotoByIndex((centerIdx + offset + CHAMBER_COUNT) % CHAMBER_COUNT)
  }
}

function isPhotoPreloaded(src) {
  const cached = src ? preloadedImageCache.get(src) : null
  return Boolean(cached && cached.complete && cached.naturalWidth > 0)
}

const focusedChamber = computed(() => {
  const targetIdx = hoveredChamberIdx.value >= 0 ? hoveredChamberIdx.value : activeChamberIdx.value
  return photoChambers[targetIdx] || photoChambers[CHAMBER_COUNT - 1]
})

function chamberStyle(chamber) {
  const isFocused =
    hoveredChamberIdx.value === chamber.idx ||
    (hoveredChamberIdx.value < 0 && activeChamberIdx.value === chamber.idx)
  return {
    '--stagger-ms': `${chamber.idx * 24}ms`,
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

function handleChamberFocus(idx) {
  activeChamberIdx.value = idx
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
  }, 80)

  settleTimer = setTimeout(() => {
    isSettled.value = true
    settleTimer = null
  }, 920)

  replayTimer = setTimeout(() => {
    isReplaying.value = false
    replayTimer = null
  }, 960)
}

const replaySpiral = triggerSpiralUnfurl

function openPhotoLightbox(idx) {
  resetStageTouch()
  const safeIdx =
    typeof idx === 'number' && idx >= 0 && idx < CHAMBER_COUNT ? idx : focusedChamber.value.idx
  activeChamberIdx.value = safeIdx
  lightboxIdx.value = safeIdx
  preloadAdjacentPhotos(safeIdx)
  isUnfurled.value = true
  isSettled.value = true
  lightboxOpen.value = true
}

function handleLightboxSelect(idx) {
  if (idx < 0 || idx >= CHAMBER_COUNT) return
  lightboxIdx.value = idx
  activeChamberIdx.value = idx
  preloadAdjacentPhotos(idx)
}

function resetStageTouch() {
  stageTouchStartX = null
  stageTouchStartY = null
}

function handleStageTouchStart(e) {
  if (lightboxOpen.value || e.touches?.length !== 1) {
    resetStageTouch()
    return
  }
  stageTouchStartX = e.touches[0].clientX
  stageTouchStartY = e.touches[0].clientY
}

function handleStageTouchEnd(e) {
  if (lightboxOpen.value || stageTouchStartX === null || stageTouchStartY === null) {
    resetStageTouch()
    return
  }
  const touch = e.changedTouches?.[0]
  if (!touch) {
    resetStageTouch()
    return
  }
  const dx = touch.clientX - stageTouchStartX
  const dy = touch.clientY - stageTouchStartY
  resetStageTouch()
  if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy)) {
    stepChamber(dx < 0 ? 1 : -1)
  }
}

function selectChamber(idx, { focusEl = false } = {}) {
  if (idx < 0 || idx >= CHAMBER_COUNT) return
  activeChamberIdx.value = idx
  hoveredChamberIdx.value = -1
  preloadPhotoByIndex(idx)
  preloadPhotoByIndex((idx + 1) % CHAMBER_COUNT)
  preloadPhotoByIndex((idx - 1 + CHAMBER_COUNT) % CHAMBER_COUNT)
  if (focusEl) {
    const targetEl = chamberEls[idx]
    if (targetEl && typeof targetEl.focus === 'function') {
      try {
        targetEl.focus({ preventScroll: true })
      } catch {}
    }
  }
}

function stepChamber(delta) {
  selectChamber((activeChamberIdx.value + delta + CHAMBER_COUNT) % CHAMBER_COUNT)
}

function handleChamberKeydown(e, idx) {
  if (lightboxOpen.value) return
  if (e.key === 'ArrowLeft') {
    e.preventDefault()
    e.stopPropagation()
    selectChamber((idx - 1 + CHAMBER_COUNT) % CHAMBER_COUNT, { focusEl: true })
  } else if (e.key === 'ArrowRight') {
    e.preventDefault()
    e.stopPropagation()
    selectChamber((idx + 1) % CHAMBER_COUNT, { focusEl: true })
  } else if (e.key === 'Home') {
    e.preventDefault()
    e.stopPropagation()
    selectChamber(0, { focusEl: true })
  } else if (e.key === 'End') {
    e.preventDefault()
    e.stopPropagation()
    selectChamber(CHAMBER_COUNT - 1, { focusEl: true })
  } else if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault()
    e.stopPropagation()
    openPhotoLightbox(idx)
  }
}

function handleStageKeydown(e) {
  if (lightboxOpen.value) return
  if (e.key === 'ArrowLeft') {
    e.preventDefault()
    stepChamber(-1)
  } else if (e.key === 'ArrowRight') {
    e.preventDefault()
    stepChamber(1)
  } else if (e.key === 'Home') {
    e.preventDefault()
    selectChamber(0)
  } else if (e.key === 'End') {
    e.preventDefault()
    selectChamber(CHAMBER_COUNT - 1)
  } else if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) {
    e.preventDefault()
    openPhotoLightbox(focusedChamber.value.idx)
  }
}

watch([lightboxOpen, lightboxIdx], ([open, idx]) => {
  if (open) preloadAdjacentPhotos(idx)
})

onMounted(() => {
  preloadAdjacentPhotos(CHAMBER_COUNT - 1)
  if (prefersReducedMotion()) {
    isUnfurled.value = true
    isSettled.value = true
    return
  }
  unfurlTimer = setTimeout(() => {
    isUnfurled.value = true
    unfurlTimer = null
  }, 80)
  settleTimer = setTimeout(() => {
    isSettled.value = true
    settleTimer = null
  }, 920)
})

onBeforeUnmount(() => {
  if (unfurlTimer) clearTimeout(unfurlTimer)
  if (settleTimer) clearTimeout(settleTimer)
  if (replayTimer) clearTimeout(replayTimer)
  resetStageTouch()
  chamberEls.length = 0
  preloadedImageCache.clear()
})
</script>

<template>
  <div class="conch-gallery-shell" aria-label="深圳大学与人工智能学院20腔黄金对数海螺实景画廊">
    <div
      class="conch-svg-stage"
      role="region"
      tabindex="0"
      aria-label="20腔黄金对数海螺交互舞台，可使用左右方向键、Home、End 切换腔室，按回车或空格放大查看高清大图"
      @keydown="handleStageKeydown"
      @touchstart.passive="handleStageTouchStart"
      @touchend.passive="handleStageTouchEnd"
      @touchcancel.passive="resetStageTouch"
    >
      <svg
        class="conch-svg"
        :class="{
          'is-unfurled': isUnfurled,
          'is-settled': isSettled,
          'has-hover': hoveredChamberIdx >= 0,
        }"
        :viewBox="`0 0 ${SVG_W} ${SVG_H}`"
        role="img"
        :aria-label="`由${CHAMBER_COUNT}块深圳大学与人工智能学院校园实景照片全满格拼构而成的黄金对数海螺螺旋，点击任意腔室可放大查看高清原图`"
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
            <stop offset="56%" stop-color="#E3B767" stop-opacity="0.68" />
            <stop offset="100%" stop-color="#7A0C35" stop-opacity="0" />
          </radialGradient>
        </defs>

        <circle :cx="CX" :cy="CY" r="224" class="conch-orbit-ring" aria-hidden="true" />
        <circle :cx="CX" :cy="CY" r="136" class="conch-orbit-ring is-inner" aria-hidden="true" />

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

        <g class="conch-photo-chambers">
          <g
            v-for="ch in photoChambers"
            :key="ch.photo.id"
            :ref="(el) => setChamberRef(el, ch.idx)"
            class="conch-chamber-piece"
            :class="{
              'is-active':
                hoveredChamberIdx === ch.idx ||
                (hoveredChamberIdx < 0 && activeChamberIdx === ch.idx),
            }"
            :style="chamberStyle(ch)"
            role="button"
            tabindex="0"
            :aria-current="focusedChamber.idx === ch.idx ? 'true' : undefined"
            :aria-label="`螺壳腔室 ${ch.stepNum}/${CHAMBER_COUNT}：${ch.photo.title}（${ch.photo.campus}），左右方向键切换腔室，点击或回车放大查看高清大图`"
            @mouseenter="handleChamberHover(ch.idx)"
            @mouseleave="hoveredChamberIdx = -1"
            @focus="handleChamberFocus(ch.idx)"
            @blur="hoveredChamberIdx = -1"
            @click="openPhotoLightbox(ch.idx)"
            @keydown="handleChamberKeydown($event, ch.idx)"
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
                v-if="ch.idx >= 10"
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
          aria-label="点击海螺中心深大珍珠金核重播20腔螺旋绽放动效"
          @click="triggerSpiralUnfurl"
          @keydown.enter.prevent="triggerSpiralUnfurl"
          @keydown.space.prevent="triggerSpiralUnfurl"
        >
          <circle :cx="CX" :cy="CY" r="12" fill="transparent" />
          <circle :cx="CX" :cy="CY" r="16" fill="url(#szu-conch-pearl-glow)" class="pearl-ambient-glow" />
          <circle :cx="CX" :cy="CY" r="7.5" class="pearl-pulse-ring" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="7.5" class="pearl-pulse-ring is-delayed" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="10.2" class="pearl-rotary-ring" aria-hidden="true" />
          <circle :cx="CX" :cy="CY" r="7.2" class="pearl-core-outer" />
          <circle :cx="CX" :cy="CY" r="3.1" class="pearl-core-dot" />
        </g>
      </svg>
    </div>

    <div v-if="focusedChamber" class="conch-caption-dock">
      <span class="sr-only conch-sr-only" aria-live="polite">
        当前腔室 {{ focusedChamber.stepNum }}/{{ CHAMBER_COUNT }}：{{ focusedChamber.photo.title }}（{{ focusedChamber.photo.campus }}）
      </span>
      <span class="dock-progress-rail" aria-hidden="true">
        <span
          class="dock-progress-fill"
          :style="{ transform: `scaleX(${(focusedChamber.idx + 1) / CHAMBER_COUNT})` }"
        />
      </span>

      <button
        type="button"
        class="dock-preview-trigger"
        :aria-label="`点击全览放大：${focusedChamber.photo.title}`"
        :title="`${focusedChamber.photo.title}（${focusedChamber.photo.campus}）· 点击全览放大高清大图`"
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
          <span class="dock-step-badge tabular-nums">
            {{ focusedChamber.stepNum }}/{{ CHAMBER_COUNT }}
          </span>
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

      <div class="dock-nav-btns" role="group" aria-label="切换、重播或全览放大海螺腔室实景照片">
        <button
          type="button"
          class="dock-zoom-btn"
          aria-label="全览放大当前校园实景照片"
          title="全览放大"
          @click="openPhotoLightbox(focusedChamber.idx)"
        >
          <ZoomIn :size="14" aria-hidden="true" />
          <span>全览放大</span>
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
        <button
          type="button"
          class="dock-arrow-btn dock-replay-btn"
          :class="{ 'is-replaying': isReplaying }"
          :aria-busy="isReplaying ? 'true' : undefined"
          aria-label="重播海螺展开动画"
          title="重播海螺展开动画"
          @click="replaySpiral"
        >
          <RotateCcw :size="14" :stroke-width="2.1" class="dock-replay-icon" aria-hidden="true" />
        </button>
      </div>
    </div>

    <ConchPhotoLightbox
      :open="lightboxOpen"
      :current-index="lightboxIdx"
      :chambers="photoChambers"
      :is-photo-preloaded="isPhotoPreloaded"
      @close="lightboxOpen = false"
      @select="handleLightboxSelect"
    />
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

.conch-sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.conch-svg-stage {
  position: relative;
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  touch-action: pan-y;
  outline: none;
}

.conch-svg-stage:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 6px;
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
  stroke-width: 4.2;
  stroke-linecap: round;
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  opacity: 0;
  transition:
    stroke-dashoffset 780ms var(--ease-out-quart),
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
  stroke-width: 1.3;
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  transition:
    stroke-dashoffset 740ms var(--ease-out-quart),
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
    opacity: 0.4;
  }
}

@keyframes conchSpineLineBreathe {
  0%,
  100% {
    stroke-opacity: 0.5;
  }
  50% {
    stroke-opacity: 0.86;
  }
}

.conch-chamber-piece {
  cursor: zoom-in;
  outline: none;
  transform-origin: var(--origin-x) var(--origin-y);
  opacity: 0;
  transform: translate(0px, 0px) scale(0.74) rotate(-14deg);
  transition:
    opacity 260ms var(--ease-out-quart) var(--stagger-ms, 0ms),
    transform 340ms var(--ease-out-expo) var(--stagger-ms, 0ms),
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
  filter: brightness(0.82) saturate(0.86);
}

.conch-svg.is-unfurled .conch-chamber-piece:hover,
.conch-svg.is-unfurled .conch-chamber-piece.is-active {
  filter: drop-shadow(0 10px 18px rgba(10, 4, 8, 0.5));
}

.chamber-lift-layer {
  transform-origin: var(--piece-cx) var(--piece-cy);
  transform: scale(1);
  transition: transform 280ms var(--ease-out-expo);
}

.conch-svg.is-unfurled .conch-chamber-piece:hover .chamber-lift-layer,
.conch-svg.is-unfurled .conch-chamber-piece.is-active .chamber-lift-layer {
  transform: scale(1.032);
}

.chamber-backing {
  fill: #4A0822;
}

.chamber-photo-img {
  pointer-events: none;
}

.chamber-glaze {
  fill: rgba(22, 6, 14, 0.12);
  transition: fill 240ms var(--ease-out-quart);
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) .chamber-glaze {
  fill: rgba(18, 4, 11, 0.24);
}

.conch-chamber-piece:hover .chamber-glaze,
.conch-chamber-piece.is-active .chamber-glaze {
  fill: rgba(22, 6, 14, 0);
}

.chamber-rim-glow {
  fill: none;
  stroke: rgba(246, 214, 142, 0.44);
  stroke-width: 3.2;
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
  stroke: rgba(232, 207, 160, 0.44);
  stroke-width: 1.05;
  stroke-linejoin: round;
  transition:
    stroke 240ms var(--ease-out-quart),
    stroke-width 240ms var(--ease-out-quart);
}

.conch-svg.is-settled.has-hover .conch-chamber-piece:not(.is-active) .chamber-border {
  stroke: rgba(232, 207, 160, 0.26);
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
  font-size: 11.5px;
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
  opacity: 0.52;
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
  transition:
    transform 280ms var(--ease-out-quart),
    opacity 280ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-ambient-glow,
.conch-pearl-trigger:focus-visible .pearl-ambient-glow {
  transform: scale(1.18);
}

.pearl-pulse-ring {
  fill: none;
  stroke: rgba(246, 214, 142, 0.62);
  stroke-width: 1;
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
    transform: scale(2.2);
  }
}

.pearl-rotary-ring {
  fill: none;
  stroke: rgba(246, 214, 142, 0.56);
  stroke-width: 1.05;
  stroke-dasharray: 8 5 3 5;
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
  stroke-width: 1.4;
  transform: rotate(90deg) scale(1.08);
}

.conch-pearl-trigger.is-replaying .pearl-rotary-ring {
  stroke: #FFE7B3;
  stroke-width: 1.5;
  animation: pearlReplaySpin 860ms var(--ease-out-expo);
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
  fill: rgba(117, 0, 50, 0.92);
  stroke: #FFE7B3;
  stroke-width: 1.6;
  transform-origin: var(--origin-x) var(--origin-y);
  transition:
    stroke-width 200ms var(--ease-out-quart),
    fill 200ms var(--ease-out-quart),
    transform 240ms var(--ease-out-quart);
}

.conch-pearl-trigger:hover .pearl-core-outer,
.conch-pearl-trigger:focus-visible .pearl-core-outer {
  fill: rgba(138, 12, 62, 0.98);
  stroke-width: 2.1;
  transform: scale(1.08);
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
  position: relative;
  width: 100%;
  max-width: 680px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 16px 12px;
  background: linear-gradient(135deg, rgba(64, 4, 28, 0.78) 0%, rgba(42, 4, 22, 0.72) 100%);
  backdrop-filter: blur(16px) saturate(135%);
  -webkit-backdrop-filter: blur(16px) saturate(135%);
  border: 1px solid rgba(246, 212, 139, 0.26);
  box-shadow:
    inset 0 1px 0 rgba(255, 244, 218, 0.14),
    0 10px 28px -8px rgba(14, 2, 8, 0.48),
    0 2px 8px rgba(14, 2, 8, 0.22);
  transition:
    border-color 220ms var(--ease-out-quart),
    box-shadow 220ms var(--ease-out-quart);
}

.dock-progress-rail {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background-color: rgba(246, 212, 139, 0.18);
  overflow: hidden;
  pointer-events: none;
}

.dock-progress-fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  background: linear-gradient(90deg, rgba(227, 183, 103, 0.78) 0%, #FFE4A8 100%);
  transition: transform 260ms var(--ease-out-expo);
}

.conch-caption-dock:hover {
  border-color: rgba(246, 212, 139, 0.42);
  box-shadow:
    inset 0 1px 0 rgba(255, 244, 218, 0.2),
    0 12px 32px -8px rgba(14, 2, 8, 0.56);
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
  background-color: rgba(18, 33, 56, 0.92);
  color: #FFF7E4;
  font-family: var(--font-mono);
  font-size: 11.5px;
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
  flex-wrap: nowrap;
  gap: 5px;
  flex-shrink: 0;
}

.dock-zoom-btn {
  height: 32px;
  padding: 0 10px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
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
  flex-shrink: 0;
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
    color 160ms var(--ease-out-quart),
    transform 140ms var(--ease-out-quart);
}

.dock-arrow-btn:hover {
  background-color: rgba(227, 183, 103, 0.26);
  border-color: #E3B767;
}

.dock-replay-btn {
  border-color: rgba(246, 212, 139, 0.36);
  background-color: rgba(122, 12, 53, 0.36);
  color: #F7E4BA;
}

.dock-replay-btn:hover {
  background-color: rgba(227, 183, 103, 0.26);
  border-color: #E3B767;
  color: #FFFFFF;
}

.dock-replay-icon {
  display: block;
  transition: transform 280ms var(--ease-out-expo);
}

.dock-replay-btn:hover .dock-replay-icon {
  transform: rotate(-36deg);
}

.dock-replay-btn.is-replaying {
  border-color: #E3B767;
  background-color: rgba(227, 183, 103, 0.24);
  color: #FFE8B6;
}

.dock-replay-btn.is-replaying .dock-replay-icon {
  animation: dockReplaySpin 760ms var(--ease-out-expo);
}

@keyframes dockReplaySpin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(-360deg);
  }
}

@media (max-width: 1280px) {
  .conch-gallery-shell {
    gap: 12px;
  }

  .conch-svg {
    max-width: 650px;
    max-height: 58vh;
  }

  .conch-caption-dock {
    max-width: 600px;
    padding: 11px 14px 10px;
  }

  .dock-thumb-frame {
    width: 88px;
    height: 54px;
  }

  .dock-title-line {
    font-size: 15px;
  }
}

@media (max-width: 600px) {
  .conch-caption-dock {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    padding: 11px 12px 10px;
  }

  .dock-preview-trigger {
    width: 100%;
    gap: 10px;
  }

  .dock-thumb-frame {
    width: 76px;
    height: 48px;
  }

  .dock-title-line {
    font-size: 14.5px;
  }

  .dock-nav-btns {
    width: 100%;
    justify-content: space-between;
    gap: 6px;
  }

  .dock-zoom-btn {
    flex: 1;
    min-width: 0;
    justify-content: center;
  }
}

@media (prefers-reduced-motion: reduce) {
  .conch-spine-glow,
  .conch-spine-line,
  .conch-chamber-piece,
  .chamber-lift-layer,
  .chamber-rim-glow,
  .pearl-ambient-glow,
  .pearl-rotary-ring,
  .pearl-core-outer,
  .pearl-core-dot,
  .dock-progress-fill,
  .dock-replay-icon,
  .dock-thumb-img,
  .dock-thumb-fade-enter-active,
  .dock-thumb-fade-leave-active,
  .dock-copy-fade-enter-active,
  .dock-copy-fade-leave-active {
    transition: none !important;
    animation: none !important;
  }

  .conch-spine-line,
  .conch-chamber-piece {
    opacity: 1 !important;
  }

  .conch-spine-glow {
    stroke-dashoffset: 0 !important;
    opacity: 0.22 !important;
  }

  .pearl-pulse-ring {
    animation: none !important;
    opacity: 0 !important;
  }

  .conch-spine-line {
    stroke-dashoffset: 0 !important;
  }

  .conch-chamber-piece {
    transform: translate(var(--tx, 0px), var(--ty, 0px)) scale(1) rotate(0deg) !important;
  }

  .chamber-lift-layer,
  .dock-replay-btn:hover .dock-replay-icon,
  .dock-thumb-fade-enter-from,
  .dock-thumb-fade-leave-to,
  .dock-copy-fade-enter-from,
  .dock-copy-fade-leave-to {
    transform: none !important;
  }
}
</style>
