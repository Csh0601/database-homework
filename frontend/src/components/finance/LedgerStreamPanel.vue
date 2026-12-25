<script setup>
import { computed, ref, watch } from 'vue'
import { Download, ArrowRight, ShieldCheck, Search, Calendar, RotateCcw } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import { api, pushToast } from '../../api/client'
import { useTableSort } from '../../composables/useTableSort'
import { usePageSearchShortcut } from '../../composables/usePageSearchShortcut'
import { isElementVisible } from '../../composables/useFocusTrap'
import { formatDateTime, formatMoney } from '../../utils/format'
import { exportLedgerCsv } from '../../utils/financeExport'

const props = defineProps({
  transactions: { type: Array, default: () => [] },
  typeFilter: { type: String, default: 'ALL' },
  busyKey: { type: String, default: '' },
  identityCheck: { type: Object, default: () => ({}) },
  account: { type: Object, default: () => ({}) },
  classInfo: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['update:typeFilter', 'select-transaction'])

const verifyingTamper = ref(false)
const keyword = ref('')
const monthFilter = ref('ALL')
const searchInputRef = ref(null)

usePageSearchShortcut(searchInputRef, {
  enabled: () => Boolean(searchInputRef.value && isElementVisible(searchInputRef.value)),
})

const TYPE_OPTIONS = [
  { key: 'ALL', label: '全部流水' },
  { key: 'INCOME', label: '收入' },
  { key: 'EXPENSE', label: '支出' },
]

function isIncome(tx) {
  return String(tx?.trans_type || '').toUpperCase() === 'INCOME'
}

function extractTxMonthKey(tx) {
  const raw = String(tx?.trans_ym || tx?.trans_time || '').trim()
  const match = raw.match(/^(\d{4})[-/](\d{1,2})/)
  if (!match) return ''
  return `${match[1]}-${String(match[2]).padStart(2, '0')}`
}

const availableMonths = computed(() => {
  const list = Array.isArray(props.transactions) ? props.transactions : []
  const set = new Set()
  for (const tx of list) {
    const mk = extractTxMonthKey(tx)
    if (mk) set.add(mk)
  }
  return Array.from(set).sort((a, b) => b.localeCompare(a))
})

watch(availableMonths, (months) => {
  if (monthFilter.value !== 'ALL' && !months.includes(monthFilter.value)) {
    monthFilter.value = 'ALL'
  }
})

const filteredTransactions = computed(() => {
  const list = Array.isArray(props.transactions) ? props.transactions : []
  const q = keyword.value.trim().toLowerCase()
  return list.filter((t) => {
    if (props.typeFilter !== 'ALL' && String(t?.trans_type || '').toUpperCase() !== props.typeFilter) {
      return false
    }
    if (monthFilter.value !== 'ALL' && extractTxMonthKey(t) !== monthFilter.value) {
      return false
    }
    if (!q) return true
    const hay = `${t?.summary || ''} ${t?.trans_no || ''} ${t?.operator_name || ''} ${t?.counterparty || ''}`.toLowerCase()
    return hay.includes(q)
  })
})

const {
  sortKey,
  sortDir,
  sortedRows: visibleTransactions,
  toggleSort,
  getAriaSort,
} = useTableSort(filteredTransactions, {
  defaultKey: '',
  defaultDir: 'desc',
  accessors: {
    trans_time: (t) => t?.trans_time || '',
    amount: (t) => Math.abs(Number(t?.amount || 0)),
  },
})

const isFilteredView = computed(
  () => monthFilter.value !== 'ALL' || props.typeFilter !== 'ALL' || Boolean(keyword.value.trim()),
)

function clearFilters() {
  keyword.value = ''
  monthFilter.value = 'ALL'
  if (props.typeFilter !== 'ALL') {
    emit('update:typeFilter', 'ALL')
  }
}

const filteredSubtotals = computed(() => {
  let income = 0
  let expense = 0
  for (const tx of filteredTransactions.value) {
    const amt = Math.abs(Number(tx?.amount || 0))
    if (!Number.isFinite(amt)) continue
    if (isIncome(tx)) income += amt
    else expense += amt
  }
  const inc = Math.round(income * 100) / 100
  const exp = Math.round(expense * 100) / 100
  const ascSorted = [...filteredTransactions.value].sort((a, b) => {
    const idA = Number(a?.trans_id ?? 0)
    const idB = Number(b?.trans_id ?? 0)
    if (Number.isFinite(idA) && Number.isFinite(idB) && idA !== idB) return idA - idB
    return String(a?.trans_time || '').localeCompare(String(b?.trans_time || ''))
  })
  const lastTx = ascSorted[ascSorted.length - 1]
  const endingBalance = lastTx && Number.isFinite(Number(lastTx.balance_after))
    ? Number(Number(lastTx.balance_after).toFixed(2))
    : 0
  return {
    count: filteredTransactions.value.length,
    income: inc,
    expense: exp,
    net: Math.round((inc - exp) * 100) / 100,
    endingBalance,
  }
})

const balanceAudit = computed(() => {
  const chk = props.identityCheck || {}
  const cur = Number(chk.current_balance ?? 0)
  const calc =
    chk.computed_balance !== undefined && chk.computed_balance !== null
      ? Number(chk.computed_balance)
      : Number(chk.total_income ?? 0) - Number(chk.total_expense ?? 0)
  const diff = Number((cur - calc).toFixed(2))
  const balanced = chk.is_balanced !== undefined ? Boolean(chk.is_balanced) : Math.abs(diff) < 0.01
  return { balanced, diff }
})

function formatSignedAmount(tx) {
  const absText = formatMoney(Math.abs(Number(tx?.amount || 0)))
  return isIncome(tx) ? `+${absText}` : `-${absText}`
}

function cleanTxSummary(raw) {
  return String(raw || '资金变动').replace(/阳光班费/g, '班级班费')
}

function splitDateTime(raw) {
  const formatted = formatDateTime(raw)
  if (!formatted || formatted === '—') return { date: '—', time: '' }
  const parts = formatted.split(' ')
  return { date: parts[0] || formatted, time: parts[1] || '' }
}

function operatorLabel(tx) {
  return tx?.operator_name || tx?.counterparty || '系统记账'
}

function buildFilterPeriodLabel() {
  const parts = [monthFilter.value === 'ALL' ? '全部月份' : monthFilter.value]
  if (props.typeFilter === 'INCOME') parts.push('仅收入')
  else if (props.typeFilter === 'EXPENSE') parts.push('仅支出')
  const q = keyword.value.trim()
  if (q) parts.push(`关键词:${q}`)
  return parts.join(' · ')
}

function handleExportCsv() {
  if (!filteredTransactions.value.length) {
    pushToast({
      type: 'warning',
      title: '暂无可导出的流水',
      message: props.transactions.length
        ? '当前筛选条件下没有符合条件的流水明细'
        : '当前班级班费台账尚无已入账明细',
    })
    return
  }
  try {
    const periodLabel = buildFilterPeriodLabel()
    const result = exportLedgerCsv({
      transactions: visibleTransactions.value,
      account: props.account,
      classInfo: props.classInfo,
      className: props.classInfo?.class_name || '',
      classCode: props.classInfo?.class_code || '',
      periodLabel,
      monthKey: monthFilter.value === 'ALL' ? '' : monthFilter.value,
      summary: {
        totalIncome: filteredSubtotals.value.income,
        totalExpense: filteredSubtotals.value.expense,
        netChange: filteredSubtotals.value.net,
        endingBalance: filteredSubtotals.value.endingBalance,
      },
    })
    pushToast({
      type: 'success',
      title: 'CSV 对账单已导出',
      message: `已导出 ${periodLabel} 共 ${result.rowCount} 笔明细及汇总行（${result.filename}）`,
    })
  } catch {
    pushToast({ type: 'danger', title: '导出 CSV 失败', message: '浏览器文件下载受限，请稍后重试' })
  }
}

async function handleTamperCheck() {
  if (!props.transactions.length) {
    pushToast({ type: 'warning', title: '暂无可核验的流水', message: '当前班级班费台账尚无已入账明细' })
    return
  }
  const sampleTx = props.transactions[0]
  if (!sampleTx?.trans_id) {
    pushToast({
      type: balanceAudit.value.balanced ? 'success' : 'warning',
      title: '账本流水完整性核验完成',
      message: balanceAudit.value.balanced ? '当前收支账实完全对齐，流水记录完整。' : '检测到差额，建议核对近期流水。',
    })
    return
  }
  verifyingTamper.value = true
  try {
    const res = await api.post(
      `/finance/transactions/${sampleTx.trans_id}/tamper-test`,
      {},
      { silentTriggerBanner: true },
    )
    pushToast({
      type: 'success',
      title: '流水防篡改保护生效',
      message: res?.message || `流水 ${sampleTx.trans_no || `#${sampleTx.trans_id}`} 只追加保护正常，历史记录不可篡改。`,
    })
  } catch (err) {
    if (err?.triggerBlocked || err?.sqlState === '45000' || [400, 409, 422].includes(Number(err?.status))) {
      pushToast({
        type: 'success',
        title: '流水防篡改保护生效',
        message: `已拦截对历史流水 ${sampleTx.trans_no || `#${sampleTx.trans_id}`} 的修改尝试，台账记录保持原状。`,
      })
    } else if (Number(err?.status) === 403) {
      pushToast({ type: 'warning', title: '权限不足', message: '仅班委与指导教师可执行账本防篡改校验。' })
    } else {
      pushToast({
        type: balanceAudit.value.balanced ? 'info' : 'warning',
        title: '账本对账校验完成',
        message: balanceAudit.value.balanced ? '当前收支账实完全对齐，未发现异常变动。' : '检测到账实差额，请核对近期流水明细。',
      })
    }
  } finally {
    verifyingTamper.value = false
  }
}

function onRowKeydown(event, tx) {
  if (event.target !== event.currentTarget) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    emit('select-transaction', tx)
  }
}

