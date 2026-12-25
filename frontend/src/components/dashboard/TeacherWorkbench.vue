<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import {
  Search,
  RefreshCw,
  ArrowRight,
  FileText,
  Wallet,
  ReceiptText,
  Award,
  Users,
  Bell,
  Megaphone,
  Calendar,
  CalendarClock,
  ClipboardCheck,
  ShieldCheck,
  GraduationCap,
  AlertTriangle,
} from 'lucide-vue-next'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import MentorGuidanceDrawer from '../mentoring/MentorGuidanceDrawer.vue'
import { fetchMyMentees, fetchGradesSummary, getMentorConsultations } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { getCappedStaggerMs, prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { useDraftingSpotlight } from '../../composables/useDraftingSpotlight'
import {
  clampNumber,
  formatDate,
  formatMoney,
  formatMoneyCompact,
  formatPercent,
} from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'
import './workbench-shared.css'

const DEFAULT_COHORTS = [
  { class_id: 1, label: '2024级', fullLabel: '2024级人工智能（IEEE荣誉班）', student_count: 60 },
  { class_id: 2, label: '2025级', fullLabel: '2025级人工智能（IEEE荣誉班）', student_count: 62 },
  { class_id: 3, label: '2026级', fullLabel: '2026级人工智能（IEEE荣誉班）', student_count: 49 },
]

const props = defineProps({
  overview: { type: Object, default: () => ({}) },
  meContext: { type: Object, default: () => ({}) },
  workspace: { type: Object, default: () => ({}) },
  currentUser: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  switchingGrade: { type: Boolean, default: false },
  activeClassId: { type: [Number, String], default: null },
})

const emit = defineEmits([
  'navigate',
  'open-search',
  'switch-grade',
  'filter-mentees',
  'open-mentee-dossier',
  'refresh',
])

const rosterAnchorRef = ref(null)
const heroCardRef = ref(null)
const heroSpotlightRef = ref(null)
useDraftingSpotlight(heroCardRef, heroSpotlightRef, { damping: 0.16, activeOpacity: 0.65 })

const ov = computed(() => props.overview || {})
const me = computed(() => {
  if (props.meContext && Object.keys(props.meContext).length > 0) return props.meContext
  if (props.workspace && Object.keys(props.workspace).length > 0) return props.workspace
  return {}
})

const userSeed = computed(() => props.currentUser || ov.value.viewer || me.value.user || null)
const { resolvedUser, myTeacherId, myDisplayName, myPositionName } = useCurrentUser(userSeed)

function cleanPersonName(raw) {
  return String(raw || '')
    .trim()
    .replace(/(教授|副教授|助理教授|讲师|老师|研究员)$/u, '')
    .trim()
}

const cleanTeacherName = computed(() => cleanPersonName(myDisplayName.value))

const teacherGreetingName = computed(() => {
  const base = cleanTeacherName.value || String(myDisplayName.value || '').trim() || '指导教师'
  return `${base} 老师`
})

const teacherTitleBadge = computed(() => {
  const u = resolvedUser.value || {}
  const rawPos = String(myPositionName.value || u.position_name || u.title || '').trim()
  const roleType = String(u.teacher_role_type || u.role_type || '').trim().toUpperCase()
  if (roleType === 'COUNSELOR' || rawPos.includes('专职辅导员') || rawPos === '辅导员') {
    return '专职辅导员'
  }
  if (rawPos && rawPos !== '人工智能学院指导教师') return rawPos
  return '班主任 / 学业导师'
})

const isCounselor = computed(() => {
  const explicitRoleType = String(
    props.currentUser?.teacher_role_type ||
      props.currentUser?.role_type ||
      resolvedUser.value?.teacher_role_type ||
      resolvedUser.value?.role_type ||
      ov.value.viewer?.teacher_role_type ||
      ov.value.viewer?.role_type ||
      '',
  )
    .trim()
    .toUpperCase()
  return explicitRoleType ? explicitRoleType === 'COUNSELOR' : teacherTitleBadge.value === '专职辅导员'
})

const isHeadTeacher = computed(() => {
  const explicitRoleType = String(
    props.currentUser?.teacher_role_type ||
      props.currentUser?.role_type ||
      resolvedUser.value?.teacher_role_type ||
      resolvedUser.value?.role_type ||
      ov.value.viewer?.teacher_role_type ||
      ov.value.viewer?.role_type ||
      '',
  )
    .trim()
    .toUpperCase()
  return explicitRoleType ? explicitRoleType === 'HEAD_TEACHER' : teacherTitleBadge.value.includes('班主任')
})

const canViewMentorCoverage = computed(() => isCounselor.value || isHeadTeacher.value)

const hasOverviewData = computed(() => {
  const data = ov.value
  return Boolean(
    data &&
      typeof data === 'object' &&
      (data.class_info ||
        data.pending_breakdown ||
        data.governance_summary ||
        (Array.isArray(data.cohort_engagement_matrix) && data.cohort_engagement_matrix.length > 0)),
  )
})

const classInfo = computed(() => ov.value.class_info || me.value.class_info || {})

const cohortOptions = computed(() => {
  const rawList =
    ov.value.available_classes ||
    me.value.available_classes ||
    resolvedUser.value?.available_classes ||
    []

  if (!Array.isArray(rawList) || rawList.length === 0) return DEFAULT_COHORTS

  return rawList.map((item, idx) => {
    const cid = Number(item.class_id ?? item.id ?? idx + 1)
    const fullName = formatJointClassName(item.class_name || item.fullLabel)
    const yearMatch = fullName.match(/(20\d{2})\s*级/)
    const label =
      item.grade_label ||
      item.label ||
      (item.grade_year ? `${item.grade_year}级` : '') ||
      (yearMatch ? `${yearMatch[1]}级` : `班级${cid}`)

    return {
      ...item,
      class_id: cid,
      label,
      fullLabel: fullName,
      student_count: Number(item.student_count ?? 0),
    }
  })
})

const currentClassId = computed(() => {
  const explicit = Number(
    props.activeClassId ||
      classInfo.value.class_id ||
      resolvedUser.value?.active_class_id ||
      resolvedUser.value?.class_id ||
      1,
  )
  return Number.isFinite(explicit) && explicit > 0 ? explicit : 1
})

const activeCohortOption = computed(
  () =>
    cohortOptions.value.find((c) => Number(c.class_id) === currentClassId.value) ||
    cohortOptions.value[0] ||
    DEFAULT_COHORTS[0],
)

const classNameLabel = computed(() =>
  formatJointClassName(classInfo.value.class_name || activeCohortOption.value?.fullLabel),
)

const cohortEngagementList = computed(() => {
  const list =
    ov.value.cohort_engagement_matrix ||
    ov.value.cohort_engagement ||
    ov.value.engagement_leaderboard ||
    []
  return Array.isArray(list) ? list : []
})

const studentCount = computed(() => {
  const count = Number(
    classInfo.value.student_count ||
      cohortEngagementList.value.length ||
      activeCohortOption.value?.student_count ||
      0,
  )
  return Number.isFinite(count) ? count : 0
})

const menteeCount = computed(() => {
  const tId = Number(myTeacherId.value || 0)
  const tName = cleanTeacherName.value
  return cohortEngagementList.value.filter((row) => {
    if (row?.is_my_mentee === true || Number(row?.is_my_mentee) === 1) return true
    if (tId > 0 && Number(row?.mentor_teacher_id) === tId) return true
    if (tName && row?.mentor_name) return cleanPersonName(row.mentor_name) === tName
    return false
  }).length
})

const pendingBreakdown = computed(() => ({
  ...(ov.value.pending_breakdown || {}),
  ...(me.value.pending_breakdown || {}),
}))

const overdueUnreportedLeaves = computed(() => {
  const bd = pendingBreakdown.value
  const candidates = [
    me.value.overdue_unreported_leaves,
    bd.overdue_unreported_leaves,
    ov.value.overdue_unreported_leaves,
    ov.value.pending_breakdown?.overdue_unreported_leaves,
    gradesSummary.value?.overdue_unreported_leaves,
    gradesSummary.value?.totals?.overdue_unreported_leaves,
  ]
  for (const val of candidates) {
    if (val !== undefined && val !== null && val !== '') {
      const n = Number(val)
      if (Number.isFinite(n)) return Math.max(0, Math.trunc(n))
    }
  }
  return 0
})

const mentorDrawerOpen = ref(false)
const mentorDrawerMode = ref('mentor')
const mentorDrawerStudentId = ref(null)
const mentorConsultSummary = ref({
  total: 0,
  requested: 0,
  confirmed: 0,
  completed: 0,
})
let mentorSummarySeq = 0

async function loadMentorConsultSummary() {
  if (isCounselor.value) {
    mentorConsultSummary.value = { total: 0, requested: 0, confirmed: 0, completed: 0 }
    return
  }
  const seq = ++mentorSummarySeq
  try {
    const res = await getMentorConsultations({ limit: 50 })
    if (seq !== mentorSummarySeq) return
    mentorConsultSummary.value = {
      total: Number(res?.summary?.total ?? 0),
      requested: Number(res?.summary?.requested ?? 0),
      confirmed: Number(res?.summary?.confirmed ?? 0),
      completed: Number(res?.summary?.completed ?? 0),
    }
  } catch {
    if (seq !== mentorSummarySeq) return
    mentorConsultSummary.value = { total: 0, requested: 0, confirmed: 0, completed: 0 }
  }
}

function openMentorManager(studentId = null) {
  mentorDrawerMode.value = 'mentor'
  mentorDrawerStudentId.value = studentId
  mentorDrawerOpen.value = true
}

function openCoverageSupervisor() {
  mentorDrawerMode.value = 'coverage'
  mentorDrawerStudentId.value = null
  mentorDrawerOpen.value = true
}

function handleMentorDrawerUpdated() {
  loadMentorConsultSummary()
}

const governanceSummary = computed(() => ov.value.governance_summary || {})
const activityStats = computed(() => ov.value.activity_stats || {})
const budgetExecutionList = computed(() =>
  Array.isArray(ov.value.budget_execution) ? ov.value.budget_execution : [],
)

const rawApprovalCounts = computed(() => {
  const bd = pendingBreakdown.value
  const gov = governanceSummary.value
  return {
    leaves: Number(bd.leave_requests ?? gov.pending_leave_count ?? 0),
    budgets:
      bd.fund_budgets != null
        ? Number(bd.fund_budgets)
        : budgetExecutionList.value.filter(
            (b) => String(b?.approval_status || '').toUpperCase() === 'PENDING',
          ).length,
    claims: Number(bd.expense_claims ?? gov.pending_claim_count ?? 0),
    awards: Number(bd.award_candidates ?? 0),
  }
})

const animLeaveCount = useCountUp(() => rawApprovalCounts.value.leaves, { duration: 460 })
const animBudgetCount = useCountUp(() => rawApprovalCounts.value.budgets, { duration: 460 })
const animClaimCount = useCountUp(() => rawApprovalCounts.value.claims, { duration: 460 })
const animAwardCount = useCountUp(() => rawApprovalCounts.value.awards, { duration: 460 })

const approvalCards = computed(() => {
  const counts = rawApprovalCounts.value

  return [
    {
      key: 'leaves',
      title: '请假审批',
      count: counts.leaves,
      displayCount: animLeaveCount.value,
      unit: '单待批',
      clearText: '无待批假条',
      cta: '前往批复',
      target: 'leaves',
      icon: FileText,
    },
    {
      key: 'budgets',
      title: '专项预算审批',
      count: counts.budgets,
      displayCount: animBudgetCount.value,
      unit: '项待审',
      clearText: '预算已审结',
      cta: '审核预算',
      target: 'finance',
      icon: Wallet,
    },
    {
      key: 'claims',
      title: '班费报销终审',
      count: counts.claims,
      displayCount: animClaimCount.value,
      unit: '单待核销',
      clearText: '票据已核销',
      cta: '核销票据',
      target: 'finance',
      icon: ReceiptText,
    },
    {
      key: 'voting',
      title: '评优资格审查',
      count: counts.awards,
      displayCount: animAwardCount.value,
      unit: '人待审',
      clearText: '资格已核验',
      cta: '评优审查',
      target: 'voting',
      icon: Award,
    },
  ]
})

const totalPendingCount = computed(() =>
  approvalCards.value.reduce((sum, item) => sum + Number(item.count || 0), 0),
)

const animStudentCount = useCountUp(() => studentCount.value, { duration: 440 })
const animTotalPendingCount = useCountUp(() => totalPendingCount.value, { duration: 460 })

const fundAccount = computed(() => ov.value.fund_account || {})
const animFundBalance = useCountUp(() => Number(fundAccount.value.current_balance ?? 0), {
  duration: 520,
  decimals: 2,
})
const animFundIncome = useCountUp(() => Number(fundAccount.value.total_income ?? 0), {
  duration: 520,
  decimals: 2,
})
const animFundExpense = useCountUp(() => Number(fundAccount.value.total_expense ?? 0), {
  duration: 520,
  decimals: 2,
})
const animAvgAttendance = useCountUp(() => Number(activityStats.value.avg_attendance_rate ?? 0), {
  duration: 500,
  decimals: 1,
})
const animNoticeConfirmRate = useCountUp(
  () =>
    governanceSummary.value.notice_confirm_rate_pct != null
      ? Number(governanceSummary.value.notice_confirm_rate_pct)
      : 100,
  { duration: 500, decimals: 1 },
)
const animUnreadReceipts = useCountUp(
  () => Number(governanceSummary.value.unread_receipt_slots ?? 0),
  { duration: 460 },
)
const fundAccountSubtitle = computed(() => {
  const base = fundAccount.value.account_name || `${classNameLabel.value} 班费专户`
  return fundAccount.value.manager_name ? `${base} · 主管班委：${fundAccount.value.manager_name}` : base
})
const isLowBalance = computed(() => {
  const bal = Number(fundAccount.value.current_balance ?? 0)
  const warn = Number(fundAccount.value.warning_threshold ?? 300)
  return Number.isFinite(bal) && Number.isFinite(warn) && bal > 0 && bal <= warn
})

const topBudgets = computed(() => {
  const statusMap = { PENDING: '待审批', APPROVED: '已核准', REJECTED: '已退回', CLOSED: '已结项' }
  return [...budgetExecutionList.value]
    .sort((a, b) => {
      const aPending = String(a?.approval_status || '').toUpperCase() === 'PENDING' ? 0 : 1
      const bPending = String(b?.approval_status || '').toUpperCase() === 'PENDING' ? 0 : 1
      if (aPending !== bPending) return aPending - bPending
      return Number(b?.execution_rate_pct ?? 0) - Number(a?.execution_rate_pct ?? 0)
    })
    .slice(0, 5)
    .map((b, idx) => {
      const planned = Number(b.planned_amount ?? 0)
      const used = Number(b.used_amount ?? 0)
      const rawPct = b.execution_rate_pct != null ? Number(b.execution_rate_pct) : planned > 0 ? (used / planned) * 100 : 0
      const pct = Math.round(clampNumber(rawPct, 0, 100, 0))
      const statusUpper = String(b.approval_status || 'APPROVED').toUpperCase()
      return {
        id: b.budget_id ?? idx,
        title: String(b.budget_title || b.budget_category || '班级专项预算'),
        planned,
        used,
        pct,
        isPending: statusUpper === 'PENDING',
        statusLabel: statusMap[statusUpper] || '执行中',
      }
    })
})

const recentActivities = computed(() => {
  const direct = ov.value.recent_activities
  const source =
    Array.isArray(direct) && direct.length > 0
      ? direct
      : Array.isArray(activityStats.value.spotlight_activities)
        ? activityStats.value.spotlight_activities
        : []
  const statusLabelMap = { OPEN: '报名中', FULL: '已满员', ENDED: '已结项', ONGOING: '进行中' }

  return source.slice(0, 4).map((act, idx) => {
    const current = Number(act.current_participants ?? act.attended_count ?? 0)
    const max = Number(act.max_participants ?? act.expected_count ?? studentCount.value ?? 60)
    const rawPct = act.fill_rate_pct != null ? Number(act.fill_rate_pct) : max > 0 ? (current / max) * 100 : 0
    const pct = Math.round(clampNumber(rawPct, 0, 100, 0))
    const statusUpper = String(act.activity_status || '').toUpperCase()
    return {
      id: act.activity_id ?? idx,
      title: String(act.title || '班级活动'),
      location: String(act.location || '沧海校区'),
      dateLabel: formatDate(act.start_time, '近期'),
      current,
      max,
      pct,
      statusLabel: statusLabelMap[statusUpper] || '进行中',
      isEnded: statusUpper === 'ENDED',
    }
  })
})

const gradesSummary = ref({ grades: [], totals: null })
const gradesLoading = ref(false)
const menteesData = ref({ total_mentees: 0, grade_breakdown: [], mentees: [] })
const menteesLoading = ref(false)
const selectedMenteeGrade = ref('ALL')

let roleDataSeq = 0

const gradesList = computed(() => {
  const raw = Array.isArray(gradesSummary.value?.grades) ? gradesSummary.value.grades : []
  return raw.map((g, idx) => {
    const cid = Number(g.class_id ?? idx + 1)
    const leaves = Number(g.pending_leaves ?? 0)
    const claims = Number(g.pending_claims ?? 0)
    const budgets = Number(g.pending_budgets ?? 0)
    const candidates = Number(g.pending_candidates ?? 0)
    return {
      class_id: cid,
      grade_label: g.grade_label || (g.grade_year ? `${g.grade_year}级` : `年级${cid}`),
      student_count: Number(g.student_count ?? 0),
      pending_leaves: leaves,
      pending_claims: claims,
      pending_budgets: budgets,
      pending_candidates: candidates,
      pending_total: g.pending_total != null ? Number(g.pending_total) : leaves + claims + budgets + candidates,
      unread_required_notices: Number(g.unread_required_notices ?? 0),
      fund_balance: Number(g.fund_balance ?? 0),
    }
  })
})

const gradesTotals = computed(() => {
  const t = gradesSummary.value?.totals
  if (t && typeof t === 'object') {
    return {
      student_count: Number(t.student_count ?? 0),
      pending_total: Number(t.pending_total ?? 0),
      fund_balance: Number(t.fund_balance ?? 0),
      unread_required_notices: Number(t.unread_required_notices ?? 0),
    }
  }
  return gradesList.value.reduce(
    (acc, g) => ({
      student_count: acc.student_count + g.student_count,
      pending_total: acc.pending_total + g.pending_total,
      fund_balance: acc.fund_balance + g.fund_balance,
      unread_required_notices: acc.unread_required_notices + g.unread_required_notices,
    }),
    { student_count: 0, pending_total: 0, fund_balance: 0, unread_required_notices: 0 },
  )
})

const filteredMentees = computed(() => {
  const list = Array.isArray(menteesData.value?.mentees) ? menteesData.value.mentees : []
  if (selectedMenteeGrade.value === 'ALL') return list
  const targetCid = Number(selectedMenteeGrade.value)
  return list.filter((m) => Number(m.class_id) === targetCid)
})

const totalMenteePendingLeaves = computed(() => {
  const list = Array.isArray(menteesData.value?.mentees) ? menteesData.value.mentees : []
  return list.reduce((sum, m) => sum + Number(m?.pending_leave_cnt ?? 0), 0)
})

const switchingTargetClassId = ref(null)

watch(
  () => [props.switchingGrade, currentClassId.value],
  ([busy]) => {
    if (!busy) switchingTargetClassId.value = null
  },
)

const animGradesStudentTotal = useCountUp(() => gradesTotals.value.student_count, { duration: 480 })
const animGradesPendingTotal = useCountUp(() => gradesTotals.value.pending_total, { duration: 480 })
const animTotalMentees = useCountUp(() => Number(menteesData.value.total_mentees ?? 0), {
  duration: 460,
})

async function loadGradesSummaryData() {
  const seq = ++roleDataSeq
  gradesLoading.value = true
  try {
    const res = await fetchGradesSummary()
    if (seq !== roleDataSeq) return
    const items = Array.isArray(res?.grades) ? res.grades : Array.isArray(res?.items) ? res.items : []
    gradesSummary.value = { grades: items, totals: res?.totals || null }
  } catch {
    if (seq !== roleDataSeq) return
    gradesSummary.value = { grades: [], totals: null }
  } finally {
    if (seq === roleDataSeq) gradesLoading.value = false
  }
}

async function loadMyMenteesData() {
  const seq = ++roleDataSeq
  menteesLoading.value = true
  try {
    const res = await fetchMyMentees()
    if (seq !== roleDataSeq) return
    const breakdown = Array.isArray(res?.grade_breakdown) ? res.grade_breakdown : []
    menteesData.value = {
      total_mentees: Number(res?.total_mentees ?? 0),
      grade_breakdown: breakdown,
      mentees: Array.isArray(res?.mentees) ? res.mentees : [],
    }
    if (
      selectedMenteeGrade.value !== 'ALL' &&
      !breakdown.some((g) => Number(g.class_id) === Number(selectedMenteeGrade.value))
    ) {
      selectedMenteeGrade.value = 'ALL'
    }
  } catch {
    if (seq !== roleDataSeq) return
    menteesData.value = { total_mentees: 0, grade_breakdown: [], mentees: [] }
  } finally {
    if (seq === roleDataSeq) menteesLoading.value = false
  }
}

function loadRoleSpecificData() {
  if (isCounselor.value) {
    loadGradesSummaryData()
  } else {
    loadMyMenteesData()
    loadMentorConsultSummary()
  }
}

onMounted(loadRoleSpecificData)

watch([isCounselor, myTeacherId], ([nextCounselor, nextId], [prevCounselor, prevId]) => {
  if (nextCounselor !== prevCounselor || nextId !== prevId) {
    selectedMenteeGrade.value = 'ALL'
    loadRoleSpecificData()
  }
})

function getStaggerStyle(index, offsetMs = 0) {
  const delayMs = getCappedStaggerMs(index, 32, 280)
  const totalMs = prefersReducedMotion() ? 0 : offsetMs + delayMs
  return {
    '--stagger-i': index,
    animationDelay: `${totalMs}ms`,
  }
}

function handleSwitchGrade(cls) {
  const cid = Number(cls && typeof cls === 'object' ? (cls.class_id ?? cls.id) : cls)
  if (!Number.isFinite(cid) || cid <= 0 || cid === currentClassId.value || props.switchingGrade) return
  switchingTargetClassId.value = cid
  emit('switch-grade', cls)
}

function handleGradeStripClick(grade) {
  const cid = Number(grade?.class_id)
  if (!Number.isFinite(cid) || cid <= 0 || cid === currentClassId.value || props.switchingGrade) return
  switchingTargetClassId.value = cid
  emit('switch-grade', cid)
}

function handleOpenMenteeDossier(mentee) {
  if (!mentee?.student_id) return
  emit('open-mentee-dossier', {
    ...mentee,
    studentId: mentee.student_id,
    student_id: mentee.student_id,
    classId: mentee.class_id,
    class_id: mentee.class_id,
    real_name: mentee.real_name || mentee.student_name,
  })
}

function handleGoMenteeLeaves(mentee) {
  if (!mentee) return
  const cid = Number(mentee.class_id)
  if (Number.isFinite(cid) && cid > 0 && cid !== currentClassId.value && !props.switchingGrade) {
    switchingTargetClassId.value = cid
    emit('switch-grade', cid)
  }
  emit('navigate', 'leaves', {
    search: mentee.real_name || mentee.student_name || '',
    status: 'PENDING',
  })
}

function onMenteeRowKeydown(event, mentee) {
  if (event.target !== event.currentTarget) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    handleOpenMenteeDossier(mentee)
  }
}

