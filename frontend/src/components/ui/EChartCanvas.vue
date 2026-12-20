<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart, RadarChart, SankeyChart } from 'echarts/charts'
import {
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  MarkLineComponent,
  RadarComponent,
} from 'echarts/components'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'
import { prefersReducedMotion } from '../../composables/useMotion'

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  SankeyChart,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  MarkLineComponent,
  RadarComponent,
  LabelLayout,
  CanvasRenderer,
])

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '280px' },
  theme: {
    type: String,
    default: 'light',
    validator: (val) => val === 'light' || val === 'dark',
  },
  ariaLabel: { type: String, default: '数据可视化图表' },
})

const emit = defineEmits(['ready', 'chart-click'])

const containerRef = ref(null)
const isRendered = ref(false)

let chartInstance = null
let resizeObserver = null
let resizeTimer = null
let rafId = null
let revealRafId = null
let isUnmounted = false

const hasValidOption = computed(() => {
  return Boolean(props.option && typeof props.option === 'object' && Object.keys(props.option).length > 0)
})

function hasContainerSize() {
  const el = containerRef.value
  return Boolean(el && el.clientWidth > 0 && el.clientHeight > 0)
}

function handleChartClick(params) {
  emit('chart-click', params)
}

function initChart() {
  if (isUnmounted) return false
  const el = containerRef.value
  if (!el || chartInstance || !hasContainerSize()) return false

  chartInstance = echarts.init(el, props.theme === 'dark' ? 'dark' : undefined, {
    renderer: 'canvas',
  })
  chartInstance.on('click', handleChartClick)
  emit('ready', chartInstance)
  return true
}

function cancelRevealFrame() {
  if (revealRafId !== null && typeof window !== 'undefined') {
    window.cancelAnimationFrame(revealRafId)
    revealRafId = null
  }
}

function applyOption(opt) {
  if (isUnmounted) return
  if (!opt || typeof opt !== 'object' || Object.keys(opt).length === 0) {
    cancelRevealFrame()
    isRendered.value = false
    return
  }

  if (!chartInstance && !initChart()) {
    return
  }

  const reduceMotion = prefersReducedMotion()
  const resolvedOption =
    reduceMotion && opt.animation !== false ? { ...opt, animation: false } : opt
  chartInstance.setOption(resolvedOption, true)

  if (isRendered.value) return

  cancelRevealFrame()
  if (reduceMotion || typeof window === 'undefined') {
    isRendered.value = true
    return
  }

  revealRafId = window.requestAnimationFrame(() => {
    revealRafId = null
    if (!isUnmounted && chartInstance) {
      isRendered.value = true
    }
  })
}

function performResize() {
  if (isUnmounted || !hasContainerSize()) return

  if (!chartInstance) {
    if (initChart() && hasValidOption.value) {
      applyOption(props.option)
    }
    return
  }

  chartInstance.resize({ animation: { duration: prefersReducedMotion() ? 0 : 160 } })
}

function scheduleThrottledResize() {
  if (isUnmounted || typeof window === 'undefined') return
  if (resizeTimer !== null) return

  resizeTimer = window.setTimeout(() => {
    resizeTimer = null
    if (isUnmounted) return
    if (rafId !== null) {
      window.cancelAnimationFrame(rafId)
    }
    rafId = window.requestAnimationFrame(() => {
      rafId = null
      if (!isUnmounted) {
        performResize()
      }
    })
  }, 80)
}

function disposeChart() {
  cancelRevealFrame()
  if (chartInstance) {
    chartInstance.off('click', handleChartClick)
    chartInstance.dispose()
    chartInstance = null
  }
  isRendered.value = false
}

watch(
  () => props.option,
  (nextOption) => {
    applyOption(nextOption)
  },
  { deep: true },
)

watch(
  () => props.theme,
  async () => {
    disposeChart()
    await nextTick()
    if (isUnmounted) return
    if (hasValidOption.value) {
      applyOption(props.option)
    }
  },
)

watch(
  () => props.height,
  async () => {
    await nextTick()
    if (isUnmounted) return
    scheduleThrottledResize()
  },
)

onMounted(async () => {
  await nextTick()
  if (isUnmounted) return
  if (hasValidOption.value) {
    applyOption(props.option)
  }

  if (typeof ResizeObserver !== 'undefined' && containerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      scheduleThrottledResize()
    })
    resizeObserver.observe(containerRef.value)
  }
})

