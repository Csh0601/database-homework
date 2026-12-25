<script setup>
import { computed } from 'vue'
import { prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { cleanBookTitle, truncateText, formatPercent, clampNumber } from '../../utils/format'
import { SZU_PALETTE } from '../../utils/themePalette'
import EChartCanvas from '../ui/EChartCanvas.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'

const props = defineProps({
  notices: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  activeFilter: { type: String, default: 'ALL' },
  canTrackUnread: { type: Boolean, default: false },
  receiptOverview: { type: Object, required: true },
  levelLabelMap: { type: Object, required: true },
})

const emit = defineEmits(['open-unread', 'toggle-level'])

const animNoticeCount = useCountUp(() => props.notices.length, { duration: 420 })
const animTotalPersonTimes = useCountUp(() => Number(props.receiptOverview?.totalPersonTimes ?? 0), { duration: 480 })
const animConfirmedCount = useCountUp(() => Number(props.receiptOverview?.confirmedCount ?? 0), { duration: 480 })
const animPendingCount = useCountUp(() => Number(props.receiptOverview?.pendingCount ?? 0), { duration: 480 })
const animUrgentCount = useCountUp(() => Number(props.receiptOverview?.urgentCount ?? 0), { duration: 440 })
const animImportantCount = useCountUp(() => Number(props.receiptOverview?.importantCount ?? 0), { duration: 440 })
const animNormalCount = useCountUp(() => Number(props.receiptOverview?.normalCount ?? 0), { duration: 440 })

const escHtml = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

const PAPER_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: SZU_PALETTE.tooltipBg,
  borderColor: SZU_PALETTE.tooltipBorder,
  borderWidth: 1,
  padding: [10, 14],
  extraCssText:
    'backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); border-radius: 0; box-shadow: 0 8px 24px -6px rgba(18, 33, 56, 0.14);',
  textStyle: {
    color: SZU_PALETTE.inkPrimary,
    fontSize: 12,
    fontFamily: 'JetBrains Mono, Consolas, monospace',
  },
})

function resolveRateGradient(pct) {
  const val = Number(pct || 0)
  if (val >= 100) {
    return {
      type: 'linear',
      x: 0,
      y: 0,
      x2: 1,
      y2: 0,
      colorStops: [
        { offset: 0, color: '#175244' },
        { offset: 0.58, color: SZU_PALETTE.aiCyan },
        { offset: 1, color: '#2E8570' },
      ],
    }
  }
  if (val >= 80) {
    return {
      type: 'linear',
      x: 0,
      y: 0,
      x2: 1,
      y2: 0,
      colorStops: [
        { offset: 0, color: '#12243F' },
        { offset: 0.58, color: SZU_PALETTE.aiBlue },
        { offset: 1, color: '#335A8E' },
      ],
    }
  }
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 1,
    y2: 0,
    colorStops: [
      { offset: 0, color: '#5C0827' },
      { offset: 0.6, color: SZU_PALETTE.szuRed },
      { offset: 1, color: '#A33258' },
    ],
  }
}

const rankedNotices = computed(() =>
  [...props.notices]
    .slice(0, 6)
    .sort((a, b) => b.readRatePct - a.readRatePct || b.readCount - a.readCount)
    .map((n) => ({
      ...n,
      shortTitle: truncateText(cleanBookTitle(n.title), 11),
    })),
)