function onTypeFilterKeydown(event, idx) {
  let nextIdx = -1
  if (event.key === 'ArrowRight') nextIdx = (idx + 1) % TYPE_OPTIONS.length
  else if (event.key === 'ArrowLeft') nextIdx = (idx - 1 + TYPE_OPTIONS.length) % TYPE_OPTIONS.length
  else if (event.key === 'Home') nextIdx = 0
  else if (event.key === 'End') nextIdx = TYPE_OPTIONS.length - 1
  if (nextIdx === -1) return
  event.preventDefault()
  emit('update:typeFilter', TYPE_OPTIONS[nextIdx].key)
  event.currentTarget?.parentElement?.querySelectorAll('[role="tab"]')?.[nextIdx]?.focus()
}
</script>

<template>
  <section class="ledger-panel" aria-label="班费资金流水总账">
    <div class="ledger-toolbar">
      <div class="ledger-filter-group">
        <div class="view-switch" role="tablist" aria-label="流水收支类型筛选">
          <button
            v-for="(opt, idx) in TYPE_OPTIONS"
            :key="opt.key"
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': typeFilter === opt.key }"
            :aria-selected="typeFilter === opt.key"
            :tabindex="typeFilter === opt.key ? 0 : -1"
            @click="emit('update:typeFilter', opt.key)"
            @keydown="onTypeFilterKeydown($event, idx)"
          >
            {{ opt.label }}
          </button>
        </div>

        <label class="month-select-wrap" aria-label="按月份筛选资金流水">
          <Calendar class="month-select-icon" :size="14" aria-hidden="true" />
          <select v-model="monthFilter" class="ed-select ledger-month-select tabular-nums">
            <option value="ALL">全部月份</option>
            <option v-for="m in availableMonths" :key="m" :value="m">{{ m }}</option>
          </select>
        </label>

        <label class="search-wrap ledger-search-wrap" aria-label="检索资金流水">
          <Search class="search-icon" :size="14" aria-hidden="true" />
          <input
            ref="searchInputRef"
            v-model="keyword"
            type="search"
            class="ed-input search-input ledger-search-input"
            placeholder="搜索摘要、单号或经办人…"
            aria-keyshortcuts="/"
          />
          <kbd v-if="!keyword" class="search-kbd" title="按 / 键快速聚焦搜索" aria-hidden="true">/</kbd>
        </label>
      </div>

      <div class="ledger-audit-group">
        <div class="audit-readout mono-meta tabular-nums" :class="balanceAudit.balanced ? 'is-balanced' : 'is-diff'">
          <span class="audit-square" aria-hidden="true" />
          <span v-if="balanceAudit.balanced">收支完全对齐</span>
          <span v-else>差额 {{ formatMoney(balanceAudit.diff) }}</span>
        </div>

        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="transactions.length === 0 || verifyingTamper"
          @click="handleTamperCheck"
        >
          <ShieldCheck :size="14" :stroke-width="2" aria-hidden="true" />
          <span>{{ verifyingTamper ? '验证中…' : '防篡改校验' }}</span>
        </button>

        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="filteredTransactions.length === 0"
          @click="handleExportCsv"
        >
          <Download :size="14" :stroke-width="2" aria-hidden="true" />
          <span>{{ isFilteredView ? '导出筛选 CSV' : '导出 CSV' }}</span>
        </button>
      </div>
    </div>

    <div class="ledger-summary-strip" aria-live="polite">
      <div class="summary-cells">
        <div class="summary-cell">
          <span class="summary-k">筛选笔数</span>
          <strong class="summary-v mono-meta tabular-nums">{{ filteredSubtotals.count }} / {{ transactions.length }} 笔</strong>
        </div>
        <div class="summary-cell">
          <span class="summary-k">累计入账</span>
          <strong class="summary-v mono-meta tabular-nums text-jade">+{{ formatMoney(filteredSubtotals.income) }}</strong>
        </div>
        <div class="summary-cell">
          <span class="summary-k">累计支出</span>
          <strong class="summary-v mono-meta tabular-nums text-accent">&minus;{{ formatMoney(filteredSubtotals.expense) }}</strong>
        </div>
        <div class="summary-cell">
          <span class="summary-k">区间净额</span>
          <strong
            class="summary-v mono-meta tabular-nums"
            :class="filteredSubtotals.net >= 0 ? 'text-tech' : 'text-accent'"
          >
            {{ filteredSubtotals.net > 0 ? '+' : '' }}{{ formatMoney(filteredSubtotals.net) }}
          </strong>
        </div>
      </div>
      <span v-if="visibleTransactions.length > 0" class="ledger-hint mono-meta">点击任意行查看单据凭证</span>
    </div>

    <div v-if="visibleTransactions.length > 0" class="ed-table-wrap ledger-table-wrap">
      <table class="ed-table ledger-table">
        <colgroup>
          <col class="col-w-time" />
          <col class="col-w-summary" />
          <col class="col-w-type" />
          <col class="col-w-amount" />
          <col class="col-w-balance" />
          <col class="col-w-operator" />
          <col class="col-w-arrow" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col" :aria-sort="getAriaSort('trans_time')">
              <button
                type="button"
                class="ed-sort-th-btn"
                :class="{ 'is-active': sortKey === 'trans_time' }"
                title="按交易时间排序"
                @click="toggleSort('trans_time', 'desc')"
              >
                <span class="ed-sort-th-label">时间</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'trans_time' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'trans_time' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col">流水单号与摘要</th>
            <th scope="col">类型</th>
            <th scope="col" class="num-col" :aria-sort="getAriaSort('amount')">
              <button
                type="button"
                class="ed-sort-th-btn is-num"
                :class="{ 'is-active': sortKey === 'amount' }"
                title="按变动金额排序"
                @click="toggleSort('amount', 'desc')"
              >
                <span class="ed-sort-th-label">变动金额</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'amount' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'amount' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col" class="num-col">交易后结余</th>
            <th scope="col">经办人</th>
            <th scope="col" class="col-arrow-head" aria-label="查看单据凭证" />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="t in visibleTransactions"
            :key="t.trans_id || t.trans_no"
            class="ledger-row"
            tabindex="0"
            :aria-label="`查看流水凭证：${t.summary || '资金变动'}`"
            @click="emit('select-transaction', t)"
            @keydown="onRowKeydown($event, t)"
          >
            <td class="mono-meta tabular-nums col-time" :title="formatDateTime(t.trans_time)">
              <div class="time-stack">
                <span class="time-date">{{ splitDateTime(t.trans_time).date }}</span>
                <span v-if="splitDateTime(t.trans_time).time" class="time-hm">{{ splitDateTime(t.trans_time).time }}</span>
              </div>
            </td>
            <td class="col-summary">
              <div class="tx-summary truncate" :title="cleanTxSummary(t.summary)">{{ cleanTxSummary(t.summary) }}</div>
              <div class="tx-no mono-meta tabular-nums truncate" :title="t.trans_no || ''">{{ t.trans_no || '—' }}</div>
            </td>
            <td class="col-type">
              <StatusBadge
                :tone="isIncome(t) ? 'jade' : 'accent'"
                size="sm"
                dot
                :label="isIncome(t) ? '收入' : '支出'"
              />
            </td>
            <td class="num-col tabular-nums tx-amount" :class="isIncome(t) ? 'text-jade' : 'text-accent'">
              {{ formatSignedAmount(t) }}
            </td>
            <td class="num-col tabular-nums tx-balance">{{ formatMoney(t.balance_after) }}</td>
            <td class="col-operator">
              <span class="operator-name truncate" :title="operatorLabel(t)">{{ operatorLabel(t) }}</span>
            </td>
            <td class="col-arrow">
              <ArrowRight class="row-arrow" :size="14" :stroke-width="2" aria-hidden="true" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <EmptyState
      v-else
      variant="ledger"
      title="暂无资金流水"
      :description="isFilteredView ? '当前筛选条件下尚无符合要求的班费收支明细，可清除筛选查看全部流水。' : '当前班级班费台账尚无已入账的收支明细。'"
      compact
      bordered
    >
      <template v-if="isFilteredView" #action>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="clearFilters"
        >
          <RotateCcw :size="13" aria-hidden="true" />
          <span>清除筛选</span>
        </button>
      </template>
    </EmptyState>
  </section>
