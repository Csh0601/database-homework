<script setup>
import { ref, computed, watch } from 'vue'
import { getCappedStaggerMs } from '../../composables/useMotion'
import { formatMoneyCompact } from '../../utils/format'

const svgUid = `iso-sky-${Math.random().toString(36).slice(2, 8)}`

const props = defineProps({
  timeline: { type: Array, default: () => [] },
  activeMonth: { type: String, default: '' },
  hideFinance: { type: Boolean, default: false },
})

const emit = defineEmits(['select-month'])

const EX_X = 0.899
const EX_Y = 0.219
const EY_X = -0.438
const EY_Y = 0.449
const EZ_Y = -0.866

const ALL_DIMENSIONS = [
  {
    key: 'announcement',
    label: '治理公告',
    unit: '篇',
    top: '#5B82B8',
    topHover: '#7B9EC9',
    left: '#284B7E',
    right: '#182F53',
    ridge: '#A6BDD9',
    padStroke: 'rgba(91, 130, 184, 0.36)',
    swatch: '#284B7E',
    accentText: '#5B82B8',
  },
  {
    key: 'finance',
    label: '班费执行',
    unit: '笔',
    top: '#6BB3A0',
    topHover: '#87C4B4',
    left: '#1F6A58',
    right: '#14473B',
    ridge: '#A6D2C6',
    padStroke: 'rgba(107, 179, 160, 0.36)',
    swatch: '#1F6A58',
    accentText: '#6BB3A0',
  },
  {
    key: 'interaction',
    label: '评优互动',
    unit: '项',
    top: '#CFAF70',
    topHover: '#DEC48F',
    left: '#8A6A2F',
    right: '#5E471F',
    ridge: '#E4D0A4',
    padStroke: 'rgba(207, 175, 112, 0.36)',
    swatch: '#8A6A2F',
    accentText: '#CFAF70',
  },
  {
    key: 'activity',
    label: '活动场次',
    unit: '场',
    top: '#C85A7C',
    topHover: '#D77A97',
    left: '#7A0C35',
    right: '#510722',
    ridge: '#DFA2B4',
    padStroke: 'rgba(200, 90, 124, 0.38)',
    swatch: '#7A0C35',
    accentText: '#C85A7C',
  },
]

const activeDimensions = computed(() =>
  props.hideFinance ? ALL_DIMENSIONS.filter((d) => d.key !== 'finance') : ALL_DIMENSIONS,
)
const legendDimensions = computed(() => [...activeDimensions.value].reverse())

const hoveredCell = ref(null)
const hoveredMonth = ref('')
const hoveredDim = ref('')
const lockedDim = ref('')
const dimWaveSeq = ref(0)

const focusedDim = computed(() => hoveredDim.value || lockedDim.value)

watch(
  () => props.hideFinance,
  (hidden) => {
    if (!hidden) return
    if (hoveredDim.value === 'finance') hoveredDim.value = ''
    if (lockedDim.value === 'finance') lockedDim.value = ''
    if (hoveredCell.value?.dimKey === 'finance') hoveredCell.value = null
  },
)

function toggleDimLock(dimKey) {
  if (lockedDim.value === dimKey) {
    lockedDim.value = ''
    return
  }
  lockedDim.value = dimKey
  dimWaveSeq.value += 1
}

function project(u, v, z = 0) {
  return {
    x: +(u * EX_X + v * EY_X).toFixed(2),
    y: +(u * EX_Y + v * EY_Y + z * EZ_Y).toFixed(2),
  }
}

function pts(points) {
  return points.map((p) => `${p.x},${p.y}`).join(' ')
}

function estimateSvgTextWidth(text, fontSize = 11.5) {
  const str = String(text || '')
  let units = 0
  for (let i = 0; i < str.length; i += 1) {
    units += str.charCodeAt(i) > 255 ? 1.06 : 0.64
  }
  return +(units * fontSize).toFixed(1)
}

function formatAxisMonth(monthKey, multiYear) {
  const parts = String(monthKey || '').split('-')
  if (parts.length === 2 && /^\d{4}$/.test(parts[0])) {
    return multiYear ? `${parts[0].slice(2)}-${parts[1]}` : `${parts[1]}月`
  }
  return String(monthKey || '—')
}

const normalizedMonths = computed(() => {
  const list = Array.isArray(props.timeline) ? props.timeline : []
  const yearSet = new Set(
    list
      .map((item) => String(item?.month_key || item?.month || '').split('-')[0])
      .filter((y) => /^\d{4}$/.test(y)),
  )
  const spansMultiYear = yearSet.size > 1 || list.length > 12

  return list.map((item, idx) => {
    const monthKey = String(item?.month_key || item?.month || `M${idx + 1}`)
    const activity = Number(item?.activity_count ?? item?.activities ?? 0)
    const interaction = Number(item?.poll_count ?? item?.notice_interactions ?? item?.interaction_count ?? 0)
    const rawFinance = Number(item?.finance_events ?? item?.finance_count ?? 0)
    const finance = props.hideFinance ? 0 : rawFinance
    const announcement = Number(item?.announcement_count ?? item?.announcements ?? 0)
    const componentSum = activity + interaction + finance + announcement
    const rawTotal =
      item?.total_events != null && Number.isFinite(Number(item.total_events))
        ? Number(item.total_events)
        : componentSum
    const total = props.hideFinance
      ? Math.max(componentSum, rawTotal - Math.max(0, rawFinance))
      : rawTotal
    const hasBalance = !props.hideFinance && item?.closing_balance !== null && item?.closing_balance !== undefined
    return {
      monthKey,
      shortLabel: formatAxisMonth(monthKey, spansMultiYear),
      label: item?.label || monthKey,
      total,
      incomeAmount: props.hideFinance ? 0 : Number(item?.income_amount ?? 0),
      expenseAmount: props.hideFinance ? 0 : Number(item?.expense_amount ?? 0),
      closingBalance: hasBalance ? Number(item.closing_balance) : null,
      activityParticipants: Number(item?.activity_participants ?? 0),
      pollVotes: Number(item?.poll_votes ?? 0),
      announcementViews: Number(item?.announcement_views ?? 0),
      values: { activity, interaction, finance, announcement },
    }
  })
})

const maxMetricValue = computed(() => {
  let maxVal = 1
  for (const m of normalizedMonths.value) {
    for (const dim of activeDimensions.value) {
      const v = m.values[dim.key] || 0
      if (v > maxVal) maxVal = v
    }
  }
  return maxVal
})

