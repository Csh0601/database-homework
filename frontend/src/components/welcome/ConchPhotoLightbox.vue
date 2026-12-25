<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { prefersReducedMotion } from '../../composables/useMotion'
import { useFocusTrap } from '../../composables/useFocusTrap'

const props = defineProps({
  open: {
    type: Boolean,
    default: false,
  },
  currentIndex: {
    type: Number,
    default: 0,
  },
  chambers: {
    type: Array,
    required: true,
  },
  isPhotoPreloaded: {
    type: Function,
    default: null,
  },
})

const emit = defineEmits(['close', 'select'])

const loadedPhotoIds = reactive(new Set())
const imgRef = ref(null)
const lightboxBackdropRef = ref(null)
const lightboxCloseBtnRef = ref(null)
const filmstripRef = ref(null)

let lastFocusedElement = null
let savedBodyOverflow = ''
let hasBodyScrollLock = false
let lightboxTouchStartX = null
let lightboxTouchStartY = null

const totalCount = computed(() => props.chambers.length)

const activeChamber = computed(() => {
  if (props.chambers.length === 0) return null
  return props.chambers[props.currentIndex] || props.chambers[props.chambers.length - 1]
})

function markPhotoLoaded(photoId) {
  if (photoId === undefined || photoId === null || photoId === '') return
  loadedPhotoIds.add(String(photoId))
}

function isPhotoLoaded(photoId) {
  if (photoId === undefined || photoId === null || photoId === '') return false
  return loadedPhotoIds.has(String(photoId))
}

const isActivePhotoLoaded = computed(() => isPhotoLoaded(activeChamber.value?.photo?.id))

function handlePhotoLoadOrError(event) {
  const photoId = event?.currentTarget?.dataset?.photoId ?? activeChamber.value?.photo?.id
  markPhotoLoaded(photoId)
}

function syncChamberPreloadState(idx) {
  const photo = props.chambers[idx]?.photo
  if (!photo?.src || typeof props.isPhotoPreloaded !== 'function') return
  if (props.isPhotoPreloaded(photo.src)) {
    markPhotoLoaded(photo.id)
  }
}

function syncActivePhotoLoadState() {
  const photo = activeChamber.value?.photo
  if (!photo) return
  if (typeof props.isPhotoPreloaded === 'function' && photo.src && props.isPhotoPreloaded(photo.src)) {
    markPhotoLoaded(photo.id)
    return
  }
  if (isPhotoLoaded(photo.id)) return
  nextTick(() => {
    const imgEl = imgRef.value
    if (!imgEl) return
    const renderedId = imgEl.dataset?.photoId
    if (renderedId && renderedId !== String(photo.id)) return
    if (imgEl.complete && imgEl.naturalWidth > 0) {
      markPhotoLoaded(photo.id)
    }
  })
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

function scrollActiveThumbIntoView(instant = false) {
  nextTick(() => {
    const activeThumb = filmstripRef.value?.querySelector('[aria-current="true"]')
    if (!activeThumb || typeof activeThumb.scrollIntoView !== 'function') return
    activeThumb.scrollIntoView({
      inline: 'center',
      block: 'nearest',
      behavior: instant || prefersReducedMotion() ? 'auto' : 'smooth',
    })
  })
}

function resetLightboxTouch() {
  lightboxTouchStartX = null
  lightboxTouchStartY = null
}

function handleLightboxTouchStart(e) {
  if (!props.open || e.touches?.length !== 1) {
    resetLightboxTouch()
    return
  }
  lightboxTouchStartX = e.touches[0].clientX
  lightboxTouchStartY = e.touches[0].clientY
}

function handleLightboxTouchEnd(e) {
  if (!props.open || lightboxTouchStartX === null || lightboxTouchStartY === null) {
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
  if (!props.open) return
  emit('close')
}

function selectLightboxChamber(idx) {
  if (idx < 0 || idx >= totalCount.value) return
  if (props.currentIndex !== idx) {
    syncChamberPreloadState(idx)
    emit('select', idx)
  }
  scrollActiveThumbIntoView(false)
}

function stepLightbox(delta) {
  const count = totalCount.value
  if (count === 0) return
  selectLightboxChamber((props.currentIndex + delta + count) % count)
}

watch(
  () => props.open,
  (isOpen, wasOpen) => {
    if (isOpen && !wasOpen) {
      if (typeof document !== 'undefined') lastFocusedElement = document.activeElement
      syncActivePhotoLoadState()
      lockBodyScroll()
      nextTick(() => {
        lightboxCloseBtnRef.value?.focus({ preventScroll: true })
        scrollActiveThumbIntoView(true)
      })
    } else if (!isOpen && wasOpen) {
      resetLightboxTouch()
      unlockBodyScroll()
      const el = lastFocusedElement
      lastFocusedElement = null
      if (el && typeof el.focus === 'function') {
        nextTick(() => {
          if (typeof document !== 'undefined' && document.activeElement !== el && document.contains(el)) {
            try {
              el.focus({ preventScroll: true })
            } catch {}
          }
        })
      }
    }
  },
)

watch(
  activeChamber,
  () => {
    if (!props.open) return
    syncActivePhotoLoadState()
    scrollActiveThumbIntoView(false)
  },
)

useFocusTrap({
  activeRef: () => props.open,
  containerRef: lightboxBackdropRef,
  onEscape: closePhotoLightbox,
})

function handleLightboxKeydown(e) {
  if (!props.open) return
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
    selectLightboxChamber(totalCount.value - 1)
  }
}

onMounted(() => {
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleLightboxKeydown)
  }
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleLightboxKeydown)
  }
  unlockBodyScroll()
  resetLightboxTouch()
  lastFocusedElement = null
})
</script>

