<script setup>
import { CheckCircle2, AlertTriangle, ShieldAlert, Info, X } from 'lucide-vue-next'
import { toastQueue, dismissToast } from '../../api/client'

const TYPE_META = {
  success: { cls: 'is-success', icon: CheckCircle2 },
  danger: { cls: 'is-danger', icon: ShieldAlert },
  error: { cls: 'is-danger', icon: ShieldAlert },
  warning: { cls: 'is-warning', icon: AlertTriangle },
  warn: { cls: 'is-warning', icon: AlertTriangle },
  info: { cls: 'is-info', icon: Info },
}

const getMeta = (type) => TYPE_META[type] || TYPE_META.info
</script>

<template>
  <TransitionGroup tag="div" name="toast-stack" class="toast-stack" aria-live="polite" aria-atomic="false">
    <div
      v-for="item in toastQueue"
      :key="item.id"
      role="status"
      class="toast-item"
      :class="getMeta(item.type).cls"
      :style="{ '--toast-duration': `${Number(item.duration) > 0 ? item.duration : 3600}ms` }"
    >
      <span class="toast-icon-well" aria-hidden="true">
        <component :is="getMeta(item.type).icon" :size="15" class="toast-icon" />
      </span>
      <div class="toast-body">
        <div v-if="item.title" class="toast-title" :title="item.title">{{ item.title }}</div>
        <div v-if="item.message" class="toast-msg" :title="item.message">{{ item.message }}</div>
      </div>
      <button type="button" class="toast-close" aria-label="关闭通知" @click="dismissToast(item.id)">
        <X :size="14" aria-hidden="true" />
      </button>
      <span class="toast-progress" aria-hidden="true"></span>
    </div>
  </TransitionGroup>
</template>

<style scoped>
.toast-stack {
  position: fixed;
  top: 76px;
  right: 24px;
  z-index: 1400;
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: min(380px, calc(100vw - 48px));
  max-height: calc(100vh - 96px);
  overflow: clip;
  pointer-events: none;
}

.toast-item {
  --toast-tone: var(--tech-blue);
  --toast-accent-end: var(--tech-blue-bright);
  --toast-tint: var(--tech-blue-soft);
  --toast-ring: var(--tech-blue-border);
  position: relative;
  overflow: hidden;
  pointer-events: auto;
  display: flex;
  align-items: flex-start;
  gap: 11px;
  min-width: 0;
  max-width: 100%;
  flex-shrink: 0;
  padding: 13px 12px 15px 14px;
  border-radius: var(--radius-none);
  background-color: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(10px);
  color: var(--ink-primary);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--toast-tone);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 8px 22px -6px rgba(18, 33, 56, 0.12),
    0 2px 6px -1px rgba(18, 33, 56, 0.06);
  transition:
    border-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 200ms cubic-bezier(0.22, 1, 0.36, 1),
    background-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

.toast-item:hover {
  background-color: rgba(255, 255, 255, 0.99);
  border-color: var(--toast-ring);
  border-top-color: var(--toast-tone);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.98),
    0 12px 28px -6px rgba(18, 33, 56, 0.16),
    0 4px 10px -2px rgba(18, 33, 56, 0.08);
  transform: translate3d(-2px, 0, 0);
}

.toast-item.is-success {
  --toast-tone: var(--jade);
  --toast-accent-end: var(--jade-bright);
  --toast-tint: var(--jade-soft);
  --toast-ring: var(--jade-border);
}

.toast-item.is-danger {
  --toast-tone: var(--accent);
  --toast-accent-end: var(--brass-bright);
  --toast-tint: var(--accent-soft);
  --toast-ring: var(--accent-border);
}

.toast-item.is-warning {
  --toast-tone: var(--brass);
  --toast-accent-end: var(--brass-bright);
  --toast-tint: var(--brass-soft);
  --toast-ring: var(--brass-border);
}

.toast-item.is-info {
  --toast-tone: var(--tech-blue);
  --toast-accent-end: var(--tech-blue-bright);
  --toast-tint: var(--tech-blue-soft);
  --toast-ring: var(--tech-blue-border);
}

.toast-icon-well {
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background-color: var(--toast-tint);
  border: 1px solid var(--toast-ring);
  color: var(--toast-tone);
}

.toast-icon {
  display: block;
}

.toast-body {
  flex: 1;
  min-width: 0;
  padding-top: 1px;
}

.toast-title {
  min-width: 0;
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.38;
  color: var(--ink-primary);
  word-break: break-word;
  overflow-wrap: anywhere;
}

.toast-msg {
  margin-top: 2px;
  min-width: 0;
  font-size: 13px;
  line-height: 1.48;
  font-variant-numeric: tabular-nums;
  color: var(--ink-secondary);
  word-break: break-word;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
  overflow: hidden;
}

.toast-close {
  width: 24px;
  height: 24px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: var(--radius-none);
  background-color: transparent;
  color: var(--ink-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background-color 160ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 160ms cubic-bezier(0.22, 1, 0.36, 1),
    color 160ms cubic-bezier(0.22, 1, 0.36, 1);
}

.toast-close :deep(svg) {
  transition: transform 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

.toast-close:hover {
  background-color: #FFFFFF;
  border-color: var(--border-default);
  color: var(--ink-primary);
}

.toast-close:hover :deep(svg) {
  transform: rotate(90deg);
}

.toast-close:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.toast-progress {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--toast-tone) 0%, var(--toast-accent-end) 100%);
  transform-origin: left center;
  will-change: transform;
  animation: toastProgressDrain var(--toast-duration, 3600ms) linear forwards;
  transition: opacity 180ms cubic-bezier(0.22, 1, 0.36, 1);
  pointer-events: none;
}

.toast-item:hover .toast-progress,
.toast-item:focus-within .toast-progress {
  animation-play-state: paused;
  opacity: 0.68;
}

@keyframes toastProgressDrain {
  from {
    transform: scaleX(1);
  }
  to {
    transform: scaleX(0);
  }
}

.toast-stack-enter-active {
  will-change: opacity, transform;
  transition:
    opacity 240ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 280ms cubic-bezier(0.22, 1, 0.36, 1);
}

.toast-stack-move {
  transition: transform 240ms cubic-bezier(0.22, 1, 0.36, 1);
}

.toast-stack-leave-active {
  will-change: opacity, transform;
  transition:
    opacity 170ms var(--ease-in-fast),
    transform 170ms var(--ease-in-fast);
}

.toast-stack-enter-from {
  opacity: 0;
  transform: translate3d(0, -10px, 0) scale(0.98);
}

.toast-stack-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0) scale(0.985);
}

@media (max-width: 540px) {
  .toast-stack {
    top: 72px;
    right: 14px;
    width: min(380px, calc(100vw - 28px));
    max-height: calc(100vh - 86px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .toast-item,
  .toast-close,
  .toast-close :deep(svg),
  .toast-progress,
  .toast-stack-enter-active,
  .toast-stack-leave-active,
  .toast-stack-move {
    transition-duration: 0.01ms !important;
  }

  .toast-progress {
    animation: none !important;
    opacity: 0.38;
  }

  .toast-item:hover,
  .toast-close:hover :deep(svg),
  .toast-stack-enter-from,
  .toast-stack-leave-to {
    transform: none;
  }
}
</style>
