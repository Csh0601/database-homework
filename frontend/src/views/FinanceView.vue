<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { Plus, Printer, ArrowRight, ShieldCheck } from 'lucide-vue-next'
import { api, authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useCountUp, useValuePulse, useEscapeKey, useRoleRefresh } from '../composables/useMotion'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import {
  formatMoney,
  formatMoneyCompact,
  formatDateTime,
  formatPercent,
  toIsoDate,
  extractErrorMessage,
} from '../utils/format'
import { resolveLedgerSourceLabel, formatFinanceAccountName } from '../utils/financeExport'
import { SZU_BRAND } from '../utils/brandMeta'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import SzuJointBrand from '../components/ui/SzuJointBrand.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import BudgetMatrixPanel from '../components/finance/BudgetMatrixPanel.vue'
import ClaimAuditPanel from '../components/finance/ClaimAuditPanel.vue'
import FeeRosterPanel from '../components/finance/FeeRosterPanel.vue'
import LedgerStreamPanel from '../components/finance/LedgerStreamPanel.vue'
import FinanceActionModals from '../components/finance/FinanceActionModals.vue'
import FinanceVoucherDrawer from '../components/finance/FinanceVoucherDrawer.vue'
import LedgerAuditVerifyModal from '../components/finance/LedgerAuditVerifyModal.vue'
import TreasuryEquilibriumBar from '../components/finance/TreasuryEquilibriumBar.vue'
import MonthlyCashflowChart from '../components/finance/MonthlyCashflowChart.vue'
import StudentFeeApplyWorkspace from '../components/finance/StudentFeeApplyWorkspace.vue'

const props = defineProps({ currentUser: { type: Object, default: null } })
const emit = defineEmits(['refresh-user'])
const { isStudent, isTeacher, isCommittee, isStudentOrCommittee, myStudentId, myDisplayName } =
  useCurrentUser(() => props.currentUser)

const TERM = '2026-2027学年第一学期'

const activeSubTab = ref('budgets')
const busyKey = ref('')
const loadingOverview = ref(true)
const loadingPayments = ref(false)
const switchingGrade = ref(false)
const hasLoadedOverview = ref(false)
const overview = ref(null)
const accountData = ref({})
const identityCheck = ref({})
const budgets = ref([])
const claims = ref([])
const batches = ref([])
const transactions = ref([])
const selectedBatchId = ref(null)
const batchPayments = ref([])
const paymentFilter = ref('ALL')
const selectedPayChannel = ref('支付宝班级小荷包')
const claimFilter = ref('ALL')
const ledgerTypeFilter = ref('ALL')
const showBudgetModal = ref(false)
const submittingBudget = ref(false)
const showBatchModal = ref(false)
const submittingBatch = ref(false)
const showClaimModal = ref(false)
const submittingClaim = ref(false)
const studentClaimSuccessTick = ref(0)
const budgetForm = reactive({ budget_title: '', budget_category: '学术科创', term_name: TERM, planned_amount: '', budget_desc: '' })
const batchForm = reactive({ batch_title: '', term_name: TERM, amount_per_student: '100', due_date: toIsoDate(new Date(), 14) })
const claimForm = reactive({ budget_id: '', claim_title: '', claim_amount: '', invoice_no: '', vendor_name: '', expense_date: toIsoDate(), claim_reason: '' })
const rejectModal = reactive({ visible: false, targetType: 'CLAIM', record: null, reason: '', submitting: false })
const voucherDrawer = reactive({ visible: false, type: 'ledger', record: null })
const auditVerifyModal = reactive({ visible: false, loading: false, error: '', checkedAt: '', chainData: null })
const ledgerRefreshTick = ref(0)
const stageHostRef = ref(null)
const spotOverlayRef = ref(null)
useDraftingSpotlight(stageHostRef, spotOverlayRef, { damping: 0.15, activeOpacity: 1 })
let overviewSeq = 0
let paymentSeq = 0
let hasAppliedSmartDefaultTab = false

watch(isStudent, (stu) => {
  if (!stu) return
  showBudgetModal.value = false
  showBatchModal.value = false
  showClaimModal.value = false
  rejectModal.visible = false
  voucherDrawer.visible = false
  auditVerifyModal.visible = false
})

watch([isTeacher, isCommittee], ([teacherNow]) => {
  if (teacherNow) {
    showBudgetModal.value = false
    showBatchModal.value = false
    showClaimModal.value = false
  }
  hasAppliedSmartDefaultTab = false
  claimFilter.value = 'ALL'
  if (hasLoadedOverview.value) applySmartDefaultTab()
})

function normalizeBudget(b) {
  const planned = Number(b.planned_amount ?? 0)
  const used = Number(b.used_amount ?? 0)
  const remaining = b.remaining_budget != null ? Number(b.remaining_budget) : Number((planned - used).toFixed(2))
  const rate = b.execution_rate_pct != null ? Number(b.execution_rate_pct) : planned > 0 ? Number(((used * 100) / planned).toFixed(2)) : 0
  return {
    ...b,
    budget_id: Number(b.budget_id),
    budget_title: b.budget_title || '未命名预算',
    budget_category: b.budget_category || '综合事务',
    term_name: b.term_name || TERM,
    planned_amount: planned,
    used_amount: used,
    remaining_budget: remaining,
    execution_rate_pct: rate,
    approval_status: String(b.approval_status || 'PENDING').toUpperCase(),
    approval_comment: b.approval_comment || '',
    applicant_name: b.applicant_name || '班委',
    approver_teacher_name: b.approver_teacher_name || b.approver_name || '',
    budget_desc: b.budget_desc || '',
  }
}

function normalizeClaim(c, bMap) {
  const budgetId = Number(c.budget_id)
  const linked = bMap.get(budgetId)
  const claimAmt = Number(c.claim_amount ?? 0)
  const remBudget = c.remaining_budget != null ? Number(c.remaining_budget) : linked ? linked.remaining_budget : 0
  const auditStatus = String(c.audit_status || 'PENDING').toUpperCase()
  const overDiff =
    c.over_budget_diff != null
      ? Number(c.over_budget_diff)
      : auditStatus === 'PENDING' && claimAmt > remBudget
        ? Number((claimAmt - remBudget).toFixed(2))
        : 0
  return {
    ...c,
    claim_id: Number(c.claim_id),
    claim_no: c.claim_no || `CLM-${c.claim_id}`,
    claim_title: c.claim_title || '报销申请单',
    claim_amount: claimAmt,
    budget_id: budgetId,
    budget_title: c.budget_title || linked?.budget_title || `预算 #${budgetId}`,
    budget_category: c.budget_category || linked?.budget_category || '',
    remaining_budget: remBudget,
    budget_approval_status: String(c.budget_approval_status || linked?.approval_status || 'APPROVED').toUpperCase(),
    invoice_no: c.invoice_no || '—',
    vendor_name: c.vendor_name || '—',
    expense_date: String(c.expense_date || '').slice(0, 10),
    applicant_name: c.applicant_name || '本班学生',
    audit_status: auditStatus,
    audit_opinion: c.audit_opinion || '',
    auditor_name: c.auditor_name || '',
    over_budget_diff: overDiff,
    is_over_budget: c.is_over_budget !== undefined ? Boolean(c.is_over_budget) : auditStatus === 'PENDING' && overDiff > 0.001,
  }
}

const approvedBudgetsForClaim = computed(() => budgets.value.filter((b) => b.approval_status === 'APPROVED'))
const approvedBudgetTotal = computed(() => approvedBudgetsForClaim.value.reduce((s, b) => s + Number(b.planned_amount || 0), 0))
const pendingBudgetCount = computed(() => budgets.value.filter((b) => b.approval_status === 'PENDING').length)
const pendingClaimCount = computed(() => claims.value.filter((c) => c.audit_status === 'PENDING').length)
const activeBatch = computed(
  () => batches.value.find((b) => Number(b.batch_id) === Number(selectedBatchId.value)) || batches.value[0] || null,
)
const unpaidStudentCount = computed(() => Math.max(0, Number(activeBatch.value?.unpaid_count ?? 0)))
const collectionRatePct = computed(() => {
  const b = activeBatch.value
  if (!b) return 0
  if (b.collection_rate_pct != null) return Number(b.collection_rate_pct)
  return Number(b.total_target_count || 0) > 0 ? (Number(b.paid_count || 0) * 100) / Number(b.total_target_count) : 0
})

const studentBatches = computed(() => {
  const sid = Number(myStudentId.value)
  return batches.value.map((b) => {
    const perPerson = Number(b.amount_per_person ?? b.amount_per_student ?? 0)
    let myPay = b.my_payment || null
    if (!myPay && Number.isFinite(sid) && sid > 0 && Number(b.batch_id) === Number(selectedBatchId.value)) {
      myPay = batchPayments.value.find((p) => Number(p.student_id) === sid) || null
    }
    return {
      batch_id: b.batch_id,
      batch_title: b.batch_title,
      term_name: b.term_name,
      due_date: b.due_date,
      batch_status: b.batch_status,
      amount_per_person: perPerson,
      amount_per_student: perPerson,
      my_payment: myPay,
      my_pay_status: myPay?.pay_status ?? b.my_pay_status ?? 'UNPAID',
    }
  })
})