const peakMonth = computed(() => {
  let best = null
  for (const m of normalizedMonths.value) {
    if (!best || m.total > best.total) best = m
  }
  return best
})

const scene = computed(() => {
  const months = normalizedMonths.value
  const dims = activeDimensions.value
  const count = months.length
  if (!count) return null

  const monthPitch =
    count <= 5
      ? 104
      : count <= 8
        ? Math.round(560 / count)
        : count <= 14
          ? Math.round(780 / count)
          : Math.max(36, Math.round(984 / count))
  const rowPitch = count <= 6 ? 44 : count <= 14 ? 38 : 34
  const towerD = count <= 6 ? 21 : count <= 14 ? 17 : 14
  const towerW = count <= 5 ? 30 : Math.max(15, Math.min(28, Math.round(monthPitch * 0.43)))
  const stripPadU = Math.min(12, Math.max(3, Math.floor((monthPitch - towerW - 4) / 2)))
  const maxZ = count <= 10 ? 104 : 92
  const minActiveZ = count <= 10 ? 22 : 19
  const zeroZ = 4.5
  const slabDepth = 10

  const uStart = count <= 10 ? -22 : -16
  const uEnd = (count - 1) * monthPitch + towerW + (count <= 10 ? 24 : 18)
  const vStart = -15
  const vEnd = (dims.length - 1) * rowPitch + towerD + 16

  const p00 = project(uStart, vStart, 0)
  const p10 = project(uEnd, vStart, 0)
  const p11 = project(uEnd, vEnd, 0)
  const p01 = project(uStart, vEnd, 0)
  const b10 = project(uEnd, vStart, -slabDepth)
  const b11 = project(uEnd, vEnd, -slabDepth)
  const b01 = project(uStart, vEnd, -slabDepth)

  const gridLines = []
  const uStep = count > 10 ? monthPitch : monthPitch / 2
  for (let u = uStart + uStep; u < uEnd; u += uStep) {
    const a = project(u, vStart, 0)
    const b = project(u, vEnd, 0)
    gridLines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y })
  }
  const vStep = rowPitch / 2
  for (let v = vStart + vStep; v < vEnd; v += vStep) {
    const a = project(uStart, v, 0)
    const b = project(uEnd, v, 0)
    gridLines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y })
  }

  const midVal = Math.max(1, Math.round(maxMetricValue.value / 2))
  const rawTicks =
    midVal < maxMetricValue.value
      ? [
          { val: midVal, z: minActiveZ + Math.pow(midVal / maxMetricValue.value, 0.82) * (maxZ - minActiveZ) },
          { val: maxMetricValue.value, z: maxZ },
        ]
      : [{ val: maxMetricValue.value, z: maxZ }]

  const elevationTicks = rawTicks.map((t) => {
    const left = project(uStart, vStart, t.z)
    const right = project(uEnd, vStart, t.z)
    return {
      val: t.val,
      x1: left.x,
      y1: left.y,
      x2: right.x,
      y2: right.y,
      labelX: left.x - 10,
      labelY: left.y + 4,
      estWidth: estimateSvgTextWidth(String(t.val), 11.5),
    }
  })

  const postBottom = project(uStart, vStart, 0)
  const postTop = project(uStart, vStart, maxZ + 8)

  const monthStrips = months.map((m, mIdx) => {
    const su0 = mIdx * monthPitch - stripPadU
    const su1 = mIdx * monthPitch + towerW + stripPadU
    const sv0 = vStart + 4
    const sv1 = vEnd - 4
    const centerU = (su0 + su1) / 2
    const poly = pts([
      project(su0, sv0, 0),
      project(su1, sv0, 0),
      project(su1, sv1, 0),
      project(su0, sv1, 0),
    ])
    const frontEdgeA = project(su0, vEnd, 0)
    const frontEdgeB = project(su1, vEnd, 0)
    const labelPos = project(centerU, vEnd + 20, 0)
    const tickTop = project(centerU, vEnd, 0)
    const tickMajorBot = project(centerU, vEnd + 6.5, 0)
    const tickMinorBot = project(centerU, vEnd + 3.5, 0)
    const estWidth = estimateSvgTextWidth(m.shortLabel, 11.5)
    return {
      monthKey: m.monthKey,
      shortLabel: m.shortLabel,
      label: m.label,
      total: m.total,
      poly,
      frontLine: { x1: frontEdgeA.x, y1: frontEdgeA.y, x2: frontEdgeB.x, y2: frontEdgeB.y },
      majorTick: { x1: tickTop.x, y1: tickTop.y, x2: tickMajorBot.x, y2: tickMajorBot.y },
      minorTick: { x1: tickTop.x, y1: tickTop.y, x2: tickMinorBot.x, y2: tickMinorBot.y },
      labelPos,
      estWidth,
      badgeWidth: Math.max(42, Math.ceil(estWidth + 14)),
    }
  })

  const rowLabels = dims.map((dim, rIdx) => {
    const vCenter = rIdx * rowPitch + towerD / 2
    const pos = project(uStart - 12, vCenter, 0)
    return {
      key: dim.key,
      label: dim.label,
      swatch: dim.top,
      x: pos.x,
      y: pos.y,
      estWidth: estimateSvgTextWidth(dim.label, 11.5),
    }
  })

  const colStepMs = count <= 8 ? 32 : count <= 14 ? 26 : 20
  const towers = []
  for (let rIdx = 0; rIdx < dims.length; rIdx += 1) {
    const dim = dims[rIdx]
    const v0 = rIdx * rowPitch
    const v1 = v0 + towerD
    for (let mIdx = 0; mIdx < months.length; mIdx += 1) {
      const m = months[mIdx]
      const val = m.values[dim.key] || 0
      const isZero = val <= 0
      const u0 = mIdx * monthPitch
      const u1 = u0 + towerW
      const h = isZero
        ? zeroZ
        : +(minActiveZ + Math.pow(val / maxMetricValue.value, 0.82) * (maxZ - minActiveZ)).toFixed(2)

      const c00 = project(u0, v0, 0)
      const c10 = project(u1, v0, 0)
      const c11 = project(u1, v1, 0)
      const c01 = project(u0, v1, 0)
      const t00 = project(u0, v0, h)
      const t10 = project(u1, v0, h)
      const t11 = project(u1, v1, h)
      const t01 = project(u0, v1, h)

      const storyBands = []
      if (!isZero && val >= 2) {
        const divisions = Math.min(val, 5)
        for (let s = 1; s < divisions; s += 1) {
          const sz = (h * s) / divisions
          const s01 = project(u0, v1, sz)
          const s11 = project(u1, v1, sz)
          const s10 = project(u1, v0, sz)
          storyBands.push({
            front: `${s01.x},${s01.y} ${s11.x},${s11.y}`,
            side: `${s11.x},${s11.y} ${s10.x},${s10.y}`,
          })
        }
      }

      const baseCenter = project((u0 + u1) / 2, (v0 + v1) / 2, 0)
      const roofCenter = project((u0 + u1) / 2, (v0 + v1) / 2, h)
      const riseDelay = getCappedStaggerMs(mIdx, colStepMs, 340) + rIdx * 28

      towers.push({
        id: `${m.monthKey}-${dim.key}`,
        monthKey: m.monthKey,
        monthLabel: m.label,
        dimKey: dim.key,
        dimLabel: dim.label,
        unit: dim.unit,
        value: val,
        isZero,
        dim,
        footprintPoly: pts([c00, c10, c11, c01]),
        topPoly: pts([t00, t10, t11, t01]),
        leftPoly: pts([t01, t11, c11, c01]),
        rightPoly: pts([t10, t11, c11, c10]),
        ridgeFront: `${t01.x},${t01.y} ${t11.x},${t11.y}`,
        ridgeRight: `${t11.x},${t11.y} ${t10.x},${t10.y}`,
        storyBands,
        baseCenter,
        roofCenter,
        riseDelay,
        ariaLabel: `${m.monthKey} ${dim.label} ${val} ${dim.unit}，点击定位该月年鉴`,
      })
    }
  }

  const geomPoints = [
    p00, p10, p11, p01, b10, b11, b01,
    postTop,
    project(uStart, vStart, maxZ + 14),
    ...towers.map((tw) => ({ x: tw.roofCenter.x, y: tw.roofCenter.y - 18 })),
  ]
  const leftEdges = [
    ...geomPoints.map((p) => p.x),
    ...rowLabels.map((r) => r.x - 9 - r.estWidth),
    ...elevationTicks.map((t) => t.labelX - t.estWidth),
    ...monthStrips.map((s) => s.labelPos.x - s.estWidth / 2),
  ]
  const rightEdges = [
    ...geomPoints.map((p) => p.x),
    ...monthStrips.map((s) => s.labelPos.x + s.estWidth / 2),
  ]
  const topEdges = geomPoints.map((p) => p.y)
  const bottomEdges = [
    ...geomPoints.map((p) => p.y),
    ...monthStrips.map((s) => s.labelPos.y + 6),
  ]

  const minX = Math.floor(Math.min(...leftEdges) - 14)
  const maxX = Math.ceil(Math.max(...rightEdges) + 14)
  const minY = Math.floor(Math.min(...topEdges) - 12)
  const maxY = Math.ceil(Math.max(...bottomEdges) + 12)

  return {
    viewBox: `${minX} ${minY} ${maxX - minX} ${maxY - minY}`,
    plinthTop: pts([p00, p10, p11, p01]),
    plinthFront: pts([p01, p11, b11, b01]),
    plinthRight: pts([p10, p11, b11, b10]),
    gridLines,
    elevationTicks,
    post: { x1: postBottom.x, y1: postBottom.y, x2: postTop.x, y2: postTop.y },
    monthStrips,
    rowLabels,
    towers,
  }
})

