<script setup>
import { computed, ref, watch, nextTick, onMounted, onBeforeUnmount, useId } from 'vue'
import {
  RefreshCw,
  Search,
  ArrowRight,
  ArrowUpRight,
  Calendar,
  CalendarClock,
  Bell,
  FileText,
  Wallet,
  Award,
  MapPin,
  Clock,
  CheckCircle2,
  UserCheck,
  ShieldCheck,
  Mail,
  Phone,
  AlertTriangle,
} from 'lucide-vue-next'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import MentorGuidanceDrawer from '../mentoring/MentorGuidanceDrawer.vue'
import { getMentorConsultations } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { useCountUp, getCappedStaggerMs, prefersReducedMotion } from '../../composables/useMotion'
import { useDraftingSpotlight } from '../../composables/useDraftingSpotlight'
import {
  clampNumber,
  formatDateTime,
  formatMentorLabel,
  formatMoneyCompact,
  formatNumber,
  formatPercent,
} from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'
import './workbench-shared.css'

const props = defineProps({
  overview: { type: Object, default: () => ({}) },
  workspace: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['navigate', 'open-search', 'open-my-dossier', 'refresh'])

const heroCardRef = ref(null)
useDraftingSpotlight(heroCardRef, { damping: 0.16, activeOpacity: 0.65 })

const isContentReady = computed(() => !(props.loading && !props.overview?.class_info))
const ringGradId = useId()

const ov = computed(() => props.overview || {})
const ws = computed(() => props.workspace || {})
const userSource = computed(() => props.currentUser || ov.value.viewer || ws.value.user || null)

const { resolvedUser, myAccountNo, myDisplayName } = useCurrentUser(userSource)

const myRecord = computed(() => {
  if (ov.value.my_affairs_record && typeof ov.value.my_affairs_record === 'object') {
    return ov.value.my_affairs_record
  }
  const list = Array.isArray(ov.value.cohort_engagement_matrix)
    ? ov.value.cohort_engagement_matrix
    : []
  const sid = resolvedUser.value?.student_id
  const acc = String(myAccountNo.value || '').trim().toLowerCase()
  return (
    list.find((row) => {
      if (sid != null && String(row.student_id) === String(sid)) return true
      if (acc && String(row.student_no || '').trim().toLowerCase() === acc) return true
      return false
    }) || {}
  )
})

const classNameLabel = computed(() =>
  formatJointClassName(ov.value.class_info?.class_name || ws.value.class_info?.class_name),
)

const studentChipLabel = computed(() => `${classNameLabel.value} · 学生`)

const mentorInfo = computed(() => {
  const mm = ov.value.my_mentor || {}
  const sp = ov.value.student_profile || {}
  const ms = ov.value.my_summary || {}
  const ci = ov.value.class_info || ws.value.class_info || {}

  const name = formatMentorLabel(
    mm.mentor_name ||
      sp.mentor_name ||
      ms.mentor_name ||
      resolvedUser.value?.mentor_name ||
      ws.value.mentor_name ||
      ws.value.user?.mentor_name ||
      myRecord.value?.mentor_name,
  )

  const title = String(
    mm.mentor_title ||
      sp.mentor_title ||
      ms.mentor_title ||
      resolvedUser.value?.mentor_title ||
      (name !== '待分配' ? '学业导师' : ''),
  ).trim()

  const office = String(
    mm.mentor_office ||
      mm.office_room ||
      sp.mentor_office ||
      ms.mentor_office ||
      resolvedUser.value?.mentor_office ||
      '',
  ).trim()

  const email = String(mm.mentor_email || sp.mentor_email || ms.mentor_email || mm.email || '').trim()
  const phone = String(mm.mentor_phone || sp.mentor_phone || ms.mentor_phone || mm.phone || '').trim()
  const remark = String(
    mm.mentor_remark || sp.mentor_remark || ms.mentor_remark || myRecord.value?.mentor_remark || '',
  ).trim()

  const cName =
    String(
      mm.counselor_name ||
        sp.counselor_name ||
        ms.counselor_name ||
        ci.counselor_name ||
        resolvedUser.value?.counselor_name ||
        '陆承安',
    ).trim() || '陆承安'

  const cOffice =
    String(
      mm.counselor_office ||
        mm.counselor_office_room ||
        sp.counselor_office ||
        ms.counselor_office ||
        ci.counselor_office ||
        '',
    ).trim() || '沧海校区致真楼1002学生工作办公室'

  const cEmail = String(mm.counselor_email || sp.counselor_email || ms.counselor_email || '').trim()
  const cPhone = String(mm.counselor_phone || sp.counselor_phone || ms.counselor_phone || '').trim()

  return {
    mentorName: name,
    mentorTitle: title,
    mentorOffice: office || '办公地点待完善',
    mentorEmail: email,
    mentorPhone: phone,
    mentorRemark: remark,
    counselorName: cName,
    counselorOffice: cOffice,
    counselorEmail: cEmail,
    counselorPhone: cPhone,
  }
})

const greetingHeading = computed(() => {
  const hour = new Date().getHours()
  const period = hour < 6 ? '夜深了' : hour < 12 ? '上午好' : hour < 18 ? '下午好' : '晚上好'
  const raw = String(myDisplayName.value || '').trim() || '同学'
  const clean = raw.replace(/同学$/u, '').trim() || raw
  return `${period}，${clean}`
})

const pendingBreakdown = computed(() => ws.value.pending_breakdown || {})
const governanceSummary = computed(() => ov.value.governance_summary || {})
const activityStats = computed(() => ov.value.activity_stats || {})

const unreadNoticeList = computed(() =>
  Array.isArray(ws.value.unread_mandatory_notices) ? ws.value.unread_mandatory_notices : [],
)

const unreadNoticeCount = computed(() => {
  if (ws.value.unread_mandatory_notice_count != null) {
    return Number(ws.value.unread_mandatory_notice_count) || 0
  }
  if (unreadNoticeList.value.length > 0) return unreadNoticeList.value.length
  const total = Number(myRecord.value?.mandatory_notice_total ?? 0)
  const read = Number(myRecord.value?.mandatory_notice_read ?? 0)
  return Math.max(0, total - read)
})

const unpaidBatchList = computed(() =>
  Array.isArray(ws.value.unpaid_fee_batches) ? ws.value.unpaid_fee_batches : [],
)

const unpaidFeeCount = computed(() => {
  if (ws.value.unpaid_fee_batch_count != null) {
    return Number(ws.value.unpaid_fee_batch_count) || 0
  }
  if (unpaidBatchList.value.length > 0) return unpaidBatchList.value.length
  return Number(myRecord.value?.unpaid_fee_count ?? 0) || 0
})

const unpaidFeeTotal = computed(() => {
  if (ws.value.unpaid_fee_total_amount != null) {
    return Number(ws.value.unpaid_fee_total_amount) || 0
  }
  return unpaidBatchList.value.reduce((sum, b) => sum + Number(b.amount_per_student || 0), 0)
})

const unreportedLeaveCount = computed(() => Number(pendingBreakdown.value.my_unreported_leaves ?? 0) || 0)

const overdueUnreportedLeaves = computed(() => {
  const candidates = [
    ws.value.overdue_unreported_leaves,
    pendingBreakdown.value.overdue_unreported_leaves,
    ov.value.overdue_unreported_leaves,
    ov.value.pending_breakdown?.overdue_unreported_leaves,
    resolvedUser.value?.overdue_unreported_leaves,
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
const mentorDrawerInitialTab = ref('book')
const mentorConsultSummary = ref({
  total: 0,
  requested: 0,
  confirmed: 0,
  completed: 0,
})
let mentorLoadSeq = 0

const activeMentorConsultCount = computed(
  () => mentorConsultSummary.value.requested + mentorConsultSummary.value.confirmed,
)

const mentorConsultBadgeText = computed(() => {
  const req = mentorConsultSummary.value.requested
  const conf = mentorConsultSummary.value.confirmed
  if (req > 0 && conf > 0) return `待办 ${req + conf}`
  if (conf > 0) return `已确认 ${conf}`
  if (req > 0) return `待确认 ${req}`
  return ''
})

const mentorConsultTitle = computed(() => {
  const req = mentorConsultSummary.value.requested
  const conf = mentorConsultSummary.value.confirmed
  const base = '预约学业导师一对一约谈或查看历史指导纪要'
  if (req > 0 && conf > 0) return `${base}（待确认 ${req} · 已确认 ${conf}）`
  if (conf > 0) return `${base}（已确认 ${conf}）`
  if (req > 0) return `${base}（待确认 ${req}）`
  return base
})

async function loadMentorConsultSummary() {
  const seq = ++mentorLoadSeq
  try {
    const res = await getMentorConsultations({ limit: 20 })
    if (seq !== mentorLoadSeq) return
    mentorConsultSummary.value = {
      total: Number(res?.summary?.total ?? 0),
      requested: Number(res?.summary?.requested ?? 0),
      confirmed: Number(res?.summary?.confirmed ?? 0),
      completed: Number(res?.summary?.completed ?? 0),
    }
  } catch {
    if (seq !== mentorLoadSeq) return
    mentorConsultSummary.value = { total: 0, requested: 0, confirmed: 0, completed: 0 }
  }
}

function openMentorDrawer(tab = '') {
  mentorDrawerInitialTab.value = tab || (activeMentorConsultCount.value > 0 ? 'records' : 'book')
  mentorDrawerOpen.value = true
}

function handleMentorUpdated() {
  loadMentorConsultSummary()
}

const pendingLeaveCount = computed(() => {
  const pending = Number(pendingBreakdown.value.my_pending_leaves ?? myRecord.value?.pending_leave_count ?? 0) || 0
  return pending + unreportedLeaveCount.value
})

const activePollCount = computed(() => Number(governanceSummary.value.active_poll_count ?? 0) || 0)
const hasPendingVote = computed(
  () => activePollCount.value > 0 && (Number(myRecord.value?.poll_votes_cast ?? 0) || 0) === 0,
)
const openActivityCount = computed(() => Number(activityStats.value.open_activities ?? 0) || 0)

const pendingSummaryBar = computed(() => {
  const parts = []
  let primaryTarget = openActivityCount.value > 0 ? 'activities' : 'dossier'
  let targetLabel = openActivityCount.value > 0 ? '班级活动' : '个人档案'

  if (unreadNoticeCount.value > 0) parts.push(`${unreadNoticeCount.value} 条必读通知待确认`)
  if (unpaidFeeCount.value > 0) parts.push(`${unpaidFeeCount.value} 笔班费待缴`)
  if (pendingLeaveCount.value > 0) parts.push(`${pendingLeaveCount.value} 单请假进度待跟进`)
  if (hasPendingVote.value) parts.push(`${activePollCount.value} 项评优投票进行中`)

  if (unreadNoticeCount.value > 0) {
    primaryTarget = 'notices'
    targetLabel = '必读通知'
  } else if (unpaidFeeCount.value > 0) {
    primaryTarget = 'finance'
    targetLabel = '班费申请'
  } else if (pendingLeaveCount.value > 0) {
    primaryTarget = 'leaves'
    targetLabel = '请销假'
  } else if (hasPendingVote.value) {
    primaryTarget = 'voting'
    targetLabel = '民主评优'
  }

  const hasPending = parts.length > 0
  return {
    hasPending,
    text: hasPending ? `待办提醒：${parts.join(' · ')}` : '当前无待办事项',
    ctaLabel: hasPending ? '立即处理' : openActivityCount.value > 0 ? '浏览活动' : '个人档案',
    target: primaryTarget,
    targetLabel,
  }
})

const todoEmptyHint = computed(() =>
  openActivityCount.value > 0
    ? `通知回执与班费均已处理，近期有 ${openActivityCount.value} 场活动可报名。`
    : '通知回执与班费均已处理，可查看往期活动或个人档案。',
)

const animatedOpenActivityCount = useCountUp(
  () => (isContentReady.value ? openActivityCount.value : 0),
  { duration: 520, decimals: 0 },
)
const animatedUnreadNoticeCount = useCountUp(
  () => (isContentReady.value ? unreadNoticeCount.value : 0),
  { duration: 520, decimals: 0 },
)
const animatedPendingLeaveCount = useCountUp(
  () => (isContentReady.value ? pendingLeaveCount.value : 0),
  { duration: 520, decimals: 0 },
)
const animatedUnpaidFeeCount = useCountUp(
  () => (isContentReady.value ? unpaidFeeCount.value : 0),
  { duration: 520, decimals: 0 },
)

const kpiTiles = computed(() => [
  {
    id: 'open-activities',
    tone: 'navy',
    tag: '第二课堂',
    label: '开放报名活动',
    value: `${animatedOpenActivityCount.value} 场`,
    rawValue: `${openActivityCount.value} 场`,
    icon: Calendar,
    target: 'activities',
    targetLabel: '活动广场',
  },
  {
    id: 'pending-notices',
    tone: 'wine',
    tag: unreadNoticeCount.value > 0 ? '必读回执' : '回执齐备',
    label: '待确认通知',
    value: `${animatedUnreadNoticeCount.value} 条`,
    rawValue: `${unreadNoticeCount.value} 条`,
    icon: Bell,
    target: 'notices',
    targetLabel: '通知公告',
  },
  {
    id: 'my-leaves',
    tone: 'brass',
    tag: unreportedLeaveCount.value > 0 ? '含待销假' : '请销假',
    label: '我的请假进度',
    value: `${animatedPendingLeaveCount.value} 单`,
    rawValue: `${pendingLeaveCount.value} 单`,
    icon: FileText,
    target: 'leaves',
    targetLabel: '请销假',
  },
  {
    id: 'my-finance',
    tone: 'jade',
    tag: '缴费与报销',
    label: '班费申请与待缴',
    value: unpaidFeeCount.value > 0 ? `${animatedUnpaidFeeCount.value} 笔待缴` : '已缴清',
    rawValue: unpaidFeeCount.value > 0 ? `${unpaidFeeCount.value} 笔待缴` : '已缴清',
    icon: Wallet,
    target: 'finance',
    targetLabel: '班费申请',
  },
])

const actionableTodoRows = computed(() => {
  const rows = []

  if (unreadNoticeList.value.length > 0) {
    unreadNoticeList.value.slice(0, 2).forEach((notice) => {
      rows.push({
        id: `notice-${notice.notice_id}`,
        kind: '通知回执',
        tone: notice.is_overdue ? 'wine' : 'navy',
        title: notice.title || '班级必读通知',
        meta: `${notice.publisher_display_name || '班委/教师'}${notice.confirm_deadline ? ` · 截止 ${formatDateTime(notice.confirm_deadline)}` : ''}`,
        actionLabel: '去确认',
        target: 'notices',
      })
    })
  } else if (unreadNoticeCount.value > 0) {
    rows.push({
      id: 'notice-summary',
      kind: '必读通知',
      tone: 'wine',
      title: `有 ${unreadNoticeCount.value} 条必读通知等待阅读确认`,
      meta: '阅读后点击回执确认即可完成登记',
      actionLabel: '去确认',
      target: 'notices',
    })
  }

  if (unpaidBatchList.value.length > 0) {
    unpaidBatchList.value.slice(0, 2).forEach((batch) => {
      rows.push({
        id: `fee-${batch.batch_id}`,
        kind: '班费待缴',
        tone: 'brass',
        title: batch.batch_title || '学期班费收缴',
        meta: `应缴 ${formatMoneyCompact(batch.amount_per_student)}${batch.due_date ? ` · 截止 ${formatDateTime(batch.due_date)}` : ''}`,
        actionLabel: '去办理',
        target: 'finance',
      })
    })
  } else if (unpaidFeeCount.value > 0) {
    rows.push({
      id: 'fee-summary',
      kind: '班费待缴',
      tone: 'brass',
      title: `当前有 ${unpaidFeeCount.value} 笔班费批次待缴纳`,
      meta: unpaidFeeTotal.value > 0 ? `合计应缴 ${formatMoneyCompact(unpaidFeeTotal.value)}` : '支持线上登记或申请活动物资报销',
      actionLabel: '去办理',
      target: 'finance',
    })
  }

  if (pendingLeaveCount.value > 0) {
    const unreported = unreportedLeaveCount.value
    const pendingOnly = Math.max(0, pendingLeaveCount.value - unreported)
    const detailParts = []
    if (unreported > 0) detailParts.push(`${unreported} 单已批待返校销假`)
    if (pendingOnly > 0) detailParts.push(`${pendingOnly} 单等待导师审批`)
    rows.push({
      id: 'leave-progress',
      kind: '请假进度',
      tone: unreported > 0 ? 'wine' : 'brass',
      title: `本人有 ${pendingLeaveCount.value} 单请假事务待跟进`,
      meta: detailParts.join(' · ') || '查看假条审批状态并按期销假',
      actionLabel: '去办理',
      target: 'leaves',
    })
  }

  if (hasPendingVote.value) {
    rows.push({
      id: 'poll-active',
      kind: '评优投票',
      tone: 'jade',
      title: `当前有 ${activePollCount.value} 项班级民主评优正在投票`,
      meta: '浏览候选人事迹并投出个人选票',
      actionLabel: '去投票',
      target: 'voting',
    })
  }

  return rows
})

const upcomingActivities = computed(() => {
  const source =
    Array.isArray(ov.value.recent_activities) && ov.value.recent_activities.length > 0
      ? ov.value.recent_activities
      : Array.isArray(activityStats.value.spotlight_activities)
        ? activityStats.value.spotlight_activities
        : []

  const priorityOrder = { ONGOING: 0, OPEN: 1, FULL: 2, ENDED: 3 }
  return [...source]
    .filter((act) => act && act.activity_status !== 'CANCELLED')
    .sort((a, b) => {
      const pa = priorityOrder[a.activity_status] ?? 4
      const pb = priorityOrder[b.activity_status] ?? 4
      if (pa !== pb) return pa - pb
      return String(b.start_time || '').localeCompare(String(a.start_time || ''))
    })
    .slice(0, 4)
    .map((act) => {
      const maxSlots = Number(act.max_participants ?? 0)
      const currentSlots = Number(act.current_participants ?? 0)
      const remaining =
        act.remaining_slots != null
          ? Math.max(0, Number(act.remaining_slots))
          : Math.max(0, maxSlots - currentSlots)
      const isOngoingCheckin = Boolean(
        act.has_active_checkin || act.checkin_active || act.activity_status === 'ONGOING',
      )

      let badgeText = '开放报名'
      let badgeTone = 'jade'
      if (isOngoingCheckin) {
        badgeText = '签到进行中'
        badgeTone = 'wine'
      } else if (act.activity_status === 'ENDED') {
        badgeText = '已结束'
        badgeTone = 'muted'
      } else if (act.activity_status === 'FULL' || (maxSlots > 0 && remaining <= 0)) {
        badgeText = '名额已满'
        badgeTone = 'brass'
      } else if (maxSlots > 0) {
        badgeText = `余 ${remaining} 席`
        badgeTone = 'navy'
      }

      return {
        id: act.activity_id,
        title: String(act.title || '班级第二课堂活动').trim(),
        location: act.location || '深大校区',
        timeText: formatDateTime(act.start_time, '时间待定'),
        category: act.category_name || '班级活动',
        badgeText,
        badgeTone,
        isOngoingCheckin,
      }
    })
})

const rawActivityPoints = computed(() => {
  const val = Number(
    ov.value.student_profile?.activity_points ??
      ov.value.my_summary?.activity_points ??
      myRecord.value?.activity_points ??
      ws.value.activity_points ??
      resolvedUser.value?.activity_points ??
      0,
  )
  return Number.isFinite(val) ? val : 0
})

const rawAttendedCount = computed(() => {
  const val = Number(
    ov.value.my_summary?.attended_session_count ??
      myRecord.value?.attended_session_count ??
      ws.value.attended_activity_count ??
      ov.value.my_summary?.registered_activity_count ??
      myRecord.value?.registered_activity_count ??
      ws.value.registered_activity_count ??
      0,
  )
  return Number.isFinite(val) ? val : 0
})

const animatedActivityPoints = useCountUp(
  () => (isContentReady.value ? rawActivityPoints.value : 0),
  { duration: 600, decimals: 1 },
)

const animatedAttendedCount = useCountUp(
  () => (isContentReady.value ? rawAttendedCount.value : 0),
  { duration: 560, decimals: 0 },
)

const archiveStats = computed(() => {
  const decimals = Number.isInteger(rawActivityPoints.value) ? 0 : 1
  return {
    points: formatNumber(animatedActivityPoints.value, decimals, '0'),
    attendedCount: animatedAttendedCount.value,
  }
})

const RING_RADIUS = 36
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS

const personalAttendanceRate = computed(() =>
  clampNumber(
    ov.value.student_profile?.personal_attendance_rate ??
      ov.value.my_summary?.personal_attendance_rate ??
      myRecord.value?.personal_attendance_rate ??
      100,
    0,
    100,
    100,
  ),
)

const animatedAttendanceRate = useCountUp(
  () => (isContentReady.value ? personalAttendanceRate.value : 0),
  { duration: 720, decimals: 1 },
)

const personalAttendanceLabel = computed(() => formatPercent(personalAttendanceRate.value, 1, '100.0%'))
const animatedAttendanceLabel = computed(() => formatPercent(animatedAttendanceRate.value, 1, '100.0%'))
const classAvgAttendanceRate = computed(() => {
  const raw = activityStats.value?.avg_attendance_rate
  if (raw === undefined || raw === null || raw === '') return null
  const num = Number(raw)
  return Number.isFinite(num) ? clampNumber(num, 0, 100, 0) : null
})
const classAvgAttendanceLabel = computed(() =>
  classAvgAttendanceRate.value !== null ? formatPercent(classAvgAttendanceRate.value, 1) : '',
)
const ringDashArray = RING_CIRCUMFERENCE.toFixed(2)

const ringDrawn = ref(prefersReducedMotion())
let ringRafOuter = 0
let ringRafInner = 0

function cancelRingDraw() {
  if (typeof window === 'undefined') return
  if (ringRafOuter) {
    window.cancelAnimationFrame(ringRafOuter)
    ringRafOuter = 0
  }
  if (ringRafInner) {
    window.cancelAnimationFrame(ringRafInner)
    ringRafInner = 0
  }
}

async function scheduleRingDraw() {
  cancelRingDraw()
  if (prefersReducedMotion() || typeof window === 'undefined') {
    ringDrawn.value = true
    return
  }
  ringDrawn.value = false
  await nextTick()
  ringRafOuter = window.requestAnimationFrame(() => {
    ringRafOuter = 0
    ringRafInner = window.requestAnimationFrame(() => {
      ringRafInner = 0
      ringDrawn.value = true
    })
  })
}

watch(
  isContentReady,
  (ready) => {
    if (ready) {
      scheduleRingDraw()
    } else {
      cancelRingDraw()
      ringDrawn.value = prefersReducedMotion()
    }
  },
  { immediate: false },
)

onMounted(() => {
  if (isContentReady.value) {
    scheduleRingDraw()
  }
  loadMentorConsultSummary()
})

watch(
  () => [resolvedUser.value?.student_id, myAccountNo.value],
  ([nextSid, nextAcc], [prevSid, prevAcc]) => {
    if (nextSid !== prevSid || nextAcc !== prevAcc) {
      loadMentorConsultSummary()
    }
  },
)

onBeforeUnmount(cancelRingDraw)

const ringDashOffset = computed(() => {
  const effectiveRate = ringDrawn.value ? personalAttendanceRate.value : 0
  return (RING_CIRCUMFERENCE * (1 - effectiveRate / 100)).toFixed(2)
})

function getStaggerStyle(index, offsetMs = 0) {
  const delayMs = getCappedStaggerMs(index, 32, 280)
  const totalMs = prefersReducedMotion() ? 0 : offsetMs + delayMs
  return {
    '--stagger-i': index,
    animationDelay: `${totalMs}ms`,
  }
}

function handleNavigate(target, context) {
  if (!target) return
  if (context !== undefined) {
    emit('navigate', target, context)
    return
  }
  emit('navigate', target)
}

function handleSummaryAction() {
  if (pendingSummaryBar.value.target === 'dossier') {
    emit('open-my-dossier')
    return
  }
  handleNavigate(pendingSummaryBar.value.target)
}
</script>

<template>
  <div class="wb-root">
    <div
      v-if="loading && !overview?.class_info"
      class="wb-skeleton-stack"
      aria-label="正在加载学生个人工作台"
    >
      <SkeletonLoader variant="kpi-row" :count="4" label="正在加载个人班务核心指标" />
      <SkeletonLoader variant="card-grid" :count="2" label="正在加载学业导师与个人出勤卡片" />
    </div>

    <template v-else>
      <div
        v-if="overdueUnreportedLeaves > 0"
        class="sw-overdue-banner"
        role="alert"
      >
        <div class="sw-overdue-copy">
          <AlertTriangle :size="17" class="sw-overdue-icon" aria-hidden="true" />
          <div class="sw-overdue-text">
            <strong>您有逾期未销假离校记录，请尽快确认返校销假</strong>
            <span class="wb-badge is-wine tabular-nums">逾期 {{ overdueUnreportedLeaves }} 单</span>
          </div>
        </div>
        <button
          type="button"
          class="sw-overdue-btn"
          @click="handleNavigate('leaves', { overdueOnly: true })"
        >
          <span>前往返校销假</span>
          <ArrowRight :size="14" aria-hidden="true" />
        </button>
      </div>

      <section class="wb-hero-grid" aria-label="学生个人工作台与核心状态">
        <article
          ref="heroCardRef"
          class="wb-hero-card is-wine sw-hero-spotlight"
        >
          <div class="wb-card-top">
            <div class="wb-chip-group">
              <span class="wb-chip is-primary">{{ studentChipLabel }}</span>
              <span class="wb-chip">
                指导导师：{{ mentorInfo.mentorName }} · 辅导员：{{ mentorInfo.counselorName }}
              </span>
            </div>

            <button
              type="button"
              class="ed-icon-btn"
              :disabled="loading"
              aria-label="刷新个人工作台数据"
              title="刷新工作台数据"
              @click="emit('refresh')"
            >
              <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
            </button>
          </div>

          <div class="wb-title-block">
            <h1 class="wb-hero-title">{{ greetingHeading }}</h1>

            <div
              class="sw-summary-bar"
              :class="pendingSummaryBar.hasPending ? 'is-pending' : 'is-clear'"
              role="status"
            >
              <div class="sw-summary-text-wrap">
                <span class="sw-status-dot" aria-hidden="true" />
                <span class="sw-summary-text" :title="pendingSummaryBar.text">{{ pendingSummaryBar.text }}</span>
              </div>

              <button
                type="button"
                class="sw-summary-cta"
                :aria-label="`前往${pendingSummaryBar.targetLabel}`"
                :title="`前往${pendingSummaryBar.targetLabel}`"
                @click="handleSummaryAction"
              >
                <span>{{ pendingSummaryBar.ctaLabel }}</span>
                <ArrowRight :size="14" aria-hidden="true" />
              </button>
            </div>
          </div>

          <button
            type="button"
            class="wb-search-trigger"
            aria-label="打开全局搜索，快捷键 Ctrl+K"
            @click="emit('open-search')"
          >
            <span class="wb-search-left">
              <Search :size="15" class="wb-search-icon" aria-hidden="true" />
              <span
                class="wb-search-placeholder"
                title="搜索近期班级活动、必读通知或我的申请..."
              >
                搜索近期班级活动、必读通知或我的申请...
              </span>
            </span>
            <kbd class="wb-kbd" translate="no">Ctrl+K</kbd>
          </button>
        </article>

        <div class="wb-kpi-quad" role="group" aria-label="个人班务实时指标">
          <button
            v-for="(tile, idx) in kpiTiles"
            :key="tile.id"
            type="button"
            class="wb-kpi-tile sw-kpi-tile sw-stagger-item"
            :class="`is-${tile.tone}`"
            :style="getStaggerStyle(idx, 24)"
            :aria-label="`${tile.label} ${tile.rawValue}，进入${tile.targetLabel}`"
            @click="handleNavigate(tile.target)"
          >
            <div class="wb-kpi-top">
              <span class="wb-kpi-tag">
                <component :is="tile.icon" :size="14" aria-hidden="true" />
                <span>{{ tile.tag }}</span>
              </span>
              <ArrowUpRight :size="15" class="wb-kpi-arrow" aria-hidden="true" />
            </div>

            <strong class="wb-kpi-value tabular-nums" :title="tile.rawValue">{{ tile.value }}</strong>
            <span class="wb-kpi-label" :title="tile.label">{{ tile.label }}</span>
          </button>
        </div>
      </section>

      <section class="sw-mentor-bento" aria-label="学业导师联络与个人出勤概况">
        <article class="wb-panel is-navy sw-panel">
          <header class="wb-panel-head">
            <h2 class="wb-panel-title">学业导师与班务联络</h2>
            <span class="wb-panel-sub">导师指导与专职辅导员</span>
          </header>

          <div class="sw-contact-grid">
            <div
              class="sw-contact-block sw-stagger-item"
              :style="getStaggerStyle(0, 64)"
            >
              <div class="sw-contact-role-row">
                <span class="sw-role-label is-navy">
                  <UserCheck :size="13" aria-hidden="true" />
                  <span>学业导师</span>
                </span>
                <span v-if="mentorInfo.mentorTitle" class="wb-badge is-muted">
                  {{ mentorInfo.mentorTitle }}
                </span>
                <span v-if="mentorInfo.mentorRemark" class="wb-badge is-brass">
                  {{ mentorInfo.mentorRemark }}
                </span>
              </div>

              <strong class="sw-contact-name">{{ mentorInfo.mentorName }}</strong>

              <div class="sw-contact-meta">
                <span class="wb-meta-item" :title="mentorInfo.mentorOffice">
                  <MapPin :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.mentorOffice }}</span>
                </span>
                <span
                  v-if="mentorInfo.mentorEmail"
                  class="wb-meta-item"
                  :title="mentorInfo.mentorEmail"
                >
                  <Mail :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.mentorEmail }}</span>
                </span>
                <span v-if="mentorInfo.mentorPhone" class="wb-meta-item tabular-nums">
                  <Phone :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.mentorPhone }}</span>
                </span>
              </div>

              <div class="sw-mentor-action-row">
                <button
                  type="button"
                  class="sw-mentor-cta-btn"
                  :title="mentorConsultTitle"
                  @click="openMentorDrawer()"
                >
                  <CalendarClock :size="14" aria-hidden="true" />
                  <span>导师约谈 / 纪要</span>
                  <span
                    v-if="activeMentorConsultCount > 0"
                    class="sw-mentor-cta-badge tabular-nums"
                  >
                    {{ mentorConsultBadgeText }}
                  </span>
                </button>
              </div>
            </div>

            <div
              class="sw-contact-block sw-stagger-item"
              :style="getStaggerStyle(1, 64)"
            >
              <div class="sw-contact-role-row">
                <span class="sw-role-label is-wine">
                  <ShieldCheck :size="13" aria-hidden="true" />
                  <span>专职辅导员</span>
                </span>
              </div>

              <strong class="sw-contact-name">{{ mentorInfo.counselorName }}</strong>

              <div class="sw-contact-meta">
                <span class="wb-meta-item" :title="mentorInfo.counselorOffice">
                  <MapPin :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.counselorOffice }}</span>
                </span>
                <span
                  v-if="mentorInfo.counselorEmail"
                  class="wb-meta-item"
                  :title="mentorInfo.counselorEmail"
                >
                  <Mail :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.counselorEmail }}</span>
                </span>
                <span v-if="mentorInfo.counselorPhone" class="wb-meta-item tabular-nums">
                  <Phone :size="12" aria-hidden="true" />
                  <span>{{ mentorInfo.counselorPhone }}</span>
                </span>
              </div>
            </div>
          </div>
        </article>

        <article
          class="wb-panel is-jade sw-panel sw-stagger-item"
          :style="getStaggerStyle(2, 64)"
        >
          <header class="wb-panel-head">
            <h2 class="wb-panel-title">个人第二课堂出勤与积分</h2>
            <span class="wb-badge is-jade">出勤档案</span>
          </header>

          <div class="sw-attendance-body">
            <div class="sw-attendance-top">
              <div
                class="sw-ring-wrap"
                role="img"
                :aria-label="`个人第二课堂出勤率 ${personalAttendanceLabel}`"
              >
                <svg class="sw-ring-svg" width="88" height="88" viewBox="0 0 88 88" aria-hidden="true">
                  <defs>
                    <linearGradient :id="ringGradId" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="var(--jade)" />
                      <stop offset="56%" stop-color="var(--jade)" stop-opacity="0.88" />
                      <stop offset="100%" stop-color="var(--jade-bright)" />
                    </linearGradient>
                  </defs>
                  <circle
                    class="sw-ring-halo"
                    cx="44"
                    cy="44"
                    r="41"
                    fill="none"
                    stroke-width="1"
                  />
                  <circle
                    class="sw-ring-track"
                    cx="44"
                    cy="44"
                    r="36"
                    fill="none"
                    stroke-width="6"
                  />
                  <circle
                    class="sw-ring-ticks"
                    cx="44"
                    cy="44"
                    r="36"
                    fill="none"
                    stroke-width="6"
                    stroke-dasharray="1.5 7.925"
                    transform="rotate(-90 44 44)"
                  />
                  <circle
                    class="sw-ring-inner-guide"
                    cx="44"
                    cy="44"
                    r="30.5"
                    fill="none"
                    stroke-width="1"
                  />
                  <circle
                    class="sw-ring-progress"
                    cx="44"
                    cy="44"
                    r="36"
                    fill="none"
                    stroke-width="6"
                    stroke-linecap="butt"
                    transform="rotate(-90 44 44)"
                    :stroke="`url(#${ringGradId})`"
                    :stroke-dasharray="ringDashArray"
                    :stroke-dashoffset="ringDashOffset"
                  />
                </svg>
                <div class="sw-ring-center">
                  <strong class="sw-ring-value tabular-nums">{{ animatedAttendanceLabel }}</strong>
                  <span class="sw-ring-caption">出勤率</span>
                </div>
              </div>

              <div class="sw-attendance-metrics">
                <div class="sw-attendance-stat">
                  <span class="kpi-label">累计素拓积分</span>
                  <strong class="sw-attendance-num tabular-nums">{{ archiveStats.points }} 分</strong>
                </div>
                <div class="sw-attendance-stat">
                  <span class="kpi-label">已参与活动</span>
                  <strong class="sw-attendance-num tabular-nums">{{ archiveStats.attendedCount }} 场</strong>
                </div>
              </div>
            </div>

            <div class="sw-attendance-progress-box">
              <div class="wb-row-top">
                <span class="sw-progress-label">第二课堂出勤达成</span>
                <span class="sw-progress-meta mono-meta tabular-nums">
                  {{ personalAttendanceLabel }}
                  <template v-if="classAvgAttendanceLabel"> · 班级均值 {{ classAvgAttendanceLabel }}</template>
                </span>
              </div>
              <div class="wb-progress-track" aria-hidden="true">
                <div
                  class="wb-progress-fill is-jade"
                  :style="{ width: `${personalAttendanceRate}%` }"
                />
              </div>
              <div class="sw-attendance-footnotes tabular-nums">
                <span>{{ unreadNoticeCount > 0 ? `待确认通知 ${unreadNoticeCount} 条` : '必读回执已齐' }}</span>
                <span class="wb-sep" aria-hidden="true">·</span>
                <span>开放活动 {{ openActivityCount }} 场</span>
                <span class="wb-sep" aria-hidden="true">·</span>
                <span>{{ unpaidFeeCount > 0 ? `待缴班费 ${unpaidFeeCount} 笔` : '班费已缴清' }}</span>
              </div>
            </div>

            <div class="sw-attendance-foot">
              <button
                type="button"
                class="sw-dossier-btn"
                title="打开个人第二课堂与班务档案"
                @click="emit('open-my-dossier')"
              >
                <span>查看个人档案与证明</span>
                <ArrowRight :size="14" aria-hidden="true" />
              </button>

              <button
                type="button"
                class="sw-inline-link"
                @click="handleNavigate('activities')"
              >
                <span>活动广场 →</span>
              </button>
            </div>
          </div>
        </article>
      </section>

      <section class="wb-split-grid" aria-label="我的待办提醒与近期班级活动">
        <article class="wb-panel sw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-title-wrap">
              <h2 class="wb-panel-title">待我处理的班务</h2>
              <span
                class="wb-badge mono-meta tabular-nums"
                :class="actionableTodoRows.length > 0 ? 'is-wine' : 'is-muted'"
              >
                {{ actionableTodoRows.length }} 项
              </span>
            </div>
            <span class="wb-panel-sub">个人通知回执、缴费与请销假</span>
          </header>

          <ul v-if="actionableTodoRows.length > 0" class="wb-list">
            <li
              v-for="(item, idx) in actionableTodoRows"
              :key="item.id"
              class="wb-list-row sw-todo-row sw-stagger-item"
              :style="getStaggerStyle(idx, 88)"
            >
              <div class="wb-row-main sw-row-main">
                <span class="wb-badge" :class="`is-${item.tone}`">{{ item.kind }}</span>
                <p class="wb-row-title" :title="item.title">{{ item.title }}</p>
                <p class="wb-row-meta wb-row-sub" :title="item.meta">{{ item.meta }}</p>
              </div>

              <button
                type="button"
                class="wb-row-action"
                :aria-label="`${item.actionLabel}：${item.title}`"
                :title="`${item.actionLabel}：${item.title}`"
                @click="handleNavigate(item.target)"
              >
                <span>{{ item.actionLabel }}</span>
                <ArrowRight :size="13" aria-hidden="true" />
              </button>
            </li>
          </ul>

          <div v-else class="wb-empty-state sw-todo-empty" role="status">
            <CheckCircle2 :size="20" class="sw-empty-icon" aria-hidden="true" />
            <div class="sw-empty-copy">
              <p class="sw-empty-title">个人待办已清空</p>
              <p class="wb-row-meta" :title="todoEmptyHint">{{ todoEmptyHint }}</p>
            </div>
            <div class="sw-empty-actions">
              <button
                type="button"
                class="wb-row-action"
                aria-label="前往活动广场查看近期班级活动"
                @click="handleNavigate('activities')"
              >
                <span>查看活动</span>
                <ArrowRight :size="13" aria-hidden="true" />
              </button>
              <button
                type="button"
                class="wb-row-action sw-empty-secondary-btn"
                aria-label="打开个人第二课堂与班务档案"
                @click="emit('open-my-dossier')"
              >
                <span>个人档案</span>
              </button>
            </div>
          </div>
        </article>

        <article class="wb-panel sw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-title-wrap">
              <h2 class="wb-panel-title">近期开放与进行中活动</h2>
              <span class="wb-badge is-muted mono-meta tabular-nums">
                {{ upcomingActivities.length }} 场
              </span>
            </div>
            <button
              type="button"
              class="wb-panel-link"
              aria-label="查看全部班级活动"
              @click="handleNavigate('activities')"
            >
              <span>全部活动</span>
              <ArrowRight :size="13" aria-hidden="true" />
            </button>
          </header>

          <ul v-if="upcomingActivities.length > 0" class="wb-list">
            <li
              v-for="(act, idx) in upcomingActivities"
              :key="act.id"
              class="wb-list-row is-clickable sw-activity-row sw-stagger-item"
              :class="{ 'is-checkin-live': act.isOngoingCheckin }"
              :style="getStaggerStyle(idx, 108)"
              role="button"
              tabindex="0"
              :aria-label="`查看活动：${act.title}`"
              @click="handleNavigate('activities')"
              @keydown.enter.self.prevent="handleNavigate('activities')"
              @keydown.space.self.prevent="handleNavigate('activities')"
            >
              <div class="wb-row-main sw-row-main">
                <div class="sw-meta-row">
                  <span class="sw-category-label" :title="act.category">{{ act.category }}</span>
                  <span
                    class="wb-badge sw-activity-badge"
                    :class="[`is-${act.badgeTone}`, { 'is-live': act.isOngoingCheckin }]"
                  >
                    <span v-if="act.isOngoingCheckin" class="sw-live-dot" aria-hidden="true" />
                    <span>{{ act.badgeText }}</span>
                  </span>
                </div>
                <p class="wb-row-title" :title="act.title">{{ act.title }}</p>
                <p class="wb-row-meta wb-meta-inline sw-activity-meta">
                  <span class="wb-meta-item sw-meta-loc">
                    <MapPin :size="12" aria-hidden="true" />
                    <span class="sw-meta-text" :title="act.location">{{ act.location }}</span>
                  </span>
                  <span
                    class="wb-meta-item wb-row-time tabular-nums"
                    :title="act.timeText"
                  >
                    <Clock :size="12" aria-hidden="true" />
                    <span>{{ act.timeText }}</span>
                  </span>
                </p>
              </div>

              <button
                type="button"
                class="wb-row-action"
                :aria-label="`查看活动：${act.title}`"
                :title="`查看活动：${act.title}`"
                @click.stop="handleNavigate('activities')"
              >
                <span>去查看</span>
                <ArrowUpRight :size="13" aria-hidden="true" />
              </button>
            </li>
          </ul>

          <div v-else class="wb-empty-state" role="status">
            <Calendar :size="20" class="sw-empty-icon is-muted" aria-hidden="true" />
            <div class="sw-empty-copy">
              <p class="sw-empty-title">近期暂无新发布活动</p>
              <p class="wb-row-meta">可进入活动页面查看往期记录。</p>
            </div>
            <button
              type="button"
              class="wb-row-action"
              aria-label="进入活动页面查看往期记录"
              @click="handleNavigate('activities')"
            >
              <span>进入活动</span>
              <ArrowRight :size="13" aria-hidden="true" />
            </button>
          </div>
        </article>
      </section>

      <div v-if="$slots.calendar" class="wb-slot-anchor">
        <slot name="calendar" />
      </div>

      <section class="sw-archive-strip" aria-label="个人第二课堂与班务参与档案">
        <div class="sw-archive-info">
          <div class="sw-archive-title-row">
            <Award :size="16" class="sw-archive-icon" aria-hidden="true" />
            <h2 class="sw-archive-title">个人积分与班务记录</h2>
          </div>
          <p class="sw-archive-sub">第二课堂个人档案 · 累计积分与活动参与明细</p>
        </div>

        <div class="sw-archive-metrics">
          <div class="sw-archive-stat">
            <strong class="sw-archive-num tabular-nums">{{ archiveStats.points }} 分</strong>
            <span class="sw-archive-label">累计素拓积分</span>
          </div>
          <div class="sw-archive-divider" aria-hidden="true" />
          <div class="sw-archive-stat">
            <strong class="sw-archive-num tabular-nums">{{ archiveStats.attendedCount }} 场</strong>
            <span class="sw-archive-label">已参与活动场次</span>
          </div>
        </div>

        <button
          type="button"
          class="sw-archive-btn"
          title="打开个人第二课堂与班务档案"
          @click="emit('open-my-dossier')"
        >
          <span>查看个人档案</span>
          <ArrowRight :size="15" aria-hidden="true" />
        </button>
      </section>
    </template>

    <MentorGuidanceDrawer
      v-model="mentorDrawerOpen"
      mode="student"
      :initial-tab="mentorDrawerInitialTab"
      :mentor-fallback="mentorInfo"
      @updated="handleMentorUpdated"
    />
  </div>