const studentMyClaims = computed(() => {
  const sid = Number(myStudentId.value)
  if (!Number.isFinite(sid) || sid <= 0) return []
  return claims.value.filter((c) => Number(c?.applicant_id) === sid)
})

const studentCategories = computed(() => {
  const source = approvedBudgetsForClaim.value.length > 0 ? approvedBudgetsForClaim.value : budgets.value
  return source.map((b) => ({
    budget_id: b.budget_id,
    budget_title: b.budget_title,
    budget_category: b.budget_category,
  }))
})

const ledgerSummary = computed(() => {
  const acc = accountData.value || {}
  const chk = identityCheck.value || {}
  const currentBalance = Number(acc.current_balance ?? chk.current_balance ?? 0)
  const totalIncome = Number(acc.total_income ?? chk.total_income ?? 0)
  const totalExpense = Number(acc.total_expense ?? chk.total_expense ?? 0)
  const openingAmount = Number(chk.opening_amount ?? 0)
  const feeIncome = Number(chk.fee_income ?? Math.max(0, totalIncome - openingAmount))
  const netChange = Number((feeIncome - totalExpense).toFixed(2))
  const isBalanced = chk.is_balanced !== undefined ? Boolean(chk.is_balanced) : Math.abs(totalIncome - totalExpense - currentBalance) < 0.01
  return { currentBalance, totalIncome, totalExpense, openingAmount, feeIncome, netChange, isBalanced }
})

function formatSignedMoney(val) {
  const num = Number(val ?? 0)
  if (!Number.isFinite(num) || Math.abs(num) < 0.005) return '¥0.00'
  return num > 0 ? `+${formatMoney(num)}` : formatMoney(num)
}

const animBalance = useCountUp(() => ledgerSummary.value.currentBalance, { duration: 480, decimals: 2 })
const animTotalIncome = useCountUp(() => ledgerSummary.value.totalIncome, { duration: 460, decimals: 2 })
const animTotalExpense = useCountUp(() => ledgerSummary.value.totalExpense, { duration: 460, decimals: 2 })
const animNetChange = useCountUp(() => ledgerSummary.value.netChange, { duration: 460, decimals: 2 })
const animOpeningAmount = useCountUp(() => ledgerSummary.value.openingAmount, { duration: 440, decimals: 2 })
const animFeeIncome = useCountUp(() => ledgerSummary.value.feeIncome, { duration: 440, decimals: 2 })
const animPendingClaimCount = useCountUp(() => pendingClaimCount.value, { duration: 360, decimals: 0 })
const animApprovedBudgetTotal = useCountUp(() => approvedBudgetTotal.value, { duration: 460, decimals: 2 })
const animCollectionRate = useCountUp(() => collectionRatePct.value, { duration: 440, decimals: 1 })
const balancePulsing = useValuePulse(() => `${ledgerSummary.value.currentBalance}|${ledgerRefreshTick.value}`, 280)
const pendingClaimPulsing = useValuePulse(() => `${pendingClaimCount.value}|${ledgerRefreshTick.value}`, 280)

const tabItems = computed(() => {
  if (isTeacher.value) {
    return [
      { key: 'budgets', label: '专项预算审批', count: pendingBudgetCount.value > 0 ? pendingBudgetCount.value : budgets.value.length },
      { key: 'claims', label: '报销单据终审', count: pendingClaimCount.value > 0 ? pendingClaimCount.value : claims.value.length },
      { key: 'batches', label: '班费收缴督导', count: batches.value.length },
      { key: 'ledger', label: '专户资金流水', count: transactions.value.length },
    ]
  }
  return [
    { key: 'budgets', label: '专项预算编制', count: budgets.value.length },
    { key: 'claims', label: '报销经办台账', count: pendingClaimCount.value > 0 ? pendingClaimCount.value : claims.value.length },
    { key: 'batches', label: '班费收缴确认', count: batches.value.length },
    { key: 'ledger', label: '专户流水对账', count: transactions.value.length },
  ]
})

function applySmartDefaultTab() {
  if (isStudent.value) return
  if (isTeacher.value && pendingClaimCount.value > 0 && pendingBudgetCount.value === 0) {
    activeSubTab.value = 'claims'
    claimFilter.value = 'PENDING'
  } else {
    activeSubTab.value = 'budgets'
    claimFilter.value = 'ALL'
  }
  hasAppliedSmartDefaultTab = true
}

function handleApiError(err, title) {
  const message = extractErrorMessage(err, '操作未完成，请稍后重试')
  if (message) pushToast({ type: 'danger', title, message })
}

async function runWrite({ key, flag, errTitle, run, onOk }) {
  if (key) busyKey.value = key
  if (flag) flag.value = true
  try {
    const res = await run()
    onOk?.(res)
    emit('refresh-user')
    await loadFinanceOverview()
  } catch (err) {
    handleApiError(err, errTitle)
  } finally {
    if (key) busyKey.value = ''
    if (flag) flag.value = false
  }
}

async function loadBatchPayments(batchId) {
  if (!batchId) return
  const seq = ++paymentSeq
  selectedBatchId.value = batchId
  loadingPayments.value = true
  try {
    const res = await api.get(`/finance/batches/${batchId}/payments`)
    if (seq === paymentSeq) batchPayments.value = Array.isArray(res?.payments) ? res.payments : []
  } catch {
    if (seq === paymentSeq) batchPayments.value = []
  } finally {
    if (seq === paymentSeq) loadingPayments.value = false
  }
}

async function loadFinanceOverview() {
  const seq = ++overviewSeq
  loadingOverview.value = true
  try {
    const res = await api.get('/finance/overview')
    if (seq !== overviewSeq) return
    overview.value = res || null
    accountData.value = res?.account || {}
    identityCheck.value = res?.identity_check || {}
    const rawBudgets = Array.isArray(res?.budgets) ? res.budgets : Array.isArray(res?.categories) ? res.categories : []
    const normBudgets = rawBudgets.map(normalizeBudget)
    const bMap = new Map(normBudgets.map((b) => [b.budget_id, b]))
    budgets.value = normBudgets
    const rawClaims = Array.isArray(res?.claims) ? res.claims : Array.isArray(res?.my_claims) ? res.my_claims : []
    claims.value = rawClaims.map((c) => normalizeClaim(c, bMap))
    batches.value = Array.isArray(res?.batches) ? res.batches : []
    transactions.value = Array.isArray(res?.transactions) ? res.transactions : []
    if (hasLoadedOverview.value) ledgerRefreshTick.value += 1
    else hasLoadedOverview.value = true
    if (!hasAppliedSmartDefaultTab) applySmartDefaultTab()
    if (batches.value.length > 0) {
      const keep = batches.value.some((b) => Number(b.batch_id) === Number(selectedBatchId.value))
      const targetBatchId = keep ? selectedBatchId.value : batches.value[0].batch_id
      selectedBatchId.value = targetBatchId
      const hasInlineMyPay = batches.value.every((b) => b.my_payment !== undefined)
      if (!isStudent.value || !hasInlineMyPay) {
        await loadBatchPayments(targetBatchId)
        if (seq !== overviewSeq) return
      } else {
        paymentSeq += 1
        batchPayments.value = []
        loadingPayments.value = false
      }
    } else {
      paymentSeq += 1
      batchPayments.value = []
      loadingPayments.value = false
    }
    if (!claimForm.budget_id && approvedBudgetsForClaim.value.length > 0) {
      claimForm.budget_id = String(approvedBudgetsForClaim.value[0].budget_id)
    }
  } catch (err) {
    if (seq === overviewSeq) handleApiError(err, '读取班费数据失败')
  } finally {
    if (seq === overviewSeq) {
      loadingOverview.value = false
      switchingGrade.value = false
    }
  }
}

const openCreateBudgetModal = () => {
  if (!isCommittee.value) return
  Object.assign(budgetForm, { budget_title: '', budget_category: '学术科创', term_name: TERM, planned_amount: '', budget_desc: '' })
  showBudgetModal.value = true
}

const openCreateBatchModal = () => {
  if (!isCommittee.value) return
  Object.assign(batchForm, { batch_title: '', term_name: TERM, amount_per_student: '100', due_date: toIsoDate(new Date(), 14) })
  showBatchModal.value = true
}

const openCreateClaimModal = () => {
  if (!isCommittee.value) return
  if (approvedBudgetsForClaim.value.length > 0 && !claimForm.budget_id) {
    claimForm.budget_id = String(approvedBudgetsForClaim.value[0].budget_id)
  }
  Object.assign(claimForm, { claim_title: '', claim_amount: '', invoice_no: '', vendor_name: '', expense_date: toIsoDate(), claim_reason: '' })
  showClaimModal.value = true
}

