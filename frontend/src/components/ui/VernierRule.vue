<script setup>
import { computed } from 'vue'

const props = defineProps({
  index: { type: [String, Number], default: '' },
  num: { type: [String, Number], default: '' },
  showIndex: { type: Boolean, default: false },
  label: { type: String, default: '' },
  meta: { type: String, default: '' },
  accent: { type: Boolean, default: false },
})

const displayIndex = computed(() => {
  if (!props.showIndex) return ''
  const raw = props.index !== '' && props.index !== null && props.index !== undefined
    ? props.index
    : props.num
  return raw === null || raw === undefined ? '' : String(raw).trim()
})
</script>

<template>
  <div class="vernier-rule" :class="{ 'is-accent': accent }">
    <div v-if="displayIndex || label || meta || $slots.right" class="vernier-rule__head">
      <div class="vernier-rule__left">
        <span v-if="displayIndex" class="vernier-rule__index">{{ displayIndex }}</span>
        <span v-if="label" class="vernier-rule__label">{{ label }}</span>
      </div>
      <div v-if="meta || $slots.right" class="vernier-rule__right">
        <span v-if="meta" class="vernier-rule__meta">{{ meta }}</span>
        <slot name="right" />
      </div>
    </div>
    <div class="vernier-rule__track hairline-draw" aria-hidden="true">
      <span class="vernier-rule__line" />
      <span class="vernier-rule__ticks">
        <i class="vernier-rule__tick is-major" />
        <i class="vernier-rule__tick" />
        <i class="vernier-rule__tick is-major" />
        <i class="vernier-rule__tick" />
        <i class="vernier-rule__tick is-major" />
      </span>
      <span class="vernier-rule__center">
        <i class="vernier-rule__mid-tick" />
        <i class="vernier-rule__mid-diamond" />
        <i class="vernier-rule__mid-tick" />
      </span>
      <span class="vernier-rule__end">
        <i class="vernier-rule__tick" />
        <i class="vernier-rule__tick is-major" />
      </span>
    </div>
  </div>
</template>

<style scoped>
.vernier-rule {
  width: 100%;
  min-width: 0;
}

.vernier-rule__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 7px;
}

.vernier-rule__left,
.vernier-rule__right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.vernier-rule__left {
  align-items: baseline;
}

.vernier-rule__right {
  margin-left: auto;
  flex-wrap: wrap;
  max-width: 100%;
}

.vernier-rule__index,
.vernier-rule__meta {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  color: var(--vernier-muted, var(--ink-muted));
}

.vernier-rule__index {
  font-weight: 600;
  letter-spacing: 0.08em;
}

.vernier-rule__meta {
  letter-spacing: 0.04em;
}

.vernier-rule__label {
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 600;
  line-height: 1.32;
  letter-spacing: -0.012em;
  color: var(--vernier-ink, var(--ink-primary));
}

.vernier-rule__track {
  position: relative;
  width: 100%;
  height: 9px;
  transform-origin: left center;
  animation: vernierExpand 380ms var(--ease-editorial) both;
}

.vernier-rule__line {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(
    90deg,
    var(--vernier-line, var(--hairline-strong)) 0%,
    var(--vernier-line, var(--hairline-strong)) 38%,
    var(--vernier-brass-line, rgba(138, 106, 47, 0.56)) 50%,
    var(--vernier-line, var(--hairline-strong)) 62%,
    var(--vernier-line, var(--hairline-strong)) 100%
  );
}

.vernier-rule__ticks {
  position: absolute;
  top: 0;
  left: 0;
  display: inline-flex;
  align-items: flex-start;
  gap: 4px;
}

.vernier-rule__end {
  position: absolute;
  top: 0;
  right: 0;
  display: inline-flex;
  align-items: flex-start;
  gap: 4px;
  opacity: 0.72;
  animation: vernierMarkIn 260ms var(--ease-editorial) 150ms both;
}

.vernier-rule__tick {
  display: block;
  width: 1px;
  height: 4px;
  background-color: var(--vernier-line, var(--hairline-strong));
}

.vernier-rule__tick.is-major {
  height: 7px;
}

.vernier-rule__center {
  position: absolute;
  top: -1.5px;
  left: 50%;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  transform: translateX(-50%);
  animation: vernierCenterIn 280ms var(--ease-editorial) 120ms both;
}

.vernier-rule__mid-tick {
  display: block;
  width: 1px;
  height: 5px;
  margin-top: 2px;
  background-color: var(--vernier-brass, var(--brass));
  opacity: 0.62;
}

.vernier-rule__mid-diamond {
  display: block;
  width: 4px;
  height: 4px;
  background-color: var(--vernier-brass, var(--brass-bright));
  border: 1px solid var(--vernier-brass, var(--brass));
  transform: rotate(45deg);
}

.vernier-rule.is-accent .vernier-rule__index {
  color: var(--accent);
}

.vernier-rule.is-accent .vernier-rule__tick:first-child {
  background-color: var(--accent);
}

.vernier-rule.is-accent .vernier-rule__ticks .vernier-rule__tick:nth-child(3) {
  background-color: var(--vernier-brass, var(--brass));
}

@keyframes vernierExpand {
  from {
    opacity: 0.35;
    transform: scaleX(0);
  }
  to {
    opacity: 1;
    transform: scaleX(1);
  }
}

@keyframes vernierMarkIn {
  from {
    opacity: 0;
    transform: scaleY(0.35);
    transform-origin: top center;
  }
  to {
    opacity: 0.72;
    transform: scaleY(1);
    transform-origin: top center;
  }
}

@keyframes vernierCenterIn {
  from {
    opacity: 0;
    transform: translateX(-50%) scale(0.76);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) scale(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  .vernier-rule__track,
  .vernier-rule__center,
  .vernier-rule__end {
    animation: none;
  }

  .vernier-rule__track {
    opacity: 1;
    transform: scaleX(1);
  }

  .vernier-rule__center {
    opacity: 1;
    transform: translateX(-50%);
  }

  .vernier-rule__end {
    opacity: 0.72;
    transform: none;
  }
}
</style>
