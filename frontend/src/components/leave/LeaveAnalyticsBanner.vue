<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref } from 'vue'
import { Plus, AlertTriangle } from 'lucide-vue-next'
import { getCappedStaggerMs, prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { SZU_PALETTE } from '../../utils/themePalette'

const EChartCanvas = defineAsyncComponent({
  loader: () => import('../ui/EChartCanvas.vue'),
  delay: 80,
})

const props = defineProps({
  isTeacher: { type: Boolean, default: false },
  myDisplayName: { type: String, default: '' },
  leaves: { type: Array, default: () => [] },
  pendingCount: { type: Number, default: 0 },
  approvedOnlyCount: { type: Number, default: 0 },
  reportedBackCount: { type: Number, default: 0 },
  rejectedCount: { type: Number, default: 0 },
  linkedExemptionCount: { type: Number, default: 0 },
  overdueCount: { type: Number, default: 0 },
  monthlyTrend: { type: Array, default: () => [] },
  activeLeaveType: { type: String, default: 'ALL' },
  activeStatus: { type: String, default: 'ALL' },
  activeOverdueOnly: { type: Boolean, default: false },
  activeMonth: { type: String, default: '' },
})

const emit = defineEmits(['apply', 'filter-select'])

const isNarrowViewport = ref(typeof window !== 'undefined' ? window.innerWidth < 480 : false)
let narrowMediaQuery = null

function updateNarrowViewport() {
  if (typeof window === 'undefined') return
  isNarrowViewport.value = window.innerWidth < 480
}

onMounted(() => {
  if (typeof window === 'undefined') return
  updateNarrowViewport()
  if (typeof window.matchMedia === 'function') {
    narrowMediaQuery = window.matchMedia('(max-width: 479px)')
    narrowMediaQuery.addEventListener?.('change', updateNarrowViewport)
  }
  window.addEventListener('resize', updateNarrowViewport, { passive: true })
})

onBeforeUnmount(() => {
  if (narrowMediaQuery) {
    narrowMediaQuery.removeEventListener?.('change', updateNarrowViewport)
    narrowMediaQuery = null
  }
  if (typeof window !== 'undefined') {
    window.removeEventListener('resize', updateNarrowViewport)
  }
})

const animTotalLeaves = useCountUp(() => props.leaves.length, { duration: 460 })
const animPendingCount = useCountUp(() => props.pendingCount, { duration: 480 })
const animApprovedOnlyCount = useCountUp(() => props.approvedOnlyCount, { duration: 480 })
const animReportedBackCount = useCountUp(() => props.reportedBackCount, { duration: 480 })
const animOverdueCount = useCountUp(() => props.overdueCount, { duration: 480 })
const animLinkedExemptionCount = useCountUp(() => props.linkedExemptionCount, { duration: 480 })

const escHtml = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

const PAPER_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: 'rgba(255, 255, 255, 0.94)',
  borderColor: 'rgba(24, 47, 83, 0.16)',
  borderWidth: 1,
  padding: [10, 14],
  textStyle: {
    color: SZU_PALETTE.inkPrimary,
    fontSize: 12,
    fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, sans-serif",
  },
  extraCssText:
    'backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); border-radius: 0px; box-shadow: 0 8px 24px -6px rgba(18, 33, 56, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.85);',
})

const TREND_TYPE_SERIES = Object.freeze([
  { key: 'COMPETITION', name: '竞赛公假', color: SZU_PALETTE.aiBlue },
  { key: 'SICK', name: '病假', color: SZU_PALETTE.szuRed },
  { key: 'PERSONAL', name: '事假', color: SZU_PALETTE.szuGold },
  { key: 'OFFICIAL', name: '公务假', color: SZU_PALETTE.aiCyan },
])

const countByType = (t) =>
  props.leaves.filter((l) => String(l.leave_type || '').toUpperCase() === t).length

function makeVerticalGradient(topColor, midColor, bottomColor) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: topColor },
      { offset: 0.55, color: midColor },
      { offset: 1, color: bottomColor },
    ],
  }
}

function makeSliceGradient(startColor, midColor, endColor) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 1,
    y2: 1,
    colorStops: [
      { offset: 0, color: startColor },
      { offset: 0.58, color: midColor },
      { offset: 1, color: endColor },
    ],
  }
}

function buildDonutCenterLabel(total, narrow = false) {
  return {
    show: true,
    position: 'center',
    formatter: () => `{num|${total}}\n{cap|请假总单}`,
    rich: {
      num: {
        fontFamily: 'Newsreader, Georgia, serif',
        fontSize: narrow ? 19 : 22,
        fontWeight: 600,
        color: SZU_PALETTE.inkPrimary,
        lineHeight: narrow ? 22 : 24,
      },
      cap: {
        fontFamily: 'JetBrains Mono, Consolas, monospace',
        fontSize: 11.5,
        color: SZU_PALETTE.inkMuted,
        lineHeight: 16,
      },
    },
  }
}

