<script setup>
import { computed, ref, watch } from 'vue'
import {
  Check,
  Clock,
  AlertTriangle,
  XCircle,
  ShieldCheck,
  Copy,
  FileText,
  Receipt,
  Undo2,
  RotateCcw,
} from 'lucide-vue-next'
import BaseDrawer from '../ui/BaseDrawer.vue'
import SzuJointBrand from '../ui/SzuJointBrand.vue'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { getCappedStaggerMs } from '../../composables/useMotion'
import {
  formatMoney,
  formatMoneyCompact,
  formatDate,
  formatDateTime,
} from '../../utils/format'
import { resolveLedgerSourceLabel, formatFinanceAccountName } from '../../utils/financeExport'
import { SZU_BRAND } from '../../utils/brandMeta'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  type: {
    type: String,
    default: 'ledger',
    validator: (val) => val === 'claim' || val === 'ledger',
  },
  record: { type: Object, default: null },
  account: { type: Object, default: () => ({}) },
  classInfo: { type: Object, default: () => ({}) },
  isTeacher: { type: Boolean, default: false },
  isCommittee: { type: Boolean, default: false },
  myStudentId: { type: [Number, String], default: null },
  busyKey: { type: String, default: '' },
})

const emit = defineEmits([
  'update:modelValue',
  'close',
  'approve-claim',
  'reject-claim',
  'withdraw-claim',
  'resubmit-claim',
])

const { copied, copy: copyCode, reset: resetCopy } = useCopyFeedback({ errorToast: false })
const stampOpenSeq = ref(0)
const confirmWithdraw = ref(false)

watch(
  () => props.modelValue,
  (open) => {
    if (open) stampOpenSeq.value += 1
    else confirmWithdraw.value = false
  },
)

watch(
  () => props.record,
  () => {
    resetCopy()
    confirmWithdraw.value = false
  },
)

const resolvedClassDisplay = computed(
  () => String(props.classInfo?.class_name || '').trim() || SZU_BRAND.classDisplay,
)

const isClaim = computed(() => props.type === 'claim')
const claimStatus = computed(() => String(props.record?.audit_status || 'PENDING').toUpperCase())
const isLedgerIncome = computed(() => String(props.record?.trans_type || '').toUpperCase() === 'INCOME')

const claimBudgetRemaining = computed(() => {
  const r = props.record
  if (!r) return 0
  return Number(r.fn_remaining_quota ?? r.remaining_amount ?? r.remaining_budget ?? r.budget_remaining ?? 0)
})

const isClaimOverBudget = computed(() => {
  if (!isClaim.value || !props.record || claimStatus.value !== 'PENDING') return false
  if (props.record.is_over_budget) return true
  return Number(props.record.claim_amount ?? 0) > claimBudgetRemaining.value + 0.001
})

const claimExceedDiff = computed(() => {
  if (!isClaim.value || !props.record) return 0
  const explicit = props.record.over_budget_diff ?? props.record.exceed_amount
  if (explicit != null && Number(explicit) > 0) return Number(explicit)
  const amt = Number(props.record.claim_amount ?? 0)
  return amt > claimBudgetRemaining.value + 0.001
    ? Number((amt - claimBudgetRemaining.value).toFixed(2))
    : 0
})

const drawerTitle = computed(() => (isClaim.value ? '报销单据凭证' : '班费流水凭证'))
const drawerSubtitle = computed(() => {
  if (!props.record) return ''
  return isClaim.value
    ? props.record.claim_title || '报销申请单'
    : props.record.summary || '班费资金变动'
})

const verificationCode = computed(() => {
  if (!props.record) return 'IEEE-FIN-000'
  const id = Number((isClaim.value ? props.record.claim_id : props.record.trans_id) || 0)
  return `IEEE-FIN-${isClaim.value ? 'C' : 'T'}${String(id > 0 ? id : 0).padStart(3, '0')}`
})

const receiptAmountText = computed(() => {
  if (!props.record) return '¥0.00'
  if (isClaim.value) return formatMoney(Math.abs(Number(props.record.claim_amount ?? 0)))
  const amt = formatMoney(Math.abs(Number(props.record.amount ?? 0)))
  return isLedgerIncome.value ? `+${amt}` : `-${amt}`
})

const receiptAmountTone = computed(() => {
  if (isClaim.value) {
    if (claimStatus.value === 'REJECTED') return 'is-muted'
    if (isClaimOverBudget.value) return 'is-accent'
    return claimStatus.value === 'APPROVED' ? 'is-ink' : 'is-brass'
  }
  return isLedgerIncome.value ? 'is-jade' : 'is-accent'
})

