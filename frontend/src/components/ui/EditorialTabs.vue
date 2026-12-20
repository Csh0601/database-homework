<script setup>
import { nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { prefersReducedMotion } from '../../composables/useMotion'

const props = defineProps({
  items: { type: Array, required: true, default: () => [] },
  modelValue: { type: [String, Number], required: true },
  size: {
    type: String,
    default: 'md',
    validator: (val) => val === 'md' || val === 'lg',
  },
  ariaLabel: { type: String, default: '视图切换' },
})

const emit = defineEmits(['update:modelValue'])

const listRef = ref(null)
const tabEls = new Map()
const indicator = reactive({
  left: 0,
  width: 0,
  visible: false,
  animated: false,
})

let resizeObserver = null
let rafId = null
let isUnmounted = false

function setTabRef(key, el) {
  if (el) {
    tabEls.set(String(key), el)
  } else {
    tabEls.delete(String(key))
  }
}

function measureIndicator(animate = true) {
  const listEl = listRef.value
  const activeEl = tabEls.get(String(props.modelValue))
  if (!listEl || !activeEl) {
    indicator.visible = false
    return
  }

  let nextLeft = activeEl.offsetLeft
  let nextWidth = activeEl.offsetWidth

  if (typeof listEl.getBoundingClientRect === 'function' && typeof activeEl.getBoundingClientRect === 'function') {
    const listRect = listEl.getBoundingClientRect()
    const activeRect = activeEl.getBoundingClientRect()
    if (activeRect.width > 0) {
      nextLeft = Math.round((activeRect.left - listRect.left) * 100) / 100
      nextWidth = Math.round(activeRect.width * 100) / 100
    }
  }

  indicator.animated = animate && indicator.visible && !prefersReducedMotion()
  indicator.left = nextLeft
  indicator.width = nextWidth
  indicator.visible = nextWidth > 0
}

function handleWindowResize() {
  scheduleMeasure(false)
}

function scheduleMeasure(animate = true) {
  if (isUnmounted || typeof window === 'undefined') return
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
  }
  rafId = window.requestAnimationFrame(() => {
    rafId = null
    if (!isUnmounted) {
      measureIndicator(animate)
    }
  })
}

function selectTab(key) {
  if (key !== props.modelValue) {
    emit('update:modelValue', key)
  }
}

function handleKeydown(event, idx) {
  const list = props.items || []
  if (!list.length) return

  let targetIdx = -1
  if (event.key === 'ArrowRight') {
    targetIdx = (idx + 1) % list.length
  } else if (event.key === 'ArrowLeft') {
    targetIdx = (idx - 1 + list.length) % list.length
  } else if (event.key === 'Home') {
    targetIdx = 0
  } else if (event.key === 'End') {
    targetIdx = list.length - 1
  }

  if (targetIdx !== -1) {
    event.preventDefault()
    const target = list[targetIdx]
    if (target) {
      selectTab(target.key)
      tabEls.get(String(target.key))?.focus()
    }
  }
}

watch(
  () => props.modelValue,
  async () => {
    await nextTick()
    if (isUnmounted) return
    scheduleMeasure(true)
    const activeEl = tabEls.get(String(props.modelValue))
    if (activeEl && typeof activeEl.scrollIntoView === 'function') {
      activeEl.scrollIntoView({
        block: 'nearest',
        inline: 'nearest',
        behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      })
    }
  },
)

watch(
  () => [props.items, props.size],
  async () => {
    await nextTick()
    if (isUnmounted) return
    scheduleMeasure(false)
  },
  { deep: true },
)

onMounted(async () => {
  await nextTick()
  if (isUnmounted) return
  measureIndicator(false)

  if (typeof ResizeObserver !== 'undefined' && listRef.value) {
    resizeObserver = new ResizeObserver(() => {
      scheduleMeasure(false)
    })
    resizeObserver.observe(listRef.value)
  }

  if (typeof window !== 'undefined') {
    window.addEventListener('resize', handleWindowResize, { passive: true })
  }

  if (typeof document !== 'undefined' && document.fonts?.ready) {
    document.fonts.ready.then(() => {
      if (!isUnmounted) {
        scheduleMeasure(false)
      }
    })
  }
})

onBeforeUnmount(() => {
  isUnmounted = true
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (typeof window !== 'undefined') {
    window.removeEventListener('resize', handleWindowResize)
    if (rafId !== null) {
      window.cancelAnimationFrame(rafId)
      rafId = null
    }
  }
  tabEls.clear()
})
</script>

<template>
  <div class="ed-tabs-shell" :class="[`ed-tabs--${size}`]">
    <div ref="listRef" class="ed-tabs-list" role="tablist" :aria-label="ariaLabel">
      <button
        v-for="(tab, idx) in items"
        :key="tab.key"
        :ref="(el) => setTabRef(tab.key, el)"
        type="button"
        role="tab"
        class="ed-tab-item"
        :class="{ 'is-active': tab.key === modelValue }"
        :aria-selected="tab.key === modelValue"
        :tabindex="tab.key === modelValue ? 0 : -1"
        :title="tab.title || tab.label"
        @click="selectTab(tab.key)"
        @keydown="handleKeydown($event, idx)"
      >
        <span class="ed-tab-label" :data-label="tab.label">
          <span class="ed-tab-label-text">{{ tab.label }}</span>
        </span>
        <span
          v-if="tab.count !== undefined && tab.count !== null"
          class="ed-tab-count"
        >
          {{ tab.count }}
        </span>
      </button>

      <span
        aria-hidden="true"
        class="ed-tabs-indicator"
        :class="{ 'is-animated': indicator.animated }"
        :style="{
          opacity: indicator.visible ? 1 : 0,
          transform: `translate3d(${indicator.left}px, 0, 0) scaleX(${indicator.width})`,
        }"
      />
    </div>
  </div>