const leaveTypePieOption = computed(() => {
  const total = props.leaves.length
  const reduced = prefersReducedMotion()
  const narrow = isNarrowViewport.value
  const officialCount = countByType('OFFICIAL')
  const rawItems = [
    {
      key: 'COMPETITION',
      name: '竞赛公假',
      value: countByType('COMPETITION'),
      tone: SZU_PALETTE.aiBlue,
      fill: makeSliceGradient('#12243F', SZU_PALETTE.aiBlue, '#335A8E'),
    },
    {
      key: 'SICK',
      name: '病假',
      value: countByType('SICK'),
      tone: SZU_PALETTE.szuRed,
      fill: makeSliceGradient('#5C0827', SZU_PALETTE.szuRed, '#A33258'),
    },
    {
      key: 'PERSONAL',
      name: '事假',
      value: countByType('PERSONAL'),
      tone: SZU_PALETTE.szuGold,
      fill: makeSliceGradient('#6E5322', SZU_PALETTE.szuGold, '#B5945B'),
    },
  ]
  if (officialCount > 0) {
    rawItems.push({
      key: 'OFFICIAL',
      name: '公务假',
      value: officialCount,
      tone: SZU_PALETTE.aiCyan,
      fill: makeSliceGradient('#175244', SZU_PALETTE.aiCyan, '#2E8570'),
    })
  }

  const countMap = Object.fromEntries(rawItems.map((d) => [d.name, d.value]))
  const toneMap = Object.fromEntries(rawItems.map((d) => [d.name, d.tone]))
  const firstActiveIdx = rawItems.findIndex((d) => d.value > 0)

  const seriesData =
    total === 0
      ? [
          ...rawItems.map((d) => ({
            name: d.name,
            typeKey: d.key,
            value: 0,
            itemStyle: { color: d.tone, borderRadius: 3 },
            label: { show: false },
          })),
          {
            name: '__EMPTY__',
            value: 1,
            silent: true,
            tooltip: { show: false },
            itemStyle: { color: SZU_PALETTE.mutedBg, borderRadius: 0 },
            label: buildDonutCenterLabel(0, narrow),
          },
        ]
      : rawItems.map((d, idx) => ({
          name: d.name,
          typeKey: d.key,
          value: d.value,
          itemStyle: {
            color: d.fill,
            borderColor: props.activeLeaveType === d.key ? SZU_PALETTE.inkPrimary : SZU_PALETTE.elevatedBg,
            borderWidth: props.activeLeaveType === d.key ? 2.5 : 2,
            borderRadius: 3,
          },
          label: idx === firstActiveIdx ? buildDonutCenterLabel(total, narrow) : { show: false },
        }))

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 600,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 320,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'item',
      formatter: (params) => {
        if (params.name === '__EMPTY__') return ''
        const pct = total > 0 ? Math.round((Number(params.value) / total) * 100) : 0
        const tone = toneMap[params.name] || SZU_PALETTE.inkPrimary
        return `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:3px">${escHtml(params.name)}</div><div style="color:${SZU_PALETTE.inkSecondary};font-family:'JetBrains Mono',Consolas,monospace">累计 <strong style="color:${tone};margin-left:3px">${params.value} 单</strong>（${pct}%）</div><div style="color:${SZU_PALETTE.inkMuted};font-size:11.5px;margin-top:4px">点击可按该类型下钻筛选</div>`
      },
    },
    legend: {
      orient: 'vertical',
      left: narrow ? '43%' : '48%',
      top: 'middle',
      icon: 'rect',
      itemWidth: 10,
      itemHeight: 10,
      itemGap: narrow ? 10 : 12,
      selectedMode: false,
      data: rawItems.map((d) => d.name),
      formatter: (name) => {
        const val = countMap[name] ?? 0
        const pct = total > 0 ? Math.round((val / total) * 100) : 0
        return `{name|${name}}${narrow ? ' ' : '  '}{num|${val} 单 (${pct}%)}`
      },
      textStyle: {
        rich: {
          name: { fontSize: 12, color: SZU_PALETTE.inkSecondary, width: narrow ? 66 : 84 },
          num: {
            fontFamily: 'JetBrains Mono, Consolas, monospace',
            fontSize: 11.5,
            fontWeight: 600,
            color: SZU_PALETTE.inkPrimary,
          },
        },
      },
    },
    series: [
      {
        name: '请假类型分布',
        type: 'pie',
        radius: narrow ? ['44%', '66%'] : ['52%', '78%'],
        center: narrow ? ['22%', '50%'] : ['25%', '50%'],
        padAngle: total > 0 ? 2 : 0,
        cursor: total > 0 ? 'pointer' : 'default',
        animationType: 'expansion',
        avoidLabelOverlap: false,
        emphasis: {
          scale: total > 0,
          scaleSize: 5,
          label: { show: false },
          itemStyle: {
            shadowBlur: 12,
            shadowColor: 'rgba(18, 33, 56, 0.16)',
          },
        },
        labelLine: { show: false },
        data: seriesData,
      },
    ],
  }
})