function handleRefresh() {
  loadRoleSpecificData()
  emit('refresh')
}

function handleMenteeChipClick() {
  if (menteeCount.value <= 0) return
  emit('filter-mentees', {
    teacherId: myTeacherId.value,
    teacherName: myDisplayName.value,
    count: menteeCount.value,
  })
  if (typeof document !== 'undefined') {
    const target = rosterAnchorRef.value || document.getElementById('teacher-roster-anchor')
    target?.scrollIntoView({
      behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      block: 'start',
    })
  }
}
</script>

<template>
  <div class="wb-root wb-root--spacious">
    <header
      ref="heroCardRef"
      class="wb-hero-card is-wine tw-hero-card"
      aria-label="教师跨年级督导工作台顶栏"
    >
      <div ref="heroSpotlightRef" class="tw-hero-spotlight" aria-hidden="true" />
      <div class="tw-header-main">
        <div class="tw-identity-col">
          <div class="tw-greeting-row">
            <h1 class="wb-hero-title">{{ teacherGreetingName }}</h1>
            <span class="wb-chip is-navy">
              <ShieldCheck :size="13" aria-hidden="true" />
              <span>{{ teacherTitleBadge }}</span>
            </span>
            <span
              class="wb-chip tabular-nums"
              :class="totalPendingCount > 0 ? 'is-wine' : 'is-jade'"
            >
              {{ totalPendingCount > 0 ? `待审 ${animTotalPendingCount} 项` : '待办已清零' }}
            </span>
            <button
              v-if="overdueUnreportedLeaves > 0"
              type="button"
              class="tw-overdue-pill tabular-nums"
              title="查看当前逾期未销假学生列表"
              @click="emit('navigate', 'leaves', { overdueOnly: true })"
            >
              <AlertTriangle :size="13" aria-hidden="true" />
              <span>逾期未销假 ({{ overdueUnreportedLeaves }})</span>
              <ArrowRight :size="12" aria-hidden="true" />
            </button>
          </div>

          <p class="tw-hero-sub">深圳大学人工智能学院 · 教师督导与审批工作台</p>

          <div class="wb-chip-group">
            <span
              class="wb-chip is-primary tabular-nums"
              :title="`${classNameLabel} · 在籍 ${studentCount} 人`"
            >
              {{ classNameLabel }} · 在籍 {{ animStudentCount }} 人
            </span>

            <button
              v-if="menteeCount > 0"
              type="button"
              class="tw-mentee-chip tabular-nums"
              title="筛选我指导的本班学生并定位至名册"
              @click="handleMenteeChipClick"
            >
              <Users :size="13" aria-hidden="true" />
              <span>我指导的本班学生：{{ menteeCount }} 人</span>
              <ArrowRight :size="12" class="tw-chip-arrow" aria-hidden="true" />
            </button>
            <span v-else-if="!isCounselor" class="wb-chip tabular-nums">
              <Users :size="13" aria-hidden="true" />
              <span>我指导的本班学生：0 人</span>
            </span>
          </div>
        </div>

        <div class="tw-controls-col">
          <div class="tw-cohort-switcher" role="group" aria-label="跨年级快速切换" :aria-busy="switchingGrade">
            <button
              v-for="cls in cohortOptions"
              :key="cls.class_id"
              type="button"
              class="tw-cohort-pill tabular-nums"
              :class="{
                'is-active': Number(cls.class_id) === currentClassId,
                'is-switching': switchingGrade && switchingTargetClassId === Number(cls.class_id),
              }"
              :aria-pressed="Number(cls.class_id) === currentClassId"
              :disabled="switchingGrade"
              :title="
                Number(cls.class_id) === currentClassId
                  ? `当前视图：${cls.fullLabel}${cls.student_count ? ` (${cls.student_count}人)` : ''}`
                  : `切换至 ${cls.fullLabel}${cls.student_count ? ` (${cls.student_count}人)` : ''}`
              "
              @click="handleSwitchGrade(cls)"
            >
              <span>{{ switchingGrade && switchingTargetClassId === Number(cls.class_id) ? `${cls.label}…` : cls.label }}</span>
            </button>
          </div>

          <div class="tw-action-tools">
            <button
              v-if="canViewMentorCoverage"
              type="button"
              class="tw-coverage-btn"
              title="查看当前年级学业导师约谈覆盖率与待约谈学生清单"
              @click="openCoverageSupervisor"
            >
              <ClipboardCheck :size="14" aria-hidden="true" />
              <span>导师约谈覆盖督导</span>
            </button>

            <button
              type="button"
              class="wb-search-trigger wb-search-trigger--compact"
              title="打开全站检索面板 (Ctrl+K)"
              @click="emit('open-search')"
            >
              <Search :size="14" aria-hidden="true" />
              <span>全局检索</span>
              <kbd class="wb-kbd" translate="no">Ctrl+K</kbd>
            </button>

            <button
              type="button"
              class="ed-icon-btn"
              :disabled="loading"
              aria-label="刷新工作台数据"
              title="刷新工作台数据"
              @click="handleRefresh"
            >
              <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </header>

    <section
      v-if="isCounselor"
      class="wb-section"
      aria-labelledby="tw-counselor-grades-heading"
    >
      <div class="wb-section-head">
        <h2 id="tw-counselor-grades-heading" class="wb-section-title">
          2024级 / 2025级 / 2026级 跨届督导概览
        </h2>
        <span class="wb-section-meta mono-meta tabular-nums">
          三届合计 {{ animGradesStudentTotal }} 人 · 待审 {{ animGradesPendingTotal }} 项 ·
          结余 {{ formatMoneyCompact(gradesTotals.fund_balance) }}
        </span>
      </div>

      <SkeletonLoader
        v-if="gradesLoading && gradesList.length === 0"
        variant="kpi-row"
        :count="3"
        label="正在加载三届年级督导概览"
      />

      <div v-else-if="gradesList.length > 0" class="tw-grades-grid" :aria-busy="switchingGrade">
        <button
          v-for="(grade, idx) in gradesList"
          :key="grade.class_id"
          type="button"
          class="tw-grade-card tw-stagger-item"
          :style="getStaggerStyle(idx, 20)"
          :class="{
            'is-active': Number(grade.class_id) === currentClassId,
            'has-pending': grade.pending_total > 0,
            'is-switching': switchingGrade && switchingTargetClassId === Number(grade.class_id),
          }"
          :aria-pressed="Number(grade.class_id) === currentClassId"
          :disabled="switchingGrade"
          :title="
            Number(grade.class_id) === currentClassId
              ? `当前正在查看 ${grade.grade_label} 督导视图`
              : `点击切换至 ${grade.grade_label} 督导视图`
          "
          @click="handleGradeStripClick(grade)"
        >
          <div class="wb-row-top">
            <div class="tw-grade-title-wrap">
              <span class="tw-grade-name tabular-nums">{{ grade.grade_label }}</span>
              <span class="tw-grade-count tabular-nums">{{ grade.student_count }}人</span>
            </div>
            <span
              class="wb-badge tabular-nums"
              :class="
                Number(grade.class_id) === currentClassId
                  ? 'is-solid-navy'
                  : grade.pending_total > 0
                    ? 'is-wine'
                    : 'is-jade'
              "
            >
              <template v-if="Number(grade.class_id) === currentClassId">当前查看</template>
              <template v-else>{{ grade.pending_total > 0 ? `待审 ${grade.pending_total} 项` : '已清零' }}</template>
            </span>
          </div>

          <div class="tw-grade-metrics">
            <div class="tw-grade-metric-cell">
              <span class="kpi-label">待审事项</span>
              <strong
                class="tw-gm-val tabular-nums"
                :class="{ 'is-accent': grade.pending_total > 0 }"
                :title="`待审 ${grade.pending_total} 项`"
              >
                待审 {{ grade.pending_total }} 项
              </strong>
            </div>
            <div class="tw-grade-metric-cell">
              <span class="kpi-label">未读通知</span>
              <strong
                class="tw-gm-val tabular-nums"
                :class="{ 'is-accent': grade.unread_required_notices > 0 }"
                :title="`${grade.unread_required_notices} 人次`"
              >
                {{ grade.unread_required_notices }} 人次
              </strong>
            </div>
            <div class="tw-grade-metric-cell">
              <span class="kpi-label">班费结余</span>
              <strong class="tw-gm-val tabular-nums" :title="formatMoney(grade.fund_balance)">
                {{ formatMoney(grade.fund_balance) }}
              </strong>
            </div>
          </div>

          <div class="tw-grade-foot">
            <span
              class="tw-grade-breakdown mono-meta tabular-nums"
              :title="`假条 ${grade.pending_leaves} · 报销 ${grade.pending_claims} · 预算 ${grade.pending_budgets} · 评优 ${grade.pending_candidates}`"
            >
              假条 {{ grade.pending_leaves }} · 报销 {{ grade.pending_claims }} · 预算 {{ grade.pending_budgets }} · 评优 {{ grade.pending_candidates }}
            </span>
            <span class="tw-grade-action">
              {{
                switchingGrade && switchingTargetClassId === Number(grade.class_id)
                  ? '切换中…'
                  : Number(grade.class_id) === currentClassId
                    ? '当前视图'
                    : '点击切换 →'
              }}
            </span>
          </div>
        </button>
      </div>

      <div v-else class="wb-empty-box tw-empty-dashed">
        暂无跨届年级督导概览数据，请点击右上角刷新重试
      </div>
    </section>

    <section v-else class="wb-panel is-navy tw-panel" aria-labelledby="tw-mentees-heading">
      <header class="wb-panel-head">
        <div class="wb-panel-heading">
          <div class="wb-panel-title-wrap">
            <GraduationCap :size="17" class="tw-mentees-icon" aria-hidden="true" />
            <h2 id="tw-mentees-heading" class="wb-panel-title tabular-nums">
              我的指导学生（跨 2024–2026 级共 {{ animTotalMentees }} 人）
            </h2>
            <span v-if="totalMenteePendingLeaves > 0" class="wb-badge is-wine tabular-nums">
              待批请假 {{ totalMenteePendingLeaves }} 单
            </span>
          </div>
          <p class="wb-panel-sub">
            点击学生行或「查看档案」可直达个人成长档案；可管理一对一约谈纪要或一键切届批复请假
          </p>
        </div>

        <div class="tw-mentees-head-controls">
          <button
            type="button"
            class="tw-mentor-manage-btn"
            title="打开学业导师约谈排期确认、指导纪要归档与主动邀约抽屉"
            @click="openMentorManager(null)"
          >
            <CalendarClock :size="14" aria-hidden="true" />
            <span>导师约谈与纪要管理</span>
            <span
              v-if="mentorConsultSummary.requested > 0"
              class="tw-mentor-pending-badge tabular-nums"
            >
              待确认 {{ mentorConsultSummary.requested }}
            </span>
          </button>

          <div
            v-if="menteesData.grade_breakdown.length > 0"
            class="wb-seg-group"
            role="group"
            aria-label="按年级筛选指导学生"
          >
            <button
              type="button"
              class="wb-seg-btn tabular-nums"
              :class="{ 'is-active': selectedMenteeGrade === 'ALL' }"
              :aria-pressed="selectedMenteeGrade === 'ALL'"
              @click="selectedMenteeGrade = 'ALL'"
            >
              全部 {{ menteesData.total_mentees }}人
            </button>
            <button
              v-for="g in menteesData.grade_breakdown"
              :key="g.class_id"
              type="button"
              class="wb-seg-btn tabular-nums"
              :class="{ 'is-active': Number(selectedMenteeGrade) === Number(g.class_id) }"
              :aria-pressed="Number(selectedMenteeGrade) === Number(g.class_id)"
              @click="selectedMenteeGrade = g.class_id"
            >
              {{ g.grade_year }}级 {{ g.count }}人
            </button>
          </div>
        </div>
      </header>

      <div v-if="menteesLoading && menteesData.mentees.length === 0" class="tw-panel-pad">
        <SkeletonLoader variant="table" :count="4" label="正在加载跨年级指导学生名册" />
      </div>

      <div v-else-if="filteredMentees.length > 0" class="ed-table-wrap tw-mentees-wrap">
        <table class="ed-table tw-mentees-table">
          <thead>
            <tr>
              <th scope="col">学生姓名 / 学号</th>
              <th scope="col">所属年级</th>
              <th scope="col">沧海宿舍</th>
              <th scope="col" class="num-col">出勤率</th>
              <th scope="col" class="num-col">待批请假</th>
              <th scope="col" class="num-col">未读通知</th>
              <th scope="col" class="num-col">未缴班费</th>
              <th scope="col" class="num-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(m, idx) in filteredMentees"
              :key="m.student_id"
              class="tw-mentee-row tw-row-stagger"
              :style="getStaggerStyle(idx, 24)"
              tabindex="0"
              :aria-label="`查看 ${m.student_name} 成长档案`"
              @click="handleOpenMenteeDossier(m)"
              @keydown="onMenteeRowKeydown($event, m)"
            >
              <td>
                <div class="tw-mentee-ident">
                  <span class="tw-mentee-name" :title="m.student_name">{{ m.student_name }}</span>
                  <span class="tw-mentee-no mono-meta tabular-nums" :title="m.student_no">
                    {{ m.student_no }}
                  </span>
                </div>
              </td>
              <td>
                <span
                  class="wb-badge tabular-nums"
                  :class="Number(m.class_id) === currentClassId ? 'is-navy' : 'is-muted'"
                >
                  {{ m.grade_year }}级
                </span>
              </td>
              <td class="tw-dorm-cell" :title="m.dorm_room || '沧海校区'">
                {{ m.dorm_room || '沧海校区' }}
              </td>
              <td class="num-col">
                <div class="tw-att-cell">
                  <span
                    class="tw-att-val tabular-nums"
                    :class="Number(m.attendance_rate) < 85 ? 'is-warn' : 'is-ok'"
                  >
                    {{ formatPercent(m.attendance_rate, 1, '100.0%') }}
                  </span>
                  <div class="tw-att-track" aria-hidden="true">
                    <div
                      class="tw-att-fill"
                      :class="Number(m.attendance_rate) < 85 ? 'is-warn' : 'is-ok'"
                      :style="{ width: `${clampNumber(m.attendance_rate ?? 100, 0, 100, 100)}%` }"
                    />
                  </div>
                </div>
              </td>
              <td class="num-col">
                <button
                  v-if="Number(m.pending_leave_cnt) > 0"
                  type="button"
                  class="tw-mentee-leave-btn tabular-nums"
                  :title="
                    Number(m.class_id) !== currentClassId
                      ? `切至 ${m.grade_year}级 并前往审批 ${m.student_name} 的待批请假`
                      : `前往审批 ${m.student_name} 的待批请假`
                  "
                  @click.stop="handleGoMenteeLeaves(m)"
                >
                  <span>{{ Number(m.pending_leave_cnt) }} 单</span>
                  <ArrowRight :size="11" aria-hidden="true" />
                </button>
                <span v-else class="wb-badge is-muted tabular-nums">
                  0 单
                </span>
              </td>
              <td class="num-col">
                <span
                  class="wb-badge tabular-nums"
                  :class="Number(m.unread_required_notice_cnt) > 0 ? 'is-wine' : 'is-muted'"
                >
                  {{ Number(m.unread_required_notice_cnt ?? 0) }} 条
                </span>
              </td>
              <td class="num-col">
                <span
                  class="wb-badge tabular-nums"
                  :class="Number(m.unpaid_fee_cnt) > 0 ? 'is-wine' : 'is-muted'"
                >
                  {{ Number(m.unpaid_fee_cnt ?? 0) }} 笔
                </span>
              </td>
              <td class="num-col">
                <div class="tw-mentee-actions">
                  <button
                    type="button"
                    class="wb-row-action is-mentor"
                    :title="`管理 ${m.student_name} 的学业导师约谈与指导纪要`"
                    @click.stop="openMentorManager(m.student_id)"
                  >
                    约谈 / 纪要
                  </button>
                  <button
                    v-if="Number(m.pending_leave_cnt) > 0"
                    type="button"
                    class="wb-row-action is-leave"
                    :title="
                      Number(m.class_id) !== currentClassId
                        ? `切至 ${m.grade_year}级 并前往批复请假`
                        : '前往批复该生待批请假'
                    "
                    @click.stop="handleGoMenteeLeaves(m)"
                  >
                    批请假
                  </button>
                  <button
                    type="button"
                    class="wb-row-action"
                    :title="
                      Number(m.class_id) !== currentClassId
                        ? `切至 ${m.grade_year}级 并查看 ${m.student_name} 成长档案`
                        : `查看 ${m.student_name} 成长档案`
                    "
                    @click.stop="handleOpenMenteeDossier(m)"
                  >
                    查看档案
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-else class="wb-empty-box">当前名下暂无跨年级学业指导学生记录</div>
    </section>

    <div v-if="(loading && !hasOverviewData) || switchingGrade" class="wb-skeleton-stack">
      <SkeletonLoader variant="kpi-row" :count="4" label="正在加载当前年级督导数据" />
    </div>

    <template v-else>
      <section class="wb-section" aria-labelledby="tw-approval-heading">
        <div class="wb-section-head">
          <h2 id="tw-approval-heading" class="wb-section-title">待您审批与把关事项</h2>
          <span class="wb-section-meta mono-meta tabular-nums">
            {{ classNameLabel }} · 请假与经费审批
          </span>
        </div>

        <div class="tw-approval-grid">
          <button
            v-for="(card, idx) in approvalCards"
            :key="card.key"
            type="button"
            class="tw-approval-card tw-stagger-item"
            :class="card.count > 0 ? 'is-pending' : 'is-clear'"
            :style="getStaggerStyle(idx, 24)"
            @click="emit('navigate', card.target)"
          >
            <div class="wb-row-top">
              <span class="tw-ac-title">
                <component :is="card.icon" :size="15" class="tw-ac-icon" aria-hidden="true" />
                <span>{{ card.title }}</span>
              </span>
              <span class="wb-badge" :class="card.count > 0 ? 'is-wine' : 'is-jade'">
                {{ card.count > 0 ? '待把关' : '已清零' }}
              </span>
            </div>

            <div class="tw-ac-metric">
              <strong class="tw-ac-count tabular-nums">{{ card.displayCount }}</strong>
              <span class="tw-ac-unit">{{ card.count > 0 ? card.unit : card.clearText }}</span>
            </div>

            <div class="tw-ac-foot">
              <span class="tw-ac-cta">{{ card.cta }} →</span>
            </div>
          </button>
        </div>
      </section>

      <section class="wb-split-grid" aria-label="班级经费与治理态势快照">
        <article class="wb-panel tw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-heading">
              <h2 class="wb-panel-title">本班经费专户与预算执行</h2>
              <p class="wb-panel-sub" :title="fundAccountSubtitle">
                {{ fundAccountSubtitle }}
              </p>
            </div>

            <button type="button" class="wb-panel-link" @click="emit('navigate', 'finance')">
              <span>经费台账</span>
              <ArrowRight :size="13" aria-hidden="true" />
            </button>
          </header>

          <div class="tw-panel-body">
            <div class="tw-kpi-strip">
              <div class="tw-kpi-cell">
                <span class="kpi-label">专户实时结余</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :class="{ 'is-warning': isLowBalance }"
                  :title="formatMoney(fundAccount.current_balance ?? 0)"
                >
                  {{ formatMoney(animFundBalance) }}
                </strong>
              </div>
              <div class="tw-kpi-cell">
                <span class="kpi-label">累计实收</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :title="formatMoney(fundAccount.total_income ?? 0)"
                >
                  {{ formatMoney(animFundIncome) }}
                </strong>
              </div>
              <div class="tw-kpi-cell">
                <span class="kpi-label">累计核销支出</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :title="formatMoney(fundAccount.total_expense ?? 0)"
                >
                  {{ formatMoney(animFundExpense) }}
                </strong>
              </div>
            </div>

            <div class="tw-list-block">
              <div class="wb-row-top">
                <span class="tw-list-label">专项预算执行进度</span>
                <span class="wb-section-meta mono-meta tabular-nums">
                  {{
                    budgetExecutionList.length > topBudgets.length
                      ? `前 ${topBudgets.length} / 共 ${budgetExecutionList.length} 项`
                      : `共 ${budgetExecutionList.length} 项`
                  }}
                </span>
              </div>

              <div v-if="topBudgets.length > 0" class="tw-card-list">
                <div
                  v-for="(b, idx) in topBudgets"
                  :key="b.id"
                  class="tw-item-box tw-stagger-item"
                  :style="getStaggerStyle(idx, 64)"
                >
                  <div class="wb-row-top tw-budget-row-top">
                    <div class="wb-row-title-wrap tw-budget-title-wrap">
                      <span class="wb-row-title" :title="b.title">{{ b.title }}</span>
                      <span class="wb-badge" :class="b.isPending ? 'is-wine' : 'is-muted'">
                        {{ b.statusLabel }}
                      </span>
                    </div>
                    <span class="tw-item-nums mono-meta tabular-nums">
                      {{ formatMoneyCompact(b.used) }} / {{ formatMoneyCompact(b.planned) }} ({{ b.pct }}%)
                    </span>
                  </div>
                  <div class="wb-progress-track" aria-hidden="true">
                    <div
                      class="wb-progress-fill tw-progress-fill"
                      :class="{ 'is-wine': b.pct >= 90 }"
                      :style="{ width: `${b.pct}%`, '--bar-delay': `${idx * 65}ms` }"
                    />
                  </div>
                </div>
              </div>

              <div v-else class="wb-empty-box tw-empty-dashed">当前班级暂未立项专项活动预算</div>
            </div>
          </div>
        </article>

        <article class="wb-panel tw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-heading">
              <h2 class="wb-panel-title">近期活动考勤与通知签收</h2>
              <p class="wb-panel-sub">
                必读通知 {{ Number(governanceSummary.mandatory_notice_count ?? 0) }} 条 ·
                进行中评优 {{ Number(governanceSummary.active_poll_count ?? 0) }} 项
              </p>
            </div>

            <div class="tw-quick-links">
              <button type="button" class="wb-panel-link" @click="emit('navigate', 'notices')">
                <Bell :size="13" aria-hidden="true" />
                <span>查看通知</span>
              </button>
              <button type="button" class="wb-panel-link" @click="emit('navigate', 'announcements')">
                <Megaphone :size="13" aria-hidden="true" />
                <span>公告与总结</span>
              </button>
            </div>
          </header>

          <div class="tw-panel-body">
            <div class="tw-kpi-strip">
              <div class="tw-kpi-cell">
                <span class="kpi-label">活动平均出勤率</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :title="formatPercent(activityStats.avg_attendance_rate, 1, '0.0%')"
                >
                  {{ formatPercent(animAvgAttendance, 1, '0.0%') }}
                </strong>
              </div>
              <div class="tw-kpi-cell">
                <span class="kpi-label">必读通知签收率</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :title="formatPercent(governanceSummary.notice_confirm_rate_pct, 1, '100.0%')"
                >
                  {{ formatPercent(animNoticeConfirmRate, 1, '100.0%') }}
                </strong>
              </div>
              <div class="tw-kpi-cell">
                <span class="kpi-label">待补签回执</span>
                <strong
                  class="tw-kpi-value tabular-nums"
                  :class="{ 'is-warning': Number(governanceSummary.unread_receipt_slots ?? 0) > 0 }"
                  :title="`${Number(governanceSummary.unread_receipt_slots ?? 0)} 人次`"
                >
                  {{ animUnreadReceipts }} 人次
                </strong>
              </div>
            </div>

            <div class="tw-list-block">
              <div class="wb-row-top">
                <span class="tw-list-label">近期活动报名与出勤</span>
                <button
                  type="button"
                  class="tw-inline-text-btn"
                  @click="emit('navigate', 'activities')"
                >
                  查看全部活动 →
                </button>
              </div>

              <div v-if="recentActivities.length > 0" class="tw-card-list">
                <button
                  v-for="(act, idx) in recentActivities"
                  :key="act.id"
                  type="button"
                  class="tw-item-box is-clickable tw-stagger-item"
                  :style="getStaggerStyle(idx, 80)"
                  @click="emit('navigate', 'activities')"
                >
                  <div class="wb-row-top">
                    <div class="wb-row-title-wrap">
                      <Calendar :size="13" class="tw-act-icon" aria-hidden="true" />
                      <span class="wb-row-title" :title="act.title">{{ act.title }}</span>
                    </div>
                    <span class="wb-badge" :class="act.isEnded ? 'is-muted' : 'is-jade'">
                      {{ act.statusLabel }}
                    </span>
                  </div>

                  <div class="wb-row-meta wb-meta-inline">
                    <span
                      class="tw-act-meta"
                      :title="`${act.dateLabel} · ${act.location}`"
                    >
                      {{ act.dateLabel }} · {{ act.location }}
                    </span>
                    <span class="tw-item-nums mono-meta tabular-nums">
                      {{ act.current }}/{{ act.max }} 人 ({{ act.pct }}%)
                    </span>
                  </div>

                  <div class="wb-progress-track" aria-hidden="true">
                    <div
                      class="wb-progress-fill tw-progress-fill"
                      :class="{ 'is-jade': act.isEnded }"
                      :style="{ width: `${act.pct}%`, '--bar-delay': `${idx * 65}ms` }"
                    />
                  </div>
                </button>
              </div>

              <div v-else class="wb-empty-box tw-empty-dashed">近期暂无开放报名或待考勤活动</div>
            </div>
          </div>
        </article>
      </section>
    </template>

    <div id="teacher-roster-anchor" ref="rosterAnchorRef" class="wb-slot-anchor">
      <slot name="roster" />
    </div>

    <div id="teacher-calendar-anchor" class="wb-slot-anchor">
      <slot name="calendar" />
    </div>

    <MentorGuidanceDrawer
      v-model="mentorDrawerOpen"
      :mode="mentorDrawerMode"
      :initial-student-id="mentorDrawerStudentId"
      @updated="handleMentorDrawerUpdated"
    />
  </div>