</template>

<style scoped>
.sw-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

.sw-kpi-tile {
  position: relative;
}

.sw-kpi-tile::before {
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
    var(--tech-blue-bright) 58%,
    var(--brass-bright) 100%
  );
  transition:
    transform 300ms var(--ease-out-expo),
    opacity 200ms var(--ease-out-expo);
}

.sw-kpi-tile.is-wine::before {
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 58%,
    var(--brass-bright) 100%
  );
}

.sw-kpi-tile.is-brass::before {
  background: linear-gradient(
    90deg,
    var(--brass) 0%,
    var(--brass-bright) 68%,
    var(--accent-bright) 100%
  );
}

.sw-kpi-tile.is-jade::before {
  background: linear-gradient(
    90deg,
    var(--jade) 0%,
    var(--jade-bright) 62%,
    var(--brass-bright) 100%
  );
}

.sw-kpi-tile:hover::before,
.sw-kpi-tile:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.sw-kpi-tile:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.sw-panel {
  position: relative;
  transition:
    transform 220ms var(--ease-out-expo),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.sw-panel::before {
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
    var(--tech-blue-bright) 55%,
    var(--brass-bright) 100%
  );
  transition:
    transform 340ms var(--ease-out-expo),
    opacity 220ms var(--ease-out-expo);
}