const leaveFlowBarOption = computed(() => {
  const reduced = prefersReducedMotion()
  const flowItems = [
    {
      key: 'PENDING',
      name: '待我审批',
      value: props.pendingCount,
      tone: SZU_PALETTE.szuGold,
      fill: makeVerticalGradient('#B5945B', SZU_PALETTE.szuGold, '#6E5322'),
    },
    {
      key: 'APPROVED',
      name: '外出未销假',
      value: props.approvedOnlyCount,
      tone: SZU_PALETTE.aiBlue,
      fill: makeVerticalGradient('#335A8E', SZU_PALETTE.aiBlue, '#12243F'),
    },
    {
      key: 'REPORTED_BACK',
      name: '已销假归档',
      value: props.reportedBackCount,
      tone: SZU_PALETTE.aiCyan,
      fill: makeVerticalGradient('#2E8570', SZU_PALETTE.aiCyan, '#175244'),
    },
    {
      key: 'REJECTED',
      name: '已驳回',
      value: props.rejectedCount,
      tone: SZU_PALETTE.szuRed,
      fill: makeVerticalGradient('#A33258', SZU_PALETTE.szuRed, '#5C0827'),
    },
  ]
  const toneMap = Object.fromEntries(flowItems.map((d) => [d.name, d.tone]))

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 600,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 320,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.05)' } },
      formatter: (list) => {
        const item = Array.isArray(list) ? list[0] : list
        if (!item) return ''
        const tone = toneMap[item.name] || SZU_PALETTE.inkPrimary
        return `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:3px">${escHtml(item.name)}</div><div style="color:${SZU_PALETTE.inkSecondary};font-family:'JetBrains Mono',Consolas,monospace">当前进度 <strong style="color:${tone};margin-left:4px">${item.value} 单</strong></div><div style="color:${SZU_PALETTE.inkMuted};font-size:11.5px;margin-top:4px">点击可切换至对应状态列表</div>`
      },
    },
    grid: { top: 24, right: 12, bottom: 26, left: 36, containLabel: true },
    xAxis: {
      type: 'category',
      data: flowItems.map((d) => d.name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: SZU_PALETTE.hairline } },
      axisLabel: { color: SZU_PALETTE.inkSecondary, fontSize: 11.5, interval: 0 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 3,
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: 11.5,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
      },
      splitLine: { lineStyle: { color: SZU_PALETTE.borderSubtle, type: 'dashed' } },
    },
    series: [
      {
        name: '流程单数',
        type: 'bar',
        barMaxWidth: 28,
        cursor: 'pointer',
        animationDelay: (idx) => (reduced ? 0 : idx * 60),
        showBackground: true,
        backgroundStyle: { color: 'rgba(24, 47, 83, 0.045)', borderRadius: [3, 3, 0, 0] },
        emphasis: {
          focus: 'series',
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(24, 47, 83, 0.16)',
            shadowOffsetY: -2,
          },
        },
        data: flowItems.map((d) => ({
          value: d.value,
          statusKey: d.key,
          itemStyle: { color: d.fill, borderRadius: [3, 3, 0, 0] },
        })),
        label: {
          show: true,
          position: 'top',
          color: SZU_PALETTE.inkPrimary,
          fontSize: 11.5,
          fontWeight: 600,
          fontFamily: 'JetBrains Mono, Consolas, monospace',
        },
      },
    ],
  }
})

const normalizedMonthlyTrend = computed(() => {
  const source = Array.isArray(props.monthlyTrend) ? props.monthlyTrend : []
  if (source.length > 0) {
    return source
      .filter((r) => r && r.month)
      .map((r) => ({
        month: String(r.month).slice(0, 7),
        leave_type: String(r.leave_type || 'PERSONAL').toUpperCase(),
        leave_count: Number(r.leave_count || 0),
        total_hours: Number(r.total_hours || 0),
        overdue_count: Number(r.overdue_count || 0),
      }))
  }
  if (!props.leaves.length) return []
  const bucketMap = new Map()
  for (const lv of props.leaves) {
    const month = String(lv?.start_time || lv?.created_at || '').slice(0, 7)
    if (!/^\d{4}-\d{2}$/.test(month)) continue
    const leaveType = String(lv?.leave_type || 'PERSONAL').toUpperCase()
    const key = `${month}__${leaveType}`
    const prev = bucketMap.get(key) || {
      month,
      leave_type: leaveType,
      leave_count: 0,
      total_hours: 0,
      overdue_count: 0,
    }
    prev.leave_count += 1
    prev.total_hours += Number(lv?.leave_hours || 0)
    if (lv?.is_overdue_report_back) prev.overdue_count += 1
    bucketMap.set(key, prev)
  }
  return Array.from(bucketMap.values()).sort((a, b) => a.month.localeCompare(b.month))
})

const trendMonths = computed(() => {
  const set = new Set()
  for (const row of normalizedMonthlyTrend.value) {
    if (row.month) set.add(row.month)
  }
  return Array.from(set).sort()
})

