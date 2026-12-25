<script setup>
import { computed, useSlots } from 'vue'

// 仅真正具备「实时性 / 签到倒计时」语义的状态自动启用极克制脉动点
const PULSE_STATUS_RE = /签到进行中|签到中|倒计时|实时|\bLIVE\b/i

// 常规活跃/待办状态使用沉稳的静态实心圆点，避免全站闪烁雷达波噪声
const STATIC_DOT_STATUS_RE = /开放报名|投票中|进行中|报名中|可报名|开启中|待办|待处理|待审|待确认|在线/i

const props = defineProps({
  tone: {
    type: String,
    default: 'muted',
    validator: (val) => ['accent', 'tech', 'jade', 'brass', 'ink', 'muted'].includes(val),
  },
  dot: { type: Boolean, default: false },
  pulse: { type: Boolean, default: undefined },
  label: { type: String, default: '' },
  size: {
    type: String,
    default: 'md',
    validator: (val) => ['sm', 'md'].includes(val),
  },
  mono: { type: Boolean, default: false },
})

const slots = useSlots()

function extractSlotText(nodes) {
  if (!Array.isArray(nodes)) return ''
  let text = ''
  for (const node of nodes) {
    if (!node) continue
    if (typeof node.children === 'string') {
      text += node.children
    } else if (Array.isArray(node.children)) {
      text += extractSlotText(node.children)
    }
  }
  return text
}

const resolvedText = computed(() => {
  if (props.label) return props.label
  const vnodes = slots.default ? slots.default() : []
  return extractSlotText(vnodes).trim()
})

const isLive = computed(() => {
  if (props.pulse === true) return true
  if (props.pulse === false) return false
  if (props.tone === 'muted') return false
  return PULSE_STATUS_RE.test(resolvedText.value)
})

const hasImplicitDot = computed(() => {
  if (props.tone === 'muted') return false
  return PULSE_STATUS_RE.test(resolvedText.value) || STATIC_DOT_STATUS_RE.test(resolvedText.value)
})

const showDot = computed(() => props.dot || isLive.value || hasImplicitDot.value)
</script>

<template>
  <span
    class="status-badge"
    :class="[
      `status-badge--${tone}`,
      `status-badge--${size}`,
      { 'is-mono': mono, 'is-live': isLive },
    ]"
  >
    <span
      v-if="showDot"
      class="status-badge__dot"
      :class="{ 'is-live': isLive }"
      aria-hidden="true"
    />
    <span class="status-badge__text">
      <slot>{{ label }}</slot>
    </span>
  </span>
</template>

<style scoped>
.status-badge {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 8px;
  border-radius: var(--radius-none);
  border: 1px solid transparent;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.7),
    0 1px 1.5px rgba(20, 28, 38, 0.035);
  font-family: var(--font-sans);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.4;
  letter-spacing: 0.012em;
  white-space: nowrap;
  flex-shrink: 0;
  vertical-align: middle;
  font-variant-numeric: tabular-nums;
  transition:
    color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 160ms var(--ease-editorial);
}

.status-badge--sm {
  gap: 5px;
  padding: 1.5px 6.5px;
  font-size: 12px;
  line-height: 1.36;
}

.status-badge.is-mono {
  font-family: var(--font-mono);
  letter-spacing: 0.02em;
}

.status-badge__dot {
  position: relative;
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 9999px;
  background-color: currentColor;
  flex-shrink: 0;
}

.status-badge--sm .status-badge__dot {
  width: 5px;
  height: 5px;
}

.status-badge__dot.is-live::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 9999px;
  background-color: currentColor;
  opacity: 0;
  pointer-events: none;
  animation: badgeLivePulse 2.6s var(--ease-editorial) infinite;
}

@keyframes badgeLivePulse {
  0% {
    transform: scale(1);
    opacity: 0.38;
  }
  65% {
    transform: scale(1.95);
    opacity: 0;
  }
  100% {
    transform: scale(1.95);
    opacity: 0;
  }
}

.status-badge__text {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.status-badge--accent {
  color: var(--accent-ink);
  background: linear-gradient(180deg, #FAF3F6 0%, var(--accent-soft) 100%);
  border-color: var(--accent-border);
}

.status-badge--tech {
  color: var(--tech-blue);
  background: linear-gradient(180deg, #F4F7FB 0%, var(--tech-blue-soft) 100%);
  border-color: var(--tech-blue-border);
}

.status-badge--jade {
  color: var(--jade);
  background: linear-gradient(180deg, #F3FAF7 0%, var(--jade-soft) 100%);
  border-color: var(--jade-border);
}

.status-badge--brass {
  color: var(--brass);
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--brass-soft) 100%);
  border-color: var(--brass-border);
}

.status-badge--ink {
  color: var(--ink-primary);
  background: linear-gradient(180deg, rgba(20, 28, 38, 0.04) 0%, rgba(20, 28, 38, 0.075) 100%);
  border-color: var(--border-strong);
}

.status-badge--muted {
  color: var(--ink-secondary);
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
  border-color: var(--border-default);
}

@media (prefers-reduced-motion: reduce) {
  .status-badge {
    transition: none;
  }

  .status-badge__dot.is-live::after {
    animation: none;
    opacity: 0;
  }
}
</style>