</template>

<style scoped>
.tw-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

@keyframes twRowFadeIn {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.tw-row-stagger {
  animation: twRowFadeIn 260ms var(--ease-out-expo) backwards;
}

.tw-panel {
  position: relative;
  transition:
    transform 220ms var(--ease-out-expo),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.tw-panel::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--tech-blue) 0%,
    var(--tech-blue-bright) 56%,
    var(--brass-bright) 100%
  );
  transition:
    transform 340ms var(--ease-out-expo),
    opacity 220ms var(--ease-out-expo);
}

.tw-panel:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.tw-panel:hover::before {
  opacity: 0.92;
  transform: scaleX(1);
}

.wb-chip,
.wb-search-trigger--compact,
.wb-seg-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.wb-row-top,
.wb-meta-inline,
.wb-panel-heading {
  min-width: 0;
}

.wb-row-title-wrap {
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.wb-row-title {
  min-width: 0;
  max-width: 100%;
}

.tw-hero-card {
  position: relative;
  overflow: hidden;
  isolation: isolate;
}

.tw-hero-card::after {
  display: none;
}

.tw-hero-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    340px circle at var(--mx, 50%) var(--my, 50%),
    var(--spotlight-warm) 0%,
    var(--spotlight-wine) 36%,
    transparent 68%
  );
}

