<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import EChartCanvas from '../ui/EChartCanvas.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import { clampNumber, formatMoney, formatMoneyCompact, formatPercent, truncateText } from '../../utils/format'
import { SZU_PALETTE } from '../../utils/themePalette'
import { prefersReducedMotion } from '../../composables/useMotion'

const props = defineProps({
  budgets: { type: Array, default: () => [] },
  isTeacher: { type: Boolean, default: false },
  busyKey: { type: String, default: '' },
  summary: { type: Object, default: null },
  account: { type: Object, default: null },
  identityCheck: { type: Object, default: null },
  claims: { type: Array, default: () => [] },
})

const emit = defineEmits(['approve-budget', 'reject-budget'])

const chartMode = ref('compare')
const statusFilter = ref('ALL')
const isNarrow = ref(
  typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(max-width: 560px)').matches
    : false,
)

let narrowMql = null
function handleViewportChange(e) {
  isNarrow.value = Boolean(e.matches)
}

onMounted(() => {
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    narrowMql = window.matchMedia('(max-width: 560px)')
    isNarrow.value = narrowMql.matches
    if (typeof narrowMql.addEventListener === 'function') {
      narrowMql.addEventListener('change', handleViewportChange)
    } else if (typeof narrowMql.addListener === 'function') {
      narrowMql.addListener(handleViewportChange)
    }
  }
})

onBeforeUnmount(() => {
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
  if (!Number.isFinite(num) || num <= 0) return 0
  return Math.round(num * 100) / 100
}

function formatAxisTick(v) {
  const num = Number(v || 0)
  if (!Number.isFinite(num)) return '¥0'
  if (num >= 10000) return `¥${+(num / 10000).toFixed(1)}万`
  return `¥${num}`
}

const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

const canApprove = computed(() => Boolean(props.isTeacher))

function getRemainingQuota(b) {
  const planned = Number(b?.planned_amount || 0)
  const used = Number(b?.used_amount || 0)
  const raw = b?.fn_remaining_quota ?? b?.remaining_budget ?? b?.remaining_amount
  if (raw !== undefined && raw !== null && Number.isFinite(Number(raw))) {
    return Number(raw)
  }
  return Number((planned - used).toFixed(2))
}

function getUtilizationPct(b) {
  const planned = Number(b?.planned_amount || 0)
  const used = Number(b?.used_amount || 0)
  const rem = getRemainingQuota(b)
  if (
    b?.execution_rate_pct !== undefined &&
    b?.execution_rate_pct !== null &&
    Number.isFinite(Number(b.execution_rate_pct))
  ) {
    return Math.max(0, Number(b.execution_rate_pct))
  }
  if (planned <= 0) return used > 0 ? 100 : 0
  return Math.max(0, ((planned - rem) / planned) * 100)
}

function formatRatePct(b) {
  const pct = getUtilizationPct(b)
  const rounded = Math.round(pct * 10) / 10
  return Number.isInteger(rounded) ? `${rounded}%` : formatPercent(rounded, 1)
}

function statusMeta(status) {
  const s = String(status || '').toUpperCase()
  if (s === 'APPROVED') return { label: '已批准', tone: 'jade' }
  if (s === 'REJECTED') return { label: '已驳回', tone: 'accent' }
  return { label: '待审批', tone: 'brass' }
}

function isOverBudget(b) {
  const planned = Number(b?.planned_amount || 0)
  const used = Number(b?.used_amount || 0)
  const rem = getRemainingQuota(b)
  return getUtilizationPct(b) >= 100 || (planned > 0 && (used >= planned - 0.001 || rem <= 0.001))
}

function isWarnBudget(b) {
  return !isOverBudget(b) && getUtilizationPct(b) >= 85
}

function barFillClass(b) {
  if (isOverBudget(b)) return 'is-accent'
  return isWarnBudget(b) ? 'is-brass' : 'is-tech'
}

const statusCounts = computed(() => {
  const list = props.budgets
  let approved = 0
  let pending = 0
  let rejected = 0
  for (const b of list) {
    const s = String(b?.approval_status || '').toUpperCase()
    if (s === 'APPROVED') approved += 1
    else if (s === 'REJECTED') rejected += 1
    else pending += 1
  }
  return { all: list.length, approved, pending, rejected }
})

const filteredBudgets = computed(() => {
  if (statusFilter.value === 'ALL') return props.budgets
  return props.budgets.filter((b) => String(b?.approval_status || 'PENDING').toUpperCase() === statusFilter.value)
})

const chartBudgets = computed(() => {
  const list = filteredBudgets.value.length > 0 ? filteredBudgets.value : props.budgets
  if (list.length <= 12) return list
  return [...list]
    .sort((a, b) => Number(b.planned_amount || 0) - Number(a.planned_amount || 0))
    .slice(0, 12)
})

function buildShortBudgetLabel(budget, usedNames, maxChars) {
  const raw = String(budget?.budget_title || budget?.budget_category || '专项预算').trim()
  let clean = raw
    .replace(/(?:专项)?预算$/u, '')
    .replace(/经费$/u, '')
    .trim()

  const strippedPrefix = clean
    .replace(/^\d{4}年?/u, '')
    .replace(/^(?:大[一二三四][春夏秋冬]|十[一二]月|[一二三四五六七八九十]月)/u, '')
    .trim()
  if (Array.from(strippedPrefix).length >= 4) {
    clean = strippedPrefix
  }

  const splitIdx = clean.search(/[、与暨及]/u)
  if (splitIdx >= 4 && splitIdx <= maxChars) {
    clean = clean.slice(0, splitIdx)
  } else {
    clean = truncateText(clean || raw, maxChars)
  }

  let candidate = clean || '专项预算'
  let suffix = 2
  while (usedNames.has(candidate)) {
    candidate = `${clean}#${suffix}`
    suffix += 1
  }
  usedNames.add(candidate)
  return candidate
}

const PAPER_TOOLTIP_EXTRA_CSS =
  'border-radius: 0; backdrop-filter: blur(12px) saturate(1.15); -webkit-backdrop-filter: blur(12px) saturate(1.15); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), 0 6px 20px -4px rgba(18, 33, 56, 0.12), 0 2px 6px -1px rgba(20, 28, 38, 0.06);'

function makeHorizontalBarGradient(fromColor, toColor) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 1,
    y2: 0,
    colorStops: [
      { offset: 0, color: fromColor },
      { offset: 1, color: toColor },
    ],
  }
}

