<script setup>
import { ref, reactive, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import {
  Plus,
  CheckCircle2,
  Clock,
  XCircle,
  FileEdit,
  ShieldCheck,
  Wallet,
  ArrowRight,
  RefreshCw,
  CreditCard,
  Receipt,
  Copy,
  Check,
  Loader2,
  Undo2,
  RotateCcw,
  AlertTriangle,
} from 'lucide-vue-next'
import BaseModal from '../ui/BaseModal.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import { pushToast, withdrawExpenseClaim } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { useCountUp, getCappedStaggerMs } from '../../composables/useMotion'
import { extractErrorMessage, formatMoney, formatDate, formatDateTime } from '../../utils/format'

const props = defineProps({
  batches: { type: Array, default: () => [] },
  myClaims: { type: Array, default: () => [] },
  categories: { type: Array, default: () => [] },
  myStudentId: { type: [Number, String], default: null },
  myDisplayName: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  busyKey: { type: String, default: '' },
  submittingClaim: { type: Boolean, default: false },
  submittedTick: { type: Number, default: 0 },
})

const emit = defineEmits(['pay-my-fee', 'submit-application', 'refresh'])

const PAY_CHANNELS = ['微信支付', '支付宝', '校园卡']
const QUICK_AMOUNTS = [50, 100, 200, 500]
const CLAIM_FILTERS = [
  { key: 'ALL', label: '全部' },
  { key: 'PENDING', label: '审核中' },
  { key: 'APPROVED', label: '已批准' },
  { key: 'REJECTED', label: '已退回' },
]

const selectedChannel = ref('微信支付')
const selectedBatchId = ref(null)
const claimStatusFilter = ref('ALL')
const showCreateModal = ref(false)
const detailClaim = ref(null)
const showDetailModal = ref(false)
const { copiedKey: copiedCode, copy: copyCode } = useCopyFeedback({ errorToast: false })
const formSubmitted = ref(false)
const tappedPreset = ref(null)
const confirmWithdrawId = ref(null)
const withdrawingClaimId = ref(null)
const resubmitSourceClaim = ref(null)
const touched = reactive({ budget_id: false, claim_title: false, claim_amount: false, claim_reason: false })
const APPLY_FIELD_IDS = [
  'stu-apply-direction',
  'stu-apply-title',
  'stu-apply-amount',
  'stu-apply-reason',
  'stu-apply-vendor',
  'stu-apply-receipt',
]
let tapTimer = null
let lastSubmitAt = 0

onBeforeUnmount(() => {
  if (tapTimer) clearTimeout(tapTimer)
})

const applyForm = reactive({
  budget_id: '',
  claim_title: '',
  claim_amount: '',
  claim_reason: '',
  vendor_name: '',
  receipt_no: '',
})

const safeMyClaims = computed(() => {
  const sid = Number(props.myStudentId)
  if (!Number.isFinite(sid) || sid <= 0) return []
  const list = Array.isArray(props.myClaims) ? props.myClaims : []
  return list.filter((c) => Number(c?.applicant_id) === sid)
})

const filteredMyClaims = computed(() => {
  if (claimStatusFilter.value === 'ALL') return safeMyClaims.value
  return safeMyClaims.value.filter(
    (c) => String(c?.audit_status || 'PENDING').toUpperCase() === claimStatusFilter.value,
  )
})

function mapFriendlyDirection(item) {
  const title = String(item?.budget_title || '').trim()
  const cat = String(item?.budget_category || '').trim()
  const combined = `${title} ${cat}`

  if (combined.includes('名企') || combined.includes('参访') || combined.includes('学术交流')) return '学术交流与名企参访'
  if (combined.includes('学风') || combined.includes('图书') || combined.includes('串讲')) return '学风建设与图书资料'
  if (combined.includes('团日') || combined.includes('团建') || combined.includes('研学')) return '主题团日与科创研学'
  if (combined.includes('茶话会') || combined.includes('元旦') || combined.includes('晚会')) return '班级联欢与年度活动'
  if (combined.includes('体育') || combined.includes('文体') || combined.includes('联谊') || combined.includes('备赛')) return '文体联谊与竞赛后勤'
  if (cat.includes('学术') || cat.includes('科创')) return '学术交流与科创实践'
  const cleaned = title
    .replace(/^202\d[-–—]?202\d学年(第[一二]学期)?/g, '')
    .replace(/^(大[一二三四][春秋]?)/g, '')
    .replace(/(专项预算|经费预算|预算)$/g, '')
    .trim()
  return cleaned || cat || '班级综合活动经费'
}

const directionOptions = computed(() => {
  const raw = Array.isArray(props.categories) ? props.categories : []
  const usedLabels = new Map()
  return raw.map((item) => {
    const baseLabel = mapFriendlyDirection(item)
    const count = usedLabels.get(baseLabel) || 0
    usedLabels.set(baseLabel, count + 1)
    const cleanSub = String(item?.budget_title || '').replace(/(专项预算|预算)$/g, '').trim()
    const displayLabel = count > 0 && cleanSub ? `${baseLabel}（${cleanSub}）` : baseLabel
    return {
      budget_id: Number(item.budget_id),
      label: displayLabel,
      rawTitle: item.budget_title || displayLabel,
      category: item.budget_category || '',
    }
  })
})

const directionLabelMap = computed(() => {
  const map = new Map()
  for (const opt of directionOptions.value) map.set(Number(opt.budget_id), opt.label)
  return map
})

function resolveClaimDirection(claim) {
  return (
    directionLabelMap.value.get(Number(claim?.budget_id)) ||
    mapFriendlyDirection({ budget_title: claim?.budget_title, budget_category: claim?.budget_category })
  )
}

function resolveClaimDirectionShort(claim) {
  return mapFriendlyDirection({ budget_title: claim?.budget_title, budget_category: claim?.budget_category })
}

function isBatchPaid(b) {
  return String(b?.my_payment?.pay_status ?? b?.my_pay_status ?? 'UNPAID').toUpperCase() === 'PAID'
}

const myFeeSummary = computed(() => {
  const list = Array.isArray(props.batches) ? props.batches : []
  let paidCount = 0
  let unpaidCount = 0
  let paidAmount = 0
  let unpaidAmount = 0
  for (const b of list) {
    const amt = Math.max(0, Number(b?.amount_per_person ?? b?.amount_per_student ?? 0))
    if (isBatchPaid(b)) {
      paidCount += 1
      paidAmount += amt
    } else {
      unpaidCount += 1
      unpaidAmount += amt
    }
  }
  return {
    paidCount,
    unpaidCount,
    paidAmount: Number(paidAmount.toFixed(2)),
    unpaidAmount: Number(unpaidAmount.toFixed(2)),
  }
})

const myClaimStats = computed(() => {
  const list = safeMyClaims.value
  let pendingCount = 0
  let approvedCount = 0
  let approvedAmount = 0
  for (const c of list) {
    const st = String(c?.audit_status || 'PENDING').toUpperCase()
    const amt = Math.max(0, Number(c?.claim_amount ?? 0))
    if (st === 'APPROVED') {
      approvedCount += 1
      approvedAmount += amt
    } else if (st === 'PENDING') {
      pendingCount += 1
    }
  }
  return {
    totalCount: list.length,
    pendingCount,
    approvedCount,
    approvedAmount: Number(approvedAmount.toFixed(2)),
  }
})

const activeBatch = computed(() => {
  const list = Array.isArray(props.batches) ? props.batches : []
  if (list.length === 0) return null
  if (selectedBatchId.value != null) {
    const found = list.find((b) => Number(b.batch_id) === Number(selectedBatchId.value))
    if (found) return found
  }
  const unpaidCollecting = list.find(
    (b) => String(b?.batch_status || '').toUpperCase() === 'COLLECTING' && !isBatchPaid(b),
  )
  if (unpaidCollecting) return unpaidCollecting
  return list.find((b) => String(b?.batch_status || '').toUpperCase() === 'COLLECTING') || list[0]
})

const batchAmount = computed(() =>
  activeBatch.value ? Number(activeBatch.value.amount_per_person ?? activeBatch.value.amount_per_student ?? 0) : 0,
)

const animBatchAmount = useCountUp(() => batchAmount.value, { duration: 420, decimals: 2 })
const animPaidCount = useCountUp(() => myFeeSummary.value.paidCount, { duration: 360, decimals: 0 })
const animUnpaidCount = useCountUp(() => myFeeSummary.value.unpaidCount, { duration: 360, decimals: 0 })
const animPaidAmount = useCountUp(() => myFeeSummary.value.paidAmount, { duration: 440, decimals: 2 })
const animUnpaidAmount = useCountUp(() => myFeeSummary.value.unpaidAmount, { duration: 440, decimals: 2 })
const animClaimTotalCount = useCountUp(() => myClaimStats.value.totalCount, { duration: 360, decimals: 0 })
const animClaimPendingCount = useCountUp(() => myClaimStats.value.pendingCount, { duration: 360, decimals: 0 })
const animClaimApprovedAmount = useCountUp(() => myClaimStats.value.approvedAmount, { duration: 440, decimals: 2 })

const myPayment = computed(() => {
  const b = activeBatch.value
  if (!b) return null
  if (b.my_payment && typeof b.my_payment === 'object') return b.my_payment
  return b.my_pay_status ? { pay_status: b.my_pay_status } : null
})

const isMyFeePaid = computed(() => String(myPayment.value?.pay_status || '').toUpperCase() === 'PAID')

const isPayingBusy = computed(() => {
  if (!props.busyKey) return false
  const bid = activeBatch.value?.batch_id
  if (bid != null && props.myStudentId != null && props.busyKey === `pay_${bid}_${props.myStudentId}`) return true
  return props.busyKey.startsWith('pay_')
})

const directionError = computed(() => {
  const id = Number(applyForm.budget_id)
  return (!Number.isFinite(id) || id <= 0) && (touched.budget_id || formSubmitted.value)
    ? '请选择所属活动方向'
    : ''
})

const titleError = computed(() => {
  const t = applyForm.claim_title.trim()
  if (!t) return touched.claim_title || formSubmitted.value ? '请填写申请事项名称' : ''
  return t.length < 2 ? '事项名称至少输入 2 个字' : ''
})

const amountState = computed(() => {
  const raw = applyForm.claim_amount
  const empty = raw === '' || raw === null || raw === undefined
  if (empty) {
    return {
      error: touched.claim_amount || formSubmitted.value ? '请填写申请金额' : '',
      valid: false,
      value: 0,
      hint: '支持精确到分，单笔建议不超过 ¥5,000',
    }
  }
  const num = Number(raw)
  if (!Number.isFinite(num) || num <= 0) return { error: '申请金额须大于 0 元', valid: false, value: 0, hint: '' }
  if (num > 10000) return { error: '单笔学生申请金额不能超过 ¥10,000', valid: false, value: num, hint: '' }
  return {
    error: '',
    valid: true,
    value: Number(num.toFixed(2)),
    hint: num >= 500 ? '大额支出请务必附电子发票或完整订单号' : '金额格式已校验通过',
  }
})

const reasonError = computed(() => {
  const r = applyForm.claim_reason.trim()
  if (!r) return touched.claim_reason || formSubmitted.value ? '请填写用途说明' : ''
  return r.length < 2 ? '用途说明至少输入 2 个字' : ''
})

const hasFormError = computed(() =>
  Boolean(directionError.value || titleError.value || amountState.value.error || reasonError.value),
)

const step1Done = computed(() => Number(applyForm.budget_id) > 0 && applyForm.claim_title.trim().length >= 2)
const step2Done = computed(() => amountState.value.valid && applyForm.claim_reason.trim().length >= 2)
const applyProgressPct = computed(() => {
  let done = 0
  if (Number(applyForm.budget_id) > 0) done += 1
  if (applyForm.claim_title.trim().length >= 2) done += 1
  if (amountState.value.valid) done += 1
  if (applyForm.claim_reason.trim().length >= 2) done += 1
  return done * 25
})
const applyProgressRatio = computed(() => applyProgressPct.value / 100)

function sanitizeAmountRaw(raw) {
  const cleaned = String(raw ?? '').replace(/[^\d.]/g, '')
  if (!cleaned) return ''
  const dotIdx = cleaned.indexOf('.')
  let intPart = dotIdx >= 0 ? cleaned.slice(0, dotIdx) : cleaned
  const fracPart = dotIdx >= 0 ? cleaned.slice(dotIdx + 1).replace(/\./g, '').slice(0, 2) : ''
  intPart = intPart.replace(/^0+(?=\d)/, '')
  if (!intPart && dotIdx >= 0) intPart = '0'
  return dotIdx >= 0 ? `${intPart}.${fracPart}` : intPart
}

function handleAmountKeydown(event) {
  if (event.ctrlKey || event.metaKey || event.altKey) return
  if (['-', '+', 'e', 'E'].includes(event.key)) {
    event.preventDefault()
  }
}

function handleAmountInput(event) {
  const input = event.target
  if (input?.validity?.badInput) {
    applyForm.claim_amount = ''
    input.value = ''
    return
  }
  const normalized = sanitizeAmountRaw(input?.value ?? '')
  applyForm.claim_amount = normalized
  if (input && input.value !== normalized) {
    input.value = normalized
  }
}

function handleAmountPaste(event) {
  const pasted = event.clipboardData?.getData('text')
  if (pasted == null) return
  event.preventDefault()
  const normalized = sanitizeAmountRaw(pasted)
  applyForm.claim_amount = normalized
  touched.claim_amount = true
}

function handleAmountBlur() {
  touched.claim_amount = true
  const raw = String(applyForm.claim_amount ?? '').trim()
  if (!raw) {
    applyForm.claim_amount = ''
    return
  }
  const num = Number(raw)
  if (!Number.isFinite(num) || num < 0) {
    applyForm.claim_amount = ''
    return
  }
  if (num > 0) {
    applyForm.claim_amount = String(Number(num.toFixed(2)))
  } else {
    applyForm.claim_amount = '0'
  }
}

function handlePickQuickAmount(preset) {
  if (props.submittingClaim) return
  applyForm.claim_amount = String(preset)
  touched.claim_amount = true
  tappedPreset.value = preset
  if (tapTimer) clearTimeout(tapTimer)
  tapTimer = setTimeout(() => {
    tappedPreset.value = null
  }, 220)
}

function resetApplyForm() {
  applyForm.budget_id = directionOptions.value.length > 0 ? String(directionOptions.value[0].budget_id) : ''
  applyForm.claim_title = ''
  applyForm.claim_amount = ''
  applyForm.claim_reason = ''
  applyForm.vendor_name = ''
  applyForm.receipt_no = ''
  resubmitSourceClaim.value = null
  formSubmitted.value = false
  touched.budget_id = false
  touched.claim_title = false
  touched.claim_amount = false
  touched.claim_reason = false
  tappedPreset.value = null
  lastSubmitAt = 0
  if (tapTimer) {
    clearTimeout(tapTimer)
    tapTimer = null
  }
}

function focusFieldById(id) {
  if (typeof document === 'undefined' || !id) return
  const el = document.getElementById(id)
  if (el instanceof HTMLElement && !el.hasAttribute('disabled')) {
    el.focus({ preventScroll: false })
  }
}

function focusFirstInvalidField() {
  if (directionError.value) {
    focusFieldById('stu-apply-direction')
  } else if (titleError.value) {
    focusFieldById('stu-apply-title')
  } else if (amountState.value.error) {
    focusFieldById('stu-apply-amount')
  } else if (reasonError.value) {
    focusFieldById('stu-apply-reason')
  }
}

function handleFormEnter(event) {
  if (event.isComposing || event.keyCode === 229) return
  if (props.submittingClaim) {
    event.preventDefault()
    return
  }
  const target = event.target
  if (!(target instanceof HTMLElement)) return
  if (target.tagName === 'TEXTAREA') {
    if (event.ctrlKey || event.metaKey) {
      event.preventDefault()
      handleSubmitApplication()
    }
    return
  }
  if (target.tagName !== 'INPUT' && target.tagName !== 'SELECT') return

  event.preventDefault()
  const currentId = target.id
  if (currentId === 'stu-apply-receipt') {
    handleSubmitApplication()
    return
  }
  if (currentId === 'stu-apply-direction') touched.budget_id = true
  if (currentId === 'stu-apply-title') touched.claim_title = true
  if (currentId === 'stu-apply-amount') {
    handleAmountBlur()
    if (!amountState.value.valid) return
  }
  if (currentId === 'stu-apply-direction' && directionError.value) return
  if (currentId === 'stu-apply-title' && titleError.value) return

  const idx = APPLY_FIELD_IDS.indexOf(currentId)
  if (idx >= 0 && idx < APPLY_FIELD_IDS.length - 1) {
    focusFieldById(APPLY_FIELD_IDS[idx + 1])
  } else {
    handleSubmitApplication()
  }
}

watch(
  directionOptions,
  (opts) => {
    if (!applyForm.budget_id && opts.length > 0) applyForm.budget_id = String(opts[0].budget_id)
  },
  { immediate: true },
)

watch(showCreateModal, async (open) => {
  if (!open) {
    resetApplyForm()
    return
  }
  await nextTick()
  if (!showCreateModal.value) return
  focusFieldById(applyForm.budget_id ? 'stu-apply-title' : 'stu-apply-direction')
})

watch(
  () => props.submittedTick,
  (tick, prev) => {
    if (tick > (prev ?? 0)) {
      showCreateModal.value = false
      resetApplyForm()
    }
  },
)

function openCreateModal() {
  resetApplyForm()
  showCreateModal.value = true
}

function cleanPrefillField(raw, placeholders = []) {
  const val = String(raw ?? '').trim()
  if (!val || val === '—' || placeholders.includes(val)) return ''
  return val
}

function openResubmitModal(claim) {
  if (!claim) return
  confirmWithdrawId.value = null
  showDetailModal.value = false
  resetApplyForm()
  const matchedOption = directionOptions.value.some(
    (opt) => Number(opt.budget_id) === Number(claim.budget_id),
  )
  applyForm.budget_id = matchedOption
    ? String(claim.budget_id)
    : directionOptions.value.length > 0
      ? String(directionOptions.value[0].budget_id)
      : ''
  applyForm.claim_title = String(claim.claim_title || '').trim()
  const amtNum = Number(claim.claim_amount)
  applyForm.claim_amount = Number.isFinite(amtNum) && amtNum > 0 ? String(Number(amtNum.toFixed(2))) : ''
  applyForm.claim_reason = String(claim.claim_reason || '').trim()
  applyForm.vendor_name = cleanPrefillField(claim.vendor_name, ['未登记商户'])
  applyForm.receipt_no = cleanPrefillField(claim.invoice_no, ['线上电子支付凭证'])
  resubmitSourceClaim.value = claim
  showCreateModal.value = true
}

function isOwnPendingClaim(claim) {
  const sid = Number(props.myStudentId)
  return (
    Boolean(claim?.claim_id) &&
    Number.isFinite(sid) &&
    sid > 0 &&
    Number(claim.applicant_id) === sid &&
    String(claim.audit_status || 'PENDING').toUpperCase() === 'PENDING'
  )
}

function isOwnRejectedClaim(claim) {
  const sid = Number(props.myStudentId)
  return (
    Boolean(claim?.claim_id) &&
    Number.isFinite(sid) &&
    sid > 0 &&
    Number(claim.applicant_id) === sid &&
    String(claim.audit_status || '').toUpperCase() === 'REJECTED'
  )
}

function requestWithdrawClaim(claim) {
  if (!isOwnPendingClaim(claim) || withdrawingClaimId.value !== null) return
  confirmWithdrawId.value = claim.claim_id
}

function cancelWithdrawClaim() {
  if (withdrawingClaimId.value !== null) return
  confirmWithdrawId.value = null
}

async function confirmWithdrawClaim(claim) {
  if (!isOwnPendingClaim(claim) || withdrawingClaimId.value !== null) return
  withdrawingClaimId.value = claim.claim_id
  try {
    const res = await withdrawExpenseClaim(claim.claim_id)
    confirmWithdrawId.value = null
    if (showDetailModal.value && Number(detailClaim.value?.claim_id) === Number(claim.claim_id)) {
      showDetailModal.value = false
      detailClaim.value = null
    }
    pushToast({
      type: 'success',
      title: '报销申请已撤回',
      message: res?.message || `《${claim.claim_title}》已从待审队列撤回`,
    })
    emit('refresh')
  } catch (err) {
    pushToast({
      type: 'danger',
      title: '撤回申请失败',
      message: extractErrorMessage(err, '撤回待审报销申请失败，请稍后重试'),
    })
  } finally {
    withdrawingClaimId.value = null
  }
}

function handleCloseCreateModal() {
  if (props.submittingClaim) return
  showCreateModal.value = false
}

function handlePayMyFee() {
  if (!activeBatch.value || isMyFeePaid.value || isPayingBusy.value) return
  emit('pay-my-fee', { batchId: activeBatch.value.batch_id, channel: selectedChannel.value })
}

function handleSubmitApplication() {
  if (props.submittingClaim) return
  const now = Date.now()
  if (now - lastSubmitAt < 400) return
  formSubmitted.value = true
  if (hasFormError.value) {
    focusFirstInvalidField()
    pushToast({ type: 'warning', title: '请完善申请信息', message: '请核对标红提示的必填项与申请金额' })
    return
  }
  lastSubmitAt = now
  const cleanInvoice = applyForm.receipt_no.trim()
  emit('submit-application', {
    budget_id: Number(applyForm.budget_id),
    claim_title: applyForm.claim_title.trim(),
    claim_amount: amountState.value.value,
    claim_reason: applyForm.claim_reason.trim(),
    vendor_name: applyForm.vendor_name.trim(),
    receipt_no: cleanInvoice,
    invoice_no: cleanInvoice,
  })
}

function getClaimStatusMeta(claim) {
  const st = String(claim?.audit_status || 'PENDING').toUpperCase()
  if (st === 'APPROVED') {
    return { key: 'APPROVED', tone: 'jade', label: '已批准发放', step2Label: '已审核', step3Label: '已发放', step2State: 'done', step3State: 'done' }
  }
  if (st === 'REJECTED') {
    return { key: 'REJECTED', tone: 'crimson', label: '已退回', step2Label: '已审核', step3Label: '已退回', step2State: 'done', step3State: 'rejected' }
  }
  return { key: 'PENDING', tone: 'gold', label: '审核中', step2Label: '审核中', step3Label: '待发放', step2State: 'active', step3State: 'upcoming' }
}

function openClaimDetail(claim) {
  confirmWithdrawId.value = null
  detailClaim.value = claim
  showDetailModal.value = true
}

watch(showDetailModal, (open) => {
  if (!open) confirmWithdrawId.value = null
})

function formatClaimCode(claim) {
  const code = String(claim?.claim_no || '').trim()
  return code || (claim?.claim_id != null ? `CLM-${claim.claim_id}` : 'CLM-待生成')
}

const formatMerchantDisplay = (raw) => {
  const val = String(raw || '').trim()
  return !val || val === '—' ? '未登记商户' : val
}

const formatReceiptDisplay = (raw) => {
  const val = String(raw || '').trim()
  return !val || val === '—' ? '线上电子支付凭证' : val
}

function formatTeacherRemark(claim) {
  const opinion = String(claim?.audit_opinion || '').trim()
  if (opinion) return opinion
  const st = String(claim?.audit_status || 'PENDING').toUpperCase()
  if (st === 'APPROVED') return '审核通过，准予按申请金额发放班费。'
  if (st === 'REJECTED') return '申请未通过审核，请核对说明与票据后重新提交。'
  return '已送达指导教师审核队列，审结后同步更新发放状态。'
}

function handleCopyCode(code) {
  if (!code) return
  return copyCode(code, { key: code })
}
</script>

<template>
  <div class="stu-fee-workspace">
    <header class="ed-page-head stu-head clip-reveal" style="--i: 0">
      <div class="stu-head-main">
        <h1 class="ed-page-title stu-page-title">班费申请</h1>
        <span class="ed-tag is-accent">个人班费缴纳与经费报销</span>
      </div>
      <div class="ed-page-head-actions stu-head-right">
        <span v-if="myDisplayName" class="stu-user-chip">
          申请人：<strong>{{ myDisplayName }}</strong>
        </span>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="loading"
          aria-label="刷新个人班费状态"
          @click="emit('refresh')"
        >
          <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
          <span>刷新</span>
        </button>
      </div>
    </header>

    <div v-if="loading && !activeBatch && safeMyClaims.length === 0" aria-label="正在加载个人班费数据">
      <SkeletonLoader variant="card-grid" :count="2" label="正在加载个人班费账单与申请记录" />
    </div>

    <template v-else>
      <section class="bento-hero-grid clip-reveal" style="--i: 1" aria-label="个人班费缴纳与经费申请">
        <article class="hero-block hero-block--blue">
          <div class="hero-block-top">
            <span class="ed-tag is-tech hero-tag">
              <CreditCard :size="14" aria-hidden="true" />
              <span>个人应缴班费</span>
            </span>
            <span v-if="batches.length > 0" class="mono-meta text-muted tabular-nums">
              已缴 {{ animPaidCount }}/{{ batches.length }} 期
            </span>
          </div>

          <div v-if="batches.length > 0" class="personal-stat-strip" aria-label="本人班费缴纳统计">
            <div class="pstat-cell">
              <span class="pstat-label">本人累计已缴</span>
              <strong class="pstat-val is-jade mono-meta tabular-nums" :title="formatMoney(myFeeSummary.paidAmount)">
                {{ formatMoney(animPaidAmount) }}
              </strong>
              <span class="pstat-sub mono-meta tabular-nums">{{ animPaidCount }} 期已结清</span>
            </div>
            <div class="pstat-cell">
              <span class="pstat-label">本人待缴金额</span>
              <strong
                class="pstat-val mono-meta tabular-nums"
                :class="myFeeSummary.unpaidAmount > 0 ? 'is-brass' : 'is-muted'"
                :title="formatMoney(myFeeSummary.unpaidAmount)"
              >
                {{ formatMoney(animUnpaidAmount) }}
              </strong>
              <span class="pstat-sub mono-meta tabular-nums">{{ animUnpaidCount }} 期未缴</span>
            </div>
          </div>

          <div v-if="batches.length > 1" class="batch-switch-pills" role="tablist" aria-label="切换班费批次">
            <button
              v-for="(b, idx) in batches"
              :key="b.batch_id"
              type="button"
              role="tab"
              class="batch-pill"
              :class="{ 'is-active': activeBatch && Number(activeBatch.batch_id) === Number(b.batch_id) }"
              :aria-selected="activeBatch && Number(activeBatch.batch_id) === Number(b.batch_id)"
              :title="b.batch_title ? `第 ${idx + 1} 期 · ${b.batch_title}` : `第 ${idx + 1} 期`"
              @click="selectedBatchId = b.batch_id"
            >
              <i class="batch-dot" :class="isBatchPaid(b) ? 'is-paid' : 'is-unpaid'" aria-hidden="true" />
              <span>第 {{ idx + 1 }} 期</span>
            </button>
          </div>

          <template v-if="activeBatch">
            <h2 class="blue-batch-title" :title="activeBatch.batch_title || '班级班费收缴'">
              {{ activeBatch.batch_title || '班级班费收缴' }}
            </h2>

            <div class="blue-amount-row">
              <span class="display-num blue-amount" :title="formatMoney(batchAmount)">{{ formatMoney(animBatchAmount) }}</span>
              <span v-if="!isMyFeePaid && activeBatch.due_date" class="ed-tag is-muted tabular-nums">
                截止 {{ formatDate(activeBatch.due_date) }}
              </span>
            </div>

            <div v-if="isMyFeePaid" class="paid-seal-box" role="status">
              <div class="paid-seal-headline">
                <CheckCircle2 :size="18" :stroke-width="2.2" aria-hidden="true" />
                <span>已完成本期个人班费缴纳</span>
              </div>
              <dl class="paid-receipt-grid">
                <div class="paid-receipt-item">
                  <dt>缴纳时间</dt>
                  <dd class="tabular-nums" :title="formatDateTime(myPayment?.paid_at, '已确认入账')">
                    {{ formatDateTime(myPayment?.paid_at, '已确认入账') }}
                  </dd>
                </div>
                <div class="paid-receipt-item">
                  <dt>支付渠道</dt>
                  <dd :title="myPayment?.pay_channel || '线上支付'">
                    {{ myPayment?.pay_channel || '线上支付' }}
                  </dd>
                </div>
                <div class="paid-receipt-item">
                  <dt>所属学期</dt>
                  <dd :title="activeBatch.term_name || `批次 #${activeBatch.batch_id}`">
                    {{ activeBatch.term_name || `批次 #${activeBatch.batch_id}` }}
                  </dd>
                </div>
              </dl>
            </div>

            <div v-else class="unpaid-action-zone">
              <div class="unpaid-status-line">
                <span class="ed-tag is-brass">
                  <Clock :size="13" aria-hidden="true" />
                  <span>待缴纳</span>
                </span>
                <span class="channel-prompt">选择支付方式</span>
              </div>

              <div class="pay-channel-group" role="radiogroup" aria-label="选择班费支付方式">
                <button
                  v-for="ch in PAY_CHANNELS"
                  :key="ch"
                  type="button"
                  role="radio"
                  class="pay-channel-btn"
                  :class="{ 'is-selected': selectedChannel === ch }"
                  :aria-checked="selectedChannel === ch"
                  :disabled="isPayingBusy"
                  @click="selectedChannel = ch"
                >
                  {{ ch }}
                </button>
              </div>

              <button
                type="button"
                class="ed-btn ed-btn--tech hero-cta"
                :disabled="isPayingBusy"
                :aria-busy="isPayingBusy"
                @click="handlePayMyFee"
              >
                <Loader2 v-if="isPayingBusy" :size="16" class="is-spinning" aria-hidden="true" />
                <span>{{ isPayingBusy ? '正在确认缴纳…' : '立即缴纳本人班费' }}</span>
                <ArrowRight v-if="!isPayingBusy" :size="16" :stroke-width="2.2" aria-hidden="true" />
              </button>
            </div>
          </template>

          <SkeletonLoader v-else-if="loading" variant="card-grid" :count="1" label="正在加载个人班费账单" />
          <div v-else class="blue-empty-box" role="status">
            <p class="blue-empty-title">暂无待缴班费</p>
            <p class="blue-empty-desc">新批次发布后会在此提醒。</p>
          </div>
        </article>

        <article class="hero-block hero-block--red">
          <div class="hero-block-top">
            <span class="ed-tag is-accent hero-tag">
              <Receipt :size="14" aria-hidden="true" />
              <span>活动经费垫付报销</span>
            </span>
            <span class="mono-meta text-muted tabular-nums">
              已批准 {{ myClaimStats.approvedCount }} 笔
            </span>
          </div>

          <div class="red-body">
            <h2 class="red-hero-title">发起班费使用 / 报销申请</h2>
            <p class="red-hero-desc">
              组织班级学术交流、团日或文体活动垫付经费后，提交用途说明与支付凭证，经指导教师审定后按实发放。
            </p>
            <div class="personal-stat-strip personal-stat-strip--three" aria-label="本人班费申请统计">
              <div class="pstat-cell">
                <span class="pstat-label">累计申请</span>
                <strong class="pstat-val mono-meta tabular-nums" :title="`${myClaimStats.totalCount} 笔`">
                  {{ animClaimTotalCount }} 笔
                </strong>
              </div>
              <div class="pstat-cell">
                <span class="pstat-label">审核中</span>
                <strong
                  class="pstat-val mono-meta tabular-nums"
                  :class="myClaimStats.pendingCount > 0 ? 'is-brass' : 'is-muted'"
                  :title="`${myClaimStats.pendingCount} 笔`"
                >
                  {{ animClaimPendingCount }} 笔
                </strong>
              </div>
              <div class="pstat-cell">
                <span class="pstat-label">已批准发放</span>
                <strong
                  class="pstat-val is-jade mono-meta tabular-nums"
                  :title="formatMoney(myClaimStats.approvedAmount)"
                >
                  {{ formatMoney(animClaimApprovedAmount) }}
                </strong>
              </div>
            </div>

            <div class="red-guide-strip" aria-label="报销申请要素与办理进度">
              <div class="red-guide-head">
                <span class="red-guide-title">报销要素与流程</span>
                <span class="mono-meta text-muted tabular-nums">
                  {{ directionOptions.length > 0 ? `${directionOptions.length} 个可选活动方向` : '按学期预算方向申报' }}
                </span>
              </div>
              <div class="red-guide-steps">
                <span class="red-step-chip"><strong>01</strong> 选活动方向</span>
                <span class="red-step-chip"><strong>02</strong> 填金额与用途</span>
                <span class="red-step-chip"><strong>03</strong> 附凭证待师审</span>
              </div>
              <p class="red-guide-note">
                <template v-if="myClaimStats.pendingCount > 0">
                  当前有 <strong class="tabular-nums">{{ myClaimStats.pendingCount }}</strong> 笔申请正在指导教师审核队列中，审结后同步入账。
                </template>
                <template v-else>
                  支持学术交流、团日与文体活动垫付报销，大额支出（¥500 及以上）建议附电子发票或支付订单号。
                </template>
              </p>
            </div>
          </div>

          <div class="red-cta-wrap">
            <button type="button" class="ed-btn ed-btn--accent hero-cta" @click="openCreateModal">
              <Plus :size="17" :stroke-width="2.4" aria-hidden="true" />
              <span>新建班费申请</span>
            </button>
          </div>
        </article>
      </section>

      <section class="flow-bento-strip clip-reveal" style="--i: 2" aria-label="班费申请办理流程">
        <div class="flow-step">
          <span class="flow-num flow-num--blue">01</span>
          <div class="flow-icon flow-icon--blue" aria-hidden="true"><FileEdit :size="20" :stroke-width="2" /></div>
          <span class="flow-label">在线填写申请单</span>
        </div>
        <div class="flow-connector" aria-hidden="true"><ArrowRight :size="18" :stroke-width="2" /></div>
        <div class="flow-step">
          <span class="flow-num flow-num--gold">02</span>
          <div class="flow-icon flow-icon--gold" aria-hidden="true"><ShieldCheck :size="20" :stroke-width="2" /></div>
          <span class="flow-label">指导教师审核</span>
        </div>
        <div class="flow-connector" aria-hidden="true"><ArrowRight :size="18" :stroke-width="2" /></div>
        <div class="flow-step">
          <span class="flow-num flow-num--red">03</span>
          <div class="flow-icon flow-icon--red" aria-hidden="true"><Wallet :size="20" :stroke-width="2" /></div>
          <span class="flow-label">核准发放至本人</span>
        </div>
      </section>

      <section class="my-records-section clip-reveal" style="--i: 3" aria-label="我的班费申请记录">
        <div class="records-header">
          <div class="records-heading-group">
            <h2 class="records-title">我的班费申请记录</h2>
            <span v-if="safeMyClaims.length > 0" class="ed-tag is-tech tabular-nums">共 {{ animClaimTotalCount }} 笔</span>
          </div>
          <div v-if="safeMyClaims.length > 0" class="records-tools">
            <div class="view-switch" role="tablist" aria-label="个人申请状态筛选">
              <button
                v-for="opt in CLAIM_FILTERS"
                :key="opt.key"
                type="button"
                role="tab"
                class="view-switch-btn"
                :class="{ 'is-active': claimStatusFilter === opt.key }"
                :aria-selected="claimStatusFilter === opt.key"
                @click="claimStatusFilter = opt.key"
              >
                {{ opt.label }}
              </button>
            </div>
            <button type="button" class="ed-btn ed-btn--accent ed-btn--sm" @click="openCreateModal">
              <Plus :size="15" :stroke-width="2.4" aria-hidden="true" />
              <span>新建申请</span>
            </button>
          </div>
        </div>

        <SkeletonLoader
          v-if="loading && safeMyClaims.length === 0"
          variant="card-grid"
          :count="2"
          label="正在加载我的班费申请记录"
        />

        <div v-else-if="safeMyClaims.length === 0" class="empty-apply-bento" role="status">
          <div class="empty-icon-badge" aria-hidden="true"><Receipt :size="24" :stroke-width="1.9" /></div>
          <div class="empty-apply-copy">
            <h3 class="empty-apply-title">还没有班费申请记录</h3>
            <p class="empty-apply-desc">垫付活动物资后，可在此提交报销申请。</p>
          </div>
          <button type="button" class="ed-btn ed-btn--accent" @click="openCreateModal">
            <Plus :size="16" :stroke-width="2.4" aria-hidden="true" />
            <span>发起班费申请</span>
          </button>
        </div>

        <div v-else-if="filteredMyClaims.length === 0" class="empty-filter-note" role="status">
          <span>当前分类下暂无记录</span>
          <button
            v-if="claimStatusFilter !== 'ALL'"
            type="button"
            class="empty-filter-reset"
            @click="claimStatusFilter = 'ALL'"
          >
            查看全部申请
          </button>
        </div>

        <div v-else class="claims-bento-grid">
          <article
            v-for="(claim, idx) in filteredMyClaims"
            :key="claim.claim_id"
            class="claim-bento-card"
            :class="`is-${getClaimStatusMeta(claim).tone}`"
            :style="{ '--card-delay': `${getCappedStaggerMs(idx, 42, 260)}ms` }"
            role="button"
            tabindex="0"
            :aria-label="`查看班费申请 ${claim.claim_title}，金额 ${formatMoney(claim.claim_amount)}，状态 ${getClaimStatusMeta(claim).label}`"
            @click="openClaimDetail(claim)"
            @keydown.enter.prevent="openClaimDetail(claim)"
            @keydown.space.prevent="openClaimDetail(claim)"
          >
            <div class="card-status-row">
              <div class="card-status-left">
                <span
                  class="ed-tag"
                  :class="
                    getClaimStatusMeta(claim).tone === 'jade'
                      ? 'is-jade'
                      : getClaimStatusMeta(claim).tone === 'crimson'
                        ? 'is-accent'
                        : 'is-brass'
                  "
                >
                  <CheckCircle2 v-if="getClaimStatusMeta(claim).key === 'APPROVED'" :size="13" :stroke-width="2.2" aria-hidden="true" />
                  <XCircle v-else-if="getClaimStatusMeta(claim).key === 'REJECTED'" :size="13" :stroke-width="2.2" aria-hidden="true" />
                  <Clock v-else :size="13" :stroke-width="2.2" aria-hidden="true" />
                  <span>{{ getClaimStatusMeta(claim).label }}</span>
                </span>
                <span class="card-claim-code mono-meta tabular-nums" :title="formatClaimCode(claim)">{{ formatClaimCode(claim) }}</span>
              </div>
              <span class="ed-tag is-tech card-direction-tag" :title="resolveClaimDirection(claim)">{{ resolveClaimDirectionShort(claim) }}</span>
            </div>

            <div class="card-main-row">
              <h3 class="card-claim-title" :title="claim.claim_title">{{ claim.claim_title }}</h3>
              <div class="display-num card-claim-amount">{{ formatMoney(claim.claim_amount) }}</div>
            </div>

            <dl class="card-voucher-meta">
              <div class="voucher-meta-item">
                <dt>商户</dt>
                <dd :title="formatMerchantDisplay(claim.vendor_name)">{{ formatMerchantDisplay(claim.vendor_name) }}</dd>
              </div>
              <div class="voucher-meta-item">
                <dt>发票 / 凭证号</dt>
                <dd class="mono-meta tabular-nums" :title="formatReceiptDisplay(claim.invoice_no)">
                  {{ formatReceiptDisplay(claim.invoice_no) }}
                </dd>
              </div>
            </dl>

            <div class="mini-progress" aria-label="申请审批进度">
              <div class="mp-node is-done">
                <span class="mp-dot" aria-hidden="true" />
                <span>已提交</span>
              </div>
              <span class="mp-line is-done" aria-hidden="true" />
              <div class="mp-node" :class="`is-${getClaimStatusMeta(claim).step2State}`">
                <span class="mp-dot" aria-hidden="true" />
                <span>{{ getClaimStatusMeta(claim).step2Label }}</span>
              </div>
              <span
                class="mp-line"
                :class="{
                  'is-done': getClaimStatusMeta(claim).key === 'APPROVED',
                  'is-rejected': getClaimStatusMeta(claim).key === 'REJECTED',
                }"
                aria-hidden="true"
              />
              <div class="mp-node" :class="`is-${getClaimStatusMeta(claim).step3State}`">
                <span class="mp-dot" aria-hidden="true" />
                <span>{{ getClaimStatusMeta(claim).step3Label }}</span>
              </div>
            </div>

            <p
              class="card-remark-line"
              :class="`is-${getClaimStatusMeta(claim).tone}`"
              :title="formatTeacherRemark(claim)"
            >
              {{ formatTeacherRemark(claim) }}
            </p>

            <div class="card-foot-bar">
              <span class="mono-meta text-muted tabular-nums">{{ formatDate(claim.created_at || claim.expense_date) }}</span>
              <div class="card-foot-actions">
                <template v-if="isOwnPendingClaim(claim)">
                  <Transition name="withdraw-inline" mode="out-in">
                    <div
                      v-if="confirmWithdrawId === claim.claim_id"
                      key="confirm"
                      class="inline-withdraw-confirm"
                      role="group"
                      aria-label="确认撤回申请"
                      @click.stop
                    >
                      <span class="confirm-prompt">确认撤回？</span>
                      <button
                        type="button"
                        class="ed-btn ed-btn--accent ed-btn--xs"
                        :disabled="withdrawingClaimId === claim.claim_id"
                        :aria-busy="withdrawingClaimId === claim.claim_id"
                        @click.stop="confirmWithdrawClaim(claim)"
                      >
                        <Loader2 v-if="withdrawingClaimId === claim.claim_id" :size="12" class="is-spinning" aria-hidden="true" />
                        <span>{{ withdrawingClaimId === claim.claim_id ? '撤回中…' : '确认' }}</span>
                      </button>
                      <button
                        type="button"
                        class="ed-btn ed-btn--outline ed-btn--xs"
                        :disabled="withdrawingClaimId === claim.claim_id"
                        @click.stop="cancelWithdrawClaim"
                      >
                        取消
                      </button>
                    </div>
                    <button
                      v-else
                      key="trigger"
                      type="button"
                      class="card-inline-action is-warn"
                      :disabled="withdrawingClaimId !== null"
                      @click.stop="requestWithdrawClaim(claim)"
                    >
                      <Undo2 :size="13" aria-hidden="true" />
                      <span>撤回申请</span>
                    </button>
                  </Transition>
                </template>
                <button
                  v-else-if="isOwnRejectedClaim(claim)"
                  type="button"
                  class="card-inline-action is-resubmit"
                  @click.stop="openResubmitModal(claim)"
                >
                  <RotateCcw :size="13" aria-hidden="true" />
                  <span>修改并重提</span>
                </button>
                <span class="card-detail-hint">
                  <span>凭证详情</span>
                  <ArrowRight :size="14" aria-hidden="true" />
                </span>
              </div>
            </div>
          </article>
        </div>
      </section>
    </template>

    <BaseModal
      v-model="showCreateModal"
      :title="resubmitSourceClaim ? '修改并重提班费申请' : '新建班费申请'"
      :subtitle="
        resubmitSourceClaim
          ? '已预填原驳回单据要素，请按指导教师审核意见核对修改后重新提交。'
          : '按步骤填写活动事项、申请金额与凭证说明，提交后由指导教师审定发放。'
      "
      max-width="560px"
      :close-on-overlay="!submittingClaim"
    >
      <form
        id="stu-fee-apply-form"
        class="apply-modal-form"
        novalidate
        @submit.prevent="handleSubmitApplication"
        @keydown.enter="handleFormEnter"
      >
        <div v-if="resubmitSourceClaim" class="resubmit-reject-banner" role="status">
          <AlertTriangle :size="15" class="resubmit-banner-icon" aria-hidden="true" />
          <div class="resubmit-banner-copy">
            <div class="resubmit-banner-head">
              <strong>原驳回理由（{{ formatClaimCode(resubmitSourceClaim) }}）</strong>
              <span v-if="resubmitSourceClaim.auditor_name" class="mono-meta">{{ resubmitSourceClaim.auditor_name }}</span>
            </div>
            <p class="resubmit-banner-text">{{ formatTeacherRemark(resubmitSourceClaim) }}</p>
          </div>
        </div>
        <div class="apply-step-bar" aria-label="填写进度">
          <div class="apply-step-row">
            <div class="apply-step-chips">
              <div class="apply-step-chip" :class="{ 'is-done': step1Done }">
                <span class="step-idx mono-meta">01</span>
                <span>活动与事项</span>
              </div>
              <span class="step-arrow" :class="{ 'is-done': step1Done }" aria-hidden="true">→</span>
              <div class="apply-step-chip" :class="{ 'is-done': step2Done }">
                <span class="step-idx mono-meta">02</span>
                <span>金额与凭证说明</span>
              </div>
            </div>
            <span class="apply-step-pct mono-meta tabular-nums" :class="{ 'is-complete': step1Done && step2Done }">
              {{ applyProgressPct }}%
            </span>
          </div>
          <div class="apply-step-track" aria-hidden="true">
            <div
              class="apply-step-fill"
              :class="{ 'is-complete': step1Done && step2Done }"
              :style="{ transform: `scaleX(${applyProgressRatio})` }"
            />
          </div>
        </div>

        <fieldset class="apply-section" :class="{ 'is-done': step1Done }" :disabled="submittingClaim">
          <legend class="apply-section-legend">01 · 活动与事项</legend>
          <div class="field">
            <label for="stu-apply-direction" class="field-label">所属活动方向 *</label>
            <select
              id="stu-apply-direction"
              v-model="applyForm.budget_id"
              name="budget_id"
              class="ed-select"
              :aria-invalid="Boolean(directionError)"
              required
              @blur="touched.budget_id = true"
            >
              <option value="" disabled>请选择活动方向</option>
              <option v-for="opt in directionOptions" :key="opt.budget_id" :value="String(opt.budget_id)">
                {{ opt.label }}
              </option>
            </select>
            <p v-if="directionError" class="stu-field-err" role="alert">{{ directionError }}</p>
          </div>

          <div class="field">
            <label for="stu-apply-title" class="field-label">申请事项名称 *</label>
            <input
              id="stu-apply-title"
              v-model="applyForm.claim_title"
              name="claim_title"
              type="text"
              autocomplete="off"
              class="ed-input"
              placeholder="例如：购买羽毛球交流赛比赛用球与饮用水"
              :aria-invalid="Boolean(titleError)"
              required
              @blur="touched.claim_title = true"
            />
            <p v-if="titleError" class="stu-field-err" role="alert">{{ titleError }}</p>
          </div>
        </fieldset>

        <fieldset class="apply-section" :class="{ 'is-done': step2Done }" :disabled="submittingClaim">
          <legend class="apply-section-legend">02 · 金额与凭证说明</legend>
          <div class="field">
            <div class="field-label">
              <label for="stu-apply-amount">申请金额（元）*</label>
              <span v-if="amountState.valid" class="amount-live-preview mono-meta tabular-nums">
                {{ formatMoney(amountState.value) }}
              </span>
            </div>
            <input
              id="stu-apply-amount"
              v-model="applyForm.claim_amount"
              name="claim_amount"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              class="ed-input stu-amount-input tabular-nums"
              placeholder="120.00"
              :aria-invalid="Boolean(amountState.error)"
              required
              @keydown="handleAmountKeydown"
              @input="handleAmountInput"
              @paste="handleAmountPaste"
              @blur="handleAmountBlur"
            />
            <div class="quick-amt-row">
              <button
                v-for="preset in QUICK_AMOUNTS"
                :key="preset"
                type="button"
                class="quick-amt-chip mono-meta tabular-nums"
                :class="{ 'is-active': Number(applyForm.claim_amount) === preset, 'is-tapped': tappedPreset === preset }"
                :disabled="submittingClaim"
                @click="handlePickQuickAmount(preset)"
              >
                ¥{{ preset }}
              </button>
            </div>
            <p v-if="amountState.error" class="stu-field-err" role="alert">{{ amountState.error }}</p>
            <p v-else class="stu-field-hint" :class="{ 'is-ok': amountState.valid }">{{ amountState.hint }}</p>
          </div>

          <div class="field">
            <label for="stu-apply-reason" class="field-label">用途说明与明细 *</label>
            <textarea
              id="stu-apply-reason"
              v-model="applyForm.claim_reason"
              name="claim_reason"
              class="ed-textarea"
              placeholder="简要说明活动用途与采购物品明细，例如：比赛用球 2 筒、饮用水 1 箱…"
              :aria-invalid="Boolean(reasonError)"
              required
              @blur="touched.claim_reason = true"
            />
            <p v-if="reasonError" class="stu-field-err" role="alert">{{ reasonError }}</p>
          </div>

          <div class="apply-voucher-grid">
            <div class="field">
              <label for="stu-apply-vendor" class="field-label">开票商户 / 收款方（选填）</label>
              <input
                id="stu-apply-vendor"
                v-model="applyForm.vendor_name"
                name="vendor_name"
                type="text"
                autocomplete="off"
                class="ed-input"
                placeholder="例如：校内文印中心 / 沧海餐厅"
              />
            </div>

            <div class="field">
              <label for="stu-apply-receipt" class="field-label">票据或发票号（选填）</label>
              <input
                id="stu-apply-receipt"
                v-model="applyForm.receipt_no"
                name="receipt_no"
                type="text"
                autocomplete="off"
                spellcheck="false"
                class="ed-input tabular-nums"
                placeholder="例如电子发票号或支付订单号"
              />
            </div>
          </div>
        </fieldset>
      </form>

      <template #footer>
        <button
          type="button"
          class="ed-btn ed-btn--outline"
          :disabled="submittingClaim"
          @click="handleCloseCreateModal"
        >
          取消
        </button>
        <button
          type="submit"
          form="stu-fee-apply-form"
          class="ed-btn ed-btn--accent"
          :disabled="submittingClaim || (formSubmitted && hasFormError)"
          :aria-busy="submittingClaim"
        >
          <Loader2 v-if="submittingClaim" :size="15" class="is-spinning" aria-hidden="true" />
          <span>{{ submittingClaim ? '正在提交申请…' : resubmitSourceClaim ? '确认重提班费申请' : '确认提交班费申请' }}</span>
        </button>
      </template>
    </BaseModal>

    <BaseModal v-model="showDetailModal" title="班费申请与凭证详情" max-width="580px">
      <div v-if="detailClaim" class="detail-modal-body">
        <div class="detail-hero-banner" :class="`is-${getClaimStatusMeta(detailClaim).tone}`">
          <div class="detail-hero-top">
            <div class="detail-hero-badges">
              <span
                class="ed-tag"
                :class="
                  getClaimStatusMeta(detailClaim).tone === 'jade'
                    ? 'is-jade'
                    : getClaimStatusMeta(detailClaim).tone === 'crimson'
                      ? 'is-accent'
                      : 'is-brass'
                "
              >
                {{ getClaimStatusMeta(detailClaim).label }}
              </span>
              <button
                type="button"
                class="code-copy-pill mono-meta tabular-nums"
                @click="handleCopyCode(formatClaimCode(detailClaim))"
              >
                <span>{{ formatClaimCode(detailClaim) }}</span>
                <Check v-if="copiedCode === formatClaimCode(detailClaim)" :size="12" aria-hidden="true" />
                <Copy v-else :size="12" aria-hidden="true" />
              </button>
            </div>
            <span class="detail-direction">{{ resolveClaimDirection(detailClaim) }}</span>
          </div>
          <h3 class="detail-title">{{ detailClaim.claim_title }}</h3>
          <div class="display-num detail-amount">{{ formatMoney(detailClaim.claim_amount) }}</div>
        </div>

        <div class="mini-progress" aria-label="审批流程进度">
          <div class="mp-node is-done"><span class="mp-dot" aria-hidden="true" /><span>学生提交</span></div>
          <span class="mp-line is-done" aria-hidden="true" />
          <div class="mp-node" :class="`is-${getClaimStatusMeta(detailClaim).step2State}`">
            <span class="mp-dot" aria-hidden="true" />
            <span>{{ getClaimStatusMeta(detailClaim).step2Label }}</span>
          </div>
          <span
            class="mp-line"
            :class="{
              'is-done': getClaimStatusMeta(detailClaim).key === 'APPROVED',
              'is-rejected': getClaimStatusMeta(detailClaim).key === 'REJECTED',
            }"
            aria-hidden="true"
          />
          <div class="mp-node" :class="`is-${getClaimStatusMeta(detailClaim).step3State}`">
            <span class="mp-dot" aria-hidden="true" />
            <span>{{ getClaimStatusMeta(detailClaim).step3Label }}</span>
          </div>
        </div>

        <dl class="detail-info-list">
          <div class="detail-row">
            <dt>开票商户</dt>
            <dd :title="formatMerchantDisplay(detailClaim.vendor_name)">{{ formatMerchantDisplay(detailClaim.vendor_name) }}</dd>
          </div>
          <div class="detail-row">
            <dt>发票 / 凭证号</dt>
            <dd class="mono-meta tabular-nums" :title="formatReceiptDisplay(detailClaim.invoice_no)">
              {{ formatReceiptDisplay(detailClaim.invoice_no) }}
            </dd>
          </div>
          <div class="detail-row">
            <dt>费用发生日期</dt>
            <dd class="mono-meta tabular-nums">{{ formatDate(detailClaim.expense_date || detailClaim.created_at) }}</dd>
          </div>
          <div class="detail-row">
            <dt>提交时间</dt>
            <dd class="mono-meta tabular-nums">{{ formatDateTime(detailClaim.created_at || detailClaim.expense_date) }}</dd>
          </div>
          <div class="detail-row detail-row--block">
            <dt>用途说明</dt>
            <dd class="detail-reason-box" :title="detailClaim.claim_reason || '按班级活动需求采购相关物资'">
              {{ detailClaim.claim_reason || '按班级活动需求采购相关物资' }}
            </dd>
          </div>
        </dl>

        <div class="teacher-review-box" :class="`is-${getClaimStatusMeta(detailClaim).tone}`">
          <div class="tr-head">
            <strong>指导教师审核意见</strong>
            <span v-if="detailClaim.auditor_name" class="text-tech tr-auditor">{{ detailClaim.auditor_name }}</span>
          </div>
          <p class="tr-text">{{ formatTeacherRemark(detailClaim) }}</p>
          <div v-if="detailClaim.audited_at" class="mono-meta text-muted tabular-nums">
            审核于 {{ formatDateTime(detailClaim.audited_at) }}
          </div>
        </div>
      </div>

      <template #footer>
        <div class="detail-footer-bar">
          <div v-if="detailClaim && isOwnPendingClaim(detailClaim)" class="detail-footer-left">
            <Transition name="withdraw-inline" mode="out-in">
              <div
                v-if="confirmWithdrawId === detailClaim.claim_id"
                key="modal-confirm"
                class="inline-withdraw-confirm"
                role="group"
                aria-label="确认撤回待审申请"
              >
                <span class="confirm-prompt">确定撤回该待审申请？</span>
                <button
                  type="button"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="withdrawingClaimId === detailClaim.claim_id"
                  :aria-busy="withdrawingClaimId === detailClaim.claim_id"
                  @click="confirmWithdrawClaim(detailClaim)"
                >
                  <Loader2 v-if="withdrawingClaimId === detailClaim.claim_id" :size="13" class="is-spinning" aria-hidden="true" />
                  <span>{{ withdrawingClaimId === detailClaim.claim_id ? '撤回中…' : '确认撤回' }}</span>
                </button>
                <button
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="withdrawingClaimId === detailClaim.claim_id"
                  @click="cancelWithdrawClaim"
                >
                  取消
                </button>
              </div>
              <button
                v-else
                key="modal-trigger"
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                :disabled="withdrawingClaimId !== null"
                @click="requestWithdrawClaim(detailClaim)"
              >
                <Undo2 :size="14" aria-hidden="true" />
                <span>撤回申请</span>
              </button>
            </Transition>
          </div>
          <div v-else-if="detailClaim && isOwnRejectedClaim(detailClaim)" class="detail-footer-left">
            <button
              type="button"
              class="ed-btn ed-btn--accent ed-btn--sm"
              @click="openResubmitModal(detailClaim)"
            >
              <RotateCcw :size="14" aria-hidden="true" />
              <span>修改并重提</span>
            </button>
          </div>
          <button type="button" class="ed-btn ed-btn--ink detail-footer-close" @click="showDetailModal = false">关闭</button>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.stu-fee-workspace { display: flex; flex-direction: column; gap: 24px; min-width: 0; max-width: 100%; }
