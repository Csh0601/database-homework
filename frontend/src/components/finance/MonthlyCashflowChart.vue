<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import EChartCanvas from '../ui/EChartCanvas.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import EmptyState from '../ui/EmptyState.vue'
import { formatMoney } from '../../utils/format'
import { SZU_PALETTE } from '../../utils/themePalette'
import { prefersReducedMotion, useCountUp, useValuePulse } from '../../composables/useMotion'

const props = defineProps({
  cashflow: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})

const rangeMode = ref('all')
const panelRef = ref(null)
const panelWidth = ref(
  typeof window !== 'undefined' ? Math.max(320, Math.min(1316, window.innerWidth - 64)) : 960,
)
const isNarrow = ref(
  typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(max-width: 640px)').matches
    : false,
)

let narrowMql = null
let panelRo = null

function syncPanelWidth() {
  const el = panelRef.value
  if (el && el.clientWidth > 0) {
    panelWidth.value = el.clientWidth
  } else if (typeof window !== 'undefined') {
    panelWidth.value = Math.max(320, Math.min(1316, window.innerWidth - 64))
  }
}

function handleViewportChange(e) {
  isNarrow.value = Boolean(e.matches)
  syncPanelWidth()
}

onMounted(() => {
  syncPanelWidth()
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    narrowMql = window.matchMedia('(max-width: 640px)')
    isNarrow.value = narrowMql.matches
    if (typeof narrowMql.addEventListener === 'function') {
      narrowMql.addEventListener('change', handleViewportChange)
    } else if (typeof narrowMql.addListener === 'function') {
      narrowMql.addListener(handleViewportChange)
    }
  }
  if (typeof ResizeObserver !== 'undefined' && panelRef.value) {
    panelRo = new ResizeObserver(() => {
      syncPanelWidth()
    })
    panelRo.observe(panelRef.value)
  }
})

onBeforeUnmount(() => {
  if (panelRo) {
    panelRo.disconnect()
    panelRo = null
  }
  if (narrowMql) {
    if (typeof narrowMql.removeEventListener === 'function') {
      narrowMql.removeEventListener('change', handleViewportChange)
    } else if (typeof narrowMql.removeListener === 'function') {
      narrowMql.removeListener(handleViewportChange)
    }
    narrowMql = null
  }
})

function toSafeAmount(v) {
  const num = Number(v)
  return Number.isFinite(num) ? Math.round(num * 100) / 100 : 0
}

function formatAxisTick(v, compactUnit = false) {
  const num = Number(v || 0)
  if (!Number.isFinite(num)) return '¥0'
  const abs = Math.abs(num)
  const sign = num < 0 ? '-' : ''
  const unitThreshold = compactUnit ? 10000 : 100000
  if (abs >= unitThreshold) {
    return `${sign}¥${Number((abs / 10000).toFixed(2))}万`
  }
  const isInt = Math.abs(abs - Math.round(abs)) < 1e-6
  const formatted = isInt
    ? Math.round(abs).toLocaleString('en-US')
    : abs.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 })
  return `${sign}¥${formatted}`
}

function formatMonthLabel(raw, dense) {
  const s = String(raw || '').trim()
  const match = s.match(/^(\d{4})-(\d{2})$/)
  if (!match) return s
  if (!dense) return s
  return `${match[1].slice(2)}/${match[2]}`
}