const monthlyTrendBarOption = computed(() => {
  const reduced = prefersReducedMotion()
  const months = trendMonths.value
  const cellMap = new Map()
  const monthMeta = new Map()

  for (const row of normalizedMonthlyTrend.value) {
    cellMap.set(`${row.month}__${row.leave_type}`, row)
    const agg = monthMeta.get(row.month) || { totalCount: 0, totalHours: 0, overdueCount: 0 }
    agg.totalCount += row.leave_count
    agg.totalHours += row.total_hours
    agg.overdueCount += row.overdue_count
    monthMeta.set(row.month, agg)
  }

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 620,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 320,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.05)' } },
      formatter: (items) => {
        const list = Array.isArray(items) ? items : [items]
        const first = list[0]
        if (!first?.axisValue) return ''
        const month = first.axisValue
        const meta = monthMeta.get(month) || { totalCount: 0, totalHours: 0, overdueCount: 0 }
        const lines = list
          .filter((item) => Number(item.value) > 0)
          .map(
            (item) =>
              `<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:3px"><span style="display:inline-flex;align-items:center;gap:6px;color:${SZU_PALETTE.inkSecondary}"><span style="display:inline-block;width:8px;height:8px;background:${item.color}"></span>${escHtml(item.seriesName)}</span><strong style="font-family:'JetBrains Mono',Consolas,monospace;color:${SZU_PALETTE.inkPrimary}">${item.value} 单</strong></div>`,
          )
          .join('')
        const overdueLine =
          meta.overdueCount > 0
            ? `<div style="margin-top:4px;color:${SZU_PALETTE.danger};font-weight:600;font-size:11.5px">含逾期未销假 ${meta.overdueCount} 单</div>`
            : ''
        const hoursVal = Math.round(meta.totalHours * 10) / 10
        return `<div style="font-weight:700;color:${SZU_PALETTE.inkPrimary};margin-bottom:4px">${escHtml(month)} 月度请假汇总</div><div style="font-size:11.5px;color:${SZU_PALETTE.inkMuted};font-family:'JetBrains Mono',Consolas,monospace;margin-bottom:4px">共 ${meta.totalCount} 单 · 累计 ${hoursVal} 小时</div>${lines}${overdueLine}<div style="color:${SZU_PALETTE.inkMuted};font-size:11.5px;margin-top:5px">点击柱段按月份与类型下钻</div>`
      },
    },
    legend: {
      top: 0,
      right: 4,
      icon: 'rect',
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 14,
      textStyle: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: 12,
      },
    },
    grid: { top: 34, right: 16, bottom: 26, left: 36, containLabel: true },
    xAxis: {
      type: 'category',
      data: months,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: SZU_PALETTE.hairline } },
      axisLabel: {
        color: SZU_PALETTE.inkSecondary,
        fontSize: 11.5,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
      },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 3,
      axisLabel: {
        color: SZU_PALETTE.inkMuted,
        fontSize: 11.5,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
      },
      splitLine: { lineStyle: { color: SZU_PALETTE.borderSubtle, type: 'dashed' } },
    },
    series: TREND_TYPE_SERIES.map((spec) => ({
      id: spec.key,
      name: spec.name,
      type: 'bar',
      stack: 'leave_month',
      barMaxWidth: 30,
      cursor: 'pointer',
      itemStyle: { color: spec.color },
      emphasis: {
        focus: 'series',
        itemStyle: {
          shadowBlur: 10,
          shadowColor: 'rgba(18, 33, 56, 0.18)',
        },
      },
      data: months.map((month) => {
        const entry = cellMap.get(`${month}__${spec.key}`)
        const isSelected = props.activeMonth === month && props.activeLeaveType === spec.key
        return {
          value: entry ? entry.leave_count : 0,
          leaveType: spec.key,
          month,
          itemStyle: isSelected
            ? { color: spec.color, borderColor: SZU_PALETTE.inkPrimary, borderWidth: 1.5 }
            : { color: spec.color },
        }
      }),
    })),
  }
})

function handlePieClick(params) {
  if (!params || params.name === '__EMPTY__') return
  const clickedType = params.data?.typeKey
  if (!clickedType) return
  const nextType = props.activeLeaveType === clickedType ? 'ALL' : clickedType
  emit('filter-select', {
    leaveType: nextType,
    overdueOnly: false,
  })
}

function handleFlowClick(params) {
  const statusKey = params?.data?.statusKey
  if (!statusKey) return
  const nextStatus = !props.activeOverdueOnly && props.activeStatus === statusKey ? 'ALL' : statusKey
  emit('filter-select', {
    status: nextStatus,
    overdueOnly: false,
  })
}

function handleTrendClick(params) {
  const clickedType = params?.data?.leaveType || params?.seriesId
  const clickedMonth = params?.data?.month || params?.name
  if (!clickedType && !clickedMonth) return
  const isSame =
    props.activeLeaveType === clickedType &&
    (!clickedMonth || props.activeMonth === clickedMonth)
  emit('filter-select', {
    leaveType: isSame ? 'ALL' : clickedType || 'ALL',
    month: isSame ? '' : clickedMonth || '',
    overdueOnly: false,
  })
}