.tw-header-main {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px 28px;
  flex-wrap: wrap;
}

.tw-identity-col {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  max-width: 100%;
  flex: 1 1 460px;
}

.tw-identity-col > .wb-chip-group {
  flex: 0 0 auto;
}

.tw-hero-sub {
  margin: 0;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-secondary);
  line-height: 1.45;
}

.tw-overdue-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 26px;
  padding: 2px 10px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  color: var(--danger);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-out-quart),
    color 150ms var(--ease-out-quart),
    border-color 150ms var(--ease-out-quart);
}

.tw-overdue-pill:hover {
  background-color: var(--danger);
  border-color: var(--danger);
  color: var(--ink-on-brand);
}

.tw-coverage-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-out-quart),
    border-color 150ms var(--ease-out-quart),
    color 150ms var(--ease-out-quart),
    box-shadow 180ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.tw-coverage-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1.5px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(90deg, var(--brass-bright) 0%, var(--ink-on-brand) 100%);
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.tw-coverage-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
  transform: translateY(-1.5px);
  box-shadow: var(--shadow-inset-brand), var(--shadow-navy-glow);
}

.tw-coverage-btn:hover::before,
.tw-coverage-btn:focus-visible::before {
  opacity: 0.9;
  transform: scaleX(1);
}

.tw-coverage-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.tw-mentees-head-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.tw-mentor-manage-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  background-color: var(--tech-blue);
  border: 1px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
  color: var(--ink-on-brand);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    box-shadow 200ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.tw-mentor-manage-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1.5px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--brass-bright) 0%,
    var(--ink-on-brand) 60%,
    var(--brass-bright) 100%
  );
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.tw-mentor-manage-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  transform: translateY(-1.5px);
  box-shadow: var(--shadow-inset-brand), var(--shadow-brand-glow);
}

