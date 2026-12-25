<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onBeforeUnmount, defineAsyncComponent } from 'vue'
import { Plus, Printer, ArrowRight, ShieldCheck, RefreshCw } from 'lucide-vue-next'
import { api, authState, pushToast, withdrawExpenseClaim, getFinanceOlapRollup } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useCountUp, useValuePulse, useEscapeKey, useRoleRefresh, getCappedStaggerMs } from '../composables/useMotion'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  formatMoney,
  formatMoneyCompact,
  formatDateTime,
  formatPercent,
  toIsoDate,
  extractErrorMessage,
} from '../utils/format'
import { SZU_BRAND } from '../utils/brandMeta'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import ClaimAuditPanel from '../components/finance/ClaimAuditPanel.vue'
import FeeRosterPanel from '../components/finance/FeeRosterPanel.vue'
import LedgerStreamPanel from '../components/finance/LedgerStreamPanel.vue'
import FinanceActionModals from '../components/finance/FinanceActionModals.vue'
import FinanceVoucherDrawer from '../components/finance/FinanceVoucherDrawer.vue'
import LedgerAuditVerifyModal from '../components/finance/LedgerAuditVerifyModal.vue'
import TreasuryEquilibriumBar from '../components/finance/TreasuryEquilibriumBar.vue'
import StudentFeeApplyWorkspace from '../components/finance/StudentFeeApplyWorkspace.vue'
import FinancePrintStatement from '../components/finance/FinancePrintStatement.vue'

const BudgetMatrixPanel = defineAsyncComponent(() => import('../components/finance/BudgetMatrixPanel.vue'))
const MonthlyCashflowChart = defineAsyncComponent(() => import('../components/finance/MonthlyCashflowChart.vue'))
const FinanceOlapRollupPanel = defineAsyncComponent(() => import('../components/finance/FinanceOlapRollupPanel.vue'))

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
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
const loadError = ref(null)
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
const olapData = ref(null)
const loadingOlap = ref(false)
const olapError = ref('')
const selectedOlapMonth = ref('')
const ledgerRefreshTick = ref(0)
const contextSearchQuery = ref('')
const contextBudgetStatus = ref('')
const studentContextStatus = ref('')
const pendingFinanceTarget = ref(null)
const hasExplicitContextTab = ref(false)
const stageHostRef = ref(null)
const spotOverlayRef = ref(null)
useDraftingSpotlight(stageHostRef, spotOverlayRef, { damping: 0.15, activeOpacity: 1 })
let overviewSeq = 0
let paymentSeq = 0
let olapSeq = 0
let verifySeq = 0
let hasAppliedSmartDefaultTab = false
let urlSyncReady = false
let suppressUrlSyncDepth = 0

function runWithoutUrlSync(fn) {
  suppressUrlSyncDepth += 1
  try {
    return fn()
  } finally {
    nextTick(() => {
      suppressUrlSyncDepth = Math.max(0, suppressUrlSyncDepth - 1)
    })
  }
}

function buildLoadError(err, fallback) {
  const message = extractErrorMessage(err, fallback) || fallback
  const requestId = String(err?.requestId || err?.data?.request_id || err?.data?.requestId || '').trim()
  const status = Number(err?.status || 0) || 0
  const codeLabel = requestId
    ? `REQ ${requestId}`
    : status >= 400
      ? `HTTP ${status}`
      : err?.code === 'REQUEST_TIMEOUT'
        ? 'TIMEOUT'
        : 'NETWORK'
  return { message, requestId, status, codeLabel }
}

const showLoadErrorState = computed(
  () => Boolean(loadError.value) && !hasLoadedOverview.value && !switchingGrade.value,
)

watch(isStudent, (stu) => {
  if (!stu) return
  showBudgetModal.value = false
  showBatchModal.value = false
  showClaimModal.value = false
  rejectModal.visible = false
  voucherDrawer.visible = false
  auditVerifyModal.visible = false
  olapSeq += 1
  verifySeq += 1
  olapData.value = null
  olapError.value = ''
  selectedOlapMonth.value = ''
  loadingOlap.value = false
  contextBudgetStatus.value = ''
  hasExplicitContextTab.value = false
  if (urlSyncReady) {
    syncUrlParams({ tab: null }, { isTeacher: false })
  }
})