.stu-head { align-items: center; }
.stu-head-main, .stu-head-right, .records-heading-group, .records-tools { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.stu-page-title { margin: 0; }
.stu-user-chip { padding: 5px 11px; font-size: 13px; color: var(--ink-secondary); background-color: var(--bg-subtle); border: 1px solid var(--border-default); }
.stu-user-chip strong { color: var(--ink-primary); }
.bento-hero-grid { display: grid; grid-template-columns: 1.12fr 0.88fr; gap: 20px; align-items: stretch; }
.hero-block { padding: 24px 26px; display: flex; flex-direction: column; justify-content: space-between; gap: 16px; min-width: 0; box-shadow: var(--shadow-inset-top), var(--shadow-sm); }
.hero-block--blue { background-color: var(--surface-card); border: 1px solid var(--border-default); border-top: 2px solid var(--tech-blue); }
.hero-block--red { flex-direction: column; justify-content: flex-start; gap: 14px; background-color: var(--accent-soft); border: 1px solid var(--accent-border); border-top: 2px solid var(--accent); }
.red-guide-strip { display: flex; flex-direction: column; gap: 8px; padding: 11px 12px; background-color: var(--surface-card); border: 1px solid var(--accent-border); }
.red-guide-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.red-guide-title { font-size: 12px; font-weight: 700; color: var(--ink-primary); }
.red-guide-steps { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.red-step-chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; font-size: 12px; font-weight: 600; color: var(--ink-secondary); background-color: var(--bg-subtle); border: 1px solid var(--border-default); white-space: nowrap; }
.red-step-chip strong { font-family: var(--font-mono); font-size: 11px; color: var(--accent); }
.red-guide-note { margin: 0; font-size: 12px; line-height: 1.5; color: var(--ink-secondary); }
.red-guide-note strong { color: var(--accent); font-weight: 700; }
.red-cta-wrap { margin-top: auto; padding-top: 10px; }
.hero-block-top, .records-header, .card-status-row, .card-foot-bar, .detail-hero-top, .tr-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.hero-tag { font-size: 13px; }
.personal-stat-strip { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; background-color: var(--border-default); border: 1px solid var(--border-default); }
.personal-stat-strip--three { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.pstat-cell { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding: 9px 11px; background-color: var(--bg-canvas); }
.pstat-label { font-size: 11.5px; font-weight: 600; color: var(--ink-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pstat-val { font-size: 15px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pstat-val.is-jade { color: var(--jade); }
.pstat-val.is-brass { color: var(--brass); }
.pstat-val.is-muted { color: var(--ink-muted); }
.pstat-sub { font-size: 11.5px; color: var(--ink-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.batch-switch-pills { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; max-width: 100%; min-width: 0; }
.batch-pill { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; font-size: 12px; font-weight: 600; line-height: 1.35; color: var(--ink-secondary); background-color: var(--bg-subtle); border: 1px solid var(--border-default); cursor: pointer; white-space: nowrap; flex-shrink: 0; transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.batch-pill:hover { border-color: var(--tech-blue); color: var(--tech-blue); }
.batch-pill.is-active { background-color: var(--tech-blue-soft); color: var(--tech-blue); border-color: var(--tech-blue); font-weight: 700; }
.batch-dot { width: 6px; height: 6px; display: inline-block; flex-shrink: 0; }
.batch-dot.is-paid { background-color: var(--jade); }
.batch-dot.is-unpaid { background-color: var(--brass); }
.blue-batch-title { margin: 0; font-family: var(--font-sans); font-size: 18px; font-weight: 700; line-height: 1.35; overflow-wrap: anywhere; word-break: break-word; }
.blue-amount-row { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.blue-amount { font-size: 40px; color: var(--ink-primary); }
.paid-seal-box { display: flex; flex-direction: column; gap: 11px; padding: 14px 16px; background-color: var(--jade-soft); border: 1px solid var(--jade-border); }
.paid-seal-headline { display: inline-flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 700; color: var(--jade); }
.paid-receipt-grid { margin: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px 12px; padding-top: 10px; border-top: 1px solid var(--jade-border); }
.paid-receipt-item, .voucher-meta-item { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.paid-receipt-item dt, .voucher-meta-item dt { font-size: 11.5px; color: var(--ink-muted); }
.paid-receipt-item dd { margin: 0; font-size: 13px; font-weight: 700; color: var(--ink-primary); overflow-wrap: anywhere; word-break: break-word; }
.unpaid-action-zone, .red-body, .my-records-section, .detail-modal-body { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.unpaid-status-line { display: flex; align-items: center; gap: 10px; }
.channel-prompt { font-size: 13.5px; font-weight: 600; color: var(--ink-secondary); }
.pay-channel-group { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.pay-channel-btn { height: 38px; padding: 0 10px; font-size: 14px; font-weight: 600; white-space: nowrap; flex-shrink: 0; color: var(--ink-secondary); background-color: var(--surface-card); border: 1px solid var(--border-default); cursor: pointer; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.pay-channel-btn:hover:not(:disabled) { background-color: var(--surface-hover); border-color: var(--border-strong); color: var(--ink-primary); }
.pay-channel-btn.is-selected { background-color: var(--tech-blue-soft); color: var(--tech-blue); border-color: var(--tech-blue); font-weight: 700; }
.pay-channel-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.hero-cta { width: 100%; min-height: 44px; font-size: 15px; }
.blue-empty-box { padding: 18px 0; display: flex; flex-direction: column; gap: 6px; }
.blue-empty-title { margin: 0; font-size: 15.5px; font-weight: 600; color: var(--ink-secondary); }
.blue-empty-desc { margin: 0; font-size: 13px; line-height: 1.5; color: var(--ink-muted); }
.red-hero-title { margin: 0; font-family: var(--font-sans); font-size: 22px; font-weight: 800; line-height: 1.3; }
.red-hero-desc { margin: 0; font-size: 14px; line-height: 1.65; color: var(--ink-secondary); }
.flow-bento-strip { display: grid; grid-template-columns: 1fr auto 1fr auto 1fr; align-items: center; gap: 14px; padding: 14px 22px; background-color: var(--bg-subtle); border: 1px solid var(--border-default); }
.flow-step { display: flex; align-items: center; justify-content: center; gap: 10px; min-width: 0; }
.flow-num { font-family: var(--font-mono); font-size: 12.5px; font-weight: 700; padding: 3px 7px; color: var(--ink-on-brand); flex-shrink: 0; }
.flow-num--blue { background-color: var(--tech-blue); }
.flow-num--gold { background-color: var(--brass); }
.flow-num--red { background-color: var(--accent); }
.flow-icon { width: 34px; height: 34px; display: inline-flex; align-items: center; justify-content: center; background-color: var(--surface-card); flex-shrink: 0; }
.flow-icon--blue { color: var(--tech-blue); border: 1px solid var(--tech-blue-border); }
.flow-icon--gold { color: var(--brass); border: 1px solid var(--brass-border); }
.flow-icon--red { color: var(--accent); border: 1px solid var(--accent-border); }
.flow-label { font-size: 14.5px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; }
.flow-connector { color: var(--ink-muted); display: inline-flex; }
.records-title { margin: 0; font-family: var(--font-sans); font-size: 20px; font-weight: 800; }
.empty-apply-bento { padding: 36px 24px; display: flex; flex-direction: column; align-items: center; gap: 14px; text-align: center; background-color: var(--accent-soft); border: 1px solid var(--accent-border); border-top: 2px solid var(--accent); }
.empty-icon-badge { width: 50px; height: 50px; display: inline-flex; align-items: center; justify-content: center; color: var(--accent); background-color: var(--surface-card); border: 1px solid var(--accent-border); }
.empty-apply-copy { display: flex; flex-direction: column; gap: 5px; max-width: 100%; }
.empty-apply-title { margin: 0; font-size: 17.5px; font-weight: 700; color: var(--ink-primary); }
.empty-apply-desc { margin: 0; font-size: 13.5px; line-height: 1.5; color: var(--ink-secondary); }
.empty-filter-note { padding: 26px 16px; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 10px 14px; text-align: center; font-size: 13.5px; color: var(--ink-muted); border: 1px dashed var(--border-default); background-color: var(--surface-card); }
.empty-filter-reset { padding: 4px 10px; font-size: 12.5px; font-weight: 600; color: var(--tech-blue); background-color: var(--bg-canvas); border: 1px solid var(--tech-blue-border); cursor: pointer; white-space: nowrap; transition: background-color 140ms var(--ease-editorial), border-color 140ms var(--ease-editorial); }
.empty-filter-reset:hover { background-color: var(--tech-blue-soft); border-color: var(--tech-blue); }
@keyframes claimCardReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}
@keyframes detailSealLand {
  from {
    opacity: 0;
    transform: translate3d(2px, -4px, 0) scale(1.1);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) scale(1);
  }
}
.claims-bento-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.claim-bento-card { position: relative; overflow: hidden; display: flex; flex-direction: column; justify-content: space-between; gap: 12px; min-width: 0; max-width: 100%; padding: 18px 20px 14px; background: linear-gradient(180deg, #FEFDFB 0%, #FAF8F3 72%, #F5F2EB 100%); border: 1px solid var(--brass-border); border-top: 2px solid var(--brass); --card-accent: var(--brass); box-shadow: var(--shadow-inset-top), var(--shadow-card-rest); cursor: pointer; animation: claimCardReveal 320ms var(--ease-out-expo) var(--card-delay, 0ms) both; transition: transform 220ms var(--ease-out-expo), box-shadow 240ms var(--ease-out-expo), border-color 200ms var(--ease-editorial); }
.claim-bento-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, var(--card-accent) 0%, rgba(255, 255, 255, 0) 88%); opacity: 0; transform: scaleX(0.35); transform-origin: left center; pointer-events: none; transition: opacity 220ms var(--ease-editorial), transform 280ms var(--ease-out-expo); }
.claim-bento-card::after { content: ''; position: absolute; left: 0; right: 0; top: 52%; height: 14px; pointer-events: none; background: linear-gradient(180deg, transparent 0%, rgba(20, 28, 38, 0.022) 48%, rgba(255, 255, 255, 0.52) 54%, transparent 100%); }
.claim-bento-card.is-jade { border-color: var(--jade-border); border-top-color: var(--jade); --card-accent: var(--jade); }
.claim-bento-card.is-crimson { border-color: var(--accent-border); border-top-color: var(--accent); --card-accent: var(--accent); }
.claim-bento-card:hover { transform: translate3d(0, -2px, 0); border-color: var(--border-strong); box-shadow: var(--shadow-inset-top), var(--shadow-card-lift); }
.claim-bento-card:hover::before, .claim-bento-card:focus-visible::before { opacity: 1; transform: scaleX(1); }
.claim-bento-card:active { transform: translate3d(0, -1px, 0); }
.claim-bento-card.is-gold:hover { border-top-color: var(--brass); }
.claim-bento-card.is-jade:hover { border-top-color: var(--jade); }
.claim-bento-card.is-crimson:hover { border-top-color: var(--accent); }
.card-status-left, .detail-hero-badges { display: inline-flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }
.card-claim-code { font-size: 12px; color: var(--ink-muted); background-color: var(--bg-subtle); padding: 2px 7px; border: 1px solid var(--border-subtle); white-space: nowrap; }
.card-direction-tag { display: inline-flex; align-items: center; max-width: 100%; min-width: 0; font-size: 12px; line-height: 1.35; white-space: normal; overflow-wrap: anywhere; }
.card-main-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; min-width: 0; }
.card-claim-title { margin: 0; min-width: 0; font-size: 17.5px; font-weight: 700; line-height: 1.38; overflow-wrap: anywhere; word-break: break-word; }
.card-claim-amount { font-size: 24px; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.claim-bento-card.is-jade .card-claim-amount, .detail-hero-banner.is-jade .detail-amount { color: var(--jade); }
.claim-bento-card.is-crimson .card-claim-amount, .detail-hero-banner.is-crimson .detail-amount { color: var(--accent); }
.card-voucher-meta { position: relative; z-index: 1; margin: 0; display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr); gap: 6px 12px; padding: 9px 11px; background-color: var(--surface-card); border: 1px solid rgba(24, 47, 83, 0.12); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86); }
.voucher-meta-item dd { margin: 0; font-size: 12.5px; font-weight: 600; color: var(--ink-primary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mini-progress { position: relative; z-index: 1; display: flex; align-items: center; gap: 8px; min-width: 0; padding: 9px 12px; background-color: var(--bg-subtle); border: 1px solid var(--border-subtle); }
.mp-node { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 600; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.mp-dot { width: 7px; height: 7px; background-color: var(--border-strong); flex-shrink: 0; }
.mp-node.is-done { color: var(--jade); }
.mp-node.is-done .mp-dot, .mp-line.is-done { background-color: var(--jade); }
.mp-node.is-active { color: var(--brass); font-weight: 700; }
.mp-node.is-active .mp-dot { background-color: var(--brass); outline: 2px solid var(--brass-border); outline-offset: 1px; }
.mp-node.is-rejected { color: var(--accent); font-weight: 700; }
.mp-node.is-rejected .mp-dot, .mp-line.is-rejected { background-color: var(--accent); }
.mp-line { flex: 1 1 auto; height: 2px; background-color: var(--border-default); min-width: 12px; }
.card-remark-line { margin: 0; padding: 7px 10px; font-size: 12.5px; line-height: 1.45; color: var(--ink-secondary); background-color: var(--brass-soft); border: 1px solid var(--brass-border); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.card-remark-line.is-jade { background-color: var(--jade-soft); border-color: var(--jade-border); }
.card-remark-line.is-crimson { background-color: var(--accent-soft); border-color: var(--accent-border); }
.card-foot-bar { position: relative; z-index: 1; padding-top: 10px; border-top: 1px dashed rgba(24, 47, 83, 0.22); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88); }
.card-foot-actions { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }
.card-inline-action { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; font-size: 12px; font-weight: 600; background-color: var(--bg-subtle); border: 1px solid var(--border-default); color: var(--ink-secondary); cursor: pointer; white-space: nowrap; transition: background-color 150ms var(--ease-editorial), border-color 150ms var(--ease-editorial), color 150ms var(--ease-editorial); }
.card-inline-action.is-warn:hover:not(:disabled) { color: var(--accent); border-color: var(--accent-border); background-color: var(--accent-soft); }
.card-inline-action.is-resubmit { color: var(--accent); border-color: var(--accent-border); background-color: var(--accent-soft); }
.card-inline-action.is-resubmit:hover:not(:disabled) { border-color: var(--accent); background-color: var(--surface-card); }
.card-inline-action:disabled { opacity: 0.55; cursor: not-allowed; }
.inline-withdraw-confirm { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 3px 8px; background: linear-gradient(180deg, #FDF8FA 0%, var(--accent-soft) 100%); border: 1px solid var(--accent-border); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }
.confirm-prompt { font-size: 12px; font-weight: 600; color: var(--accent); white-space: nowrap; }
.withdraw-inline-enter-active { transition: opacity 180ms var(--ease-out-expo), transform 200ms var(--ease-out-expo); }
.withdraw-inline-leave-active { transition: opacity 120ms var(--ease-in-fast), transform 120ms var(--ease-in-fast); }
.withdraw-inline-enter-from { opacity: 0; transform: translate3d(6px, 0, 0); }
.withdraw-inline-leave-to { opacity: 0; transform: translate3d(-4px, 0, 0); }
.ed-btn--xs { min-height: 24px; padding: 0 8px; font-size: 12px; }
.resubmit-reject-banner { display: flex; align-items: flex-start; gap: 9px; padding: 10px 12px; background-color: var(--accent-soft); border: 1px solid var(--accent-border); border-top: 2px solid var(--accent); }
.resubmit-banner-icon { color: var(--accent); flex-shrink: 0; margin-top: 2px; }
.resubmit-banner-copy { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 1 auto; }
.resubmit-banner-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 12.5px; color: var(--accent); }
.resubmit-banner-text { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--ink-primary); overflow-wrap: anywhere; word-break: break-word; }
.apply-voucher-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.detail-footer-bar { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.detail-footer-left { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.detail-footer-close { margin-left: auto; }
.card-detail-hint { display: inline-flex; align-items: center; gap: 4px; font-size: 13px; font-weight: 700; color: var(--tech-blue); white-space: nowrap; flex-shrink: 0; }
.card-detail-hint svg { transition: transform 180ms var(--ease-editorial); }
.claim-bento-card:hover .card-detail-hint svg { transform: translateX(3px); }
.apply-modal-form { display: flex; flex-direction: column; gap: 16px; }
.apply-step-bar { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; background-color: var(--bg-subtle); border: 1px solid var(--border-default); }
.apply-step-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.apply-step-chips { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; min-width: 0; }
.apply-step-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--ink-secondary); transition: color 200ms var(--ease-editorial); }
.apply-step-chip.is-done { color: var(--jade); }
.step-idx { padding: 1px 5px; font-size: 11.5px; background-color: var(--surface-card); border: 1px solid var(--border-default); transition: background-color 200ms var(--ease-editorial), border-color 200ms var(--ease-editorial), color 200ms var(--ease-editorial); }
.apply-step-chip.is-done .step-idx { background-color: var(--jade); color: var(--ink-on-brand); border-color: var(--jade); }
.step-arrow { color: var(--ink-muted); font-size: 12px; transition: color 200ms var(--ease-editorial), transform 200ms var(--ease-editorial); }
.step-arrow.is-done { color: var(--jade); transform: translateX(2px); }
.apply-step-pct { font-size: 11.5px; font-weight: 700; color: var(--tech-blue); white-space: nowrap; }
.apply-step-pct.is-complete { color: var(--jade); }
.apply-step-track { width: 100%; height: 3px; background-color: var(--border-subtle); overflow: hidden; }
.apply-step-fill { width: 100%; height: 100%; background: linear-gradient(90deg, var(--tech-blue) 0%, var(--accent) 100%); transform-origin: left center; transition: transform 340ms var(--ease-editorial), background-color 240ms var(--ease-editorial); }
.apply-step-fill.is-complete { background: var(--jade); }
.apply-section { margin: 0; padding: 14px; border: 1px solid var(--border-default); background-color: var(--bg-canvas); display: flex; flex-direction: column; gap: 12px; transition: border-color 220ms var(--ease-editorial); }
.apply-section.is-done { border-color: var(--jade-border); }
.apply-section-legend { padding: 0 6px; font-family: var(--font-mono); font-size: 11.5px; font-weight: 700; color: var(--tech-blue); transition: color 220ms var(--ease-editorial); }
.apply-section.is-done .apply-section-legend { color: var(--jade); }
.amount-live-preview { color: var(--accent); font-weight: 700; }
.stu-amount-input { font-size: 17px; font-weight: 700; color: var(--accent); }
.quick-amt-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
@keyframes quickChipTap {
  0% { transform: scale(0.95); }
  100% { transform: scale(1); }
}
.quick-amt-chip { padding: 4px 10px; font-size: 12px; font-weight: 600; color: var(--ink-secondary); background-color: var(--surface-card); border: 1px solid var(--border-default); cursor: pointer; transition: transform 160ms var(--ease-out-expo), background-color 140ms var(--ease-editorial), border-color 140ms var(--ease-editorial), color 140ms var(--ease-editorial), box-shadow 160ms var(--ease-editorial); }
.quick-amt-chip:hover:not(:disabled) { transform: translateY(-1px); background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent); box-shadow: var(--shadow-xs); }
.quick-amt-chip:active:not(:disabled) { transform: translateY(0) scale(0.95); box-shadow: var(--shadow-inset-press); }
.quick-amt-chip:disabled { opacity: 0.55; cursor: not-allowed; }
.quick-amt-chip.is-active { background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.65), 0 1px 4px rgba(122, 12, 53, 0.14); }
.quick-amt-chip.is-tapped { animation: quickChipTap 180ms var(--ease-out-expo); }
.batch-pill:focus-visible, .pay-channel-btn:focus-visible, .empty-filter-reset:focus-visible, .code-copy-pill:focus-visible { outline: 2px solid var(--tech-blue); outline-offset: 2px; }
.quick-amt-chip:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.claim-bento-card:focus-visible { outline: 2px solid var(--tech-blue); outline-offset: 2px; border-color: var(--tech-blue); }
.stu-field-err { margin: 0; padding: 5px 9px; border: 1px solid var(--accent-border); background-color: var(--accent-soft); color: var(--accent); font-size: 12px; font-weight: 500; }
.stu-field-hint { margin: 0; font-size: 12px; color: var(--ink-muted); }
.stu-field-hint.is-ok { color: var(--jade); }
.detail-hero-banner { padding: 16px 18px; border: 1px solid var(--brass-border); border-top: 2px solid var(--brass); background: linear-gradient(180deg, #FCF9F2 0%, var(--brass-soft) 100%); box-shadow: var(--shadow-inset-top), var(--shadow-xs); display: flex; flex-direction: column; gap: 8px; }
.detail-hero-banner .ed-tag { animation: detailSealLand 240ms var(--ease-out-expo) 60ms both; }
.detail-hero-banner.is-jade { border-color: var(--jade-border); border-top-color: var(--jade); background: linear-gradient(180deg, #F5FAF8 0%, var(--jade-soft) 100%); }
.detail-hero-banner.is-crimson { border-color: var(--accent-border); border-top-color: var(--accent); background: linear-gradient(180deg, #FCF6F8 0%, var(--accent-soft) 100%); }
.code-copy-pill { display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px; font-size: 12px; color: var(--ink-secondary); background-color: var(--surface-card); border: 1px solid var(--border-default); cursor: pointer; }
.code-copy-pill:hover { border-color: var(--tech-blue); color: var(--tech-blue); }
.detail-direction { font-size: 13px; font-weight: 700; color: var(--tech-blue); overflow-wrap: anywhere; word-break: break-word; }
.detail-title { margin: 0; font-size: 18px; font-weight: 800; line-height: 1.35; overflow-wrap: anywhere; word-break: break-word; }
.detail-amount { font-size: 28px; }
.detail-info-list { margin: 0; display: flex; flex-direction: column; gap: 10px; }
.detail-row { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; padding-bottom: 9px; border-bottom: 1px solid var(--border-subtle); font-size: 14px; }
.detail-row dt { font-weight: 700; color: var(--ink-secondary); flex-shrink: 0; }
.detail-row dd { margin: 0; min-width: 0; color: var(--ink-primary); font-weight: 600; text-align: right; overflow-wrap: anywhere; word-break: break-word; }
.detail-row--block { flex-direction: column; gap: 7px; }
.detail-row--block dd { width: 100%; text-align: left; }
.detail-reason-box { padding: 10px 12px; font-size: 14px; font-weight: 400; line-height: 1.6; background-color: var(--bg-subtle); border: 1px solid var(--border-default); overflow-wrap: anywhere; word-break: break-word; }
.teacher-review-box { padding: 14px 16px; border: 1px solid var(--brass-border); background-color: var(--brass-soft); display: flex; flex-direction: column; gap: 6px; }
.teacher-review-box.is-jade { border-color: var(--jade-border); background-color: var(--jade-soft); }
.teacher-review-box.is-crimson { border-color: var(--accent-border); background-color: var(--accent-soft); }
.tr-head { font-size: 14.5px; }
.tr-auditor { font-size: 13px; font-weight: 700; }
.tr-text { margin: 0; font-size: 14px; line-height: 1.55; overflow-wrap: anywhere; word-break: break-word; }
@media (max-width: 980px) {
  .bento-hero-grid, .claims-bento-grid, .flow-bento-strip { grid-template-columns: minmax(0, 1fr); }
  .flow-bento-strip { gap: 10px; }
  .flow-step { justify-content: flex-start; }
  .flow-connector { display: none; }
}
@media (max-width: 560px) {
  .stu-page-title { font-size: 24px; }
  .hero-block { padding: 18px 16px; }
  .batch-switch-pills { flex-wrap: wrap; overflow-x: visible; padding-bottom: 0; }
  .blue-amount { font-size: 34px; }
  .paid-receipt-grid, .card-voucher-meta, .pay-channel-group, .personal-stat-strip, .personal-stat-strip--three, .apply-voucher-grid { grid-template-columns: minmax(0, 1fr); }
  .card-main-row { flex-direction: column; gap: 6px; }
}
@media (prefers-reduced-motion: reduce) {
  .batch-pill, .pay-channel-btn, .empty-filter-reset, .claim-bento-card, .claim-bento-card::before, .card-detail-hint svg, .card-inline-action, .apply-step-chip, .step-idx, .step-arrow, .apply-step-fill, .apply-section, .apply-section-legend, .quick-amt-chip, .withdraw-inline-enter-active, .withdraw-inline-leave-active { transition: none; }
  .claim-bento-card, .detail-hero-banner .ed-tag, .quick-amt-chip.is-tapped { animation: none; opacity: 1; }
  .claim-bento-card:hover, .claim-bento-card:active, .claim-bento-card:hover .card-detail-hint svg, .quick-amt-chip:hover, .quick-amt-chip:active, .step-arrow.is-done, .withdraw-inline-enter-from, .withdraw-inline-leave-to { transform: none; }
}
</style>