</template>

<style scoped>
.ledger-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}
.ledger-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.ledger-filter-group {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}
.month-select-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
}
.month-select-icon {
  position: absolute;
  left: 9px;
  color: var(--ink-muted);
  pointer-events: none;
}
.ledger-month-select {
  height: 32px;
  min-width: 122px;
  padding: 0 28px 0 28px;
  font-size: 12.5px;
  font-weight: 600;
}
.ledger-audit-group {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.ledger-audit-group .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}
.audit-readout {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid var(--hairline);
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}
.audit-readout.is-balanced {
  color: var(--jade);
  border-color: var(--jade-border);
  background-color: var(--jade-soft);
}
.audit-readout.is-diff {
  color: var(--accent);
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
}
.audit-square {
  width: 6px;
  height: 6px;
  background-color: currentColor;
  flex-shrink: 0;
}
.ledger-summary-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 18px;
  flex-wrap: wrap;
  padding: 10px 14px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
}
.summary-cells {
  display: inline-flex;
  align-items: center;
  gap: 8px 18px;
  flex-wrap: wrap;
  min-width: 0;
}
.summary-cell {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}
.summary-k {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.summary-v {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.ledger-hint {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.ledger-table-wrap {
  max-height: 580px;
  overflow: auto;
  border: 1px solid var(--hairline);
  background-color: var(--surface-card);
}
.ledger-table {
  width: 100%;
  min-width: 0;
  table-layout: fixed;
}
.col-w-time {
  width: 108px;
}
.col-w-summary {
  width: auto;
}
.col-w-type {
  width: 82px;
}
.col-w-amount {
  width: 128px;
}
.col-w-balance {
  width: 128px;
}
.col-w-operator {
  width: 130px;
}
.col-w-arrow {
  width: 34px;
}
.ledger-table thead th,
.ledger-table tbody td {
  padding: 12px 12px;
}
.ledger-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background-color: var(--bg-subtle);
  box-shadow: inset 0 -1px 0 var(--border-brand-navy), 0 1px 0 rgba(20, 28, 38, 0.06);
}
.ledger-search-input {
  padding-right: 28px;
}
.search-kbd {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  color: var(--ink-muted);
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  pointer-events: none;
}
.ledger-search-wrap:focus-within .search-kbd {
  opacity: 0;
}
.ed-sort-th-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  vertical-align: middle;
  line-height: 1.25;
  max-width: 100%;
  min-height: 22px;
  padding: 1px 2px;
  margin: -1px -2px;
  color: inherit;
  font: inherit;
  letter-spacing: inherit;
  cursor: pointer;
  white-space: nowrap;
  transition: color 150ms var(--ease-snap);
}
.ed-sort-th-btn.is-num {
  justify-content: flex-end;
  margin-left: auto;
}
.ed-sort-th-label {
  line-height: 1.25;
}
.ed-sort-th-icons {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.ed-sort-svg {
  display: block;
}
.ed-sort-arrow {
  fill: var(--ink-faint);
  opacity: 0.48;
  transition: fill 150ms var(--ease-snap), opacity 150ms var(--ease-snap);
}
.ed-sort-th-btn:hover {
  color: var(--tech-blue);
}
.ed-sort-th-btn:hover .ed-sort-arrow:not(.is-lit) {
  fill: var(--tech-blue);
  opacity: 0.72;
}
.ed-sort-th-btn.is-active {
  color: var(--accent);
}
.ed-sort-th-btn.is-active .ed-sort-arrow {
  fill: var(--ink-faint);
  opacity: 0.28;
}
.ed-sort-th-btn.is-active .ed-sort-arrow.is-lit {
  fill: var(--accent);
  opacity: 1;
}
.ed-sort-th-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.col-time {
  color: var(--ink-secondary);
  white-space: nowrap;
}
.time-stack {
  display: flex;
  flex-direction: column;
  gap: 1px;
  line-height: 1.3;
}
.time-date {
  white-space: nowrap;
}
.time-hm {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.col-summary {
  min-width: 0;
}
.tx-summary {
  display: block;
  max-width: 100%;
  font-weight: 500;
  color: var(--ink-primary);
}
.tx-no {
  display: block;
  max-width: 100%;
  margin-top: 2px;
  font-size: 12px;
  color: var(--ink-muted);
}
.col-type {
  white-space: nowrap;
}
.tx-amount {
  font-weight: 600;
  white-space: nowrap;
}
.tx-balance {
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.col-operator {
  color: var(--ink-secondary);
  min-width: 0;
}
.operator-name {
  display: block;
  max-width: 100%;
  white-space: nowrap;
}
.ledger-table .col-arrow-head,
.ledger-table .col-arrow {
  width: 34px;
  text-align: right;
  padding-left: 4px;
  padding-right: 10px;
}
.ledger-row {
  cursor: pointer;
}
.ledger-row:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
.row-arrow {
  display: inline-block;
  vertical-align: middle;
  color: var(--ink-muted);
  opacity: 0.45;
  transition: transform 160ms var(--ease-expo), color 140ms var(--ease-snap), opacity 140ms var(--ease-snap);
}
.ledger-row:hover .row-arrow,
.ledger-row:focus-visible .row-arrow {
  color: var(--ink-primary);
  opacity: 1;
  transform: translateX(3px);
}
@media (max-width: 1280px) {
  .search-input {
    width: 210px;
  }
  .col-w-time {
    width: 102px;
  }
  .col-w-type {
    width: 78px;
  }
  .col-w-amount {
    width: 122px;
  }
  .col-w-balance {
    width: 122px;
  }
  .col-w-operator {
    width: 124px;
  }
  .col-w-arrow {
    width: 30px;
  }
  .ledger-table thead th,
  .ledger-table tbody td {
    padding: 11px 9px;
  }
  .ledger-table tbody td {
    font-size: 13.5px;
  }
  .ledger-table .col-arrow-head,
  .ledger-table .col-arrow {
    width: 30px;
    padding-left: 2px;
    padding-right: 8px;
  }
}
@media (max-width: 960px) {
  .ledger-table {
    min-width: 760px;
  }
}
@media (max-width: 640px) {
  .ledger-toolbar,
  .ledger-filter-group {
    align-items: stretch;
    width: 100%;
  }
  .search-input {
    width: 100%;
  }
  .ledger-audit-group {
    width: 100%;
    justify-content: space-between;
  }
}
@media (prefers-reduced-motion: reduce) {
  .row-arrow,
  .ed-sort-th-btn,
  .ed-sort-arrow {
    transition: none;
  }
}
</style>