<template>
  <Teleport to="body">
    <Transition name="conch-lightbox">
      <div
        v-if="open && activeChamber"
        ref="lightboxBackdropRef"
        class="conch-lightbox-backdrop"
        role="dialog"
        aria-modal="true"
        tabindex="-1"
        :aria-label="`${activeChamber.photo.title}（第 ${activeChamber.stepNum} 张，共 ${totalCount} 张高清实景大图）`"
        @click.self="closePhotoLightbox"
      >
        <span class="lightbox-progress-rail" aria-hidden="true">
          <span
            class="lightbox-progress-fill"
            :style="{ transform: `scaleX(${(currentIndex + 1) / totalCount})` }"
          />
        </span>

        <div class="conch-lightbox-panel" @click.self="closePhotoLightbox">
          <header class="lightbox-header">
            <div class="lightbox-header-left">
              <span class="lightbox-index-badge tabular-nums">
                {{ activeChamber.stepNum }} / {{ totalCount }}
              </span>
              <span class="lightbox-campus-pill" :title="activeChamber.photo.campus">
                {{ activeChamber.photo.campus }}
              </span>
            </div>

            <button
              ref="lightboxCloseBtnRef"
              type="button"
              class="lightbox-close-btn"
              aria-keyshortcuts="Escape"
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
              aria-keyshortcuts="ArrowLeft"
              aria-label="上一张高清大图 (左方向键)"
              title="上一张 (←)"
              @click.stop="stepLightbox(-1)"
            >
              <ChevronLeft :size="28" :stroke-width="2.2" aria-hidden="true" />
            </button>

            <figure
              class="lightbox-figure"
              :class="{ 'is-loading': !isActivePhotoLoaded }"
              @touchstart.passive="handleLightboxTouchStart"
              @touchend.passive="handleLightboxTouchEnd"
              @touchcancel.passive="resetLightboxTouch"
            >
              <span v-if="!isActivePhotoLoaded" class="lightbox-loading-bar" aria-hidden="true" />
              <Transition name="lightbox-photo">
                <img
                  ref="imgRef"
                  :key="activeChamber.photo.id"
                  :data-photo-id="String(activeChamber.photo.id)"
                  :src="activeChamber.photo.src"
                  :alt="activeChamber.photo.title"
                  class="lightbox-main-img"
                  :class="{ 'is-loaded': isPhotoLoaded(activeChamber.photo.id) }"
                  draggable="false"
                  decoding="async"
                  @load="handlePhotoLoadOrError"
                  @error="handlePhotoLoadOrError"
                />
              </Transition>
            </figure>

            <button
              type="button"
              class="lightbox-nav-btn is-next"
              aria-keyshortcuts="ArrowRight"
              aria-label="下一张高清大图 (右方向键)"
              title="下一张 (→)"
              @click.stop="stepLightbox(1)"
            >
              <ChevronRight :size="28" :stroke-width="2.2" aria-hidden="true" />
            </button>
          </div>

          <div class="lightbox-caption">
            <Transition name="lightbox-caption-fade" mode="out-in">
              <div :key="activeChamber.photo.id" class="lightbox-caption-inner">
                <h2 class="lightbox-photo-title" :title="activeChamber.photo.title">
                  {{ activeChamber.photo.title }}
                </h2>
                <p class="lightbox-photo-subtitle" :title="activeChamber.photo.subtitle">
                  {{ activeChamber.photo.subtitle }}
                </p>
              </div>
            </Transition>
          </div>

          <nav
            ref="filmstripRef"
            class="lightbox-filmstrip"
            :aria-label="`${totalCount} 张深圳大学与人工智能学院校园实景大图胶片条快速切换`"
          >
            <button
              v-for="ch in chambers"
              :key="`film-${ch.photo.id}`"
              type="button"
              class="lightbox-thumb-btn"
              :class="{ 'is-current': currentIndex === ch.idx }"
              :aria-label="`第 ${ch.stepNum} 张：${ch.photo.title}`"
              :aria-current="currentIndex === ch.idx ? 'true' : undefined"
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
</template>