.sw-panel.is-jade::before {
  background: linear-gradient(
    90deg,
    var(--jade) 0%,
    var(--jade-bright) 62%,
    var(--brass-bright) 100%
  );
}

.sw-panel:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.sw-panel:hover::before {
  opacity: 0.92;
  transform: scaleX(1);
}

.sw-overdue-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 16px;
  padding: 12px 16px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  color: var(--danger);
  box-shadow: var(--shadow-xs);
}

.sw-overdue-copy {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex: 1 1 260px;
}

.sw-overdue-icon {
  flex-shrink: 0;
  color: var(--danger);
}

.sw-overdue-text {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13.5px;
  line-height: 1.45;
  color: var(--danger);
}

.sw-overdue-btn {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  background-color: var(--danger);
  border: 1px solid var(--danger);
  color: var(--ink-on-brand);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 150ms var(--ease-out-quart),
    transform 150ms var(--ease-out-quart);
}

.sw-overdue-btn:hover {
  background-color: var(--accent-hover);
  transform: translateY(-1px);
}

.sw-hero-spotlight {
  overflow: hidden;
  --spot-size: 340px;
}

.sw-hero-spotlight:hover {
  border-color: var(--border-brand-wine);
}

.sw-hero-spotlight > * {
  position: relative;
  z-index: 2;
}

