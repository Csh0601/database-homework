<script setup>
import { computed, nextTick, ref, toRef, watch } from 'vue'
import { AlertTriangle, X } from 'lucide-vue-next'
import { useFocusTrap } from '../../composables/useFocusTrap'
import { useUnsavedGuard } from '../../composables/useUnsavedGuard'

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
  dirty: { type: Boolean, default: false },
  discardMessage: {
    type: String,
    default: '当前表单存在未保存内容，关闭后修改将丢失，确认放弃吗？',
  },
})

const emit = defineEmits(['update:modelValue', 'close'])

const titleId = `ed-drawer-title-${++drawerSeq}`
const panelRef = ref(null)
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
    panelRef.value?.focus({ preventScroll: true })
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
  containerRef: panelRef,
  onEscape: handleEscape,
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

          <Transition name="ed-guard">
            <div
              v-if="showDiscardConfirm"
              class="ed-drawer-guard"
              role="alert"
              aria-live="assertive"
            >
              <div class="ed-drawer-guard-copy">
                <AlertTriangle
                  :size="16"
                  :stroke-width="2"
                  class="ed-drawer-guard-icon"
                  aria-hidden="true"
                />
                <span class="ed-drawer-guard-text">{{ discardMessage }}</span>
              </div>
              <div class="ed-drawer-guard-actions">
                <button
                  ref="keepEditingBtnRef"
                  type="button"
                  class="ed-drawer-guard-btn ed-drawer-guard-btn--stay"
                  @click="handleCancelDiscard"
                >
                  继续编辑
                </button>
                <button
                  type="button"
                  class="ed-drawer-guard-btn ed-drawer-guard-btn--discard"
                  @click="handleConfirmDiscard"
                >
                  放弃未保存修改
                </button>
              </div>
            </div>
          </Transition>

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
  background-image: linear-gradient(
    90deg,
    rgba(14, 24, 42, 0.22) 0%,
    rgba(14, 24, 42, 0.42) 100%
  );
  backdrop-filter: blur(var(--backdrop-blur, 6px)) saturate(1.06);
  -webkit-backdrop-filter: blur(var(--backdrop-blur, 6px)) saturate(1.06);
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

.ed-drawer-panel::after {
  content: '';
  position: absolute;
  top: 2px;
  left: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.94) 0%,
    rgba(255, 255, 255, 0.64) 44%,
    rgba(255, 255, 255, 0.24) 100%
  );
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
  box-shadow: var(--shadow-drawer);
}

.ed-drawer--light .ed-drawer-header {
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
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

.ed-drawer--light .ed-drawer-guard {
  background-color: var(--accent-soft);
  border-bottom: 1px solid var(--accent-border);
  color: var(--ink-primary);
}

.ed-drawer--light .ed-drawer-guard-icon {
  color: var(--accent);
}

.ed-drawer--light .ed-drawer-guard-text {
  color: var(--ink-primary);
}

.ed-drawer--light .ed-drawer-guard-btn--stay {
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border: 1px solid var(--border-strong);
}

.ed-drawer--light .ed-drawer-guard-btn--stay:hover {
  background-color: #FFFFFF;
  border-color: var(--ink-primary);
}

.ed-drawer--light .ed-drawer-guard-btn--discard {
  background-color: var(--accent);
  color: var(--ink-on-brand);
  border: 1px solid var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
}

.ed-drawer--light .ed-drawer-guard-btn--discard:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-active);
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