const esc = (v) =>
  String(v ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

const allRows = computed(() => {
  const list = Array.isArray(props.cashflow) ? props.cashflow : []
  return list
    .map((item) => {
      const month = String(item?.month || '').trim()
      if (!month) return null
      const income = Math.max(0, toSafeAmount(item?.income))
      const expense = Math.max(0, toSafeAmount(item?.expense))
      const net =
        item?.net != null && Number.isFinite(Number(item.net))
          ? toSafeAmount(item.net)
          : toSafeAmount(income - expense)
      const ending_balance = toSafeAmount(item?.ending_balance)
      return { month, income, expense, net, ending_balance }
    })
    .filter(Boolean)
})

const hasLongSpan = computed(() => allRows.value.length > 12)

const visibleRows = computed(() => {
  const rows = allRows.value
  if (rangeMode.value === 'recent12' && rows.length > 12) {
    return rows.slice(-12)
  }
  return rows
})

const periodLabel = computed(() => {
  const rows = visibleRows.value
  if (!rows.length) return ''
  if (rows.length === 1) return rows[0].month
  return `${rows[0].month} 至 ${rows[rows.length - 1].month} · ${rows.length} 个月`
})

const summaryTotals = computed(() => {
  const rows = visibleRows.value
  const totalIncome = toSafeAmount(rows.reduce((sum, r) => sum + r.income, 0))
  const totalExpense = toSafeAmount(rows.reduce((sum, r) => sum + r.expense, 0))
  const latestBalance = rows.length > 0 ? rows[rows.length - 1].ending_balance : 0
  return { totalIncome, totalExpense, latestBalance }
})

const displayIncome = useCountUp(() => summaryTotals.value.totalIncome, { duration: 480, decimals: 2 })
const displayExpense = useCountUp(() => summaryTotals.value.totalExpense, { duration: 480, decimals: 2 })
const displayBalance = useCountUp(() => summaryTotals.value.latestBalance, { duration: 520, decimals: 2 })
const isRangePulsing = useValuePulse(() => rangeMode.value, 320)

const chartHeight = computed(() => (isNarrow.value ? '242px' : '276px'))

const chartOption = computed(() => {
  const rows = visibleRows.value
  if (!rows.length) return {}

  const narrow = isNarrow.value || panelWidth.value <= 580
  const dense = rows.length > 12
  const months = rows.map((r) => r.month)
  const usablePlotW = Math.max(220, panelWidth.value - (narrow ? 72 : 104))
  const bandW = usablePlotW / Math.max(1, rows.length)
  const useShortMonth = dense || narrow || bandW < 58
  const minLabelPitch = narrow ? 44 : useShortMonth ? 40 : 58
  const labelStep = Math.max(1, Math.ceil(minLabelPitch / bandW))
  const lastIdx = rows.length - 1
  const labelRotate = narrow ? 34 : dense ? (bandW < 46 ? 30 : 24) : bandW < 58 ? 24 : 0
  const barWidthMax = narrow
    ? rows.length > 18
      ? 5
      : dense
        ? 7
        : 11
    : rows.length >= 22
      ? 8
      : dense
        ? 11
        : 20

  const reduceMotion = prefersReducedMotion()

  return {
    backgroundColor: 'transparent',
    animation: !reduceMotion,
    animationDuration: reduceMotion ? 0 : 640,
    animationDurationUpdate: reduceMotion ? 0 : 420,
    animationEasing: 'cubicOut',
    animationEasingUpdate: 'cubicOut',
    animationDelay: reduceMotion ? 0 : (idx) => Math.min(idx * 12, 220),
    grid: {
      left: narrow ? 8 : 12,
      right: narrow ? 12 : 20,
      top: 22,
      bottom: labelRotate > 0 || narrow ? 16 : 10,
      containLabel: true,
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: {
        type: 'shadow',
        shadowStyle: { color: 'rgba(24, 47, 83, 0.055)' },
      },
      backgroundColor: 'rgba(255, 255, 255, 0.92)',
      borderColor: 'rgba(24, 47, 83, 0.16)',
      borderWidth: 1,
      padding: [11, 14],
      textStyle: {
        color: SZU_PALETTE.inkPrimary,
        fontSize: 12.5,
        fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', sans-serif",
      },
      extraCssText:
        'border-radius: 0; border-top: 2px solid #182F53; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), 0 6px 20px -4px rgba(18, 33, 56, 0.12), 0 2px 6px -1px rgba(20, 28, 38, 0.06);',
      formatter(params) {
        const idx = params?.[0]?.dataIndex ?? 0
        const row = rows[idx]
        if (!row) return ''
        const netSign = row.net > 0 ? '+' : ''
        const netColor = row.net >= 0 ? SZU_PALETTE.aiCyan : SZU_PALETTE.szuRed
        const rowStyle =
          'display:flex;align-items:center;justify-content:space-between;gap:20px;white-space:nowrap'
        const labelStyle =
          `display:inline-flex;align-items:center;gap:6px;font-size:12px;color:${SZU_PALETTE.inkSecondary}`
        const valBase =
          "font-family:'JetBrains Mono',Consolas,monospace;font-variant-numeric:tabular-nums;text-align:right;font-weight:600;min-width:86px"
        const dot = (bg) =>
          `<span style="display:inline-block;width:6px;height:6px;background:${bg};flex-shrink:0"></span>`
        return (
          `<div style="display:flex;align-items:baseline;justify-content:space-between;gap:14px;padding-bottom:6px;margin-bottom:6px;border-bottom:1px solid rgba(20,28,38,0.09);white-space:nowrap">` +
          `<span style="font-family:'JetBrains Mono',Consolas,monospace;font-weight:700;font-size:12.5px;color:${SZU_PALETTE.inkPrimary};letter-spacing:0.02em">${esc(row.month)}</span>` +
          `<span style="font-size:11px;color:${SZU_PALETTE.inkMuted}">月度流水</span>` +
          `</div>` +
          `<div style="display:flex;flex-direction:column;gap:4px;line-height:1.5">` +
          `<div style="${rowStyle}"><span style="${labelStyle}">${dot(SZU_PALETTE.aiCyan)}月度入账</span><span style="${valBase};color:${SZU_PALETTE.aiCyan}">${formatMoney(row.income)}</span></div>` +
          `<div style="${rowStyle}"><span style="${labelStyle}">${dot(SZU_PALETTE.szuRed)}月度核销</span><span style="${valBase};color:${SZU_PALETTE.szuRed}">${formatMoney(row.expense)}</span></div>` +
          `<div style="${rowStyle}"><span style="${labelStyle}">${dot(netColor)}当月净额</span><span style="${valBase};color:${netColor}">${netSign}${formatMoney(row.net)}</span></div>` +
          `<div style="${rowStyle};margin-top:3px;padding-top:5px;border-top:1px dashed rgba(24,47,83,0.14)"><span style="${labelStyle};font-weight:600;color:${SZU_PALETTE.inkPrimary}">${dot(SZU_PALETTE.aiBlue)}月末结余</span><span style="${valBase};color:${SZU_PALETTE.aiBlue};font-weight:700">${formatMoney(row.ending_balance)}</span></div>` +
          `</div>`
        )
      },
    },
    xAxis: {
      type: 'category',
      data: months,
      axisLine: { show: true, lineStyle: { color: SZU_PALETTE.inkPrimary, width: 1 } },
      axisTick: { show: true, alignWithLabel: true, length: 4, lineStyle: { color: 'rgba(24, 47, 83, 0.28)' } },
      axisLabel: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: narrow ? 10 : dense ? 10.5 : 11.5,
        fontFamily: "'JetBrains Mono', monospace",
        margin: narrow ? 8 : 10,
        interval:
          labelStep <= 1
            ? 0
            : (index) => index === lastIdx || (lastIdx - index >= labelStep && index % labelStep === 0),
        rotate: labelRotate,
        hideOverlap: true,
        formatter: (val) => formatMonthLabel(val, useShortMonth),
      },
    },
    yAxis: {
      type: 'value',
      splitNumber: 4,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: 'rgba(24, 47, 83, 0.09)', type: 'dashed' } },
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: narrow ? 10.5 : 11.5,
        fontFamily: "'JetBrains Mono', monospace",
        margin: narrow ? 8 : 10,
        hideOverlap: true,
        formatter: (val) => formatAxisTick(val, narrow),
      },
    },
    series: [
      {
        name: '月度入账',
        type: 'bar',
        barMaxWidth: barWidthMax,
        barGap: '16%',
        barCategoryGap: rows.length >= 22 ? '28%' : '22%',
        data: rows.map((r) => r.income),
        itemStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#348974' },
              { offset: 0.52, color: SZU_PALETTE.aiCyan },
              { offset: 1, color: 'rgba(31, 106, 88, 0.78)' },
            ],
          },
          borderRadius: 0,
        },
        emphasis: {
          focus: 'none',
          itemStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: SZU_PALETTE.aiCyanBright },
                { offset: 1, color: SZU_PALETTE.aiCyan },
              ],
            },
          },
        },
      },
      {
        name: '月度核销',
        type: 'bar',
        barMaxWidth: barWidthMax,
        data: rows.map((r) => r.expense),
        itemStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#A32D55' },
              { offset: 0.55, color: SZU_PALETTE.szuRed },
              { offset: 1, color: 'rgba(97, 8, 41, 0.82)' },
            ],
          },
          borderRadius: 0,
        },
        emphasis: {
          focus: 'none',
          itemStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: SZU_PALETTE.szuRedBright },
                { offset: 1, color: SZU_PALETTE.szuRed },
              ],
            },
          },
        },
      },
      {
        name: '月末结余',
        type: 'line',
        smooth: false,
        symbol: 'rect',
        symbolSize: dense ? 5 : 6,
        showSymbol: !narrow && rows.length <= 18,
        data: rows.map((r) => r.ending_balance),
        lineStyle: {
          color: SZU_PALETTE.aiBlue,
          width: 2.25,
          shadowColor: 'rgba(24, 47, 83, 0.24)',
          shadowBlur: 8,
          shadowOffsetY: 3,
        },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(24, 47, 83, 0.16)' },
              { offset: 0.55, color: 'rgba(91, 130, 184, 0.055)' },
              { offset: 1, color: 'rgba(24, 47, 83, 0)' },
            ],
          },
        },
        itemStyle: {
          color: SZU_PALETTE.aiBlue,
          borderColor: SZU_PALETTE.elevatedBg,
          borderWidth: 1.5,
          shadowColor: 'rgba(24, 47, 83, 0.22)',
          shadowBlur: 4,
        },
        emphasis: {
          scale: 1.25,
          itemStyle: {
            color: SZU_PALETTE.aiBlue,
            borderColor: SZU_PALETTE.elevatedBg,
            borderWidth: 2,
            shadowColor: 'rgba(24, 47, 83, 0.34)',
            shadowBlur: 8,
          },
        },
      },
    ],
  }
})
</script>