const budgetChartOption = computed(() => {
  const ordered = [...chartBudgets.value].reverse()
  if (!ordered.length) return {}

  const narrow = isNarrow.value
  const reduced = prefersReducedMotion()
  const labels = ordered.map((b) => truncateText(b.budget_title, narrow ? 7 : 11))
  const plannedSeries = ordered.map((b) => ({
    value: toSafeAmount(b.planned_amount),
    itemStyle: {
      color: 'rgba(24, 47, 83, 0.055)',
      borderColor: b.approval_status === 'APPROVED' ? SZU_PALETTE.inkPrimary : SZU_PALETTE.inkMuted,
      borderWidth: 1.2,
      borderType: b.approval_status === 'APPROVED' ? 'solid' : 'dashed',
      borderRadius: 0,
    },
  }))

  const usedSeries = ordered.map((b) => ({
    value: toSafeAmount(b.used_amount),
    itemStyle: {
      color:
        b.approval_status !== 'APPROVED'
          ? makeHorizontalBarGradient(SZU_PALETTE.inkMuted, '#6A7A8F')
          : isOverBudget(b)
            ? makeHorizontalBarGradient(SZU_PALETTE.szuRed, '#9B1C4B')
            : isWarnBudget(b)
              ? makeHorizontalBarGradient(SZU_PALETTE.szuGold, SZU_PALETTE.szuGoldMetal)
              : makeHorizontalBarGradient(SZU_PALETTE.aiBlue, '#284B7E'),
      borderRadius: 0,
    },
  }))

  const rowStyle = 'display:flex;align-items:baseline;justify-content:space-between;gap:18px;white-space:nowrap'

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 480,
    animationEasing: 'cubicOut',
    animationDelay: reduced ? 0 : (idx) => Math.min(idx * 26, 260),
    animationDurationUpdate: reduced ? 0 : 280,
    animationEasingUpdate: 'cubicOut',
    grid: { left: narrow ? 4 : 6, right: narrow ? 44 : 58, top: 8, bottom: 6, containLabel: true },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.045)' } },
      backgroundColor: 'rgba(255, 255, 255, 0.92)',
      borderColor: 'rgba(20, 28, 38, 0.14)',
      borderWidth: 1,
      padding: [11, 15],
      textStyle: { color: SZU_PALETTE.inkPrimary, fontSize: 12.5, fontFamily: "'JetBrains Mono', monospace" },
      extraCssText: PAPER_TOOLTIP_EXTRA_CSS,
      formatter(params) {
        const b = ordered[params?.[0]?.dataIndex ?? 0]
        if (!b) return ''
        const over = isOverBudget(b)
        const warn = isWarnBudget(b)
        const usedColor = over ? SZU_PALETTE.szuRed : warn ? SZU_PALETTE.szuGold : SZU_PALETTE.aiBlue
        return (
          `<div style="font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei',sans-serif;font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:7px;border-bottom:1px solid rgba(20,28,38,0.08)">${esc(b.budget_title)}</div>` +
          `<div style="line-height:1.75;color:${SZU_PALETTE.inkSecondary}">` +
          `<div style="${rowStyle}"><span>核定额度</span><span style="color:${SZU_PALETTE.inkPrimary};font-weight:600">${formatMoney(b.planned_amount)}</span></div>` +
          `<div style="${rowStyle}"><span>已核销</span><span style="color:${usedColor};font-weight:600">${formatMoney(b.used_amount)} (${formatPercent(getUtilizationPct(b))})</span></div>` +
          `<div style="${rowStyle}"><span>可用余额</span><span style="color:${SZU_PALETTE.aiCyan};font-weight:600">${formatMoney(getRemainingQuota(b))}</span></div>` +
          `<div style="${rowStyle}"><span>当前状态</span><span style="color:${SZU_PALETTE.inkPrimary}">${statusMeta(b.approval_status).label}</span></div></div>`
        )
      },
    },
    xAxis: {
      type: 'value',
      splitNumber: 3,
      axisLine: { show: true, lineStyle: { color: SZU_PALETTE.borderStrong, width: 1 } },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: 'rgba(24, 47, 83, 0.1)', type: 'dashed' } },
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: narrow ? 10.5 : 11.5,
        fontFamily: 'JetBrains Mono, monospace',
        margin: narrow ? 8 : 10,
        hideOverlap: true,
        formatter: formatAxisTick,
      },
    },
    yAxis: {
      type: 'category',
      data: labels,
      axisLine: { show: true, lineStyle: { color: SZU_PALETTE.inkPrimary, width: 1 } },
      axisTick: { show: false },
      axisLabel: { color: SZU_PALETTE.inkPrimary, fontSize: narrow ? 11.5 : 12.5, margin: narrow ? 8 : 12 },
    },
    series: [
      {
        name: '核定额度',
        type: 'bar',
        barWidth: 8,
        barGap: '24%',
        data: plannedSeries,
        emphasis: {
          itemStyle: {
            color: 'rgba(24, 47, 83, 0.11)',
            borderWidth: 1.4,
          },
        },
      },
      {
        name: '已用金额',
        type: 'bar',
        barWidth: 8,
        data: usedSeries,
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowOffsetY: 2,
            shadowColor: 'rgba(24, 47, 83, 0.2)',
          },
        },
        label: {
          show: true,
          position: 'right',
          distance: narrow ? 6 : 8,
          color: SZU_PALETTE.inkSecondary,
          fontSize: narrow ? 11 : 11.5,
          fontFamily: 'JetBrains Mono, monospace',
          formatter(p) {
            const b = ordered[p.dataIndex]
            return b && Number(b.planned_amount) > 0 ? formatRatePct(b) : ''
          },
        },
      },
    ],
  }
})

