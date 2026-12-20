<script setup>
defineProps({
  title: { type: String, default: '暂无记录' },
  description: { type: String, default: '' },
  code: { type: String, default: '' },
  variant: {
    type: String,
    default: 'frame',
    validator: (val) => ['frame', 'grid', 'ledger', 'document'].includes(val),
  },
  compact: { type: Boolean, default: false },
  bordered: { type: Boolean, default: false },
})
</script>

<template>
  <div
    class="empty-state"
    :class="{ 'is-compact': compact, 'is-bordered': bordered }"
    role="status"
    aria-live="polite"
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
    ellipse 72% 62% at 50% 34%,
    rgba(255, 255, 255, 0.88) 0%,
    rgba(248, 244, 236, 0.34) 48%,
    rgba(239, 241, 244, 0) 100%
  );
  isolation: isolate;
  animation: emptyStateReveal 260ms var(--ease-out-quart) both;
}

.empty-state::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 28px;
  height: 1px;
  transform: translateX(-50%);
  background: linear-gradient(
    90deg,
    rgba(138, 106, 47, 0) 0%,
    rgba(138, 106, 47, 0.55) 50%,
    rgba(138, 106, 47, 0) 100%
  );
  pointer-events: none;
}

.empty-state.is-compact {
  gap: 10px;
  padding: 28px 18px;
}

.empty-state.is-bordered {
  background-color: var(--surface-card);
  background-image: radial-gradient(
    ellipse 74% 64% at 50% 20%,
    rgba(248, 244, 236, 0.68) 0%,
    rgba(255, 255, 255, 0) 68%
  );
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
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
  border-color: rgba(138, 106, 47, 0.38);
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
  background: linear-gradient(180deg, #FFFFFF 0%, var(--bg-subtle) 100%);
  border: 1px solid var(--border-default);
  box-shadow:
    var(--shadow-inset-top),
    0 2px 6px rgba(20, 28, 38, 0.045);
  color: var(--ink-muted);
  flex-shrink: 0;
}

.empty-state__mark::after {
  content: '';
  position: absolute;
  inset: 3px;
  border: 1px solid rgba(20, 28, 38, 0.055);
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
  gap: 6px;
  width: 100%;
  min-width: 0;
  max-width: 40ch;
}

.empty-state__code {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  font-variant-numeric: tabular-nums;
  color: var(--brass);
}

.empty-state__code::before,
.empty-state__code::after {
  content: '';
  display: block;
  width: 12px;
  height: 1px;
  background-color: var(--brass-border);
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
  font-size: 13.5px;
  line-height: 1.58;
  text-wrap: pretty;
  color: var(--ink-secondary);
}

.empty-state.is-compact .empty-state__desc {
  font-size: 13px;
}

.empty-state__action {
  position: relative;
  z-index: 1;
  margin-top: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  flex-wrap: wrap;
}

@keyframes emptyStateReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 6px, 0);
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
