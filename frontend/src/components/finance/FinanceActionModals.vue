<script setup>
import { computed, ref, watch } from 'vue'
import { AlertTriangle } from 'lucide-vue-next'
import BaseModal from '../ui/BaseModal.vue'
import { clampNumber, formatMoney } from '../../utils/format'

const props = defineProps({
  showBudget: { type: Boolean, default: false },
  submittingBudget: { type: Boolean, default: false },
  budgetForm: { type: Object, required: true },
  showBatch: { type: Boolean, default: false },
  submittingBatch: { type: Boolean, default: false },
  batchForm: { type: Object, required: true },
  showClaim: { type: Boolean, default: false },
  submittingClaim: { type: Boolean, default: false },
  claimForm: { type: Object, required: true },
  approvedBudgets: { type: Array, default: () => [] },
  rejectModal: { type: Object, required: true },
})

const emit = defineEmits([
  'close-budget',
  'submit-budget',
  'close-batch',
  'submit-batch',
  'close-claim',
  'submit-claim',
  'close-reject',
  'submit-reject',
])

const budgetSubmitted = ref(false)
const touchedBudget = ref({})
const batchSubmitted = ref(false)
const touchedBatch = ref({})
const claimSubmitted = ref(false)
const touchedClaim = ref({})
const rejectSubmitted = ref(false)
const touchedReject = ref(false)

watch(
  () => props.showBudget,
  () => {
    budgetSubmitted.value = false
    touchedBudget.value = {}
  },
)

watch(
  () => props.showBatch,
  () => {
    batchSubmitted.value = false
    touchedBatch.value = {}
  },
)

watch(
  () => props.showClaim,
  () => {
    claimSubmitted.value = false
    touchedClaim.value = {}
  },
)

watch(
  () => props.rejectModal?.visible,
  () => {
    rejectSubmitted.value = false
    touchedReject.value = false
  },
)

const touchBudget = (field) => { touchedBudget.value = { ...touchedBudget.value, [field]: true } }
const touchBatch = (field) => { touchedBatch.value = { ...touchedBatch.value, [field]: true } }
const touchClaim = (field) => { touchedClaim.value = { ...touchedClaim.value, [field]: true } }
const isBlank = (val) => val === '' || val === null || val === undefined || String(val).trim() === ''
const hasExcessDecimals = (raw) => {
  const s = String(raw ?? '').trim()
  return s.includes('.') && !/^\d+(\.\d{1,2})?$/.test(s)
}

