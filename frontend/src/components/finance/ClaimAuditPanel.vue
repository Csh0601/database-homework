<script setup>
import { computed, ref, watch, nextTick } from 'vue'
import { ArrowRight, Search, AlertTriangle, Loader2, Undo2, RotateCcw } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import BaseModal from '../ui/BaseModal.vue'
import { useTableSort } from '../../composables/useTableSort'
import { usePageSearchShortcut } from '../../composables/usePageSearchShortcut'
import { isElementVisible } from '../../composables/useFocusTrap'
import { formatMoney, formatMoneyCompact, formatDate, formatDateTime } from '../../utils/format'

const props = defineProps({
  claims: { type: Array, default: () => [] },
  isTeacher: { type: Boolean, default: false },
  isCommittee: { type: Boolean, default: false },
  myStudentId: { type: [Number, String], default: null },
  busyKey: { type: String, default: '' },
  filter: { type: String, default: 'ALL' },
})
const emit = defineEmits([
  'update:filter',
  'approve-claim',
  'reject-claim',
  'select-claim',
  'withdraw-claim',
  'resubmit-claim',
])

const keyword = ref('')
const overBudgetOnly = ref(false)
const localBusyKey = ref('')
const overBudgetTarget = ref(null)
const confirmWithdrawId = ref(null)
const searchInputRef = ref(null)

usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !overBudgetTarget.value && Boolean(searchInputRef.value && isElementVisible(searchInputRef.value)),
})

const FILTER_OPTIONS = [
  { key: 'ALL', label: '全部' },
  { key: 'PENDING', label: '待审核' },
  { key: 'APPROVED', label: '已通过' },
  { key: 'REJECTED', label: '已驳回' },
]

const normStatus = (c) => String(c?.audit_status || 'PENDING').toUpperCase()
const getClaimAmount = (c) => Number(c?.claim_amount ?? c?.amount ?? 0)
const getClaimSubmitTime = (c) => c?.submitted_at || c?.created_at || c?.claim_time || c?.expense_date || ''

function getBudgetRemaining(c) {
  const raw = c?.budget_remaining ?? c?.remaining_budget
  return raw !== undefined && raw !== null ? Number(raw) : 0
}

function isOverBudgetPending(c) {
  if (normStatus(c) !== 'PENDING') return false
  if (c?.is_over_budget) return true
  const hasRem = (c?.budget_remaining ?? c?.remaining_budget) != null
  return hasRem && getClaimAmount(c) > getBudgetRemaining(c) + 0.001
}

function getExceedAmount(c) {
  const explicit = c?.exceed_amount ?? c?.over_budget_diff
  if (explicit != null && Number(explicit) > 0) return Number(explicit)
  const diff = getClaimAmount(c) - getBudgetRemaining(c)
  return diff > 0.001 ? Number(diff.toFixed(2)) : 0
}

const effectiveBusyKey = computed(() => props.busyKey || localBusyKey.value)

function isClaimApproving(c) {
  return Boolean(c?.claim_id && effectiveBusyKey.value === `clm_ok_${c.claim_id}`)
}

function isClaimRejecting(c) {
  return Boolean(c?.claim_id && effectiveBusyKey.value === `clm_rej_${c.claim_id}`)
}

function isClaimWithdrawing(c) {
  return Boolean(c?.claim_id && effectiveBusyKey.value === `clm_wd_${c.claim_id}`)
}

function isClaimRowBusy(c) {
  return isClaimApproving(c) || isClaimRejecting(c) || isClaimWithdrawing(c)
}

function isMyOwnClaim(c) {
  if (!props.isCommittee || props.isTeacher) return false
  const sid = Number(props.myStudentId)
  return Number.isFinite(sid) && sid > 0 && Number(c?.applicant_id) === sid
}

function requestWithdrawClaim(claim) {
  if (!isMyOwnClaim(claim) || normStatus(claim) !== 'PENDING' || isClaimRowBusy(claim)) return
  confirmWithdrawId.value = claim.claim_id
}

function cancelWithdrawClaim() {
  confirmWithdrawId.value = null
}

function confirmWithdrawClaim(claim) {
  if (!isMyOwnClaim(claim) || normStatus(claim) !== 'PENDING' || isClaimRowBusy(claim)) return
  confirmWithdrawId.value = null
  const key = `clm_wd_${claim.claim_id}`
  localBusyKey.value = key
  emit('withdraw-claim', claim)
  nextTick(() => {
    if (!props.busyKey) localBusyKey.value = ''
  })
}

function handleResubmitClick(claim) {
  if (!isMyOwnClaim(claim) || normStatus(claim) !== 'REJECTED') return
  emit('resubmit-claim', claim)
}

watch(
  () => props.busyKey,
  (val) => {
    if (!val) localBusyKey.value = ''
  },
)

