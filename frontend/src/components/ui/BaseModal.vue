<script setup>
import { computed, nextTick, ref, toRef, watch } from 'vue'
import { AlertTriangle, X } from 'lucide-vue-next'
import { useFocusTrap } from '../../composables/useFocusTrap'
import { useUnsavedGuard } from '../../composables/useUnsavedGuard'

let modalSeq = 0

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  maxWidth: { type: String, default: '540px' },
  closeOnOverlay: { type: Boolean, default: true },
  ariaLabel: { type: String, default: '对话框' },
  dirty: { type: Boolean, default: false },
  discardMessage: {
    type: String,
    default: '当前表单存在未保存内容，关闭后修改将丢失，确认放弃吗？',
  },
})

const emit = defineEmits(['update:modelValue', 'close'])

const titleId = `ed-modal-title-${++modalSeq}`
const dialogRef = ref(null)
const keepEditingBtnRef = ref(null)

const effectiveDirty = computed(() => Boolean(props.modelValue && props.dirty))
const { showDiscardConfirm, requestClose, confirmDiscard, cancelDiscard } =
  useUnsavedGuard(effectiveDirty)

function performClose() {
  if (!props.modelValue) return
  emit('update:modelValue', false)
  emit('close')
}

function handleClose() {
  if (!props.modelValue) return
  requestClose(performClose)
}

function handleOverlayClick() {
  if (props.closeOnOverlay) {
    handleClose()
  }
}

function handleEscape() {
  if (showDiscardConfirm.value) {
    handleCancelDiscard()
    return
  }
  handleClose()
}

function handleConfirmDiscard() {
  confirmDiscard(performClose)
}

function handleCancelDiscard() {
  cancelDiscard()
  nextTick(() => {
    dialogRef.value?.focus({ preventScroll: true })
  })
}

watch(showDiscardConfirm, async (visible) => {
  if (visible) {
    await nextTick()
    keepEditingBtnRef.value?.focus({ preventScroll: true })
  }
})

useFocusTrap({
  activeRef: toRef(props, 'modelValue'),
  containerRef: dialogRef,
  onEscape: handleEscape,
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

          <Transition name="ed-guard">
            <div
              v-if="showDiscardConfirm"
              class="ed-modal-guard"
              role="alert"
              aria-live="assertive"
            >
              <div class="ed-modal-guard-copy">
                <AlertTriangle
                  :size="16"
                  :stroke-width="2"
                  class="ed-modal-guard-icon"
                  aria-hidden="true"
                />
                <span class="ed-modal-guard-text">{{ discardMessage }}</span>
              </div>
              <div class="ed-modal-guard-actions">
                <button
                  ref="keepEditingBtnRef"
                  type="button"
                  class="ed-modal-guard-btn ed-modal-guard-btn--stay"
                  @click="handleCancelDiscard"
                >
                  继续编辑
                </button>
                <button
                  type="button"
                  class="ed-modal-guard-btn ed-modal-guard-btn--discard"
                  @click="handleConfirmDiscard"
                >
                  放弃未保存修改
                </button>
              </div>
            </div>
          </Transition>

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
  background-image: radial-gradient(
    circle at 50% 18%,
    rgba(24, 47, 83, 0.2) 0%,
    rgba(14, 24, 42, 0.44) 100%
  );
  backdrop-filter: blur(var(--backdrop-blur, 6px)) saturate(1.06);
  -webkit-backdrop-filter: blur(var(--backdrop-blur, 6px)) saturate(1.06);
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
  box-shadow: var(--shadow-modal);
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
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent) 52%,
    var(--brass) 78%,
    var(--brass-bright) 100%
  );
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
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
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
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 120ms var(--ease-editorial);
}

.ed-modal-close :deep(svg) {
  transition: transform 220ms var(--ease-editorial);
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

.ed-modal-guard {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 12px 24px;
  background-color: var(--accent-soft);
  border-bottom: 1px solid var(--accent-border);
  color: var(--ink-primary);
  flex-shrink: 0;
  min-width: 0;
}

.ed-modal-guard-copy {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex: 1 1 220px;
  min-width: 0;
}

.ed-modal-guard-icon {
  color: var(--accent);
  flex-shrink: 0;
  margin-top: 2px;
}

.ed-modal-guard-text {
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.48;
  color: var(--ink-primary);
  word-break: break-word;
}

.ed-modal-guard-actions {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
}

.ed-modal-guard-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 32px;
  padding: 0 12px;
  font-family: var(--font-sans);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  border-radius: var(--radius-none);
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 160ms var(--ease-editorial);
}

.ed-modal-guard-btn--stay {
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border: 1px solid var(--border-strong);
}

.ed-modal-guard-btn--stay:hover {
  background-color: #FFFFFF;
  border-color: var(--ink-primary);
}

.ed-modal-guard-btn--discard {
  background-color: var(--accent);
  color: var(--ink-on-brand);
  border: 1px solid var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
}

.ed-modal-guard-btn--discard:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-active);
}

.ed-modal-guard-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.ed-guard-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.ed-guard-leave-active {
  transition:
    opacity 150ms var(--ease-in-fast),
    transform 150ms var(--ease-in-fast);
}

.ed-guard-enter-from,
.ed-guard-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0);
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
  transition: opacity 240ms var(--ease-out-expo);
}

.ed-modal-leave-active {
  transition: opacity 170ms var(--ease-in-fast);
}

.ed-modal-enter-active .ed-modal-panel {
  transition:
    opacity 240ms var(--ease-out-expo),
    transform 300ms var(--ease-out-expo);
}

.ed-modal-leave-active .ed-modal-panel {
  transition:
    opacity 160ms var(--ease-in-fast),
    transform 170ms var(--ease-in-fast);
}

.ed-modal-enter-from,
.ed-modal-leave-to {
  opacity: 0;
}

.ed-modal-enter-from .ed-modal-panel {
  opacity: 0;
  transform: translate3d(0, 12px, 0) scale(0.985);
}

.ed-modal-leave-to .ed-modal-panel {
  opacity: 0;
  transform: translate3d(0, 8px, 0) scale(0.99);
}

@media (max-height: 800px) {
  .ed-modal-header {
    padding: 14px 22px 13px;
  }

  .ed-modal-guard {
    padding: 10px 22px;
  }

  .ed-modal-body {
    padding: 18px 22px;
  }

  .ed-modal-footer {
    padding: 12px 22px;
  }
}

@media (max-width: 768px), (pointer: coarse) {
  .ed-modal-close {
    width: 38px;
    height: 38px;
    min-width: 38px;
    min-height: 38px;
  }

  .ed-modal-guard-btn {
    min-height: 36px;
  }
}

@media (max-width: 540px) {
  .ed-modal-overlay {
    padding: 12px;
  }

  .ed-modal-header,
  .ed-modal-guard,
  .ed-modal-body,
  .ed-modal-footer {
    padding-left: 16px;
    padding-right: 16px;
  }

  .ed-modal-guard-actions {
    width: 100%;
    justify-content: flex-end;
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
  .ed-guard-enter-active,
  .ed-guard-leave-active,
  .ed-modal-guard-btn,
  .ed-modal-close,
  .ed-modal-close :deep(svg) {
    transition-duration: 0.01ms !important;
  }

  .ed-modal-enter-from .ed-modal-panel,
  .ed-modal-leave-to .ed-modal-panel,
  .ed-guard-enter-from,
  .ed-guard-leave-to,
  .ed-modal-close:hover :deep(svg),
  .ed-modal-close:active {
    transform: none;
  }
}
</style>