.tw-mentor-manage-btn:hover::before,
.tw-mentor-manage-btn:focus-visible::before {
  opacity: 0.9;
  transform: scaleX(1);
}

.tw-mentor-manage-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.tw-mentor-pending-badge {
  padding: 1px 6px;
  background-color: color-mix(in srgb, var(--ink-on-brand) 16%, transparent);
  border: 1px solid var(--border-luminous-dark);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-on-brand);
}

.wb-row-action.is-mentor {
  border-color: var(--tech-blue-border);
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
}

.wb-row-action.is-mentor:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.tw-greeting-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 12px;
}

.tw-mentee-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 26px;
  padding: 2px 10px;
  font-size: 12.5px;
  font-weight: 600;
  background-color: var(--surface-card);
  border: 1px solid var(--accent-border);
  color: var(--accent);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-out-quart),
    border-color 150ms var(--ease-out-quart);
}

.tw-mentee-chip:hover {
  background-color: var(--accent-soft);
  border-color: var(--accent);
}

.tw-chip-arrow {
  transition: transform 150ms var(--ease-out-quart);
}

.tw-mentee-chip:hover .tw-chip-arrow {
  transform: translateX(2px);
}

.tw-controls-col {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  flex-shrink: 0;
}

.tw-cohort-switcher {
  display: inline-flex;
  align-items: center;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}