</template>

<style scoped>
.ed-tabs-shell {
  width: 100%;
  min-width: 0;
  border-bottom: 1px solid var(--border-default);
  overflow-x: auto;
  overflow-y: hidden;
  overscroll-behavior-x: contain;
  scrollbar-width: none;
}

.ed-tabs-shell::-webkit-scrollbar {
  display: none;
}

.ed-tabs-list {
  position: relative;
  display: inline-flex;
  align-items: stretch;
  flex-wrap: nowrap;
  gap: 20px;
  min-width: 100%;
  vertical-align: bottom;
}

.ed-tabs--lg .ed-tabs-list {
  gap: 26px;
}

.ed-tab-item {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 10px 5px 11px;
  margin: 0;
  background: transparent;
  border: none;
  border-radius: var(--radius-none);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 14px;
  font-weight: 500;
  line-height: 1.35;
  letter-spacing: -0.01em;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  isolation: isolate;
  transition:
    color 180ms var(--ease-out-quart),
    transform 120ms var(--ease-out-quart);
}

.ed-tab-item::before {
  content: '';
  position: absolute;
  inset: 3px 0 2px;
  z-index: -1;
  background: linear-gradient(
    180deg,
    rgba(24, 47, 83, 0) 0%,
    rgba(24, 47, 83, 0.045) 100%
  );
  opacity: 0;
  transform: scaleY(0.86);
  transform-origin: center bottom;
  pointer-events: none;
  transition:
    opacity 180ms var(--ease-out-quart),
    transform 200ms var(--ease-out-quart);
}

.ed-tab-item.is-active::before {
  background: linear-gradient(
    180deg,
    rgba(122, 12, 53, 0) 0%,
    rgba(122, 12, 53, 0.042) 68%,
    rgba(207, 175, 112, 0.065) 100%
  );
}

.ed-tab-item:hover::before {
  opacity: 1;
  transform: scaleY(1);
}

.ed-tabs--lg .ed-tab-item {
  padding: 12px 6px 13px;
  font-size: 15px;
}

.ed-tab-label {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  white-space: nowrap;
  flex-shrink: 0;
}

.ed-tab-label-text {
  display: inline-block;
  white-space: nowrap;
  transition:
    color 200ms var(--ease-out-quart),
    transform 180ms var(--ease-out-quart);
}

.ed-tab-label::after {
  content: attr(data-label);
  height: 0;
  visibility: hidden;
  overflow: hidden;
  user-select: none;
  pointer-events: none;
  font-weight: 600;
}

.ed-tab-item:hover {
  color: var(--tech-blue);
}

.ed-tab-item:not(.is-active):hover .ed-tab-label-text {
  color: var(--accent-ink);
  transform: translate3d(0, -0.5px, 0);
}

.ed-tab-item:active {
  transform: translate3d(0, 1px, 0);
}

.ed-tab-item.is-active {
  color: var(--ink-primary);
  font-weight: 600;
}

.ed-tab-item:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.ed-tab-count {
  padding: 1px 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1.32;
  white-space: nowrap;
  flex-shrink: 0;
  color: var(--ink-muted);
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.55);
  transition:
    color 180ms var(--ease-out-quart),
    background-color 180ms var(--ease-out-quart),
    border-color 180ms var(--ease-out-quart),
    box-shadow 180ms var(--ease-out-quart),
    transform 220ms var(--ease-out-expo);
}

.ed-tab-item:hover .ed-tab-count {
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
  transform: translate3d(0, -0.5px, 0);
}

.ed-tab-item.is-active .ed-tab-count {
  color: var(--accent-ink);
  background: linear-gradient(180deg, #FCF7F9 0%, var(--accent-soft) 100%);
  border-color: var(--accent-border);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 1px 2px rgba(122, 12, 53, 0.08);
  animation: tabCountPop 260ms var(--ease-out-quart) both;
}

@keyframes tabCountPop {
  0% {
    transform: scale(0.93);
  }
  55% {
    transform: scale(1.07);
  }
  100% {
    transform: scale(1);
  }
}

.ed-tabs-indicator {
  position: absolute;
  left: 0;
  bottom: 0;
  width: 1px;
  height: 2.5px;
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent) 60%,
    var(--brass-bright) 100%
  );
  box-shadow:
    0 1px 5px rgba(122, 12, 53, 0.24),
    0 0 1px rgba(207, 175, 112, 0.48);
  transform-origin: 0 50%;
  pointer-events: none;
  will-change: transform, opacity;
}

.ed-tabs-indicator.is-animated {
  transition:
    transform 240ms var(--ease-out-expo),
    opacity 160ms var(--ease-out-quart);
}

@media (max-width: 540px) {
  .ed-tabs-list {
    gap: 14px;
  }

  .ed-tabs--lg .ed-tabs-list {
    gap: 18px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ed-tabs-indicator.is-animated,
  .ed-tab-item,
  .ed-tab-item::before,
  .ed-tab-label-text,
  .ed-tab-count {
    transition-duration: 0.01ms !important;
  }

  .ed-tab-item.is-active .ed-tab-count {
    animation: none;
  }

  .ed-tab-item:active,
  .ed-tab-item:hover .ed-tab-count,
  .ed-tab-item:not(.is-active):hover .ed-tab-label-text {
    transform: none;
  }
}
</style>