<template>
  <section ref="panelRef" class="chart-panel chart-panel--navy cashflow-panel" aria-label="月度收支趋势与结余走势">
    <header class="chart-panel-head cashflow-head">
      <div class="cashflow-title-group">
        <h2 class="cashflow-title">月度收支趋势与结余走势</h2>
        <span v-if="!loading && periodLabel" class="cashflow-period-tag mono-meta tabular-nums">
          {{ periodLabel }}
        </span>
      </div>

      <div class="cashflow-right-bar">
        <div v-if="!loading && hasLongSpan" class="view-switch" role="tablist" aria-label="时间跨度切换">
          <button
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': rangeMode === 'all' }"
            :aria-selected="rangeMode === 'all'"
            @click="rangeMode = 'all'"
          >
            全期 {{ allRows.length }} 月
          </button>
          <button
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': rangeMode === 'recent12' }"
            :aria-selected="rangeMode === 'recent12'"
            @click="rangeMode = 'recent12'"
          >
            近 12 月
          </button>
        </div>

        <div class="cashflow-chips" role="list" aria-label="收支趋势汇总">
          <div class="cashflow-chip is-income" :class="{ 'is-pulsing': isRangePulsing }" role="listitem">
            <span class="chip-label">区间入账</span>
            <strong class="chip-value tabular-nums">{{ loading ? '—' : formatMoney(displayIncome) }}</strong>
          </div>
          <div class="cashflow-chip is-expense" :class="{ 'is-pulsing': isRangePulsing }" role="listitem">
            <span class="chip-label">区间核销</span>
            <strong class="chip-value tabular-nums">{{ loading ? '—' : formatMoney(displayExpense) }}</strong>
          </div>
          <div class="cashflow-chip is-balance" :class="{ 'is-pulsing': isRangePulsing }" role="listitem">
            <span class="chip-label">最新月结余</span>
            <strong class="chip-value tabular-nums">{{ loading ? '—' : formatMoney(displayBalance) }}</strong>
          </div>
        </div>
      </div>
    </header>

    <div v-if="loading" class="cashflow-skeleton">
      <SkeletonLoader variant="card-grid" :count="1" label="正在加载月度收支趋势图" />
    </div>

    <template v-else>
      <div v-if="visibleRows.length > 0" class="cashflow-legend mono-meta" aria-label="图表图例">
        <span class="cf-legend-item">
          <i class="cf-swatch cf-swatch--income" aria-hidden="true" />
          <span>月度入账</span>
        </span>
        <span class="cf-legend-item">
          <i class="cf-swatch cf-swatch--expense" aria-hidden="true" />
          <span>月度核销</span>
        </span>
        <span class="cf-legend-item">
          <i class="cf-line-swatch" aria-hidden="true" />
          <span>月末结余</span>
        </span>
      </div>

      <EmptyState
        v-if="visibleRows.length === 0"
        variant="ledger"
        title="暂无月度收支流水"
        description="当专户产生班费收缴或报销核销流水后，将按月展示收支趋势与结余走势。"
        compact
      />

      <EChartCanvas
        v-else
        :option="chartOption"
        theme="light"
        :height="chartHeight"
        aria-label="月度收支趋势与结余走势柱线组合图"
      />
    </template>
  </section>
