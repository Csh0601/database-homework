<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'

let drawerSeq = 0

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  width: { type: String, default: '560px' },
  theme: {
    type: String,
    default: 'light',
    validator: (val) => val === 'light' || val === 'dark',
  },
  ariaLabel: { type: String, default: '侧边抽屉' },
})

const emit = defineEmits(['update:modelValue', 'close'])

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

const titleId = `ed-drawer-title-${++drawerSeq}`
const panelRef = ref(null)
let previouslyFocusedEl = null

function isElementVisible(el) {
  if (!(el instanceof HTMLElement)) return false
  if (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true') return false
  if (el.matches(':disabled')) return false
  if (el.closest('[hidden], [inert], [aria-hidden="true"]')) return false
  const style = window.getComputedStyle(el)
  if (style.display === 'none' || style.visibility === 'hidden' || style.visibility === 'collapse') {
    return false
  }
  return el.getClientRects().length > 0
}

function getFocusableElements(container) {
  if (!container) return []
  return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(isElementVisible)
}

function trapTabKey(event, container) {
  if (!container || typeof document === 'undefined') return
  const focusables = getFocusableElements(container)
  if (focusables.length === 0) {
    event.preventDefault()
    container.focus({ preventScroll: true })
    return
  }

  const first = focusables[0]
  const last = focusables[focusables.length - 1]
  const active = document.activeElement
  const isInside = active instanceof Node && container.contains(active)

  if (event.shiftKey) {
    const isBeforeFirst =
      isInside &&
      active !== container &&
      !focusables.includes(active) &&
      Boolean(first.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_PRECEDING)
    if (!isInside || active === container || active === first || isBeforeFirst) {
      event.preventDefault()
      last.focus({ preventScroll: true })
    }
    return
  }

  const isAfterLast =
    isInside &&
    active !== container &&
    !focusables.includes(active) &&
    Boolean(last.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_FOLLOWING)
  if (!isInside || active === container || active === last || isAfterLast) {
    event.preventDefault()
    first.focus({ preventScroll: true })
  }
}

function restoreFocus() {
  const target = previouslyFocusedEl
  previouslyFocusedEl = null
  if (target instanceof HTMLElement && typeof document !== 'undefined' && document.contains(target)) {
    target.focus({ preventScroll: true })
  }
}

function handleClose() {
  if (!props.modelValue) return
  emit('update:modelValue', false)
  emit('close')
}

function handleKeydown(event) {
  if (!props.modelValue) return
  const container = panelRef.value
  const modals =
    typeof document !== 'undefined' ? Array.from(document.querySelectorAll('[aria-modal="true"]')) : []
  const topModal = modals.length ? modals[modals.length - 1] : null
  const active = typeof document !== 'undefined' ? document.activeElement : null
  const activeModal = active instanceof Element ? active.closest('[aria-modal="true"]') : null
  if (
    container &&
    ((activeModal && activeModal !== container) || (!activeModal && topModal && topModal !== container))
  ) {
    return
  }

  if (event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    event.stopImmediatePropagation()
    handleClose()
    return
  }

  if (event.key === 'Tab') {
    trapTabKey(event, container)
  }
}

function attachKeyListener() {
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleKeydown, true)
  }
}

function detachKeyListener() {
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleKeydown, true)
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (open) {
      previouslyFocusedEl = typeof document !== 'undefined' ? document.activeElement : null
      attachKeyListener()
      await nextTick()
      if (!props.modelValue) return
      const container = panelRef.value
      const active = typeof document !== 'undefined' ? document.activeElement : null
      if (container && !(active instanceof Node && container.contains(active))) {
        container.focus({ preventScroll: true })
      }
    } else {
      detachKeyListener()
      restoreFocus()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  detachKeyListener()
  restoreFocus()
})
</script>