function statusMeta(c) {
  const s = normStatus(c)
  if (s === 'APPROVED') return { tone: 'jade', label: '已通过' }
  if (s === 'REJECTED') return { tone: 'accent', label: '已驳回' }
  return { tone: 'brass', label: '待审核' }
}

function opinionDisplay(c) {
  const status = normStatus(c)
  if (status === 'PENDING') return '待指导教师审核'
  const opinion = String(c?.audit_opinion || '').trim()
  const auditor = String(c?.auditor_name || '').trim()
  if (opinion && auditor) return `${auditor}：${opinion}`
  if (opinion) return opinion
  return auditor ? `${auditor} 已审核` : status === 'APPROVED' ? '已核销入账' : '已驳回申请'
}

function teacherSubLine(c) {
  return `${c?.claim_no || `CLM-${c?.claim_id}`} · ${c?.vendor_name || '—'} · 发票 ${c?.invoice_no || '—'}`
}

function committeeSubLine(c) {
  return `${c?.claim_no || `CLM-${c?.claim_id}`} · ${formatDate(c?.expense_date)}`
}

function budgetSubLine(c) {
  if (isOverBudgetPending(c)) {
    return `报销 ${formatMoneyCompact(getClaimAmount(c))} / 余 ${formatMoneyCompact(getBudgetRemaining(c))}`
  }
  return `预算余 ${formatMoneyCompact(getBudgetRemaining(c))}`
}

function overBudgetStampTitle(c) {
  return `超出所属预算剩余额度 ${formatMoney(getExceedAmount(c))}（申请 ${formatMoney(getClaimAmount(c))} / 预算仅余 ${formatMoney(getBudgetRemaining(c))}）`
}

const pendingCount = computed(() => props.claims.filter((c) => normStatus(c) === 'PENDING').length)
const overBudgetClaims = computed(() => props.claims.filter(isOverBudgetPending))
const overBudgetCount = computed(() => overBudgetClaims.value.length)
const overBudgetTotalExceed = computed(() =>
  Math.round(overBudgetClaims.value.reduce((s, c) => s + getExceedAmount(c), 0) * 100) / 100,
)

watch(overBudgetCount, (cnt) => {
  if (cnt === 0) overBudgetOnly.value = false
})

watch(
  () => props.claims,
  (list) => {
    if (confirmWithdrawId.value !== null) {
      const stillPending = list.some(
        (c) => Number(c.claim_id) === Number(confirmWithdrawId.value) && normStatus(c) === 'PENDING',
      )
      if (!stillPending) confirmWithdrawId.value = null
    }
    if (!overBudgetTarget.value) return
    const latest = list.find((c) => Number(c.claim_id) === Number(overBudgetTarget.value.claim_id))
    if (!latest || !isOverBudgetPending(latest)) overBudgetTarget.value = null
  },
)

watch(
  () => props.filter,
  () => {
    confirmWithdrawId.value = null
  },
)

const filteredClaims = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return props.claims.filter((c) => {
    if (overBudgetOnly.value && !isOverBudgetPending(c)) return false
    if (props.filter !== 'ALL' && normStatus(c) !== props.filter) return false
    if (!q) return true
    const hay = `${c?.claim_title || ''} ${c?.claim_no || ''} ${c?.applicant_name || ''} ${c?.budget_title || ''} ${c?.vendor_name || ''} ${c?.invoice_no || ''}`.toLowerCase()
    return hay.includes(q)
  })
})

const filteredTotalAmount = computed(() =>
  Math.round(filteredClaims.value.reduce((s, c) => s + Math.max(0, getClaimAmount(c)), 0) * 100) / 100,
)

const { sortKey, sortDir, sortedRows: sortedClaims, toggleSort, getAriaSort } = useTableSort(
  filteredClaims,
  {
    defaultKey: '',
    defaultDir: 'desc',
    accessors: {
      amount: (c) => getClaimAmount(c),
      submitted_at: (c) => getClaimSubmitTime(c),
    },
  },
)

const hasActiveFilters = computed(
  () => props.filter !== 'ALL' || overBudgetOnly.value || Boolean(keyword.value.trim()),
)

function clearFilters() {
  keyword.value = ''
  overBudgetOnly.value = false
  if (props.filter !== 'ALL') {
    emit('update:filter', 'ALL')
  }
}

function toggleOverBudgetOnly() {
  overBudgetOnly.value = !overBudgetOnly.value
  if (overBudgetOnly.value && props.filter !== 'ALL' && props.filter !== 'PENDING') {
    emit('update:filter', 'PENDING')
  }
}

