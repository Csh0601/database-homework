<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import { Copy, Check, Search, Eye } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import { pushToast } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import {
  clampNumber,
  copyToClipboard,
  formatMoney,
  formatMoneyCompact,
  formatDate,
  formatDateTime,
  formatPercent,
} from '../../utils/format'
import { buildFeeReminderText } from '../../utils/reminderCopy'

const props = defineProps({
  batches: { type: Array, default: () => [] },
  selectedBatchId: { type: [Number, String], default: null },
  payments: { type: Array, default: () => [] },
  loadingPayments: { type: Boolean, default: false },
  filter: { type: String, default: 'ALL' },
  payChannel: { type: String, default: '支付宝' },
  myStudentId: { type: [Number, String], default: null },
  isStudentOrCommittee: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: null },
  isCommittee: { type: Boolean, default: null },
  busyKey: { type: String, default: '' },
})
const emit = defineEmits(['select-batch', 'update:filter', 'update:payChannel', 'pay-fee'])

const CHANNELS = ['支付宝', '微信支付', '校园卡', '现金']
const CHANNEL_ALIAS = {
  支付宝班级小荷包: '支付宝',
  微信班级收款码: '微信支付',
  校园一卡通转账: '校园卡',
}

const { isTeacher: authIsTeacher, isCommittee: authIsCommittee } = useCurrentUser()
const keyword = ref('')

const isTeacherView = computed(() =>
  props.isTeacher !== null
    ? Boolean(props.isTeacher)
    : authIsTeacher.value || !props.isStudentOrCommittee,
)
const isCommitteeView = computed(() => {
  if (props.isCommittee !== null) return Boolean(props.isCommittee)
  if (isTeacherView.value) return false
  return authIsCommittee.value || props.isStudentOrCommittee
})

const activePayChannel = computed(() => {
  const raw = String(props.payChannel || '').trim()
  const mapped = CHANNEL_ALIAS[raw] || raw
  return CHANNELS.includes(mapped) ? mapped : '支付宝'
})

const getBatchPaid = (b) => Number(b?.paid_count ?? 0)
const getBatchTotal = (b) => Number(b?.total_students ?? b?.total_target_count ?? 0)
const isPaid = (p) => String(p?.pay_status || '').toUpperCase() === 'PAID'

function getBatchRate(b) {
  if (b?.collection_rate_pct != null) return clampNumber(b.collection_rate_pct, 0, 100, 0)
  const total = getBatchTotal(b)
  return total > 0 ? clampNumber((getBatchPaid(b) / total) * 100, 0, 100, 0) : 0
}

const activeBatch = computed(
  () =>
    props.batches.find((b) => Number(b.batch_id) === Number(props.selectedBatchId)) ||
    props.batches[0] ||
    null,
)
const isBatchSelected = (b) => activeBatch.value && Number(activeBatch.value.batch_id) === Number(b.batch_id)

const rosterProgress = computed(() => {
  const totalFromPayments = props.payments.length
  const paidFromPayments = props.payments.filter(isPaid).length
  const total = totalFromPayments > 0 ? totalFromPayments : getBatchTotal(activeBatch.value)
  const paid = totalFromPayments > 0 ? paidFromPayments : getBatchPaid(activeBatch.value)
  const collected = props.payments
    .filter(isPaid)
    .reduce((s, p) => s + Number(p.paid_amount ?? activeBatch.value?.amount_per_student ?? 0), 0)
  const ratePct = total > 0 ? clampNumber((paid / total) * 100, 0, 100, 0) : 0
  return { paid, total, collected: Math.round(collected * 100) / 100, ratePct }
})

const localPayKey = ref('')

watch(
  () => props.busyKey,
  (val) => {
    if (!val) localPayKey.value = ''
  },
)

function isMe(p) {
  return props.myStudentId != null && props.myStudentId !== '' && Number(p?.student_id) === Number(props.myStudentId)
}

function isRowBusy(p) {
  const bid = activeBatch.value?.batch_id ?? props.selectedBatchId
  const key = props.busyKey || localPayKey.value
  if (!key) return false
  return (
    key === `pay_${bid}_${p.student_id}` ||
    key === `pay_${p.student_id}` ||
    (p.payment_id != null && key === `pay_${p.payment_id}`)
  )
}

