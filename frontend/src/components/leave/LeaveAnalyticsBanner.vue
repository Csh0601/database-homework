<script setup>
import { computed } from 'vue'
import { Plus } from 'lucide-vue-next'
import { prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { SZU_PALETTE } from '../../utils/themePalette'
import EChartCanvas from '../ui/EChartCanvas.vue'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  isTeacher: { type: Boolean, default: false },
  myDisplayName: { type: String, default: '' },
  leaves: { type: Array, default: () => [] },
  pendingCount: { type: Number, default: 0 },
  approvedOnlyCount: { type: Number, default: 0 },
  reportedBackCount: { type: Number, default: 0 },
  rejectedCount: { type: Number, default: 0 },
  linkedExemptionCount: { type: Number, default: 0 },
})

const emit = defineEmits(['apply'])

const animTotalLeaves = useCountUp(() => props.leaves.length, { duration: 460 })
const animPendingCount = useCountUp(() => props.pendingCount, { duration: 480 })
const animApprovedOnlyCount = useCountUp(() => props.approvedOnlyCount, { duration: 480 })
const animReportedBackCount = useCountUp(() => props.reportedBackCount, { duration: 480 })
const animLinkedExemptionCount = useCountUp(() => props.linkedExemptionCount, { duration: 480 })

const escHtml = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

const PAPER_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: 'rgba(255, 255, 255, 0.92)',
  borderColor: 'rgba(24, 47, 83, 0.16)',
  borderWidth: 1,
  padding: [10, 14],
  textStyle: {
    color: SZU_PALETTE.inkPrimary,
    fontSize: 12,
    fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, sans-serif",
  },
  extraCssText:
    'backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); border-radius: 2px; box-shadow: 0 8px 24px -6px rgba(18, 33, 56, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.85);',
})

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

function buildDonutCenterLabel(total) {
  return {
    show: true,
    position: 'center',
    formatter: () => `{num|${total}}\n{cap|请假总单}`,
    rich: {
      num: {
        fontFamily: 'Newsreader, Georgia, serif',
        fontSize: 22,
        fontWeight: 600,
        color: SZU_PALETTE.inkPrimary,
        lineHeight: 24,
      },
      cap: {
        fontFamily: 'JetBrains Mono, Consolas, monospace',
        fontSize: 11,
        color: SZU_PALETTE.inkMuted,
        lineHeight: 16,
      },
    },
  }
}