function handleCreateBudget() {
  const amt = Number(budgetForm.planned_amount)
  const title = budgetForm.budget_title.trim()
  if (!title || !Number.isFinite(amt) || amt <= 0) {
    return pushToast({ type: 'warning', title: '请完善预算信息', message: '请填写预算名称与大于 0 的核定额度' })
  }
  return runWrite({
    flag: submittingBudget,
    errTitle: '编制预算失败',
    run: () =>
      api.post('/finance/budgets', {
        term_name: budgetForm.term_name.trim() || TERM,
        budget_title: title,
        budget_category: budgetForm.budget_category,
        planned_amount: amt,
        budget_desc: budgetForm.budget_desc.trim() || '按学期班级活动与事务规划测算申报',
      }),
    onOk: () => {
      showBudgetModal.value = false
      pushToast({ type: 'success', title: '预算申报已提交', message: `《${title}》已提交指导教师审批` })
    },
  })
}

function handleCreateBatch() {
  const amt = Number(batchForm.amount_per_student)
  const title = batchForm.batch_title.trim()
  if (!title || !Number.isFinite(amt) || amt <= 0 || !batchForm.due_date) {
    return pushToast({ type: 'warning', title: '请完善收缴批次信息', message: '请填写批次标题、人均金额与截止日期' })
  }
  return runWrite({
    flag: submittingBatch,
    errTitle: '发起收缴失败',
    run: () =>
      api.post('/finance/batches', {
        batch_title: title,
        term_name: batchForm.term_name.trim() || TERM,
        amount_per_student: amt,
        due_date: batchForm.due_date,
      }),
    onOk: (res) => {
      showBatchModal.value = false
      if (res?.batch_id) selectedBatchId.value = res.batch_id
      activeSubTab.value = 'batches'
      pushToast({ type: 'success', title: '班费收缴已发起', message: res?.message || '已为全班在籍学生生成待缴账单' })
    },
  })
}

function handleCreateClaim() {
  const amt = Number(claimForm.claim_amount)
  if (!claimForm.budget_id || !claimForm.claim_title.trim() || !claimForm.invoice_no.trim() || !claimForm.vendor_name.trim() || !Number.isFinite(amt) || amt <= 0) {
    return pushToast({ type: 'warning', title: '请完整填写报销凭证', message: '所属预算、报销事项、金额、发票号与商户名称均为必填项' })
  }
  return runWrite({
    flag: submittingClaim,
    errTitle: '提交报销失败',
    run: () =>
      api.post('/finance/claims', {
        budget_id: Number(claimForm.budget_id),
        claim_title: claimForm.claim_title.trim(),
        claim_amount: amt,
        invoice_no: claimForm.invoice_no.trim(),
        vendor_name: claimForm.vendor_name.trim(),
        expense_date: claimForm.expense_date,
        claim_reason: claimForm.claim_reason.trim() || '按专项预算计划合规采购物资',
      }),
    onOk: () => {
      showClaimModal.value = false
      activeSubTab.value = 'claims'
      pushToast({ type: 'success', title: '报销单已提交', message: '已提交指导教师审核' })
    },
  })
}

function handleSubmitStudentApplication(payload = {}) {
  const budgetId = Number(payload.budget_id)
  const title = String(payload.claim_title || '').trim()
  const amt = Number(payload.claim_amount)
  const reason = String(payload.claim_reason || '').trim()
  const rawReceipt = String(payload.receipt_no || '').trim()
  if (!budgetId || title.length < 2 || !Number.isFinite(amt) || amt <= 0 || reason.length < 2) {
    return pushToast({ type: 'warning', title: '请完善申请信息', message: '请选择所属活动方向并完整填写事项名称、申请金额与用途说明' })
  }
  const invoiceNo = rawReceipt.length >= 2 ? rawReceipt.slice(0, 60) : rawReceipt.length === 1 ? `凭证-${rawReceipt}` : '线上支付电子凭证'
  const vendorName = `${myDisplayName.value || '本班学生'}（学生班费申请）`
  return runWrite({
    flag: submittingClaim,
    errTitle: '提交班费申请失败',
    run: () =>
      api.post('/finance/claims', {
        budget_id: budgetId,
        claim_title: title,
        claim_amount: amt,
        invoice_no: invoiceNo,
        vendor_name: vendorName,
        expense_date: toIsoDate(),
        claim_reason: reason,
      }),
    onOk: () => {
      studentClaimSuccessTick.value += 1
      pushToast({ type: 'success', title: '班费申请已提交', message: `《${title}》（${formatMoney(amt)}）已送达指导教师审核` })
    },
  })
}

const handleApproveBudget = (b) =>
  runWrite({
    key: `bgt_ok_${b.budget_id}`,
    errTitle: '审批预算失败',
    run: () => api.post(`/finance/budgets/${b.budget_id}/review`, { decision: 'APPROVED', comment: '预算测算合理，契合班级建设规划，准予立项执行。' }),
    onOk: () => pushToast({ type: 'success', title: '预算已批准', message: `《${b.budget_title}》已立项生效` }),
  })

const handleApproveClaim = (c) =>
  runWrite({
    key: `clm_ok_${c.claim_id}`,
    errTitle: '报销审批失败',
    run: () => api.post(`/finance/claims/${c.claim_id}/audit`, { decision: 'APPROVED', opinion: '电子发票与物资清单核对无误，准予核销入账。' }),
    onOk: () => pushToast({ type: 'success', title: '报销已核销入账', message: `${c.claim_title}（${formatMoney(c.claim_amount)}）已扣减余额并记入流水` }),
  })

const openRejectModal = (targetType, record) =>
  Object.assign(rejectModal, {
    targetType,
    record,
    visible: true,
    reason: targetType === 'BUDGET' ? '预算测算依据不足，请细化明细后重新申报。' : '超出专项预算剩余额度或票据要素不全，予以驳回。',
  })

async function handleConfirmReject(overrideReason) {
  if (!rejectModal.record) return
  rejectModal.submitting = true
  try {
    const text = (typeof overrideReason === 'string' ? overrideReason : rejectModal.reason).trim()
    const isBudget = rejectModal.targetType === 'BUDGET'
    await api.post(
      isBudget ? `/finance/budgets/${rejectModal.record.budget_id}/review` : `/finance/claims/${rejectModal.record.claim_id}/audit`,
      isBudget
        ? { decision: 'REJECTED', comment: text || '预算暂缓批准，请调整后重新申报。' }
        : { decision: 'REJECTED', opinion: text || '不符合专项预算规定，予以驳回。' },
    )
    rejectModal.visible = false
    pushToast({
      type: 'info',
      title: isBudget ? '已驳回预算申报' : '已驳回报销申请',
      message: isBudget ? `《${rejectModal.record.budget_title}》已标记为已驳回` : `${rejectModal.record.claim_title} 已标记为已驳回`,
    })
    emit('refresh-user')
    await loadFinanceOverview()
  } catch (err) {
    rejectModal.visible = false
    handleApiError(err, '驳回操作失败')
  } finally {
    rejectModal.submitting = false
  }
}

function handleStudentPay(payload, maybeName = '') {
  const isObj = payload && typeof payload === 'object'
  const batchId = isObj ? payload.batch_id ?? payload.batchId ?? activeBatch.value?.batch_id : activeBatch.value?.batch_id
  const batch = batches.value.find((b) => Number(b.batch_id) === Number(batchId)) || activeBatch.value
  const stuId = isObj ? payload.student_id ?? payload.studentId ?? myStudentId.value : payload || myStudentId.value
  if (!batch) return
  if (!stuId) return pushToast({ type: 'warning', title: '无法识别缴费学生', message: '请切换至学生或班委身份后操作' })
  const name = (isObj ? payload.real_name || payload.student_name || payload.studentName : maybeName) || myDisplayName.value
  const channel = (isObj ? payload.pay_channel || payload.payChannel || payload.channel : '') || selectedPayChannel.value || '支付宝班级小荷包'
  return runWrite({
    key: `pay_${batch.batch_id}_${stuId}`,
    errTitle: '缴费确认失败',
    run: () => api.post(`/finance/batches/${batch.batch_id}/pay`, { student_id: Number(stuId), pay_channel: channel }),
    onOk: () => pushToast({ type: 'success', title: '班费缴纳成功', message: `${name} 已完成缴纳 ${formatMoney(batch.amount_per_student ?? batch.amount_per_person)}` }),
  })
}

function handlePayMyFee({ batchId, channel } = {}) {
  return handleStudentPay({
    batchId: batchId ?? activeBatch.value?.batch_id,
    studentId: myStudentId.value,
    payChannel: channel || '微信支付',
    real_name: myDisplayName.value,
  })
}

const activeVoucherRecord = computed(() => {
  const rec = voucherDrawer.record
  if (!rec) return null
  if (voucherDrawer.type === 'claim') {
    return claims.value.find((c) => Number(c.claim_id) === Number(rec.claim_id)) || rec
  }
  return transactions.value.find((t) => Number(t.trans_id) === Number(rec.trans_id)) || rec
})