const visibleMonthLabelKeys = computed(() => {
  const sc = scene.value
  if (!sc || !sc.monthStrips.length) return new Set()
  const strips = sc.monthStrips
  const count = strips.length
  const activeKey = props.activeMonth || ''

  const accepted = []
  const minGapPad = 16
  const canPlace = (cand) =>
    accepted.every(
      (p) => Math.abs(cand.labelPos.x - p.labelPos.x) >= (cand.estWidth + p.estWidth) / 2 + minGapPad,
    )

  const tryPlace = (idx) => {
    if (idx < 0 || idx >= count) return
    const cand = strips[idx]
    if (accepted.some((p) => p.monthKey === cand.monthKey)) return
    if (canPlace(cand)) accepted.push(cand)
  }

  if (activeKey) {
    const activeIdx = strips.findIndex((s) => s.monthKey === activeKey)
    if (activeIdx >= 0) tryPlace(activeIdx)
  }

  const colStepX = count > 1 ? Math.abs(strips[1].labelPos.x - strips[0].labelPos.x) : 999
  const maxLabelW = strips.reduce((acc, s) => Math.max(acc, s.estWidth), 32)
  const step = Math.max(1, Math.ceil((maxLabelW + minGapPad) / Math.max(1, colStepX)))

  if (step === 1) {
    for (let i = 0; i < count; i += 1) tryPlace(i)
  } else {
    tryPlace(0)
    tryPlace(count - 1)
    for (let i = step; i < count - 1; i += step) {
      tryPlace(i)
    }
  }

  return new Set(accepted.map((s) => s.monthKey))
})

function isMonthLabelVisible(monthKey) {
  return visibleMonthLabelKeys.value.has(monthKey)
}

function buildContextLine(monthObj, dimKey) {
  if (!monthObj) return ''
  if (dimKey === 'finance' && !props.hideFinance) {
    const parts = []
    if (monthObj.expenseAmount > 0) parts.push(`支出 ${formatMoneyCompact(monthObj.expenseAmount)}`)
    if (monthObj.incomeAmount > 0) parts.push(`入账 ${formatMoneyCompact(monthObj.incomeAmount)}`)
    if (monthObj.closingBalance !== null) parts.push(`结余 ${formatMoneyCompact(monthObj.closingBalance)}`)
    return parts.join(' · ')
  }
  if (dimKey === 'activity' && monthObj.activityParticipants > 0) {
    return `累计 ${monthObj.activityParticipants} 人次参与 · 当月共 ${monthObj.total} 项`
  }
  if (dimKey === 'interaction' && monthObj.pollVotes > 0) {
    return `产生 ${monthObj.pollVotes} 张选票 · 当月共 ${monthObj.total} 项`
  }
  if (dimKey === 'announcement' && monthObj.announcementViews > 0) {
    return `累计阅读 ${monthObj.announcementViews} 次 · 当月共 ${monthObj.total} 项`
  }
  if (!props.hideFinance && monthObj.closingBalance !== null) {
    return `当月共 ${monthObj.total} 项大事 · 结余 ${formatMoneyCompact(monthObj.closingBalance)}`
  }
  return `当月共 ${monthObj.total} 项大事`
}