const leaveTypePieOption = computed(() => {
  const total = props.leaves.length
  const reduced = prefersReducedMotion()
  const rawItems = [
    {
      key: 'COMPETITION',
      name: '学科竞赛/公假',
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

  const countMap = Object.fromEntries(rawItems.map((d) => [d.name, d.value]))
  const toneMap = Object.fromEntries(rawItems.map((d) => [d.name, d.tone]))
  const firstActiveIdx = rawItems.findIndex((d) => d.value > 0)

  const seriesData =
    total === 0
      ? [
          ...rawItems.map((d) => ({
            name: d.name,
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
            label: buildDonutCenterLabel(0),
          },
        ]
      : rawItems.map((d, idx) => ({
          name: d.name,
          value: d.value,
          itemStyle: {
            color: d.fill,
            borderColor: SZU_PALETTE.elevatedBg,
            borderWidth: 2,
            borderRadius: 3,
          },
          label: idx === firstActiveIdx ? buildDonutCenterLabel(total) : { show: false },
        }))

  return {
    backgroundColor: 'transparent',
    animation: !reduced,
    animationDuration: reduced ? 0 : 640,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 360,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'item',
      formatter: (params) => {
        if (params.name === '__EMPTY__') return ''
        const pct = total > 0 ? Math.round((Number(params.value) / total) * 100) : 0
        const tone = toneMap[params.name] || SZU_PALETTE.inkPrimary
        return `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:3px">${escHtml(params.name)}</div><div style="color:${SZU_PALETTE.inkSecondary};font-family:'JetBrains Mono',Consolas,monospace">累计 <strong style="color:${tone};margin-left:3px">${params.value} 单</strong>（${pct}%）</div>`
      },
    },
    legend: {
      orient: 'vertical',
      left: '48%',
      top: 'middle',
      icon: 'rect',
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 12,
      selectedMode: false,
      data: rawItems.map((d) => d.name),
      formatter: (name) => {
        const val = countMap[name] ?? 0
        const pct = total > 0 ? Math.round((val / total) * 100) : 0
        return `{name|${name}}  {num|${val} 单 (${pct}%)}`
      },
      textStyle: {
        rich: {
          name: { fontSize: 12, color: SZU_PALETTE.inkSecondary, width: 82 },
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
        radius: ['52%', '78%'],
        center: ['25%', '50%'],
        padAngle: total > 0 ? 2 : 0,
        animationType: 'expansion',
        avoidLabelOverlap: false,
        emphasis: {
          scale: total > 0,
          scaleSize: 6,
          label: { show: false },
          itemStyle: {
            shadowBlur: 14,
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
      name: '待我审批',
      value: props.pendingCount,
      tone: SZU_PALETTE.szuGold,
      fill: makeVerticalGradient('#B5945B', SZU_PALETTE.szuGold, '#6E5322'),
    },
    {
      name: '外出未销假',
      value: props.approvedOnlyCount,
      tone: SZU_PALETTE.aiBlue,
      fill: makeVerticalGradient('#335A8E', SZU_PALETTE.aiBlue, '#12243F'),
    },
    {
      name: '已销假归档',
      value: props.reportedBackCount,
      tone: SZU_PALETTE.aiCyan,
      fill: makeVerticalGradient('#2E8570', SZU_PALETTE.aiCyan, '#175244'),
    },
    {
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
    animationDuration: reduced ? 0 : 620,
    animationEasing: 'cubicOut',
    animationDurationUpdate: reduced ? 0 : 360,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.05)' } },
      formatter: (list) => {
        const item = Array.isArray(list) ? list[0] : list
        if (!item) return ''
        const tone = toneMap[item.name] || SZU_PALETTE.inkPrimary
        return `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:3px">${escHtml(item.name)}</div><div style="color:${SZU_PALETTE.inkSecondary};font-family:'JetBrains Mono',Consolas,monospace">当前进度 <strong style="color:${tone};margin-left:4px">${item.value} 单</strong></div>`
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
        fontSize: 11,
        fontFamily: 'JetBrains Mono, Consolas, monospace',
      },
      splitLine: { lineStyle: { color: SZU_PALETTE.borderSubtle, type: 'dashed' } },
    },
    series: [
      {
        name: '流程单数',
        type: 'bar',
        barMaxWidth: 28,
        animationDelay: (idx) => (reduced ? 0 : idx * 75),
        showBackground: true,
        backgroundStyle: { color: 'rgba(24, 47, 83, 0.045)', borderRadius: [4, 4, 0, 0] },
        emphasis: {
          focus: 'series',
          itemStyle: {
            shadowBlur: 12,
            shadowColor: 'rgba(24, 47, 83, 0.16)',
            shadowOffsetY: -2,
          },
        },
        data: flowItems.map((d) => ({
          value: d.value,
          itemStyle: { color: d.fill, borderRadius: [4, 4, 0, 0] },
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
</script>

<template>
  <section
    v-if="!isTeacher"
    class="student-leave-hero clip-reveal"
    style="--i: 1"
    aria-label="个人请假与销假流程指引"
  >
    <div class="hero-workflow-panel">
      <div class="hero-guide-kicker">
        <StatusBadge tone="tech" label="请假 · 考勤联动说明" />
        <span class="guide-sub-hint">关联班级活动获批后，考勤结算自动记为公假免签</span>
      </div>

      <div class="leave-steps-flow">
        <div class="leave-step-card" title="步骤 01：提交外出申请">
          <span class="step-num tabular-nums">01</span>
          <div class="step-copy">
            <strong class="step-title">已提交申请</strong>
            <span class="step-desc">填写外出时段、去向与证明材料</span>
          </div>
        </div>

        <div class="leave-step-card" title="步骤 02：教师批复审核">
          <span class="step-num tabular-nums">02</span>
          <div class="step-copy">
            <strong class="step-title">教师批复</strong>
            <span class="step-desc">辅导员或班主任审核通过</span>
          </div>
        </div>

        <div class="leave-step-card" title="步骤 03：准假外出与免签联动">
          <span class="step-num tabular-nums">03</span>
          <div class="step-copy">
            <strong class="step-title">准假外出</strong>
            <span class="step-desc">关联活动自动计为公假免签</span>
          </div>
        </div>

        <div class="leave-step-card" title="步骤 04：返校销假归队">
          <span class="step-num tabular-nums">04</span>
          <div class="step-copy">
            <strong class="step-title">返校销假</strong>
            <span class="step-desc">返校后点击确认完成归队</span>
          </div>
        </div>
      </div>
    </div>

    <div class="hero-summary-panel">
      <div class="personal-stat-top">
        <span class="personal-label" :title="`${myDisplayName} · 个人请假概览`">{{ myDisplayName }} · 个人请假概览</span>
        <div class="personal-counters">
          <div class="counter-cell is-brass">
            <strong class="counter-val tabular-nums">{{ animPendingCount }}</strong>
            <span class="counter-cap">待批复</span>
          </div>
          <div class="counter-cell is-navy">
            <strong class="counter-val tabular-nums">{{ animApprovedOnlyCount }}</strong>
            <span class="counter-cap">待销假</span>
          </div>
          <div class="counter-cell is-sage">
            <strong class="counter-val tabular-nums">{{ animReportedBackCount }}</strong>
            <span class="counter-cap">已销假</span>
          </div>
        </div>
      </div>

      <button type="button" class="ed-btn ed-btn--accent hero-apply-btn" @click="emit('apply')">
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
          <span class="chart-panel-sub mono-meta">当前班级统计</span>
        </div>
        <span class="mono-meta text-secondary tabular-nums chart-head-meta">共 {{ animTotalLeaves }} 单</span>
      </div>
      <EChartCanvas :option="leaveTypePieOption" height="195px" aria-label="请假类型分布环形图" />
    </div>

    <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--wine">
      <div class="chart-panel-head">
        <div class="chart-title-wrap">
          <h2 class="chart-panel-title">审批与销假进度</h2>
          <span class="chart-panel-sub mono-meta">实时督导指标</span>
        </div>
        <span class="mono-meta text-jade chart-head-meta">考勤免签联动已开启</span>
      </div>
      <div class="flow-panel-body">
        <div class="flow-chart-col">
          <EChartCanvas :option="leaveFlowBarOption" height="195px" aria-label="审批与销假流程进度柱状图" />
        </div>
        <aside class="flow-kpis" aria-label="请假联动关键指标">
          <div class="flow-kpi-item is-brass-kpi">
            <span class="kpi-label">待我审批</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-brass tabular-nums">{{ animPendingCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </div>
          <div class="flow-kpi-item is-navy-kpi">
            <span class="kpi-label">外出未销假</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-tech tabular-nums">{{ animApprovedOnlyCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </div>
          <div class="flow-kpi-item is-sage-kpi">
            <span class="kpi-label">关联活动免签</span>
            <div class="flow-kpi-val-row">
              <strong class="display-num flow-kpi-num text-jade tabular-nums">{{ animLinkedExemptionCount }}</strong>
              <span class="mono-meta text-muted">单</span>
            </div>
          </div>
        </aside>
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
  box-shadow: var(--shadow-xs);
  min-width: 0;
}

.hero-workflow-panel {
  padding: 20px 24px;
  border-top: 3px solid var(--tech-blue);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
  min-width: 0;
}

.hero-guide-kicker {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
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

.leave-step-card:hover {
  background-color: var(--surface-card);
  border-color: var(--border-brand-navy);
  box-shadow: var(--shadow-sm);
  transform: translateY(-2px);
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
  border-top: 3px solid var(--accent);
  border-left: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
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
  padding: 8px 10px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-strong);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.counter-cell:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-xs);
}

.counter-cell.is-brass {
  border-top-color: var(--brass);
}

.counter-cell.is-brass:hover {
  background-color: var(--brass-soft);
  border-color: var(--brass-border);
  border-top-color: var(--brass);
}

.counter-cell.is-navy {
  border-top-color: var(--tech-blue);
}

.counter-cell.is-navy:hover {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
  border-top-color: var(--tech-blue);
}

.counter-cell.is-sage {
  border-top-color: var(--jade);
}

.counter-cell.is-sage:hover {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
  border-top-color: var(--jade);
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

.hero-apply-btn {
  width: 100%;
  justify-content: center;
  flex-shrink: 0;
}

.leave-charts-grid {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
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
  padding: 7px 10px;
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-strong);
  background-color: var(--bg-canvas);
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.flow-kpi-item:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-xs);
}

.flow-kpi-item .kpi-label {
  white-space: nowrap;
  flex-shrink: 0;
}

.flow-kpi-item.is-brass-kpi {
  background-color: var(--brass-soft);
  border-color: var(--brass-border);
  border-top-color: var(--brass);
}

.flow-kpi-item.is-brass-kpi:hover {
  border-color: var(--brass);
}

.flow-kpi-item.is-navy-kpi {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
  border-top-color: var(--tech-blue);
}

.flow-kpi-item.is-navy-kpi:hover {
  border-color: var(--tech-blue);
}

.flow-kpi-item.is-sage-kpi {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
  border-top-color: var(--jade);
}

.flow-kpi-item.is-sage-kpi:hover {
  border-color: var(--jade);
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
  .leave-step-card,
  .leave-step-card::before,
  .step-num,
  .step-title,
  .counter-cell,
  .flow-kpi-item {
    transition-duration: 0.01ms !important;
  }

  .leave-step-card:hover,
  .counter-cell:hover,
  .flow-kpi-item:hover {
    transform: none;
  }
}
</style>