<template>
  <Teleport to="body">
    <Transition name="ed-drawer">
      <div
        v-if="modelValue"
        class="ed-drawer-overlay"
        @click.self="handleClose"
      >
        <aside
          ref="panelRef"
          class="ed-drawer-panel"
          :class="[`ed-drawer--${theme}`]"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="title ? titleId : undefined"
          :aria-label="!title ? ariaLabel : undefined"
          tabindex="-1"
          :style="{ '--ed-drawer-width': width }"
        >
          <header class="ed-drawer-header">
            <div class="ed-drawer-heading">
              <h2 v-if="title" :id="titleId" class="ed-drawer-title">
                {{ title }}
              </h2>
              <p v-if="subtitle" class="ed-drawer-subtitle">
                {{ subtitle }}
              </p>
            </div>
            <div class="ed-drawer-actions">
              <div v-if="$slots['header-actions']" class="ed-drawer-extra-actions">
                <slot name="header-actions" />
              </div>
              <button
                type="button"
                class="ed-drawer-close"
                aria-label="关闭抽屉"
                @click="handleClose"
              >
                <X :size="16" :stroke-width="2" aria-hidden="true" />
              </button>
            </div>
          </header>

          <div class="ed-drawer-body">
            <slot />
          </div>

          <footer v-if="$slots.footer" class="ed-drawer-footer">
            <slot name="footer" />
          </footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ed-drawer-overlay {
  position: fixed;
  inset: 0;
  z-index: 1180;
  display: flex;
  justify-content: flex-end;
  background-color: var(--backdrop-scrim);
  backdrop-filter: blur(6px);
  overflow-x: hidden;
  overscroll-behavior: contain;
}

.ed-drawer-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(100vw, var(--ed-drawer-width, 560px));
  min-width: 0;
  height: 100vh;
  max-height: 100dvh;
  padding-top: 2px;
  overflow-x: hidden;
  overflow-y: hidden;
  border-radius: var(--radius-none);
  overscroll-behavior: contain;
  font-family: var(--font-sans);
}

.ed-drawer-panel::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent) 58%, var(--brass) 84%, var(--brass-bright) 100%);
  pointer-events: none;
  z-index: 2;
}

.ed-drawer-panel:focus {
  outline: none;
}

.ed-drawer-panel:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.ed-drawer--light {
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border-left: 1px solid var(--border-default);
  box-shadow:
    inset 1px 0 0 rgba(255, 255, 255, 0.88),
    -1px 0 0 rgba(20, 28, 38, 0.08),
    -8px 0 24px -6px rgba(18, 33, 56, 0.14),
    -24px 0 56px -12px rgba(18, 33, 56, 0.18);
}

.ed-drawer--light .ed-drawer-header {
  background: linear-gradient(180deg, #F5F7FA 0%, var(--bg-subtle) 100%);
  border-bottom: 1px solid var(--border-default);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    inset 0 -1px 0 rgba(20, 28, 38, 0.03);
}

.ed-drawer--light .ed-drawer-title {
  color: var(--ink-primary);
}

.ed-drawer--light .ed-drawer-subtitle {
  color: var(--ink-secondary);
}

.ed-drawer--light .ed-drawer-footer {
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-default);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
}

.ed-drawer--light .ed-drawer-close {
  color: var(--ink-secondary);
  background-color: rgba(255, 255, 255, 0.68);
  border-color: var(--border-default);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), var(--shadow-xs);
}

.ed-drawer--light .ed-drawer-close:hover {
  background-color: #FFFFFF;
  border-color: var(--border-brand-wine);
  color: var(--accent);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), var(--shadow-sm);
}

.ed-drawer--dark {
  background-color: var(--stage-dark);
  color: var(--stage-ink);
  border-left: 1px solid var(--stage-hairline);
  box-shadow:
    inset 1px 0 0 rgba(196, 210, 230, 0.2),
    -1px 0 0 rgba(6, 12, 22, 0.55),
    -12px 0 32px -6px rgba(6, 12, 22, 0.42),
    -28px 0 64px -12px rgba(6, 12, 22, 0.48);
}

.ed-drawer--dark::before {
  background: linear-gradient(90deg, var(--accent-bright) 0%, var(--accent) 52%, var(--brass-bright) 100%);
}