onBeforeUnmount(() => {
  isUnmounted = true
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (resizeTimer !== null && typeof window !== 'undefined') {
    window.clearTimeout(resizeTimer)
    resizeTimer = null
  }
  if (rafId !== null && typeof window !== 'undefined') {
    window.cancelAnimationFrame(rafId)
    rafId = null
  }
  disposeChart()
})

defineExpose({
  getInstance: () => chartInstance,
  resize: performResize,
})
</script>

<template>
  <div
    class="ed-chart-frame"
    :class="[`ed-chart--${theme}`, { 'is-ready': isRendered }]"
    role="region"
    :aria-label="ariaLabel"
    :style="{ height }"
  >
    <div
      ref="containerRef"
      class="ed-chart-canvas"
      :class="{ 'is-ready': isRendered }"
    />

    <Transition name="ed-chart-fade">
      <div
        v-if="!isRendered"
        class="ed-chart-skeleton"
        aria-hidden="true"
      >
        <div class="ed-chart-skeleton-grid">
          <span class="ed-chart-skeleton-bar" style="height: 38%" />
          <span class="ed-chart-skeleton-bar" style="height: 64%" />
          <span class="ed-chart-skeleton-bar" style="height: 52%" />
          <span class="ed-chart-skeleton-bar" style="height: 78%" />
          <span class="ed-chart-skeleton-bar" style="height: 46%" />
        </div>
        <span class="ed-chart-skeleton-axis" />
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.ed-chart-frame {
  position: relative;
  width: 100%;
  min-width: 0;
  border-radius: var(--radius-none);
  overflow: hidden;
  transition:
    background-color 280ms var(--ease-editorial),
    border-color 280ms var(--ease-editorial);
}

.ed-chart--light {
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--shadow-inset-top);
}

.ed-chart--light.is-ready {
  background-color: rgba(255, 255, 255, 0.76);
  border-color: rgba(20, 28, 38, 0.09);
}

.ed-chart--dark {
  background-color: var(--stage-dark-2);
  border: 1px solid var(--stage-hairline);
  box-shadow: var(--shadow-inset-dark);
}

.ed-chart-canvas {
  width: 100%;
  height: 100%;
  opacity: 0;
  transform: translate3d(0, 6px, 0);
  transition:
    opacity 320ms var(--ease-editorial),
    transform 380ms var(--ease-out-expo);
}

.ed-chart-canvas.is-ready {
  opacity: 1;
  transform: translate3d(0, 0, 0);
}

.ed-chart-skeleton {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 10px;
  padding: 20px 18px 16px;
  pointer-events: none;
}

.ed-chart--light .ed-chart-skeleton {
  background-color: var(--bg-canvas);
}

.ed-chart--dark .ed-chart-skeleton {
  background-color: var(--stage-dark-2);
}

.ed-chart-fade-leave-active {
  transition: opacity 220ms var(--ease-editorial);
}

.ed-chart-fade-leave-to {
  opacity: 0;
}

.ed-chart-skeleton-grid {
  flex: 1 1 auto;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: end;
  gap: 14px;
  padding-top: 12px;
}

.ed-chart-skeleton-bar {
  display: block;
  width: 100%;
  border-radius: var(--radius-none);
  animation: ed-chart-pulse 1.6s var(--ease-out-quart) infinite;
}

.ed-chart--light .ed-chart-skeleton-bar {
  background-color: var(--bg-muted);
}

.ed-chart--dark .ed-chart-skeleton-bar {
  background-color: rgba(196, 210, 230, 0.14);
}

.ed-chart-skeleton-axis {
  display: block;
  width: 100%;
  height: 1px;
}

.ed-chart--light .ed-chart-skeleton-axis {
  background-color: var(--border-default);
}

.ed-chart--dark .ed-chart-skeleton-axis {
  background-color: var(--stage-hairline);
}

@keyframes ed-chart-pulse {
  0%,
  100% {
    opacity: 0.45;
  }
  50% {
    opacity: 0.92;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ed-chart-frame,
  .ed-chart-canvas,
  .ed-chart-fade-leave-active {
    transition: none !important;
  }

  .ed-chart-canvas {
    transform: none;
  }

  .ed-chart-skeleton-bar {
    animation: none;
    opacity: 0.65;
  }
}
</style>