.tw-cohort-pill {
  height: 34px;
  padding: 0 14px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  border-right: 1px solid var(--border-subtle);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-out-quart),
    color 150ms var(--ease-out-quart);
}

.tw-cohort-pill:last-child { border-right: none; }

.tw-cohort-pill:hover:not(.is-active):not(:disabled) {
  background-color: var(--surface-hover);
  color: var(--ink-primary);
}

.tw-cohort-pill.is-active {
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.tw-cohort-pill.is-switching {
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
}

.tw-cohort-pill:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.tw-action-tools,
.tw-quick-links {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.tw-grades-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.tw-grade-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 18px 16px;
  min-width: 0;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  text-align: left;
  cursor: pointer;
  transition:
    transform 220ms var(--ease-editorial),
    border-color 200ms var(--ease-editorial),
    background-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.tw-grade-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 42%,
    var(--brass) 100%
  );
  transition:
    transform 320ms var(--ease-out-expo),
    opacity 200ms var(--ease-out-expo);
}

.tw-grade-card.has-pending { border-top-color: var(--accent); }

.tw-grade-card.is-active {
  transform: translateY(-1px);
  border-color: var(--border-brand-wine);
  border-top-color: transparent;
  background-color: var(--surface-elevated);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
  cursor: default;
}

.tw-grade-card.is-active::before {
  opacity: 1;
  transform: scaleX(1);
}