const stampMeta = computed(() => {
  if (isClaim.value) {
    if (claimStatus.value === 'APPROVED') return { label: '已核销入账', tone: 'jade' }
    if (claimStatus.value === 'REJECTED') return { label: '已驳回', tone: 'accent' }
    return { label: '待审批', tone: 'brass' }
  }
  return isLedgerIncome.value
    ? { label: '收入入账', tone: 'jade' }
    : { label: '已核销入账', tone: 'accent' }
})

const stampAnimKey = computed(
  () =>
    `${stampOpenSeq.value}-${props.type}-${props.record?.claim_id ?? props.record?.trans_id ?? 0}-${stampMeta.value.label}`,
)

const receiptRows = computed(() => {
  const rec = props.record
  if (!rec) return []
  if (isClaim.value) {
    const claimTime = rec.created_at || rec.submitted_at || rec.claim_time || rec.expense_date
    const runningBal = rec.balance_after ?? props.account?.current_balance
    const auditorName = rec.auditor_name || (claimStatus.value === 'PENDING' ? '待指导教师审核' : '指导教师')
    const auditOpinion =
      rec.audit_opinion ||
      (claimStatus.value === 'APPROVED'
        ? '电子发票与物资清单核对无误，准予核销入账。'
        : claimStatus.value === 'REJECTED'
          ? '审核未通过，已驳回申请。'
          : '待指导教师核验数电发票并签署审批意见')

    const rows = [
      { label: '报销单号', value: rec.claim_no || `CLM-${rec.claim_id}`, mono: true },
      { label: '申报时间戳', value: claimTime ? formatDateTime(claimTime) : formatDate(rec.expense_date), mono: true },
      { label: '报销事项', value: rec.claim_title || '报销申请单', full: true },
      { label: '所属预算', value: rec.budget_title || `预算 #${rec.budget_id}`, full: true },
      { label: '经办同学', value: rec.applicant_name || '本班学生' },
      { label: '消费日期', value: formatDate(rec.expense_date), mono: true },
      { label: '开票商户', value: rec.vendor_name || '—' },
      { label: '数电发票号码', value: rec.invoice_no || '—', mono: true },
      {
        label: '该预算可用余额',
        value: formatMoney(claimBudgetRemaining.value),
        mono: true,
        tone: isClaimOverBudget.value ? 'accent' : '',
      },
      {
        label: '专用账户结余',
        value: runningBal != null ? formatMoney(runningBal) : '—',
        mono: true,
        strong: true,
      },
      { label: '审核教师', value: auditorName },
      { label: '所属专户', value: formatFinanceAccountName(props.account?.account_name, props.classInfo) },
    ]
    if (rec.claim_reason) rows.push({ label: '用途说明', value: rec.claim_reason, full: true })
    rows.push({
      label: '审核意见',
      value: `${rec.auditor_name ? `${rec.auditor_name}：` : ''}${auditOpinion}`,
      full: true,
    })
    return rows
  }

  const sourceLabel = resolveLedgerSourceLabel(rec)
  const auditorText =
    rec.auditor_name || rec.audit_opinion
      ? `${rec.auditor_name ? `${rec.auditor_name}：` : ''}${rec.audit_opinion || '已复核确认入账'}`
      : isLedgerIncome.value
        ? '班费专户收款核验通过，已入账留痕'
        : '指导教师与班委复核无误，准予核销入账'
  return [
    { label: '流水单号', value: rec.trans_no || `TX-${rec.trans_id}`, mono: true },
    { label: '记账时间戳', value: formatDateTime(rec.trans_time), mono: true },
    { label: '收支摘要', value: rec.summary || '资金变动', full: true },
    { label: '业务来源', value: sourceLabel },
    { label: '经办同学 / 记账人', value: rec.operator_name || rec.applicant_name || '班委经办' },
    { label: '商户 / 对手方', value: rec.counterparty || rec.vendor_name || '班级班费共管专户' },
    { label: '数电发票号码', value: rec.invoice_no || (isLedgerIncome.value ? '收款入账凭证' : '—'), mono: Boolean(rec.invoice_no) },
    { label: '交易后账户结余', value: formatMoney(rec.balance_after ?? 0), mono: true, strong: true },
    { label: '所属专户', value: formatFinanceAccountName(props.account?.account_name, props.classInfo) },
    { label: '审核教师与意见', value: auditorText, full: true },
  ]
})