const readRateBarOption = computed(() => {
  const list = rankedNotices.value
  if (!list.length) return {}
  const reduced = prefersReducedMotion()
  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 620,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 360,
    animationEasingUpdate: 'cubicOut',
    grid: { top: 8, left: 8, right: 58, bottom: 6, containLabel: true },
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.055)' } },
      formatter(params) {
        const idx = params?.[0]?.dataIndex ?? 0
        const item = list[idx]
        if (!item) return ''
        const lvl = props.levelLabelMap[item.notice_level] || '常规通知'
        const statusColor = item.readRatePct >= 100
          ? SZU_PALETTE.aiCyan
          : item.readRatePct >= 80
            ? SZU_PALETTE.aiBlue
            : SZU_PALETTE.szuRed
        const lines = [
          `<div style="font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei UI',sans-serif;font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:4px;max-width:260px;white-space:normal;line-height:1.4">《${escHtml(cleanBookTitle(item.title))}》</div>`,
          `<div style="color:${SZU_PALETTE.inkMuted};font-size:12px;margin-bottom:5px">${escHtml(lvl)} · ${escHtml(item.category_tag)}</div>`,
          `<div style="color:${SZU_PALETTE.inkSecondary}">全班签收 <strong style="color:${statusColor};margin-left:6px">${item.readCount} / ${item.totalTarget} 人</strong>（${formatPercent(item.readRatePct)}）</div>`,
        ]
        if (props.canTrackUnread) {
          lines.push(`<div style="font-size:11.5px;color:${SZU_PALETTE.aiBlue};margin-top:5px">点击柱条查看未读名单与催办 ↗</div>`)
        }
        return lines.join('')
      },
    },
    xAxis: {
      type: 'value',
      min: 0,
      max: 100,
      interval: 25,
      splitLine: { lineStyle: { color: SZU_PALETTE.gridLine, type: 'dashed' } },
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: 11.5,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
        formatter: '{value}%',
      },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: list.map((n, idx) => `${idx}::${n.shortTitle}`),
      axisLine: { lineStyle: { color: SZU_PALETTE.inkPrimary, width: 1 } },
      axisTick: { show: false },
      axisLabel: {
        interval: 0,
        color: SZU_PALETTE.inkPrimary,
        fontSize: 12,
        fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, -apple-system, sans-serif",
        formatter: (val) => String(val).replace(/^\d+::/, ''),
      },
    },
    series: [
      {
        name: '全班已读率',
        type: 'bar',
        barMaxWidth: 14,
        cursor: props.canTrackUnread ? 'pointer' : 'default',
        animationDelay: (idx) => (reduced ? 0 : idx * 65),
        showBackground: true,
        backgroundStyle: { color: 'rgba(24, 47, 83, 0.055)', borderRadius: [0, 5, 5, 0] },
        emphasis: {
          focus: 'series',
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(24, 47, 83, 0.18)',
            shadowOffsetX: 2,
          },
        },
        label: {
          show: true,
          position: 'right',
          distance: 6,
          color: SZU_PALETTE.inkSecondary,
          fontSize: 11.5,
          fontFamily: 'JetBrains Mono, Consolas, monospace',
          formatter: ({ value }) => formatPercent(value),
        },
        data: list.map((n) => ({
          value: Number(clampNumber(n.readRatePct, 0, 100, 0).toFixed(1)),
          itemStyle: {
            color: resolveRateGradient(n.readRatePct),
            borderRadius: [0, 5, 5, 0],
          },
        })),
      },
    ],
  }
})

const confirmPieOption = computed(() => {
  const ov = props.receiptOverview
  if (!props.notices.length) return {}
  const reduced = prefersReducedMotion()
  const hasPersonTimes = ov.totalPersonTimes > 0
  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 640,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 360,
    animationEasingUpdate: 'cubicOut',
    title: {
      text: formatPercent(ov.confirmRatePct),
      subtext: '整体签收率',
      left: 'center',
      top: '33%',
      itemGap: 3,
      textStyle: {
        color: SZU_PALETTE.inkPrimary,
        fontSize: 18,
        fontWeight: 600,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
      },
      subtextStyle: {
        color: SZU_PALETTE.inkMuted,
        fontSize: 12,
        fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, -apple-system, sans-serif",
      },
    },
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'item',
      formatter(p) {
        const val = Number(p?.value ?? 0)
        const pct = formatPercent(p?.percent)
        const tone = p?.name === '已确认人次' ? SZU_PALETTE.aiCyan : SZU_PALETTE.szuRed
        return `<div style="font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei UI',sans-serif;font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:4px">${escHtml(p?.name || '')}</div><div style="color:${SZU_PALETTE.inkSecondary}">累计 <strong style="color:${tone};margin-left:4px">${val} 人次</strong>（${pct}）</div>`
      },
    },
    legend: {
      bottom: 0,
      left: 'center',
      icon: 'rect',
      itemWidth: 9,
      itemHeight: 9,
      itemGap: 10,
      textStyle: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: 12,
        fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, -apple-system, sans-serif",
      },
    },
    series: [
      {
        name: '整体签收占比',
        type: 'pie',
        radius: ['50%', '74%'],
        center: ['50%', '45%'],
        padAngle: hasPersonTimes ? 2 : 0,
        animationType: 'expansion',
        avoidLabelOverlap: true,
        itemStyle: {
          borderColor: SZU_PALETTE.elevatedBg,
          borderWidth: 2,
          borderRadius: 3,
        },
        label: { show: false },
        labelLine: { show: false },
        emphasis: {
          scale: hasPersonTimes,
          scaleSize: 6,
          itemStyle: {
            shadowBlur: 14,
            shadowColor: 'rgba(18, 33, 56, 0.16)',
          },
        },
        data: hasPersonTimes
          ? [
              {
                name: '已确认人次',
                value: ov.confirmedCount,
                itemStyle: {
                  color: {
                    type: 'linear',
                    x: 0,
                    y: 0,
                    x2: 1,
                    y2: 1,
                    colorStops: [
                      { offset: 0, color: '#175244' },
                      { offset: 0.6, color: SZU_PALETTE.aiCyan },
                      { offset: 1, color: '#2E8570' },
                    ],
                  },
                },
              },
              {
                name: '待确认人次',
                value: ov.pendingCount,
                itemStyle: {
                  color: {
                    type: 'linear',
                    x: 0,
                    y: 0,
                    x2: 1,
                    y2: 1,
                    colorStops: [
                      { offset: 0, color: '#5C0827' },
                      { offset: 0.6, color: SZU_PALETTE.szuRed },
                      { offset: 1, color: '#A33258' },
                    ],
                  },
                },
              },
            ]
          : [{ name: '暂无待签人次', value: 1, itemStyle: { color: SZU_PALETTE.surfaceBg } }],
      },
    ],
  }
})