function openClaimVoucher(claim) {
  if (!claim) return
  voucherDrawer.type = 'claim'
  voucherDrawer.record = claim
  voucherDrawer.visible = true
}

function openLedgerVoucher(tx) {
  if (!tx) return
  voucherDrawer.type = 'ledger'
  voucherDrawer.record = tx
  voucherDrawer.visible = true
}

function handleJumpTab(tabKey, filterValue = null) {
  if (['budgets', 'claims', 'batches', 'ledger'].includes(tabKey)) {
    activeSubTab.value = tabKey
    if (tabKey === 'claims' && filterValue) claimFilter.value = filterValue
  }
}

const BUDGET_STATUS_LABEL = { APPROVED: '已立项', PENDING: '待审批', REJECTED: '已驳回' }
const printStamp = ref(new Date())

const printMeta = computed(() => {
  const acc = accountData.value || {}
  const rawAccName = String(acc.account_name || '').trim()
  const codeMatch = rawAccName.match(/[A-Za-z]{2,}[0-9]{4,}/)
  const classCode = codeMatch ? codeMatch[0].toUpperCase() : 'IEEE202401'
  const compactDate = toIsoDate(printStamp.value).replace(/-/g, '')
  const managerName = String(acc.manager_name || '').trim()
  const managerPosition = String(acc.manager_position || '生活委员').trim()
  return {
    classCode,
    termName: budgets.value[0]?.term_name || batches.value[0]?.term_name || TERM,
    accountName: formatFinanceAccountName(rawAccName),
    channel: acc.bank_or_channel || '支付宝班级小荷包双签专户',
    managerLabel: managerName ? `${managerName}（${managerPosition}）` : managerPosition,
    statementNo: `FIN-${classCode}-${compactDate}`,
    printedAt: formatDateTime(printStamp.value, ''),
  }
})

const printBudgetSummary = computed(() => {
  const rows = budgets.value.map((b, idx) => ({
    index: idx + 1,
    budget_id: b.budget_id,
    title: b.budget_title,
    category: b.budget_category,
    statusLabel: BUDGET_STATUS_LABEL[b.approval_status] || b.approval_status,
    isApproved: b.approval_status === 'APPROVED',
    planned: Number(b.planned_amount || 0),
    used: Number(b.used_amount || 0),
    remaining: Number(b.remaining_budget || 0),
    ratePct: Number(b.execution_rate_pct || 0),
  }))
  const approved = rows.filter((r) => r.isApproved)
  const approvedPlanned = approved.reduce((s, r) => s + r.planned, 0)
  const approvedUsed = approved.reduce((s, r) => s + r.used, 0)
  const approvedRemaining = Number((approvedPlanned - approvedUsed).toFixed(2))
  const approvedRatePct = approvedPlanned > 0 ? Number(((approvedUsed * 100) / approvedPlanned).toFixed(1)) : 0
  return { rows, approvedCount: approved.length, approvedPlanned, approvedUsed, approvedRemaining, approvedRatePct }
})

const printLedgerData = computed(() => {
  const sorted = [...transactions.value].sort((a, b) => {
    const idA = Number(a?.trans_id ?? 0)
    const idB = Number(b?.trans_id ?? 0)
    if (Number.isFinite(idA) && Number.isFinite(idB) && idA !== idB) return idA - idB
    return String(a?.trans_time || '').localeCompare(String(b?.trans_time || ''))
  })

  let totalIncome = 0
  let totalExpense = 0
  const rows = sorted.map((tx, idx) => {
    const isIncome = String(tx?.trans_type || '').toUpperCase() === 'INCOME'
    const amt = Math.abs(Number(tx?.amount || 0))
    const safeAmt = Number.isFinite(amt) ? amt : 0
    if (isIncome) totalIncome += safeAmt
    else totalExpense += safeAmt
    return {
      index: idx + 1,
      key: tx?.trans_id || tx?.trans_no || idx,
      timeText: formatDateTime(tx?.trans_time),
      transNo: tx?.trans_no || '—',
      sourceLabel: resolveLedgerSourceLabel(tx),
      incomeText: isIncome ? formatMoney(safeAmt) : '—',
      expenseText: !isIncome ? formatMoney(safeAmt) : '—',
      balanceText: formatMoney(tx?.balance_after ?? 0),
      counterparty: tx?.counterparty || tx?.operator_name || '系统记账',
      summary: tx?.summary || '资金变动',
    }
  })

  return { rows, count: rows.length, totalIncome: Number(totalIncome.toFixed(2)), totalExpense: Number(totalExpense.toFixed(2)) }
})

function handlePrintStatement() {
  if (isStudent.value) return
  printStamp.value = new Date()
  if (typeof window !== 'undefined' && typeof window.print === 'function') window.print()
}

async function handleVerifyLedgerAndChain() {
  if (isStudent.value) return
  auditVerifyModal.visible = true
  auditVerifyModal.loading = true
  auditVerifyModal.error = ''
  try {
    const [overviewRes, chainRes] = await Promise.allSettled([api.get('/finance/overview'), api.get('/kernel/cdc-audit')])
    if (overviewRes.status === 'fulfilled' && overviewRes.value) {
      accountData.value = overviewRes.value.account || accountData.value
      identityCheck.value = overviewRes.value.identity_check || identityCheck.value
    }
    if (chainRes.status === 'fulfilled' && chainRes.value) {
      auditVerifyModal.chainData = chainRes.value
    } else {
      auditVerifyModal.chainData = null
      auditVerifyModal.error = extractErrorMessage(chainRes.reason, '暂未能读取底层防篡改流水链条，请稍后重试')
    }
    auditVerifyModal.checkedAt = formatDateTime(new Date())
  } finally {
    auditVerifyModal.loading = false
  }
}

useEscapeKey(() => rejectModal.visible || showClaimModal.value || showBatchModal.value || showBudgetModal.value, () => {
  if (rejectModal.visible) rejectModal.visible = false
  else if (showClaimModal.value) showClaimModal.value = false
  else if (showBatchModal.value) showBatchModal.value = false
  else if (showBudgetModal.value) showBudgetModal.value = false
})

watch(
  () => authState.activeClassId,
  (nextCid, prevCid) => {
    if (nextCid === prevCid) return
    switchingGrade.value = true
    hasLoadedOverview.value = false
    overview.value = null
    accountData.value = {}
    identityCheck.value = {}
    budgets.value = []
    claims.value = []
    batches.value = []
    transactions.value = []
    batchPayments.value = []
    selectedBatchId.value = null
    showBudgetModal.value = false
    showBatchModal.value = false
    showClaimModal.value = false
    rejectModal.visible = false
    voucherDrawer.visible = false
    auditVerifyModal.visible = false
    loadFinanceOverview()
  },
)
useRoleRefresh(() => props.currentUser, loadFinanceOverview, { delay: 80 })
onMounted(loadFinanceOverview)
</script>