function selectKpiFilter(payload) {
  emit('filter-select', payload)
}

function getTileDelayStyle(index, stepMs = 44, maxMs = 220) {
  return { '--tile-delay': `${getCappedStaggerMs(index, stepMs, maxMs)}ms` }
}
</script>

<template>
  <section
    v-if="!isTeacher"
    class="student-leave-hero clip-reveal"
    style="--i: 1"
    aria-label="个人请假与销假流程指引"
  >
    <div class="hero-workflow-panel">
      <div class="hero-workflow-head">
        <h2 class="hero-workflow-title">请假与返校销假流程</h2>
        <span class="guide-sub-hint">关联班级活动获批后，考勤结算自动记为公假免签</span>
      </div>

      <div class="leave-steps-flow">
        <div class="leave-step-card banner-stagger-tile" :style="getTileDelayStyle(0, 42, 220)" title="步骤 01：提交外出申请">
          <span class="step-num tabular-nums">01</span>
          <div class="step-copy">
            <strong class="step-title">已提交申请</strong>
            <span class="step-desc">填写外出时段、去向与证明材料</span>
          </div>
        </div>

        <div class="leave-step-card banner-stagger-tile" :style="getTileDelayStyle(1, 42, 220)" title="步骤 02：教师批复审核">
          <span class="step-num tabular-nums">02</span>
          <div class="step-copy">
            <strong class="step-title">教师批复</strong>
            <span class="step-desc">辅导员或班主任审核通过</span>
          </div>
        </div>

        <div class="leave-step-card banner-stagger-tile" :style="getTileDelayStyle(2, 42, 220)" title="步骤 03：准假外出与免签联动">
          <span class="step-num tabular-nums">03</span>
          <div class="step-copy">
            <strong class="step-title">准假外出</strong>
            <span class="step-desc">关联活动自动计为公假免签</span>
          </div>
        </div>

        <div class="leave-step-card banner-stagger-tile" :style="getTileDelayStyle(3, 42, 220)" title="步骤 04：返校销假归队">
          <span class="step-num tabular-nums">04</span>
          <div class="step-copy">
            <strong class="step-title">返校销假</strong>
            <span class="step-desc">返校后填写说明完成归队</span>
          </div>
        </div>
      </div>
    </div>

    <div class="hero-summary-panel">
      <div class="personal-stat-top">
        <span class="personal-label" :title="`${myDisplayName} · 个人请假概览`">{{ myDisplayName }} · 个人请假概览</span>
        <div class="personal-counters">
          <button
            type="button"
            class="counter-cell is-brass banner-stagger-tile"
            :class="{ 'is-selected': !activeOverdueOnly && activeStatus === 'PENDING' }"
            :style="getTileDelayStyle(0, 46, 200)"
            :aria-pressed="!activeOverdueOnly && activeStatus === 'PENDING'"
            @click="selectKpiFilter({ status: activeStatus === 'PENDING' && !activeOverdueOnly ? 'ALL' : 'PENDING', overdueOnly: false })"
          >
            <strong class="counter-val tabular-nums">{{ animPendingCount }}</strong>
            <span class="counter-cap">待批复</span>
          </button>
          <button
            type="button"
            class="counter-cell is-navy banner-stagger-tile"
            :class="{ 'is-selected': !activeOverdueOnly && activeStatus === 'APPROVED' }"
            :style="getTileDelayStyle(1, 46, 200)"
            :aria-pressed="!activeOverdueOnly && activeStatus === 'APPROVED'"
            @click="selectKpiFilter({ status: activeStatus === 'APPROVED' && !activeOverdueOnly ? 'ALL' : 'APPROVED', overdueOnly: false })"
          >
            <strong class="counter-val tabular-nums">{{ animApprovedOnlyCount }}</strong>
            <span class="counter-cap">待销假</span>
          </button>
          <button
            type="button"
            class="counter-cell is-sage banner-stagger-tile"
            :class="{ 'is-selected': !activeOverdueOnly && activeStatus === 'REPORTED_BACK' }"
            :style="getTileDelayStyle(2, 46, 200)"
            :aria-pressed="!activeOverdueOnly && activeStatus === 'REPORTED_BACK'"
            @click="selectKpiFilter({ status: activeStatus === 'REPORTED_BACK' && !activeOverdueOnly ? 'ALL' : 'REPORTED_BACK', overdueOnly: false })"
          >
            <strong class="counter-val tabular-nums">{{ animReportedBackCount }}</strong>
            <span class="counter-cap">已销假</span>
          </button>
        </div>

        <button
          v-if="overdueCount > 0"
          type="button"
          class="student-overdue-strip banner-stagger-tile"
          :class="{ 'is-active': activeOverdueOnly }"
          :style="getTileDelayStyle(3, 46, 220)"
          :aria-pressed="activeOverdueOnly"
          @click="selectKpiFilter({ overdueOnly: !activeOverdueOnly, status: activeOverdueOnly ? 'ALL' : undefined })"
        >
          <AlertTriangle :size="14" aria-hidden="true" />
          <span class="tabular-nums">您有 {{ animOverdueCount }} 条请假已逾期未销假，点击查看并办理</span>
        </button>
      </div>

      <button type="button" class="ed-btn ed-btn--outline hero-apply-btn" @click="emit('apply')">
        <Plus :size="16" aria-hidden="true" />
        <span>提交请假申请</span>
      </button>
    </div>
  </section>

  <section
    v-else
    class="hairline-grid leave-charts-grid clip-reveal"
    style="--i: 1"
    aria-label="班级请假审批与销假统计"
  >
    <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--navy">
      <div class="chart-panel-head">
        <div class="chart-title-wrap">
          <h2 class="chart-panel-title">请假类型分布</h2>
          <span class="chart-panel-sub mono-meta">点击扇区下钻筛选</span>
        </div>
        <span class="mono-meta text-secondary tabular-nums chart-head-meta">共 {{ animTotalLeaves }} 单</span>
      </div>
      <EChartCanvas
        :option="leaveTypePieOption"
        height="195px"
        aria-label="请假类型分布环形图"
        @chart-click="handlePieClick"
      />
    </div>

    <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--wine">
      <div class="chart-panel-head">
        <div class="chart-title-wrap">
          <h2 class="chart-panel-title">审批与销假进度</h2>
          <span class="chart-panel-sub mono-meta">点击柱条或指标联动</span>
        </div>
        <span class="mono-meta text-jade chart-head-meta">考勤免签联动已开启</span>
      </div>
      <div class="flow-panel-body">
        <div class="flow-chart-col">
          <EChartCanvas
            :option="leaveFlowBarOption"
            height="195px"
            aria-label="审批与销假流程进度柱状图"
            @chart-click="handleFlowClick"
          />
        </div>
        <aside class="flow-kpis" aria-label="请假联动关键指标">
          <button
            type="button"
            class="flow-kpi-item is-brass-kpi banner-stagger-tile"
            :class="{ 'is-selected': !activeOverdueOnly && activeStatus === 'PENDING' }"
            :style="getTileDelayStyle(0, 48, 220)"
            :aria-pressed="!activeOverdueOnly && activeStatus === 'PENDING'"
            @click="selectKpiFilter({ status: activeStatus === 'PENDING' && !activeOverdueOnly ? 'ALL' : 'PENDING', overdueOnly: false })"
          >
            <span class="kpi-label">待我审批</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-brass tabular-nums">{{ animPendingCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </button>

          <button
            v-if="overdueCount > 0"
            type="button"
            class="flow-kpi-item is-danger-kpi banner-stagger-tile"
            :class="{ 'is-selected': activeOverdueOnly }"
            :style="getTileDelayStyle(1, 48, 220)"
            :aria-pressed="activeOverdueOnly"
            @click="selectKpiFilter({ overdueOnly: !activeOverdueOnly, status: activeOverdueOnly ? 'ALL' : undefined })"
          >
            <span class="kpi-label">逾期未销假</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-danger tabular-nums">{{ animOverdueCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </button>

          <button
            v-else
            type="button"
            class="flow-kpi-item is-navy-kpi banner-stagger-tile"
            :class="{ 'is-selected': !activeOverdueOnly && activeStatus === 'APPROVED' }"
            :style="getTileDelayStyle(1, 48, 220)"
            :aria-pressed="!activeOverdueOnly && activeStatus === 'APPROVED'"
            @click="selectKpiFilter({ status: activeStatus === 'APPROVED' && !activeOverdueOnly ? 'ALL' : 'APPROVED', overdueOnly: false })"
          >
            <span class="kpi-label">外出未销假</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-tech tabular-nums">{{ animApprovedOnlyCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </button>

          <div
            class="flow-kpi-item is-sage-kpi is-static banner-stagger-tile"
            :style="getTileDelayStyle(2, 48, 220)"
          >
            <span class="kpi-label">关联活动免签</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-jade tabular-nums">{{ animLinkedExemptionCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </div>
        </aside>
      </div>
    </div>

    <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--navy trend-panel-span">
      <div class="chart-panel-head">
        <div class="chart-title-wrap">
          <h2 class="chart-panel-title">月度请假趋势</h2>
          <span class="chart-panel-sub mono-meta">近 12 个月按类型堆叠 · 点击柱段下钻</span>
        </div>
        <span v-if="activeMonth" class="mono-meta text-accent tabular-nums chart-head-meta">
          当前下钻：{{ activeMonth }}
        </span>
        <span v-else class="mono-meta text-secondary tabular-nums chart-head-meta">
          共 {{ trendMonths.length }} 个活跃月份
        </span>
      </div>

      <EChartCanvas
        v-if="trendMonths.length > 0"
        :option="monthlyTrendBarOption"
        height="210px"
        aria-label="月度请假趋势堆叠柱状图"
        @chart-click="handleTrendClick"
      />
      <div v-else class="trend-empty-placeholder">
        <span class="mono-meta text-muted">近 12 个月暂无月度请假趋势数据</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.student-leave-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(270px, 0.55fr);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
}

