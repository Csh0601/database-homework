<script setup>
import { computed, ref } from 'vue'
import { clampNumber, formatMoneyCompact, formatPercent } from '../../utils/format'

const props = defineProps({
  account: { type: Object, default: () => ({}) },
  identityCheck: { type: Object, default: () => ({}) },
  budgets: { type: Array, default: () => [] },
  claims: { type: Array, default: () => [] },
  batches: { type: Array, default: () => [] },
})
const emit = defineEmits(['jump-tab'])
const activeKey = ref('')
const TICKS = Array.from({ length: 21 }, (_, idx) => ({ pct: idx * 5, major: idx % 2 === 0 }))
const RULER_MARKS = [0, 20, 50, 80, 100]

const metrics = computed(() => {
  const acc = props.account || {}
  const chk = props.identityCheck || {}
  const opening = Math.max(0, Number(chk.opening_amount ?? 0))
  const totalIncome = Math.max(0, Number(acc.total_income ?? chk.total_income ?? 0))
  const feeIncome =
    chk.fee_income != null ? Math.max(0, Number(chk.fee_income)) : Math.max(0, totalIncome - opening)
  const totalExpense = Math.max(0, Number(acc.total_expense ?? chk.total_expense ?? 0))
  const currentBalance = Math.max(
    0,
    Number(acc.current_balance ?? chk.current_balance ?? Math.max(0, totalIncome - totalExpense)),
  )
  const warningThreshold = Math.max(0, Number(acc.warning_threshold ?? 300))

  const inflowTotal = Math.max(totalIncome, opening + feeIncome)
  const outflowTotal = totalExpense + currentBalance
  const rawScale = Math.max(inflowTotal, outflowTotal)
  const scale = rawScale > 0 ? rawScale : 1
  const pct = (v) => (rawScale > 0 ? clampNumber((v / scale) * 100, 0, 100, 0) : 0)

  const bList = Array.isArray(props.budgets) ? props.budgets : []
  const approvedRem = bList
    .filter((b) => String(b?.approval_status || '').toUpperCase() === 'APPROVED')
    .reduce((s, b) => s + Math.max(0, Number(b?.remaining_budget ?? 0)), 0)
  const committed = Math.min(currentBalance, approvedRem)
  const freeBalance = Math.max(0, currentBalance - committed)
  const pendingBudget = bList
    .filter((b) => String(b?.approval_status || '').toUpperCase() === 'PENDING')
    .reduce((s, b) => s + Math.max(0, Number(b?.planned_amount ?? 0)), 0)

  const riskClaims = (Array.isArray(props.claims) ? props.claims : []).filter(
    (c) => String(c?.audit_status || '').toUpperCase() === 'PENDING' && Boolean(c?.is_over_budget),
  )
  const riskAmount = riskClaims.reduce((s, c) => s + Math.max(0, Number(c?.claim_amount ?? 0)), 0)
  const riskOverDiff = riskClaims.reduce((s, c) => s + Math.max(0, Number(c?.over_budget_diff ?? 0)), 0)
  const pendingReceivable = (Array.isArray(props.batches) ? props.batches : [])
    .filter((b) => String(b?.batch_status || '').toUpperCase() === 'COLLECTING')
    .reduce(
      (s, b) =>
        s + Math.max(0, Number(b?.unpaid_count ?? 0)) * Math.max(0, Number(b?.amount_per_student ?? 0)),
      0,
    )

  const expensePct = pct(totalExpense)
  const committedPct = pct(committed)
  const riskWidthPct =
    committed > 0 && riskAmount > 0
      ? Math.min(committedPct, Math.max(pct(Math.min(riskAmount, committed)), 2.2))
      : 0
  const riskLeftPct = Math.max(expensePct, expensePct + committedPct - riskWidthPct)
  const riskCenterPct = clampNumber(riskLeftPct + riskWidthPct / 2, 0, 100, 100)
  const showRisk = riskAmount > 0 && riskWidthPct > 0
  const showWarn = rawScale > 0 && warningThreshold > 0 && warningThreshold < scale

  return {
    hasData: rawScale > 0,
    scale,
    inflowTotal,
    outflowTotal,
    opening,
    openingPct: pct(opening),
    feeIncome,
    feePct: pct(feeIncome),
    totalExpense,
    expensePct,
    currentBalance,
    balancePct: pct(currentBalance),
    committed,
    committedPct,
    freeBalance,
    freePct: pct(freeBalance),
    riskAmount,
    riskOverDiff,
    riskCount: riskClaims.length,
    riskWidthPct,
    riskLeftPct,
    riskCenterPct,
    showRisk,
    showWarn,
    hasDualPins: showRisk && showWarn,
    warningThreshold,
    warnNeedlePct: rawScale > 0 ? clampNumber(((scale - warningThreshold) / scale) * 100, 0, 100, 100) : 100,
    isLowBalance: rawScale > 0 && currentBalance <= warningThreshold,
    pendingReceivable,
    pendingBudget,
  }
})

