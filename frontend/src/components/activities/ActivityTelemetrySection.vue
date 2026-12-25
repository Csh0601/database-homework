<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import { prefersReducedMotion } from '../../composables/useMotion'
import { SZU_PALETTE } from '../../utils/themePalette'
import { clampNumber, formatNumber, formatPercent } from '../../utils/format'
import VernierRule from '../ui/VernierRule.vue'
import EChartCanvas from '../ui/EChartCanvas.vue'

const props = defineProps({
  activities: { type: Array, default: () => [] },
  categories: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  selectedStatus: { type: String, default: 'ALL' },
  statusCounts: {
    type: Object,
    default: () => ({ total: 0, open: 0, full: 0, ended: 0, cancelled: 0, live: 0 }),
  },
  activeStatusLabel: { type: String, default: '全部' },
  isTeacher: { type: Boolean, default: false },
})

const emit = defineEmits(['update:selectedStatus'])

const CAT_LABELS = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']
const showCharts = ref(true)

const escHtml = (raw) =>
  String(raw ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

const shortCategoryName = (name) =>
  CAT_LABELS.find((l) => String(name || '').includes(l)) || String(name || '')

const enrollmentSummary = computed(() => {
  let totalEnrolled = 0
  let totalCapacity = 0
  const byStatus = {
    OPEN: { count: 0, enrolled: 0, capacity: 0 },
    FULL: { count: 0, enrolled: 0, capacity: 0 },
    ENDED: { count: 0, enrolled: 0, capacity: 0 },
    CANCELLED: { count: 0, enrolled: 0, capacity: 0 },
  }
  for (const act of props.activities) {
    const cur = clampNumber(act.current_participants, 0, Number.MAX_SAFE_INTEGER, 0)
    const max = clampNumber(act.max_participants, 0, Number.MAX_SAFE_INTEGER, 0)
    totalEnrolled += cur
    totalCapacity += max
    const st = String(act.activity_status || '').toUpperCase()
    const bucket = byStatus[st] || byStatus.ENDED
    bucket.count += 1
    bucket.enrolled += cur
    bucket.capacity += max
  }
  const avgRate = totalCapacity > 0 ? (totalEnrolled * 100) / totalCapacity : 0
  return {
    totalEnrolled,
    totalCapacity,
    avgRate,
    avgRateText: formatPercent(avgRate, 1),
    byStatus,
  }
})

const categoryStats = computed(() => {
  const map = new Map()
  for (const cat of props.categories) {
    const label = shortCategoryName(cat.category_name) || '其他分类'
    if (!map.has(label)) {
      map.set(label, { name: label, count: 0, enrolled: 0, capacity: 0 })
    }
  }
  for (const act of props.activities) {
    const label = shortCategoryName(act.category_name) || '其他分类'
    if (!map.has(label)) {
      map.set(label, { name: label, count: 0, enrolled: 0, capacity: 0 })
    }
    const bucket = map.get(label)
    bucket.count += 1
    bucket.enrolled += clampNumber(act.current_participants, 0, Number.MAX_SAFE_INTEGER, 0)
    bucket.capacity += clampNumber(act.max_participants, 0, Number.MAX_SAFE_INTEGER, 0)
  }
  const allRows = Array.from(map.values())
  const activeRows = allRows.filter((r) => r.count > 0)
  const rows = activeRows.length > 0 ? activeRows : allRows
  return rows.map((r) => ({
    ...r,
    fillRate: r.capacity > 0 ? Number(formatNumber((r.enrolled * 100) / r.capacity, 1)) : 0,
  }))
})

const PAPER_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: 'rgba(253, 252, 250, 0.94)',
  borderColor: SZU_PALETTE.tooltipBorder,
  borderWidth: 1,
  padding: [11, 15],
  textStyle: {
    color: SZU_PALETTE.inkPrimary,
    fontSize: 12.5,
    fontFamily: "'JetBrains Mono', monospace",
  },
  extraCssText:
    'border-radius: 0; backdrop-filter: blur(12px) saturate(1.15); -webkit-backdrop-filter: blur(12px) saturate(1.15); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), 0 6px 20px -4px rgba(18, 33, 56, 0.12), 0 2px 6px -1px rgba(20, 28, 38, 0.06);',
})

const TOOLTIP_ROW_STYLE =
  'display:flex;align-items:baseline;justify-content:space-between;gap:18px;white-space:nowrap'