.sw-summary-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 16px;
  min-width: 0;
  padding: 10px 14px;
  border: 1px solid transparent;
}

.sw-summary-bar.is-pending {
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
  color: var(--accent-ink);
}

.sw-summary-bar.is-clear {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
  color: var(--jade);
}

.sw-summary-text-wrap {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex: 1 1 200px;
  min-width: 0;
}

.sw-status-dot {
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  background-color: currentColor;
}

.sw-summary-text {
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.45;
  overflow-wrap: break-word;
}

.sw-summary-cta {
  position: relative;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  background-color: var(--surface-card);
  border: 1px solid currentColor;
  font-size: 12.5px;
  font-weight: 600;
  color: inherit;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 150ms var(--ease-out-quart),
    box-shadow 180ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.sw-summary-cta::before {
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
  background-color: currentColor;
  transition:
    transform 260ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.sw-summary-cta:hover {
  transform: translateY(-1px);
  background-color: var(--bg-canvas);
  box-shadow: var(--shadow-xs);
}

.sw-summary-cta:hover::before,
.sw-summary-cta:focus-visible::before {
  opacity: 0.85;
  transform: scaleX(1);
}

.sw-summary-cta:active {
  transform: translateY(0) scale(0.98);
  box-shadow: var(--shadow-inset-press);
}

.sw-summary-cta:focus-visible,
.wb-kpi-tile:focus-visible,
.wb-panel-link:focus-visible,
.wb-row-action:focus-visible,
.ed-icon-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.wb-search-trigger:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.wb-kpi-tile:focus-visible .wb-kpi-arrow {
  transform: translate(2px, -2px);
  color: var(--ink-primary);
}

.sw-mentor-bento {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
  gap: 16px;
  align-items: stretch;
  min-width: 0;
}

.sw-contact-grid {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  min-width: 0;
}

.sw-contact-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 22px;
  min-width: 0;
  transition: background-color 180ms var(--ease-out-quart);
}

.sw-contact-block:hover {
  background-color: var(--bg-canvas);
}

.sw-contact-block + .sw-contact-block {
  border-left: 1px solid var(--border-subtle);
}

.sw-contact-role-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.sw-role-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 600;
}