function triggerApproveClaim(claim) {
  if (!claim?.claim_id || isClaimRowBusy(claim)) return
  const key = `clm_ok_${claim.claim_id}`
  localBusyKey.value = key
  emit('approve-claim', claim)
  nextTick(() => {
    if (!props.busyKey) localBusyKey.value = ''
  })
}

function handleApproveClick(claim) {
  if (!claim?.claim_id || isClaimRowBusy(claim)) return
  if (isOverBudgetPending(claim)) {
    overBudgetTarget.value = claim
    return
  }
  triggerApproveClaim(claim)
}

function handleRejectClick(claim) {
  if (!claim?.claim_id || isClaimRowBusy(claim)) return
  emit('reject-claim', claim)
}

function handleCloseOverBudgetModal() {
  if (overBudgetTarget.value && isClaimRowBusy(overBudgetTarget.value)) return
  overBudgetTarget.value = null
}

function handleConfirmOverBudgetApprove() {
  const claim = overBudgetTarget.value
  if (!claim || isClaimRowBusy(claim)) return
  overBudgetTarget.value = null
  triggerApproveClaim(claim)
}

function handleSwitchOverBudgetToReject() {
  const claim = overBudgetTarget.value
  if (!claim || isClaimRowBusy(claim)) return
  overBudgetTarget.value = null
  emit('reject-claim', claim)
}

function onRowKeydown(event, claim) {
  if (event.target !== event.currentTarget) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    emit('select-claim', claim)
  }
}

function onFilterKeydown(event, idx) {
  let nextIdx = -1
  if (event.key === 'ArrowRight') nextIdx = (idx + 1) % FILTER_OPTIONS.length
  else if (event.key === 'ArrowLeft') nextIdx = (idx - 1 + FILTER_OPTIONS.length) % FILTER_OPTIONS.length
  else if (event.key === 'Home') nextIdx = 0
  else if (event.key === 'End') nextIdx = FILTER_OPTIONS.length - 1
  if (nextIdx === -1) return
  event.preventDefault()
  emit('update:filter', FILTER_OPTIONS[nextIdx].key)
  event.currentTarget?.parentElement?.querySelectorAll('[role="tab"]')?.[nextIdx]?.focus()
}
</script>