const cursorInfo = computed(() => {
  const months = normalizedMonths.value
  if (!months.length) return null

  if (hoveredCell.value) {
    const m = months.find((item) => item.monthKey === hoveredCell.value.monthKey)
    const dim = activeDimensions.value.find((d) => d.key === hoveredCell.value.dimKey)
    if (m && dim) {
      const val = m.values[dim.key] || 0
      return {
        mode: 'tower',
        monthKey: m.monthKey,
        title: `${m.monthKey} · ${dim.label}`,
        valueText: `${val} ${dim.unit}`,
        accent: dim.top,
        accentText: dim.accentText,
        subText: buildContextLine(m, dim.key),
        hint: '点击定位该月年鉴 ↘',
      }
    }
  }

  const targetMonthKey = hoveredMonth.value || props.activeMonth || peakMonth.value?.monthKey
  const m = months.find((item) => item.monthKey === targetMonthKey) || months[months.length - 1]
  if (!m) return null

  const badgeText = hoveredMonth.value
    ? '月份概览'
    : props.activeMonth && props.activeMonth === m.monthKey
      ? '当前定位'
      : '事项最多月份'

  const summaryParts = [
    `活动 ${m.values.activity}`,
    `评优 ${m.values.interaction}`,
    ...(props.hideFinance ? [] : [`班费 ${m.values.finance}`]),
    `公告 ${m.values.announcement}`,
  ]

  return {
    mode: 'month',
    monthKey: m.monthKey,
    title: `${m.monthKey} · ${badgeText}`,
    valueText: `${m.total} 项大事`,
    accent: '#CFAF70',
    accentText: '#CFAF70',
    subText: summaryParts.join(' · '),
    hint: '悬停棱柱看明细，点击跳章节',
  }
})

const sceneKey = computed(() => {
  const months = normalizedMonths.value
  const first = months[0]?.monthKey || ''
  const last = months[months.length - 1]?.monthKey || ''
  const checksum = months.reduce((acc, m) => acc + m.total, 0)
  return `${props.hideFinance ? 's' : 'f'}-${months.length}-${first}-${last}-${checksum}`
})

const spotlightMonth = computed(() => hoveredCell.value?.monthKey || hoveredMonth.value || '')

const hasActiveTimelineMonth = computed(
  () => Boolean(props.activeMonth && normalizedMonths.value.some((m) => m.monthKey === props.activeMonth)),
)

const cursorTransitionKey = computed(() => {
  const info = cursorInfo.value
  if (!info) return 'empty'
  return `${info.mode}-${info.monthKey}-${info.title}-${info.valueText}`
})

function isTowerHovered(tower) {
  return hoveredCell.value?.monthKey === tower.monthKey && hoveredCell.value?.dimKey === tower.dimKey
}

function isTowerMonthSpotlight(tower) {
  return spotlightMonth.value === tower.monthKey
}

function isTowerHighlighted(tower) {
  return isTowerHovered(tower) || isTowerMonthSpotlight(tower) || (!spotlightMonth.value && props.activeMonth === tower.monthKey)
}

function isTowerDimmed(tower) {
  if (focusedDim.value && focusedDim.value !== tower.dimKey) return true
  if (spotlightMonth.value && spotlightMonth.value !== tower.monthKey) return true
  return false
}

function isTowerReceded(tower) {
  return !isTowerDimmed(tower) && !spotlightMonth.value && hasActiveTimelineMonth.value && props.activeMonth !== tower.monthKey
}

function isMonthHighlighted(monthKey) {
  return hoveredCell.value?.monthKey === monthKey || hoveredMonth.value === monthKey || props.activeMonth === monthKey
}

function isStripPopupLabelVisible(strip) {
  return isMonthHighlighted(strip.monthKey) && !isMonthLabelVisible(strip.monthKey)
}

function towerRiseKey(tower) {
  return lockedDim.value === tower.dimKey ? `${tower.id}-w${dimWaveSeq.value}` : tower.id
}

function handleTowerEnter(tower) {
  hoveredCell.value = { monthKey: tower.monthKey, dimKey: tower.dimKey }
  hoveredMonth.value = tower.monthKey
}

function handleTowerLeave() {
  hoveredCell.value = null
  hoveredMonth.value = ''
}

function handleSelectMonth(monthKey) {
  if (!monthKey) return
  emit('select-month', monthKey)
}
</script>