.sw-role-label > svg {
  flex-shrink: 0;
}

.sw-role-label.is-navy { color: var(--tech-blue); }
.sw-role-label.is-wine { color: var(--accent); }

.sw-contact-name {
  font-family: var(--font-display);
  font-size: 21px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink-primary);
  overflow-wrap: break-word;
  word-break: keep-all;
}

.sw-contact-meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 2px;
  min-width: 0;
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--ink-muted);
  overflow-wrap: anywhere;
  word-break: break-word;
}

.sw-contact-meta .wb-meta-item {
  align-items: flex-start;
}

.sw-contact-meta .wb-meta-item > svg {
  margin-top: 3px;
}

.sw-mentor-action-row {
  margin-top: auto;
  padding-top: 10px;
}

.sw-mentor-cta-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 6px;
  height: 32px;
  max-width: 100%;
  padding: 0 10px;
  background-color: var(--tech-blue);
  border: 1px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
  color: var(--ink-on-brand);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    transform 180ms var(--ease-out-expo),
    box-shadow 200ms var(--ease-out-expo);
}

.sw-mentor-cta-btn::before {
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

.sw-mentor-cta-btn > svg {
  flex-shrink: 0;
}

.sw-mentor-cta-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  transform: translateY(-1.5px);
  box-shadow: var(--shadow-inset-brand), var(--shadow-brand-glow);
}