<template>
  <section class="claim-panel" aria-label="报销审批台账">
    <div class="claim-toolbar">
      <div class="claim-filter-group">
        <div class="view-switch" role="tablist" aria-label="报销状态筛选">
          <button
            v-for="(opt, idx) in FILTER_OPTIONS"
            :key="opt.key"
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': filter === opt.key }"
            :aria-selected="filter === opt.key"
            :tabindex="filter === opt.key ? 0 : -1"
            @click="emit('update:filter', opt.key)"
            @keydown="onFilterKeydown($event, idx)"
          >
            {{ opt.label }}
          </button>
        </div>

        <label class="search-wrap claim-search-wrap" aria-label="检索报销单据">
          <Search class="search-icon" :size="14" aria-hidden="true" />
          <input
            ref="searchInputRef"
            v-model="keyword"
            type="search"
            class="ed-input search-input claim-search-input"
            placeholder="搜事项、单号或经办人"
            aria-keyshortcuts="/"
          />
          <kbd v-if="!keyword" class="search-kbd" title="按 / 键快速聚焦搜索" aria-hidden="true">/</kbd>
        </label>
      </div>

      <div class="claim-summary mono-meta tabular-nums">
        <span>筛选 <strong>{{ filteredClaims.length }}</strong> / {{ claims.length }} 笔</span>
        <span class="claim-sep" aria-hidden="true">·</span>
        <span>金额 <strong>{{ formatMoney(filteredTotalAmount) }}</strong></span>
        <span class="claim-sep" aria-hidden="true">·</span>
        <span>待审 <strong>{{ pendingCount }}</strong> 笔</span>
        <span v-if="overBudgetCount > 0" class="text-accent claim-warn-text">含 {{ overBudgetCount }} 笔超预算</span>
      </div>
    </div>

    <div v-if="isTeacher && overBudgetCount > 0" class="over-budget-banner" role="status">
      <div class="over-banner-copy">
        <AlertTriangle :size="15" class="over-banner-icon" aria-hidden="true" />
        <span class="over-banner-text">
          超预算风险提示：当前有 <strong class="tabular-nums">{{ overBudgetCount }}</strong> 笔待审报销超出所属专项预算余量（累计超支 <strong class="tabular-nums">{{ formatMoney(overBudgetTotalExceed) }}</strong>），核销前请先核验凭证或退回调整预算。
        </span>
      </div>
      <button
        type="button"
        class="over-filter-btn tabular-nums"
        :class="{ 'is-active': overBudgetOnly }"
        :aria-pressed="overBudgetOnly"
        @click="toggleOverBudgetOnly"
      >
        {{ overBudgetOnly ? '显示全部单据' : `仅看超预算 (${overBudgetCount})` }}
      </button>
    </div>

    <EmptyState
      v-if="filteredClaims.length === 0"
      variant="document"
      code="NO_CLAIMS"
      title="暂无符合条件的报销单"
      :description="hasActiveFilters ? '当前筛选条件下没有报销审批记录，可一键清除筛选查看全部报销单。' : '当前班级暂未提交任何报销审批记录。'"
      compact
      bordered
    >
      <template v-if="hasActiveFilters" #action>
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

    <div v-else class="ed-table-wrap claim-table-wrap">
      <table class="ed-table claim-table">
        <colgroup v-if="isTeacher">
          <col class="col-w-title" />
          <col class="col-w-applicant" />
          <col class="col-w-budget" />
          <col class="col-w-amount" />
          <col class="col-w-status" />
          <col class="col-w-actions" />
          <col class="col-w-arrow" />
        </colgroup>
        <colgroup v-else>
          <col class="col-w-title" />
          <col class="col-w-applicant-c" />
          <col class="col-w-budget-c" />
          <col class="col-w-invoice" />
          <col class="col-w-amount" />
          <col class="col-w-opinion" />
          <col class="col-w-arrow" />
        </colgroup>
        <thead>
          <tr v-if="isTeacher">
            <th scope="col" class="col-title">报销事项 / 单号</th>
            <th scope="col" :aria-sort="getAriaSort('submitted_at')">
              <button
                type="button"
                class="ed-sort-th-btn"
                :class="{ 'is-active': sortKey === 'submitted_at' }"
                title="按提交时间排序"
                aria-label="经办人与提交时间，点击按提交时间排序"
                @click="toggleSort('submitted_at', 'desc')"
              >
                <span class="ed-sort-th-label">经办 / 时间</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'submitted_at' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'submitted_at' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col">所属预算与余量</th>
            <th scope="col" class="num-col" :aria-sort="getAriaSort('amount')">
              <button
                type="button"
                class="ed-sort-th-btn is-num"
                :class="{ 'is-active': sortKey === 'amount' }"
                title="按申请金额排序"
                @click="toggleSort('amount', 'desc')"
              >
                <span class="ed-sort-th-label">申请金额</span>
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
            <th scope="col">状态</th>
            <th scope="col" class="num-col">操作</th>
            <th scope="col" class="col-arrow-head" aria-label="查看单据凭证" />
          </tr>
          <tr v-else>
            <th scope="col" class="col-title">报销事项 / 单号</th>
            <th scope="col" :aria-sort="getAriaSort('submitted_at')">
              <button
                type="button"
                class="ed-sort-th-btn"
                :class="{ 'is-active': sortKey === 'submitted_at' }"
                title="按提交时间排序"
                aria-label="经办人与提交时间，点击按提交时间排序"
                @click="toggleSort('submitted_at', 'desc')"
              >
                <span class="ed-sort-th-label">经办 / 时间</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'submitted_at' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'submitted_at' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col">挂靠预算</th>
            <th scope="col">发票号与商户</th>
            <th scope="col" class="num-col" :aria-sort="getAriaSort('amount')">
              <button
                type="button"
                class="ed-sort-th-btn is-num"
                :class="{ 'is-active': sortKey === 'amount' }"
                title="按报销金额排序"
                @click="toggleSort('amount', 'desc')"
              >
                <span class="ed-sort-th-label">金额</span>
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
            <th scope="col">审核状态与教师批注</th>
            <th scope="col" class="col-arrow-head" aria-label="查看单据凭证" />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="claim in sortedClaims"
            :key="claim.claim_id"
            class="claim-row"
            :class="{ 'is-over-budget': isOverBudgetPending(claim) }"
            tabindex="0"
            :aria-label="`查看报销凭证：${claim.claim_title || '报销申请单'}`"
            @click="emit('select-claim', claim)"
            @keydown="onRowKeydown($event, claim)"
          >
            <template v-if="isTeacher">
              <td class="col-title">
                <div class="claim-title-row">
                  <span class="claim-primary truncate" :title="claim.claim_title || '报销申请单'">
                    {{ claim.claim_title || '报销申请单' }}
                  </span>
                  <span
                    v-if="isOverBudgetPending(claim)"
                    class="ed-tag is-accent-solid over-stamp"
                    :title="overBudgetStampTitle(claim)"
                  >
                    超预算 {{ formatMoneyCompact(getExceedAmount(claim)) }}
                  </span>
                </div>
                <div class="claim-sub mono-meta truncate" :title="teacherSubLine(claim)">
                  {{ teacherSubLine(claim) }}
                </div>
              </td>
              <td class="col-cell-clip">
                <div class="claim-primary claim-person truncate" :title="claim.applicant_name || '本班学生'">
                  {{ claim.applicant_name || '本班学生' }}
                </div>
                <div
                  class="claim-sub mono-meta whitespace-nowrap"
                  :title="getClaimSubmitTime(claim) ? `提交时间 ${formatDateTime(getClaimSubmitTime(claim))}` : ''"
                >
                  {{ formatDate(getClaimSubmitTime(claim)) }}
                </div>
              </td>
              <td class="col-cell-clip">
                <div class="claim-primary truncate" :title="claim.budget_title || `预算 #${claim.budget_id}`">
                  {{ claim.budget_title || `预算 #${claim.budget_id}` }}
                </div>
                <div
                  class="claim-sub mono-meta truncate"
                  :class="{ 'text-accent': isOverBudgetPending(claim) }"
                  :title="budgetSubLine(claim)"
                >
                  {{ budgetSubLine(claim) }}
                </div>
              </td>
              <td class="num-col claim-amount" :class="{ 'text-accent claim-amt-warn': isOverBudgetPending(claim) }">
                {{ formatMoney(getClaimAmount(claim)) }}
              </td>
              <td class="col-status">
                <StatusBadge :tone="statusMeta(claim).tone" :label="statusMeta(claim).label" dot size="sm" />
              </td>
              <td class="num-col col-actions">
                <div v-if="normStatus(claim) === 'PENDING'" class="claim-actions">
                  <button
                    type="button"
                    class="ed-btn ed-btn--sm"
                    :class="isOverBudgetPending(claim) ? 'ed-btn--accent' : 'ed-btn--ink'"
                    :disabled="isClaimRowBusy(claim)"
                    :aria-busy="isClaimApproving(claim)"
                    :title="isOverBudgetPending(claim) ? `超预算 ${formatMoney(getExceedAmount(claim))}，点击将先核对风险` : '批准核销并扣减专户余额'"
                    @click.stop="handleApproveClick(claim)"
                  >
                    <Loader2 v-if="isClaimApproving(claim)" :size="12" class="btn-spin" aria-hidden="true" />
                    <span>{{ isClaimApproving(claim) ? '核销中…' : isOverBudgetPending(claim) ? '超额核销' : '批准核销' }}</span>
                  </button>
                  <button
                    type="button"
                    class="ed-btn ed-btn--outline ed-btn--sm"
                    :disabled="isClaimRowBusy(claim)"
                    :aria-busy="isClaimRejecting(claim)"
                    @click.stop="handleRejectClick(claim)"
                  >
                    {{ isClaimRejecting(claim) ? '驳回中…' : '驳回' }}
                  </button>
                </div>
                <span
                  v-else
                  class="mono-meta text-muted auditor-name truncate"
                  :title="claim.auditor_name || '已审核'"
                >
                  {{ claim.auditor_name || '已审核' }}
                </span>
              </td>
              <td class="col-arrow">
                <ArrowRight class="row-arrow" :size="14" :stroke-width="2" aria-hidden="true" />
              </td>
            </template>

            <template v-else>
              <td class="col-title">
                <div class="claim-title-row">
                  <span class="claim-primary truncate" :title="claim.claim_title || '报销申请单'">
                    {{ claim.claim_title || '报销申请单' }}
                  </span>
                  <span
                    v-if="isOverBudgetPending(claim)"
                    class="ed-tag is-accent over-stamp"
                    :title="overBudgetStampTitle(claim)"
                  >
                    超预算 {{ formatMoneyCompact(getExceedAmount(claim)) }}
                  </span>
                </div>
                <div class="claim-sub mono-meta truncate" :title="committeeSubLine(claim)">
                  {{ committeeSubLine(claim) }}
                </div>
              </td>
              <td class="col-cell-clip">
                <div class="claim-primary claim-person truncate" :title="claim.applicant_name || '本班学生'">
                  {{ claim.applicant_name || '本班学生' }}
                </div>
                <div
                  class="claim-sub mono-meta whitespace-nowrap"
                  :title="getClaimSubmitTime(claim) ? `提交时间 ${formatDateTime(getClaimSubmitTime(claim))}` : ''"
                >
                  {{ formatDate(getClaimSubmitTime(claim)) }}
                </div>
              </td>
              <td class="col-cell-clip">
                <div class="claim-primary truncate" :title="claim.budget_title || `预算 #${claim.budget_id}`">
                  {{ claim.budget_title || `预算 #${claim.budget_id}` }}
                </div>
                <div
                  class="claim-sub mono-meta truncate"
                  :class="{ 'text-accent': isOverBudgetPending(claim) }"
                  :title="budgetSubLine(claim)"
                >
                  预算余 {{ formatMoneyCompact(getBudgetRemaining(claim)) }}
                </div>
              </td>
              <td class="col-cell-clip">
                <div class="claim-primary mono-meta truncate" :title="`发票 ${claim.invoice_no || '—'}`">
                  发票 {{ claim.invoice_no || '—' }}
                </div>
                <div class="claim-sub truncate" :title="claim.vendor_name || '—'">{{ claim.vendor_name || '—' }}</div>
              </td>
              <td class="num-col claim-amount" :class="{ 'text-accent claim-amt-warn': isOverBudgetPending(claim) }">
                {{ formatMoney(getClaimAmount(claim)) }}
              </td>
              <td class="col-cell-clip">
                <div class="claim-status-opinion">
                  <div class="claim-status-head">
                    <StatusBadge :tone="statusMeta(claim).tone" :label="statusMeta(claim).label" dot size="sm" />
                    <div
                      v-if="isMyOwnClaim(claim) && normStatus(claim) === 'PENDING'"
                      class="claim-own-actions"
                      @click.stop
                    >
                      <template v-if="confirmWithdrawId === claim.claim_id">
                        <button
                          type="button"
                          class="ed-btn ed-btn--accent ed-btn--xs"
                          :disabled="isClaimRowBusy(claim)"
                          :aria-busy="isClaimWithdrawing(claim)"
                          @click.stop="confirmWithdrawClaim(claim)"
                        >
                          <Loader2 v-if="isClaimWithdrawing(claim)" :size="11" class="btn-spin" aria-hidden="true" />
                          <span>{{ isClaimWithdrawing(claim) ? '撤回中…' : '确认撤回' }}</span>
                        </button>
                        <button
                          type="button"
                          class="ed-btn ed-btn--outline ed-btn--xs"
                          :disabled="isClaimRowBusy(claim)"
                          @click.stop="cancelWithdrawClaim"
                        >
                          取消
                        </button>
                      </template>
                      <button
                        v-else
                        type="button"
                        class="claim-own-btn is-withdraw"
                        :disabled="isClaimRowBusy(claim)"
                        @click.stop="requestWithdrawClaim(claim)"
                      >
                        <Undo2 :size="12" aria-hidden="true" />
                        <span>撤回</span>
                      </button>
                    </div>
                    <button
                      v-else-if="isMyOwnClaim(claim) && normStatus(claim) === 'REJECTED'"
                      type="button"
                      class="claim-own-btn is-resubmit"
                      @click.stop="handleResubmitClick(claim)"
                    >
                      <RotateCcw :size="12" aria-hidden="true" />
                      <span>基于原单重提</span>
                    </button>
                  </div>
                  <div class="claim-sub claim-opinion-text truncate" :title="opinionDisplay(claim)">
                    {{ opinionDisplay(claim) }}
                  </div>
                </div>
              </td>
              <td class="col-arrow">
                <ArrowRight class="row-arrow" :size="14" :stroke-width="2" aria-hidden="true" />
              </td>
            </template>
          </tr>
        </tbody>
      </table>
    </div>

    <BaseModal
      :model-value="Boolean(overBudgetTarget)"
      title="超预算报销终审风险确认"
      subtitle="该笔报销金额超出所属专项预算剩余额度，请核对差额后再决定审批方式"
      max-width="480px"
      :close-on-overlay="!Boolean(overBudgetTarget && isClaimRowBusy(overBudgetTarget))"
      @close="handleCloseOverBudgetModal"
    >
      <div v-if="overBudgetTarget" class="over-modal-body">
        <div class="over-modal-alert" role="alert">
          <AlertTriangle :size="16" class="over-banner-icon" aria-hidden="true" />
          <div class="over-modal-alert-copy">
            <strong>超出专项预算 {{ formatMoney(getExceedAmount(overBudgetTarget)) }}</strong>
            <span>按经费管理规则，超额报销将触发预算红线校验，建议优先退回驳回并由班委调整预算后重报。</span>
          </div>
        </div>

        <div class="over-detail-card">
          <div class="over-detail-row">
            <span class="over-detail-label">报销事项</span>
            <strong class="over-detail-val" :title="overBudgetTarget.claim_title">{{ overBudgetTarget.claim_title }}</strong>
          </div>
          <div class="over-detail-row">
            <span class="over-detail-label">所属专项预算</span>
            <span class="over-detail-val" :title="overBudgetTarget.budget_title">{{ overBudgetTarget.budget_title }}</span>
          </div>
          <div class="over-detail-row">
            <span class="over-detail-label">经办人 / 发票号</span>
            <span class="over-detail-val mono-meta" :title="`${overBudgetTarget.applicant_name || '本班学生'} · ${overBudgetTarget.invoice_no || '—'}`">
              {{ overBudgetTarget.applicant_name || '本班学生' }} · {{ overBudgetTarget.invoice_no || '—' }}
            </span>
          </div>
        </div>

        <div class="over-compare-grid tabular-nums">
          <div class="over-compare-cell">
            <span class="over-compare-label">当前预算余量</span>
            <strong class="over-compare-val">{{ formatMoney(getBudgetRemaining(overBudgetTarget)) }}</strong>
          </div>
          <div class="over-compare-cell">
            <span class="over-compare-label">本次申请金额</span>
            <strong class="over-compare-val">{{ formatMoney(getClaimAmount(overBudgetTarget)) }}</strong>
          </div>
          <div class="over-compare-cell is-danger">
            <span class="over-compare-label">超支差额</span>
            <strong class="over-compare-val text-accent">+{{ formatMoney(getExceedAmount(overBudgetTarget)) }}</strong>
          </div>
        </div>
      </div>

      <template #footer>
        <button
          type="button"
          class="ed-btn ed-btn--outline"
          :disabled="Boolean(overBudgetTarget && isClaimRowBusy(overBudgetTarget))"
          @click="overBudgetTarget = null"
        >
          取消
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--tech"
          :disabled="Boolean(overBudgetTarget && isClaimRowBusy(overBudgetTarget))"
          @click="handleSwitchOverBudgetToReject"
        >
          退回驳回
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--accent"
          :disabled="Boolean(overBudgetTarget && isClaimRowBusy(overBudgetTarget))"
          :aria-busy="Boolean(overBudgetTarget && isClaimApproving(overBudgetTarget))"
          @click="handleConfirmOverBudgetApprove"
        >
          {{ overBudgetTarget && isClaimApproving(overBudgetTarget) ? '核销中…' : '仍尝试批准' }}
        </button>
      </template>
    </BaseModal>
  </section>