const sankeyModel = computed(() => {
  const allBudgets = Array.isArray(props.budgets) ? props.budgets : []
  const approvedRaw = allBudgets.filter((b) => String(b?.approval_status || '').toUpperCase() === 'APPROVED')
  const activeSource = approvedRaw.length > 0 ? approvedRaw : allBudgets

  const mapped = activeSource
    .map((b) => {
      const planned = toSafeAmount(b?.planned_amount)
      const used = toSafeAmount(b?.used_amount)
      const allocated = Math.max(planned, used)
      const remaining = toSafeAmount(Math.max(0, getRemainingQuota(b)))
      return { raw: b, planned, used, allocated, remaining, warn: isWarnBudget(b) }
    })
    .filter((item) => item.allocated > 0)
    .sort((a, b) => b.allocated - a.allocated)

  let budgetItems = mapped
  if (mapped.length > 8) {
    const top = mapped.slice(0, 7)
    const rest = mapped.slice(7)
    const restPlanned = toSafeAmount(rest.reduce((s, x) => s + x.planned, 0))
    const restUsed = toSafeAmount(rest.reduce((s, x) => s + x.used, 0))
    const restAllocated = toSafeAmount(rest.reduce((s, x) => s + x.allocated, 0))
    const restRemaining = toSafeAmount(rest.reduce((s, x) => s + x.remaining, 0))
    budgetItems = [
      ...top,
      {
        raw: {
          budget_title: `其余 ${rest.length} 项预算`,
          budget_category: '合并汇总',
        },
        planned: restPlanned,
        used: restUsed,
        allocated: restAllocated,
        remaining: restRemaining,
        warn: false,
      },
    ]
  }

  const allocatedTotal = toSafeAmount(budgetItems.reduce((sum, item) => sum + item.allocated, 0))
  const totalUsed = toSafeAmount(budgetItems.reduce((sum, item) => sum + item.used, 0))
  const totalBudgetRemaining = toSafeAmount(budgetItems.reduce((sum, item) => sum + item.remaining, 0))

  const sumObj = props.summary || {}
  const accObj = props.account || {}
  const chkObj = props.identityCheck || {}
  const rawOpening = sumObj.openingAmount ?? sumObj.opening_amount ?? chkObj.opening_amount
  const rawTotalIncome = sumObj.totalIncome ?? sumObj.total_income ?? accObj.total_income ?? chkObj.total_income
  const rawFeeIncome = sumObj.feeIncome ?? sumObj.fee_income ?? chkObj.fee_income

  const hasExternalLedger =
    (rawOpening != null && Number.isFinite(Number(rawOpening))) ||
    (rawTotalIncome != null && Number.isFinite(Number(rawTotalIncome)) && Number(rawTotalIncome) > 0) ||
    (rawFeeIncome != null && Number.isFinite(Number(rawFeeIncome)) && Number(rawFeeIncome) > 0)

  let opening = 0
  let feeIncome = 0
  let shortfall = 0

  if (hasExternalLedger) {
    opening = toSafeAmount(rawOpening)
    const totalIncome = toSafeAmount(rawTotalIncome)
    feeIncome =
      rawFeeIncome != null ? toSafeAmount(rawFeeIncome) : toSafeAmount(Math.max(0, totalIncome - opening))
    const inflow = toSafeAmount(opening + feeIncome)
    if (allocatedTotal > inflow) {
      shortfall = toSafeAmount(allocatedTotal - inflow)
    }
  } else {
    opening = 1200
    feeIncome = Math.max(3000, toSafeAmount(Math.max(0, allocatedTotal - opening)))
  }

  const poolTotal = toSafeAmount(opening + feeIncome + shortfall)
  const unallocated = toSafeAmount(Math.max(0, poolTotal - allocatedTotal))

  return {
    hasFlow: poolTotal > 0 && (budgetItems.length > 0 || unallocated > 0),
    opening,
    feeIncome,
    shortfall,
    poolTotal,
    allocatedTotal,
    unallocated,
    totalUsed,
    totalBudgetRemaining,
    budgetItems,
  }
})