const categoryBarOption = computed(() => {
  if (props.loading && props.activities.length === 0) return {}
  const list = categoryStats.value
  if (!list.length) return {}
  const reduced = prefersReducedMotion()

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 480,
    animationEasing: 'cubicOut',
    animationDelay: reduced ? 0 : (idx) => idx * 48,
    animationDurationUpdate: reduced ? 0 : 280,
    animationEasingUpdate: 'cubicOut',
    legend: {
      top: 0,
      right: 0,
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 14,
      icon: 'rect',
      textStyle: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: 12,
      },
      data: ['已报名人数', '核定总名额'],
    },
    grid: {
      top: 32,
      left: 6,
      right: 10,
      bottom: 4,
      containLabel: true,
    },
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
        shadowStyle: { color: 'rgba(24, 47, 83, 0.045)' },
      },
      formatter(params) {
        const idx = params?.[0]?.dataIndex ?? 0
        const row = list[idx]
        if (!row) return ''
        return (
          `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:7px;border-bottom:1px solid rgba(20,28,38,0.08);font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei',sans-serif">${escHtml(row.name)}（共 ${row.count} 场）</div>` +
          `<div style="line-height:1.75;color:${SZU_PALETTE.inkSecondary}">` +
          `<div style="${TOOLTIP_ROW_STYLE}"><span>已报名人数</span><span style="color:${SZU_PALETTE.aiCyan};font-weight:600">${row.enrolled} 人</span></div>` +
          `<div style="${TOOLTIP_ROW_STYLE}"><span>核定总名额</span><span style="color:${SZU_PALETTE.inkPrimary};font-weight:600">${row.capacity} 人</span></div>` +
          `<div style="${TOOLTIP_ROW_STYLE}"><span>平均上座率</span><span style="color:${row.fillRate >= 90 ? SZU_PALETTE.szuGold : SZU_PALETTE.aiBlue};font-weight:600">${formatPercent(row.fillRate, 1)}</span></div>` +
          `</div>`
        )
      },
    },
    xAxis: {
      type: 'category',
      data: list.map((r) => r.name),
      axisLine: {
        show: true,
        lineStyle: { color: 'rgba(24, 47, 83, 0.22)', width: 1 },
      },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: 12,
        interval: 0,
        margin: 10,
        width: 64,
        overflow: 'truncate',
        ellipsis: '…',
      },
    },
    yAxis: {
      type: 'value',
      splitNumber: 4,
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: {
        lineStyle: { color: 'rgba(24, 47, 83, 0.10)', type: 'dashed' },
      },
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: 11.5,
        fontFamily: 'JetBrains Mono, monospace',
        margin: 8,
        formatter: (v) => `${v}人`,
      },
    },
    series: [
      {
        name: '已报名人数',
        type: 'bar',
        barMaxWidth: 16,
        barGap: '24%',
        animationDelay: reduced ? 0 : (idx) => idx * 52,
        itemStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#284B7E' },
              { offset: 1, color: SZU_PALETTE.aiBlue },
            ],
          },
          borderRadius: 0,
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowOffsetY: -2,
            shadowColor: 'rgba(24, 47, 83, 0.22)',
          },
        },
        data: list.map((r) => r.enrolled),
      },
      {
        name: '核定总名额',
        type: 'bar',
        barMaxWidth: 16,
        animationDelay: reduced ? 0 : (idx) => idx * 52 + 70,
        itemStyle: {
          color: SZU_PALETTE.aiBlueSoft,
          borderColor: 'rgba(24, 47, 83, 0.36)',
          borderWidth: 1,
          borderRadius: 0,
        },
        emphasis: {
          itemStyle: {
            color: 'rgba(24, 47, 83, 0.12)',
            borderColor: 'rgba(24, 47, 83, 0.56)',
          },
        },
        data: list.map((r) => r.capacity),
      },
    ],
  }
})

const PIE_HEIGHT = 210
const pieWrapRef = ref(null)
const pieWidth = ref(0)
let pieResizeObserver = null

function updatePieWidth(width) {
  const raw = Number(width) || 0
  if (raw <= 0) return
  const next = Math.floor(raw / 8) * 8
  if (next !== pieWidth.value) pieWidth.value = next
}