<template>
  <div class="skyline-stage" role="region" aria-label="月度大事立体分布">
    <div class="skyline-hud">
      <div class="legend-rail" role="list" aria-label="事务类别图例">
        <button
          v-for="dim in legendDimensions"
          :key="dim.key"
          type="button"
          class="legend-pill mono-meta"
          :class="{
            'is-focused': focusedDim === dim.key,
            'is-locked': lockedDim === dim.key,
            'is-dimmed': focusedDim && focusedDim !== dim.key,
          }"
          :style="{ '--dim-accent': dim.top, '--dim-shadow': dim.left }"
          :aria-pressed="lockedDim === dim.key"
          @mouseenter="hoveredDim = dim.key"
          @mouseleave="hoveredDim = ''"
          @focus="hoveredDim = dim.key"
          @blur="hoveredDim = ''"
          @click="toggleDimLock(dim.key)"
        >
          <span class="legend-cube" :style="{ backgroundColor: dim.top, borderColor: dim.left }" aria-hidden="true" />
          <span class="legend-label">{{ dim.label }}</span>
          <span v-if="lockedDim === dim.key" class="legend-lock-dot" aria-hidden="true" />
        </button>
      </div>

      <div v-if="cursorInfo" class="cursor-card" aria-live="polite">
        <div :key="cursorTransitionKey" class="cursor-body">
          <div class="cursor-top">
            <span class="cursor-heading">
              <span
                class="cursor-beacon"
                :style="{ backgroundColor: cursorInfo.accent }"
                aria-hidden="true"
              />
              <span class="cursor-title mono-meta" :title="cursorInfo.title">{{ cursorInfo.title }}</span>
            </span>
            <strong class="cursor-val mono-meta" :style="{ color: cursorInfo.accentText }">{{ cursorInfo.valueText }}</strong>
          </div>
          <div class="cursor-sub">
            <span class="cursor-meta" :title="cursorInfo.subText">{{ cursorInfo.subText }}</span>
            <span class="cursor-hint mono-meta">{{ cursorInfo.hint }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="scene" class="skyline-viewport">
      <svg
        class="skyline-svg"
        :viewBox="scene.viewBox"
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="按月度与事务类别绘制的月度大事立体分布图"
      >
        <defs>
          <linearGradient :id="`${svgUid}-plinth-top`" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#1E3860" />
            <stop offset="55%" stop-color="#182F53" />
            <stop offset="100%" stop-color="#132543" />
          </linearGradient>
          <linearGradient :id="`${svgUid}-brass-sheen`" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#FFF5DC" stop-opacity="0.72" />
            <stop offset="48%" stop-color="#E4C684" stop-opacity="0.34" />
            <stop offset="100%" stop-color="#CFAF70" stop-opacity="0.16" />
          </linearGradient>
          <linearGradient :id="`${svgUid}-spotlight-plate`" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="#CFAF70" stop-opacity="0.10" />
            <stop offset="100%" stop-color="#E4C684" stop-opacity="0.26" />
          </linearGradient>
        </defs>

        <g class="plinth-layer">
          <polygon :points="scene.plinthFront" fill="#122138" stroke="rgba(203, 213, 225, 0.22)" stroke-width="0.7" />
          <polygon :points="scene.plinthRight" fill="#0D192C" stroke="rgba(203, 213, 225, 0.14)" stroke-width="0.7" />
          <polygon :points="scene.plinthTop" :fill="`url(#${svgUid}-plinth-top)`" stroke="rgba(203, 213, 225, 0.30)" stroke-width="0.9" />

          <line
            v-for="(gl, idx) in scene.gridLines"
            :key="`g-${idx}`"
            :x1="gl.x1"
            :y1="gl.y1"
            :x2="gl.x2"
            :y2="gl.y2"
            stroke="rgba(203, 213, 225, 0.14)"
            stroke-width="0.65"
          />

          <line
            :x1="scene.post.x1"
            :y1="scene.post.y1"
            :x2="scene.post.x2"
            :y2="scene.post.y2"
            stroke="rgba(203, 213, 225, 0.26)"
            stroke-width="0.75"
          />
          <g v-for="tk in scene.elevationTicks" :key="`tk-${tk.val}`" class="datum-tick">
            <line
              :x1="tk.x1"
              :y1="tk.y1"
              :x2="tk.x2"
              :y2="tk.y2"
              stroke="rgba(203, 213, 225, 0.14)"
              stroke-width="0.7"
              stroke-dasharray="3 3"
            />
            <text :x="tk.labelX" :y="tk.labelY" text-anchor="end" class="svg-datum-text">{{ tk.val }}</text>
          </g>

          <g
            v-for="strip in scene.monthStrips"
            :key="`strip-${strip.monthKey}`"
            class="month-strip"
            :class="{
              'is-active': isMonthHighlighted(strip.monthKey),
              'is-dimmed': Boolean(spotlightMonth) && spotlightMonth !== strip.monthKey,
            }"
            role="button"
            tabindex="0"
            :aria-label="`${strip.monthKey} 月度大事共 ${strip.total} 项，点击定位该月年鉴`"
            :aria-pressed="activeMonth === strip.monthKey"
            @mouseenter="hoveredMonth = strip.monthKey"
            @mouseleave="hoveredMonth = ''"
            @focus="hoveredMonth = strip.monthKey"
            @blur="hoveredMonth = ''"
            @click="handleSelectMonth(strip.monthKey)"
            @keydown.enter.prevent="handleSelectMonth(strip.monthKey)"
            @keydown.space.prevent="handleSelectMonth(strip.monthKey)"
          >
            <polygon
              class="month-strip-plate"
              :points="strip.poly"
              :fill="isMonthHighlighted(strip.monthKey) ? `url(#${svgUid}-spotlight-plate)` : 'rgba(203, 213, 225, 0.025)'"
              :stroke="isMonthHighlighted(strip.monthKey) ? 'rgba(228, 208, 164, 0.68)' : 'rgba(203, 213, 225, 0.12)'"
              :stroke-width="isMonthHighlighted(strip.monthKey) ? 1.05 : 0.8"
            />
            <line
              class="month-strip-front"
              :x1="strip.frontLine.x1"
              :y1="strip.frontLine.y1"
              :x2="strip.frontLine.x2"
              :y2="strip.frontLine.y2"
              :stroke="isMonthHighlighted(strip.monthKey) ? '#E4D0A4' : 'rgba(203, 213, 225, 0.24)'"
              :stroke-width="isMonthHighlighted(strip.monthKey) ? 2.2 : 0.9"
            />
            <line
              v-if="isMonthLabelVisible(strip.monthKey)"
              class="month-strip-tick"
              :x1="strip.majorTick.x1"
              :y1="strip.majorTick.y1"
              :x2="strip.majorTick.x2"
              :y2="strip.majorTick.y2"
              :stroke="isMonthHighlighted(strip.monthKey) ? '#E4D0A4' : 'rgba(203, 213, 225, 0.34)'"
              :stroke-width="isMonthHighlighted(strip.monthKey) ? 1.4 : 0.9"
            />
            <line
              v-else
              class="month-strip-tick"
              :x1="strip.minorTick.x1"
              :y1="strip.minorTick.y1"
              :x2="strip.minorTick.x2"
              :y2="strip.minorTick.y2"
              :stroke="isMonthHighlighted(strip.monthKey) ? '#E4D0A4' : 'rgba(203, 213, 225, 0.22)'"
              :stroke-width="isMonthHighlighted(strip.monthKey) ? 1.25 : 0.7"
            />
            <title>{{ strip.label }} · {{ strip.total }} 项</title>
            <text
              v-if="isMonthLabelVisible(strip.monthKey)"
              :x="strip.labelPos.x"
              :y="strip.labelPos.y"
              text-anchor="middle"
              class="svg-month-text"
              :class="{ 'is-active': isMonthHighlighted(strip.monthKey) }"
            >
              {{ strip.shortLabel }}
            </text>
          </g>

          <g v-for="rl in scene.rowLabels" :key="`rl-${rl.key}`" class="svg-row-label">
            <rect :x="rl.x - 3" :y="rl.y - 3" width="5" height="5" :fill="rl.swatch" />
            <text
              :x="rl.x - 9"
              :y="rl.y + 4"
              text-anchor="end"
              class="svg-dim-text"
              :class="{ 'is-focused': focusedDim === rl.key }"
            >
              {{ rl.label }}
            </text>
          </g>

          <g
            v-for="strip in scene.monthStrips"
            v-show="isStripPopupLabelVisible(strip)"
            :key="`pop-${strip.monthKey}`"
            class="month-popup-label"
            aria-hidden="true"
          >
            <rect
              :x="strip.labelPos.x - strip.badgeWidth / 2"
              :y="strip.labelPos.y - 12"
              :width="strip.badgeWidth"
              height="16.5"
              fill="#0D192C"
              stroke="rgba(228, 208, 164, 0.72)"
              stroke-width="0.85"
            />
            <text :x="strip.labelPos.x" :y="strip.labelPos.y" text-anchor="middle" class="svg-month-text is-active">
              {{ strip.shortLabel }}
            </text>
          </g>
        </g>

        <g :key="sceneKey" class="towers-layer">
          <g
            v-for="tw in scene.towers"
            :key="tw.id"
            class="tower-slot"
            :class="{
              'is-dimmed': isTowerDimmed(tw),
              'is-receded': isTowerReceded(tw),
              'is-focused-month': isTowerMonthSpotlight(tw),
            }"
          >
            <polygon
              class="tower-footprint"
              :points="tw.footprintPoly"
              :fill="isTowerHighlighted(tw) ? 'rgba(8, 16, 30, 0.72)' : 'rgba(13, 25, 44, 0.32)'"
              :stroke="isTowerHovered(tw) ? '#E4D0A4' : (isTowerHighlighted(tw) ? 'rgba(207, 175, 112, 0.56)' : 'none')"
              :stroke-width="isTowerHovered(tw) ? 0.9 : 0.65"
            />

            <g
              :key="towerRiseKey(tw)"
              class="tower-riser"
              :style="{
                transformOrigin: `${tw.baseCenter.x}px ${tw.baseCenter.y}px`,
                '--rise-delay': `${tw.riseDelay}ms`,
              }"
            >
              <g
                class="iso-tower"
                :class="{
                  'is-zero': tw.isZero,
                  'is-hovered': isTowerHovered(tw),
                  'is-month-spotlight': isTowerMonthSpotlight(tw),
                  'is-month-active': activeMonth === tw.monthKey && !spotlightMonth,
                }"
                role="button"
                tabindex="0"
                :aria-label="tw.ariaLabel"
                @mouseenter="handleTowerEnter(tw)"
                @mouseleave="handleTowerLeave"
                @focus="handleTowerEnter(tw)"
                @blur="handleTowerLeave"
                @click="handleSelectMonth(tw.monthKey)"
                @keydown.enter.prevent="handleSelectMonth(tw.monthKey)"
                @keydown.space.prevent="handleSelectMonth(tw.monthKey)"
              >
                <polygon
                  :points="tw.leftPoly"
                  :fill="tw.isZero ? 'rgba(203, 213, 225, 0.05)' : tw.dim.left"
                  :stroke="tw.isZero ? tw.dim.padStroke : 'rgba(13, 25, 44, 0.52)'"
                  stroke-width="0.6"
                />
                <polygon
                  :points="tw.rightPoly"
                  :fill="tw.isZero ? 'rgba(203, 213, 225, 0.03)' : tw.dim.right"
                  :stroke="tw.isZero ? tw.dim.padStroke : 'rgba(13, 25, 44, 0.65)'"
                  stroke-width="0.6"
                />
                <template v-if="tw.storyBands.length">
                  <polyline
                    v-for="(band, bIdx) in tw.storyBands"
                    :key="bIdx"
                    :points="band.front"
                    fill="none"
                    stroke="rgba(239, 241, 244, 0.20)"
                    stroke-width="0.55"
                  />
                  <polyline
                    v-for="(band, bIdx) in tw.storyBands"
                    :key="`s-${bIdx}`"
                    :points="band.side"
                    fill="none"
                    stroke="rgba(239, 241, 244, 0.11)"
                    stroke-width="0.55"
                  />
                </template>
                <polygon
                  class="tower-top-face"
                  :points="tw.topPoly"
                  :fill="tw.isZero ? 'rgba(203, 213, 225, 0.07)' : (isTowerHighlighted(tw) ? tw.dim.topHover : tw.dim.top)"
                  :stroke="isTowerHovered(tw) ? '#FFF4D6' : (isTowerHighlighted(tw) ? '#E4D0A4' : (tw.isZero ? tw.dim.padStroke : tw.dim.ridge))"
                  :stroke-width="isTowerHovered(tw) ? 1.2 : (isTowerHighlighted(tw) ? 0.95 : 0.65)"
                />
                <polygon
                  v-if="!tw.isZero"
                  class="tower-top-sheen"
                  :class="{ 'is-lit': isTowerHighlighted(tw), 'is-peak': isTowerHovered(tw) }"
                  :points="tw.topPoly"
                  :fill="`url(#${svgUid}-brass-sheen)`"
                />
                <template v-if="!tw.isZero">
                  <polyline
                    :points="tw.ridgeFront"
                    fill="none"
                    :stroke="isTowerHovered(tw) ? '#FFF4D6' : (isTowerHighlighted(tw) ? '#E4D0A4' : tw.dim.ridge)"
                    :stroke-width="isTowerHighlighted(tw) ? 1.0 : 0.85"
                    :stroke-opacity="isTowerHighlighted(tw) ? 0.94 : 0.78"
                  />
                  <polyline
                    :points="tw.ridgeRight"
                    fill="none"
                    :stroke="isTowerHovered(tw) ? '#FFF4D6' : (isTowerHighlighted(tw) ? '#E4D0A4' : tw.dim.ridge)"
                    :stroke-width="isTowerHighlighted(tw) ? 0.8 : 0.65"
                    :stroke-opacity="isTowerHighlighted(tw) ? 0.66 : 0.45"
                  />
                </template>
                <text
                  v-if="isTowerHovered(tw)"
                  :x="tw.roofCenter.x"
                  :y="tw.roofCenter.y - 9"
                  text-anchor="middle"
                  class="svg-hover-val"
                >
                  {{ tw.value }}
                </text>
              </g>
            </g>
          </g>
        </g>
      </svg>
    </div>

    <div v-if="normalizedMonths.length" class="month-ruler" role="navigation" aria-label="按月快速定位年鉴">
      <button
        v-for="m in normalizedMonths"
        :key="m.monthKey"
        type="button"
        class="ruler-btn mono-meta"
        :class="{ 'is-active': isMonthHighlighted(m.monthKey) }"
        :aria-pressed="activeMonth === m.monthKey"
        :title="`${m.label} · ${m.total} 项`"
        @mouseenter="hoveredMonth = m.monthKey"
        @mouseleave="hoveredMonth = ''"
        @focus="hoveredMonth = m.monthKey"
        @blur="hoveredMonth = ''"
        @click="handleSelectMonth(m.monthKey)"
      >
        <span class="ruler-mk">{{ m.monthKey }}</span>
        <span class="ruler-cnt">{{ m.total }} 项</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.skyline-stage {
  background-color: var(--stage-dark);
  background-image:
    radial-gradient(ellipse 68% 48% at 50% 6%, rgba(91, 130, 184, 0.14), transparent 72%),
    radial-gradient(ellipse 46% 36% at 84% 88%, rgba(207, 175, 112, 0.08), transparent 74%);
  color: var(--stage-ink);
  border: 1px solid var(--tech-blue);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.skyline-hud {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--stage-hairline);
  background: linear-gradient(180deg, rgba(17, 33, 57, 0.90), rgba(11, 22, 40, 0.84));
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09);
  flex-wrap: wrap;
}