const sankeyChartOption = computed(() => {
  const m = sankeyModel.value
  if (!m.hasFlow) return {}

  const narrow = isNarrow.value
  const poolTotal = m.poolTotal > 0 ? m.poolTotal : 1
  const nodes = []
  const links = []
  const nodeMetaMap = new Map()

  const POOL_NAME = '班费总资金池'
  const OPENING_NAME = '期初结转'
  const FEE_NAME = '班费实收'
  const SHORTFALL_NAME = '待收补足'
  const UNALLOCATED_NAME = '未分配机动余款'
  const EXPENSE_NAME = '已报销支出'
  const REMAINING_NAME = '预算剩余额度'
  const BALANCE_NAME = '当前账面结余'

  const usedNames = new Set([
    POOL_NAME,
    OPENING_NAME,
    FEE_NAME,
    SHORTFALL_NAME,
    UNALLOCATED_NAME,
    EXPENSE_NAME,
    REMAINING_NAME,
    BALANCE_NAME,
  ])

  const leftLabelCfg = narrow
    ? { position: 'right', align: 'left', distance: 6 }
    : { position: 'left', align: 'right', distance: 8 }
  const midLabelCfg = { position: 'right', align: 'left', distance: 7 }
  const rightLabelCfg = narrow
    ? { position: 'left', align: 'right', distance: 6 }
    : { position: 'right', align: 'left', distance: 8 }

  const registerNode = (name, depth, color, amount, meta = {}, labelCfg = midLabelCfg) => {
    nodes.push({
      name,
      depth,
      itemStyle: {
        color,
        borderColor: 'rgba(255, 255, 255, 0.72)',
        borderWidth: 1,
        borderRadius: 0,
      },
      label: labelCfg,
    })
    nodeMetaMap.set(name, { amount, ...meta })
  }

  if (m.opening > 0) {
    registerNode(OPENING_NAME, 0, SZU_PALETTE.chartSeries[4], m.opening, { fullTitle: '上学期期初结转', role: '资金来源' }, leftLabelCfg)
    links.push({ source: OPENING_NAME, target: POOL_NAME, value: m.opening })
  }
  if (m.feeIncome > 0) {
    registerNode(FEE_NAME, 0, SZU_PALETTE.aiBlue, m.feeIncome, { fullTitle: '多学期班费实收', role: '资金来源' }, leftLabelCfg)
    links.push({ source: FEE_NAME, target: POOL_NAME, value: m.feeIncome })
  }
  if (m.shortfall > 0) {
    registerNode(SHORTFALL_NAME, 0, SZU_PALETTE.inkMuted, m.shortfall, { fullTitle: '待收缴补足额度', role: '资金来源' }, leftLabelCfg)
    links.push({ source: SHORTFALL_NAME, target: POOL_NAME, value: m.shortfall })
  }

  registerNode(POOL_NAME, 1, SZU_PALETTE.stageNavy, m.poolTotal, { fullTitle: '班费总资金池', role: '统筹资金池' }, midLabelCfg)

  const budgetNodeList = m.budgetItems.map((item, idx) => {
    const shortName = buildShortBudgetLabel(item.raw, usedNames, narrow ? 6 : 8)
    const color = SZU_PALETTE.chartSeries[idx % SZU_PALETTE.chartSeries.length]
    registerNode(
      shortName,
      2,
      color,
      item.allocated,
      {
        fullTitle: item.raw?.budget_title || shortName,
        category: item.raw?.budget_category || '专项预算',
        role: '专项预算',
        used: item.used,
        remaining: item.remaining,
        rate: item.allocated > 0 ? (item.used * 100) / item.allocated : 0,
      },
      midLabelCfg,
    )
    links.push({ source: POOL_NAME, target: shortName, value: item.allocated })
    return { shortName, item }
  })

  if (m.unallocated > 0) {
    registerNode(UNALLOCATED_NAME, 2, SZU_PALETTE.inkSecondary, m.unallocated, { fullTitle: '未分配机动余款', role: '机动储备' }, midLabelCfg)
    links.push({ source: POOL_NAME, target: UNALLOCATED_NAME, value: m.unallocated })
  }

  if (m.totalUsed > 0) {
    registerNode(EXPENSE_NAME, 3, SZU_PALETTE.szuRed, m.totalUsed, { fullTitle: '已报销支出', role: '实际支出' }, rightLabelCfg)
  }
  if (m.totalBudgetRemaining > 0) {
    registerNode(REMAINING_NAME, 3, SZU_PALETTE.aiCyan, m.totalBudgetRemaining, { fullTitle: '预算剩余额度', role: '待执行余量' }, rightLabelCfg)
  }
  if (m.unallocated > 0) {
    registerNode(BALANCE_NAME, 3, SZU_PALETTE.aiBlue, m.unallocated, { fullTitle: '当前账面结余（机动）', role: '自由结余' }, rightLabelCfg)
  }

  for (const { shortName, item } of budgetNodeList) {
    if (item.used > 0) links.push({ source: shortName, target: EXPENSE_NAME, value: item.used })
    if (item.remaining > 0) links.push({ source: shortName, target: REMAINING_NAME, value: item.remaining })
  }
  if (m.unallocated > 0) {
    links.push({ source: UNALLOCATED_NAME, target: BALANCE_NAME, value: m.unallocated })
  }

  const reduced = prefersReducedMotion()
  const rowStyle = 'display:flex;align-items:baseline;justify-content:space-between;gap:18px;white-space:nowrap'

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 560,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 320,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      trigger: 'item',
      triggerOn: 'mousemove',
      confine: true,
      backgroundColor: 'rgba(255, 255, 255, 0.92)',
      borderColor: 'rgba(20, 28, 38, 0.14)',
      borderWidth: 1,
      padding: [11, 15],
      textStyle: { color: SZU_PALETTE.inkPrimary, fontSize: 12.5, fontFamily: "'JetBrains Mono', monospace" },
      extraCssText: PAPER_TOOLTIP_EXTRA_CSS,
      formatter(params) {
        if (params.dataType === 'edge') {
          const val = toSafeAmount(params.data?.value)
          const srcName = String(params.data?.source || '')
          const tgtName = String(params.data?.target || '')
          const srcMeta = nodeMetaMap.get(srcName)
          const pctPool = formatPercent((val / poolTotal) * 100)
          const pctSrc = srcMeta?.amount > 0 ? formatPercent((val / srcMeta.amount) * 100) : null
          return (
            `<div style="font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei',sans-serif;font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:7px;border-bottom:1px solid rgba(20,28,38,0.08)">${esc(srcName)} → ${esc(tgtName)}</div>` +
            `<div style="line-height:1.75;color:${SZU_PALETTE.inkSecondary}">` +
            `<div style="${rowStyle}"><span>流向金额</span><span style="color:${SZU_PALETTE.inkPrimary};font-weight:600">${formatMoney(val)}</span></div>` +
            `<div style="${rowStyle}"><span>占资金池</span><span style="color:${SZU_PALETTE.szuGold};font-weight:600">${pctPool}</span></div>` +
            (pctSrc && srcName !== POOL_NAME
              ? `<div style="${rowStyle}"><span>占该项比</span><span style="color:${SZU_PALETTE.aiCyan};font-weight:600">${pctSrc}</span></div>`
              : '') +
            `</div>`
          )
        }

        const name = String(params.name || '')
        const meta = nodeMetaMap.get(name) || {}
        const val = toSafeAmount(meta.amount ?? params.value)
        const pctPool = formatPercent((val / poolTotal) * 100)
        const title = meta.fullTitle || name
        let extra = ''
        if (meta.role === '专项预算') {
          extra =
            `<div style="${rowStyle}"><span>已用支出</span><span style="color:${SZU_PALETTE.szuRed};font-weight:600">${formatMoney(meta.used)} (${formatPercent(meta.rate)})</span></div>` +
            `<div style="${rowStyle}"><span>剩余额度</span><span style="color:${SZU_PALETTE.aiCyan};font-weight:600">${formatMoney(meta.remaining)}</span></div>`
        }
        return (
          `<div style="font-family:'HarmonyOS Sans SC','PingFang SC','Microsoft YaHei',sans-serif;font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:7px;border-bottom:1px solid rgba(20,28,38,0.08)">${esc(title)}</div>` +
          `<div style="line-height:1.75;color:${SZU_PALETTE.inkSecondary}">` +
          `<div style="${rowStyle}"><span>节点总额</span><span style="color:${SZU_PALETTE.inkPrimary};font-weight:600">${formatMoney(val)}</span></div>` +
          `<div style="${rowStyle}"><span>占资金池</span><span style="color:${SZU_PALETTE.szuGold};font-weight:600">${pctPool}</span></div>` +
          extra +
          `</div>`
        )
      },
    },
    series: [
      {
        type: 'sankey',
        left: narrow ? 8 : 114,
        right: narrow ? 8 : 128,
        top: 14,
        bottom: 14,
        nodeWidth: 15,
        nodeGap: 14,
        nodeAlign: 'justify',
        draggable: false,
        layoutIterations: 0,
        data: nodes,
        links,
        itemStyle: {
          borderColor: 'rgba(255, 255, 255, 0.72)',
          borderWidth: 1,
          borderRadius: 0,
        },
        lineStyle: { color: 'gradient', curveness: 0.44, opacity: 0.32 },
        label: {
          color: SZU_PALETTE.inkPrimary,
          fontSize: narrow ? 11 : 12,
          fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif",
          lineHeight: narrow ? 14 : 16,
          textBorderColor: '#FFFFFF',
          textBorderWidth: 2,
          formatter(p) {
            const name = String(p.name || '')
            const meta = nodeMetaMap.get(name)
            const amt = meta ? formatMoneyCompact(meta.amount) : ''
            if (narrow) return name
            return amt ? `{n|${name}}\n{v|${amt}}` : `{n|${name}}`
          },
          rich: {
            n: {
              color: SZU_PALETTE.inkPrimary,
              fontSize: 12,
              fontWeight: 600,
              fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif",
              lineHeight: 16,
            },
            v: {
              color: SZU_PALETTE.inkSecondary,
              fontSize: 11,
              fontFamily: 'JetBrains Mono, monospace',
              lineHeight: 14,
            },
          },
        },
        emphasis: {
          focus: 'adjacency',
          itemStyle: {
            opacity: 1,
            borderColor: 'rgba(255, 255, 255, 0.96)',
            borderWidth: 1.5,
            shadowBlur: 14,
            shadowColor: 'rgba(24, 47, 83, 0.22)',
          },
          lineStyle: {
            opacity: 0.72,
            shadowBlur: 12,
            shadowColor: 'rgba(24, 47, 83, 0.16)',
          },
          label: { opacity: 1 },
        },
        blur: {
          itemStyle: { opacity: 0.22 },
          lineStyle: { opacity: 0.04 },
          label: { opacity: 0.28 },
        },
      },
    ],
  }
})