watch(
  pieWrapRef,
  (el) => {
    if (pieResizeObserver) {
      pieResizeObserver.disconnect()
      pieResizeObserver = null
    }
    if (!el) return
    updatePieWidth(el.clientWidth)
    if (typeof ResizeObserver !== 'undefined') {
      pieResizeObserver = new ResizeObserver((entries) => {
        updatePieWidth(entries?.[0]?.contentRect?.width ?? el.clientWidth)
      })
      pieResizeObserver.observe(el)
    }
  },
  { flush: 'post' },
)

onBeforeUnmount(() => {
  if (pieResizeObserver) {
    pieResizeObserver.disconnect()
    pieResizeObserver = null
  }
})

const estimateTextWidth = (text, asciiPx = 7.6, cjkPx = 13) =>
  Array.from(String(text || '')).reduce((sum, ch) => sum + (ch.charCodeAt(0) > 255 ? cjkPx : asciiPx), 0)

const statusPieOption = computed(() => {
  if (props.loading && props.activities.length === 0) return {}
  const total = props.statusCounts.total
  const summary = enrollmentSummary.value
  const reduced = prefersReducedMotion()

  const rawItems = [
    {
      name: '可报名',
      statusKey: 'OPEN',
      value: props.statusCounts.open,
      color: SZU_PALETTE.aiCyan,
      enrolled: summary.byStatus.OPEN.enrolled,
      capacity: summary.byStatus.OPEN.capacity,
    },
    {
      name: '已满员',
      statusKey: 'FULL',
      value: props.statusCounts.full,
      color: SZU_PALETTE.szuRed,
      enrolled: summary.byStatus.FULL.enrolled,
      capacity: summary.byStatus.FULL.capacity,
    },
    {
      name: '已结束',
      statusKey: 'ENDED',
      value: props.statusCounts.ended,
      color: SZU_PALETTE.inkMuted,
      enrolled: summary.byStatus.ENDED.enrolled,
      capacity: summary.byStatus.ENDED.capacity,
    },
  ]

  if (props.statusCounts.cancelled > 0) {
    rawItems.push({
      name: '已取消',
      statusKey: 'CANCELLED',
      value: props.statusCounts.cancelled,
      color: SZU_PALETTE.szuGoldMetal,
      enrolled: summary.byStatus.CANCELLED.enrolled,
      capacity: summary.byStatus.CANCELLED.capacity,
    })
  }

  const itemLookup = Object.fromEntries(rawItems.map((i) => [i.name, i]))

  const sharePctOf = (item) => (total > 0 ? Math.round((item.value * 100) / total) : 0)
  const LEGEND_NAME_W = 48
  const MIN_EDGE_GAP = 20
  const MIN_INNER_GAP = 22
  const chartW = pieWidth.value
  const isCompactSide = chartW > 0 && chartW < 460
  const outerRatio = isCompactSide ? 0.66 : 0.72
  const innerRatio = isCompactSide ? 0.44 : 0.49
  const sideOuterR = (Math.min(chartW || PIE_HEIGHT, PIE_HEIGHT) / 2) * outerRatio
  const pieDiameter = sideOuterR * 2
  const metaMaxW = Math.max(
    0,
    ...rawItems.map((i) => estimateTextWidth(`${i.value} 场 · ${sharePctOf(i)}%`)),
  )
  const legendBoxW = Math.ceil(10 + 5 + LEGEND_NAME_W + metaMaxW + 18)
  const minRequiredW = pieDiameter + MIN_INNER_GAP + legendBoxW + MIN_EDGE_GAP * 2
  const sideLayout = chartW === 0 || chartW >= minRequiredW

  let pieCenter = ['50%', '37%']
  let pieRadius = ['36%', '56%']
  let legendLayout = {
    type: 'plain',
    orient: 'horizontal',
    left: 'center',
    bottom: 4,
    width: chartW > 0 ? Math.max(200, chartW - 24) : '92%',
    itemGap: 10,
    padding: [4, 6],
  }

  if (sideLayout) {
    pieRadius = [`${Math.round(innerRatio * 100)}%`, `${Math.round(outerRatio * 100)}%`]
    if (chartW === 0) {
      pieCenter = ['30%', '52%']
      legendLayout = {
        type: 'plain',
        orient: 'vertical',
        right: '8%',
        top: 'middle',
        itemGap: 12,
        padding: [4, 6],
      }
    } else {
      const preferredGap = Math.round(Math.max(MIN_INNER_GAP, Math.min(44, chartW * 0.075)))
      const maxFeasibleGap = Math.max(MIN_INNER_GAP, chartW - pieDiameter - legendBoxW - MIN_EDGE_GAP * 2)
      const innerGap = Math.min(preferredGap, maxFeasibleGap)
      const contentW = pieDiameter + innerGap + legendBoxW
      const edgeGap = Math.max(MIN_EDGE_GAP, Math.round((chartW - contentW) / 2))
      const pieCenterX = Math.round(edgeGap + sideOuterR)
      pieCenter = [pieCenterX, '52%']
      legendLayout = {
        type: 'plain',
        orient: 'vertical',
        right: edgeGap,
        top: 'middle',
        itemGap: 12,
        padding: [4, 6],
      }
    }
  }

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 540,
    animationEasing: 'cubicOut',
    animationDelay: reduced ? 0 : (idx) => 90 + idx * 65,
    animationDurationUpdate: reduced ? 0 : 300,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'item',
      formatter(params) {
        const d = params?.data
        if (!d || !d.statusKey) return ''
        const sharePct = formatPercent(total > 0 ? (d.value * 100) / total : 0, 1)
        const capPct = formatPercent(d.capacity > 0 ? (d.enrolled * 100) / d.capacity : 0, 1)
        return (
          `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:7px;border-bottom:1px solid rgba(20,28,38,0.08);font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei',sans-serif">${escHtml(d.name)}</div>` +
          `<div style="line-height:1.75;color:${SZU_PALETTE.inkSecondary}">` +
          `<div style="${TOOLTIP_ROW_STYLE}"><span>活动场次</span><span style="color:${SZU_PALETTE.inkPrimary};font-weight:600">${d.value} 场 (${sharePct})</span></div>` +
          `<div style="${TOOLTIP_ROW_STYLE}"><span>报名人数</span><span style="color:${SZU_PALETTE.aiCyan};font-weight:600">${d.enrolled} / ${d.capacity} 人 (${capPct})</span></div>` +
          `<div style="margin-top:6px;padding-top:5px;border-top:1px dashed rgba(20,28,38,0.1);font-size:11.5px;color:${SZU_PALETTE.szuGold}">点击扇区可筛选该状态活动</div>` +
          `</div>`
        )
      },
    },
    legend: {
      ...legendLayout,
      icon: 'rect',
      itemWidth: 10,
      itemHeight: 10,
      data: rawItems.map((i) => i.name),
      formatter(name) {
        const item = itemLookup[name]
        if (!item) return name
        return `{name|${name}}{meta|${item.value} 场 · ${sharePctOf(item)}%}`
      },
      textStyle: {
        rich: {
          name: {
            color: SZU_PALETTE.inkPrimary,
            fontSize: 12.5,
            fontWeight: 500,
            width: LEGEND_NAME_W,
          },
          meta: {
            color: SZU_PALETTE.inkSecondary,
            fontSize: 12,
            fontFamily: 'JetBrains Mono, monospace',
          },
        },
      },
    },
    series: [
      {
        name: '活动状态分布',
        type: 'pie',
        radius: pieRadius,
        center: pieCenter,
        avoidLabelOverlap: true,
        selectedMode: 'single',
        selectedOffset: 5,
        label: { show: false },
        labelLine: { show: false },
        emphasis: {
          scale: true,
          scaleSize: 6,
          itemStyle: {
            shadowBlur: 16,
            shadowOffsetY: 4,
            shadowColor: 'rgba(18, 33, 56, 0.22)',
          },
        },
        data: rawItems.map((item) => ({
          name: item.name,
          value: item.value,
          statusKey: item.statusKey,
          enrolled: item.enrolled,
          capacity: item.capacity,
          selected: props.selectedStatus === item.statusKey,
          itemStyle: {
            color: item.color,
            borderColor: SZU_PALETTE.cardBg,
            borderWidth: 2,
            borderRadius: 0,
          },
        })),
      },
      {
        name: '中心统计',
        type: 'pie',
        radius: ['0%', '0%'],
        center: pieCenter,
        animation: false,
        silent: true,
        legendHoverLink: false,
        tooltip: { show: false },
        itemStyle: { opacity: 0 },
        labelLine: { show: false },
        data: [
          {
            value: 1,
            name: '',
            label: {
              show: true,
              position: 'center',
              formatter: () => `{total|${total} 场}\n{sub|${summary.totalEnrolled} 人次}`,
              rich: {
                total: {
                  fontSize: sideLayout ? 15 : 13.5,
                  fontWeight: 700,
                  color: SZU_PALETTE.inkPrimary,
                  lineHeight: sideLayout ? 20 : 18,
                  fontFamily: 'JetBrains Mono, monospace',
                },
                sub: {
                  fontSize: sideLayout ? 12 : 11.5,
                  color: SZU_PALETTE.inkSecondary,
                  lineHeight: sideLayout ? 17 : 16,
                  fontFamily: 'JetBrains Mono, monospace',
                },
              },
            },
          },
        ],
      },
    ],
  }
})