.tw-grade-card:hover:not(.is-active):not(:disabled) {
  transform: translateY(-2px);
  background-color: var(--surface-elevated);
  border-color: var(--border-brand-navy);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.tw-grade-card:hover:not(.is-active):not(:disabled)::before {
  opacity: 0.6;
  transform: scaleX(1);
}

.tw-grade-card:active:not(.is-active):not(:disabled) {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.tw-grade-card.is-switching {
  border-color: var(--tech-blue);
  opacity: 0.92;
}

.tw-grade-card:disabled {
  opacity: 0.72;
  cursor: not-allowed;
}

.tw-grade-title-wrap {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  max-width: 100%;
}

.tw-grade-name {
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-grade-count {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-grade-metrics,
.tw-kpi-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-canvas);
}

.tw-grade-card.is-active .tw-grade-metrics {
  background-color: var(--surface-card);
}

.tw-grade-metric-cell,
.tw-kpi-cell {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 12px;
  border-right: 1px solid var(--border-subtle);
  min-width: 0;
}

.tw-grade-metric-cell .kpi-label,
.tw-kpi-cell .kpi-label {
  white-space: nowrap;
}

.tw-grade-metric-cell:last-child,
.tw-kpi-cell:last-child {
  border-right: none;
}

.tw-gm-val,
.tw-kpi-value {
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
  min-width: 0;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tw-kpi-value { font-size: 19px; }
.tw-gm-val.is-accent,
.tw-kpi-value.is-warning { color: var(--accent); }

.tw-grade-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.tw-grade-breakdown {
  font-size: 11.5px;
  color: var(--ink-muted);
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tw-grade-action {
  display: inline-block;
  font-size: 12px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    transform 200ms var(--ease-editorial),
    color 180ms var(--ease-editorial);
}

.tw-grade-card.is-active .tw-grade-action {
  color: var(--accent);
}

.tw-grade-card:hover:not(.is-active):not(:disabled) .tw-grade-action {
  transform: translateX(3px);
  color: var(--accent);
}

.tw-mentees-icon,
.tw-act-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
}

.tw-panel-pad {
  padding: 16px 22px;
}

.tw-mentees-wrap {
  max-height: 440px;
  overflow: auto;
}

.tw-mentees-table {
  font-size: 13.5px;
  min-width: 720px;
}

.tw-mentees-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 11px 14px;
  background-color: var(--bg-subtle);
  border-top: none;
  box-shadow: inset 0 -1px 0 var(--border-default);
  white-space: nowrap;
}

.tw-mentees-table tbody td {
  padding: 11px 14px;
  white-space: nowrap;
  transition: background-color 160ms var(--ease-editorial);
}

.tw-mentees-table tbody tr:hover td {
  background-color: var(--surface-hover);
}

.tw-mentee-row {
  cursor: pointer;
}

.tw-mentee-row:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: -2px;
}

.tw-mentees-table tbody tr:hover .wb-row-action:not(.is-leave) {
  border-color: var(--tech-blue-border);
  color: var(--tech-blue);
}

.tw-mentee-leave-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  min-height: 22px;
  padding: 1px 7px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.tw-mentee-leave-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--ink-on-brand);
}