const timelineSteps = computed(() => {
  const rec = props.record
  if (!rec) return []

  if (!isClaim.value) {
    const src = resolveLedgerSourceLabel(rec)
    const timeText = formatDateTime(rec.trans_time, '')
    const isInc = isLedgerIncome.value
    return [
      { key: 'submit', title: '提交申请', state: 'done', note: isInc ? `发起${src}入账记录` : `提交${src}单据与票据` },
      { key: 'quota', title: '预算额度检查', state: 'done', note: isInc ? '专户收款信息核验通过' : '对应预算余额充足，校验通过' },
      { key: 'audit', title: '班委/辅导员审核', state: 'done', note: `${rec.operator_name || '班委与指导教师'}已复核确认` },
      { key: 'record', title: '自动入账留痕', state: 'done', note: `${timeText ? `${timeText} · ` : ''}已记入班费总账，结余 ${formatMoney(rec.balance_after ?? 0)}` },
    ]
  }

  const status = claimStatus.value
  const amt = Number(rec.claim_amount ?? 0)
  const afterRem = Number((claimBudgetRemaining.value - amt).toFixed(2))

  if (status === 'APPROVED') {
    return [
      { key: 'submit', title: '提交申请', state: 'done', note: `${rec.applicant_name || '本班学生'}提交报销单与电子发票` },
      { key: 'quota', title: '预算额度检查', state: 'done', note: `预算额度校验通过（${rec.budget_title || '专项预算'}）` },
      { key: 'audit', title: '班委/辅导员审核', state: 'done', note: `${rec.auditor_name || '指导教师'}已核准通过` },
      { key: 'record', title: '自动入账留痕', state: 'done', note: `已自动扣减班费 ${formatMoneyCompact(amt)} 并永久记录流水` },
    ]
  }

  if (status === 'REJECTED') {
    return [
      { key: 'submit', title: '提交申请', state: 'done', note: `${rec.applicant_name || '本班学生'}提交报销单` },
      { key: 'quota', title: '预算额度检查', state: 'done', note: '已完成对应预算余量核对' },
      { key: 'audit', title: '班委/辅导员审核', state: 'rejected', note: rec.audit_opinion || '审核未通过，已驳回申请' },
      { key: 'record', title: '自动入账留痕', state: 'pending', note: '本次申请已终止，不会扣减班费余额' },
    ]
  }

  return [
    { key: 'submit', title: '提交申请', state: 'done', note: `${rec.applicant_name || '本班学生'}已提交单据（发票 ${rec.invoice_no || '—'}）` },
    {
      key: 'quota',
      title: '预算额度检查',
      state: isClaimOverBudget.value ? 'warn' : 'done',
      note: isClaimOverBudget.value
        ? `超出预算剩余额度 ${formatMoney(claimExceedDiff.value)}，审核时将被防超支保护拦截`
        : `预计剩余预算 ${formatMoney(afterRem)}，额度充足`,
    },
    { key: 'audit', title: '班委/辅导员审核', state: 'active', note: '等待指导教师核对发票并确认审批' },
    { key: 'record', title: '自动入账留痕', state: 'pending', note: '审核通过后自动更新余额并生成公开流水' },
  ]
})

const isLedgerLocked = computed(() => !isClaim.value || claimStatus.value === 'APPROVED')
const canApproveFromDrawer = computed(
  () => isClaim.value && props.isTeacher && props.record && claimStatus.value === 'PENDING',
)
const isMyOwnCommitteeClaim = computed(() => {
  if (!isClaim.value || !props.isCommittee || props.isTeacher || !props.record) return false
  const sid = Number(props.myStudentId)
  return Number.isFinite(sid) && sid > 0 && Number(props.record.applicant_id) === sid
})
const canWithdrawFromDrawer = computed(() => isMyOwnCommitteeClaim.value && claimStatus.value === 'PENDING')
const canResubmitFromDrawer = computed(() => isMyOwnCommitteeClaim.value && claimStatus.value === 'REJECTED')
const isWithdrawingFromDrawer = computed(
  () => Boolean(props.record?.claim_id && props.busyKey === `clm_wd_${props.record.claim_id}`),
)

function handleConfirmDrawerWithdraw() {
  if (!canWithdrawFromDrawer.value || isWithdrawingFromDrawer.value || !props.record) return
  confirmWithdraw.value = false
  emit('withdraw-claim', props.record)
}

function handleDrawerResubmit() {
  if (!canResubmitFromDrawer.value || !props.record) return
  emit('resubmit-claim', props.record)
}

function closeDrawer() {
  emit('update:modelValue', false)
  emit('close')
}