function handleStatusPieClick(params) {
  const targetKey = params?.data?.statusKey
  if (!targetKey) return
  emit('update:selectedStatus', props.selectedStatus === targetKey ? 'ALL' : targetKey)
}
</script>

<template>
  <section
    class="overview-section"
    :aria-label="isTeacher ? '班级活动与出勤督导概览' : '活动数据概览'"
  >
    <VernierRule
      index="01"
      :label="isTeacher ? '出勤与报名督导概览' : '活动数据概览'"
      :meta="`累计报名 ${enrollmentSummary.totalEnrolled}/${enrollmentSummary.totalCapacity} 人次 · 平均上座率 ${enrollmentSummary.avgRateText}`"
    >
      <template #right>
        <button
          type="button"
          class="ed-btn ed-btn--ghost ed-btn--sm chart-toggle-btn"
          :aria-expanded="showCharts"
          aria-controls="act-overview-charts"
          @click="showCharts = !showCharts"
        >
          <span>{{ showCharts ? '收起图表' : '展开图表' }}</span>
          <ChevronDown
            :size="14"
            class="chart-toggle-icon"
            :class="{ 'is-open': showCharts }"
            aria-hidden="true"
          />
        </button>
      </template>
    </VernierRule>

    <Transition name="telemetry-fold">
      <div v-if="showCharts" id="act-overview-charts" class="telemetry-body">
        <div
          v-if="categoryStats.length > 0"
          class="telemetry-cat-strip"
          role="list"
          aria-label="各类别活动统计"
        >
          <div
            v-for="(cat, idx) in categoryStats"
            :key="cat.name"
            class="telemetry-cat-chip"
            role="listitem"
            :title="`${cat.name}：${cat.count} 场 · 已报名 ${cat.enrolled}/${cat.capacity} 人 (${formatPercent(cat.fillRate, 1)})`"
          >
            <span
              class="telemetry-cat-swatch"
              :style="{ backgroundColor: SZU_PALETTE.chartSeries[idx % SZU_PALETTE.chartSeries.length] }"
              aria-hidden="true"
            />
            <span class="telemetry-cat-name">{{ cat.name }}</span>
            <span class="telemetry-cat-count mono-meta tabular-nums">{{ cat.count }} 场</span>
            <span
              class="telemetry-cat-rate mono-meta tabular-nums"
              :class="{ 'is-high': cat.fillRate >= 90 }"
            >
              {{ formatPercent(cat.fillRate, 0) }}
            </span>
          </div>
        </div>

        <div class="hairline-grid charts-dual-grid">
          <article class="hairline-cell hairline-cell--elevated chart-panel chart-panel--blue">
            <header class="chart-panel-head act-chart-head">
              <div class="chart-title-group">
                <h2 class="chart-panel-title act-chart-title" title="各类别活动报名人数与总容量对比">各类别活动报名人数与总容量对比</h2>
                <span class="chart-panel-sub act-chart-sub" title="按类别汇总已报名总人数与核定总名额">按类别汇总已报名总人数与核定总名额</span>
              </div>
              <span class="chart-meta-tag mono-meta">{{ categoryStats.length }} 个类别</span>
            </header>
            <EChartCanvas
              :option="categoryBarOption"
              height="210px"
              aria-label="各类别活动报名人数与总容量对比柱状图"
            />
          </article>

          <article class="hairline-cell hairline-cell--elevated chart-panel chart-panel--red">
            <header class="chart-panel-head act-chart-head">
              <div class="chart-title-group">
                <h2 class="chart-panel-title act-chart-title" title="活动状态与报名分布">活动状态与报名分布</h2>
                <span class="chart-panel-sub act-chart-sub" title="展示各状态场次占比，点击扇区可筛选下方活动">展示各状态场次占比，点击扇区可筛选下方活动</span>
              </div>
              <button
                v-if="selectedStatus !== 'ALL'"
                type="button"
                class="chart-filter-reset mono-meta"
                :title="`已筛选：${activeStatusLabel}，点击清除状态筛选`"
                @click="emit('update:selectedStatus', 'ALL')"
              >
                已筛选：{{ activeStatusLabel }} ×
              </button>
              <span v-else class="chart-meta-tag mono-meta">共 {{ statusCounts.total }} 场</span>
            </header>
            <div ref="pieWrapRef" class="pie-chart-wrap">
              <EChartCanvas
                :option="statusPieOption"
                :height="`${PIE_HEIGHT}px`"
                aria-label="活动状态与报名分布环形图"
                @chart-click="handleStatusPieClick"
              />
            </div>
          </article>
        </div>
      </div>
    </Transition>
  </section>