const activeChartOption = computed(() =>
  chartMode.value === 'sankey' ? sankeyChartOption.value : budgetChartOption.value,
)

const activeChartHeight = computed(() => {
  if (chartMode.value === 'sankey') {
    return isNarrow.value ? '270px' : '320px'
  }
  const rows = chartBudgets.value.length
  return `${clampNumber(rows * 30 + 44, 210, 420, 240)}px`
})

const hasChartData = computed(() =>
  chartMode.value === 'sankey' ? sankeyModel.value.hasFlow : chartBudgets.value.length > 0,
)

const STATUS_TABS = computed(() => [
  { key: 'ALL', label: `全部 ${statusCounts.value.all}` },
  { key: 'APPROVED', label: `已批准 ${statusCounts.value.approved}` },
  { key: 'PENDING', label: `待审批 ${statusCounts.value.pending}` },
  { key: 'REJECTED', label: `已驳回 ${statusCounts.value.rejected}` },
])
</script>

<template>
  <section class="budget-matrix" aria-label="专项预算与班费流向">
    <div class="chart-panel matrix-chart-band">
      <div class="chart-panel-head matrix-head">
        <div class="matrix-title-group">
          <h2 class="section-title">{{ chartMode === 'sankey' ? '班费流向图' : '专项预算对比' }}</h2>
          <span v-if="chartMode === 'compare'" class="mono-meta text-muted">
            {{ budgets.length > 12 ? `展示额度前 ${chartBudgets.length} / 共 ${budgets.length} 项` : `${budgets.length} 项` }}
          </span>
          <span v-else class="mono-meta text-muted">资金池 {{ formatMoneyCompact(sankeyModel.poolTotal) }}</span>
        </div>

        <div class="view-switch" role="tablist" aria-label="图表视图切换">
          <button
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': chartMode === 'compare' }"
            :aria-selected="chartMode === 'compare'"
            @click="chartMode = 'compare'"
          >
            预算对比
          </button>
          <button
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': chartMode === 'sankey' }"
            :aria-selected="chartMode === 'sankey'"
            @click="chartMode = 'sankey'"
          >
            班费流向图
          </button>
        </div>
      </div>

      <Transition name="matrix-fade" mode="out-in">
        <div v-if="chartMode === 'compare'" key="legend-compare" class="matrix-legend mono-meta">
          <span class="legend-item"><i class="swatch swatch--planned" aria-hidden="true" />核定额度</span>
          <span class="legend-item"><i class="swatch swatch--tech" aria-hidden="true" />正常已用</span>
          <span class="legend-item"><i class="swatch swatch--warn" aria-hidden="true" />高负载预警 (≥85%)</span>
          <span class="legend-item"><i class="swatch swatch--used" aria-hidden="true" />超支警示</span>
        </div>
        <div v-else key="legend-sankey" class="matrix-legend mono-meta">
          <span class="legend-item"><i class="swatch swatch--opening" aria-hidden="true" />期初结转</span>
          <span class="legend-item"><i class="swatch swatch--tech" aria-hidden="true" />班费实收</span>
          <span class="legend-item"><i class="swatch swatch--pool" aria-hidden="true" />总资金池</span>
          <span class="legend-item"><i class="swatch swatch--used" aria-hidden="true" />已报销支出</span>
          <span class="legend-item"><i class="swatch swatch--jade" aria-hidden="true" />预算剩余</span>
        </div>
      </Transition>

      <Transition name="matrix-view" mode="out-in">
        <div :key="`${chartMode}_${statusFilter}_${hasChartData}`" class="matrix-chart-stage">
          <EmptyState
            v-if="!hasChartData"
            variant="ledger"
            title="暂无专项预算"
            description="预算获批后将在此展示执行与资金流向。"
            compact
          />
          <EChartCanvas
            v-else
            :option="activeChartOption"
            theme="light"
            :height="activeChartHeight"
            :aria-label="chartMode === 'sankey' ? '班费资金流向图' : '专项预算执行对比图'"
          />
        </div>
      </Transition>
    </div>

    <div class="budget-table-section">
      <div class="budget-table-bar">
        <div class="view-switch" role="tablist" aria-label="预算审批状态筛选">
          <button
            v-for="tab in STATUS_TABS"
            :key="tab.key"
            type="button"
            role="tab"
            class="view-switch-btn mono-meta"
            :class="{ 'is-active': statusFilter === tab.key }"
            :aria-selected="statusFilter === tab.key"
            @click="statusFilter = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>
        <span class="mono-meta text-muted budget-table-count">
          当前显示 <strong>{{ filteredBudgets.length }}</strong> / {{ budgets.length }} 项预算
        </span>
      </div>

      <div class="ed-table-wrap budget-table-wrap">
        <table class="ed-table budget-table">
          <colgroup>
            <col class="col-w-project" />
            <col class="col-w-money" />
            <col class="col-w-money" />
            <col class="col-w-money" />
            <col class="col-w-rate" />
            <col class="col-w-status" />
            <col v-if="canApprove" class="col-w-actions" />
          </colgroup>
          <thead>
            <tr>
              <th class="col-project">预算项目</th>
              <th class="num-col">核定额度</th>
              <th class="num-col">已核销</th>
              <th class="num-col">可用余额</th>
              <th>执行进度</th>
              <th>状态</th>
              <th v-if="canApprove" class="num-col">操作</th>
            </tr>
          </thead>
          <Transition name="matrix-table" mode="out-in">
            <tbody :key="statusFilter">
              <tr v-if="filteredBudgets.length === 0">
                <td :colspan="canApprove ? 7 : 6" class="empty-td">暂无符合条件的专项预算记录</td>
              </tr>
              <tr v-for="(b, idx) in filteredBudgets" :key="b.budget_id">
                <td class="col-project">
                  <div class="b-title-row">
                    <span class="b-title truncate" :title="b.budget_title">{{ b.budget_title }}</span>
                    <span class="ed-tag is-muted b-cat-tag">{{ b.budget_category }}</span>
                  </div>
                  <p v-if="b.budget_desc" class="b-desc truncate" :title="b.budget_desc">{{ b.budget_desc }}</p>
                </td>
                <td class="num-col tabular-nums">{{ formatMoney(b.planned_amount) }}</td>
                <td class="num-col tabular-nums">{{ formatMoney(b.used_amount) }}</td>
                <td class="num-col tabular-nums">
                  <span
                    class="rem-amount tabular-nums"
                    :class="isOverBudget(b) ? 'text-accent' : isWarnBudget(b) ? 'text-brass' : 'text-jade'"
                  >
                    {{ formatMoney(getRemainingQuota(b)) }}
                  </span>
                </td>
                <td>
                  <div class="rate-cell">
                    <div
                      class="ed-bar-track quota-bar-track"
                      role="progressbar"
                      :aria-valuenow="Math.round(getUtilizationPct(b))"
                      aria-valuemin="0"
                      aria-valuemax="100"
                      :aria-label="`${b.budget_title} 额度利用率 ${formatRatePct(b)}`"
                    >
                      <span class="quota-warn-mark" aria-hidden="true" />
                      <div
                        class="ed-bar-fill quota-bar-fill"
                        :class="[barFillClass(b), { 'is-over-stripe': isOverBudget(b) }]"
                        :style="{
                          width: `${clampNumber(getUtilizationPct(b), 0, 100, 0)}%`,
                          '--quota-delay': `${Math.min(idx * 24, 240)}ms`,
                        }"
                      />
                    </div>
                    <span
                      class="mono-meta tabular-nums rate-pct"
                      :class="isOverBudget(b) ? 'text-accent' : isWarnBudget(b) ? 'text-brass' : ''"
                    >
                      {{ formatRatePct(b) }}
                    </span>
                  </div>
                </td>
                <td class="col-status">
                  <StatusBadge :tone="statusMeta(b.approval_status).tone" dot size="sm" :label="statusMeta(b.approval_status).label" />
                </td>
                <td v-if="canApprove" class="num-col col-actions">
                  <div v-if="b.approval_status === 'PENDING'" class="act-group">
                    <button
                      type="button"
                      class="ed-btn ed-btn--ink ed-btn--sm"
                      :disabled="busyKey === `bgt_ok_${b.budget_id}`"
                      @click="emit('approve-budget', b)"
                    >
                      {{ busyKey === `bgt_ok_${b.budget_id}` ? '处理中…' : '批准' }}
                    </button>
                    <button
                      type="button"
                      class="ed-btn ed-btn--outline ed-btn--sm"
                      :disabled="Boolean(busyKey)"
                      @click="emit('reject-budget', b)"
                    >
                      驳回
                    </button>
                  </div>
                  <span
                    v-else
                    class="mono-meta text-muted approver-name truncate"
                    :title="b.approver_teacher_name || '已办结'"
                  >
                    {{ b.approver_teacher_name || '已办结' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </Transition>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.budget-matrix {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
  max-width: 100%;
}
.matrix-chart-band {
  background-color: var(--bg-elevated);
  border: 1px solid var(--hairline-strong);
  padding: 18px 22px 14px;
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
}
.matrix-chart-stage {
  min-width: 0;
}
.matrix-head {
  align-items: center;
  padding-bottom: 10px;
}
.matrix-title-group {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.matrix-legend {
  display: flex;
  align-items: center;
  gap: 8px 16px;
  flex-wrap: wrap;
  color: var(--ink-secondary);
}
.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}
.swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
  flex-shrink: 0;
}
.swatch--planned {
  background-color: rgba(24, 47, 83, 0.06);
  border: 1.2px solid var(--ink-primary);
}
.swatch--tech {
  background-color: var(--tech-blue);
}
.swatch--opening {
  background-color: #4F6D9A;
}
.swatch--pool {
  background-color: var(--stage-dark);
}
.swatch--used {
  background-color: var(--accent);
}
.swatch--warn {
  background-color: var(--brass);
}
.swatch--jade {
  background-color: var(--jade);
}
.budget-table-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}
.budget-table-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.budget-table-bar strong {
  color: var(--ink-primary);
}
.budget-table-count {
  white-space: nowrap;
  flex-shrink: 0;
}
.budget-table-wrap {
  max-height: 540px;
  overflow: auto;
  border: 1px solid var(--hairline);
  background-color: var(--surface-card);
}
.budget-table {
  width: 100%;
  min-width: 0;
  table-layout: fixed;
}
.col-w-project {
  width: auto;
}
.col-w-money {
  width: 118px;
}
.col-w-rate {
  width: 168px;
}
.col-w-status {
  width: 92px;
}
.col-w-actions {
  width: 140px;
}
.budget-table thead th,
.budget-table tbody td {
  padding: 12px 12px;
}
.budget-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background-color: var(--bg-subtle);
  box-shadow: inset 0 -1px 0 var(--border-brand-navy);
}
.col-project {
  min-width: 0;
}
.col-status {
  white-space: nowrap;
}
.col-actions {
  min-width: 0;
}
.quota-bar-track {
  position: relative;
  flex: 1 1 auto;
  min-width: 48px;
  height: 7px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  box-shadow: inset 0 1px 2px rgba(20, 28, 38, 0.06);
  transition:
    border-color 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}