.legend-rail { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }

.legend-pill {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border: 1px solid rgba(203, 213, 225, 0.20);
  background: linear-gradient(180deg, rgba(30, 56, 96, 0.56), rgba(18, 34, 60, 0.66));
  color: var(--stage-muted);
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.10),
    0 2px 6px -2px rgba(5, 11, 22, 0.45);
  transform: translateY(0);
  transition:
    transform 170ms var(--ease-out-expo),
    border-color 150ms var(--ease-snap),
    background-color 150ms var(--ease-snap),
    box-shadow 170ms var(--ease-out-expo),
    color 140ms var(--ease-snap),
    opacity 150ms var(--ease-snap);
}

.legend-label { white-space: nowrap; }

.legend-pill:hover {
  transform: translateY(-1.5px);
  border-color: rgba(203, 213, 225, 0.42);
  color: var(--stage-ink);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    0 6px 14px -4px rgba(5, 11, 22, 0.58);
}

.legend-pill.is-focused,
.legend-pill.is-locked {
  border-color: var(--dim-accent, var(--brass-bright));
  background: linear-gradient(180deg, rgba(46, 78, 126, 0.66), rgba(22, 42, 74, 0.84));
  color: var(--stage-ink);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.24),
    inset 0 -1px 0 rgba(8, 15, 28, 0.62),
    0 6px 16px -6px rgba(5, 11, 22, 0.72);
}