</template>

<style scoped>
.overview-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.chart-toggle-btn {
  min-height: 28px;
  padding: 0 10px;
  font-size: 12px;
  gap: 4px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    border-color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.chart-toggle-btn:hover {
  border-color: var(--border-strong);
  background-color: var(--surface-hover);
  color: var(--ink-primary);
}

.chart-toggle-icon {
  transition: transform 220ms var(--ease-editorial);
}

.chart-toggle-icon.is-open {
  transform: rotate(180deg);
}

.telemetry-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.telemetry-cat-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.telemetry-cat-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 10px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-xs);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    transform 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial);
}

.telemetry-cat-chip:hover {
  transform: translateY(-2px);
  border-color: var(--border-hover-paper);
  background-color: var(--surface-elevated);
  box-shadow: var(--shadow-sm);
}

.telemetry-cat-swatch {
  width: 6px;
  height: 6px;
  flex-shrink: 0;
}

.telemetry-cat-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.telemetry-cat-count {
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.telemetry-cat-rate {
  padding-left: 6px;
  border-left: 1px solid var(--border-subtle);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
}

.telemetry-cat-rate.is-high {
  color: var(--brass);
}

.charts-dual-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  min-width: 0;
}

.chart-panel {
  min-width: 0;
  max-width: 100%;
}