<style scoped>
.conch-lightbox-backdrop {
  position: fixed;
  inset: 0;
  z-index: calc(var(--z-modal, 1200) + 60);
  background-color: rgba(18, 9, 15, 0.92);
  backdrop-filter: blur(18px) saturate(125%);
  -webkit-backdrop-filter: blur(18px) saturate(125%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(14px, 2.2vh, 26px) clamp(14px, 2.8vw, 36px);
  overscroll-behavior: contain;
  user-select: none;
  outline: none;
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
  gap: clamp(10px, 1.4vh, 15px);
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
  font-size: 11.5px;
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
  max-height: min(68vh, calc(100dvh - 294px));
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
  transition:
    opacity 240ms var(--ease-out-quart),
    transform 260ms var(--ease-out-expo);
}

.lightbox-photo-leave-active {
  position: absolute;
  pointer-events: none;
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
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.36);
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
  border: 1px solid rgba(232, 207, 160, 0.22);
  border-top: 2px solid var(--brass-bright);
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
  display: flex;
  align-items: center;
  gap: 8px;
  overflow-x: auto;
  overflow-y: hidden;
  scroll-behavior: smooth;
  scroll-snap-type: x proximity;
  padding: 6px 2px 8px;
  scrollbar-width: thin;
  scrollbar-color: rgba(227, 183, 103, 0.45) rgba(255, 255, 255, 0.06);
}

.lightbox-filmstrip::-webkit-scrollbar {
  height: 5px;
}

.lightbox-filmstrip::-webkit-scrollbar-track {
  background-color: rgba(255, 255, 255, 0.06);
}

.lightbox-filmstrip::-webkit-scrollbar-thumb {
  background-color: rgba(227, 183, 103, 0.45);
}

.lightbox-thumb-btn {
  position: relative;
  flex: 0 0 76px;
  width: 76px;
  height: 46px;
  scroll-snap-align: center;
  border: 1px solid rgba(255, 244, 218, 0.2);
  background-color: #1A0E16;
  overflow: hidden;
  cursor: pointer;
  opacity: 0.58;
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
  box-shadow: 0 8px 18px -4px rgba(0, 0, 0, 0.65);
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
  background-color: rgba(24, 47, 83, 0.9);
  color: #F4EFE6;
  font-family: var(--font-mono);
  font-size: 11.5px;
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

@media (max-height: 820px) {
  .lightbox-main-img {
    max-height: calc(100dvh - 252px);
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

  .lightbox-filmstrip {
    padding: 4px 2px 6px;
  }

  .lightbox-thumb-btn {
    flex: 0 0 68px;
    width: 68px;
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
    max-height: min(60vh, calc(100dvh - 266px));
  }

  .lightbox-thumb-btn {
    flex: 0 0 64px;
    width: 64px;
    height: 40px;
  }
}

@media (prefers-reduced-motion: reduce) {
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

  .lightbox-filmstrip {
    scroll-behavior: auto;
  }

  .lightbox-main-img {
    opacity: 1 !important;
  }

  .lightbox-loading-bar,
  .lightbox-loading-bar::after {
    animation: none !important;
  }

  .conch-lightbox-enter-from .conch-lightbox-panel,
  .conch-lightbox-leave-to .conch-lightbox-panel,
  .lightbox-photo-enter-from,
  .lightbox-photo-leave-to,
  .lightbox-caption-fade-enter-from,
  .lightbox-caption-fade-leave-to {
    transform: none !important;
  }
}
</style>
