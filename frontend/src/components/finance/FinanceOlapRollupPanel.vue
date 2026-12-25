<script setup>
import { computed } from 'vue'
import { Calendar, RefreshCw, Layers } from 'lucide-vue-next'
import { getCappedStaggerMs } from '../../composables/useMotion'
import { formatMoney } from '../../utils/format'

const props = defineProps({
  olapData: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  selectedMonth: { type: String, default: '' },
  classInfo: { type: Object, default: () => ({ class_name: '' }) },
  periodSummary: { type: Object, default: null },
  categoryRows: { type: Array, default: null },
  availableMonths: { type: Array, default: null },
})

const emit = defineEmits(['select-month', 'refresh'])

const OLAP_STATUS_LABEL = {
  APPROVED: '已核销',
  PENDING: '待审核',
  REJECTED: '已驳回',
}

function formatSignedMoney(val) {
  const num = Number(val ?? 0)
  if (!Number.isFinite(num) || Math.abs(num) < 0.005) return '¥0.00'
  return num > 0 ? `+${formatMoney(num)}` : formatMoney(num)
}

const resolvedAvailableMonths = computed(() => {
  if (Array.isArray(props.availableMonths)) return props.availableMonths
  const raw = Array.isArray(props.olapData?.available_months) ? props.olapData.available_months : []
  return [...raw].filter(Boolean).sort((a, b) => String(b).localeCompare(String(a)))
})

const resolvedPeriodSummary = computed(() => {
  if (props.periodSummary) return props.periodSummary
  const ps = props.olapData?.period_summary || null
  const isSingleMonth = Boolean(props.selectedMonth)
  const openingAmount = isSingleMonth
    ? Number(ps?.opening_balance ?? 0)
    : Number(ps?.opening_carryover ?? 0)
  const incomeTotal = Number(ps?.income_total ?? 0)
  const expenseTotal = Number(ps?.expense_total ?? 0)
  const netCashflow = Number(ps?.net_cashflow ?? (incomeTotal - expenseTotal))
  const closingBalance = Number(ps?.closing_balance ?? 0)
  const transCount = Number(ps?.trans_count ?? 0)
  return {
    isSingleMonth,
    monthLabel: isSingleMonth ? props.selectedMonth : '全部周期',
    openingAmount,
    openingSub: isSingleMonth ? '截至上月末账户结余' : '建账期初结转（含于累计收入）',
    incomeTotal,
    incomeSub: isSingleMonth ? `${props.selectedMonth} 单月入账` : `含期初结转，共 ${transCount} 笔流水`,
    expenseTotal,
    expenseSub: isSingleMonth ? `${props.selectedMonth} 单月核销支出` : '累计已核销报销支出',
    closingBalance,
    netCashflow,
    transCount,
  }
})

const resolvedCategoryRows = computed(() => {
  if (Array.isArray(props.categoryRows)) return props.categoryRows
  const raw = Array.isArray(props.olapData?.category_rollup) ? props.olapData.category_rollup : []
  return raw.map((row, idx) => {
    const isGrand = Number(row.is_grand_total) === 1
    const isSub = Number(row.is_subtotal) === 1 && !isGrand
    const rawStatus = String(row.audit_status || '')
    const statusLabel = isGrand
      ? '全班决算总计'
      : isSub
        ? '科目小计'
        : OLAP_STATUS_LABEL[rawStatus.toUpperCase()] || rawStatus || '—'
    return {
      key: `${row.budget_category || 'all'}-${rawStatus || 'sub'}-${idx}`,
      category: String(row.budget_category || '未分类'),
      statusLabel,
      rawStatus: rawStatus.toUpperCase(),
      isGrand,
      isSub,
      claimCount: Number(row.claim_count || 0),
      totalAmount: Number(row.total_claim_amount || 0),
      approvedAmount: Number(row.approved_amount || 0),
      avgAmount: Number(row.avg_claim_amount || 0),
    }
  })
})