.pie-chart-wrap {
  width: 100%;
  min-width: 0;
}

.act-chart-head {
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
  padding-bottom: 0;
  border-bottom: none;
}

.chart-title-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.act-chart-title,
.act-chart-sub {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chart-meta-tag {
  padding: 2px 7px;
  font-size: 11.5px;
  color: var(--ink-secondary);
  background-color: var(--bg-canvas);
  border: 1px solid var(--hairline);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    transform 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 160ms var(--ease-editorial);
}

.chart-meta-tag:hover {
  transform: translateY(-1px);
  border-color: var(--border-hover-paper);
  color: var(--ink-primary);
  box-shadow: var(--shadow-xs);
}

.chart-filter-reset {
  min-height: 26px;
  padding: 2px 9px;
  font-size: 11.5px;
  color: var(--accent);
  background-color: var(--accent-soft);
  border: 1px solid var(--accent);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    transform 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 160ms var(--ease-editorial);
}

.chart-filter-reset:hover {
  transform: translateY(-1px);
  background-color: var(--accent);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-xs);
}

.telemetry-fold-enter-active,
.telemetry-fold-leave-active {
  transition:
    opacity 240ms var(--ease-editorial),
    transform 240ms var(--ease-editorial);
}

.telemetry-fold-enter-from,
.telemetry-fold-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 960px) {
  .charts-dual-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .chart-toggle-btn,
  .chart-toggle-icon,
  .telemetry-cat-chip,
  .chart-meta-tag,
  .chart-filter-reset,
  .telemetry-fold-enter-active,
  .telemetry-fold-leave-active {
    transition: none;
  }

  .telemetry-cat-chip:hover,
  .chart-meta-tag:hover,
  .chart-filter-reset:hover,
  .telemetry-fold-enter-from,
  .telemetry-fold-leave-to {
    transform: none;
  }
}
</style>
