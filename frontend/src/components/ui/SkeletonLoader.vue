<script setup>
import { computed } from 'vue'

const props = defineProps({
  variant: {
    type: String,
    default: 'card-grid',
    validator: (val) => ['kpi-row', 'card-grid', 'table', 'list', 'split-pane'].includes(val),
  },
  count: { type: Number, default: 4 },
  label: { type: String, default: '正在加载内容' },
})

const safeCount = computed(() => {
  const num = Math.floor(Number(props.count))
  if (!Number.isFinite(num) || num < 1) return 1
  return Math.min(num, 24)
})
</script>

<template>
  <div
    class="skeleton-loader"
    :class="`is-${variant}`"
    role="status"
    aria-busy="true"
    :aria-label="label"
  >
    <div v-if="variant === 'kpi-row'" class="sk-kpi-grid" aria-hidden="true">
      <div
        v-for="i in safeCount"
        :key="i"
        class="sk-kpi-cell"
        :style="{ '--sk-delay': `${Math.min((i - 1) * 70, 420)}ms` }"
      >
        <div class="sk-block sk-h-xs sk-w-45" />
        <div class="sk-block sk-h-xl sk-w-65" />
        <div class="sk-block sk-h-xs sk-w-75" />
      </div>
    </div>

    <div v-else-if="variant === 'card-grid'" class="sk-card-grid" aria-hidden="true">
      <div
        v-for="i in safeCount"
        :key="i"
        class="sk-card"
        :style="{ '--sk-delay': `${Math.min((i - 1) * 70, 420)}ms` }"
      >
        <div class="sk-card-meta">
          <div class="sk-block sk-h-md sk-w-25" />
          <div class="sk-block sk-h-xs sk-w-30" />
        </div>
        <div class="sk-block sk-h-lg sk-w-80" />
        <div class="sk-card-lines">
          <div class="sk-block sk-h-sm sk-w-100" />
          <div class="sk-block sk-h-sm sk-w-70" />
        </div>
        <div class="sk-card-foot">
          <div class="sk-block sk-h-xs sk-w-35" />
          <div class="sk-block sk-btn-sm" />
        </div>
      </div>
    </div>

    <div v-else-if="variant === 'table'" class="sk-table" aria-hidden="true">
      <div class="sk-table-head">
        <div class="sk-block sk-h-xs sk-w-15" />
        <div class="sk-block sk-h-xs sk-w-35" />
        <div class="sk-block sk-h-xs sk-w-20" />
        <div class="sk-block sk-h-xs sk-w-15" />
      </div>
      <div
        v-for="i in safeCount"
        :key="i"
        class="sk-table-row"
        :style="{ '--sk-delay': `${Math.min((i - 1) * 65, 390)}ms` }"
      >
        <div class="sk-block sk-h-sm sk-w-15" />
        <div class="sk-block sk-h-sm sk-w-35" />
        <div class="sk-block sk-h-sm sk-w-20" />
        <div class="sk-block sk-h-sm sk-w-15" />
      </div>
    </div>

    <div v-else-if="variant === 'list'" class="sk-list" aria-hidden="true">
      <div
        v-for="i in safeCount"
        :key="i"
        class="sk-list-row"
        :style="{ '--sk-delay': `${Math.min((i - 1) * 65, 390)}ms` }"
      >
        <div class="sk-block sk-avatar" />
        <div class="sk-list-body">
          <div class="sk-block sk-h-md sk-w-45" />
          <div class="sk-block sk-h-xs sk-w-75" />
        </div>
        <div class="sk-block sk-h-sm sk-w-15" />
      </div>
    </div>

    <div v-else class="sk-split" aria-hidden="true">
      <div class="sk-split-aside">
        <div
          v-for="i in safeCount"
          :key="i"
          class="sk-split-nav-item"
          :style="{ '--sk-delay': `${Math.min((i - 1) * 65, 390)}ms` }"
        >
          <div class="sk-block sk-h-sm sk-w-65" />
          <div class="sk-block sk-h-xs sk-w-40" />
        </div>
      </div>
      <div class="sk-split-main">
        <div class="sk-split-header">
          <div class="sk-block sk-h-lg sk-w-50" />
          <div class="sk-block sk-h-xs sk-w-25" />
        </div>
        <div class="sk-split-metrics">
          <div class="sk-split-metric-box">
            <div class="sk-block sk-h-xs sk-w-45" />
            <div class="sk-block sk-h-lg sk-w-60" />
          </div>
          <div class="sk-split-metric-box">
            <div class="sk-block sk-h-xs sk-w-45" />
            <div class="sk-block sk-h-lg sk-w-60" />
          </div>
        </div>
        <div class="sk-split-prose">
          <div class="sk-block sk-h-sm sk-w-100" />
          <div class="sk-block sk-h-sm sk-w-90" />
          <div class="sk-block sk-h-sm sk-w-75" />
          <div class="sk-block sk-h-sm sk-w-60" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.skeleton-loader {
  width: 100%;
  border-radius: var(--radius-none);
}