function copyVerificationCode() {
  return copyCode(verificationCode.value)
}
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    :title="drawerTitle"
    :subtitle="drawerSubtitle"
    width="520px"
    aria-label="班费单据凭证详情"
    @update:model-value="emit('update:modelValue', $event)"
    @close="emit('close')"
  >
    <div v-if="record" class="voucher-stack">
      <article class="paper-voucher" aria-label="电子单据凭证卡">
        <div class="paper-perforation paper-perforation--top" aria-hidden="true" />
        <div class="paper-inner">
          <div class="paper-joint-header">
            <SzuJointBrand variant="light" size="sm" />
            <span class="paper-voucher-code mono-meta tabular-nums" :title="verificationCode">{{ verificationCode }}</span>
          </div>
          <div class="paper-head">
            <div class="paper-brand">
              <span class="paper-icon" aria-hidden="true">
                <Receipt v-if="!isClaim" :size="15" :stroke-width="2" />
                <FileText v-else :size="15" :stroke-width="2" />
              </span>
              <div class="paper-brand-copy">
                <div class="paper-org">{{ resolvedClassDisplay }} · 班级班费台账</div>
                <div class="paper-kind mono-meta">{{ isClaim ? '报销申请电子凭证' : '资金收支电子回单' }}</div>
              </div>
            </div>
            <span :key="stampAnimKey" class="voucher-stamp" :class="`is-${stampMeta.tone}`">{{ stampMeta.label }}</span>
          </div>

          <div class="paper-amount-band" :class="`is-${stampMeta.tone}`">
            <div class="paper-amount-meta">
              <span class="paper-amount-label">{{ isClaim ? '申请报销金额' : (isLedgerIncome ? '实际入账金额' : '实际支出金额') }}</span>
              <span class="paper-amount-dir mono-meta">{{ isClaim ? '专项报销' : (isLedgerIncome ? 'INCOME' : 'EXPENSE') }}</span>
            </div>
            <div class="paper-amount tabular-nums" :class="receiptAmountTone">
              {{ receiptAmountText }}
            </div>
          </div>

          <div v-if="isClaimOverBudget" class="paper-over-alert" role="status">
            <AlertTriangle :size="14" :stroke-width="2" aria-hidden="true" />
            <span>超出该预算剩余额度 {{ formatMoney(claimExceedDiff) }}，批准时将触发防超支保护</span>
          </div>

          <div class="paper-divider" aria-hidden="true" />

          <dl class="paper-kv-grid">
            <div
              v-for="item in receiptRows"
              :key="item.label"
              class="paper-kv-item"
              :class="{ 'is-full': item.full }"
            >
              <dt class="paper-kv-label">{{ item.label }}</dt>
              <dd
                class="paper-kv-val"
                :class="{
                  'is-mono tabular-nums': item.mono,
                  'is-strong': item.strong,
                  'text-accent is-strong': item.tone === 'accent',
                }"
                :title="String(item.value ?? '')"
              >
                {{ item.value }}
              </dd>
            </div>
          </dl>
        </div>
        <div class="paper-perforation paper-perforation--bottom" aria-hidden="true" />
      </article>

      <section class="timeline-card" aria-label="单据办理进度">
        <div class="section-head">
          <h3 class="tl-section-title">办理进度</h3>
          <span class="section-meta mono-meta">{{ stampMeta.label }}</span>
        </div>

        <ol class="voucher-timeline">
          <li
            v-for="(step, idx) in timelineSteps"
            :key="`${stampAnimKey}-${step.key}`"
            class="tl-item"
            :class="`is-${step.state}`"
            :style="{ '--tl-delay': `${getCappedStaggerMs(idx, 45, 220)}ms` }"
          >
            <div class="tl-rail-col" aria-hidden="true">
              <span class="tl-node">
                <Check v-if="step.state === 'done'" :size="11" :stroke-width="2.6" />
                <AlertTriangle v-else-if="step.state === 'warn'" :size="11" :stroke-width="2.4" />
                <XCircle v-else-if="step.state === 'rejected'" :size="11" :stroke-width="2.4" />
                <Clock v-else-if="step.state === 'active'" :size="11" :stroke-width="2.4" />
                <span v-else class="tl-dot" />
              </span>
              <span v-if="idx < timelineSteps.length - 1" class="tl-line" />
            </div>
            <div class="tl-body">
              <div class="tl-title-row">
                <span class="tl-title">{{ step.title }}</span>
                <span class="tl-step-tag mono-meta">0{{ idx + 1 }}</span>
              </div>
              <p class="tl-note" :title="step.note">{{ step.note }}</p>
            </div>
          </li>
        </ol>
      </section>

      <section class="verify-card" aria-label="单据核验信息">
        <div class="verify-top">
          <div class="verify-code-group">
            <span class="verify-label">单据核验编号</span>
            <code class="verify-code tabular-nums" :title="verificationCode">{{ verificationCode }}</code>
          </div>
          <button type="button" class="verify-copy-btn" @click="copyVerificationCode">
            <Check v-if="copied" :size="13" :stroke-width="2.2" aria-hidden="true" />
            <Copy v-else :size="13" :stroke-width="2" aria-hidden="true" />
            <span>{{ copied ? '已复制' : '复制编号' }}</span>
          </button>
        </div>

        <div class="verify-status-strip" :class="isLedgerLocked ? 'is-locked' : 'is-guard'">
          <ShieldCheck :size="14" :stroke-width="2" aria-hidden="true" />
          <span v-if="isLedgerLocked">已入账归档 · 资金流水记录完整留痕</span>
          <span v-else>预算额度已关联核验 · 审核通过后自动记入班级班费台账</span>
        </div>
      </section>
    </div>

    <template #footer>
      <div class="drawer-footer-bar">
        <div v-if="canApproveFromDrawer" class="drawer-teacher-actions">
          <button
            type="button"
            class="ed-btn ed-btn--sm"
            :class="isClaimOverBudget ? 'ed-btn--accent' : 'ed-btn--ink'"
            :disabled="busyKey === 'clm_ok_' + record.claim_id"
            @click="emit('approve-claim', record)"
          >
            {{ busyKey === 'clm_ok_' + record.claim_id ? '核销中…' : '批准核销' }}
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="busyKey === 'clm_ok_' + record.claim_id"
            @click="emit('reject-claim', record)"
          >
            驳回
          </button>
        </div>
        <div v-else-if="canWithdrawFromDrawer" class="drawer-teacher-actions">
          <Transition name="drawer-confirm" mode="out-in">
            <div v-if="confirmWithdraw" key="drawer-confirm" class="drawer-withdraw-confirm" role="group" aria-label="确认撤回待审报销">
              <span class="drawer-confirm-text">确认撤回待审报销？</span>
              <button
                type="button"
                class="ed-btn ed-btn--accent ed-btn--sm"
                :disabled="isWithdrawingFromDrawer"
                @click="handleConfirmDrawerWithdraw"
              >
                {{ isWithdrawingFromDrawer ? '撤回中…' : '确认撤回' }}
              </button>
              <button
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                :disabled="isWithdrawingFromDrawer"
                @click="confirmWithdraw = false"
              >
                取消
              </button>
            </div>
            <button
              v-else
              key="drawer-trigger"
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              :disabled="isWithdrawingFromDrawer"
              @click="confirmWithdraw = true"
            >
              <Undo2 :size="14" aria-hidden="true" />
              <span>撤回申请</span>
            </button>
          </Transition>
        </div>
        <div v-else-if="canResubmitFromDrawer" class="drawer-teacher-actions">
          <button
            type="button"
            class="ed-btn ed-btn--accent ed-btn--sm"
            @click="handleDrawerResubmit"
          >
            <RotateCcw :size="14" aria-hidden="true" />
            <span>基于原单重提</span>
          </button>
        </div>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm drawer-close-btn" @click="closeDrawer">
          关闭凭证
        </button>
      </div>
    </template>
  </BaseDrawer>