function handleConfirmPay(p) {
  if (isTeacherView.value || !p || isPaid(p) || isRowBusy(p)) return
  const bid = activeBatch.value?.batch_id ?? props.selectedBatchId
  localPayKey.value = `pay_${bid}_${p.student_id}`
  emit('pay-fee', {
    ...p,
    batch_id: bid,
    pay_channel: activePayChannel.value,
  })
  nextTick(() => {
    if (!props.busyKey) localPayKey.value = ''
  })
}

function toggleTeacherUnpaidFilter() {
  emit('update:filter', props.filter === 'UNPAID' ? 'ALL' : 'UNPAID')
}

const unpaidPayments = computed(() => props.payments.filter((p) => !isPaid(p)))
const unpaidCount = computed(() => unpaidPayments.value.length)

const copiedReminder = ref(false)
let copyResetTimer = null
let isUnmounted = false

function clearCopyResetTimer() {
  if (copyResetTimer !== null) {
    window.clearTimeout(copyResetTimer)
    copyResetTimer = null
  }
}

watch(
  () => props.selectedBatchId,
  () => {
    clearCopyResetTimer()
    copiedReminder.value = false
    keyword.value = ''
  },
)

onBeforeUnmount(() => {
  isUnmounted = true
  clearCopyResetTimer()
})

async function handleCopyReminder() {
  if (unpaidCount.value === 0 || !activeBatch.value) return
  const text = buildFeeReminderText({
    batch: activeBatch.value,
    unpaidList: unpaidPayments.value,
    payChannel: activePayChannel.value,
  })
  const ok = await copyToClipboard(text)
  if (isUnmounted) return
  if (ok) {
    copiedReminder.value = true
    clearCopyResetTimer()
    copyResetTimer = window.setTimeout(() => {
      copyResetTimer = null
      if (!isUnmounted) copiedReminder.value = false
    }, 2000)
    pushToast({
      type: 'success',
      title: '未缴提醒已复制',
      message: `已按宿舍楼栋整理 ${unpaidCount.value} 位待缴同学，可直接粘贴至班级群`,
    })
  } else {
    pushToast({ type: 'warning', title: '请手动复制未缴提醒', message: text })
  }
}

const filterOptions = computed(() => {
  const total = props.payments.length
  const paid = props.payments.filter(isPaid).length
  return [
    { key: 'ALL', label: `全部 ${total}` },
    { key: 'UNPAID', label: `未缴 ${Math.max(0, total - paid)}` },
    { key: 'PAID', label: `已缴 ${paid}` },
  ]
})

const filteredPayments = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return props.payments.filter((p) => {
    if (props.filter !== 'ALL' && String(p?.pay_status || 'UNPAID').toUpperCase() !== props.filter) {
      return false
    }
    if (!q) return true
    const hay = `${p?.student_no || ''} ${p?.student_name || ''} ${p?.real_name || ''}`.toLowerCase()
    return hay.includes(q)
  })
})

function onBatchKeydown(event, idx) {
  const len = props.batches.length
  if (!len) return
  let nextIdx = -1
  if (event.key === 'ArrowDown' || event.key === 'ArrowRight') nextIdx = (idx + 1) % len
  else if (event.key === 'ArrowUp' || event.key === 'ArrowLeft') nextIdx = (idx - 1 + len) % len
  else if (event.key === 'Home') nextIdx = 0
  else if (event.key === 'End') nextIdx = len - 1
  if (nextIdx === -1) return
  event.preventDefault()
  emit('select-batch', props.batches[nextIdx].batch_id)
  event.currentTarget?.parentElement?.querySelectorAll('[role="option"]')?.[nextIdx]?.focus()
}

function onFilterKeydown(event, idx) {
  const opts = filterOptions.value
  let nextIdx = -1
  if (event.key === 'ArrowRight') nextIdx = (idx + 1) % opts.length
  else if (event.key === 'ArrowLeft') nextIdx = (idx - 1 + opts.length) % opts.length
  else if (event.key === 'Home') nextIdx = 0
  else if (event.key === 'End') nextIdx = opts.length - 1
  if (nextIdx === -1) return
  event.preventDefault()
  emit('update:filter', opts[nextIdx].key)
  event.currentTarget?.parentElement?.querySelectorAll('[role="tab"]')?.[nextIdx]?.focus()
}
</script>