.legend-pill.is-locked {
  transform: translateY(-1px);
}

.legend-pill:active {
  transform: translateY(0);
}

.legend-pill:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
  border-color: var(--brass-bright);
  color: var(--stage-ink);
}

.legend-pill.is-dimmed { opacity: 0.42; }

.legend-cube {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-right: 2px solid;
  border-bottom: 2px solid;
  flex-shrink: 0;
  transition: transform 170ms var(--ease-out-expo);
}

.legend-pill:hover .legend-cube,
.legend-pill.is-locked .legend-cube {
  transform: scale(1.08);
}

.legend-lock-dot {
  width: 5px;
  height: 5px;
  background-color: var(--brass-bright);
  outline: 1px solid rgba(244, 246, 250, 0.28);
  flex-shrink: 0;
}

.cursor-card {
  display: flex;
  align-items: stretch;
  flex: 0 1 356px;
  min-width: 268px;
  max-width: 100%;
  border: 1px solid rgba(203, 213, 225, 0.22);
  background: linear-gradient(135deg, rgba(26, 48, 82, 0.72), rgba(13, 25, 44, 0.86));
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.14),
    0 8px 22px -8px rgba(4, 10, 20, 0.68);
  transition: border-color 160ms var(--ease-snap), box-shadow 180ms var(--ease-out-expo);
}

.cursor-body {
  flex: 1;
  min-width: 0;
  padding: 7px 12px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  animation: skyline-telemetry-in 170ms var(--ease-out-expo) both;
}

.cursor-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-width: 0; }
.cursor-heading { display: inline-flex; align-items: center; gap: 7px; min-width: 0; }

.cursor-beacon {
  width: 6px;
  height: 6px;
  transform: rotate(45deg);
  outline: 1px solid rgba(244, 246, 250, 0.28);
  flex-shrink: 0;
}