</template>

<style scoped>
.cashflow-panel {
  border: 1px solid var(--hairline-strong);
  border-top: 2px solid var(--tech-blue);
  padding: 18px 22px 16px;
  gap: 12px;
}
.cashflow-head {
  align-items: center;
  padding-bottom: 12px;
}
.cashflow-title-group {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.cashflow-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink-primary);
}
.cashflow-period-tag {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.cashflow-right-bar {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}
.cashflow-chips {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}
.cashflow-chip {
  display: inline-flex;
  align-items: baseline;
  gap: 7px;
  padding: 5px 10px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  white-space: nowrap;
  flex-shrink: 0;
  box-shadow: var(--shadow-inset-top);
  transition:
    transform 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}
.cashflow-chip:hover {
  transform: translate3d(0, -1px, 0);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}
.cashflow-chip.is-pulsing {
  transform: translate3d(0, -1px, 0);
}
.cashflow-chip.is-income {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
}
.cashflow-chip.is-income:hover,
.cashflow-chip.is-income.is-pulsing {
  border-color: rgba(31, 106, 88, 0.42);
}
.cashflow-chip.is-expense {
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
}
.cashflow-chip.is-expense:hover,
.cashflow-chip.is-expense.is-pulsing {
  border-color: rgba(122, 12, 53, 0.42);
}
.cashflow-chip.is-balance {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
}
.cashflow-chip.is-balance:hover,
.cashflow-chip.is-balance.is-pulsing {
  border-color: rgba(24, 47, 83, 0.42);
}
.chip-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}
.chip-value {
  font-family: var(--font-mono);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
}
.cashflow-chip.is-income .chip-value {
  color: var(--jade);
}
.cashflow-chip.is-expense .chip-value {
  color: var(--accent);
}
.cashflow-chip.is-balance .chip-value {
  color: var(--tech-blue);
}
.cashflow-skeleton {
  padding-top: 4px;
}
.cashflow-legend {
  display: flex;
  align-items: center;
  gap: 8px 18px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-secondary);
}
.cf-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}
.cf-swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
}
.cf-swatch--income {
  background: linear-gradient(180deg, #348974 0%, var(--jade) 100%);
}
.cf-swatch--expense {
  background: linear-gradient(180deg, #A32D55 0%, var(--accent) 100%);
}
.cf-line-swatch {
  display: inline-block;
  width: 14px;
  height: 2px;
  background-color: var(--tech-blue);
  box-shadow: 0 2px 4px rgba(24, 47, 83, 0.28);
}
@media (max-width: 640px) {
  .cashflow-panel {
    padding: 14px 14px 12px;
  }
  .cashflow-right-bar,
  .cashflow-chips {
    width: 100%;
  }
  .cashflow-chip {
    flex: 1 1 auto;
    justify-content: space-between;
  }
}
@media (prefers-reduced-motion: reduce) {
  .cashflow-chip {
    transition: none;
  }
  .cashflow-chip:hover,
  .cashflow-chip.is-pulsing {
    transform: none;
  }
}
</style>