const levelSummaryCards = computed(() => [
  { key: 'URGENT', label: '紧急', count: animUrgentCount.value, toneClass: 'is-urgent' },
  { key: 'IMPORTANT', label: '重要', count: animImportantCount.value, toneClass: 'is-important' },
  { key: 'NORMAL', label: '常规', count: animNormalCount.value, toneClass: 'is-normal' },
])

function handleRankBarClick(params) {
  if (!props.canTrackUnread) return
  const target = rankedNotices.value[params?.dataIndex ?? -1]
  if (target) emit('open-unread', target)
}
</script>

<template>
  <section class="hairline-grid notice-viz-grid" aria-label="通知阅读与确认率统计">
    <article class="hairline-cell hairline-cell--elevated chart-panel chart-panel--navy">
      <div class="chart-panel-head">
        <div class="viz-title-wrap">
          <h2 class="chart-panel-title">近期通知全班已读率排行 (%)</h2>
          <span class="chart-panel-sub mono-meta tabular-nums">近期 {{ rankedNotices.length }} 条 · 点击柱条查看催办</span>
        </div>
        <div class="viz-legend mono-meta" aria-hidden="true">
          <span class="legend-chip"><i class="swatch is-cyan" />100% 满签</span>
          <span class="legend-chip"><i class="swatch is-blue" />80%–99%</span>
          <span class="legend-chip"><i class="swatch is-red" />&lt;80%</span>
        </div>
      </div>

      <SkeletonLoader v-if="loading && !notices.length" variant="list" :count="3" label="正在加载通知已读率排行" />
      <EmptyState v-else-if="!notices.length" variant="grid" title="暂无通知已读统计" compact />
      <EChartCanvas
        v-else
        :option="readRateBarOption"
        height="205px"
        theme="light"
        aria-label="近期通知全班已读率排行横向条形图"
        @chart-click="handleRankBarClick"
      />
    </article>

    <article class="hairline-cell hairline-cell--elevated chart-panel chart-panel--wine">
      <div class="chart-panel-head">
        <div class="viz-title-wrap">
          <h2 class="chart-panel-title">通知重要级别与整体签收占比</h2>
        </div>
        <span class="chart-panel-sub mono-meta tabular-nums">共 {{ animNoticeCount }} 条 · 累计 {{ animTotalPersonTimes }} 人次</span>
      </div>

      <SkeletonLoader v-if="loading && !notices.length" variant="list" :count="3" label="正在加载签收占比统计" />
      <EmptyState v-else-if="!notices.length" variant="grid" title="暂无签收占比数据" compact />
      <div v-else class="pie-split-layout">
        <div class="pie-canvas-box">
          <EChartCanvas
            :option="confirmPieOption"
            height="205px"
            theme="light"
            aria-label="全班通知整体签收占比环形图"
          />
        </div>

        <div class="pie-summary-rail" aria-label="签收人次与重要级别统计">
          <div class="person-kpi-grid">
            <div class="person-kpi-cell is-jade-cell">
              <span class="kpi-label">已确认人次</span>
              <strong class="kpi-val is-jade kpi-num mono-meta tabular-nums">{{ animConfirmedCount }}</strong>
            </div>
            <div class="person-kpi-cell is-accent-cell">
              <span class="kpi-label">待确认人次</span>
              <strong class="kpi-val is-accent kpi-num mono-meta tabular-nums">{{ animPendingCount }}</strong>
            </div>
          </div>

          <div class="level-card-stack">
            <button
              v-for="lv in levelSummaryCards"
              :key="lv.key"
              type="button"
              class="level-mini-card"
              :class="[lv.toneClass, { 'is-active': activeFilter === lv.key }]"
              :title="`点击按「${lv.label}」筛选通知列表`"
              @click="emit('toggle-level', lv.key)"
            >
              <span class="level-mini-label">
                <i class="level-dot" aria-hidden="true" />
                <span>{{ lv.label }}通知</span>
              </span>
              <strong class="level-mini-count mono-meta tabular-nums">{{ lv.count }} 条</strong>
            </button>
          </div>
        </div>
      </div>
    </article>
  </section>