</template>

<style scoped>
.voucher-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.paper-voucher {
  position: relative;
  overflow: hidden;
  background: linear-gradient(180deg, #FEFDFB 0%, #FAF8F3 48%, #F3EFE6 100%);
  border: 1px solid var(--tech-blue);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
}
.paper-voucher::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 43%;
  height: 22px;
  pointer-events: none;
  z-index: 0;
  background: linear-gradient(
    180deg,
    transparent 0%,
    rgba(20, 28, 38, 0.045) 45%,
    rgba(20, 28, 38, 0.018) 49%,
    rgba(255, 255, 255, 0.78) 53%,
    transparent 100%
  );
}
.paper-voucher::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: 0.026;
  background-image: var(--paper-grain-svg);
  background-size: var(--paper-grain-size);
}
.paper-perforation {
  position: relative;
  z-index: 1;
  height: 8px;
  width: 100%;
  background-size: 12px 8px;
  background-repeat: repeat-x;
  opacity: 0.16;
}
.paper-perforation--top {
  border-top: 1px solid rgba(24, 47, 83, 0.28);
  background-image:
    linear-gradient(135deg, #182F53 26%, transparent 26%),
    linear-gradient(225deg, #182F53 26%, transparent 26%);
}
.paper-perforation--bottom {
  border-bottom: 1px solid rgba(24, 47, 83, 0.28);
  background-image:
    linear-gradient(45deg, #182F53 26%, transparent 26%),
    linear-gradient(315deg, #182F53 26%, transparent 26%);
}
.paper-inner {
  position: relative;
  z-index: 1;
  padding: 16px 18px 18px;
  display: flex;
  flex-direction: column;
  gap: 13px;
}
.paper-joint-header {
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-brand-navy);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}
.paper-voucher-code {
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--tech-blue);
  padding: 2px 7px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-brand-navy);
  white-space: nowrap;
  flex-shrink: 0;
}
.paper-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.paper-brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex: 1 1 auto;
  min-width: 0;
}
.paper-brand-copy {
  flex: 1 1 auto;
  min-width: 0;
}
.paper-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  flex-shrink: 0;
}
.paper-org {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.35;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.paper-kind {
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-top: 2px;
}
@keyframes voucherStampDrop {
  from {
    transform: translate3d(4px, -6px, 0) scale(1.18) rotate(-11deg);
    opacity: 0;
  }
  to {
    transform: translate3d(0, 0, 0) scale(1) rotate(-8deg);
    opacity: 1;
  }
}
@keyframes voucherTlStepIn {
  from {
    opacity: 0;
    transform: translate3d(0, 5px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}
.voucher-stamp {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  align-self: flex-start;
  margin: 2px 4px 0 0;
  padding: 4px 10px;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  border: 2px solid currentColor;
  outline: 1px solid currentColor;
  outline-offset: -4px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.44), 0 2px 6px -2px rgba(20, 28, 38, 0.14);
  white-space: nowrap;
  flex-shrink: 0;
  transform: rotate(-8deg);
  transform-origin: center center;
  animation: voucherStampDrop 280ms var(--ease-out-expo) 90ms both;
}
.voucher-stamp.is-jade { color: var(--jade); background-color: var(--jade-soft); }
.voucher-stamp.is-brass { color: var(--brass); background-color: var(--brass-soft); }
.voucher-stamp.is-accent { color: var(--accent); background-color: var(--accent-soft); }
.paper-amount-band {
  position: relative;
  z-index: 2;
  padding: 13px 15px 12px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-brand-navy);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}
.paper-amount-band.is-jade { border-color: var(--jade-border); border-top-color: var(--jade); background-color: var(--jade-soft); }
.paper-amount-band.is-accent { border-color: var(--accent-border); border-top-color: var(--accent); background-color: var(--accent-soft); }
.paper-amount-band.is-brass { border-color: var(--brass-border); border-top-color: var(--brass); background-color: var(--brass-soft); }
.paper-amount-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 8px;
}
.paper-amount-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  white-space: nowrap;
}
.paper-amount-dir {
  font-size: 11.5px;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  white-space: nowrap;
}
.paper-amount {
  font-family: var(--font-mono);
  font-size: clamp(1.65rem, 3.2vw, 2.2rem);
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.02em;
  max-width: 100%;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.paper-amount.is-jade { color: var(--jade); }
.paper-amount.is-accent { color: var(--accent); }
.paper-amount.is-brass { color: var(--brass); }
.paper-amount.is-ink { color: var(--tech-blue); }
.paper-amount.is-muted { color: var(--ink-muted); text-decoration: line-through; }
.paper-over-alert {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.45;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.paper-over-alert svg {
  flex-shrink: 0;
  margin-top: 2px;
}
.paper-divider {
  position: relative;
  height: 1px;
  margin: 3px 0;
  border-top: 1px dashed rgba(24, 47, 83, 0.32);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.92);
}
.paper-divider::before,
.paper-divider::after {
  content: '';
  position: absolute;
  top: -7px;
  width: 9px;
  height: 13px;
  background-color: var(--surface-elevated);
  border: 1px solid var(--tech-blue);
  box-shadow: inset 0 1px 2px rgba(20, 28, 38, 0.08);
  pointer-events: none;
}
.paper-divider::before {
  left: -23px;
  border-left: none;
}
.paper-divider::after {
  right: -23px;
  border-right: none;
}
.paper-kv-grid {
  position: relative;
  z-index: 2;
  margin: 0;
  padding: 12px 14px;
  background-color: var(--surface-card);
  border: 1px solid var(--hairline);
  box-shadow: var(--shadow-inset-top);
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 14px;
}
.paper-kv-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.paper-kv-item.is-full {
  grid-column: 1 / -1;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}
.paper-kv-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}
.paper-kv-val {
  margin: 0;
  min-width: 0;
  max-width: 100%;
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.48;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.paper-kv-val.is-mono {
  font-family: var(--font-mono);
  font-size: 12px;
  word-break: break-all;
  overflow-wrap: anywhere;
}
.paper-kv-val.is-strong {
  font-weight: 700;
}
.timeline-card {
  border: 1px solid var(--border-brand-navy);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  padding: 16px 18px;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--hairline);
}
.tl-section-title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
}
.section-meta {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.voucher-timeline {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}
.tl-item {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  column-gap: 12px;
  animation: voucherTlStepIn 240ms var(--ease-out-expo) var(--tl-delay, 0ms) both;
}
.tl-rail-col {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.tl-node {
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border-brand-navy);
  background-color: var(--surface-card);
  color: var(--ink-muted);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.6), 0 1px 2px rgba(20, 28, 38, 0.08);
  flex-shrink: 0;
  transition: transform 180ms var(--ease-editorial), box-shadow 180ms var(--ease-editorial);
}
.tl-item:hover .tl-node {
  transform: scale(1.06);
}
.tl-dot {
  width: 5px;
  height: 5px;
  background-color: rgba(24, 47, 83, 0.3);
}
.tl-line {
  width: 2px;
  flex: 1 1 auto;
  min-height: 18px;
  background-color: rgba(24, 47, 83, 0.14);
  margin: 4px 0;
}
.tl-item.is-done .tl-node {
  background-color: var(--jade);
  border-color: var(--jade);
  color: var(--ink-on-brand);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28), var(--shadow-xs);
}
.tl-item.is-done .tl-line {
  background: linear-gradient(180deg, var(--jade) 0%, rgba(31, 106, 88, 0.45) 100%);
}
.tl-item.is-active .tl-node {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  color: var(--tech-blue);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), var(--shadow-xs);
}
.tl-item.is-active .tl-line {
  background: linear-gradient(180deg, rgba(24, 47, 83, 0.4) 0%, rgba(24, 47, 83, 0.14) 100%);
}
.tl-item.is-warn .tl-node {
  background-color: var(--brass);
  border-color: var(--brass);
  color: var(--ink-on-brand);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.26), var(--shadow-xs);
}
.tl-item.is-warn .tl-line {
  background-color: rgba(138, 106, 47, 0.34);
}
.tl-item.is-rejected .tl-node {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--ink-on-brand);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24), var(--shadow-xs);
}
.tl-item.is-rejected .tl-line {
  background-color: rgba(122, 12, 53, 0.32);
}
.tl-body {
  padding-bottom: 12px;
  min-width: 0;
}
.tl-item:last-child .tl-body {
  padding-bottom: 0;
}
.tl-title-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.tl-title {
  min-width: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.tl-item.is-pending .tl-title { color: var(--ink-muted); font-weight: 500; }
.tl-item.is-warn .tl-title { color: var(--brass); }
.tl-item.is-rejected .tl-title { color: var(--accent); }
.tl-item.is-active .tl-title { color: var(--tech-blue); }
.tl-step-tag {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.tl-note {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.45;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.tl-item.is-pending .tl-note { color: var(--ink-muted); }
.tl-item.is-warn .tl-note { color: var(--brass); }
.tl-item.is-rejected .tl-note { color: var(--accent); }
.verify-card {
  border: 1px solid var(--stage-dark);
  background-color: var(--stage-dark);
  color: var(--stage-ink);
}
.verify-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
}
.verify-code-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.verify-label {
  font-size: 11.5px;
  color: var(--stage-muted);
}
.verify-code {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--stage-ink);
  overflow-wrap: anywhere;
  word-break: break-all;
}
.verify-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  color: var(--stage-ink);
  border: 1px solid var(--stage-hairline);
  font-size: 12px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: background-color 150ms var(--ease-snap), border-color 150ms var(--ease-snap), color 150ms var(--ease-snap);
}
.verify-copy-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue-bright);
  color: #FFFFFF;
}
.verify-status-strip {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 14px;
  border-top: 1px solid var(--stage-hairline);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.45;
}
.verify-status-strip svg {
  flex-shrink: 0;
}
.verify-status-strip.is-locked {
  background-color: rgba(31, 106, 88, 0.26);
  color: var(--jade-bright);
}
.verify-status-strip.is-guard {
  background-color: rgba(138, 106, 47, 0.24);
  color: var(--brass-bright);
}
.drawer-footer-bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}
.drawer-teacher-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.drawer-withdraw-confirm {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 4px 10px;
  background: linear-gradient(180deg, #FDF8FA 0%, var(--accent-soft) 100%);
  border: 1px solid var(--accent-border);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}
.drawer-confirm-text {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--accent);
  white-space: nowrap;
}
.drawer-confirm-enter-active {
  transition: opacity 180ms var(--ease-out-expo), transform 200ms var(--ease-out-expo);
}
.drawer-confirm-leave-active {
  transition: opacity 120ms var(--ease-in-fast), transform 120ms var(--ease-in-fast);
}
.drawer-confirm-enter-from {
  opacity: 0;
  transform: translate3d(6px, 0, 0);
}
.drawer-confirm-leave-to {
  opacity: 0;
  transform: translate3d(-4px, 0, 0);
}
.drawer-close-btn {
  margin-left: auto;
}
@media (max-width: 480px) {
  .paper-kv-grid { grid-template-columns: 1fr; }
  .paper-head { flex-direction: column; align-items: flex-start; }
}
@media (prefers-reduced-motion: reduce) {
  .voucher-stamp,
  .tl-item {
    animation: none;
    opacity: 1;
  }
  .voucher-stamp {
    transform: rotate(-8deg);
  }
  .tl-item {
    transform: none;
  }
  .tl-node,
  .verify-copy-btn,
  .drawer-confirm-enter-active,
  .drawer-confirm-leave-active {
    transition: none;
  }
  .tl-item:hover .tl-node,
  .drawer-confirm-enter-from,
  .drawer-confirm-leave-to {
    transform: none;
  }
}
@media print {
  .voucher-stack { -webkit-print-color-adjust: exact; print-color-adjust: exact; color: #141C26; }
  .verify-copy-btn, .drawer-footer-bar, .drawer-teacher-actions, .drawer-close-btn { display: none !important; }
  .voucher-stamp,
  .tl-item {
    animation: none !important;
    opacity: 1;
  }
  .voucher-stamp {
    transform: rotate(-8deg);
    box-shadow: none;
  }
  .paper-voucher::before,
  .paper-voucher::after,
  .paper-divider::before,
  .paper-divider::after {
    display: none;
  }
  .paper-voucher, .timeline-card, .verify-card {
    background: #FFFFFF;
    background-color: #FFFFFF;
    color: #141C26;
    border: 1px solid #182F53;
    box-shadow: none;
    break-inside: avoid;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .paper-voucher { border-top: 2px solid #7A0C35; }
  .verify-card { border-top: 2px solid #7A0C35; }
  .paper-perforation { opacity: 0.28; }
  .paper-icon { background-color: #F5F4F0; color: #182F53; border: 1px solid #182F53; }
  .paper-org, .paper-kv-val, .tl-section-title, .tl-title { color: #141C26; }
  .paper-kind, .paper-amount-label, .paper-kv-label, .section-meta, .tl-note, .tl-step-tag, .verify-label { color: #425063; }
  .paper-amount-band, .paper-kv-grid { background-color: #FFFFFF; border-color: rgba(24, 47, 83, 0.25); box-shadow: none; }
  .paper-amount.is-ink, .verify-code { color: #182F53; }
  .paper-amount.is-accent { color: #7A0C35; }
  .tl-node { box-shadow: none !important; }
  .tl-item.is-done .tl-node { background-color: #EDF5F2; border-color: #1F6A58; color: #1F6A58; }
  .tl-item.is-warn .tl-node { background-color: #F8F4EC; border-color: #8A6A2F; color: #8A6A2F; }
  .tl-item.is-rejected .tl-node { background-color: #F6EFF2; border-color: #7A0C35; color: #7A0C35; }
  .verify-status-strip { border-top-color: rgba(24, 47, 83, 0.2); }
  .verify-status-strip.is-locked { background-color: #EDF5F2; color: #1F6A58; }
  .verify-status-strip.is-guard { background-color: #F8F4EC; color: #8A6A2F; }
}
</style>

<style>
@media print {
  body:has(.ed-drawer-overlay .voucher-stack) > *:not(.ed-drawer-overlay) { display: none !important; }
  .ed-drawer-overlay:has(.voucher-stack) {
    position: static !important;
    inset: auto !important;
    display: block !important;
    background: transparent !important;
    backdrop-filter: none !important;
    overflow: visible !important;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-panel {
    width: 100% !important;
    max-width: 100% !important;
    height: auto !important;
    max-height: none !important;
    box-shadow: none !important;
    border: none !important;
    background-color: #FFFFFF !important;
    color: #141C26 !important;
  }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-header {
    background-color: #FFFFFF !important;
    border-bottom: 2px solid #7A0C35 !important;
    padding: 0 0 10px !important;
    margin-bottom: 14px !important;
  }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-title { color: #141C26 !important; }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-subtitle { color: #425063 !important; }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-body { overflow: visible !important; padding: 0 !important; }
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-close,
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-actions,
  .ed-drawer-overlay:has(.voucher-stack) .ed-drawer-footer { display: none !important; }
}
</style>