<template>
  <div class="finance-page" :class="{ 'finance-page--admin': !isStudent }">
    <StudentFeeApplyWorkspace
      v-if="isStudent"
      :batches="studentBatches"
      :my-claims="studentMyClaims"
      :categories="studentCategories"
      :my-student-id="myStudentId"
      :my-display-name="myDisplayName"
      :loading="loadingOverview"
      :busy-key="busyKey"
      :submitting-claim="submittingClaim"
      :submitted-tick="studentClaimSuccessTick"
      @pay-my-fee="handlePayMyFee"
      @submit-application="handleSubmitStudentApplication"
      @refresh="loadFinanceOverview"
    />

    <template v-else>
      <header class="fin-head clip-reveal" style="--i: 0">
        <div class="fin-head-left">
          <div class="fin-head-title-group">
            <span class="fin-brand-bar" :class="isTeacher ? 'is-teacher' : 'is-committee'" aria-hidden="true" />
            <h1 class="fin-title">{{ isTeacher ? '经费预算与报销审批' : '班费管理' }}</h1>
            <span class="ed-tag" :class="isTeacher ? 'is-accent' : 'is-tech'">
              {{ isTeacher ? '经费审批督导台' : '班费管理与收缴经办台' }}
            </span>
          </div>
          <p class="fin-subtitle">
            {{
              isTeacher
                ? '审定本班专项经费预算、终审核销报销票据并监督专户收支流水'
                : '编制学期专项预算、确认同学班费收缴、提交经办报销并核对专户账本'
            }}
          </p>
        </div>
        <div class="fin-actions">
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="auditVerifyModal.loading"
            @click="handleVerifyLedgerAndChain"
          >
            <ShieldCheck :size="15" aria-hidden="true" /><span>账实核验</span>
          </button>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="handlePrintStatement">
            <Printer :size="15" aria-hidden="true" /><span>打印对账单</span>
          </button>
          <button v-if="isCommittee" type="button" class="ed-btn ed-btn--tech ed-btn--sm" @click="openCreateBudgetModal">
            <Plus :size="15" :stroke-width="2.2" aria-hidden="true" /><span>编制预算</span>
          </button>
          <button v-if="isCommittee" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="openCreateBatchModal">
            <Plus :size="15" :stroke-width="2.2" aria-hidden="true" /><span>发起收缴</span>
          </button>
          <button v-if="isCommittee" type="button" class="ed-btn ed-btn--accent ed-btn--sm" @click="openCreateClaimModal">
            <Plus :size="15" :stroke-width="2.2" aria-hidden="true" /><span>提交报销</span>
          </button>
        </div>
      </header>

      <section
        v-if="!(loadingOverview && (!hasLoadedOverview || switchingGrade)) && (pendingBudgetCount > 0 || pendingClaimCount > 0 || (isCommittee && unpaidStudentCount > 0))"
        class="fin-pending-banner"
        :class="isTeacher ? 'is-teacher' : 'is-committee'"
        aria-label="待办事项直达"
      >
        <div class="fin-pending-copy">
          <span class="ed-tag" :class="isTeacher ? 'is-accent' : 'is-tech'">{{ isTeacher ? '审批待办' : '经办进度' }}</span>
          <span class="fin-pending-text">
            <template v-if="isTeacher">
              当前有 <strong>{{ pendingBudgetCount }}</strong> 项专项预算、<strong>{{ pendingClaimCount }}</strong> 笔报销单据等待指导教师审定
            </template>
            <template v-else>
              已申报 <strong>{{ pendingBudgetCount }}</strong> 项预算、<strong>{{ pendingClaimCount }}</strong> 笔报销待导师核准<template v-if="unpaidStudentCount > 0">，当前批次尚有 <strong>{{ unpaidStudentCount }}</strong> 人待缴</template>
            </template>
          </span>
        </div>
        <div class="fin-pending-actions">
          <button v-if="pendingBudgetCount > 0" type="button" class="fin-pending-jump" @click="handleJumpTab('budgets')">
            <span>{{ isTeacher ? `审批待审预算 (${pendingBudgetCount})` : `待审预算 (${pendingBudgetCount})` }}</span>
            <ArrowRight :size="14" aria-hidden="true" />
          </button>
          <button v-if="pendingClaimCount > 0" type="button" class="fin-pending-jump is-primary" @click="handleJumpTab('claims', 'PENDING')">
            <span>{{ isTeacher ? `终审待办报销 (${pendingClaimCount})` : `待审报销 (${pendingClaimCount})` }}</span>
            <ArrowRight :size="14" aria-hidden="true" />
          </button>
          <button v-if="isCommittee && unpaidStudentCount > 0" type="button" class="fin-pending-jump" @click="handleJumpTab('batches')">
            <span>收缴核验 ({{ unpaidStudentCount }}人)</span>
            <ArrowRight :size="14" aria-hidden="true" />
          </button>
        </div>
      </section>

      <div v-if="loadingOverview && (!hasLoadedOverview || switchingGrade)" aria-label="正在加载班费总账数据">
        <SkeletonLoader variant="kpi-row" :count="3" label="正在加载班费实时总账" />
      </div>

      <section v-else ref="stageHostRef" class="dark-stage stage-reticle stage-curtain ledger-band" aria-label="班费实时总账">
        <div ref="spotOverlayRef" class="stage-spotlight-layer" aria-hidden="true" />
        <div class="ledger-top">
          <div class="ledger-left">
            <div class="ledger-kicker-row">
              <span class="ledger-kicker">班级班费专户实时结余</span>
              <span class="balance-stamp" :class="ledgerSummary.isBalanced ? 'is-ok' : 'is-warn'">
                {{ ledgerSummary.isBalanced ? '✓ 收支账实对齐' : '存在待核对差额' }}
              </span>
            </div>
            <div
              class="display-num ledger-balance"
              :class="{ 'num-pulse': balancePulsing }"
              :title="formatMoney(ledgerSummary.currentBalance)"
            >
              {{ formatMoney(animBalance) }}
            </div>
            <div class="ledger-flow-strip" aria-label="专户收支汇总指标">
              <div class="flow-metric">
                <span class="flow-metric-label">累计入账</span>
                <strong class="flow-metric-val is-income mono-meta tabular-nums" :title="formatMoney(ledgerSummary.totalIncome)">
                  {{ formatMoney(animTotalIncome) }}
                </strong>
              </div>
              <div class="flow-metric">
                <span class="flow-metric-label">累计支出</span>
                <strong class="flow-metric-val is-expense mono-meta tabular-nums" :title="formatMoney(ledgerSummary.totalExpense)">
                  {{ formatMoney(animTotalExpense) }}
                </strong>
              </div>
              <div class="flow-metric">
                <span class="flow-metric-label">本期净变动</span>
                <strong
                  class="flow-metric-val mono-meta tabular-nums"
                  :class="ledgerSummary.netChange >= 0 ? 'is-income' : 'is-expense'"
                  :title="formatSignedMoney(ledgerSummary.netChange)"
                >
                  {{ formatSignedMoney(animNetChange) }}
                </strong>
              </div>
            </div>
            <div class="ledger-formula tabular-nums">
              <span class="formula-chip" :title="`期初结转 ${formatMoney(ledgerSummary.openingAmount)}`">
                期初 <strong>{{ formatMoneyCompact(animOpeningAmount) }}</strong>
              </span>
              <span class="formula-op">+</span>
              <span class="formula-chip" :title="`班费实收 ${formatMoney(ledgerSummary.feeIncome)}`">
                班费实收 <strong>{{ formatMoneyCompact(animFeeIncome) }}</strong>
              </span>
              <span class="formula-op">−</span>
              <span class="formula-chip formula-chip--exp" :title="`已核销支出 ${formatMoney(ledgerSummary.totalExpense)}`">
                已核销支出 <strong>{{ formatMoneyCompact(animTotalExpense) }}</strong>
              </span>
            </div>
          </div>

          <div class="ledger-bento-kpis">
            <button
              type="button"
              class="kpi-bento kpi-bento--claims"
              @click="handleJumpTab('claims', pendingClaimCount > 0 ? 'PENDING' : 'ALL')"
            >
              <div class="kpi-bento-head">
                <span class="kpi-bento-title">待审报销申请</span>
                <span class="kpi-bento-jump">
                  {{ isTeacher ? (pendingClaimCount > 0 ? '前往终审' : '查看台账') : (pendingClaimCount > 0 ? '查看进度' : '报销台账') }}
                  <ArrowRight :size="14" aria-hidden="true" />
                </span>
              </div>
              <div class="kpi-bento-main">
                <span class="display-num kpi-bento-num" :class="{ 'is-pending': pendingClaimCount > 0, 'num-pulse': pendingClaimPulsing }">
                  {{ animPendingClaimCount }} 笔
                </span>
                <span class="ed-tag" :class="pendingClaimCount > 0 ? 'is-accent' : 'is-jade'">
                  {{ pendingClaimCount > 0 ? (isTeacher ? '需导师核验终审' : '待导师核销审批') : '当前已清零' }}
                </span>
              </div>
            </button>

            <button type="button" class="kpi-bento kpi-bento--budgets" @click="handleJumpTab('budgets')">
              <div class="kpi-bento-head">
                <span class="kpi-bento-title">已批专项预算</span>
                <span class="kpi-bento-sub-jump">{{ isTeacher && pendingBudgetCount > 0 ? `${pendingBudgetCount} 项待批` : `${approvedBudgetsForClaim.length} 项生效` }}</span>
              </div>
              <span class="display-num kpi-bento-val" :title="formatMoney(approvedBudgetTotal)">
                {{ formatMoneyCompact(animApprovedBudgetTotal) }}
              </span>
            </button>

            <button type="button" class="kpi-bento kpi-bento--batches" @click="handleJumpTab('batches')">
              <div class="kpi-bento-head">
                <span class="kpi-bento-title">当前收缴率</span>
                <span class="kpi-bento-sub-jump">{{ batches.length }} 期收缴</span>
              </div>
              <span class="display-num kpi-bento-val" :title="formatPercent(collectionRatePct)">
                {{ formatPercent(animCollectionRate) }}
              </span>
            </button>
          </div>
        </div>

        <TreasuryEquilibriumBar
          class="ledger-equilibrium"
          :account="accountData"
          :identity-check="identityCheck"
          :budgets="budgets"
          :claims="claims"
          :batches="batches"
          @jump-tab="handleJumpTab"
        />
      </section>

      <MonthlyCashflowChart :cashflow="overview?.monthly_cashflow || []" :loading="loadingOverview" />

      <EditorialTabs v-model="activeSubTab" :items="tabItems" size="lg" class="fin-tabs clip-reveal" style="--i: 2" />

      <Transition name="fin-panel" mode="out-in">
        <BudgetMatrixPanel
          v-if="activeSubTab === 'budgets'"
          key="budgets"
          :budgets="budgets"
          :is-teacher="isTeacher"
          :busy-key="busyKey"
          :summary="ledgerSummary"
          :account="accountData"
          :identity-check="identityCheck"
          :claims="claims"
          @approve-budget="handleApproveBudget"
          @reject-budget="openRejectModal('BUDGET', $event)"
        />
        <ClaimAuditPanel
          v-else-if="activeSubTab === 'claims'"
          key="claims"
          :claims="claims"
          :is-teacher="isTeacher"
          :busy-key="busyKey"
          v-model:filter="claimFilter"
          @approve-claim="handleApproveClaim"
          @reject-claim="openRejectModal('CLAIM', $event)"
          @select-claim="openClaimVoucher"
        />
        <FeeRosterPanel
          v-else-if="activeSubTab === 'batches'"
          key="batches"
          :batches="batches"
          :selected-batch-id="selectedBatchId"
          :payments="batchPayments"
          :loading-payments="loadingPayments"
          v-model:filter="paymentFilter"
          v-model:pay-channel="selectedPayChannel"
          :my-student-id="myStudentId"
          :is-student-or-committee="isStudentOrCommittee"
          :busy-key="busyKey"
          @select-batch="loadBatchPayments"
          @pay-fee="handleStudentPay"
        />
        <LedgerStreamPanel
          v-else
          key="ledger"
          :transactions="transactions"
          v-model:type-filter="ledgerTypeFilter"
          :busy-key="busyKey"
          :identity-check="identityCheck"
          :account="accountData"
          @select-transaction="openLedgerVoucher"
        />
      </Transition>

      <FinanceActionModals
        :show-budget="showBudgetModal"
        :submitting-budget="submittingBudget"
        :budget-form="budgetForm"
        :show-batch="showBatchModal"
        :submitting-batch="submittingBatch"
        :batch-form="batchForm"
        :show-claim="showClaimModal"
        :submitting-claim="submittingClaim"
        :claim-form="claimForm"
        :approved-budgets="approvedBudgetsForClaim"
        :reject-modal="rejectModal"
        @close-budget="showBudgetModal = false"
        @submit-budget="handleCreateBudget"
        @close-batch="showBatchModal = false"
        @submit-batch="handleCreateBatch"
        @close-claim="showClaimModal = false"
        @submit-claim="handleCreateClaim"
        @close-reject="rejectModal.visible = false"
        @submit-reject="handleConfirmReject"
      />

      <FinanceVoucherDrawer
        v-model="voucherDrawer.visible"
        :type="voucherDrawer.type"
        :record="activeVoucherRecord"
        :account="accountData"
        :is-teacher="isTeacher"
        :busy-key="busyKey"
        @approve-claim="handleApproveClaim"
        @reject-claim="openRejectModal('CLAIM', $event)"
      />

      <LedgerAuditVerifyModal
        v-if="isTeacher || isCommittee"
        v-model="auditVerifyModal.visible"
        :loading="auditVerifyModal.loading"
        :error="auditVerifyModal.error"
        :checked-at="auditVerifyModal.checkedAt"
        :chain-data="auditVerifyModal.chainData"
        :ledger-summary="ledgerSummary"
        @reverify="handleVerifyLedgerAndChain"
      />

      <section class="print-statement" aria-hidden="true">
        <header class="ps-masthead">
          <div class="ps-brand-banner">
            <SzuJointBrand variant="print" size="md" :full-university-logo="true" />
            <div class="ps-brand-badge">{{ SZU_BRAND.classDisplay }} · 深圳大学人工智能学院学工办备案</div>
          </div>
          <div class="ps-masthead-top">
            <div class="ps-brand-col">
              <div class="ps-kicker">{{ SZU_BRAND.jointTitle }}</div>
              <h1 class="ps-title">班级班费学期收支与流水对账单</h1>
            </div>
            <div class="ps-doc-meta">
              <div><span class="ps-meta-label">对账单编号：</span><span class="ps-mono">{{ printMeta.statementNo }}</span></div>
              <div><span class="ps-meta-label">制表时间：</span><span class="ps-mono">{{ printMeta.printedAt }}</span></div>
            </div>
          </div>
          <div class="ps-meta-strip">
            <div class="ps-meta-item"><span class="ps-meta-label">所属学期</span><span>{{ printMeta.termName }}</span></div>
            <div class="ps-meta-item"><span class="ps-meta-label">共管专户</span><span>{{ printMeta.accountName }}</span></div>
            <div class="ps-meta-item"><span class="ps-meta-label">托管渠道</span><span>{{ printMeta.channel }}</span></div>
            <div class="ps-meta-item"><span class="ps-meta-label">账本主管</span><span>{{ printMeta.managerLabel }}</span></div>
          </div>
        </header>

        <section class="ps-section">
          <h2 class="ps-section-title">表一、班费收支汇总与对账结果</h2>
          <table class="ps-table ps-summary-table">
            <thead>
              <tr>
                <th>期初结转余额</th>
                <th>本学期班费实收</th>
                <th>累计入账总收入</th>
                <th>本学期核销总支出</th>
                <th>当前专户实时结余</th>
                <th>对账结果</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="ps-num">{{ formatMoney(ledgerSummary.openingAmount) }}</td>
                <td class="ps-num">{{ formatMoney(ledgerSummary.feeIncome) }}</td>
                <td class="ps-num">{{ formatMoney(ledgerSummary.totalIncome) }}</td>
                <td class="ps-num">{{ formatMoney(ledgerSummary.totalExpense) }}</td>
                <td class="ps-num ps-strong">{{ formatMoney(ledgerSummary.currentBalance) }}</td>
                <td class="ps-center">
                  <span class="ps-audit-stamp">{{ ledgerSummary.isBalanced ? '收支完全对齐' : '待核对差额' }}</span>
                </td>
              </tr>
            </tbody>
          </table>
          <div class="ps-equation-bar">
            <span>收支核对：期初 {{ formatMoney(ledgerSummary.openingAmount) }} + 班费收入 {{ formatMoney(ledgerSummary.feeIncome) }}（累计收入 {{ formatMoney(ledgerSummary.totalIncome) }}） - 核销支出 {{ formatMoney(ledgerSummary.totalExpense) }} = 实时结余 {{ formatMoney(ledgerSummary.currentBalance) }}</span>
            <span class="ps-mono">共 {{ printLedgerData.count }} 笔明细流水 · 收缴完成率 {{ formatPercent(collectionRatePct) }}</span>
          </div>
        </section>

        <section class="ps-section">
          <h2 class="ps-section-title">表二、专项预算立项与执行情况表</h2>
          <table class="ps-table">
            <thead>
              <tr>
                <th class="ps-col-idx">序号</th>
                <th>预算项目名称</th>
                <th class="ps-col-cat">科目类别</th>
                <th class="ps-col-status">审批状态</th>
                <th class="ps-num">核定额度</th>
                <th class="ps-num">已执行金额</th>
                <th class="ps-num">剩余额度</th>
                <th class="ps-num">执行率</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="printBudgetSummary.rows.length === 0">
                <td colspan="8" class="ps-empty">本学期暂未编制专项预算记录</td>
              </tr>
              <tr v-for="b in printBudgetSummary.rows" :key="b.budget_id">
                <td class="ps-col-idx ps-mono">{{ b.index }}</td>
                <td>{{ b.title }}</td>
                <td class="ps-col-cat">{{ b.category }}</td>
                <td class="ps-col-status">{{ b.statusLabel }}</td>
                <td class="ps-num">{{ formatMoney(b.planned) }}</td>
                <td class="ps-num">{{ formatMoney(b.used) }}</td>
                <td class="ps-num">{{ formatMoney(b.remaining) }}</td>
                <td class="ps-num">{{ formatPercent(b.ratePct) }}</td>
              </tr>
            </tbody>
            <tfoot v-if="printBudgetSummary.rows.length > 0">
              <tr class="ps-total-row">
                <td colspan="4">已批立项预算合计（共 {{ printBudgetSummary.approvedCount }} 项生效）</td>
                <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedPlanned) }}</td>
                <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedUsed) }}</td>
                <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedRemaining) }}</td>
                <td class="ps-num">{{ formatPercent(printBudgetSummary.approvedRatePct) }}</td>
              </tr>
            </tfoot>
          </table>
        </section>

        <section class="ps-section">
          <h2 class="ps-section-title">表三、班费资金流水明细（按记账顺序）</h2>
          <table class="ps-table ps-ledger-table">
            <thead>
              <tr>
                <th class="ps-col-idx">序号</th>
                <th class="ps-col-time">记账时间</th>
                <th class="ps-col-no">流水单号</th>
                <th class="ps-col-src">业务来源</th>
                <th class="ps-num">收入</th>
                <th class="ps-num">支出</th>
                <th class="ps-num">交易后结余</th>
                <th>交易对手方与摘要</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="printLedgerData.rows.length === 0">
                <td colspan="8" class="ps-empty">当前账本尚无资金流水记录</td>
              </tr>
              <tr v-for="tx in printLedgerData.rows" :key="tx.key">
                <td class="ps-col-idx ps-mono">{{ tx.index }}</td>
                <td class="ps-col-time ps-mono">{{ tx.timeText }}</td>
                <td class="ps-col-no ps-mono">{{ tx.transNo }}</td>
                <td class="ps-col-src">{{ tx.sourceLabel }}</td>
                <td class="ps-num">{{ tx.incomeText }}</td>
                <td class="ps-num">{{ tx.expenseText }}</td>
                <td class="ps-num ps-strong">{{ tx.balanceText }}</td>
                <td class="ps-col-desc">
                  <span class="ps-counterparty">{{ tx.counterparty }}</span>
                  <span class="ps-sep">·</span>
                  <span>{{ tx.summary }}</span>
                </td>
              </tr>
            </tbody>
            <tfoot v-if="printLedgerData.rows.length > 0">
              <tr class="ps-total-row">
                <td colspan="4">本期发生额合计（共 {{ printLedgerData.count }} 笔）</td>
                <td class="ps-num">{{ formatMoney(printLedgerData.totalIncome) }}</td>
                <td class="ps-num">{{ formatMoney(printLedgerData.totalExpense) }}</td>
                <td class="ps-num">{{ formatMoney(ledgerSummary.currentBalance) }}</td>
                <td>对账结果：{{ ledgerSummary.isBalanced ? '收支完全对齐' : '待复核' }}</td>
              </tr>
            </tfoot>
          </table>
        </section>

        <footer class="ps-sign-section">
          <div class="ps-sign-grid">
            <div class="ps-sign-box">
              <div class="ps-sign-role">生活委员</div>
              <div class="ps-sign-sub">制表 / 班费专户管理</div>
              <div class="ps-sign-line">签字：</div>
              <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
            </div>
            <div class="ps-sign-box">
              <div class="ps-sign-role">班长</div>
              <div class="ps-sign-sub">班委核对 / 班务公示复核</div>
              <div class="ps-sign-line">签字：</div>
              <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
            </div>
            <div class="ps-sign-box">
              <div class="ps-sign-role">指导教师</div>
              <div class="ps-sign-sub">财务终审 / 深圳大学人工智能学院学工办备案</div>
              <div class="ps-sign-line">签字：</div>
              <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
            </div>
          </div>
          <div class="ps-footnote">
            说明：本对账单由 {{ SZU_BRAND.jointTitle }}（{{ printMeta.classCode }} 荣誉特色班）班级事务与活动治理平台自动生成，流水记录受防篡改保护，供全班公示与深圳大学人工智能学院学工办备案存档使用。
          </div>
        </footer>
      </section>
    </template>
  </div>