.sw-mentor-cta-btn:hover::before,
.sw-mentor-cta-btn:focus-visible::before {
  opacity: 0.9;
  transform: scaleX(1);
}

.sw-mentor-cta-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.sw-mentor-cta-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.sw-mentor-cta-badge {
  padding: 1px 6px;
  background-color: color-mix(in srgb, var(--ink-on-brand) 16%, transparent);
  border: 1px solid var(--border-luminous-dark);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-on-brand);
  white-space: nowrap;
  flex-shrink: 0;
}

.sw-attendance-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  gap: 14px;
  padding: 16px 22px 18px;
  min-width: 0;
}

.sw-attendance-top {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 0;
}

.sw-ring-wrap {
  position: relative;
  width: 88px;
  height: 88px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.sw-ring-svg { display: block; }
.sw-ring-halo { stroke: var(--jade-border); opacity: 0.55; }
.sw-ring-track { stroke: var(--bg-muted); }
.sw-ring-ticks { stroke: var(--jade-border); opacity: 0.72; }
.sw-ring-inner-guide { stroke: var(--jade-border); opacity: 0.45; }

.sw-ring-progress {
  transition: stroke-dashoffset 720ms var(--ease-out-expo);
}

.sw-ring-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  pointer-events: none;
}

.sw-ring-value {
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink-primary);
  white-space: nowrap;
}