.cursor-title { min-width: 0; font-size: 11.5px; color: var(--stage-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cursor-val { font-size: 13px; font-weight: 700; white-space: nowrap; flex-shrink: 0; }
.cursor-sub { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-width: 0; font-size: 11.5px; color: var(--stage-muted); }
.cursor-meta { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cursor-hint { font-size: 11.5px; color: var(--stage-muted); opacity: 0.86; white-space: nowrap; flex-shrink: 0; }

.skyline-viewport {
  width: 100%;
  padding: 8px 10px 4px;
  background-color: transparent;
  display: flex;
  justify-content: center;
}

.skyline-svg {
  display: block;
  width: 100%;
  height: clamp(240px, 30vw, 320px);
  max-height: 44vh;
  min-height: 220px;
  user-select: none;
}

.plinth-layer {
  animation: skyline-plinth-in 320ms var(--ease-editorial) both;
}

.month-strip {
  cursor: pointer;
  outline: none;
  transition: opacity 180ms var(--ease-snap);
}

.month-strip.is-dimmed { opacity: 0.56; }

.month-strip-plate,
.month-strip-front,
.month-strip-tick {
  transition: fill 150ms var(--ease-snap), stroke 150ms var(--ease-snap), stroke-width 150ms var(--ease-snap);
}

.month-strip:focus-visible { outline: 2px solid var(--brass-bright); outline-offset: 2px; }
.month-strip:focus-visible .month-strip-plate { fill: rgba(207, 175, 112, 0.22); stroke: var(--brass-bright); stroke-width: 1.5; }
.month-strip:focus-visible .month-strip-front { stroke: var(--brass-bright); stroke-width: 2.2; }
.month-strip:focus-visible .month-strip-tick { stroke: var(--stage-ink); stroke-width: 1.4; }
.month-strip:focus-visible .svg-month-text { fill: #FFF4D6; font-weight: 700; }

.month-popup-label {
  pointer-events: none;
  animation: skyline-badge-in 150ms var(--ease-out-expo) both;
}

.tower-slot { transition: opacity 200ms var(--ease-editorial); }
.tower-slot.is-dimmed { opacity: 0.32; }
.tower-slot.is-receded { opacity: 0.78; }

.tower-footprint {
  transition: fill 220ms var(--ease-out-expo), stroke 200ms var(--ease-out-expo), stroke-width 200ms var(--ease-out-expo);
}

.tower-riser {
  transform-box: view-box;
  animation: skyline-tower-rise 540ms var(--ease-out-expo) var(--rise-delay, 0ms) both;
}

.iso-tower {
  cursor: pointer;
  transform: translate3d(0, 0, 0);
  transition: transform 240ms var(--ease-out-expo), filter 200ms var(--ease-editorial);
}

.iso-tower:focus:not(:focus-visible) { outline: none; }
.iso-tower:focus-visible { outline: 2px solid var(--brass-bright); outline-offset: 2px; }
.iso-tower:focus-visible .tower-top-face { stroke: #FFF4D6; stroke-width: 1.5; }

.iso-tower.is-month-spotlight,
.iso-tower.is-month-active {
  transform: translate3d(0, -4.5px, 0);
}

.iso-tower.is-zero.is-month-spotlight,
.iso-tower.is-zero.is-month-active {
  transform: translate3d(0, -2.5px, 0);
}

.iso-tower:hover,
.iso-tower.is-hovered,
.iso-tower:focus-visible {
  transform: translate3d(0, -7px, 0);
  filter: brightness(1.06);
}

.iso-tower.is-zero:hover,
.iso-tower.is-zero.is-hovered,
.iso-tower.is-zero:focus-visible {
  transform: translate3d(0, -3.5px, 0);
}

.tower-top-face {
  transition: fill 180ms var(--ease-editorial), stroke 180ms var(--ease-editorial), stroke-width 180ms var(--ease-editorial);
}

.tower-top-sheen {
  opacity: 0;
  pointer-events: none;
  transition: opacity 220ms var(--ease-out-expo);
}

.tower-top-sheen.is-lit { opacity: 0.72; }
.tower-top-sheen.is-peak { opacity: 0.96; }

.svg-datum-text { font-family: var(--font-mono); font-size: 11.5px; fill: rgba(203, 213, 225, 0.62); }
.svg-dim-text { font-family: var(--font-sans); font-size: 11.5px; fill: var(--stage-muted); transition: fill 140ms var(--ease-snap); }
.svg-dim-text.is-focused { fill: var(--stage-ink); font-weight: 600; }
.svg-month-text { font-family: var(--font-mono); font-size: 11.5px; font-weight: 500; fill: var(--stage-muted); transition: fill 140ms var(--ease-snap); }
.svg-month-text.is-active { fill: #F6E3BC; font-weight: 700; }

.svg-hover-val {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  fill: #FFF4D6;
  pointer-events: none;
  animation: skyline-telemetry-in 150ms var(--ease-out-expo) both;
}

.month-ruler {
  display: flex;
  align-items: stretch;
  border-top: 1px solid var(--stage-hairline);
  background: linear-gradient(180deg, rgba(13, 25, 44, 0.88), rgba(10, 20, 36, 0.96));
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scrollbar-width: thin;
}

.ruler-btn {
  flex: 1 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 8px 14px;
  border: none;
  border-right: 1px solid rgba(203, 213, 225, 0.12);
  border-bottom: 2px solid transparent;
  background-color: transparent;
  color: var(--stage-muted);
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 150ms var(--ease-snap),
    color 150ms var(--ease-snap),
    border-bottom-color 150ms var(--ease-snap),
    box-shadow 150ms var(--ease-snap);
}

.ruler-btn:last-child { border-right: none; }

.ruler-btn:hover,
.ruler-btn.is-active {
  background-color: rgba(207, 175, 112, 0.12);
  color: var(--stage-ink);
  border-bottom-color: var(--brass-bright);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
}

.ruler-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: -2px;
  background-color: rgba(207, 175, 112, 0.18);
  color: var(--stage-ink);
  border-bottom-color: var(--brass-bright);
}

.ruler-mk { font-weight: 600; }
.ruler-cnt { color: var(--brass-bright); font-size: 11.5px; }

@keyframes skyline-tower-rise {
  0% {
    opacity: 0;
    transform: translate3d(0, 6px, 0) scaleY(0.06);
  }
  32% {
    opacity: 1;
  }
  100% {
    opacity: 1;
    transform: translate3d(0, 0, 0) scaleY(1);
  }
}

@keyframes skyline-plinth-in {
  0% {
    opacity: 0;
  }
  100% {
    opacity: 1;
  }
}

@keyframes skyline-telemetry-in {
  0% {
    opacity: 0;
    transform: translateY(3px);
  }
  100% {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes skyline-badge-in {
  0% {
    opacity: 0;
  }
  100% {
    opacity: 1;
  }
}

@media (max-width: 720px) {
  .skyline-hud { padding: 10px 12px; }
  .cursor-card { width: 100%; min-width: 0; }
  .cursor-hint { display: none; }
}

@media (prefers-reduced-motion: reduce) {
  .legend-pill,
  .legend-cube,
  .cursor-card,
  .cursor-body,
  .plinth-layer,
  .month-strip,
  .month-strip-plate,
  .month-strip-front,
  .month-strip-tick,
  .month-popup-label,
  .tower-slot,
  .tower-footprint,
  .tower-riser,
  .iso-tower,
  .tower-top-face,
  .tower-top-sheen,
  .svg-dim-text,
  .svg-month-text,
  .svg-hover-val,
  .ruler-btn {
    transition: none;
    animation: none;
  }

  .legend-pill:hover,
  .legend-pill.is-locked,
  .legend-pill:hover .legend-cube,
  .legend-pill.is-locked .legend-cube,
  .iso-tower,
  .iso-tower.is-month-spotlight,
  .iso-tower.is-month-active,
  .iso-tower.is-zero.is-month-spotlight,
  .iso-tower.is-zero.is-month-active,
  .iso-tower:hover,
  .iso-tower.is-hovered,
  .iso-tower:focus-visible,
  .iso-tower.is-zero:hover,
  .iso-tower.is-zero.is-hovered,
  .iso-tower.is-zero:focus-visible {
    transform: none;
  }
}
</style>