function buildSegment(seg, m) {
  const amountText = formatMoneyCompact(seg.amount)
  const visiblePct = seg.key === 'committed' && m.showRisk ? Math.max(0, seg.pct - m.riskWidthPct) : seg.pct
  const minPct = Math.max(14, Math.ceil(((26 + amountText.length * 7.4 + 16) / 660) * 100))
  return {
    ...seg,
    amountText,
    showInlineText: visiblePct >= minPct,
  }
}

const tracks = computed(() => {
  const m = metrics.value
  return [
    {
      id: 'inflow',
      aria: '资金来源条',
      showRisk: false,
      segs: [
        { key: 'opening', short: '期初', name: '期初结余', amount: m.opening, pct: m.openingPct, txtCls: '', tab: '', action: '' },
        { key: 'fee', short: '班费', name: '已收班费', amount: m.feeIncome, pct: m.feePct, txtCls: 'is-dark', tab: 'batches', action: '点击查看班费收缴' },
      ]
        .filter((s) => s.amount > 0)
        .map((s) => buildSegment(s, m)),
    },
    {
      id: 'outflow',
      aria: '支出与结余分配条',
      showRisk: m.showRisk,
      segs: [
        { key: 'expense', short: '支出', name: '已花支出', amount: m.totalExpense, pct: m.expensePct, txtCls: '', tab: 'ledger', action: '点击查看收支明细' },
        { key: 'committed', short: '预留', name: '预算预留', amount: m.committed, pct: m.committedPct, txtCls: 'is-brass', tab: 'budgets', action: '点击查看专项预算' },
        { key: 'free', short: '可用', name: '自由余额', amount: m.freeBalance, pct: m.freePct, txtCls: 'is-muted', tab: '', action: '' },
      ]
        .filter((s) => s.amount > 0)
        .map((s) => buildSegment(s, m)),
    },
  ]
})

const legendItems = computed(() => {
  const m = metrics.value
  const list = [
    { key: 'opening', label: '期初结余', amount: m.opening, pct: m.openingPct, tab: '' },
    { key: 'fee', label: '已收班费', amount: m.feeIncome, pct: m.feePct, tab: 'batches' },
    { key: 'expense', label: '已花支出', amount: m.totalExpense, pct: m.expensePct, tab: 'ledger' },
    { key: 'committed', label: '预算预留', amount: m.committed, pct: m.committedPct, tab: 'budgets' },
  ]
  if (m.riskAmount > 0) list.push({ key: 'risk', label: '超支待审', amount: m.riskAmount, pct: null, tab: 'claims' })
  list.push({ key: 'free', label: '自由余额', amount: m.freeBalance, pct: m.freePct, tab: '' })
  return list
})

const isLit = (k) => activeKey.value === k
const isDim = (k) => Boolean(activeKey.value && activeKey.value !== k)
const isOutFocus = computed(() => activeKey.value === 'expense')
const isBalFocus = computed(() => ['committed', 'free', 'risk'].includes(activeKey.value))
const jump = (tab) => {
  if (tab) emit('jump-tab', tab)
}
</script>