.sw-ring-caption {
  margin-top: 2px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  white-space: nowrap;
}

.sw-attendance-metrics {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  min-width: 0;
}

.sw-attendance-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
}

.sw-attendance-stat .kpi-label {
  white-space: nowrap;
}

.sw-attendance-num {
  font-family: var(--font-display);
  font-size: 21px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink-primary);
  white-space: nowrap;
}

.sw-attendance-progress-box {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 10px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  min-width: 0;
}

.sw-progress-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.sw-progress-meta {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade);
  white-space: nowrap;
}

.sw-attendance-footnotes {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 6px;
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.4;
}

.sw-attendance-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.sw-inline-link {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  cursor: pointer;
  transition: color 160ms var(--ease-out-quart);
}

.sw-inline-link:hover {
  color: var(--accent);
}

.sw-inline-link:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.sw-dossier-btn {
  position: relative;
  align-self: flex-start;
  flex-shrink: 0;
  max-width: 100%;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--jade);
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    transform 180ms var(--ease-out-expo),
    box-shadow 200ms var(--ease-out-expo);
}

.sw-dossier-btn::before {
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
  background: linear-gradient(90deg, var(--jade) 0%, var(--jade-bright) 100%);
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.sw-dossier-btn > svg {
  flex-shrink: 0;
  transition: transform 180ms var(--ease-out-expo);
}

.sw-dossier-btn:hover {
  background-color: var(--jade-soft);
  border-color: var(--jade);
  transform: translateY(-1.5px);
  box-shadow: var(--shadow-sm);
}

.sw-dossier-btn:hover::before,
.sw-dossier-btn:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.sw-dossier-btn:hover > svg {
  transform: translateX(2px);
}

.sw-dossier-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.sw-dossier-btn:focus-visible {
  outline: 2px solid var(--jade);
  outline-offset: 2px;
  background-color: var(--jade-soft);
  border-color: var(--jade);
}

.sw-row-main {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
  flex: 1 1 0%;
  overflow: hidden;
}

.sw-activity-row.is-checkin-live {
  background-color: color-mix(in srgb, var(--accent-soft) 65%, var(--surface-card));
}

.sw-activity-row.is-checkin-live:hover {
  background-color: var(--accent-soft);
}

.sw-activity-row:focus-within {
  background-color: var(--surface-hover);
}

.sw-activity-row:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: -2px;
  background-color: var(--surface-hover);
}