.hero-workflow-panel {
  padding: 20px 24px;
  border-top: 2px solid var(--tech-blue);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
  min-width: 0;
}

.hero-workflow-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 14px;
  flex-wrap: wrap;
}

.hero-workflow-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.35;
}

.guide-sub-hint {
  font-size: 13px;
  color: var(--ink-secondary);
}

.leave-steps-flow {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.leave-step-card {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 13px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  min-width: 0;
  overflow: hidden;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 200ms var(--ease-editorial),
    transform 200ms var(--ease-editorial);
}

.leave-step-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--tech-blue) 0%, var(--tech-blue-bright) 100%);
  transform: scaleX(0);
  transform-origin: left center;
  transition: transform 240ms var(--ease-editorial);
}

.banner-stagger-tile {
  animation: bannerTileReveal 280ms var(--ease-out-expo) both;
  animation-delay: var(--tile-delay, 0ms);
}

@keyframes bannerTileReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.leave-step-card:hover {
  background-color: var(--surface-card);
  border-color: var(--border-brand-navy);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
  transform: translate3d(0, -2px, 0);
}

.leave-step-card:hover::before {
  transform: scaleX(1);
}

.step-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 22px;
  padding: 0 4px;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  line-height: 1;
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  flex-shrink: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial);
}