</template>

<style scoped>
.finance-page { display: flex; flex-direction: column; gap: 22px; min-width: 0; max-width: 100%; }
.fin-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-bottom: 14px; border-bottom: 2px solid var(--tech-blue); }
.fin-head-left { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.fin-head-title-group, .fin-actions, .fin-pending-copy, .fin-pending-actions { display: inline-flex; align-items: center; gap: 8px 10px; flex-wrap: wrap; min-width: 0; }
.fin-head-title-group { gap: 12px; }
.fin-head-title-group .ed-tag, .fin-pending-copy .ed-tag, .kpi-bento .ed-tag { white-space: nowrap; flex-shrink: 0; }
.fin-actions .ed-btn { white-space: nowrap; flex-shrink: 0; }
.fin-brand-bar { width: 5px; height: 28px; background: linear-gradient(180deg, var(--accent) 0 52%, var(--tech-blue) 52% 100%); flex-shrink: 0; }
.fin-brand-bar.is-teacher { background: linear-gradient(180deg, var(--accent) 0 68%, var(--tech-blue) 68% 100%); }
.fin-title { margin: 0; font-size: 28px; line-height: 1.16; }
.fin-subtitle { margin: 0; padding-left: 17px; font-size: 13.5px; line-height: 1.5; color: var(--ink-secondary); }
.fin-pending-banner { display: flex; align-items: center; justify-content: space-between; gap: 12px 16px; flex-wrap: wrap; padding: 11px 16px; background-color: var(--surface-card); border: 1px solid var(--border-default); border-left: 3px solid var(--tech-blue); box-shadow: var(--shadow-xs); }
.fin-pending-banner.is-teacher { border-left-color: var(--accent); }
.fin-pending-text { font-size: 13.5px; color: var(--ink-secondary); min-width: 0; }
.fin-pending-text strong { font-family: var(--font-mono); color: var(--ink-primary); white-space: nowrap; }
.fin-pending-jump { display: inline-flex; align-items: center; gap: 5px; padding: 5px 11px; font-size: 12.5px; font-weight: 600; color: var(--tech-blue); background-color: var(--bg-subtle); border: 1px solid var(--border-default); cursor: pointer; white-space: nowrap; flex-shrink: 0; transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.fin-pending-jump:hover { background-color: var(--tech-blue-soft); border-color: var(--tech-blue); }
.fin-pending-jump.is-primary { color: var(--accent); background-color: var(--accent-soft); border-color: var(--accent-border); }
.fin-pending-jump.is-primary:hover { background-color: var(--accent-soft-hover); border-color: var(--accent); }
.ledger-band { position: relative; overflow: hidden; background-color: var(--stage-dark); border: 1px solid var(--hairline-strong); border-top: 3px solid var(--accent); box-shadow: var(--shadow-inset-dark), var(--shadow-md); padding: 24px 26px 20px; display: flex; flex-direction: column; gap: 18px; min-width: 0; max-width: 100%; }
.stage-spotlight-layer { position: absolute; inset: 0; pointer-events: none; contain: strict; opacity: var(--spot-opacity, 0); background: radial-gradient(540px circle at var(--mx, -999px) var(--my, -999px), var(--spotlight-on-dark), rgba(107, 179, 160, 0.06) 38%, var(--spotlight-on-dark-wine) 58%, transparent 74%); transition: opacity 240ms var(--ease-editorial); }
.ledger-top { position: relative; z-index: 1; display: grid; grid-template-columns: 1.15fr 0.85fr; align-items: stretch; gap: 22px; min-width: 0; }
.ledger-left { display: flex; flex-direction: column; justify-content: space-between; gap: 12px; min-width: 0; }
.ledger-kicker-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ledger-kicker { font-size: 15px; font-weight: 700; color: var(--brass-bright); letter-spacing: 0.02em; white-space: nowrap; }
.balance-stamp { padding: 3px 10px; font-size: 12px; font-weight: 700; border: 1px solid currentColor; white-space: nowrap; flex-shrink: 0; }
.balance-stamp.is-ok { color: var(--jade-bright); background-color: rgba(107, 179, 160, 0.14); border-color: rgba(107, 179, 160, 0.42); }
.balance-stamp.is-warn { color: var(--brass-bright); background-color: rgba(207, 175, 112, 0.14); border-color: rgba(207, 175, 112, 0.44); }
.ledger-balance { display: inline-block; align-self: flex-start; font-size: clamp(2.4rem, 4vw, 3.2rem); color: var(--stage-ink); --num-pulse-accent: var(--jade-bright); white-space: nowrap; }
.ledger-flow-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background-color: var(--stage-hairline); border: 1px solid var(--stage-hairline); min-width: 0; }
.flow-metric { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding: 8px 11px; background-color: rgba(10, 20, 36, 0.56); }
.flow-metric-label { font-size: 11px; font-weight: 600; color: var(--stage-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flow-metric-val { font-size: 14.5px; font-weight: 700; color: var(--stage-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flow-metric-val.is-income { color: var(--jade-bright); }
.flow-metric-val.is-expense { color: #DF96AA; }
.ledger-formula { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; color: var(--stage-muted); }
.formula-chip { padding: 4px 10px; background-color: rgba(255, 255, 255, 0.05); border: 1px solid rgba(196, 210, 230, 0.18); white-space: nowrap; flex-shrink: 0; }
.formula-chip strong { font-family: var(--font-mono); color: var(--stage-ink); margin-left: 4px; white-space: nowrap; }
.formula-chip--exp strong { color: #DF96AA; }
.formula-op { font-family: var(--font-mono); font-weight: 700; color: var(--brass-bright); white-space: nowrap; flex-shrink: 0; }
.ledger-bento-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px; min-width: 0; }
.kpi-bento { display: flex; flex-direction: column; justify-content: space-between; gap: 8px; padding: 14px 16px; text-align: left; cursor: pointer; min-width: 0; background-color: var(--surface-card); color: var(--ink-primary); border: 1px solid var(--border-default); border-top: 2px solid var(--tech-blue); box-shadow: var(--shadow-inset-top), var(--shadow-xs); transition: transform 180ms var(--ease-editorial), background-color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), box-shadow 200ms var(--ease-editorial); }
.kpi-bento:hover { transform: translateY(-2px); background-color: var(--surface-hover); border-color: var(--border-strong); box-shadow: var(--shadow-inset-top), var(--shadow-card-lift); }
.kpi-bento:active { transform: translateY(-1px); }
.kpi-bento--claims { grid-column: 1 / -1; border-top-color: var(--accent); }
.kpi-bento--batches { border-top-color: var(--jade); }
.kpi-bento-head, .kpi-bento-main { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; min-width: 0; }
.kpi-bento-main { align-items: baseline; }
.kpi-bento-title { font-size: 13px; font-weight: 700; color: var(--ink-secondary); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-jump { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 700; color: var(--accent); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-sub-jump { font-size: 12px; font-weight: 600; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-num { font-size: 27px; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-num.is-pending { color: var(--accent); --num-pulse-accent: var(--accent-bright); }
.kpi-bento-val { font-size: 23px; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.kpi-bento--budgets .kpi-bento-val { color: var(--tech-blue); }
.kpi-bento--batches .kpi-bento-val { color: var(--jade); }
.ledger-equilibrium { position: relative; z-index: 1; }
.ledger-band :deep(.eq-bar) { background-color: rgba(10, 20, 36, 0.36); padding: 15px 18px 14px; border: 1px solid var(--stage-hairline); }
.fin-tabs { margin-bottom: -4px; }
.fin-panel-enter-active { transition: opacity 200ms var(--ease-editorial), transform 220ms var(--ease-editorial); }
.fin-panel-leave-active { transition: opacity 120ms var(--ease-in-fast), transform 120ms var(--ease-in-fast); }
.fin-panel-enter-from { opacity: 0; transform: translate3d(0, 6px, 0); }
.fin-panel-leave-to { opacity: 0; transform: translate3d(0, -4px, 0); }
@media (max-width: 1280px) {
  .kpi-bento { padding: 12px 14px; }
}
@media (max-width: 1080px) {
  .ledger-band { padding: 20px 22px 18px; gap: 16px; }
  .ledger-top { grid-template-columns: minmax(0, 1fr); gap: 18px; }
}
@media (max-width: 768px) {
  .finance-page { gap: 18px; }
  .fin-title { font-size: 25px; }
  .ledger-band { padding: 18px; }
}
@media (max-width: 520px) {
  .ledger-band { padding: 16px; }
  .ledger-balance { font-size: clamp(2rem, 8.5vw, 2.5rem); white-space: normal; overflow-wrap: anywhere; }
  .ledger-flow-strip, .ledger-bento-kpis { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .stage-spotlight-layer, .fin-pending-jump, .kpi-bento, .fin-panel-enter-active, .fin-panel-leave-active { transition: none; }
  .kpi-bento:hover, .kpi-bento:active, .fin-panel-enter-from, .fin-panel-leave-to { transform: none; }
}
.print-statement { display: none; }
@page { size: A4 portrait; margin: 14mm 14mm 16mm 14mm; }
@media print {
  :global(html), :global(body) { background: #ffffff !important; color: #000000 !important; margin: 0 !important; padding: 0 !important; overflow: visible !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  :global(.masthead), :global(.skip-link), :global(.mobile-backdrop), :global(.editorial-footer), :global(.toast-stack), :global(.modal-overlay), :global(.ed-modal-overlay), :global(.ed-drawer-overlay), :global(.intercept-overlay), :global(.telemetry-backdrop), :global(.telemetry-drawer), :global(.cmd-overlay) { display: none !important; }
  :global(.editorial-shell) { min-height: auto !important; background: #ffffff !important; color: #000000 !important; }
  :global(.editorial-main) { max-width: none !important; width: 100% !important; margin: 0 !important; padding: 0 !important; background: #ffffff !important; }
  .finance-page--admin { display: block !important; gap: 0 !important; background: #ffffff !important; color: #000000 !important; }
  .finance-page--admin > :not(.print-statement) { display: none !important; }
  .print-statement { display: block !important; width: 100%; background: #ffffff; color: #000000; font-family: 'Noto Serif SC', 'Songti SC', 'SimSun', Georgia, serif; font-size: 9pt; line-height: 1.45; }
  .ps-masthead { border-top: 2.2pt solid #000000; border-bottom: 1.2pt solid #000000; padding: 4pt 0 8pt; margin-bottom: 12pt; }
  .ps-brand-banner { display: flex; align-items: center; justify-content: space-between; gap: 10pt; padding-bottom: 6pt; border-bottom: 0.6pt solid #000000; }
  .ps-brand-badge { font-family: var(--font-sans); font-size: 7.5pt; font-weight: 600; letter-spacing: 0.04em; color: #111111; padding: 2pt 6pt; border: 0.6pt solid #000000; white-space: nowrap; }
  .ps-masthead-top { padding-top: 7pt; display: flex; align-items: flex-end; justify-content: space-between; gap: 12pt; }
  .ps-kicker { font-family: var(--font-sans); font-size: 8pt; font-weight: 600; letter-spacing: 0.08em; color: #222222; margin-bottom: 3pt; }
  .ps-title { margin: 0; font-size: 16.5pt; font-weight: 700; line-height: 1.2; letter-spacing: 0.04em; color: #000000; }
  .ps-doc-meta { text-align: right; font-size: 8pt; line-height: 1.55; color: #222222; white-space: nowrap; }
  .ps-meta-strip { margin-top: 8pt; padding-top: 6pt; border-top: 0.6pt solid #000000; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8pt; font-size: 8pt; }
  .ps-meta-item { display: flex; flex-direction: column; gap: 1.5pt; }
  .ps-meta-label { font-family: var(--font-sans); font-size: 7.5pt; font-weight: 600; color: #444444; }
  .ps-section { margin-bottom: 13pt; }
  .ps-section-title { margin: 0 0 5pt; padding-left: 6pt; border-left: 2.2pt solid #000000; font-size: 10.5pt; font-weight: 700; line-height: 1.3; break-after: avoid; page-break-after: avoid; }
  .ps-table { width: 100%; border-collapse: collapse; border-top: 1.2pt solid #000000; border-bottom: 1.2pt solid #000000; font-size: 8.2pt; }
  .ps-table thead { display: table-header-group; }
  .ps-table tfoot { display: table-row-group; }
  .ps-table tr { break-inside: avoid; page-break-inside: avoid; }
  .ps-table th, .ps-table td { padding: 4.5pt 5pt; border-bottom: 0.5pt solid #888888; border-left: 0.5pt solid #cccccc; border-right: 0.5pt solid #cccccc; color: #000000; vertical-align: top; text-align: left; }
  .ps-table th:first-child, .ps-table td:first-child { border-left: none; }
  .ps-table th:last-child, .ps-table td:last-child { border-right: none; }
  .ps-table thead th { font-family: var(--font-sans); font-size: 7.8pt; font-weight: 700; background-color: #f4f4f4; border-bottom: 0.9pt solid #000000; white-space: nowrap; }
  .ps-summary-table th, .ps-summary-table td { text-align: center; padding: 6pt 5pt; }
  .ps-summary-table td.ps-num { text-align: right; }
  .ps-total-row td { font-weight: 700; background-color: #f4f4f4; border-top: 0.9pt solid #000000; border-bottom: none; }
  .ps-num { text-align: right !important; font-family: var(--font-mono); font-variant-numeric: tabular-nums; white-space: nowrap; }
  .ps-mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
  .ps-strong { font-weight: 700; }
  .ps-center { text-align: center !important; }
  .ps-audit-stamp { display: inline-block; padding: 1pt 5pt; border: 0.9pt solid #000000; font-family: var(--font-sans); font-size: 7.8pt; font-weight: 700; letter-spacing: 0.04em; }
  .ps-equation-bar { margin-top: 4pt; padding: 4pt 6pt; border: 0.6pt solid #000000; display: flex; align-items: center; justify-content: space-between; gap: 8pt; flex-wrap: wrap; font-size: 7.6pt; color: #111111; }
  .ps-col-idx { width: 24pt; text-align: center !important; }
  .ps-col-cat, .ps-col-status, .ps-col-src { white-space: nowrap; }
  .ps-col-time { width: 78pt; white-space: nowrap; }
  .ps-col-no { width: 82pt; white-space: nowrap; font-size: 7.5pt; }
  .ps-col-desc { word-break: break-word; }
  .ps-counterparty { font-weight: 600; }
  .ps-sep { margin: 0 3pt; color: #555555; }
  .ps-empty { text-align: center !important; color: #444444; padding: 10pt 6pt !important; }
  .ps-sign-section { margin-top: 16pt; break-inside: avoid; page-break-inside: avoid; }
  .ps-sign-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10pt; }
  .ps-sign-box { border: 0.8pt solid #000000; padding: 8pt 10pt; display: flex; flex-direction: column; gap: 4pt; }
  .ps-sign-role { font-size: 10pt; font-weight: 700; color: #000000; }
  .ps-sign-sub { font-family: var(--font-sans); font-size: 7.5pt; color: #444444; padding-bottom: 4pt; border-bottom: 0.5pt solid #888888; }
  .ps-sign-line { padding-top: 4pt; min-height: 26pt; border-bottom: 0.6pt solid #000000; font-size: 8pt; color: #222222; }
  .ps-sign-date { padding-top: 3pt; font-size: 7.8pt; color: #333333; text-align: right; }
  .ps-footnote { margin-top: 8pt; padding-top: 5pt; border-top: 0.6pt solid #000000; font-size: 7.5pt; color: #333333; }
}
</style>
