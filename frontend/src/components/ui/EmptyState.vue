<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: { type: String, default: '暂无记录' },
  description: { type: String, default: '' },
  code: { type: String, default: '' },
  tone: {
    type: String,
    default: 'auto',
    validator: (val) => ['auto', 'default', 'error'].includes(val),
  },
  variant: {
    type: String,
    default: 'frame',
    validator: (val) => ['frame', 'grid', 'ledger', 'document'].includes(val),
  },
  compact: { type: Boolean, default: false },
  bordered: { type: Boolean, default: false },
})

const isErrorTone = computed(() => {
  if (props.tone === 'error') return true
  if (props.tone === 'default') return false
  const normalizedCode = String(props.code || '').trim().toUpperCase()
  return /^(REQ\b|HTTP\b|ERR\b|TIMEOUT\b|NETWORK\b|[45]\d{2}\b)/.test(normalizedCode)
})
</script>

<template>
  <div
    class="empty-state"
    :class="{
      'is-compact': compact,
      'is-bordered': bordered,
      'is-error': isErrorTone,
    }"
    :role="isErrorTone ? 'alert' : 'status'"
    :aria-live="isErrorTone ? 'assertive' : 'polite'"
  >
    <span class="empty-state__corners" aria-hidden="true">
      <i class="empty-state__corner is-tl" />
      <i class="empty-state__corner is-tr" />
      <i class="empty-state__corner is-bl" />
      <i class="empty-state__corner is-br" />
    </span>

    <div class="empty-state__mark" aria-hidden="true">
      <slot name="icon">
        <svg v-if="variant === 'frame'" class="empty-state__svg" width="40" height="40" viewBox="0 0 40 40" fill="none">
          <rect x="4.5" y="4.5" width="31" height="31" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <rect x="12.5" y="12.5" width="15" height="15" stroke="currentColor" stroke-width="1" opacity="0.48" shape-rendering="crispEdges" />
          <line x1="20" y1="1" x2="20" y2="9" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="20" y1="31" x2="20" y2="39" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="1" y1="20" x2="9" y2="20" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="31" y1="20" x2="39" y2="20" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <rect x="18.5" y="18.5" width="3" height="3" class="empty-state__svg-accent" shape-rendering="crispEdges" />
        </svg>

        <svg v-else-if="variant === 'grid'" class="empty-state__svg" width="40" height="40" viewBox="0 0 40 40" fill="none">
          <rect x="4.5" y="4.5" width="31" height="31" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="15" y1="4.5" x2="15" y2="35.5" stroke="currentColor" stroke-width="1" opacity="0.42" shape-rendering="crispEdges" />
          <line x1="25" y1="4.5" x2="25" y2="35.5" stroke="currentColor" stroke-width="1" opacity="0.42" shape-rendering="crispEdges" />
          <line x1="4.5" y1="15" x2="35.5" y2="15" stroke="currentColor" stroke-width="1" opacity="0.42" shape-rendering="crispEdges" />
          <line x1="4.5" y1="25" x2="35.5" y2="25" stroke="currentColor" stroke-width="1" opacity="0.42" shape-rendering="crispEdges" />
          <rect x="4.5" y="4.5" width="10.5" height="10.5" class="empty-state__svg-accent" fill-opacity="0.18" shape-rendering="crispEdges" />
          <rect x="28.5" y="28.5" width="3" height="3" class="empty-state__svg-accent" shape-rendering="crispEdges" />
        </svg>

        <svg v-else-if="variant === 'ledger'" class="empty-state__svg" width="40" height="40" viewBox="0 0 40 40" fill="none">
          <rect x="4.5" y="6.5" width="31" height="27" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="4.5" y1="13.5" x2="35.5" y2="13.5" stroke="currentColor" stroke-width="1" shape-rendering="crispEdges" />
          <line x1="9" y1="19.5" x2="25" y2="19.5" stroke="currentColor" stroke-width="1" opacity="0.55" shape-rendering="crispEdges" />
          <line x1="9" y1="24.5" x2="31" y2="24.5" stroke="currentColor" stroke-width="1" opacity="0.55" shape-rendering="crispEdges" />
          <line x1="9" y1="29.5" x2="20" y2="29.5" stroke="currentColor" stroke-width="1" opacity="0.35" shape-rendering="crispEdges" />
          <rect x="27.5" y="9" width="4.5" height="2" class="empty-state__svg-accent" shape-rendering="crispEdges" />
        </svg>

        <svg v-else class="empty-state__svg" width="40" height="40" viewBox="0 0 40 40" fill="none">
          <path d="M8.5 4.5H24.5L31.5 11.5V35.5H8.5V4.5Z" stroke="currentColor" stroke-width="1" />
          <path d="M24.5 4.5V11.5H31.5" stroke="currentColor" stroke-width="1" />
          <line x1="13" y1="18.5" x2="27" y2="18.5" stroke="currentColor" stroke-width="1" opacity="0.55" shape-rendering="crispEdges" />
          <line x1="13" y1="23.5" x2="24" y2="23.5" stroke="currentColor" stroke-width="1" opacity="0.55" shape-rendering="crispEdges" />
          <line x1="13" y1="28.5" x2="20" y2="28.5" stroke="currentColor" stroke-width="1" opacity="0.35" shape-rendering="crispEdges" />
          <rect x="13" y="11" width="6" height="2" class="empty-state__svg-accent" shape-rendering="crispEdges" />
        </svg>
      </slot>
    </div>

    <div class="empty-state__body">
      <span v-if="code" class="empty-state__code">{{ code }}</span>
      <h3 class="empty-state__title">{{ title }}</h3>
      <p v-if="description || $slots.default" class="empty-state__desc">
        <slot>{{ description }}</slot>
      </p>
    </div>

    <div v-if="$slots.action" class="empty-state__action">
      <slot name="action" />
    </div>
  </div>