.leave-step-card:hover .step-num {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.step-copy {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.step-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink-primary);
  white-space: nowrap;
  transition: color 180ms var(--ease-editorial);
}

.leave-step-card:hover .step-title {
  color: var(--tech-blue);
}

.step-desc {
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--ink-secondary);
}

.hero-summary-panel {
  padding: 20px 22px;
  border-top: 2px solid var(--accent);
  border-left: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  min-width: 0;
}

.personal-stat-top {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.personal-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  overflow-wrap: break-word;
}

.personal-counters {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.counter-cell {
  --tile-accent: var(--border-strong);
  position: relative;
  padding: 9px 10px 8px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-subtle);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 0;
  cursor: pointer;
  overflow: hidden;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.counter-cell::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -1px;
  right: -1px;
  height: 2px;
  background-color: var(--tile-accent);
  transform: scaleX(0.32);
  transform-origin: left center;
  transition: transform 240ms var(--ease-out-expo);
}

.counter-cell::after {
  content: '';
  position: absolute;
  top: 5px;
  right: 5px;
  width: 5px;
  height: 5px;
  background-color: var(--tile-accent);
  opacity: 0;
  transform: scale(0.4);
  transition:
    opacity 180ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.counter-cell:hover {
  transform: translate3d(0, -2px, 0);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.counter-cell:hover::before,
.counter-cell.is-selected::before {
  transform: scaleX(1);
}

.counter-cell.is-selected {
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--tile-accent),
    var(--shadow-sm);
}

.counter-cell.is-selected::after {
  opacity: 1;
  transform: scale(1);
}

.counter-cell:active {
  transform: translate3d(0, 0, 0) scale(0.98);
  box-shadow: var(--shadow-inset-press);
}

.counter-cell.is-brass {
  --tile-accent: var(--brass);
}

.counter-cell.is-brass:hover,
.counter-cell.is-brass.is-selected {
  background-color: var(--brass-soft);
  border-color: var(--brass);
}

.counter-cell.is-brass.is-selected .counter-val,
.counter-cell.is-brass.is-selected .counter-cap {
  color: var(--brass);
}

.counter-cell.is-navy {
  --tile-accent: var(--tech-blue);
}

.counter-cell.is-navy:hover,
.counter-cell.is-navy.is-selected {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
}

.counter-cell.is-navy.is-selected .counter-val,
.counter-cell.is-navy.is-selected .counter-cap {
  color: var(--tech-blue);
}

.counter-cell.is-sage {
  --tile-accent: var(--jade);
}

.counter-cell.is-sage:hover,
.counter-cell.is-sage.is-selected {
  background-color: var(--jade-soft);
  border-color: var(--jade);
}

.counter-cell.is-sage.is-selected .counter-val,
.counter-cell.is-sage.is-selected .counter-cap {
  color: var(--jade);
}

.counter-val {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink-primary);
  white-space: nowrap;
}