function getTodayIsoDate() {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

const todayIso = computed(() => (props.showBatch ? getTodayIsoDate() : getTodayIsoDate()))

const budgetTitleError = computed(() => {
  const trimmed = String(props.budgetForm?.budget_title ?? '').trim()
  if (!trimmed) return touchedBudget.value.budget_title || budgetSubmitted.value ? '请填写预算项目名称' : ''
  return trimmed.length < 2 ? '预算项目名称至少需要 2 个字符' : ''
})

const budgetAmountError = computed(() => {
  const raw = props.budgetForm?.planned_amount
  if (isBlank(raw)) return touchedBudget.value.planned_amount || budgetSubmitted.value ? '请填写核定预算额度' : ''
  const amt = Number(raw)
  if (!Number.isFinite(amt) || amt <= 0) return '核定额度须大于 0 元'
  if (hasExcessDecimals(raw)) return '金额最多保留 2 位小数'
  if (amt > 100000) return '单笔专项预算核定额度不能超过 100,000 元'
  return ''
})

const budgetTermError = computed(() =>
  !String(props.budgetForm?.term_name ?? '').trim() && (touchedBudget.value.term_name || budgetSubmitted.value)
    ? '请填写所属学期'
    : '',
)

const budgetDescError = computed(() =>
  !String(props.budgetForm?.budget_desc ?? '').trim() && (touchedBudget.value.budget_desc || budgetSubmitted.value)
    ? '请填写测算依据与用途说明'
    : '',
)

const hasBudgetValidationError = computed(() =>
  Boolean(budgetTitleError.value || budgetAmountError.value || budgetTermError.value || budgetDescError.value),
)

const batchTitleError = computed(() => {
  const trimmed = String(props.batchForm?.batch_title ?? '').trim()
  if (!trimmed) return touchedBatch.value.batch_title || batchSubmitted.value ? '请填写收缴批次标题' : ''
  return trimmed.length < 2 ? '收缴批次标题至少需要 2 个字符' : ''
})

const batchAmountError = computed(() => {
  const raw = props.batchForm?.amount_per_student
  if (isBlank(raw)) return touchedBatch.value.amount_per_student || batchSubmitted.value ? '请填写人均应缴金额' : ''
  const amt = Number(raw)
  if (!Number.isFinite(amt) || amt <= 0) return '人均应缴金额须大于 0 元'
  if (hasExcessDecimals(raw)) return '金额最多保留 2 位小数'
  if (amt > 10000) return '人均应缴金额不能超过 10,000 元'
  return ''
})

const batchDueDateError = computed(() => {
  const raw = String(props.batchForm?.due_date ?? '').trim()
  if (!raw) return touchedBatch.value.due_date || batchSubmitted.value ? '请选择缴费截止日期' : ''
  if (raw < todayIso.value) return '缴费截止日期不能早于今天'
  return ''
})

const batchTermError = computed(() =>
  !String(props.batchForm?.term_name ?? '').trim() && (touchedBatch.value.term_name || batchSubmitted.value)
    ? '请填写所属学期'
    : '',
)

const hasBatchValidationError = computed(() =>
  Boolean(batchTitleError.value || batchAmountError.value || batchDueDateError.value || batchTermError.value),
)

const claimBudgetError = computed(() =>
  isBlank(props.claimForm?.budget_id) && (touchedClaim.value.budget_id || claimSubmitted.value)
    ? '请选择所属专项预算'
    : '',
)

const claimTitleError = computed(() => {
  const trimmed = String(props.claimForm?.claim_title ?? '').trim()
  if (!trimmed) return touchedClaim.value.claim_title || claimSubmitted.value ? '请填写报销事项名称' : ''
  return trimmed.length < 2 ? '报销事项名称至少需要 2 个字符' : ''
})

const claimAmountError = computed(() => {
  const raw = props.claimForm?.claim_amount
  if (isBlank(raw)) return touchedClaim.value.claim_amount || claimSubmitted.value ? '请填写申请报销金额' : ''
  const amt = Number(raw)
  if (!Number.isFinite(amt) || amt <= 0) return '申请报销金额须大于 0 元'
  if (hasExcessDecimals(raw)) return '金额最多保留 2 位小数'
  if (amt > 100000) return '单笔报销申请金额不能超过 100,000 元'
  return ''
})

const claimDateError = computed(() =>
  isBlank(props.claimForm?.expense_date) && (touchedClaim.value.expense_date || claimSubmitted.value)
    ? '请选择实际消费日期'
    : '',
)

const claimVendorError = computed(() => {
  const trimmed = String(props.claimForm?.vendor_name ?? '').trim()
  if (!trimmed) return touchedClaim.value.vendor_name || claimSubmitted.value ? '请填写开票商户名称' : ''
  return trimmed.length < 2 ? '开票商户名称至少需要 2 个字符' : ''
})

const claimInvoiceError = computed(() => {
  const trimmed = String(props.claimForm?.invoice_no ?? '').trim()
  if (!trimmed) return touchedClaim.value.invoice_no || claimSubmitted.value ? '请填写电子发票号码或凭证号' : ''
  return trimmed.length < 2 ? '电子发票号码或凭证号至少需要 2 个字符' : ''
})

const claimReasonError = computed(() =>
  !String(props.claimForm?.claim_reason ?? '').trim() && (touchedClaim.value.claim_reason || claimSubmitted.value)
    ? '请填写物资清单与用途说明'
    : '',
)

const hasClaimValidationError = computed(() =>
  Boolean(
    claimBudgetError.value ||
      claimTitleError.value ||
      claimAmountError.value ||
      claimDateError.value ||
      claimVendorError.value ||
      claimInvoiceError.value ||
      claimReasonError.value,
  ),
)

const rejectReasonError = computed(() =>
  !String(props.rejectModal?.reason ?? '').trim() && (touchedReject.value || rejectSubmitted.value)
    ? '请填写具体驳回说明或审核意见'
    : '',
)

const hasRejectValidationError = computed(() => Boolean(rejectReasonError.value))

const selectedBudget = computed(
  () => props.approvedBudgets.find((b) => String(b.budget_id) === String(props.claimForm?.budget_id)) || null,
)

const selectedBudgetOptionTitle = computed(() => {
  const b = selectedBudget.value
  if (!b) return '请选择已批准的专项预算'
  return `${b.budget_title}（余 ${formatMoney(b.fn_remaining_quota ?? b.remaining_amount ?? b.remaining_budget)}）`
})

const budgetPreview = computed(() => {
  const b = selectedBudget.value
  if (!b) return null
  const planned = Math.max(0, Number(b.planned_amount ?? 0))
  const remaining = Math.max(0, Number(b.fn_remaining_quota ?? b.remaining_amount ?? b.remaining_budget ?? 0))
  const used = b.used_amount != null ? Math.max(0, Number(b.used_amount)) : Math.max(0, planned - remaining)
  const rawAmt = Number(props.claimForm?.claim_amount)
  const claimAmt = Number.isFinite(rawAmt) && rawAmt > 0 ? rawAmt : 0
  const projectedRemaining = Number((remaining - claimAmt).toFixed(2))
  const isOver = claimAmt > 0 && projectedRemaining < -0.0001
  const exceedAmount = isOver ? Number((claimAmt - remaining).toFixed(2)) : 0
  const totalScale = planned > 0 ? planned : Math.max(remaining, claimAmt, 1)
  const usedPct = clampNumber((used / totalScale) * 100, 0, 100, 0)
  const claimPct = isOver
    ? Math.max(0, 100 - usedPct)
    : clampNumber((claimAmt / totalScale) * 100, 0, Math.max(0, 100 - usedPct), 0)
  const afterRatio = totalScale > 0 ? projectedRemaining / totalScale : 0
  const tone = isOver ? 'over' : claimAmt > 0 && afterRatio <= 0.2 ? 'brass' : 'jade'
  const statusLabel = isOver ? '超出预算' : tone === 'brass' ? '余量偏紧' : '额度充足'

  return {
    planned,
    used,
    remaining,
    claimAmt,
    projectedRemaining,
    isOver,
    exceedAmount,
    usedPct: Number(usedPct.toFixed(2)),
    claimPct: Number(claimPct.toFixed(2)),
    tone,
    statusLabel,
  }
})

const isBudgetReject = computed(() => props.rejectModal?.targetType === 'BUDGET')
const rejectTargetTitle = computed(() =>
  isBudgetReject.value
    ? props.rejectModal?.record?.budget_title || '未命名专项预算'
    : props.rejectModal?.record?.claim_title || '未命名报销申请单',
)
const rejectTargetAmount = computed(() => {
  const rec = props.rejectModal?.record
  if (!rec) return null
  const val = isBudgetReject.value ? rec.planned_amount : rec.claim_amount
  return val !== undefined && val !== null ? Number(val) : null
})

function closeBudgetModal() {
  if (props.submittingBudget) return
  emit('close-budget')
}

function closeBatchModal() {
  if (props.submittingBatch) return
  emit('close-batch')
}

function closeClaimModal() {
  if (props.submittingClaim) return
  emit('close-claim')
}

function closeRejectModal() {
  if (props.rejectModal?.submitting) return
  emit('close-reject')
}

function handleSubmitBudget() {
  if (props.submittingBudget) return
  budgetSubmitted.value = true
  if (!hasBudgetValidationError.value) emit('submit-budget')
}

function handleSubmitBatch() {
  if (props.submittingBatch) return
  batchSubmitted.value = true
  if (!hasBatchValidationError.value) emit('submit-batch')
}

function handleSubmitClaim() {
  if (props.submittingClaim) return
  claimSubmitted.value = true
  if (!hasClaimValidationError.value) emit('submit-claim')
}

function handleSubmitReject() {
  if (props.rejectModal?.submitting) return
  rejectSubmitted.value = true
  if (!hasRejectValidationError.value) emit('submit-reject')
}
</script>

<template>
  <BaseModal
    :model-value="showBudget"
    title="编制专项预算"
    subtitle="提交后由指导教师审批，通过后可用于对应活动报销。"
    :close-on-overlay="!submittingBudget"
    @close="closeBudgetModal"
  >
    <form id="fin-budget-form" class="modal-form fin-modal-scope" novalidate @submit.prevent="handleSubmitBudget">
      <div class="field">
        <label for="fin-bgt-title" class="field-label">预算项目名称 *</label>
        <input
          id="fin-bgt-title"
          v-model="budgetForm.budget_title"
          name="budget_title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="budgetForm.budget_title || undefined"
          placeholder="例如：致理楼复习讲义印制与学习资料专项"
          :aria-invalid="Boolean(budgetTitleError)"
          :aria-describedby="budgetTitleError ? 'fin-bgt-title-err' : undefined"
          required
          @blur="touchBudget('budget_title')"
        />
        <p v-if="budgetTitleError" id="fin-bgt-title-err" class="field-error" role="alert">{{ budgetTitleError }}</p>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label for="fin-bgt-cat" class="field-label">预算类别</label>
          <select
            id="fin-bgt-cat"
            v-model="budgetForm.budget_category"
            name="budget_category"
            class="ed-select"
            :title="budgetForm.budget_category"
          >
            <option value="学术科创">学术科创</option>
            <option value="文体团建">文体团建</option>
            <option value="班务运维">班务运维</option>
            <option value="荣誉激励">荣誉激励</option>
          </select>
        </div>

        <div class="field">
          <label for="fin-bgt-amt" class="field-label">核定额度（元）*</label>
          <input
            id="fin-bgt-amt"
            v-model="budgetForm.planned_amount"
            name="planned_amount"
            type="number"
            inputmode="decimal"
            autocomplete="off"
            min="0.01"
            max="100000"
            step="0.01"
            class="ed-input tabular-nums"
            placeholder="500.00"
            :aria-invalid="Boolean(budgetAmountError)"
            :aria-describedby="budgetAmountError ? 'fin-bgt-amt-err' : undefined"
            required
            @blur="touchBudget('planned_amount')"
          />
          <p v-if="budgetAmountError" id="fin-bgt-amt-err" class="field-error" role="alert">{{ budgetAmountError }}</p>
        </div>
      </div>

      <div class="field">
        <label for="fin-bgt-term" class="field-label">所属学期 *</label>
        <input
          id="fin-bgt-term"
          v-model="budgetForm.term_name"
          name="term_name"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="budgetForm.term_name || undefined"
          :aria-invalid="Boolean(budgetTermError)"
          :aria-describedby="budgetTermError ? 'fin-bgt-term-err' : undefined"
          required
          @blur="touchBudget('term_name')"
        />
        <p v-if="budgetTermError" id="fin-bgt-term-err" class="field-error" role="alert">{{ budgetTermError }}</p>
      </div>

      <div class="field">
        <label for="fin-bgt-desc" class="field-label">测算依据与用途说明 *</label>
        <textarea
          id="fin-bgt-desc"
          v-model="budgetForm.budget_desc"
          name="budget_desc"
          class="ed-textarea"
          placeholder="说明物资数量与单价测算，如：致理楼复习讲义印制、沧海餐厅茶歇补给等"
          :aria-invalid="Boolean(budgetDescError)"
          :aria-describedby="budgetDescError ? 'fin-bgt-desc-err' : undefined"
          required
          @blur="touchBudget('budget_desc')"
        />
        <p v-if="budgetDescError" id="fin-bgt-desc-err" class="field-error" role="alert">{{ budgetDescError }}</p>
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="submittingBudget" @click="closeBudgetModal">取消</button>
      <button
        type="submit"
        form="fin-budget-form"
        class="ed-btn ed-btn--ink"
        :disabled="submittingBudget || hasBudgetValidationError"
        :aria-busy="submittingBudget"
      >
        {{ submittingBudget ? '提交中…' : '提交审批' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="showBatch"
    title="发起班费收缴"
    subtitle="发起后将为全班在籍同学生成待缴记录。"
    :close-on-overlay="!submittingBatch"
    @close="closeBatchModal"
  >
    <form id="fin-batch-form" class="modal-form fin-modal-scope" novalidate @submit.prevent="handleSubmitBatch">
      <div class="field">
        <label for="fin-batch-title" class="field-label">收缴批次标题 *</label>
        <input
          id="fin-batch-title"
          v-model="batchForm.batch_title"
          name="batch_title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="batchForm.batch_title || undefined"
          placeholder="例如：2026-2027学年第二学期班费收缴"
          :aria-invalid="Boolean(batchTitleError)"
          :aria-describedby="batchTitleError ? 'fin-batch-title-err' : undefined"
          required
          @blur="touchBatch('batch_title')"
        />
        <p v-if="batchTitleError" id="fin-batch-title-err" class="field-error" role="alert">{{ batchTitleError }}</p>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label for="fin-batch-amt" class="field-label">人均应缴（元）*</label>
          <input
            id="fin-batch-amt"
            v-model="batchForm.amount_per_student"
            name="amount_per_student"
            type="number"
            inputmode="decimal"
            autocomplete="off"
            min="0.01"
            max="10000"
            step="0.01"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(batchAmountError)"
            :aria-describedby="batchAmountError ? 'fin-batch-amt-err' : undefined"
            required
            @blur="touchBatch('amount_per_student')"
          />
          <p v-if="batchAmountError" id="fin-batch-amt-err" class="field-error" role="alert">{{ batchAmountError }}</p>
        </div>

        <div class="field">
          <label for="fin-batch-due" class="field-label">截止日期 *</label>
          <input
            id="fin-batch-due"
            v-model="batchForm.due_date"
            name="due_date"
            type="date"
            :min="todayIso"
            autocomplete="off"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(batchDueDateError)"
            :aria-describedby="batchDueDateError ? 'fin-batch-due-err' : undefined"
            required
            @blur="touchBatch('due_date')"
          />
          <p v-if="batchDueDateError" id="fin-batch-due-err" class="field-error" role="alert">{{ batchDueDateError }}</p>
        </div>
      </div>

      <div class="field">
        <label for="fin-batch-term" class="field-label">所属学期 *</label>
        <input
          id="fin-batch-term"
          v-model="batchForm.term_name"
          name="term_name"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="batchForm.term_name || undefined"
          :aria-invalid="Boolean(batchTermError)"
          :aria-describedby="batchTermError ? 'fin-batch-term-err' : undefined"
          required
          @blur="touchBatch('term_name')"
        />
        <p v-if="batchTermError" id="fin-batch-term-err" class="field-error" role="alert">{{ batchTermError }}</p>
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="submittingBatch" @click="closeBatchModal">取消</button>
      <button
        type="submit"
        form="fin-batch-form"
        class="ed-btn ed-btn--ink"
        :disabled="submittingBatch || hasBatchValidationError"
        :aria-busy="submittingBatch"
      >
        {{ submittingBatch ? '创建中…' : '确认发起' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="showClaim"
    title="提交报销申请"
    subtitle="核对电子发票并关联专项预算，提交后由指导教师审核入账。"
    :close-on-overlay="!submittingClaim"
    @close="closeClaimModal"
  >
    <form id="fin-claim-form" class="modal-form fin-modal-scope" novalidate @submit.prevent="handleSubmitClaim">
      <div class="field">
        <label for="fin-clm-budget" class="field-label">所属专项预算 *</label>
        <select
          id="fin-clm-budget"
          v-model="claimForm.budget_id"
          name="budget_id"
          class="ed-select"
          :title="selectedBudgetOptionTitle"
          :aria-invalid="Boolean(claimBudgetError)"
          :aria-describedby="claimBudgetError ? 'fin-clm-budget-err' : undefined"
          required
          @blur="touchClaim('budget_id')"
        >
          <option value="" disabled>请选择已批准的专项预算</option>
          <option v-for="b in approvedBudgets" :key="b.budget_id" :value="String(b.budget_id)">
            {{ b.budget_title }}（余 {{ formatMoney(b.fn_remaining_quota ?? b.remaining_amount ?? b.remaining_budget) }}）
          </option>
        </select>
        <p v-if="claimBudgetError" id="fin-clm-budget-err" class="field-error" role="alert">{{ claimBudgetError }}</p>
      </div>

      <div class="field">
        <label for="fin-clm-title" class="field-label">报销事项 *</label>
        <input
          id="fin-clm-title"
          v-model="claimForm.claim_title"
          name="claim_title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="claimForm.claim_title || undefined"
          placeholder="例如：沧海餐厅茶歇 / 元平体育馆羽毛球用球"
          :aria-invalid="Boolean(claimTitleError)"
          :aria-describedby="claimTitleError ? 'fin-clm-title-err' : undefined"
          required
          @blur="touchClaim('claim_title')"
        />
        <p v-if="claimTitleError" id="fin-clm-title-err" class="field-error" role="alert">{{ claimTitleError }}</p>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label for="fin-clm-amt" class="field-label">申请金额（元）*</label>
          <input
            id="fin-clm-amt"
            v-model="claimForm.claim_amount"
            name="claim_amount"
            type="number"
            inputmode="decimal"
            autocomplete="off"
            min="0.01"
            max="100000"
            step="0.01"
            class="ed-input tabular-nums"
            placeholder="120.00"
            :aria-invalid="Boolean(claimAmountError)"
            :aria-describedby="claimAmountError ? 'fin-clm-amt-err' : undefined"
            required
            @blur="touchClaim('claim_amount')"
          />
          <p v-if="claimAmountError" id="fin-clm-amt-err" class="field-error" role="alert">{{ claimAmountError }}</p>
        </div>

        <div class="field">
          <label for="fin-clm-date" class="field-label">消费日期 *</label>
          <input
            id="fin-clm-date"
            v-model="claimForm.expense_date"
            name="expense_date"
            type="date"
            autocomplete="off"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(claimDateError)"
            :aria-describedby="claimDateError ? 'fin-clm-date-err' : undefined"
            required
            @blur="touchClaim('expense_date')"
          />
          <p v-if="claimDateError" id="fin-clm-date-err" class="field-error" role="alert">{{ claimDateError }}</p>
        </div>
      </div>

      <div v-if="budgetPreview" class="budget-preview-box" :class="`is-${budgetPreview.tone}`" aria-live="polite">
        <div class="bp-head">
          <span class="bp-title">提交后预计预算余量（核定 {{ formatMoney(budgetPreview.planned) }}）</span>
          <span class="bp-badge mono-meta" :class="`is-${budgetPreview.tone}`">{{ budgetPreview.statusLabel }}</span>
        </div>

        <div class="bp-track" aria-hidden="true">
          <div v-if="budgetPreview.usedPct > 0" class="bp-seg bp-seg--used" :style="{ width: `${budgetPreview.usedPct}%` }" />
          <div class="bp-seg bp-seg--claim" :class="`is-${budgetPreview.tone}`" :style="{ width: `${budgetPreview.claimPct}%` }" />
        </div>

        <div class="bp-readout mono-meta tabular-nums">
          <span class="bp-left">当前剩余 {{ formatMoney(budgetPreview.remaining) }}</span>
          <span class="bp-right" :class="`is-${budgetPreview.tone}`">
            扣除本次后剩余 {{ formatMoney(budgetPreview.projectedRemaining) }}
          </span>
        </div>

        <div v-if="budgetPreview.isOver" class="bp-over-tip">
          <AlertTriangle :size="13" :stroke-width="2.1" aria-hidden="true" />
          <span>超出该预算剩余额度 {{ formatMoney(budgetPreview.exceedAmount) }}（超额单据无法通过核销审批）</span>
        </div>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label for="fin-clm-vendor" class="field-label">开票商户 *</label>
          <input
            id="fin-clm-vendor"
            v-model="claimForm.vendor_name"
            name="vendor_name"
            type="text"
            autocomplete="off"
            class="ed-input"
            :title="claimForm.vendor_name || undefined"
            placeholder="例如：深圳大学沧海餐厅 / 致理楼文印中心"
            :aria-invalid="Boolean(claimVendorError)"
            :aria-describedby="claimVendorError ? 'fin-clm-vendor-err' : undefined"
            required
            @blur="touchClaim('vendor_name')"
          />
          <p v-if="claimVendorError" id="fin-clm-vendor-err" class="field-error" role="alert">{{ claimVendorError }}</p>
        </div>

        <div class="field">
          <label for="fin-clm-inv" class="field-label">数电发票号码（20位）*</label>
          <input
            id="fin-clm-inv"
            v-model="claimForm.invoice_no"
            name="invoice_no"
            type="text"
            autocomplete="off"
            spellcheck="false"
            class="ed-input tabular-nums"
            :title="claimForm.invoice_no || undefined"
            placeholder="例如：26442000001889120431"
            :aria-invalid="Boolean(claimInvoiceError)"
            :aria-describedby="claimInvoiceError ? 'fin-clm-inv-err' : undefined"
            required
            @blur="touchClaim('invoice_no')"
          />
          <p v-if="claimInvoiceError" id="fin-clm-inv-err" class="field-error" role="alert">{{ claimInvoiceError }}</p>
        </div>
      </div>

      <div class="field">
        <label for="fin-clm-reason" class="field-label">物资清单与用途说明 *</label>
        <textarea
          id="fin-clm-reason"
          v-model="claimForm.claim_reason"
          name="claim_reason"
          class="ed-textarea"
          placeholder="例如：沧海餐厅茶歇、致理楼复习讲义印制或元平体育馆羽毛球用球采购明细"
          :aria-invalid="Boolean(claimReasonError)"
          :aria-describedby="claimReasonError ? 'fin-clm-reason-err' : undefined"
          required
          @blur="touchClaim('claim_reason')"
        />
        <p v-if="claimReasonError" id="fin-clm-reason-err" class="field-error" role="alert">{{ claimReasonError }}</p>
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="submittingClaim" @click="closeClaimModal">取消</button>
      <button
        type="submit"
        form="fin-claim-form"
        class="ed-btn ed-btn--accent"
        :disabled="submittingClaim || hasClaimValidationError"
        :aria-busy="submittingClaim"
      >
        {{ submittingClaim ? '提交中…' : '提交报销' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="Boolean(rejectModal.visible)"
    :title="isBudgetReject ? '驳回预算申报' : '驳回报销申请'"
    :subtitle="isBudgetReject ? '驳回后将退回班委调整测算并重新申报' : '驳回后该报销申请将终止核销流程'"
    max-width="460px"
    :close-on-overlay="!rejectModal.submitting"
    @close="closeRejectModal"
  >
    <form id="fin-reject-form" class="modal-form fin-modal-scope" novalidate @submit.prevent="handleSubmitReject">
      <div class="reject-target-box">
        <span class="reject-kind mono-meta">{{ isBudgetReject ? '专项预算' : '报销申请单' }}</span>
        <div class="reject-target-row">
          <strong class="reject-title" :title="rejectTargetTitle">{{ rejectTargetTitle }}</strong>
          <span v-if="rejectTargetAmount !== null" class="mono-meta tabular-nums reject-amt">{{ formatMoney(rejectTargetAmount) }}</span>
        </div>
      </div>

      <div class="field">
        <label for="fin-reject-reason" class="field-label">驳回原因 / 审核意见 *</label>
        <textarea
          id="fin-reject-reason"
          v-model="rejectModal.reason"
          name="reject_reason"
          class="ed-textarea"
          placeholder="请填写具体驳回说明…"
          :aria-invalid="Boolean(rejectReasonError)"
          :aria-describedby="rejectReasonError ? 'fin-reject-reason-err' : undefined"
          required
          @blur="touchedReject = true"
        />
        <p v-if="rejectReasonError" id="fin-reject-reason-err" class="field-error" role="alert">{{ rejectReasonError }}</p>
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="Boolean(rejectModal.submitting)" @click="closeRejectModal">取消</button>
      <button
        type="submit"
        form="fin-reject-form"
        class="ed-btn ed-btn--accent"
        :disabled="Boolean(rejectModal.submitting) || hasRejectValidationError"
        :aria-busy="Boolean(rejectModal.submitting)"
      >
        {{ rejectModal.submitting ? '驳回中…' : '确认驳回' }}
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}
.modal-form .field {
  min-width: 0;
  max-width: 100%;
}
.modal-form .ed-input,
.modal-form .ed-textarea {
  min-width: 0;
  max-width: 100%;
}
.modal-form .ed-textarea {
  max-height: clamp(120px, 28vh, 240px);
  max-height: clamp(120px, 28dvh, 240px);
}
.field-error {
  margin: 2px 0 0;
  padding: 4px 8px;
  border-left: 2px solid var(--accent);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.4;
}
.ed-select {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ed-input[aria-invalid='true'],
.ed-select[aria-invalid='true'],
.ed-textarea[aria-invalid='true'] {
  border-color: var(--accent);
}
input[type='number'],
input[type='date'] {
  font-variant-numeric: tabular-nums;
}
.budget-preview-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 11px 12px;
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
  background-color: var(--jade-soft);
  transition: border-color 180ms var(--ease-snap), background-color 180ms var(--ease-snap);
}
.budget-preview-box.is-brass {
  border-color: var(--brass-border);
  border-top-color: var(--brass);
  background-color: var(--brass-soft);
}
.budget-preview-box.is-over {
  border-color: var(--accent-border);
  border-top-color: var(--accent);
  background-color: var(--accent-soft);
}
.bp-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 10px;
  flex-wrap: wrap;
  min-width: 0;
}
.bp-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}
.bp-badge {
  padding: 1px 6px;
  font-size: 11.5px;
  font-weight: 600;
  border: 1px solid currentColor;
  white-space: nowrap;
}
.bp-badge.is-jade { color: var(--jade); background-color: var(--jade-soft); }
.bp-badge.is-brass { color: var(--brass); background-color: var(--surface-card); }
.bp-badge.is-over { color: var(--ink-on-brand); background-color: var(--accent); border-color: var(--accent); }
.bp-track {
  display: flex;
  align-items: stretch;
  width: 100%;
  height: 8px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  overflow: hidden;
}
.bp-seg {
  height: 100%;
  flex: 0 0 auto;
  transition: width 240ms var(--ease-expo), background-color 180ms var(--ease-snap);
}
.bp-seg--used {
  background-image: repeating-linear-gradient(-45deg, rgba(24, 47, 83, 0.24) 0 3px, rgba(24, 47, 83, 0.08) 3px 6px);
  border-right: 1px solid rgba(24, 47, 83, 0.3);
}
.bp-seg--claim.is-jade { background-color: var(--jade); }
.bp-seg--claim.is-brass { background-color: var(--brass); }
.bp-seg--claim.is-over {
  background-color: var(--accent);
  background-image: repeating-linear-gradient(-45deg, var(--accent) 0 4px, var(--accent-hover) 4px 8px);
}
.bp-readout {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
}
.bp-left { color: var(--ink-secondary); white-space: nowrap; }
.bp-right { font-weight: 700; white-space: nowrap; transition: color 160ms var(--ease-snap); }
.bp-right.is-jade { color: var(--jade); }
.bp-right.is-brass { color: var(--brass); }
.bp-right.is-over { color: var(--accent); }
.bp-over-tip {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding-top: 6px;
  border-top: 1px dashed var(--accent-border);
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.45;
}
.bp-over-tip svg {
  flex-shrink: 0;
  margin-top: 2px;
}
.reject-target-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border: 1px solid var(--hairline);
  border-left: 2px solid var(--accent);
  background-color: var(--bg-canvas);
}
.reject-kind { font-size: 12px; color: var(--ink-muted); }
.reject-target-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.reject-title { font-size: 14px; font-weight: 600; color: var(--ink-primary); min-width: 0; word-break: break-word; }
.reject-amt { color: var(--accent); font-weight: 600; white-space: nowrap; }
@media (prefers-reduced-motion: reduce) {
  .budget-preview-box,
  .bp-seg,
  .bp-right {
    transition: none;
  }
}
</style>

<style>
.ed-modal-panel:has(.fin-modal-scope) {
  max-height: calc(100vh - 48px);
  max-height: calc(100dvh - 48px);
  overflow: hidden;
}
</style>