</template>

<style scoped>
.empty-state {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 14px;
  padding: 46px 28px;
  border-radius: var(--radius-none);
  color: var(--ink-secondary);
  background: radial-gradient(
    ellipse 74% 64% at 50% 30%,
    rgba(255, 255, 255, 0.92) 0%,
    rgba(248, 244, 236, 0.42) 48%,
    rgba(246, 247, 248, 0) 100%
  );
  isolation: isolate;
  animation: emptyStateReveal 260ms var(--ease-editorial) both;
}

.empty-state::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 32px;
  height: 1px;
  transform: translateX(-50%);
  background: linear-gradient(
    90deg,
    rgba(138, 106, 47, 0) 0%,
    rgba(138, 106, 47, 0.6) 50%,
    rgba(138, 106, 47, 0) 100%
  );
  pointer-events: none;
}

.empty-state.is-compact {
  gap: 10px;
  padding: 26px 18px;
}

.empty-state.is-error {
  gap: 16px;
}

.empty-state.is-error::before {
  width: 44px;
  background: linear-gradient(
    90deg,
    rgba(122, 12, 53, 0) 0%,
    rgba(122, 12, 53, 0.56) 50%,
    rgba(122, 12, 53, 0) 100%
  );
}

.empty-state.is-error .empty-state__corner {
  border-color: rgba(122, 12, 53, 0.34);
}

.empty-state.is-error .empty-state__mark {
  border-color: var(--accent-border);
  color: var(--accent-ink);
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--accent-soft) 100%);
}

.empty-state.is-error .empty-state__svg-accent {
  fill: var(--accent);
}

.empty-state.is-bordered {
  background-color: var(--surface-card);
  background-image: radial-gradient(
    ellipse 76% 62% at 50% 18%,
    rgba(248, 244, 236, 0.6) 0%,
    rgba(255, 255, 255, 0) 68%
  );
  border: 1px solid var(--border-subtle);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.empty-state__corners {
  position: absolute;
  inset: 10px;
  pointer-events: none;
  z-index: 0;
}

.empty-state.is-compact .empty-state__corners {
  inset: 7px;
}

.empty-state__corner {
  position: absolute;
  display: block;
  width: 10px;
  height: 10px;
  border-color: rgba(138, 106, 47, 0.44);
  border-style: solid;
  border-width: 0;
}

.empty-state.is-compact .empty-state__corner {
  width: 7px;
  height: 7px;
}

.empty-state__corner.is-tl {
  top: 0;
  left: 0;
  border-top-width: 1px;
  border-left-width: 1px;
}

.empty-state__corner.is-tr {
  top: 0;
  right: 0;
  border-top-width: 1px;
  border-right-width: 1px;
}

.empty-state__corner.is-bl {
  bottom: 0;
  left: 0;
  border-bottom-width: 1px;
  border-left-width: 1px;
}

.empty-state__corner.is-br {
  bottom: 0;
  right: 0;
  border-bottom-width: 1px;
  border-right-width: 1px;
}

.empty-state__mark {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  padding: 10px;
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
  border: 1px solid var(--border-default);
  box-shadow:
    var(--shadow-inset-top),
    0 2px 6px rgba(20, 28, 38, 0.045);
  color: var(--ink-secondary);
  flex-shrink: 0;
}

.empty-state__mark::after {
  content: '';
  position: absolute;
  inset: 3px;
  border: 1px solid var(--border-subtle);
  pointer-events: none;
}

.empty-state.is-compact .empty-state__mark {
  width: 40px;
  height: 40px;
  padding: 8px;
}

.empty-state__svg {
  width: 100%;
  height: 100%;
  display: block;
}

.empty-state__svg-accent {
  fill: var(--brass);
}

.empty-state__body {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  width: 100%;
  min-width: 0;
  max-width: 46ch;
}

.empty-state__code {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  max-width: 100%;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.35;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  color: var(--brass);
}

.empty-state__code::before,
.empty-state__code::after {
  content: '';
  display: block;
  width: 12px;
  height: 1px;
  flex-shrink: 0;
  background-color: var(--brass-border);
}

.empty-state.is-error .empty-state__code {
  padding: 3px 10px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  color: var(--accent-ink);
  letter-spacing: 0.05em;
  user-select: all;
}

.empty-state.is-error .empty-state__code::before,
.empty-state.is-error .empty-state__code::after {
  display: none;
}

.empty-state__title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 16.5px;
  font-weight: 700;
  line-height: 1.36;
  letter-spacing: -0.012em;
  text-wrap: balance;
  color: var(--ink-primary);
}

.empty-state.is-compact .empty-state__title {
  font-size: 15px;
}

.empty-state__desc {
  margin: 0;
  width: 100%;
  font-size: 13.5px;
  line-height: 1.64;
  text-wrap: pretty;
  color: var(--ink-secondary);
}

.empty-state__desc :deep(.load-error-req) {
  display: inline-block;
  margin-top: 10px;
  padding: 4px 10px;
  max-width: 100%;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 12px;
  line-height: 1.45;
  letter-spacing: 0.02em;
  word-break: break-all;
  user-select: all;
}

.empty-state.is-compact .empty-state__desc {
  font-size: 13px;
}

.empty-state__action {
  position: relative;
  z-index: 1;
  margin-top: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}

.empty-state.is-error .empty-state__action {
  margin-top: 4px;
  padding-top: 14px;
  min-width: 184px;
  border-top: 1px solid var(--border-subtle);
}

.empty-state:not(.is-compact) .empty-state__action :deep(.ed-btn) {
  min-width: 116px;
}

@keyframes emptyStateReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 5px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .empty-state {
    animation: none;
  }
}
</style>