watch([isTeacher, isCommittee], ([teacherNow]) => {
  if (teacherNow) {
    showBudgetModal.value = false
    showBatchModal.value = false
    showClaimModal.value = false
  }
  hasAppliedSmartDefaultTab = false
  hasExplicitContextTab.value = false
  claimFilter.value = 'ALL'
  contextBudgetStatus.value = ''
  if (props.initialContext) {
    applyInitialContext(props.initialContext)
  } else if (hasLoadedOverview.value) {
    applySmartDefaultTab()
  }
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

const displayedStudentMyClaims = computed(() => {
  const kw = contextSearchQuery.value.trim().toLowerCase()
  const st = studentContextStatus.value
  return studentMyClaims.value.filter((c) => {
    if (st && String(c?.audit_status || 'PENDING').toUpperCase() !== st) return false
    if (!kw) return true
    const hay = [c.claim_title, c.claim_no, c.budget_title, c.vendor_name, c.claim_reason, c.audit_opinion]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(kw)
  })
})

const displayedBudgets = computed(() => {
  const kw = contextSearchQuery.value.trim().toLowerCase()
  const st = contextBudgetStatus.value
  return budgets.value.filter((b) => {
    if (st && b.approval_status !== st) return false
    if (!kw) return true
    const hay = [b.budget_title, b.budget_category, b.applicant_name, b.budget_desc, b.term_name]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(kw)
  })
})

const displayedClaims = computed(() => {
  const kw = contextSearchQuery.value.trim().toLowerCase()
  if (!kw) return claims.value
  return claims.value.filter((c) => {
    const hay = [
      c.claim_title,
      c.claim_no,
      c.budget_title,
      c.budget_category,
      c.vendor_name,
      c.invoice_no,
      c.applicant_name,
      c.claim_reason,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(kw)
  })
})

const displayedBatchPayments = computed(() => {
  const kw = contextSearchQuery.value.trim().toLowerCase()
  if (!kw) return batchPayments.value
  return batchPayments.value.filter((p) => {
    const hay = [p.real_name, p.student_name, p.student_no, p.pay_channel]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(kw)
  })
})

const displayedTransactions = computed(() => {
  const kw = contextSearchQuery.value.trim().toLowerCase()
  if (!kw) return transactions.value
  return transactions.value.filter((t) => {
    const hay = [t.summary, t.trans_no, t.operator_name, t.counterparty]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(kw)
  })
})

const hasAdminContextFilter = computed(
  () => Boolean(contextSearchQuery.value.trim()) || (activeSubTab.value === 'budgets' && Boolean(contextBudgetStatus.value)),
)

const hasStudentContextFilter = computed(
  () => Boolean(contextSearchQuery.value.trim()) || Boolean(studentContextStatus.value),
)

const FINANCE_STATUS_LABELS = {
  PENDING: '待审核',
  APPROVED: '已通过',
  REJECTED: '已驳回',
}

function clearFinanceContextFilter() {
  contextSearchQuery.value = ''
  contextBudgetStatus.value = ''
  studentContextStatus.value = ''
}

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

const activeClassInfo = computed(() => {
  const info = overview.value?.class_info || (!isStudent.value ? olapData.value?.class_info : null) || null
  const gradeYear = Number(info?.grade_year || props.currentUser?.grade_year || 0)
  const rawCode = String(info?.class_code || props.currentUser?.class_code || '').trim()
  const rawName = String(info?.class_name || props.currentUser?.class_name || '').trim()
  const accCodeMatch = String(accountData.value?.account_name || '').match(/[A-Za-z]{2,}[0-9]{4,}/)
  const classCode = (rawCode || (accCodeMatch ? accCodeMatch[0] : '') || SZU_BRAND.classCode).toUpperCase()
  const className =
    rawName || (gradeYear > 0 ? `${gradeYear}级${SZU_BRAND.classDisplay}` : SZU_BRAND.classDisplay)
  return {
    class_id: Number(info?.class_id || authState.activeClassId || 1),
    class_code: classCode,
    class_name: className,
    grade_year: gradeYear,
  }
})

const olapAvailableMonths = computed(() => {
  const raw = Array.isArray(olapData.value?.available_months) ? olapData.value.available_months : []
  return [...raw].filter(Boolean).sort((a, b) => String(b).localeCompare(String(a)))
})

const OLAP_STATUS_LABEL = {
  APPROVED: '已核销',
  PENDING: '待审核',
  REJECTED: '已驳回',
}

const olapPeriodSummary = computed(() => {
  const ps = olapData.value?.period_summary || null
  const isSingleMonth = Boolean(selectedOlapMonth.value)
  const openingCarryover = Number(ps?.opening_carryover ?? ledgerSummary.value.openingAmount ?? 0)
  const openingAmount = isSingleMonth
    ? Number(ps?.opening_balance ?? 0)
    : openingCarryover
  const incomeTotal = Number(ps?.income_total ?? ledgerSummary.value.totalIncome ?? 0)
  const expenseTotal = Number(ps?.expense_total ?? ledgerSummary.value.totalExpense ?? 0)
  const netCashflow = Number(ps?.net_cashflow ?? (incomeTotal - expenseTotal))
  const closingBalance = Number(ps?.closing_balance ?? ledgerSummary.value.currentBalance ?? 0)
  const transCount = Number(ps?.trans_count ?? transactions.value.length ?? 0)
  return {
    isSingleMonth,
    monthLabel: isSingleMonth ? selectedOlapMonth.value : '全部周期',
    openingAmount,
    openingSub: isSingleMonth ? '截至上月末账户结余' : '建账期初结转（含于累计收入）',
    incomeTotal,
    incomeSub: isSingleMonth ? `${selectedOlapMonth.value} 单月入账` : `含期初结转，共 ${transCount} 笔流水`,
    expenseTotal,
    expenseSub: isSingleMonth ? `${selectedOlapMonth.value} 单月核销支出` : '累计已核销报销支出',
    closingBalance,
    netCashflow,
    transCount,
  }
})

const olapCategoryRows = computed(() => {
  const raw = Array.isArray(olapData.value?.category_rollup) ? olapData.value.category_rollup : []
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

const tabItems = computed(() => {
  const rollupCount = olapAvailableMonths.value.length
  if (isTeacher.value) {
    return [
      { key: 'budgets', label: '专项预算审批', count: pendingBudgetCount.value > 0 ? pendingBudgetCount.value : budgets.value.length },
      { key: 'claims', label: '报销单据终审', count: pendingClaimCount.value > 0 ? pendingClaimCount.value : claims.value.length },
      { key: 'batches', label: '班费收缴督导', count: batches.value.length },
      { key: 'ledger', label: '专户资金流水', count: transactions.value.length },
      { key: 'rollup', label: '月度决算汇总', ...(rollupCount > 0 ? { count: rollupCount } : {}) },
    ]
  }
  return [
    { key: 'budgets', label: '专项预算编制', count: budgets.value.length },
    { key: 'claims', label: '报销经办台账', count: pendingClaimCount.value > 0 ? pendingClaimCount.value : claims.value.length },
    { key: 'batches', label: '班费收缴确认', count: batches.value.length },
    { key: 'ledger', label: '专户流水对账', count: transactions.value.length },
    { key: 'rollup', label: '月度决算汇总', ...(rollupCount > 0 ? { count: rollupCount } : {}) },
  ]
})

const FINANCE_TAB_ALIASES = {
  claims: 'claims',
  claim: 'claims',
  budgets: 'budgets',
  budget: 'budgets',
  olap: 'rollup',
  rollup: 'rollup',
  fees: 'batches',
  fee: 'batches',
  batches: 'batches',
  batch: 'batches',
  ledger: 'ledger',
  transactions: 'ledger',
}
const VALID_CLAIM_STATUSES = new Set(['ALL', 'PENDING', 'APPROVED', 'REJECTED'])
const VALID_PAYMENT_STATUSES = new Set(['ALL', 'PAID', 'UNPAID'])
const VALID_LEDGER_TYPES = new Set(['ALL', 'INCOME', 'EXPENSE'])

function resolvePendingFinanceTarget() {
  const target = pendingFinanceTarget.value
  if (!target || !hasLoadedOverview.value) return
  pendingFinanceTarget.value = null

  if (isStudent.value) return

  if (target.batchId && batches.value.some((b) => Number(b.batch_id) === Number(target.batchId))) {
    if (Number(selectedBatchId.value) !== Number(target.batchId)) {
      loadBatchPayments(Number(target.batchId))
    }
  }
  if (target.claimId) {
    const matchedClaim = claims.value.find((c) => Number(c.claim_id) === Number(target.claimId))
    if (matchedClaim) openClaimVoucher(matchedClaim)
  }
}

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return

  runWithoutUrlSync(() => {
    const rawQuery = ctx.q ?? ctx.search ?? ctx.keyword
    if (typeof rawQuery === 'string') {
      contextSearchQuery.value = rawQuery.trim()
    }

    const rawStatus = typeof ctx.status === 'string' ? ctx.status.trim().toUpperCase() : ''

    if (isStudent.value || (!isCommittee.value && !isTeacher.value)) {
      if (rawStatus && ['PENDING', 'APPROVED', 'REJECTED'].includes(rawStatus)) {
        studentContextStatus.value = rawStatus
      } else if (rawStatus === 'ALL') {
        studentContextStatus.value = ''
      }
      return
    }

    const rawTab = String(ctx.tab || '').trim().toLowerCase()
    const rawClaimId = Number(ctx.claimId ?? ctx.claim_id)
    const claimId = Number.isInteger(rawClaimId) && rawClaimId > 0 ? rawClaimId : null
    const rawBudgetId = Number(ctx.budgetId ?? ctx.budget_id)
    const budgetId = Number.isInteger(rawBudgetId) && rawBudgetId > 0 ? rawBudgetId : null
    const rawBatchId = Number(ctx.batchId ?? ctx.batch_id)
    const batchId = Number.isInteger(rawBatchId) && rawBatchId > 0 ? rawBatchId : null

    let resolvedTab = rawTab && rawTab in FINANCE_TAB_ALIASES ? FINANCE_TAB_ALIASES[rawTab] : ''
    if (!resolvedTab) {
      if (claimId) resolvedTab = 'claims'
      else if (budgetId) resolvedTab = 'budgets'
      else if (batchId) resolvedTab = 'batches'
    }

    if (resolvedTab) {
      activeSubTab.value = resolvedTab
      hasExplicitContextTab.value = true
      hasAppliedSmartDefaultTab = true
      if (resolvedTab === 'rollup' && !olapData.value && !loadingOlap.value) {
        loadOlapRollup()
      }
    }

    const effectiveTab = resolvedTab || activeSubTab.value
    if (rawStatus) {
      if (effectiveTab === 'claims' || (!resolvedTab && VALID_CLAIM_STATUSES.has(rawStatus) && !budgetId)) {
        if (VALID_CLAIM_STATUSES.has(rawStatus)) {
          if (!resolvedTab) {
            activeSubTab.value = 'claims'
            hasExplicitContextTab.value = true
            hasAppliedSmartDefaultTab = true
          }
          claimFilter.value = rawStatus
        }
      } else if (effectiveTab === 'batches') {
        if (VALID_PAYMENT_STATUSES.has(rawStatus)) paymentFilter.value = rawStatus
      } else if (effectiveTab === 'ledger') {
        if (VALID_LEDGER_TYPES.has(rawStatus)) ledgerTypeFilter.value = rawStatus
      } else if (effectiveTab === 'budgets') {
        contextBudgetStatus.value = ['PENDING', 'APPROVED', 'REJECTED'].includes(rawStatus) ? rawStatus : ''
      }
    }

    if (claimId || batchId) {
      pendingFinanceTarget.value = { claimId, batchId }
      if (hasLoadedOverview.value) {
        resolvePendingFinanceTarget()
      }
    }
  })
}

function restoreFinanceFromUrl() {
  const snap = readUrlParams({ isTeacher: isTeacher.value })
  if (snap.hasExplicitModule && snap.module !== 'finance') return

  const isAdmin = !isStudent.value && (isCommittee.value || isTeacher.value)
  let strippedUnauthorizedTab = false

  runWithoutUrlSync(() => {
    if (snap.q) {
      contextSearchQuery.value = snap.q
    }

    if (!isAdmin) {
      // 非管理角色严格忽略管理 Tab 参数，防止越权混淆
      if (snap.tab) strippedUnauthorizedTab = true
      if (snap.status && ['PENDING', 'APPROVED', 'REJECTED'].includes(snap.status)) {
        studentContextStatus.value = snap.status
      }
      return
    }

    const rawTab = String(snap.tab || '').trim().toLowerCase()
    const resolvedTab = rawTab && rawTab in FINANCE_TAB_ALIASES ? FINANCE_TAB_ALIASES[rawTab] : ''
    if (resolvedTab) {
      activeSubTab.value = resolvedTab
      hasExplicitContextTab.value = true
      hasAppliedSmartDefaultTab = true
    }

    const effectiveTab = resolvedTab || activeSubTab.value
    if (snap.status) {
      if (effectiveTab === 'claims' && VALID_CLAIM_STATUSES.has(snap.status)) {
        claimFilter.value = snap.status
      } else if (effectiveTab === 'batches' && VALID_PAYMENT_STATUSES.has(snap.status)) {
        paymentFilter.value = snap.status
      } else if (effectiveTab === 'ledger' && VALID_LEDGER_TYPES.has(snap.status)) {
        ledgerTypeFilter.value = snap.status
      } else if (effectiveTab === 'budgets' && ['PENDING', 'APPROVED', 'REJECTED'].includes(snap.status)) {
        contextBudgetStatus.value = snap.status
      }
    }
  })

  if (strippedUnauthorizedTab) {
    syncUrlParams({ tab: null }, { isTeacher: false })
  }
}

function syncFinanceUrl() {
  if (!urlSyncReady || suppressUrlSyncDepth > 0) return
  const currentSnap = readUrlParams({ isTeacher: isTeacher.value })
  if (currentSnap.hasExplicitModule && currentSnap.module !== 'finance') return

  const isAdmin = !isStudent.value && (isCommittee.value || isTeacher.value)
  if (!isAdmin) {
    syncUrlParams(
      {
        tab: null,
        status: studentContextStatus.value || null,
        q: contextSearchQuery.value.trim() || null,
      },
      { isTeacher: false },
    )
    return
  }

  let statusParam = null
  if (activeSubTab.value === 'claims' && claimFilter.value !== 'ALL') {
    statusParam = claimFilter.value
  } else if (activeSubTab.value === 'batches' && paymentFilter.value !== 'ALL') {
    statusParam = paymentFilter.value
  } else if (activeSubTab.value === 'ledger' && ledgerTypeFilter.value !== 'ALL') {
    statusParam = ledgerTypeFilter.value
  } else if (activeSubTab.value === 'budgets' && contextBudgetStatus.value) {
    statusParam = contextBudgetStatus.value
  }

  syncUrlParams(
    {
      tab: activeSubTab.value || null,
      status: statusParam,
      q: contextSearchQuery.value.trim() || null,
    },
    { isTeacher: isTeacher.value },
  )
}

function applySmartDefaultTab() {
  if (isStudent.value || hasExplicitContextTab.value) return
  runWithoutUrlSync(() => {
    if (isTeacher.value && pendingClaimCount.value > 0 && pendingBudgetCount.value === 0) {
      activeSubTab.value = 'claims'
      claimFilter.value = 'PENDING'
    } else {
      activeSubTab.value = 'budgets'
      claimFilter.value = 'ALL'
    }
  })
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

async function loadOlapRollup(monthOverride = undefined) {
  if (isStudent.value || (!isCommittee.value && !isTeacher.value)) return
  const targetMonth = monthOverride !== undefined ? String(monthOverride || '').trim() : selectedOlapMonth.value
  const seq = ++olapSeq
  loadingOlap.value = true
  olapError.value = ''
  try {
    const params = targetMonth ? { month: targetMonth } : {}
    const res = await getFinanceOlapRollup(params)
    if (seq !== olapSeq || isStudent.value) return
    olapData.value = res || null
    const avail = Array.isArray(res?.available_months) ? res.available_months : []
    if (targetMonth && avail.length > 0 && !avail.includes(targetMonth)) {
      selectedOlapMonth.value = ''
      await loadOlapRollup('')
    }
  } catch (err) {
    if (seq === olapSeq && !isStudent.value) {
      olapError.value = extractErrorMessage(err, '读取 OLAP 决算汇总失败，请稍后重试')
    }
  } finally {
    if (seq === olapSeq) loadingOlap.value = false
  }
}

function handleSelectOlapMonth(month) {
  if (isStudent.value) return
  const nextMonth = String(month || '').trim()
  selectedOlapMonth.value = nextMonth
  loadOlapRollup(nextMonth)
}

async function loadFinanceOverview() {
  const seq = ++overviewSeq
  loadingOverview.value = true
  try {
    const res = await api.get('/finance/overview')
    if (seq !== overviewSeq) return
    loadError.value = null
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
    if (!isStudent.value && (isCommittee.value || isTeacher.value)) {
      loadOlapRollup()
    }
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
    resolvePendingFinanceTarget()
  } catch (err) {
    if (seq === overviewSeq && err?.code !== 'REQUEST_ABORTED') {
      loadError.value = buildLoadError(err, '读取班费数据失败，请检查网络连接或稍后重试')
      handleApiError(err, '读取班费数据失败')
    }
  } finally {
    if (seq === overviewSeq) {
      loadingOverview.value = false
      switchingGrade.value = false
    }
  }
}

function retryLoadFinanceOverview() {
  if (loadingOverview.value) return
  loadFinanceOverview()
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
  const rawReceipt = String(payload.invoice_no || payload.receipt_no || '').trim()
  const rawVendor = String(payload.vendor_name || '').trim()
  if (!budgetId || title.length < 2 || !Number.isFinite(amt) || amt <= 0 || reason.length < 2) {
    return pushToast({ type: 'warning', title: '请完善申请信息', message: '请选择所属活动方向并完整填写事项名称、申请金额与用途说明' })
  }
  const invoiceNo = rawReceipt.length >= 2 ? rawReceipt.slice(0, 60) : rawReceipt.length === 1 ? `凭证-${rawReceipt}` : '线上支付电子凭证'
  const vendorName =
    rawVendor.length >= 2
      ? rawVendor.slice(0, 120)
      : `${myDisplayName.value || '本班学生'}（学生班费申请）`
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

const handleWithdrawClaim = (c) => {
  if (!c?.claim_id) return
  return runWrite({
    key: `clm_wd_${c.claim_id}`,
    errTitle: '撤回报销失败',
    run: () => withdrawExpenseClaim(c.claim_id),
    onOk: (res) => {
      if (
        voucherDrawer.visible &&
        voucherDrawer.type === 'claim' &&
        Number(voucherDrawer.record?.claim_id) === Number(c.claim_id)
      ) {
        voucherDrawer.visible = false
      }
      pushToast({
        type: 'success',
        title: '报销申请已撤回',
        message: res?.message || `《${c.claim_title}》已从待审队列撤回`,
      })
    },
  })
}

function openResubmitClaimModal(claim) {
  if (!isCommittee.value || !claim) return
  voucherDrawer.visible = false
  const hasMatchedBudget = approvedBudgetsForClaim.value.some(
    (b) => Number(b.budget_id) === Number(claim.budget_id),
  )
  const fallbackBudgetId = approvedBudgetsForClaim.value[0]?.budget_id
  const cleanInvoice = claim.invoice_no && claim.invoice_no !== '—' ? String(claim.invoice_no).trim() : ''
  const cleanVendor = claim.vendor_name && claim.vendor_name !== '—' ? String(claim.vendor_name).trim() : ''
  const amtNum = Number(claim.claim_amount)
  Object.assign(claimForm, {
    budget_id: hasMatchedBudget
      ? String(claim.budget_id)
      : fallbackBudgetId
        ? String(fallbackBudgetId)
        : '',
    claim_title: String(claim.claim_title || '').trim(),
    claim_amount: Number.isFinite(amtNum) && amtNum > 0 ? String(Number(amtNum.toFixed(2))) : '',
    invoice_no: cleanInvoice,
    vendor_name: cleanVendor,
    expense_date: claim.expense_date ? String(claim.expense_date).slice(0, 10) : toIsoDate(),
    claim_reason: String(claim.claim_reason || '').trim(),
  })
  showClaimModal.value = true
  const rejectNote = String(claim.audit_opinion || '').trim()
  pushToast({
    type: 'info',
    title: '已基于原驳回单回填字段',
    message: rejectNote
      ? `原驳回意见：${rejectNote}，请核对修改后重新提交`
      : '已回填原报销申请要素，请修改完善后重新提交',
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
  if (!rejectModal.record || rejectModal.submitting) return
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
  if (['budgets', 'claims', 'batches', 'ledger', 'rollup'].includes(tabKey)) {
    activeSubTab.value = tabKey
    if (tabKey === 'claims' && filterValue) claimFilter.value = filterValue
  }
}

const printStamp = ref(new Date())

function clearFinancePrintBodyClass() {
  if (typeof document !== 'undefined' && document.body) {
    document.body.classList.remove('is-printing-finance-statement')
  }
  if (typeof window !== 'undefined') {
    window.removeEventListener('afterprint', clearFinancePrintBodyClass)
  }
}

async function handlePrintStatement() {
  if (isStudent.value) return
  printStamp.value = new Date()
  await nextTick()
  if (typeof window === 'undefined' || typeof window.print !== 'function') return
  clearFinancePrintBodyClass()
  if (typeof document !== 'undefined' && document.body) {
    document.body.classList.add('is-printing-finance-statement')
  }
  window.addEventListener('afterprint', clearFinancePrintBodyClass, { once: true })
  try {
    window.print()
  } finally {
    clearFinancePrintBodyClass()
  }
}

async function handleVerifyLedgerAndChain() {
  if (isStudent.value) return
  const seq = ++verifySeq
  auditVerifyModal.visible = true
  auditVerifyModal.loading = true
  auditVerifyModal.error = ''
  try {
    const [overviewRes, chainRes] = await Promise.allSettled([api.get('/finance/overview'), api.get('/kernel/cdc-audit')])
    if (seq !== verifySeq || isStudent.value) return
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
    if (seq === verifySeq) auditVerifyModal.loading = false
  }
}

watch(
  () => auditVerifyModal.visible,
  (open) => {
    if (!open) {
      verifySeq += 1
      auditVerifyModal.loading = false
    }
  },
)

watch(
  [activeSubTab, claimFilter, paymentFilter, ledgerTypeFilter, contextBudgetStatus, studentContextStatus, contextSearchQuery],
  () => {
    syncFinanceUrl()
  },
)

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
    loadError.value = null
    overview.value = null
    accountData.value = {}
    identityCheck.value = {}
    budgets.value = []
    claims.value = []
    batches.value = []
    transactions.value = []
    batchPayments.value = []
    selectedBatchId.value = null
    paymentSeq += 1
    olapSeq += 1
    verifySeq += 1
    olapData.value = null
    olapError.value = ''
    selectedOlapMonth.value = ''
    showBudgetModal.value = false
    showBatchModal.value = false
    showClaimModal.value = false
    rejectModal.visible = false
    voucherDrawer.visible = false
    auditVerifyModal.visible = false
    loadFinanceOverview()
  },
)
watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)
useRoleRefresh(() => props.currentUser, loadFinanceOverview, { delay: 80 })
onMounted(() => {
  if (props.initialContext) applyInitialContext(props.initialContext)
  else restoreFinanceFromUrl()
  urlSyncReady = true
  loadFinanceOverview()
})
onBeforeUnmount(() => {
  clearFinancePrintBodyClass()
  urlSyncReady = false
  overviewSeq += 1
  paymentSeq += 1
  olapSeq += 1
  verifySeq += 1
})
</script>

<template>
  <div class="finance-page" :class="{ 'finance-page--admin': !isStudent }">
    <template v-if="isStudent">
      <div v-if="showLoadErrorState" class="fin-error-frame">
        <EmptyState
          variant="ledger"
          bordered
          :code="loadError.codeLabel"
          title="班费数据加载失败"
          :description="loadError.message"
        >
          <template v-if="loadError.requestId">
            {{ loadError.message }}
            <span class="load-error-req mono-meta">请求追踪号：{{ loadError.requestId }}</span>
          </template>
          <template #action>
            <button
              type="button"
              class="ed-btn ed-btn--accent ed-btn--sm"
              :disabled="loadingOverview"
              :aria-busy="loadingOverview"
              @click="retryLoadFinanceOverview"
            >
              <RefreshCw :size="14" :class="{ 'is-spinning': loadingOverview }" aria-hidden="true" />
              <span>{{ loadingOverview ? '重新加载中…' : '重新加载' }}</span>
            </button>
          </template>
        </EmptyState>
      </div>
      <template v-else>
        <div v-if="hasStudentContextFilter" class="fin-context-strip" role="status">
          <span class="fin-context-copy mono-meta">
            当前直达筛选：
            <strong v-if="studentContextStatus">{{ FINANCE_STATUS_LABELS[studentContextStatus] || studentContextStatus }}</strong>
            <template v-if="studentContextStatus && contextSearchQuery"> · </template>
            <strong v-if="contextSearchQuery">关键词「{{ contextSearchQuery }}」</strong>
          </span>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="clearFinanceContextFilter">
            清除筛选
          </button>
        </div>
        <StudentFeeApplyWorkspace
          :batches="studentBatches"
          :my-claims="displayedStudentMyClaims"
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
      </template>
    </template>

    <template v-else>
      <header
        class="ed-page-head fin-head clip-reveal"
        :class="{ 'ed-page-head--navy': !isTeacher }"
        style="--i: 0"
      >
        <div class="ed-page-head-main fin-head-left">
          <div class="fin-head-title-group">
            <h1 class="ed-page-title fin-title">{{ isTeacher ? '经费预算与报销审批' : '班费管理' }}</h1>
            <span class="ed-tag" :class="isTeacher ? 'is-accent' : 'is-tech'">
              {{ isTeacher ? '经费审批督导台' : '班费管理与收缴经办台' }}
            </span>
          </div>
          <p class="ed-page-sub fin-subtitle">
            {{
              isTeacher
                ? '审定本班专项经费预算、终审核销报销票据并监督专户收支流水'
                : '编制学期专项预算、确认同学班费收缴、提交经办报销并核对专户账本'
            }}
          </p>
        </div>
        <div class="ed-page-head-actions fin-actions">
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

      <div v-if="showLoadErrorState" class="fin-error-frame">
        <EmptyState
          variant="ledger"
          bordered
          :code="loadError.codeLabel"
          title="班费数据加载失败"
          :description="loadError.message"
        >
          <template v-if="loadError.requestId">
            {{ loadError.message }}
            <span class="load-error-req mono-meta">请求追踪号：{{ loadError.requestId }}</span>
          </template>
          <template #action>
            <button
              type="button"
              class="ed-btn ed-btn--accent ed-btn--sm"
              :disabled="loadingOverview"
              :aria-busy="loadingOverview"
              @click="retryLoadFinanceOverview"
            >
              <RefreshCw :size="14" :class="{ 'is-spinning': loadingOverview }" aria-hidden="true" />
              <span>{{ loadingOverview ? '重新加载中…' : '重新加载' }}</span>
            </button>
          </template>
        </EmptyState>
      </div>

      <template v-else>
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
            <div class="ledger-head-row">
              <span class="ledger-label">班级班费专户实时结余</span>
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
              :style="{ '--kpi-delay': `${getCappedStaggerMs(0, 55, 220)}ms` }"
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

            <button
              type="button"
              class="kpi-bento kpi-bento--budgets"
              :style="{ '--kpi-delay': `${getCappedStaggerMs(1, 55, 220)}ms` }"
              @click="handleJumpTab('budgets')"
            >
              <div class="kpi-bento-head">
                <span class="kpi-bento-title">已批专项预算</span>
                <span class="kpi-bento-sub-jump">{{ isTeacher && pendingBudgetCount > 0 ? `${pendingBudgetCount} 项待批` : `${approvedBudgetsForClaim.length} 项生效` }}</span>
              </div>
              <span class="display-num kpi-bento-val" :title="formatMoney(approvedBudgetTotal)">
                {{ formatMoneyCompact(animApprovedBudgetTotal) }}
              </span>
            </button>

            <button
              type="button"
              class="kpi-bento kpi-bento--batches"
              :style="{ '--kpi-delay': `${getCappedStaggerMs(2, 55, 220)}ms` }"
              @click="handleJumpTab('batches')"
            >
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

      <div v-if="hasAdminContextFilter" class="fin-context-strip" role="status">
        <span class="fin-context-copy mono-meta">
          当前直达筛选：
          <strong v-if="activeSubTab === 'budgets' && contextBudgetStatus">
            预算状态「{{ FINANCE_STATUS_LABELS[contextBudgetStatus] || contextBudgetStatus }}」
          </strong>
          <template v-if="activeSubTab === 'budgets' && contextBudgetStatus && contextSearchQuery"> · </template>
          <strong v-if="contextSearchQuery">关键词「{{ contextSearchQuery }}」</strong>
        </span>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="clearFinanceContextFilter">
          清除筛选
        </button>
      </div>

      <Transition name="fin-panel" mode="out-in">
        <BudgetMatrixPanel
          v-if="activeSubTab === 'budgets'"
          key="budgets"
          :budgets="displayedBudgets"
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
          :claims="displayedClaims"
          :is-teacher="isTeacher"
          :is-committee="isCommittee"
          :my-student-id="myStudentId"
          :busy-key="busyKey"
          v-model:filter="claimFilter"
          @approve-claim="handleApproveClaim"
          @reject-claim="openRejectModal('CLAIM', $event)"
          @withdraw-claim="handleWithdrawClaim"
          @resubmit-claim="openResubmitClaimModal"
          @select-claim="openClaimVoucher"
        />
        <FeeRosterPanel
          v-else-if="activeSubTab === 'batches'"
          key="batches"
          :batches="batches"
          :selected-batch-id="selectedBatchId"
          :payments="displayedBatchPayments"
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
          v-else-if="activeSubTab === 'ledger'"
          key="ledger"
          :transactions="displayedTransactions"
          v-model:type-filter="ledgerTypeFilter"
          :busy-key="busyKey"
          :identity-check="identityCheck"
          :account="accountData"
          :class-info="activeClassInfo"
          @select-transaction="openLedgerVoucher"
        />
        <FinanceOlapRollupPanel
          v-else
          key="rollup"
          :olap-data="olapData"
          :loading="loadingOlap"
          :error="olapError"
          :selected-month="selectedOlapMonth"
          :class-info="activeClassInfo"
          :period-summary="olapPeriodSummary"
          :category-rows="olapCategoryRows"
          :available-months="olapAvailableMonths"
          @select-month="handleSelectOlapMonth"
          @refresh="loadOlapRollup()"
        />
      </Transition>
      </template>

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
        :class-info="activeClassInfo"
        :is-teacher="isTeacher"
        :is-committee="isCommittee"
        :my-student-id="myStudentId"
        :busy-key="busyKey"
        @approve-claim="handleApproveClaim"
        @reject-claim="openRejectModal('CLAIM', $event)"
        @withdraw-claim="handleWithdrawClaim"
        @resubmit-claim="openResubmitClaimModal"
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

      <FinancePrintStatement
        v-if="!isStudent"
        :account-data="accountData"
        :class-info="activeClassInfo"
        :ledger-summary="ledgerSummary"
        :budgets="budgets"
        :batches="batches"
        :transactions="transactions"
        :collection-rate-pct="collectionRatePct"
        :olap-period-summary="olapPeriodSummary"
        :olap-category-rows="olapCategoryRows"
        :print-stamp="printStamp"
        :term-name="TERM"
      />
    </template>
  </div>
</template>

<style scoped>
.finance-page { display: flex; flex-direction: column; gap: 26px; min-width: 0; max-width: 100%; }
.fin-head-title-group, .fin-actions, .fin-pending-copy, .fin-pending-actions { display: inline-flex; align-items: center; gap: 8px 10px; flex-wrap: wrap; min-width: 0; }
.fin-head-title-group { gap: 12px; }
.fin-head-title-group .ed-tag, .fin-pending-copy .ed-tag, .kpi-bento .ed-tag { white-space: nowrap; flex-shrink: 0; }
.fin-actions .ed-btn { white-space: nowrap; flex-shrink: 0; }
.fin-title { margin: 0; }
.fin-subtitle { margin: 0; }
.fin-pending-banner { display: flex; align-items: center; justify-content: space-between; gap: 12px 16px; flex-wrap: wrap; padding: 12px 16px; background-color: var(--surface-card); border: 1px solid var(--tech-blue-border); border-top: 2px solid var(--tech-blue); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }
.fin-pending-banner.is-teacher { background-color: var(--accent-soft); border-color: var(--accent-border); border-top-color: var(--accent); }
.fin-pending-text { font-size: 13.5px; color: var(--ink-secondary); min-width: 0; }
.fin-pending-text strong { font-family: var(--font-mono); color: var(--ink-primary); white-space: nowrap; }
.fin-pending-jump { display: inline-flex; align-items: center; gap: 5px; padding: 5px 11px; font-size: 12.5px; font-weight: 600; color: var(--tech-blue); background-color: var(--bg-subtle); border: 1px solid var(--border-default); cursor: pointer; white-space: nowrap; flex-shrink: 0; transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.fin-pending-jump:hover { background-color: var(--tech-blue-soft); border-color: var(--tech-blue); }
.fin-pending-jump.is-primary { color: var(--accent); background-color: var(--accent-soft); border-color: var(--accent-border); }
.fin-pending-jump.is-primary:hover { background-color: var(--accent-soft-hover); border-color: var(--accent); }
.ledger-band { position: relative; overflow: hidden; background-color: var(--stage-dark); border: 1px solid var(--hairline-strong); border-top: 2px solid var(--accent); box-shadow: var(--shadow-inset-dark), var(--shadow-md); padding: 24px 26px 20px; display: flex; flex-direction: column; gap: 18px; min-width: 0; max-width: 100%; }
.stage-spotlight-layer { position: absolute; inset: 0; pointer-events: none; contain: strict; opacity: var(--spot-opacity, 0); background: radial-gradient(540px circle at var(--mx, -999px) var(--my, -999px), var(--spotlight-on-dark), rgba(107, 179, 160, 0.06) 38%, var(--spotlight-on-dark-wine) 58%, transparent 74%); transition: opacity 240ms var(--ease-editorial); }
.ledger-top { position: relative; z-index: 1; display: grid; grid-template-columns: 1.15fr 0.85fr; align-items: stretch; gap: 22px; min-width: 0; }
.ledger-left { display: flex; flex-direction: column; justify-content: space-between; gap: 12px; min-width: 0; }
.ledger-head-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ledger-label { font-size: 15px; font-weight: 700; color: var(--brass-bright); letter-spacing: 0.02em; white-space: nowrap; }
.balance-stamp { padding: 3px 10px; font-size: 12px; font-weight: 700; border: 1px solid currentColor; white-space: nowrap; flex-shrink: 0; }
.balance-stamp.is-ok { color: var(--jade-bright); background-color: rgba(107, 179, 160, 0.14); border-color: rgba(107, 179, 160, 0.42); }
.balance-stamp.is-warn { color: var(--brass-bright); background-color: rgba(207, 175, 112, 0.14); border-color: rgba(207, 175, 112, 0.44); }
.ledger-balance { display: inline-block; align-self: flex-start; font-size: clamp(2.4rem, 4vw, 3.2rem); color: var(--stage-ink); --num-pulse-accent: var(--jade-bright); white-space: nowrap; }
.ledger-flow-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background-color: var(--stage-hairline); border: 1px solid var(--stage-hairline); min-width: 0; }
.flow-metric { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding: 8px 11px; background-color: rgba(10, 20, 36, 0.56); }
.flow-metric-label { font-size: 11.5px; font-weight: 600; color: var(--stage-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flow-metric-val { font-size: 14.5px; font-weight: 700; color: var(--stage-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flow-metric-val.is-income { color: var(--jade-bright); }
.flow-metric-val.is-expense { color: #DF96AA; }
.ledger-formula { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; color: var(--stage-muted); }
.formula-chip { padding: 4px 10px; background-color: rgba(255, 255, 255, 0.05); border: 1px solid rgba(196, 210, 230, 0.18); white-space: nowrap; flex-shrink: 0; }
.formula-chip strong { font-family: var(--font-mono); color: var(--stage-ink); margin-left: 4px; white-space: nowrap; }
.formula-chip--exp strong { color: #DF96AA; }
.formula-op { font-family: var(--font-mono); font-weight: 700; color: var(--brass-bright); white-space: nowrap; flex-shrink: 0; }
@keyframes kpiGlassReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}
.ledger-bento-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; min-width: 0; }
.kpi-bento { position: relative; overflow: hidden; display: flex; flex-direction: column; justify-content: space-between; gap: 10px; padding: 15px 17px; text-align: left; cursor: pointer; min-width: 0; background: linear-gradient(165deg, rgba(26, 46, 78, 0.84) 0%, rgba(15, 29, 51, 0.80) 100%); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); color: var(--stage-ink); border: 1px solid rgba(255, 255, 255, 0.14); border-top: 2px solid var(--kpi-top-accent, var(--brass-bright)); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 4px 14px -4px rgba(5, 12, 24, 0.44); animation: kpiGlassReveal 360ms var(--ease-out-expo) var(--kpi-delay, 0ms) both; transition: transform 200ms var(--ease-out-expo), background-color 180ms var(--ease-editorial), border-color 180ms var(--ease-editorial), box-shadow 220ms var(--ease-out-expo); }
.kpi-bento::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px; pointer-events: none; background: linear-gradient(90deg, rgba(255, 255, 255, 0.08) 0%, var(--kpi-sheen-color, rgba(207, 175, 112, 0.92)) 48%, rgba(255, 255, 255, 0.08) 100%); opacity: 0; transform: scaleX(0.32); transform-origin: center center; transition: opacity 220ms var(--ease-editorial), transform 300ms var(--ease-out-expo); }
.kpi-bento:hover, .kpi-bento:focus-visible { transform: translate3d(0, -2px, 0); background: linear-gradient(165deg, rgba(34, 58, 96, 0.90) 0%, rgba(19, 36, 62, 0.88) 100%); border-color: rgba(255, 255, 255, 0.26); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.20), 0 10px 24px -6px rgba(5, 12, 24, 0.58); }
.kpi-bento:hover::before, .kpi-bento:focus-visible::before { opacity: 1; transform: scaleX(1); }
.kpi-bento:active { transform: translate3d(0, -1px, 0); }
.kpi-bento--claims { grid-column: 1 / -1; --kpi-top-accent: var(--accent-bright); --kpi-sheen-color: rgba(242, 168, 188, 0.95); }
.kpi-bento--budgets { --kpi-top-accent: var(--brass-bright); --kpi-sheen-color: rgba(236, 212, 158, 0.95); }
.kpi-bento--batches { --kpi-top-accent: var(--jade-bright); --kpi-sheen-color: rgba(145, 214, 196, 0.95); }
.kpi-bento-head, .kpi-bento-main { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; min-width: 0; }
.kpi-bento-main { align-items: baseline; }
.kpi-bento-title { font-size: 13px; font-weight: 600; color: rgba(244, 246, 250, 0.84); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-jump { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: var(--brass-bright); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-jump svg { transition: transform 180ms var(--ease-out-expo); }
.kpi-bento:hover .kpi-bento-jump svg, .kpi-bento:focus-visible .kpi-bento-jump svg { transform: translateX(3px); }
.kpi-bento-sub-jump { font-size: 12px; font-weight: 500; color: var(--stage-muted); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-num { font-size: 28px; color: var(--stage-ink); white-space: nowrap; flex-shrink: 0; }
.kpi-bento-num.is-pending { color: var(--brass-bright); --num-pulse-accent: var(--brass-bright); }
.kpi-bento-val { font-size: 24px; color: var(--stage-ink); white-space: nowrap; flex-shrink: 0; }
.kpi-bento--budgets .kpi-bento-val { color: var(--brass-bright); }
.kpi-bento--batches .kpi-bento-val { color: var(--jade-bright); }
.kpi-bento .ed-tag.is-accent { color: #F2A8BC; background-color: rgba(200, 90, 124, 0.16); border-color: rgba(200, 90, 124, 0.42); }
.kpi-bento .ed-tag.is-jade { color: var(--jade-bright); background-color: rgba(107, 179, 160, 0.14); border-color: rgba(107, 179, 160, 0.4); }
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
  .finance-page { gap: 20px; }
  .ledger-band { padding: 18px; }
}
@media (max-width: 520px) {
  .ledger-band { padding: 16px; }
  .ledger-balance { font-size: clamp(2rem, 8.5vw, 2.5rem); white-space: normal; overflow-wrap: anywhere; }
  .ledger-flow-strip, .ledger-bento-kpis { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .stage-spotlight-layer, .fin-pending-jump, .kpi-bento, .kpi-bento::before, .kpi-bento-jump svg, .fin-panel-enter-active, .fin-panel-leave-active { transition: none; }
  .kpi-bento { animation: none; opacity: 1; }
  .kpi-bento:hover, .kpi-bento:focus-visible, .kpi-bento:active, .kpi-bento:hover .kpi-bento-jump svg, .kpi-bento:focus-visible .kpi-bento-jump svg, .fin-panel-enter-from, .fin-panel-leave-to { transform: none; }
}
.fin-context-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 16px;
  padding: 10px 14px;
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  background-color: var(--tech-blue-soft);
}
.fin-context-copy {
  font-size: 13px;
  color: var(--ink-secondary);
}
.fin-context-copy strong {
  color: var(--ink-primary);
  font-weight: 600;
}
.fin-error-frame {
  width: 100%;
}
.load-error-req {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-muted);
  word-break: break-all;
}
</style>