</template>

<style scoped>
.claim-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}
.claim-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.claim-filter-group {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}
.claim-summary {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  color: var(--ink-secondary);
}
.claim-summary > span {
  white-space: nowrap;
  flex-shrink: 0;
}
.claim-summary strong {
  color: var(--ink-primary);
  font-weight: 700;
}
.claim-sep {
  color: var(--ink-muted);
}
.claim-warn-text {
  font-weight: 700;
}
.over-budget-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  flex-wrap: wrap;
  padding: 10px 14px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  min-width: 0;
}
.over-banner-copy {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
  flex: 1 1 320px;
}
.over-banner-icon {
  color: var(--accent);
  flex-shrink: 0;
  margin-top: 2px;
}
.over-banner-text {
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-primary);
  min-width: 0;
  overflow-wrap: break-word;
}
.over-banner-text strong {
  color: var(--accent);
  font-weight: 700;
}
.over-filter-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 28px;
  padding: 0 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  background-color: var(--surface-card);
  border: 1px solid var(--accent-border);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.over-filter-btn:hover {
  border-color: var(--accent);
  background-color: var(--surface-hover);
}
.over-filter-btn.is-active {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--ink-on-brand);
}
.claim-table-wrap {
  max-height: 580px;
  overflow: auto;
  border: 1px solid var(--hairline);
  background-color: var(--surface-card);
}
.claim-table {
  width: 100%;
  min-width: 0;
  table-layout: fixed;
}
.col-w-title {
  width: auto;
}
.col-w-applicant {
  width: 118px;
}
.col-w-applicant-c {
  width: 128px;
}
.col-w-budget {
  width: 210px;
}
.col-w-budget-c {
  width: 196px;
}
.col-w-invoice {
  width: 190px;
}
.col-w-amount {
  width: 116px;
}
.col-w-status {
  width: 90px;
}
.col-w-actions {
  width: 164px;
}
.col-w-opinion {
  width: 238px;
}
.col-w-arrow {
  width: 34px;
}
.claim-table thead th,
.claim-table tbody td {
  padding: 12px 12px;
}
.claim-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background-color: var(--bg-subtle);
  box-shadow: inset 0 -1px 0 var(--border-brand-navy);
}
.claim-search-input {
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
.claim-search-wrap:focus-within .search-kbd {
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
.col-title,
.col-cell-clip,
.col-actions {
  min-width: 0;
}
.col-status {
  white-space: nowrap;
}
.claim-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}
.claim-title-row .claim-primary {
  flex: 0 1 auto;
  min-width: 0;
}
.claim-primary {
  display: block;
  max-width: 100%;
  font-weight: 500;
  color: var(--ink-primary);
}
.claim-person {
  white-space: nowrap;
}
.claim-sub {
  display: block;
  max-width: 100%;
  margin-top: 2px;
  color: var(--ink-muted);
}
.over-stamp {
  flex-shrink: 0;
  white-space: nowrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
  padding: 1px 6px;
}
.claim-amount {
  white-space: nowrap;
}
.claim-amt-warn {
  font-weight: 700;
}
.claim-status-opinion {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
}
.claim-status-head {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  max-width: 100%;
}
.claim-own-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.claim-own-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 24px;
  padding: 0 7px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.claim-own-btn.is-withdraw:hover:not(:disabled) {
  color: var(--accent);
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
}
.claim-own-btn.is-resubmit {
  color: var(--accent);
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
}
.claim-own-btn.is-resubmit:hover:not(:disabled) {
  border-color: var(--accent);
  background-color: var(--surface-card);
}
.claim-own-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.ed-btn--xs {
  min-height: 24px;
  padding: 0 7px;
  font-size: 12px;
}
.claim-opinion-text {
  width: 100%;
  max-width: 100%;
  line-height: 1.4;
}
.claim-row {
  cursor: pointer;
}
.claim-row:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
.claim-table tbody tr.is-over-budget td {
  background-color: var(--accent-soft);
}
.claim-table tbody tr.is-over-budget:hover td,
.claim-table tbody tr.is-over-budget:focus-visible td {
  background-color: rgba(122, 12, 53, 0.085);
}
.claim-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-shrink: 0;
}
.claim-actions .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}
.btn-spin {
  flex-shrink: 0;
  animation: claim-btn-spin 760ms linear infinite;
}
@keyframes claim-btn-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
.auditor-name {
  display: inline-block;
  max-width: 100%;
  vertical-align: middle;
  white-space: nowrap;
}
.claim-table .col-arrow-head,
.claim-table .col-arrow {
  width: 34px;
  text-align: right;
  padding-left: 4px;
  padding-right: 10px;
}
.row-arrow {
  display: inline-block;
  vertical-align: middle;
  color: var(--ink-muted);
  opacity: 0.45;
  transition: transform 160ms var(--ease-expo), color 140ms var(--ease-snap), opacity 140ms var(--ease-snap);
}
.claim-row:hover .row-arrow,
.claim-row:focus-visible .row-arrow {
  color: var(--ink-primary);
  opacity: 1;
  transform: translateX(3px);
}
.over-modal-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}
.over-modal-alert {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 12px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  min-width: 0;
}
.over-modal-alert-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-secondary);
  min-width: 0;
}
.over-modal-alert-copy strong {
  color: var(--accent);
  font-weight: 700;
}
.over-detail-card {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 11px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  min-width: 0;
}
.over-detail-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  min-width: 0;
}
.over-detail-label {
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.over-detail-val {
  color: var(--ink-primary);
  text-align: right;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.over-compare-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
}
.over-compare-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border-right: 1px solid var(--border-subtle);
  min-width: 0;
}
.over-compare-cell:last-child {
  border-right: none;
}
.over-compare-cell.is-danger {
  background-color: var(--accent-soft);
}
.over-compare-label {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.over-compare-val {
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
@media (max-width: 1280px) {
  .search-input {
    width: 210px;
  }
  .col-w-applicant {
    width: 108px;
  }
  .col-w-applicant-c {
    width: 120px;
  }
  .col-w-budget {
    width: 172px;
  }
  .col-w-budget-c {
    width: 154px;
  }
  .col-w-invoice {
    width: 154px;
  }
  .col-w-amount {
    width: 104px;
  }
  .col-w-status {
    width: 84px;
  }
  .col-w-actions {
    width: 168px;
  }
  .col-w-opinion {
    width: 196px;
  }
  .col-w-arrow {
    width: 30px;
  }
  .claim-table thead th,
  .claim-table tbody td {
    padding: 11px 8px;
  }
  .claim-table thead th.col-title,
  .claim-table tbody td.col-title {
    padding-left: 10px;
    padding-right: 10px;
  }
  .claim-table tbody td {
    font-size: 13.5px;
  }
  .claim-actions {
    gap: 5px;
  }
  .claim-actions .ed-btn--sm {
    padding: 0 9px;
  }
  .claim-table .col-arrow-head,
  .claim-table .col-arrow {
    width: 30px;
    padding-left: 2px;
    padding-right: 8px;
  }
}
@media (max-width: 1080px) {
  .claim-table {
    min-width: 920px;
  }
}
@media (max-width: 640px) {
  .claim-filter-group {
    width: 100%;
  }
  .search-input {
    width: 100%;
  }
  .over-compare-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .over-compare-cell {
    border-right: none;
    border-bottom: 1px solid var(--border-subtle);
  }
  .over-compare-cell:last-child {
    border-bottom: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .row-arrow,
  .over-filter-btn,
  .claim-own-btn,
  .ed-sort-th-btn,
  .ed-sort-arrow {
    transition: none;
  }
  .btn-spin {
    animation: none;
  }
}
</style>
