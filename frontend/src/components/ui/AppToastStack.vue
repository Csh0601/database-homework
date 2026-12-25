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
  top: auto;
  bottom: 24px;
  right: 24px;
  z-index: 1400;
  display: flex;
  flex-direction: column-reverse;
  gap: 10px;
  width: min(380px, calc(100vw - 48px));
  max-height: calc(100vh - var(--masthead-h, 84px) - 36px);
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
  padding: 15px 12px 13px 14px;
  border-radius: var(--radius-none);
  background-color: var(--surface-elevated);
  background-color: color-mix(in srgb, var(--surface-elevated) 92%, transparent);
  background-image: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.72) 0%,
    rgba(253, 252, 250, 0) 48%
  );
  backdrop-filter: blur(12px) saturate(1.1);
  -webkit-backdrop-filter: blur(12px) saturate(1.1);
  color: var(--ink-primary);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-toast);
  transition:
    border-color 200ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo),
    background-color 180ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
}

.toast-item::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background-color: var(--toast-tint);
  pointer-events: none;
  z-index: 1;
}

.toast-item:hover {
  background-color: var(--surface-elevated);
  border-color: var(--toast-ring);
  box-shadow: var(--shadow-toast-hover);
  transform: translate3d(0, -1px, 0);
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
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.toast-close :deep(svg) {
  transition: transform 200ms var(--ease-editorial);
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
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  z-index: 2;
  background: linear-gradient(90deg, var(--toast-tone) 0%, var(--toast-accent-end) 100%);
  transform-origin: left center;
  animation: toastProgressDrain var(--toast-duration, 3600ms) linear forwards;
  transition: opacity 180ms var(--ease-editorial);
  pointer-events: none;
}

.toast-item:hover .toast-progress,
.toast-item:focus-within .toast-progress {
  animation-play-state: paused;
  opacity: 0.78;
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
  transition:
    opacity 220ms var(--ease-out-expo),
    transform 320ms var(--ease-out-expo);
}

.toast-stack-move {
  transition: transform 280ms var(--ease-out-expo);
}

.toast-stack-leave-active {
  transition:
    opacity 160ms var(--ease-in-fast),
    transform 180ms var(--ease-in-fast);
}

.toast-stack-enter-from {
  opacity: 0;
  transform: translate3d(0, 14px, 0) scale(0.975);
}

.toast-stack-leave-to {
  opacity: 0;
  transform: translate3d(0, 10px, 0) scale(0.975);
}

@media (max-width: 540px) {
  .toast-stack {
    top: auto;
    bottom: 16px;
    left: 14px;
    right: 14px;
    width: auto;
    max-height: calc(100vh - 96px);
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
    opacity: 0.85;
  }

  .toast-item:hover,
  .toast-close:hover :deep(svg),
  .toast-stack-enter-from,
  .toast-stack-leave-to {
    transform: none;
  }
}
</style>