<template>
  <section class="fee-roster-grid" :class="{ 'is-readonly': isTeacherView }" aria-label="班费收缴批次与名册">
    <aside class="fee-col" aria-label="收缴批次列表">
      <div class="fee-col-head">
        <span class="fee-col-title">收缴批次</span>
        <span class="mono-meta text-muted">{{ batches.length }} 期</span>
      </div>
      <EmptyState v-if="batches.length === 0" variant="ledger" title="暂无收缴批次" compact />
      <div v-else class="batch-list" role="listbox" aria-label="选择班费批次">
        <button
          v-for="(b, idx) in batches"
          :key="b.batch_id"
          type="button"
          role="option"
          class="batch-item"
          :class="{ 'is-active': isBatchSelected(b) }"
          :aria-selected="isBatchSelected(b)"
          :tabindex="isBatchSelected(b) ? 0 : -1"
          @click="emit('select-batch', b.batch_id)"
          @keydown="onBatchKeydown($event, idx)"
        >
          <div class="batch-row">
            <span class="batch-title" :title="b.batch_title">{{ b.batch_title }}</span>
            <span class="batch-amt mono-meta tabular-nums">{{ formatMoneyCompact(b.amount_per_student) }}</span>
          </div>
          <div class="batch-row batch-meta mono-meta tabular-nums">
            <span class="batch-meta-item">截止 {{ formatDate(b.due_date) }}</span>
            <span class="batch-meta-item">{{ getBatchPaid(b) }}/{{ getBatchTotal(b) }} · {{ formatPercent(getBatchRate(b), 0) }}</span>
          </div>
          <div class="ed-bar-track batch-track">
            <div class="ed-bar-fill is-jade" :style="{ width: `${getBatchRate(b)}%` }" />
          </div>
        </button>
      </div>
    </aside>

    <div class="fee-col">
      <div class="roster-toolbar">
        <div class="roster-left-tools">
          <div class="view-switch" role="tablist" aria-label="缴费状态筛选">
            <button
              v-for="(opt, idx) in filterOptions"
              :key="opt.key"
              type="button"
              role="tab"
              class="view-switch-btn mono-meta"
              :class="{ 'is-active': filter === opt.key }"
              :aria-selected="filter === opt.key"
              :tabindex="filter === opt.key ? 0 : -1"
              @click="emit('update:filter', opt.key)"
              @keydown="onFilterKeydown($event, idx)"
            >
              {{ opt.label }}
            </button>
          </div>
          <label class="search-wrap" aria-label="搜索同学学号或姓名">
            <Search class="search-icon" :size="14" aria-hidden="true" />
            <input
              v-model="keyword"
              type="search"
              class="ed-input search-input roster-search"
              placeholder="搜姓名或学号…"
            />
          </label>
        </div>

        <div class="roster-toolbar-right">
          <span v-if="activeBatch" class="roster-progress mono-meta tabular-nums">
            实缴 <strong class="text-jade">{{ formatMoneyCompact(rosterProgress.collected) }}</strong>
            · {{ rosterProgress.paid }}/{{ rosterProgress.total }} 人
          </span>
          <span
            v-if="isTeacherView"
            class="ed-tag is-tech readonly-tag whitespace-nowrap"
            title="教师监督只读模式：仅核验收缴进度，缴费入账由生活委员执行"
          >
            <Eye :size="12" aria-hidden="true" />
            <span>监督只读名册</span>
          </span>
          <template v-else-if="isCommitteeView">
            <label for="fee-pay-channel" class="channel-control">
              <span class="mono-meta text-muted whitespace-nowrap">渠道</span>
              <select
                id="fee-pay-channel"
                name="pay_channel"
                class="ed-select channel-select"
                :value="activePayChannel"
                @change="emit('update:payChannel', $event.target.value)"
              >
                <option v-for="ch in CHANNELS" :key="ch" :value="ch">{{ ch }}</option>
              </select>
            </label>
            <button
              v-if="unpaidCount > 0"
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm reminder-copy-btn"
              :class="{ 'is-copied': copiedReminder }"
              :disabled="loadingPayments"
              @click="handleCopyReminder"
            >
              <Check v-if="copiedReminder" :size="13" :stroke-width="2.2" aria-hidden="true" />
              <Copy v-else :size="13" :stroke-width="2" aria-hidden="true" />
              <span>{{ copiedReminder ? '已复制' : '复制未缴提醒' }}</span>
            </button>
          </template>
        </div>
      </div>

      <div v-if="isTeacherView" class="teacher-readonly-bar" role="status">
        <div class="readonly-bar-copy">
          <Eye :size="14" class="readonly-bar-icon" aria-hidden="true" />
          <span class="readonly-bar-text">
            教师监督只读视角：本名册仅用于核验各批次收缴进度与入账凭证；缴费登记与催缴提醒由生活委员在经办台执行。
          </span>
        </div>
        <div v-if="activeBatch && !loadingPayments" class="readonly-bar-right tabular-nums">
          <button
            v-if="unpaidCount > 0"
            type="button"
            class="readonly-filter-btn"
            :class="{ 'is-active': filter === 'UNPAID' }"
            :aria-pressed="filter === 'UNPAID'"
            @click="toggleTeacherUnpaidFilter"
          >
            {{ filter === 'UNPAID' ? '查看全部名单' : `核查未缴 ${unpaidCount} 人` }}
          </button>
          <span v-else class="readonly-clear-tag">本批次已全额收齐</span>
        </div>
      </div>

      <div
        v-if="loadingPayments"
        class="ed-table-wrap roster-table-wrap"
        role="status"
        aria-live="polite"
        aria-busy="true"
        aria-label="正在加载批次缴费名册"
      >
        <table class="ed-table roster-table roster-skeleton-table">
          <thead>
            <tr>
              <th class="col-no">学号</th>
              <th class="col-name">姓名</th>
              <th class="col-status">状态</th>
              <th class="col-amount num-col">实缴金额</th>
              <th class="col-time">缴纳时间</th>
              <th class="col-channel">缴费渠道</th>
              <th v-if="!isTeacherView && isCommitteeView" class="col-action num-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="n in 5" :key="n" aria-hidden="true">
              <td class="col-no"><div class="skeleton sk-cell sk-cell--no" /></td>
              <td class="col-name"><div class="skeleton sk-cell sk-cell--name" /></td>
              <td class="col-status"><div class="skeleton sk-cell sk-cell--badge" /></td>
              <td class="col-amount num-col"><div class="skeleton sk-cell sk-cell--num" /></td>
              <td class="col-time"><div class="skeleton sk-cell sk-cell--time" /></td>
              <td class="col-channel"><div class="skeleton sk-cell sk-cell--channel" /></td>
              <td v-if="!isTeacherView && isCommitteeView" class="col-action num-col">
                <div class="skeleton sk-cell sk-cell--action" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <EmptyState v-else-if="filteredPayments.length === 0" variant="ledger" title="当前筛选下无缴费记录" compact />
      <div v-else class="ed-table-wrap roster-table-wrap">
        <table class="ed-table roster-table">
          <thead>
            <tr>
              <th class="col-no">学号</th>
              <th class="col-name">姓名</th>
              <th class="col-status">状态</th>
              <th class="col-amount num-col">实缴金额</th>
              <th class="col-time">缴纳时间</th>
              <th class="col-channel">缴费渠道</th>
              <th v-if="!isTeacherView && isCommitteeView" class="col-action num-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in filteredPayments"
              :key="p.payment_id ?? p.student_id"
              :class="{ 'is-me': isMe(p) }"
            >
              <td class="col-no mono-meta tabular-nums text-secondary">{{ p.student_no || '—' }}</td>
              <td class="col-name">
                <div class="student-cell">
                  <span class="student-name" :title="p.student_name || p.real_name || ''">{{ p.student_name || p.real_name || '—' }}</span>
                  <span v-if="isMe(p)" class="ed-tag is-tech me-stamp">我</span>
                </div>
              </td>
              <td class="col-status">
                <StatusBadge :tone="isPaid(p) ? 'jade' : 'brass'" :label="isPaid(p) ? '已缴' : '未缴'" dot size="sm" />
              </td>
              <td class="col-amount num-col tabular-nums">
                {{ formatMoney(isPaid(p) ? (p.paid_amount ?? activeBatch?.amount_per_student ?? 0) : 0) }}
              </td>
              <td class="col-time mono-meta tabular-nums text-secondary">
                {{ isPaid(p) ? formatDateTime(p.paid_at) : '—' }}
              </td>
              <td class="col-channel mono-meta text-secondary">
                <span class="channel-text" :title="isPaid(p) ? (p.pay_channel || '班级专户') : ''">
                  {{ isPaid(p) ? (p.pay_channel || '班级专户') : '—' }}
                </span>
              </td>
              <td v-if="!isTeacherView && isCommitteeView" class="col-action num-col">
                <button
                  v-if="!isPaid(p)"
                  type="button"
                  class="ed-btn ed-btn--sm roster-action-btn"
                  :class="isMe(p) ? 'ed-btn--accent' : 'ed-btn--tech'"
                  :disabled="isRowBusy(p)"
                  :aria-busy="isRowBusy(p)"
                  @click="handleConfirmPay(p)"
                >
                  {{ isRowBusy(p) ? '入账中…' : isMe(p) ? '立即缴纳' : '确认已缴' }}
                </button>
                <span v-else class="mono-meta text-muted whitespace-nowrap">已入账</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.fee-roster-grid {
  display: grid;
  grid-template-columns: minmax(248px, 296px) minmax(0, 1fr);
  gap: 1px;
  max-width: 100%;
  background-color: var(--hairline);
  border: 1px solid var(--hairline-strong);
}
.fee-col {
  background-color: var(--bg-canvas);
  min-width: 0;
  max-width: 100%;
  display: flex;
  flex-direction: column;
}
.roster-table-wrap {
  max-height: 560px;
  overflow: auto;
}
.roster-table {
  width: 100%;
  min-width: 0;
}
.roster-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 11px 10px;
  background-color: var(--bg-subtle);
  border-top: none;
  box-shadow: inset 0 -1px 0 var(--border-brand-navy);
  white-space: nowrap;
}
.roster-table tbody td {
  padding: 11px 10px;
  vertical-align: middle;
}
.roster-table thead th:first-child,
.roster-table tbody td:first-child {
  padding-left: 14px;
}
.roster-table thead th:last-child,
.roster-table tbody td:last-child {
  padding-right: 14px;
}
.col-no,
.col-name,
.col-status,
.col-amount,
.col-time,
.col-action {
  white-space: nowrap;
}
.col-no,
.col-amount,
.col-action {
  flex-shrink: 0;
}
.col-status :deep(.status-badge) {
  white-space: nowrap;
  flex-shrink: 0;
}
.col-channel {
  white-space: nowrap;
}
.channel-text {
  display: inline-block;
  max-width: 126px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
}
.roster-action-btn {
  white-space: nowrap;
  flex-shrink: 0;
}
.fee-col-head,
.roster-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--hairline);
  flex-wrap: wrap;
}
.fee-col-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.batch-list {
  display: flex;
  flex-direction: column;
  max-height: 560px;
  overflow-y: auto;
}
.batch-item {
  width: 100%;
  text-align: left;
  padding: 12px 14px;
  border-bottom: 1px solid var(--hairline);
  border-left: 3px solid transparent;
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
  transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap), border-color 140ms var(--ease-snap);
}
.batch-item:hover:not(.is-active) {
  background-color: var(--bg-surface);
}
.batch-item.is-active {
  background-color: var(--stage-dark);
  color: var(--stage-ink);
  border-left-color: var(--accent);
}
.batch-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}
.batch-title {
  min-width: 0;
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.35;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  word-break: break-word;
}
.batch-amt {
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}
.batch-meta {
  color: var(--ink-muted);
  gap: 6px;
}
.batch-meta-item {
  white-space: nowrap;
  flex-shrink: 0;
}
.batch-item.is-active .batch-meta {
  color: var(--stage-muted);
}
.batch-track {
  height: 5px;
}
.batch-item.is-active .batch-track {
  background-color: rgba(196, 210, 230, 0.16);
  border-color: rgba(196, 210, 230, 0.24);
}
.batch-item.is-active .ed-bar-fill.is-jade {
  background-color: var(--jade-bright);
}
.roster-left-tools {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.roster-search {
  width: 152px;
  height: 32px;
}
.roster-toolbar-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.roster-progress {
  color: var(--ink-secondary);
  white-space: nowrap;
}
.readonly-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}
.teacher-readonly-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  flex-wrap: wrap;
  padding: 9px 14px;
  background-color: var(--tech-blue-soft);
  border-bottom: 1px solid var(--tech-blue-border);
  border-left: 3px solid var(--tech-blue);
  min-width: 0;
}
.readonly-bar-copy {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  min-width: 0;
  flex: 1 1 280px;
}
.readonly-bar-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
  margin-top: 2px;
}
.readonly-bar-text {
  font-size: 12.5px;
  line-height: 1.48;
  color: var(--ink-secondary);
  min-width: 0;
  overflow-wrap: break-word;
}
.readonly-bar-right {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
}
.readonly-filter-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 26px;
  padding: 0 9px;
  font-size: 12px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.readonly-filter-btn:hover {
  border-color: var(--tech-blue);
  background-color: var(--surface-hover);
}
.readonly-filter-btn.is-active {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}
.readonly-clear-tag {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--jade);
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  white-space: nowrap;
  flex-shrink: 0;
}
.fee-roster-grid.is-readonly .roster-table thead th {
  box-shadow: inset 0 -1px 0 var(--tech-blue-border);
}
.channel-control {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.channel-select {
  width: auto;
  min-width: 108px;
  height: 32px;
  font-size: 12.5px;
  padding: 0 10px;
}
.reminder-copy-btn {
  white-space: nowrap;
  flex-shrink: 0;
}
.reminder-copy-btn.is-copied {
  color: var(--jade);
  border-color: var(--jade);
  background-color: var(--jade-soft);
}
.roster-skeleton-table td {
  padding-top: 12px;
  padding-bottom: 12px;
}
.sk-cell {
  height: 14px;
}
.sk-cell--no { width: 76px; }
.sk-cell--name { width: 58px; }
.sk-cell--badge { width: 48px; height: 20px; }
.sk-cell--num { width: 52px; margin-left: auto; }
.sk-cell--time { width: 96px; }
.sk-cell--channel { width: 68px; }
.sk-cell--action { width: 62px; height: 26px; margin-left: auto; }
.student-cell {
  display: inline-flex;
  align-items: center;
  flex-wrap: nowrap;
  white-space: nowrap;
  gap: 5px;
}
.student-name {
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
}
.me-stamp {
  padding: 0 5px;
  font-size: 11.5px;
  line-height: 1.5;
  white-space: nowrap;
  flex-shrink: 0;
}
.roster-table tbody tr.is-me td {
  background-color: var(--tech-blue-soft);
}
@media (max-width: 1280px) {
  .fee-roster-grid {
    grid-template-columns: 244px minmax(0, 1fr);
  }
  .roster-table thead th,
  .roster-table tbody td {
    padding: 10px 8px;
  }
  .roster-table thead th:first-child,
  .roster-table tbody td:first-child {
    padding-left: 12px;
  }
  .roster-table thead th:last-child,
  .roster-table tbody td:last-child {
    padding-right: 12px;
  }
  .batch-item {
    padding: 11px 12px;
  }
}
@media (max-width: 1120px) {
  .fee-roster-grid {
    grid-template-columns: 214px minmax(0, 1fr);
  }
  .batch-item {
    padding: 10px 10px 10px 11px;
    gap: 5px;
  }
  .batch-title {
    font-size: 13px;
  }
  .batch-meta {
    font-size: 11px;
  }
  .roster-toolbar {
    padding: 10px 12px;
    gap: 8px 10px;
  }
  .roster-search {
    width: 138px;
  }
  .roster-table {
    font-size: 13.5px;
  }
  .roster-table thead th {
    padding: 9px 7px;
    font-size: 11.5px;
  }
  .roster-table tbody td {
    padding: 9px 7px;
  }
  .roster-table thead th:first-child,
  .roster-table tbody td:first-child {
    padding-left: 10px;
  }
  .roster-table thead th:last-child,
  .roster-table tbody td:last-child {
    padding-right: 10px;
  }
  .roster-table .mono-meta {
    font-size: 11.5px;
  }
  .channel-text {
    max-width: 106px;
  }
  .roster-action-btn {
    min-height: 28px;
    padding: 0 8px;
    font-size: 12px;
  }
}
@media (max-width: 900px) {
  .fee-roster-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .batch-list {
    max-height: 240px;
  }
  .roster-table {
    min-width: 580px;
  }
}
@media (max-width: 560px) {
  .roster-toolbar {
    flex-direction: column;
    align-items: stretch;
    padding: 12px;
  }
  .roster-left-tools,
  .roster-toolbar-right {
    width: 100%;
    flex-direction: column;
    align-items: stretch;
  }
  .roster-search,
  .channel-select,
  .reminder-copy-btn {
    width: 100%;
  }
  .batch-item {
    padding: 12px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .batch-item,
  .readonly-filter-btn {
    transition: none;
  }
}
</style>