<template>
  <div class="eq-bar" role="region" aria-label="班费收支平衡条">
    <div class="eq-head mono-meta tabular-nums">
      <div class="eq-title-group">
        <span class="eq-kicker">班费收支平衡条</span>
        <span class="eq-sep" aria-hidden="true">/</span>
        <span class="eq-title-formula">总来源 = 已支出 + 现结余</span>
      </div>
      <div class="eq-axis-readout tabular-nums">
        <span class="eq-side--out" :class="{ 'is-lit': isOutFocus, 'is-dim': isBalFocus }">◀ 已花 <strong>{{ formatMoneyCompact(metrics.totalExpense) }}</strong> ({{ formatPercent(metrics.expensePct) }})</span>
        <span class="eq-sep" aria-hidden="true">│</span>
        <span class="eq-side--bal" :class="{ 'is-lit': isBalFocus, 'is-dim': isOutFocus }">剩余 <strong>{{ formatMoneyCompact(metrics.currentBalance) }}</strong> ({{ formatPercent(metrics.balancePct) }}) ▶</span>
      </div>
    </div>

    <div class="eq-grid">
      <div class="eq-ruler-spacer" aria-hidden="true" />
      <div class="eq-ruler" aria-hidden="true">
        <div class="eq-ruler-labels mono-meta tabular-nums">
          <span v-for="mark in RULER_MARKS" :key="mark" class="eq-mark" :style="{ left: `${mark}%` }">{{ mark }}%</span>
        </div>
        <svg class="eq-ruler-svg" viewBox="0 0 1000 14" preserveAspectRatio="none">
          <line x1="0" y1="13.5" x2="1000" y2="13.5" class="eq-tick-base" />
          <line
            v-for="t in TICKS"
            :key="t.pct"
            :x1="t.pct * 10"
            :x2="t.pct * 10"
            :y1="t.major ? 2 : 7"
            y2="13.5"
            :class="t.major ? 'eq-tick-major' : 'eq-tick-minor'"
          />
        </svg>
      </div>

      <div class="eq-row-labels mono-meta tabular-nums" :class="{ 'has-dual-pins': metrics.hasDualPins }">
        <div class="eq-pole-label">
          <span class="eq-pole-code">资金来源</span>
          <span class="eq-pole-sum">{{ formatMoneyCompact(metrics.inflowTotal) }}</span>
        </div>
        <div class="eq-pole-label">
          <span class="eq-pole-code">支出+结余</span>
          <span class="eq-pole-sum">{{ formatMoneyCompact(metrics.outflowTotal) }}</span>
        </div>
      </div>

      <div class="eq-bars-stage" :class="{ 'has-dual-pins': metrics.hasDualPins, 'has-focus': Boolean(activeKey) }">
        <div v-for="track in tracks" :key="track.id" class="eq-track" :aria-label="track.aria">
          <component
            :is="seg.tab ? 'button' : 'div'"
            v-for="(seg, segIdx) in track.segs"
            :key="seg.key"
            :type="seg.tab ? 'button' : undefined"
            :tabindex="seg.tab ? undefined : 0"
            class="eq-seg"
            :class="[`eq-seg--${seg.key}`, { 'is-clickable': Boolean(seg.tab), 'is-lit': isLit(seg.key), 'is-dim': isDim(seg.key) }]"
            :style="{ width: `${seg.pct}%`, '--seg-idx': segIdx }"
            :title="`${seg.name} ${seg.amountText} (${formatPercent(seg.pct)})`"
            :aria-label="`${seg.name} ${seg.amountText}${seg.action ? `，${seg.action}` : ''}`"
            @mouseenter="activeKey = seg.key"
            @mouseleave="activeKey = ''"
            @focus="activeKey = seg.key"
            @blur="activeKey = ''"
            @click="jump(seg.tab)"
          >
            <span
              v-if="seg.showInlineText"
              class="eq-seg-txt mono-meta tabular-nums"
              :class="seg.txtCls"
              :title="`${seg.name} ${seg.amountText} (${formatPercent(seg.pct)})`"
            >
              {{ seg.short }} {{ seg.amountText }}
            </span>
          </component>
          <template v-if="track.showRisk">
            <button
              type="button"
              class="eq-risk-wedge"
              :class="{ 'is-lit': isLit('risk'), 'is-dim': isDim('risk') }"
              :style="{ left: `${metrics.riskLeftPct}%`, width: `${metrics.riskWidthPct}%` }"
              :title="`有 ${metrics.riskCount} 笔待审报销超出预算，共 ${formatMoneyCompact(metrics.riskAmount)}（超支 ${formatMoneyCompact(metrics.riskOverDiff)}），点击查看待审单据`"
              :aria-label="`超预算待审报销 ${formatMoneyCompact(metrics.riskAmount)}，点击查看报销台账`"
              @mouseenter="activeKey = 'risk'"
              @mouseleave="activeKey = ''"
              @focus="activeKey = 'risk'"
              @blur="activeKey = ''"
              @click="jump('claims')"
            />
            <span
              class="eq-risk-tag mono-meta tabular-nums"
              :class="{ 'is-lit': isLit('risk'), 'is-dim': isDim('risk') }"
              :style="{
                left: `calc(${metrics.riskLeftPct}% + max(${metrics.riskWidthPct}%, 12px) / 2)`,
                '--risk-pct': metrics.riskCenterPct,
              }"
              aria-hidden="true"
            >
              超支待审 {{ formatMoneyCompact(metrics.riskAmount) }}
            </span>
          </template>
        </div>

        <div v-if="metrics.hasData" class="eq-caliper" :style="{ left: `${metrics.expensePct}%` }" aria-hidden="true">
          <span class="eq-caliper-cap" />
          <span class="eq-caliper-line" />
          <span class="eq-caliper-cap" />
        </div>
        <div
          v-if="metrics.showWarn"
          class="eq-warn-pin"
          :class="{ 'is-breached': metrics.isLowBalance }"
          :style="{ left: `${metrics.warnNeedlePct}%`, '--warn-pct': metrics.warnNeedlePct }"
          aria-hidden="true"
        >
          <span class="eq-warn-line" />
          <span class="eq-warn-label mono-meta tabular-nums">预警线 {{ formatMoneyCompact(metrics.warningThreshold) }}</span>
        </div>
      </div>
    </div>

    <div class="eq-footer">
      <div class="eq-legend" role="list" aria-label="收支分段图例">
        <component
          :is="item.tab ? 'button' : 'div'"
          v-for="item in legendItems"
          :key="item.key"
          :type="item.tab ? 'button' : undefined"
          :tabindex="item.tab ? undefined : 0"
          role="listitem"
          class="eq-leg-item mono-meta tabular-nums"
          :class="{ 'is-clickable': Boolean(item.tab), 'is-lit': isLit(item.key), 'is-dim': isDim(item.key) }"
          :title="`${item.label} ${formatMoneyCompact(item.amount)}${item.pct !== null ? ` (${formatPercent(item.pct)})` : ''}`"
          @mouseenter="activeKey = item.key"
          @mouseleave="activeKey = ''"
          @focus="activeKey = item.key"
          @blur="activeKey = ''"
          @click="jump(item.tab)"
        >
          <i class="eq-swatch" :class="`eq-swatch--${item.key}`" aria-hidden="true" />
          <span>{{ item.label }}</span>
          <strong class="eq-leg-val">{{ formatMoneyCompact(item.amount) }}</strong>
          <span v-if="item.pct !== null" class="eq-leg-pct">{{ formatPercent(item.pct) }}</span>
        </component>
      </div>
      <div v-if="metrics.pendingReceivable > 0 || metrics.pendingBudget > 0" class="eq-pending-notes mono-meta tabular-nums">
        <button
          v-if="metrics.pendingReceivable > 0"
          type="button"
          class="eq-note-chip is-sage"
          :title="`待收班费 ${formatMoneyCompact(metrics.pendingReceivable)}，点击前往班费收缴`"
          @click="jump('batches')"
        >
          待收班费 {{ formatMoneyCompact(metrics.pendingReceivable) }}
        </button>
        <button
          v-if="metrics.pendingBudget > 0"
          type="button"
          class="eq-note-chip is-brass"
          :title="`待批预算 ${formatMoneyCompact(metrics.pendingBudget)}，点击前往专项预算`"
          @click="jump('budgets')"
        >
          待批预算 {{ formatMoneyCompact(metrics.pendingBudget) }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.eq-bar { width: 100%; min-width: 0; max-width: 100%; background-color: var(--stage-dark); border-top: 1px solid var(--stage-hairline); padding-top: 16px; display: flex; flex-direction: column; gap: 12px; }
.eq-head, .eq-footer { display: flex; align-items: center; justify-content: space-between; gap: 8px 16px; flex-wrap: wrap; min-width: 0; }
.eq-head { font-size: 11.5px; color: var(--stage-muted); align-items: baseline; }
.eq-title-group, .eq-axis-readout, .eq-legend, .eq-pending-notes { display: inline-flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }
.eq-kicker, .eq-leg-val { color: var(--stage-ink); font-weight: 600; }
.eq-kicker, .eq-title-formula, .eq-side--out, .eq-side--bal { white-space: nowrap; }
.eq-kicker { letter-spacing: 0.03em; }
.eq-sep { opacity: 0.35; }
.eq-side--out { color: #DF96AA; transition: opacity 180ms var(--ease-snap), filter 180ms var(--ease-snap); }
.eq-side--out strong, .eq-side--bal strong { font-weight: 700; }
.eq-side--bal { color: var(--jade-bright); transition: opacity 180ms var(--ease-snap), filter 180ms var(--ease-snap); }
.eq-side--out.is-dim, .eq-side--bal.is-dim { opacity: 0.42; }
.eq-side--out.is-lit, .eq-side--bal.is-lit { filter: brightness(1.12); }
.eq-grid { display: grid; grid-template-columns: minmax(156px, max-content) minmax(0, 1fr); column-gap: 14px; row-gap: 6px; align-items: stretch; min-width: 0; }
.eq-ruler { position: relative; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.eq-ruler-labels { position: relative; height: 13px; font-size: 10px; color: var(--stage-muted); opacity: 0.88; }
.eq-mark { position: absolute; top: 0; transform: translateX(-50%); white-space: nowrap; }
.eq-mark:first-child { transform: translateX(0); }
.eq-mark:last-child { transform: translateX(-100%); }
.eq-ruler-svg { width: 100%; height: 14px; display: block; overflow: visible; }
.eq-tick-base, .eq-tick-major, .eq-tick-minor { stroke-width: 1; vector-effect: non-scaling-stroke; }
.eq-tick-base { stroke: var(--stage-hairline); }
.eq-tick-major { stroke: rgba(196, 210, 230, 0.46); }
.eq-tick-minor { stroke: rgba(196, 210, 230, 0.2); }
.eq-row-labels, .eq-bars-stage { position: relative; display: flex; flex-direction: column; gap: 8px; padding-bottom: 18px; min-width: 0; }
.eq-row-labels.has-dual-pins, .eq-bars-stage.has-dual-pins { padding-bottom: 36px; }
.eq-pole-label { height: 24px; display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 11px; color: var(--stage-muted); white-space: nowrap; padding-right: 8px; border-right: 1px solid rgba(196, 210, 230, 0.14); }
.eq-pole-code { letter-spacing: 0.03em; opacity: 0.85; }
.eq-pole-sum { color: var(--stage-ink); font-weight: 600; text-align: right; }
.eq-track { position: relative; height: 24px; width: 100%; display: flex; align-items: stretch; background-color: rgba(26, 46, 76, 0.7); border: 1px solid rgba(196, 210, 230, 0.18); min-width: 0; }
.eq-seg { position: relative; height: 100%; display: inline-flex; align-items: center; padding: 0 7px; overflow: hidden; min-width: 0; flex: 0 0 auto; border-radius: 0; transform-origin: left center; animation: eq-seg-stretch 560ms var(--ease-out-expo) calc(var(--seg-idx, 0) * 55ms) backwards; transition: width 420ms var(--ease-editorial), opacity 180ms var(--ease-snap), filter 180ms var(--ease-snap), box-shadow 180ms var(--ease-snap); }
.eq-seg.is-clickable, .eq-leg-item.is-clickable, .eq-risk-wedge, .eq-note-chip { cursor: pointer; }
.eq-seg.is-dim { opacity: 0.28; filter: saturate(0.72); }
.eq-seg.is-lit { opacity: 1; box-shadow: inset 0 0 0 1px rgba(244, 246, 250, 0.94), 0 0 12px rgba(207, 175, 112, 0.18); filter: brightness(1.1); z-index: 2; }
.eq-seg--opening { background-color: #3E5F8F; background-image: repeating-linear-gradient(-45deg, rgba(91, 130, 184, 0.88) 0 3px, rgba(40, 75, 126, 0.92) 3px 6px); border-right: 1px solid rgba(18, 33, 56, 0.65); }
.eq-seg--fee, .eq-swatch--fee { background-color: var(--jade-bright); }
.eq-seg--expense, .eq-swatch--expense { background-color: #9E3357; }
.eq-seg--committed { background-color: rgba(207, 175, 112, 0.18); box-shadow: inset 0 0 0 1px var(--brass-bright); }
.eq-seg--free { background-color: rgba(107, 179, 160, 0.09); background-image: linear-gradient(90deg, rgba(196, 210, 230, 0.1) 1px, transparent 1px); background-size: 8px 100%; }
.eq-seg-txt { font-size: 11px; font-weight: 600; color: var(--stage-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; pointer-events: none; animation: eq-txt-reveal 260ms var(--ease-editorial) calc(200ms + var(--seg-idx, 0) * 55ms) backwards; }
.eq-seg-txt.is-dark { color: var(--stage-dark); }
.eq-seg-txt.is-brass { color: var(--brass-bright); }
.eq-seg-txt.is-muted { color: var(--stage-muted); font-weight: 500; }
.eq-risk-wedge { position: absolute; top: 0; bottom: 0; min-width: 12px; z-index: 3; border: 1px solid var(--accent-bright); border-radius: 0; background-image: repeating-linear-gradient(-45deg, rgba(142, 27, 58, 0.9) 0 3px, rgba(18, 33, 56, 0.88) 3px 6px); transform-origin: left center; animation: eq-seg-stretch 520ms var(--ease-out-expo) 180ms backwards; transition: left 420ms var(--ease-editorial), width 420ms var(--ease-editorial), opacity 180ms var(--ease-snap), filter 180ms var(--ease-snap), box-shadow 180ms var(--ease-snap); }
.eq-risk-wedge.is-dim { opacity: 0.3; filter: saturate(0.72); }
.eq-risk-wedge.is-lit { filter: brightness(1.12); box-shadow: 0 0 0 1px var(--stage-ink), 0 0 10px rgba(200, 90, 124, 0.36); }
.eq-risk-tag { position: absolute; top: calc(100% + 3px); transform: translateX(calc(-1% * var(--risk-pct, 100))); z-index: 4; padding: 1px 5px; font-size: 9.5px; line-height: 1.25; font-weight: 600; color: #FFFFFF; background-color: var(--danger); border: 1px solid rgba(200, 90, 124, 0.45); white-space: nowrap; pointer-events: none; transition: left 420ms var(--ease-editorial), opacity 180ms var(--ease-snap), border-color 180ms var(--ease-snap), box-shadow 180ms var(--ease-snap); }
.eq-risk-tag.is-dim { opacity: 0.3; }
.eq-risk-tag.is-lit { border-color: rgba(244, 246, 250, 0.85); box-shadow: 0 0 10px rgba(200, 90, 124, 0.35); }
.eq-caliper { position: absolute; top: -6px; height: 68px; width: 1px; transform: translateX(-0.5px); pointer-events: none; z-index: 4; display: flex; flex-direction: column; align-items: center; transition: left 420ms var(--ease-editorial), opacity 180ms var(--ease-snap); }
.eq-bars-stage.has-focus .eq-caliper { opacity: 0.52; }
.eq-caliper-line { flex: 1 1 auto; width: 1px; background-color: var(--stage-ink); }
.eq-caliper-cap { width: 5px; height: 2px; background-color: var(--stage-ink); flex-shrink: 0; }
.eq-warn-pin { position: absolute; top: 32px; bottom: 0; width: 0; pointer-events: none; z-index: 3; animation: eq-pin-fade 360ms var(--ease-editorial) 240ms backwards; transition: left 420ms var(--ease-editorial), opacity 180ms var(--ease-snap); }
.eq-warn-line { position: absolute; top: 0; bottom: 14px; left: 0; border-left: 1px dashed var(--brass-bright); box-shadow: 0 0 8px rgba(207, 175, 112, 0.44), 0 0 2px rgba(207, 175, 112, 0.68); }
.eq-warn-line::before { content: ''; position: absolute; top: -2px; left: -3px; width: 5px; height: 2px; background-color: var(--brass-bright); box-shadow: 0 0 6px rgba(207, 175, 112, 0.72); }
.eq-warn-line::after { content: ''; position: absolute; top: 0; bottom: 0; left: -2px; width: 3px; background: linear-gradient(180deg, rgba(207, 175, 112, 0.32) 0%, rgba(207, 175, 112, 0.06) 100%); }
.eq-warn-label { position: absolute; bottom: 0; left: 0; transform: translateX(calc(-1% * var(--warn-pct, 100))); padding: 1px 5px; background-color: rgba(18, 33, 56, 0.94); border: 1px solid rgba(207, 175, 112, 0.34); box-shadow: 0 0 10px rgba(207, 175, 112, 0.14); font-size: 10px; line-height: 1.2; color: var(--brass-bright); white-space: nowrap; }
.eq-warn-pin.is-breached .eq-warn-line { border-left-color: var(--accent-bright); box-shadow: 0 0 8px rgba(200, 90, 124, 0.5), 0 0 2px rgba(200, 90, 124, 0.72); }
.eq-warn-pin.is-breached .eq-warn-line::before { background-color: var(--accent-bright); box-shadow: 0 0 6px rgba(200, 90, 124, 0.76); }
.eq-warn-pin.is-breached .eq-warn-line::after { background: linear-gradient(180deg, rgba(200, 90, 124, 0.34) 0%, rgba(200, 90, 124, 0.06) 100%); }
.eq-warn-pin.is-breached .eq-warn-label { color: #DF96AA; border-color: rgba(200, 90, 124, 0.42); box-shadow: 0 0 10px rgba(200, 90, 124, 0.16); }
.eq-legend { gap: 6px; }
.eq-leg-item { display: inline-flex; align-items: center; gap: 6px; padding: 3px 8px; font-size: 11.5px; color: var(--stage-muted); border: 1px solid rgba(196, 210, 230, 0.14); background-color: rgba(26, 46, 76, 0.48); border-radius: 0; white-space: nowrap; flex-shrink: 0; transition: background-color 180ms var(--ease-snap), border-color 180ms var(--ease-snap), color 180ms var(--ease-snap), opacity 180ms var(--ease-snap), box-shadow 180ms var(--ease-snap); }
.eq-leg-item.is-dim { opacity: 0.36; }
.eq-leg-item.is-lit, .eq-leg-item.is-clickable:hover { color: var(--stage-ink); border-color: rgba(107, 179, 160, 0.52); background-color: rgba(91, 130, 184, 0.2); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12); }
.eq-leg-pct { opacity: 0.74; }
.eq-swatch { width: 8px; height: 8px; display: inline-block; flex-shrink: 0; border-radius: 0; }
.eq-swatch--opening { background-color: var(--tech-blue-bright); border: 1px solid rgba(244, 246, 250, 0.4); }
.eq-swatch--committed { background-color: rgba(207, 175, 112, 0.24); border: 1px solid var(--brass-bright); }
.eq-swatch--risk { background-image: repeating-linear-gradient(-45deg, #8E1B3A 0 2px, #122138 2px 4px); border: 1px solid var(--accent-bright); }
.eq-swatch--free { background-color: rgba(196, 210, 230, 0.16); border: 1px solid rgba(196, 210, 230, 0.34); }
.eq-pending-notes { gap: 6px; margin-left: auto; }
.eq-note-chip { padding: 3px 8px; font-size: 11px; border: 1px dashed currentColor; border-radius: 0; white-space: nowrap; transition: background-color 140ms var(--ease-snap); }
.eq-note-chip.is-sage { color: var(--jade-bright); background-color: rgba(107, 179, 160, 0.1); }
.eq-note-chip.is-sage:hover { background-color: rgba(107, 179, 160, 0.2); }
.eq-note-chip.is-brass { color: var(--brass-bright); background-color: rgba(207, 175, 112, 0.1); }
.eq-note-chip.is-brass:hover { background-color: rgba(207, 175, 112, 0.2); }
@keyframes eq-seg-stretch {
  from { transform: scaleX(0); }
  to { transform: scaleX(1); }
}
@keyframes eq-txt-reveal {
  from { opacity: 0; }
  to { opacity: 1; }
}
@keyframes eq-pin-fade {
  from { opacity: 0; }
  to { opacity: 1; }
}
@media (max-width: 640px) {
  .eq-grid { grid-template-columns: minmax(0, 1fr); row-gap: 4px; }
  .eq-ruler-spacer, .eq-row-labels, .eq-seg-txt, .eq-risk-tag { display: none; }
  .eq-head, .eq-leg-item { font-size: 10.5px; }
  .eq-leg-item { padding: 3px 6px; }
  .eq-pending-notes { margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .eq-seg, .eq-seg-txt, .eq-risk-wedge, .eq-warn-pin { animation: none; }
  .eq-side--out, .eq-side--bal, .eq-seg, .eq-risk-wedge, .eq-risk-tag, .eq-caliper, .eq-warn-pin, .eq-leg-item, .eq-note-chip { transition: none; }
}
</style>