.quota-warn-mark {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 85%;
  width: 1px;
  background-color: rgba(138, 106, 47, 0.45);
  z-index: 1;
  pointer-events: none;
  transition: background-color 180ms var(--ease-editorial);
}
.quota-bar-fill {
  position: relative;
  z-index: 2;
  transform-origin: left center;
  animation: quotaBarExpand 520ms var(--ease-editorial) var(--quota-delay, 0ms) both;
  transition:
    width 360ms var(--ease-editorial),
    filter 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}
.quota-bar-fill.is-over-stripe {
  background-image: repeating-linear-gradient(-45deg, var(--accent) 0 4px, var(--accent-hover) 4px 8px);
}
.budget-table tbody tr:hover .quota-bar-track {
  border-color: var(--border-strong);
  background-color: var(--surface-card);
  box-shadow: inset 0 1px 2px rgba(20, 28, 38, 0.08), 0 0 0 1px rgba(255, 255, 255, 0.72);
}
.budget-table tbody tr:hover .quota-warn-mark {
  background-color: rgba(138, 106, 47, 0.85);
}
.budget-table tbody tr:hover .quota-bar-fill {
  filter: brightness(1.08);
}
.budget-table tbody tr:hover .quota-bar-fill.is-tech {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.34), 0 0 8px rgba(24, 47, 83, 0.24);
}
.budget-table tbody tr:hover .quota-bar-fill.is-brass {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.34), 0 0 8px rgba(138, 106, 47, 0.28);
}
.budget-table tbody tr:hover .quota-bar-fill.is-accent {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.3), 0 0 8px rgba(122, 12, 53, 0.28);
}
.budget-table tbody tr:hover .rate-pct:not(.text-accent):not(.text-brass) {
  color: var(--ink-primary);
}
@keyframes quotaBarExpand {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}
.b-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}
.b-title {
  flex: 0 1 auto;
  min-width: 0;
  font-weight: 600;
  color: var(--ink-primary);
}
.b-cat-tag {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 2px 7px;
  font-size: 12px;
}
.b-desc {
  margin-top: 3px;
  max-width: 100%;
  font-size: 12.5px;
  color: var(--ink-muted);
}
.rem-amount {
  font-weight: 600;
  white-space: nowrap;
}
.rate-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.rate-pct {
  flex-shrink: 0;
  min-width: 46px;
  text-align: right;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  transition: color 180ms var(--ease-editorial);
}
.act-group {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-shrink: 0;
}
.act-group .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}
.approver-name {
  display: inline-block;
  max-width: 100%;
  vertical-align: middle;
  white-space: nowrap;
}
.empty-td {
  padding: 36px 16px;
  text-align: center;
  color: var(--ink-muted);
}
@media (max-width: 1280px) {
  .col-w-money {
    width: 108px;
  }
  .col-w-rate {
    width: 142px;
  }
  .col-w-status {
    width: 84px;
  }
  .col-w-actions {
    width: 134px;
  }
  .budget-table thead th,
  .budget-table tbody td {
    padding: 11px 8px;
  }
  .budget-table thead th.col-project,
  .budget-table tbody td.col-project {
    padding-left: 10px;
    padding-right: 10px;
  }
  .budget-table tbody td {
    font-size: 13.5px;
  }
  .b-cat-tag {
    padding: 1px 6px;
    font-size: 11.5px;
  }
  .act-group {
    gap: 5px;
  }
  .act-group .ed-btn--sm {
    padding: 0 9px;
  }
}
@media (max-width: 767px) {
  .budget-table {
    min-width: 740px;
  }
}
@media (max-width: 640px) {
  .matrix-chart-band {
    padding: 14px 14px 12px;
  }
}
.matrix-view-enter-active,
.matrix-view-leave-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 200ms var(--ease-editorial);
}
.matrix-view-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.matrix-view-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
.matrix-fade-enter-active,
.matrix-fade-leave-active,
.matrix-table-enter-active,
.matrix-table-leave-active {
  transition: opacity 170ms var(--ease-editorial);
}
.matrix-fade-enter-from,
.matrix-fade-leave-to,
.matrix-table-enter-from,
.matrix-table-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .quota-bar-fill {
    animation: none;
    transition: none;
  }
  .quota-bar-track,
  .quota-warn-mark,
  .rate-pct,
  .matrix-view-enter-active,
  .matrix-view-leave-active,
  .matrix-fade-enter-active,
  .matrix-fade-leave-active,
  .matrix-table-enter-active,
  .matrix-table-leave-active {
    transition: none;
  }
  .matrix-view-enter-from,
  .matrix-view-leave-to {
    transform: none;
  }
}
</style>