</template>

<style scoped>
.notice-viz-grid {
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
}

.viz-title-wrap {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.viz-legend {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.legend-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}

.swatch {
  display: inline-block;
  width: 8px;
  height: 8px;
  flex-shrink: 0;
}

.swatch.is-cyan {
  background-color: var(--jade);
}

.swatch.is-blue {
  background-color: var(--tech-blue);
}

.swatch.is-red {
  background-color: var(--accent);
}

.pie-split-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: 14px;
  align-items: stretch;
  min-width: 0;
}

.pie-canvas-box,
.pie-summary-rail {
  min-width: 0;
}

.pie-summary-rail {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
}

.person-kpi-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  background-color: var(--hairline);
  border: 1px solid var(--hairline);
}

.person-kpi-cell {
  background-color: var(--bg-canvas);
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.person-kpi-cell.is-jade-cell:hover {
  background-color: var(--jade-soft);
}

.person-kpi-cell.is-accent-cell:hover {
  background-color: var(--accent-soft);
}

.person-kpi-cell .kpi-label {
  white-space: nowrap;
}

.kpi-num {
  font-size: 16px;
}

.level-card-stack {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.level-mini-card {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 11px;
  border: 1px solid var(--hairline);
  border-top-width: 2px;
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
  font-size: 12.5px;
  cursor: pointer;
  text-align: left;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    transform 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.level-mini-card:hover {
  background-color: var(--surface-card);
  border-color: var(--border-hover-paper);
  transform: translateY(-1px);
  box-shadow: var(--shadow-xs);
}

.level-mini-card.is-urgent {
  border-top-color: var(--accent);
}

.level-mini-card.is-important {
  border-top-color: var(--brass);
}

.level-mini-card.is-normal {
  border-top-color: var(--tech-blue);
}

.level-mini-card.is-active {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-xs);
}

.level-mini-card.is-active:hover {
  background-color: var(--tech-blue-hover);
  border-color: var(--tech-blue-hover);
}

.level-mini-label {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-weight: 500;
  white-space: nowrap;
}

.level-dot {
  width: 6px;
  height: 6px;
  flex-shrink: 0;
}

.is-urgent .level-dot {
  background-color: var(--accent);
}

.is-important .level-dot {
  background-color: var(--brass);
}

.is-normal .level-dot {
  background-color: var(--tech-blue);
}

.is-active .level-dot {
  background-color: var(--brass-bright);
}

.level-mini-count {
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

@media (max-width: 1180px) {
  .pie-split-layout {
    gap: 10px;
  }

  .person-kpi-cell {
    padding: 7px 8px;
  }
}

@media (max-width: 980px) {
  .notice-viz-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 680px) {
  .pie-split-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .person-kpi-cell,
  .level-mini-card {
    transition-duration: 0.01ms !important;
  }

  .level-mini-card:hover {
    transform: none;
  }
}
</style>