.ed-drawer--dark .ed-drawer-header {
  background: linear-gradient(180deg, #1E3456 0%, var(--stage-dark-2) 100%);
  border-bottom: 1px solid var(--stage-hairline);
  box-shadow: inset 0 1px 0 rgba(196, 210, 230, 0.16);
}

.ed-drawer--dark .ed-drawer-title {
  color: var(--stage-ink);
}

.ed-drawer--dark .ed-drawer-subtitle {
  color: var(--stage-muted);
}

.ed-drawer--dark .ed-drawer-footer {
  background-color: var(--stage-dark-2);
  border-top: 1px solid var(--stage-hairline);
  box-shadow: inset 0 1px 0 rgba(196, 210, 230, 0.1);
}

.ed-drawer--dark .ed-drawer-close {
  color: var(--stage-ink);
  background-color: rgba(255, 255, 255, 0.05);
  border-color: var(--stage-hairline);
}

.ed-drawer--dark .ed-drawer-close:hover {
  background-color: rgba(255, 255, 255, 0.14);
  border-color: rgba(207, 175, 112, 0.45);
  color: #FFFFFF;
}

.ed-drawer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 24px 17px;
  flex-shrink: 0;
  min-width: 0;
}

.ed-drawer-heading {
  flex: 1 1 0%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ed-drawer-title {
  margin: 0;
  min-width: 0;
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.018em;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.ed-drawer-subtitle {
  margin: 0;
  min-width: 0;
  font-size: 13px;
  line-height: 1.5;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.ed-drawer-actions {
  display: inline-flex;
  align-items: flex-start;
  justify-content: flex-end;
  gap: 8px;
  flex-shrink: 0;
  min-width: 0;
  max-width: 65%;
}

.ed-drawer-extra-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
  min-height: 30px;
}

.ed-drawer-extra-actions :deep(button),
.ed-drawer-extra-actions :deep(.ed-btn),
.ed-drawer-extra-actions :deep(.ed-tag) {
  white-space: nowrap;
  flex-shrink: 0;
}

.ed-drawer-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  background-color: transparent;
  border: 1px solid transparent;
  border-radius: var(--radius-none);
  cursor: pointer;
  transition:
    background-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 120ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-drawer-close :deep(svg) {
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-drawer-close:hover :deep(svg) {
  transform: rotate(90deg);
}

.ed-drawer-close:active {
  transform: translateY(1px);
}

.ed-drawer-close:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.ed-drawer--dark:focus-visible,
.ed-drawer--dark :focus-visible {
  outline-color: var(--accent-bright);
}

.ed-drawer-body {
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
  padding: 22px 24px;
  overflow-x: hidden;
  overflow-y: auto;
  scroll-behavior: smooth;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
}

.ed-drawer-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 24px;
  flex-shrink: 0;
  min-width: 0;
}

.ed-drawer-footer :deep(button),
.ed-drawer-footer :deep(.ed-btn) {
  white-space: nowrap;
  flex-shrink: 0;
}

.ed-drawer-enter-active {
  transition: opacity 260ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-drawer-leave-active {
  transition: opacity 180ms var(--ease-in-fast);
}

.ed-drawer-enter-active .ed-drawer-panel {
  will-change: opacity, transform;
  transition:
    opacity 240ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 280ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-drawer-leave-active .ed-drawer-panel {
  will-change: opacity, transform;
  transition:
    opacity 170ms var(--ease-in-fast),
    transform 180ms var(--ease-in-fast);
}

.ed-drawer-enter-from,
.ed-drawer-leave-to {
  opacity: 0;
}

.ed-drawer-enter-from .ed-drawer-panel {
  opacity: 0;
  transform: translate3d(64px, 0, 0);
}

.ed-drawer-leave-to .ed-drawer-panel {
  opacity: 0;
  transform: translate3d(28px, 0, 0);
}

@media (max-width: 540px) {
  .ed-drawer-header,
  .ed-drawer-body,
  .ed-drawer-footer {
    padding-left: 16px;
    padding-right: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ed-drawer-body {
    scroll-behavior: auto;
  }

  .ed-drawer-enter-active,
  .ed-drawer-leave-active,
  .ed-drawer-enter-active .ed-drawer-panel,
  .ed-drawer-leave-active .ed-drawer-panel,
  .ed-drawer-close,
  .ed-drawer-close :deep(svg) {
    transition-duration: 0.01ms !important;
  }

  .ed-drawer-enter-from .ed-drawer-panel,
  .ed-drawer-leave-to .ed-drawer-panel,
  .ed-drawer-close:hover :deep(svg),
  .ed-drawer-close:active {
    transform: none;
  }
}
</style>