.sk-block {
  position: relative;
  overflow: hidden;
  border-radius: var(--radius-none);
  background-color: var(--bg-subtle);
  box-shadow: inset 0 1px 0 rgba(20, 28, 38, 0.03);
}

.sk-block::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    108deg,
    rgba(255, 255, 255, 0) 18%,
    rgba(255, 253, 249, 0.48) 43%,
    rgba(255, 255, 255, 0.84) 50%,
    rgba(248, 244, 236, 0.42) 57%,
    rgba(255, 255, 255, 0) 82%
  );
  transform: translate3d(-100%, 0, 0);
  animation: mineralSweep 1.85s linear infinite;
  animation-delay: var(--sk-delay, 0ms);
}

@keyframes mineralSweep {
  0% {
    transform: translate3d(-100%, 0, 0);
  }
  100% {
    transform: translate3d(100%, 0, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .sk-block::after {
    animation: none;
    display: none;
  }
}

.sk-h-xs { height: 12px; }
.sk-h-sm { height: 14px; }
.sk-h-md { height: 16px; }
.sk-h-lg { height: 22px; }
.sk-h-xl { height: 30px; }
.sk-btn-sm { width: 78px; height: 30px; flex-shrink: 0; }
.sk-avatar { width: 34px; height: 34px; flex-shrink: 0; }

.sk-w-15 { width: 15%; }
.sk-w-20 { width: 20%; }
.sk-w-25 { width: 25%; }
.sk-w-30 { width: 30%; }
.sk-w-35 { width: 35%; }
.sk-w-40 { width: 40%; }
.sk-w-45 { width: 45%; }
.sk-w-50 { width: 50%; }
.sk-w-60 { width: 60%; }
.sk-w-65 { width: 65%; }
.sk-w-70 { width: 70%; }
.sk-w-75 { width: 75%; }
.sk-w-80 { width: 80%; }
.sk-w-90 { width: 90%; }
.sk-w-100 { width: 100%; }

.sk-kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}

.sk-kpi-cell,
.sk-card,
.sk-table,
.sk-list,
.sk-split-aside,
.sk-split-main {
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-none);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.sk-kpi-cell {
  padding: 18px 20px;
  min-height: 114px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
}

.sk-card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(272px, 1fr));
  gap: 16px;
}

.sk-card {
  padding: 20px 22px;
  min-height: 218px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sk-card-meta,
.sk-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.sk-card-lines {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.sk-card-foot {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--border-subtle);
}

.sk-table-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 44px;
  padding: 13px 16px;
  background-color: var(--bg-subtle);
  border-top: 2px solid var(--border-strong);
  border-bottom: 1px solid var(--border-default);
}

.sk-table-head .sk-block {
  background-color: var(--bg-muted);
  box-shadow: none;
}

.sk-table-head .sk-block::after {
  animation: none;
  display: none;
}

.sk-table-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 51px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-subtle);
}

.sk-table-row:last-child,
.sk-list-row:last-child,
.sk-split-nav-item:last-child {
  border-bottom: none;
}

.sk-list-row {
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 70px;
  padding: 15px 18px;
  border-bottom: 1px solid var(--border-subtle);
}

.sk-list-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sk-split {
  display: grid;
  grid-template-columns: minmax(220px, 30%) 1fr;
  gap: 16px;
}

.sk-split-nav-item {
  min-height: 72px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
}

.sk-split-main {
  padding: 22px 24px;
  min-height: 360px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.sk-split-header {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-subtle);
}

.sk-split-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.sk-split-metric-box {
  min-height: 76px;
  padding: 14px 16px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-none);
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
}

.sk-split-prose {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

@media (max-width: 768px) {
  .sk-split,
  .sk-split-metrics {
    grid-template-columns: 1fr;
  }
}
</style>