.ed-drawer--dark::after {
  background: linear-gradient(
    180deg,
    rgba(207, 175, 112, 0.34) 0%,
    rgba(196, 210, 230, 0.2) 42%,
    rgba(196, 210, 230, 0.06) 100%
  );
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

.ed-drawer--dark .ed-drawer-guard {
  background-color: rgba(122, 12, 53, 0.28);
  border-bottom: 1px solid rgba(200, 90, 124, 0.4);
  color: var(--stage-ink);
}

.ed-drawer--dark .ed-drawer-guard-icon {
  color: var(--accent-bright);
}

.ed-drawer--dark .ed-drawer-guard-text {
  color: var(--stage-ink);
}

.ed-drawer--dark .ed-drawer-guard-btn--stay {
  background-color: rgba(255, 255, 255, 0.08);
  color: var(--stage-ink);
  border: 1px solid var(--stage-hairline);
}

.ed-drawer--dark .ed-drawer-guard-btn--stay:hover {
  background-color: rgba(255, 255, 255, 0.16);
  border-color: rgba(244, 246, 250, 0.36);
}

.ed-drawer--dark .ed-drawer-guard-btn--discard {
  background-color: var(--accent);
  color: var(--ink-on-brand);
  border: 1px solid var(--accent-bright);
}

.ed-drawer--dark .ed-drawer-guard-btn--discard:hover {
  background-color: var(--accent-hover);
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
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 120ms var(--ease-editorial);
}

.ed-drawer-close :deep(svg) {
  transition: transform 220ms var(--ease-editorial);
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

.ed-drawer-guard {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 12px 24px;
  flex-shrink: 0;
  min-width: 0;
}

.ed-drawer-guard-copy {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex: 1 1 220px;
  min-width: 0;
}

.ed-drawer-guard-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

.ed-drawer-guard-text {
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.48;
  word-break: break-word;
}

.ed-drawer-guard-actions {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
}

.ed-drawer-guard-btn {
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

.ed-drawer-guard-btn:focus-visible {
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
  transition: opacity 280ms var(--ease-out-expo);
}

.ed-drawer-leave-active {
  transition: opacity 190ms var(--ease-in-fast);
}

.ed-drawer-enter-active .ed-drawer-panel {
  transition:
    opacity 220ms var(--ease-out-expo),
    transform 340ms var(--ease-out-expo);
}

.ed-drawer-leave-active .ed-drawer-panel {
  transition:
    opacity 170ms var(--ease-in-fast),
    transform 200ms var(--ease-in-fast);
}

.ed-drawer-enter-from,
.ed-drawer-leave-to {
  opacity: 0;
}

.ed-drawer-enter-from .ed-drawer-panel {
  opacity: 0;
  transform: translate3d(48px, 0, 0);
}

.ed-drawer-leave-to .ed-drawer-panel {
  opacity: 0;
  transform: translate3d(28px, 0, 0);
}

@media (max-width: 768px), (pointer: coarse) {
  .ed-drawer-close {
    width: 38px;
    height: 38px;
    min-width: 38px;
    min-height: 38px;
  }

  .ed-drawer-guard-btn {
    min-height: 36px;
  }
}

@media (max-width: 540px) {
  .ed-drawer-header,
  .ed-drawer-guard,
  .ed-drawer-body,
  .ed-drawer-footer {
    padding-left: 16px;
    padding-right: 16px;
  }

  .ed-drawer-header {
    flex-wrap: wrap;
    row-gap: 8px;
  }

  .ed-drawer-heading {
    flex: 1 1 160px;
  }

  .ed-drawer-actions {
    max-width: 100%;
    margin-left: auto;
  }

  .ed-drawer-guard-actions {
    width: 100%;
    justify-content: flex-end;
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
  .ed-guard-enter-active,
  .ed-guard-leave-active,
  .ed-drawer-guard-btn,
  .ed-drawer-close,
  .ed-drawer-close :deep(svg) {
    transition-duration: 0.01ms !important;
  }

  .ed-drawer-enter-from .ed-drawer-panel,
  .ed-drawer-leave-to .ed-drawer-panel,
  .ed-guard-enter-from,
  .ed-guard-leave-to,
  .ed-drawer-close:hover :deep(svg),
  .ed-drawer-close:active {
    transform: none;
  }
}
</style>
