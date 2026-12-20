<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'

let modalSeq = 0

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  maxWidth: { type: String, default: '540px' },
  closeOnOverlay: { type: Boolean, default: true },
  ariaLabel: { type: String, default: '对话框' },
})

const emit = defineEmits(['update:modelValue', 'close'])

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

const titleId = `ed-modal-title-${++modalSeq}`
const dialogRef = ref(null)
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

function handleOverlayClick() {
  if (props.closeOnOverlay) {
    handleClose()
  }
}

function handleKeydown(event) {
  if (!props.modelValue) return
  const container = dialogRef.value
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
      const container = dialogRef.value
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
    <Transition name="ed-modal">
      <div
        v-if="modelValue"
        class="ed-modal-overlay"
        @click.self="handleOverlayClick"
      >
        <div
          ref="dialogRef"
          class="ed-modal-panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="title ? titleId : undefined"
          :aria-label="!title ? ariaLabel : undefined"
          tabindex="-1"
          :style="{ maxWidth }"
        >
          <header class="ed-modal-header">
            <div class="ed-modal-heading">
              <h2 v-if="title" :id="titleId" class="ed-modal-title">
                {{ title }}
              </h2>
              <p v-if="subtitle" class="ed-modal-subtitle">
                {{ subtitle }}
              </p>
            </div>
            <button
              type="button"
              class="ed-modal-close"
              aria-label="关闭弹窗"
              @click="handleClose"
            >
              <X :size="16" :stroke-width="2" aria-hidden="true" />
            </button>
          </header>

          <div class="ed-modal-body">
            <slot />
          </div>

          <footer v-if="$slots.footer" class="ed-modal-footer">
            <slot name="footer" />
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ed-modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
  background-color: var(--backdrop-scrim);
  backdrop-filter: blur(6px);
  overscroll-behavior: contain;
  overflow-y: auto;
}

.ed-modal-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  max-height: calc(100vh - 48px);
  padding-top: 2px;
  overflow: hidden;
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border: 1px solid var(--border-default);
  border-top: 0;
  border-radius: var(--radius-none);
  box-shadow:
    inset 0 3px 0 rgba(255, 255, 255, 0.85),
    0 20px 44px -10px rgba(18, 33, 56, 0.2),
    0 6px 14px -4px rgba(18, 33, 56, 0.08);
  overscroll-behavior: contain;
  font-family: var(--font-sans);
}

.ed-modal-panel::before {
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

.ed-modal-panel:focus {
  outline: none;
}

.ed-modal-panel:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.ed-modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 24px 16px;
  border-bottom: 1px solid var(--border-default);
  background: linear-gradient(180deg, #F5F7FA 0%, var(--bg-subtle) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    inset 0 -1px 0 rgba(20, 28, 38, 0.03);
  flex-shrink: 0;
  min-width: 0;
}

.ed-modal-heading {
  flex: 1 1 0%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ed-modal-title {
  margin: 0;
  min-width: 0;
  font-family: var(--font-display);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.32;
  letter-spacing: -0.015em;
  color: var(--ink-primary);
  word-break: break-word;
  overflow-wrap: anywhere;
}

.ed-modal-subtitle {
  margin: 0;
  min-width: 0;
  font-size: 13px;
  line-height: 1.48;
  color: var(--ink-secondary);
  word-break: break-word;
  overflow-wrap: anywhere;
}

.ed-modal-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  margin-top: -1px;
  color: var(--ink-secondary);
  background-color: rgba(255, 255, 255, 0.68);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-none);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), var(--shadow-xs);
  cursor: pointer;
  transition:
    background-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 120ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-modal-close :deep(svg) {
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-modal-close:hover {
  background-color: #FFFFFF;
  border-color: var(--border-brand-wine);
  color: var(--accent);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), var(--shadow-sm);
}

.ed-modal-close:hover :deep(svg) {
  transform: rotate(90deg);
}

.ed-modal-close:active {
  transform: translateY(1px);
}

.ed-modal-close:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.ed-modal-body {
  padding: 22px 24px;
  overflow-x: hidden;
  overflow-y: auto;
  scroll-behavior: smooth;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
}

.ed-modal-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 24px;
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-default);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
  flex-shrink: 0;
  min-width: 0;
}

.ed-modal-footer :deep(button),
.ed-modal-footer :deep(.ed-btn) {
  white-space: nowrap;
  flex-shrink: 0;
}

.ed-modal-enter-active {
  transition: opacity 240ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-modal-leave-active {
  transition: opacity 160ms var(--ease-in-fast);
}

.ed-modal-enter-active .ed-modal-panel {
  will-change: opacity, transform;
  transition:
    opacity 220ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 260ms cubic-bezier(0.22, 1, 0.36, 1);
}

.ed-modal-leave-active .ed-modal-panel {
  will-change: opacity, transform;
  transition:
    opacity 160ms var(--ease-in-fast),
    transform 160ms var(--ease-in-fast);
}

.ed-modal-enter-from,
.ed-modal-leave-to {
  opacity: 0;
}

.ed-modal-enter-from .ed-modal-panel {
  opacity: 0;
  transform: translate3d(0, 14px, 0) scale(0.98);
}

.ed-modal-leave-to .ed-modal-panel {
  opacity: 0;
  transform: translate3d(0, 8px, 0) scale(0.988);
}

@media (max-height: 800px) {
  .ed-modal-header {
    padding: 14px 22px 13px;
  }

  .ed-modal-body {
    padding: 18px 22px;
  }

  .ed-modal-footer {
    padding: 12px 22px;
  }
}

@media (max-width: 540px) {
  .ed-modal-overlay {
    padding: 12px;
  }

  .ed-modal-header,
  .ed-modal-body,
  .ed-modal-footer {
    padding-left: 16px;
    padding-right: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ed-modal-body {
    scroll-behavior: auto;
  }

  .ed-modal-enter-active,
  .ed-modal-leave-active,
  .ed-modal-enter-active .ed-modal-panel,
  .ed-modal-leave-active .ed-modal-panel,
  .ed-modal-close,
  .ed-modal-close :deep(svg) {
    transition-duration: 0.01ms !important;
  }

  .ed-modal-enter-from .ed-modal-panel,
  .ed-modal-leave-to .ed-modal-panel,
  .ed-modal-close:hover :deep(svg),
  .ed-modal-close:active {
    transform: none;
  }
}
</style>