.tw-mentee-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}

.wb-row-action.is-leave {
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
}

.wb-row-action.is-leave:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--ink-on-brand);
}

.tw-mentee-ident {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: nowrap;
  min-width: 0;
  max-width: 100%;
}

.tw-mentee-name {
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-mentee-no {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-dorm-cell {
  color: var(--ink-secondary);
  font-size: 13px;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tw-att-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  min-width: 68px;
}

.tw-att-val {
  font-weight: 700;
  line-height: 1.15;
  white-space: nowrap;
  flex-shrink: 0;
}
.tw-att-val.is-ok { color: var(--jade); }
.tw-att-val.is-warn { color: var(--accent); }

.tw-att-track {
  width: 64px;
  height: 3px;
  background-color: var(--bg-muted);
  overflow: hidden;
}

.tw-att-fill {
  height: 100%;
  transform-origin: left center;
  animation: tw-bar-stretch 560ms var(--ease-out-expo) both;
  transition:
    width 500ms var(--ease-out-expo),
    background-color 200ms var(--ease-editorial);
}

.tw-att-fill.is-ok { background-color: var(--jade); }
.tw-att-fill.is-warn { background-color: var(--accent); }

.tw-approval-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.tw-approval-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  min-width: 0;
  padding: 18px 18px 16px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--jade);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  text-align: left;
  cursor: pointer;
  transition:
    transform 200ms var(--ease-out-expo),
    border-color 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo);
}

.tw-approval-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--jade) 0%,
    var(--jade-bright) 60%,
    var(--brass-bright) 100%
  );
  transition:
    transform 300ms var(--ease-out-expo),
    opacity 200ms var(--ease-out-expo);
}

.tw-approval-card.is-pending { border-top-color: var(--accent); }

.tw-approval-card.is-pending::before {
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 54%,
    var(--brass-bright) 100%
  );
}

.tw-approval-card:hover,
.tw-approval-card:focus-visible {
  transform: translateY(-2px);
  background-color: var(--surface-elevated);
  border-color: var(--border-hover-paper);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.tw-approval-card.is-pending:hover,
.tw-approval-card.is-pending:focus-visible {
  border-color: var(--border-shimmer-wine);
  border-top-color: var(--accent);
}

.tw-approval-card:hover::before,
.tw-approval-card:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.tw-approval-card:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.tw-approval-card:hover .tw-ac-cta {
  transform: translateX(3px);
}

.tw-ac-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-primary);
  min-width: 0;
  max-width: 100%;
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-ac-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
}

.tw-approval-card.is-pending .tw-ac-icon { color: var(--accent); }

.tw-ac-metric {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.tw-ac-count {
  font-family: var(--font-display);
  font-size: 32px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink-primary);
}

.tw-approval-card.is-pending .tw-ac-count { color: var(--accent); }

.tw-ac-unit {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-ac-foot {
  padding-top: 10px;
  border-top: 1px solid var(--border-subtle);
}

.tw-ac-cta {
  display: inline-block;
  font-size: 13px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  transition: transform 180ms var(--ease-editorial);
}

.tw-approval-card.is-pending .tw-ac-cta { color: var(--accent); }

.tw-panel-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px 22px 20px;
  flex: 1 1 auto;
  min-width: 0;
}

.tw-list-block,
.tw-card-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.tw-list-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-inline-text-btn {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}

.tw-inline-text-btn:hover {
  color: var(--accent);
  text-decoration: underline;
}

.tw-item-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 11px 13px;
  border: 1px solid var(--border-subtle);
  background-color: var(--surface-card);
  text-align: left;
}

.tw-item-box.is-clickable {
  position: relative;
  cursor: pointer;
  transition:
    transform 180ms var(--ease-out-expo),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 200ms var(--ease-out-expo);
}

.tw-item-box.is-clickable::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1.5px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(90deg, var(--tech-blue) 0%, var(--brass-bright) 100%);
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.tw-item-box.is-clickable:hover {
  transform: translateY(-1px);
  background-color: var(--surface-elevated);
  border-color: var(--border-shimmer-navy);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.tw-item-box.is-clickable:hover::before {
  opacity: 0.9;
  transform: scaleX(1);
}

.tw-item-box.is-clickable:active {
  transform: translateY(0) scale(0.99);
  box-shadow: var(--shadow-inset-press);
}

.tw-act-meta {
  flex: 1 1 0%;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tw-item-nums {
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tw-empty-dashed {
  background-color: var(--bg-canvas);
  border: 1px dashed var(--border-default);
}

.tw-progress-fill {
  transform-origin: left center;
  animation: tw-bar-stretch 600ms var(--ease-out-expo) var(--bar-delay, 0ms) both;
  transition:
    width 540ms var(--ease-out-expo),
    background-color 220ms var(--ease-editorial);
}

@keyframes tw-bar-stretch {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

@media (max-width: 1180px) {
  .tw-mentees-table thead th,
  .tw-mentees-table tbody td {
    padding: 10px 7px;
  }

  .tw-mentee-actions {
    gap: 5px;
  }

  .tw-mentee-actions .wb-row-action {
    padding: 0 8px;
  }
}

@media (max-width: 1120px) {
  .tw-controls-col {
    align-items: flex-start;
    width: 100%;
  }

  .tw-approval-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .tw-grades-grid {
    grid-template-columns: 1fr;
  }

  .tw-kpi-value {
    font-size: 17px;
  }
}

@media (max-width: 640px) {
  .tw-panel-body {
    padding: 16px;
  }

  .tw-approval-grid,
  .tw-kpi-strip,
  .tw-grade-metrics {
    grid-template-columns: 1fr;
  }

  .tw-kpi-cell,
  .tw-grade-metric-cell {
    border-right: none;
    border-bottom: 1px solid var(--border-subtle);
  }

  .tw-kpi-cell:last-child,
  .tw-grade-metric-cell:last-child {
    border-bottom: none;
  }
}

@media (max-width: 560px) {
  .tw-budget-row-top {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 6px 10px;
  }

  .tw-budget-title-wrap {
    display: contents;
  }

  .tw-budget-title-wrap > .wb-row-title {
    grid-column: 1 / -1;
    width: 100%;
    white-space: normal;
    overflow: visible;
    text-overflow: unset;
    line-height: 1.4;
  }

  .tw-budget-title-wrap > .wb-badge {
    grid-column: 1;
    justify-self: start;
  }

  .tw-budget-row-top > .tw-item-nums {
    grid-column: 2;
    justify-self: end;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tw-hero-spotlight {
    display: none;
  }

  .tw-stagger-item,
  .tw-row-stagger {
    animation: none;
  }

  .tw-panel,
  .tw-panel::before,
  .tw-overdue-pill,
  .tw-coverage-btn,
  .tw-coverage-btn::before,
  .tw-mentor-manage-btn,
  .tw-mentor-manage-btn::before,
  .tw-mentee-chip,
  .tw-chip-arrow,
  .tw-cohort-pill,
  .tw-approval-card,
  .tw-approval-card::before,
  .tw-ac-cta,
  .tw-grade-card,
  .tw-grade-card::before,
  .tw-grade-action,
  .tw-mentees-table tbody td,
  .tw-mentee-leave-btn,
  .tw-att-fill,
  .tw-progress-fill,
  .tw-item-box.is-clickable,
  .tw-item-box.is-clickable::before {
    transition: none;
    animation: none;
  }

  .tw-panel:hover,
  .tw-coverage-btn:hover,
  .tw-coverage-btn:active,
  .tw-mentor-manage-btn:hover,
  .tw-mentor-manage-btn:active,
  .tw-grade-card.is-active,
  .tw-grade-card:hover:not(.is-active):not(:disabled),
  .tw-grade-card:active:not(.is-active):not(:disabled),
  .tw-grade-card:hover:not(.is-active):not(:disabled) .tw-grade-action,
  .tw-approval-card:hover,
  .tw-approval-card:focus-visible,
  .tw-approval-card:active,
  .tw-approval-card:hover .tw-ac-cta,
  .tw-mentee-chip:hover .tw-chip-arrow,
  .tw-item-box.is-clickable:hover,
  .tw-item-box.is-clickable:active {
    transform: none;
  }
}
</style>