.counter-cap {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.student-overdue-strip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 10px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  box-shadow: var(--shadow-inset-top);
  color: var(--danger);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  text-align: left;
  cursor: pointer;
  transition:
    transform 160ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.student-overdue-strip:hover,
.student-overdue-strip.is-active {
  background-color: var(--danger);
  border-color: var(--danger);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
}

.student-overdue-strip:active {
  transform: scale(0.988);
  box-shadow: var(--shadow-inset-press);
}

.student-overdue-strip svg {
  flex-shrink: 0;
}

.hero-apply-btn {
  width: 100%;
  justify-content: center;
  flex-shrink: 0;
}

.leave-charts-grid {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
}

.trend-panel-span {
  grid-column: 1 / -1;
}

.trend-empty-placeholder {
  height: 140px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: var(--bg-canvas);
  border: 1px dashed var(--border-default);
}

.chart-title-wrap {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.chart-head-meta {
  white-space: nowrap;
  flex-shrink: 0;
}

.flow-panel-body {
  display: flex;
  align-items: stretch;
  gap: 16px;
  min-width: 0;
}

.flow-chart-col {
  flex: 1 1 auto;
  min-width: 0;
}

.flow-kpis {
  width: 148px;
  flex-shrink: 0;
  padding-left: 16px;
  border-left: 1px solid var(--border-default);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
}

.flow-kpi-item {
  --tile-accent: var(--border-strong);
  position: relative;
  width: 100%;
  text-align: left;
  padding: 8px 10px 7px;
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-subtle);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  background-color: var(--bg-canvas);
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  cursor: pointer;
  overflow: hidden;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.flow-kpi-item::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -1px;
  right: -1px;
  height: 2px;
  background-color: var(--tile-accent);
  transform: scaleX(0.36);
  transform-origin: left center;
  transition: transform 240ms var(--ease-out-expo);
}

.flow-kpi-item::after {
  content: '';
  position: absolute;
  top: 6px;
  right: 7px;
  width: 5px;
  height: 5px;
  background-color: var(--tile-accent);
  opacity: 0;
  transform: scale(0.4);
  transition:
    opacity 180ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.flow-kpi-item.is-static {
  cursor: default;
}

.flow-kpi-item.is-static::before {
  transform: scaleX(1);
}

.flow-kpi-item:not(.is-static):hover {
  transform: translate3d(0, -2px, 0);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.flow-kpi-item:not(.is-static):hover::before,
.flow-kpi-item.is-selected::before {
  transform: scaleX(1);
}

.flow-kpi-item.is-selected {
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--tile-accent),
    var(--shadow-sm);
}

.flow-kpi-item.is-selected::after {
  opacity: 1;
  transform: scale(1);
}

.flow-kpi-item:not(.is-static):active {
  transform: translate3d(0, 0, 0) scale(0.98);
  box-shadow: var(--shadow-inset-press);
}

.flow-kpi-item .kpi-label {
  white-space: nowrap;
  flex-shrink: 0;
}

.flow-kpi-item.is-brass-kpi {
  --tile-accent: var(--brass);
  background-color: var(--brass-soft);
  border-color: var(--brass-border);
}

.flow-kpi-item.is-brass-kpi:hover,
.flow-kpi-item.is-brass-kpi.is-selected {
  border-color: var(--brass);
}

.flow-kpi-item.is-navy-kpi {
  --tile-accent: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
}

.flow-kpi-item.is-navy-kpi:hover,
.flow-kpi-item.is-navy-kpi.is-selected {
  border-color: var(--tech-blue);
}

.flow-kpi-item.is-danger-kpi {
  --tile-accent: var(--danger);
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
}

.flow-kpi-item.is-danger-kpi:hover,
.flow-kpi-item.is-danger-kpi.is-selected {
  border-color: var(--danger);
}

.flow-kpi-item.is-sage-kpi {
  --tile-accent: var(--jade);
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
}

.flow-kpi-val-row {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  white-space: nowrap;
  flex-shrink: 0;
}

.flow-kpi-num {
  font-size: 20px;
  font-weight: 600;
  white-space: nowrap;
}

.text-danger {
  color: var(--danger);
}

@media (max-width: 1080px) {
  .student-leave-hero,
  .leave-charts-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .hero-summary-panel {
    border-left: none;
    border-top: 1px solid var(--border-default);
  }

  .leave-steps-flow {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .flow-panel-body {
    flex-direction: column;
  }

  .flow-kpis {
    width: 100%;
    padding-left: 0;
    padding-top: 12px;
    border-left: none;
    border-top: 1px solid var(--border-default);
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 520px) {
  .leave-steps-flow,
  .flow-kpis {
    grid-template-columns: 1fr;
  }

  .hero-workflow-panel,
  .hero-summary-panel {
    padding-left: 14px;
    padding-right: 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .banner-stagger-tile {
    animation: none;
  }

  .leave-step-card,
  .leave-step-card::before,
  .step-num,
  .step-title,
  .counter-cell,
  .counter-cell::before,
  .counter-cell::after,
  .student-overdue-strip,
  .flow-kpi-item,
  .flow-kpi-item::before,
  .flow-kpi-item::after {
    transition-duration: 0.01ms !important;
  }

  .leave-step-card:hover,
  .counter-cell:hover,
  .counter-cell:active,
  .student-overdue-strip:active,
  .flow-kpi-item:hover,
  .flow-kpi-item:active {
    transform: none;
  }
}
</style>