const olapMonthlyRows = computed(() => {
  const raw = Array.isArray(props.olapData?.monthly_rollup) ? props.olapData.monthly_rollup : []
  return raw.map((row, idx) => ({
    key: `${row.month_key || 'row'}-${idx}`,
    monthKey: String(row.month_key || ''),
    isGrand: Number(row.is_grand_total) === 1,
    transCount: Number(row.trans_count || 0),
    openingBalance: Number(row.opening_balance || 0),
    incomeTotal: Number(row.income_total || 0),
    expenseTotal: Number(row.expense_total || 0),
    netCashflow: Number(row.net_cashflow || 0),
    closingBalance: Number(row.closing_balance || 0),
  }))
})

function handleMonthSelectChange(event) {
  emit('select-month', String(event?.target?.value || ''))
}

function handleToggleMonthRow(row) {
  if (!row || row.isGrand || !row.monthKey) return
  const nextMonth = props.selectedMonth === row.monthKey ? '' : row.monthKey
  emit('select-month', nextMonth)
}
</script>

<template>
  <section class="olap-panel" aria-label="月度与科目决算汇总">
    <div class="olap-toolbar">
      <div class="olap-heading">
        <div class="olap-title-row">
          <Layers :size="16" class="olap-title-icon" aria-hidden="true" />
          <h2 class="olap-title">月度与科目决算汇总</h2>
          <span class="ed-tag is-tech">OLAP ROLLUP</span>
          <span class="ed-tag is-muted">{{ classInfo?.class_name || '' }}</span>
        </div>
        <p class="olap-sub">
          基于 <code>GROUP BY ... WITH ROLLUP</code> 实时聚合当前班级分科目报销决算与月度滚动现金流
        </p>
      </div>
      <div class="olap-controls">
        <label class="olap-month-wrap" aria-label="选择决算统计周期">
          <Calendar :size="14" class="olap-month-icon" aria-hidden="true" />
          <select
            :value="selectedMonth"
            class="ed-select olap-month-select tabular-nums"
            :disabled="loading"
            @change="handleMonthSelectChange"
          >
            <option value="">全部周期</option>
            <option v-for="m in resolvedAvailableMonths" :key="m" :value="m">{{ m }}</option>
          </select>
        </label>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="loading"
          @click="emit('refresh')"
        >
          <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
          <span>{{ loading ? '统计中…' : '刷新决算' }}</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="olap-error-banner" role="alert">
      <span>{{ error }}</span>
      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="emit('refresh')">重试</button>
    </div>

    <div class="olap-kpi-grid" aria-label="核心决算指标">
      <article
        class="olap-kpi-card olap-kpi-card--opening"
        :style="{ '--olap-delay': `${getCappedStaggerMs(0, 48, 220)}ms` }"
      >
        <span class="olap-kpi-label">期初结转</span>
        <strong class="olap-kpi-val mono-meta tabular-nums" :title="formatMoney(resolvedPeriodSummary.openingAmount)">
          {{ formatMoney(resolvedPeriodSummary.openingAmount) }}
        </strong>
        <span class="olap-kpi-sub">{{ resolvedPeriodSummary.openingSub }}</span>
      </article>
      <article
        class="olap-kpi-card olap-kpi-card--income"
        :style="{ '--olap-delay': `${getCappedStaggerMs(1, 48, 220)}ms` }"
      >
        <span class="olap-kpi-label">本期收入</span>
        <strong class="olap-kpi-val is-jade mono-meta tabular-nums" :title="formatMoney(resolvedPeriodSummary.incomeTotal)">
          +{{ formatMoney(resolvedPeriodSummary.incomeTotal) }}
        </strong>
        <span class="olap-kpi-sub">{{ resolvedPeriodSummary.incomeSub }}</span>
      </article>
      <article
        class="olap-kpi-card olap-kpi-card--expense"
        :style="{ '--olap-delay': `${getCappedStaggerMs(2, 48, 220)}ms` }"
      >
        <span class="olap-kpi-label">本期支出</span>
        <strong class="olap-kpi-val is-accent mono-meta tabular-nums" :title="formatMoney(resolvedPeriodSummary.expenseTotal)">
          &minus;{{ formatMoney(resolvedPeriodSummary.expenseTotal) }}
        </strong>
        <span class="olap-kpi-sub">{{ resolvedPeriodSummary.expenseSub }}</span>
      </article>
      <article
        class="olap-kpi-card olap-kpi-card--closing"
        :style="{ '--olap-delay': `${getCappedStaggerMs(3, 48, 220)}ms` }"
      >
        <span class="olap-kpi-label">期末结余</span>
        <strong class="olap-kpi-val is-tech mono-meta tabular-nums" :title="formatMoney(resolvedPeriodSummary.closingBalance)">
          {{ formatMoney(resolvedPeriodSummary.closingBalance) }}
        </strong>
        <span class="olap-kpi-sub tabular-nums">
          本期净变动 {{ formatSignedMoney(resolvedPeriodSummary.netCashflow) }}
        </span>
      </article>
    </div>

    <div class="olap-tables-stack">
      <div class="olap-card">
        <div class="olap-card-head">
          <h3 class="olap-card-title">分预算科目执行决算表（{{ resolvedPeriodSummary.monthLabel }}）</h3>
          <span class="mono-meta text-muted tabular-nums">共 {{ resolvedCategoryRows.length }} 条 ROLLUP 聚合行</span>
        </div>
        <div class="ed-table-wrap olap-table-wrap">
          <table class="ed-table olap-table">
            <thead>
              <tr>
                <th>预算科目</th>
                <th>状态 / 聚合层级</th>
                <th class="num-col">申报笔数</th>
                <th class="num-col">申报总额</th>
                <th class="num-col">已核销金额</th>
                <th class="num-col">笔均金额</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="resolvedCategoryRows.length === 0">
                <td colspan="6" class="olap-empty-cell">
                  {{ loading ? '正在聚合分科目决算数据…' : '所选统计周期内暂无报销科目发生额' }}
                </td>
              </tr>
              <tr
                v-for="row in resolvedCategoryRows"
                :key="row.key"
                :class="{ 'is-subtotal-row': row.isSub, 'is-grand-row': row.isGrand }"
              >
                <td class="olap-cat-cell">
                  <strong>{{ row.category }}</strong>
                </td>
                <td>
                  <span
                    class="ed-tag"
                    :class="
                      row.isGrand
                        ? 'is-tech'
                        : row.isSub
                          ? 'is-muted'
                          : row.rawStatus === 'APPROVED'
                            ? 'is-jade'
                            : row.rawStatus === 'REJECTED'
                              ? 'is-accent'
                              : 'is-brass'
                    "
                  >
                    {{ row.statusLabel }}
                  </span>
                </td>
                <td class="num-col mono-meta tabular-nums">{{ row.claimCount }} 笔</td>
                <td class="num-col mono-meta tabular-nums">{{ formatMoney(row.totalAmount) }}</td>
                <td class="num-col mono-meta tabular-nums" :class="{ 'text-jade': row.approvedAmount > 0 }">
                  {{ formatMoney(row.approvedAmount) }}
                </td>
                <td class="num-col mono-meta tabular-nums">{{ formatMoney(row.avgAmount) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="olap-card">
        <div class="olap-card-head">
          <h3 class="olap-card-title">月度收支与滚动结余汇总</h3>
          <span class="mono-meta text-muted">点击任意月份行可联动筛选单月决算</span>
        </div>
        <div class="ed-table-wrap olap-table-wrap">
          <table class="ed-table olap-table">
            <thead>
              <tr>
                <th>统计月份</th>
                <th class="num-col">流水笔数</th>
                <th class="num-col">期初余额</th>
                <th class="num-col">本期收入</th>
                <th class="num-col">本期支出</th>
                <th class="num-col">本期净现金流</th>
                <th class="num-col">期末结余</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="olapMonthlyRows.length === 0">
                <td colspan="7" class="olap-empty-cell">
                  {{ loading ? '正在聚合月度收支流水…' : '当前班级暂无月度流水汇总记录' }}
                </td>
              </tr>
              <tr
                v-for="m in olapMonthlyRows"
                :key="m.key"
                :class="{
                  'is-grand-row': m.isGrand,
                  'is-month-clickable': !m.isGrand,
                  'is-month-selected': !m.isGrand && selectedMonth === m.monthKey,
                }"
                :tabindex="!m.isGrand ? 0 : undefined"
                :aria-selected="!m.isGrand ? String(selectedMonth === m.monthKey) : undefined"
                @click="handleToggleMonthRow(m)"
                @keydown.enter.prevent="handleToggleMonthRow(m)"
                @keydown.space.prevent="handleToggleMonthRow(m)"
              >
                <td class="mono-meta tabular-nums">
                  <strong>{{ m.monthKey }}</strong>
                </td>
                <td class="num-col mono-meta tabular-nums">{{ m.transCount }} 笔</td>
                <td class="num-col mono-meta tabular-nums">{{ formatMoney(m.openingBalance) }}</td>
                <td class="num-col mono-meta tabular-nums text-jade">+{{ formatMoney(m.incomeTotal) }}</td>
                <td class="num-col mono-meta tabular-nums text-accent">&minus;{{ formatMoney(m.expenseTotal) }}</td>
                <td
                  class="num-col mono-meta tabular-nums"
                  :class="m.netCashflow >= 0 ? 'text-tech' : 'text-accent'"
                >
                  {{ formatSignedMoney(m.netCashflow) }}
                </td>
                <td class="num-col mono-meta tabular-nums olap-bal-strong">{{ formatMoney(m.closingBalance) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
@keyframes olapCardReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}
.olap-panel { display: flex; flex-direction: column; gap: 16px; min-width: 0; max-width: 100%; }
.olap-toolbar { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px 16px; flex-wrap: wrap; padding: 14px 16px; background-color: var(--surface-card); border: 1px solid var(--border-default); border-top: 2px solid var(--tech-blue); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }
.olap-heading { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.olap-title-row { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.olap-title-icon { color: var(--tech-blue); flex-shrink: 0; }
.olap-title { margin: 0; font-size: 17px; font-weight: 700; color: var(--ink-primary); }
.olap-sub { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--ink-secondary); }
.olap-sub code { font-family: var(--font-mono); font-size: 12px; color: var(--tech-blue); background-color: var(--bg-subtle); padding: 1px 5px; }
.olap-controls { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.olap-month-wrap { position: relative; display: inline-flex; align-items: center; }
.olap-month-icon { position: absolute; left: 9px; color: var(--ink-muted); pointer-events: none; }
.olap-month-select { height: 32px; min-width: 132px; padding: 0 28px 0 28px; font-size: 12.5px; font-weight: 600; }
.olap-error-banner { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 14px; font-size: 13px; color: var(--accent); background-color: var(--accent-soft); border: 1px solid var(--accent-border); }
.olap-kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.olap-kpi-card { position: relative; overflow: hidden; display: flex; flex-direction: column; gap: 5px; padding: 14px 16px; background: linear-gradient(180deg, var(--surface-card) 0%, #FAF8F4 100%); border: 1px solid var(--border-default); border-top: 2px solid var(--olap-accent, var(--tech-blue)); box-shadow: var(--shadow-inset-top), var(--shadow-card-rest); min-width: 0; animation: olapCardReveal 340ms var(--ease-out-expo) var(--olap-delay, 0ms) both; transition: transform 200ms var(--ease-out-expo), border-color 180ms var(--ease-editorial), box-shadow 220ms var(--ease-out-expo); }
.olap-kpi-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px; pointer-events: none; background: linear-gradient(90deg, var(--olap-accent, var(--tech-blue)) 0%, var(--olap-accent-bright, rgba(91, 130, 184, 0.85)) 55%, rgba(255, 255, 255, 0) 100%); opacity: 0; transform: scaleX(0.32); transform-origin: left center; transition: opacity 200ms var(--ease-editorial), transform 280ms var(--ease-out-expo); }
.olap-kpi-card:hover { transform: translate3d(0, -2px, 0); border-color: var(--border-strong); box-shadow: var(--shadow-inset-top), var(--shadow-card-lift); }
.olap-kpi-card:hover::before { opacity: 1; transform: scaleX(1); }
.olap-kpi-card--opening { --olap-accent: var(--brass); --olap-accent-bright: var(--brass-bright); }
.olap-kpi-card--income { --olap-accent: var(--jade); --olap-accent-bright: var(--jade-bright); }
.olap-kpi-card--expense { --olap-accent: var(--accent); --olap-accent-bright: var(--accent-bright); }
.olap-kpi-card--closing { --olap-accent: var(--tech-blue); --olap-accent-bright: var(--tech-blue-bright); }
.olap-kpi-label { font-size: 12px; font-weight: 600; color: var(--ink-secondary); }
.olap-kpi-val { font-size: 21px; font-weight: 700; line-height: 1.2; color: var(--ink-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.olap-kpi-val.is-jade { color: var(--jade); }
.olap-kpi-val.is-accent { color: var(--accent); }
.olap-kpi-val.is-tech { color: var(--tech-blue); }
.olap-kpi-sub { font-size: 12px; color: var(--ink-muted); line-height: 1.4; }
.olap-tables-stack { display: flex; flex-direction: column; gap: 14px; }
.olap-card { background-color: var(--surface-card); border: 1px solid var(--hairline); box-shadow: var(--shadow-inset-top), var(--shadow-card-rest); display: flex; flex-direction: column; min-width: 0; }
.olap-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 11px 14px; background-color: var(--bg-subtle); border-bottom: 1px solid var(--hairline); }
.olap-card-title { margin: 0; font-size: 14px; font-weight: 700; color: var(--ink-primary); }
.olap-table-wrap { overflow-x: auto; }
.olap-table { width: 100%; min-width: 620px; border-collapse: collapse; }
.olap-table thead th, .olap-table tbody td { padding: 10px 13px; }
.olap-table thead th { background-color: #F4F2EC; color: var(--ink-secondary); font-size: 12px; font-weight: 700; letter-spacing: 0.02em; border-top: none; border-bottom: 1px solid var(--border-strong); }
.olap-table th.num-col, .olap-table td.num-col { text-align: right; font-variant-numeric: tabular-nums lining-nums; font-feature-settings: var(--font-feature-num); white-space: nowrap; }
.olap-table tbody td { border-bottom: 1px solid var(--border-subtle); transition: background-color 150ms var(--ease-editorial), color 150ms var(--ease-editorial); }
.olap-table tbody tr:nth-child(even):not(.is-subtotal-row):not(.is-grand-row):not(.is-month-selected) td { background-color: rgba(245, 244, 240, 0.62); }
.olap-table tbody tr:hover:not(.is-grand-row):not(.is-month-selected) td { background-color: var(--surface-hover); }
.olap-cat-cell { font-weight: 600; color: var(--ink-primary); }
.olap-empty-cell { text-align: center; padding: 20px 12px !important; color: var(--ink-muted); font-size: 13px; }
.olap-table tbody tr.is-subtotal-row td { background-color: #EFECE5; color: var(--ink-primary); font-weight: 600; border-top: 1px solid var(--border-default); border-bottom: 1px solid var(--border-default); }
.olap-table tbody tr.is-subtotal-row .olap-cat-cell { color: var(--tech-blue); }
.olap-table tbody tr.is-grand-row td { background-color: #E5ECF5; color: var(--tech-blue); font-weight: 700; border-top: 2px solid var(--tech-blue); border-bottom: 1px solid var(--border-brand-navy); }
.olap-table tbody tr.is-grand-row .olap-cat-cell { color: var(--tech-blue); letter-spacing: 0.01em; }
.olap-table tbody tr.is-month-clickable { cursor: pointer; }
.olap-table tbody tr.is-month-clickable:focus-visible { outline: 2px solid var(--tech-blue); outline-offset: -2px; }
.olap-table tbody tr.is-month-clickable:focus-visible:not(.is-month-selected) td { background-color: var(--surface-hover); }
.olap-table tbody tr.is-month-selected td { background-color: var(--accent-soft); border-top: 1px solid var(--accent-border); border-bottom: 1px solid var(--accent-border); }
.olap-bal-strong { font-weight: 700; color: var(--ink-primary); }
@media (max-width: 1080px) {
  .olap-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .olap-kpi-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .olap-kpi-card, .olap-kpi-card::before, .olap-table tbody td { transition: none; }
  .olap-kpi-card { animation: none; opacity: 1; }
  .olap-kpi-card:hover { transform: none; }
}
</style>