.sw-activity-row.is-checkin-live:focus-within,
.sw-activity-row.is-checkin-live:focus-visible {
  background-color: var(--accent-soft);
}

.sw-activity-badge.is-live {
  gap: 5px;
  border-color: var(--accent-border);
}

.sw-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  background-color: var(--accent);
}

.sw-todo-row .wb-row-action,
.sw-activity-row .wb-row-action {
  transition:
    transform 180ms var(--ease-out-expo),
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    color 160ms var(--ease-out-quart),
    box-shadow 180ms var(--ease-out-quart);
}

.sw-todo-row .wb-row-action > svg,
.sw-activity-row .wb-row-action > svg {
  transition: transform 180ms var(--ease-out-expo);
}

.sw-todo-row:hover .wb-row-action,
.sw-activity-row:hover .wb-row-action {
  transform: translateY(-1px);
  box-shadow: var(--shadow-xs);
}

.sw-todo-row .wb-row-action:hover,
.sw-activity-row .wb-row-action:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-xs);
}

.sw-todo-row .wb-row-action:active,
.sw-activity-row .wb-row-action:active {
  transform: translateY(0);
}

.sw-todo-row .wb-row-action:hover > svg {
  transform: translateX(1.5px);
}

.sw-activity-row:hover .wb-row-action > svg {
  transform: translate(1.5px, -1.5px);
}

.sw-activity-row.is-checkin-live:hover .wb-row-action {
  background-color: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
}

.sw-meta-row {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 6px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.sw-category-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
}

.sw-activity-meta {
  flex-wrap: nowrap;
  gap: 6px 12px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  overflow: hidden;
}

.sw-meta-loc {
  flex: 1 1 0%;
  min-width: 0;
  overflow: hidden;
}

.sw-meta-text {
  display: block;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sw-empty-icon {
  flex-shrink: 0;
  color: var(--jade);
}

.sw-empty-icon.is-muted { color: var(--ink-muted); }

.sw-empty-copy {
  flex: 1 1 0%;
  min-width: 0;
  overflow: hidden;
}

.sw-empty-title {
  margin: 0 0 3px;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.sw-todo-empty {
  flex-wrap: wrap;
}

.sw-empty-actions {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
  max-width: 100%;
}

.sw-empty-secondary-btn {
  color: var(--ink-secondary);
  background-color: var(--bg-canvas);
}

.sw-archive-strip {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px 24px;
  padding: 20px 26px;
  background-color: var(--stage-dark);
  color: var(--stage-ink);
  border: 1px solid color-mix(in srgb, var(--brass-bright) 36%, transparent);
  box-shadow: var(--shadow-inset-dark), var(--shadow-sm);
  transition:
    border-color 220ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.sw-archive-strip::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0.45;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--brass-bright) 0%,
    var(--accent-bright) 58%,
    var(--brass-bright) 100%
  );
  transition:
    transform 360ms var(--ease-out-expo),
    opacity 220ms var(--ease-out-expo);
}

.sw-archive-strip:hover {
  border-color: color-mix(in srgb, var(--brass-bright) 56%, transparent);
  box-shadow: var(--shadow-inset-dark), var(--shadow-md);
}

.sw-archive-strip:hover::before {
  opacity: 1;
  transform: scaleX(1);
}

.sw-archive-info {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.sw-archive-title-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.sw-archive-icon {
  flex-shrink: 0;
  color: var(--brass-bright);
}

.sw-archive-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--stage-ink);
}

.sw-archive-sub {
  margin: 0;
  font-size: 12.5px;
  color: var(--stage-muted);
  line-height: 1.4;
}

.sw-archive-metrics {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  gap: 20px;
}

.sw-archive-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sw-archive-num {
  font-family: var(--font-display);
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--stage-ink);
  white-space: nowrap;
}

.sw-archive-label {
  font-size: 12px;
  color: var(--stage-muted);
  white-space: nowrap;
}

.sw-archive-divider {
  width: 1px;
  height: 30px;
  background-color: var(--stage-hairline);
}

.sw-archive-btn {
  position: relative;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 18px;
  background-color: color-mix(in srgb, var(--stage-ink) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--brass-bright) 52%, transparent);
  color: var(--stage-ink);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    box-shadow 180ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.sw-archive-btn::before {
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
  background: linear-gradient(90deg, var(--brass-bright) 0%, var(--stage-ink) 100%);
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.sw-archive-btn:hover {
  background-color: color-mix(in srgb, var(--brass-bright) 18%, transparent);
  border-color: var(--brass-bright);
  transform: translateY(-1.5px);
  box-shadow: var(--shadow-sm);
}

.sw-archive-btn:hover::before,
.sw-archive-btn:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.sw-archive-btn:active {
  transform: translateY(0) scale(0.985);
}

.sw-archive-btn:focus-visible {
  outline: 2px solid var(--brass-bright);
  outline-offset: 2px;
  background-color: color-mix(in srgb, var(--brass-bright) 18%, transparent);
  border-color: var(--brass-bright);
}

@media (max-width: 1120px) {
  .sw-contact-block {
    padding: 16px 18px;
  }

  .sw-attendance-body {
    gap: 12px;
    padding: 14px 18px 16px;
  }
}

@media (max-width: 1100px) {
  .sw-mentor-bento {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 860px) {
  .sw-archive-strip {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 560px) {
  .sw-contact-grid {
    grid-template-columns: 1fr;
  }

  .sw-contact-block + .sw-contact-block {
    border-left: none;
    border-top: 1px solid var(--border-subtle);
  }

  .sw-attendance-top {
    flex-direction: column;
    align-items: flex-start;
  }

  .sw-attendance-metrics {
    width: 100%;
  }

  .sw-activity-meta {
    flex-wrap: wrap;
  }

  .sw-meta-loc {
    flex: 1 1 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .sw-stagger-item {
    animation: none;
  }

  .sw-kpi-tile::before,
  .sw-panel,
  .sw-panel::before,
  .sw-overdue-btn,
  .sw-mentor-cta-btn,
  .sw-mentor-cta-btn::before,
  .sw-summary-cta,
  .sw-summary-cta::before,
  .sw-archive-strip,
  .sw-archive-strip::before,
  .sw-archive-btn,
  .sw-archive-btn::before,
  .sw-ring-progress,
  .sw-dossier-btn,
  .sw-dossier-btn::before,
  .sw-dossier-btn > svg,
  .sw-inline-link,
  .sw-contact-block,
  .sw-todo-row .wb-row-action,
  .sw-activity-row .wb-row-action,
  .sw-todo-row .wb-row-action > svg,
  .sw-activity-row .wb-row-action > svg {
    transition: none;
  }

  .sw-kpi-tile:active,
  .sw-panel:hover,
  .sw-mentor-cta-btn:hover,
  .sw-mentor-cta-btn:active,
  .sw-summary-cta:hover,
  .sw-summary-cta:active,
  .sw-archive-btn:hover,
  .sw-archive-btn:active,
  .sw-dossier-btn:hover,
  .sw-dossier-btn:active,
  .sw-dossier-btn:hover > svg,
  .wb-kpi-tile:focus-visible .wb-kpi-arrow,
  .sw-todo-row:hover .wb-row-action,
  .sw-activity-row:hover .wb-row-action,
  .sw-todo-row .wb-row-action:hover,
  .sw-activity-row .wb-row-action:hover,
  .sw-todo-row .wb-row-action:hover > svg,
  .sw-activity-row:hover .wb-row-action > svg {
    transform: none;
  }
}
</style>
