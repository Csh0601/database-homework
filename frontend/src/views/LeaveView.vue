<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount, defineAsyncComponent } from 'vue'
import {
  Plus, RefreshCw, MapPin, Phone, Paperclip, Check, X, Undo2, BookmarkCheck,
  Table2, LayoutGrid, Clock, CheckCircle2, UserCheck, GraduationCap, AlertTriangle, Search,
  Copy, RotateCcw, Trash2, ShieldCheck, ArrowUpDown, ArrowUp, ArrowDown,
} from 'lucide-vue-next'
import {
  api,
  authState,
  pushToast,
  withdrawLeaveRequest,
  reportBackLeave,
} from '../api/client'
import { useCopyFeedback } from '../composables/useCopyFeedback'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh } from '../composables/useMotion'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { useTableSort } from '../composables/useTableSort'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  cleanBookTitle,
  formatDateTime,
  formatDateRange,
  extractErrorMessage,
  debounce,
} from '../utils/format'
import { SZU_PALETTE } from '../utils/themePalette'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import LeaveFormModals from '../components/leave/LeaveFormModals.vue'

const LeaveAnalyticsBanner = defineAsyncComponent({
  loader: () => import('../components/leave/LeaveAnalyticsBanner.vue'),
  delay: 120,
})

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['refresh-user'])
const { isTeacher, myStudentId, myAccountNo, myDisplayName } = useCurrentUser(() => props.currentUser)

const LEAVE_TYPES = [
  ['COMPETITION', '学科竞赛/公假'],
  ['SICK', '病假'],
  ['PERSONAL', '事假'],
]

const TYPE_META = {
  COMPETITION: { label: '学科竞赛/公假', shortLabel: '竞赛公假', tone: 'tech', color: SZU_PALETTE.aiBlue },
  SICK: { label: '病假', shortLabel: '病假', tone: 'accent', color: SZU_PALETTE.szuRed },
  PERSONAL: { label: '事假', shortLabel: '事假', tone: 'brass', color: SZU_PALETTE.szuGold },
  OFFICIAL: { label: '公务假', shortLabel: '公务假', tone: 'jade', color: SZU_PALETTE.aiCyan },
}

const STATUS_META = {
  PENDING: { teacherLabel: '待我审批', studentLabel: '待教师批复', tone: 'brass', ruleClass: 'is-rule-pending' },
  APPROVED: { teacherLabel: '外出未销假', studentLabel: '已批准 · 待销假', tone: 'tech', ruleClass: 'is-rule-approved' },
  REPORTED_BACK: { teacherLabel: '已销假归档', studentLabel: '已销假归档', tone: 'jade', ruleClass: 'is-rule-reported' },
  REJECTED: { teacherLabel: '已驳回', studentLabel: '已驳回', tone: 'accent', ruleClass: 'is-rule-rejected' },
}

const VALID_STATUS_KEYS = new Set(['ALL', 'PENDING', 'APPROVED', 'REPORTED_BACK', 'REJECTED'])

const typeMeta = (t) => TYPE_META[String(t || 'PERSONAL').toUpperCase()] || TYPE_META.PERSONAL
const statusMeta = (s) => STATUS_META[String(s || 'PENDING').toUpperCase()] || STATUS_META.PENDING
const statusDisplayLabel = (s) => (isTeacher.value ? statusMeta(s).teacherLabel : statusMeta(s).studentLabel)

const loading = ref(false)
const switchingGrade = ref(false)
const loadError = ref(null)
const rawLeaves = ref([])
const openActivities = ref([])
const serverOverdueCount = ref(null)
const monthlyTypeTrend = ref([])
const viewMode = ref('cards')
const statusFilter = ref('ALL')
const overdueOnly = ref(false)
const typeFilter = ref('ALL')
const monthFilter = ref('')
const onlyMyMentees = ref(false)
const onlyConflicts = ref(false)
const searchInput = ref('')
const searchQuery = ref('')
const searchInputRef = ref(null)
const userPickedStatus = ref(false)
const busyLeaveId = ref(null)
const { copied: copiedOverdueReminder, copy: copyOverdueText } = useCopyFeedback({ duration: 2200 })

const showApplyModal = ref(false)
const applyDraft = ref(null)
const submittingLeave = ref(false)
const reviewTarget = ref(null)
const reviewSubmitting = ref(false)
const reportBackTarget = ref(null)
const reportBackSubmitting = ref(false)
const withdrawTarget = ref(null)
const withdrawSubmitting = ref(false)

const applyDebouncedSearch = debounce((val) => {
  searchQuery.value = String(val || '').trim()
}, 160)

watch(searchInput, (val) => {
  const trimmed = String(val || '').trim()
  if (!trimmed) {
    applyDebouncedSearch.cancel()
    searchQuery.value = ''
    return
  }
  applyDebouncedSearch(trimmed)
})

const leaves = computed(() => {
  let list = rawLeaves.value
  if (!isTeacher.value) {
    if (myStudentId.value) list = list.filter((l) => Number(l.student_id) === Number(myStudentId.value))
    else if (myAccountNo.value) list = list.filter((l) => !l.student_no || String(l.student_no) === String(myAccountNo.value))
  }
  return list
})

const filterLeaveTypes = computed(() => {
  const hasOfficial =
    typeFilter.value === 'OFFICIAL' ||
    leaves.value.some((l) => String(l.leave_type || '').toUpperCase() === 'OFFICIAL')
  return hasOfficial ? [...LEAVE_TYPES, ['OFFICIAL', '公务假']] : LEAVE_TYPES
})

const pageTitle = computed(() => (isTeacher.value ? '请假审批与销假督导台' : '我的请假申请与销假'))
const pageRoleTag = computed(() => (isTeacher.value ? '班级请假审批与销假督导' : '个人请假申报与返校销假'))
const countByStatus = (s) => leaves.value.filter((l) => String(l.approval_status || '').toUpperCase() === s).length
const hasConflictingActivities = (item) => Array.isArray(item?.conflicting_activities) && item.conflicting_activities.length > 0
const isOverdueLeave = (item) => Boolean(item?.is_overdue_report_back)

const pendingCount = computed(() => countByStatus('PENDING'))
const approvedOnlyCount = computed(() => countByStatus('APPROVED'))
const reportedBackCount = computed(() => countByStatus('REPORTED_BACK'))
const rejectedCount = computed(() => countByStatus('REJECTED'))
const overdueLeaves = computed(() => leaves.value.filter(isOverdueLeave))
const overdueCount = computed(() =>
  serverOverdueCount.value !== null ? serverOverdueCount.value : overdueLeaves.value.length,
)
const myMenteeCount = computed(() => leaves.value.filter((l) => Boolean(l.is_my_mentee)).length)
const conflictCount = computed(() => leaves.value.filter(hasConflictingActivities).length)
const linkedExemptionCount = computed(() => leaves.value.filter((l) => Boolean(l.activity_id)).length)

const statusTabs = computed(() => {
  if (isTeacher.value) {
    return [
      { key: 'PENDING', label: '待我审批', count: pendingCount.value },
      { key: 'APPROVED', label: '外出未销假', count: approvedOnlyCount.value },
      { key: 'REPORTED_BACK', label: '已销假归档', count: reportedBackCount.value },
      { key: 'REJECTED', label: '已驳回', count: rejectedCount.value },
      { key: 'ALL', label: '全部记录', count: leaves.value.length },
    ]
  }
  return [
    { key: 'ALL', label: '全部记录', count: leaves.value.length },
    { key: 'PENDING', label: '待教师批复', count: pendingCount.value },
    { key: 'APPROVED', label: '已批准 · 待销假', count: approvedOnlyCount.value },
    { key: 'REPORTED_BACK', label: '已销假归档', count: reportedBackCount.value },
    { key: 'REJECTED', label: '已驳回', count: rejectedCount.value },
  ]
})

const activeTabValue = computed(() => (overdueOnly.value ? '__OVERDUE__' : statusFilter.value))

function handleStatusTabChange(nextKey) {
  userPickedStatus.value = true
  overdueOnly.value = false
  statusFilter.value = nextKey
}

function toggleOverdueOnly() {
  userPickedStatus.value = true
  if (overdueOnly.value) {
    overdueOnly.value = false
    statusFilter.value = 'ALL'
  } else {
    overdueOnly.value = true
    statusFilter.value = 'ALL'
  }
}

function applyDefaultStatusFilter() {
  if (userPickedStatus.value) return
  overdueOnly.value = false
  if (isTeacher.value) {
    const effectivePending = onlyMyMentees.value
      ? leaves.value.filter((l) => Boolean(l.is_my_mentee) && String(l.approval_status || '').toUpperCase() === 'PENDING').length
      : pendingCount.value
    statusFilter.value = effectivePending > 0 ? 'PENDING' : 'ALL'
  } else {
    statusFilter.value = 'ALL'
  }
}

function clearSearch(refocus = false) {
  applyDebouncedSearch.cancel()
  searchInput.value = ''
  searchQuery.value = ''
  if (refocus) searchInputRef.value?.focus()
}

function toggleOnlyMyMentees() {
  onlyMyMentees.value = !onlyMyMentees.value
  if (isTeacher.value && onlyMyMentees.value && filteredLeaves.value.length === 0 && myMenteeCount.value > 0) {
    userPickedStatus.value = true
    overdueOnly.value = false
    statusFilter.value = 'ALL'
    typeFilter.value = 'ALL'
    monthFilter.value = ''
    onlyConflicts.value = false
    clearSearch()
  }
}

function toggleOnlyConflicts() {
  onlyConflicts.value = !onlyConflicts.value
  if (isTeacher.value && onlyConflicts.value && filteredLeaves.value.length === 0 && conflictCount.value > 0) {
    userPickedStatus.value = true
    overdueOnly.value = false
    statusFilter.value = 'ALL'
    typeFilter.value = 'ALL'
    monthFilter.value = ''
  }
}

function handleBannerFilterSelect(payload) {
  if (!payload || typeof payload !== 'object') return
  userPickedStatus.value = true
  if (payload.overdueOnly === true) {
    overdueOnly.value = true
    statusFilter.value = 'ALL'
  } else if (payload.overdueOnly === false && overdueOnly.value) {
    overdueOnly.value = false
  }
  if (payload.status !== undefined) {
    const normalized = String(payload.status || 'ALL').toUpperCase()
    if (VALID_STATUS_KEYS.has(normalized)) {
      overdueOnly.value = false
      statusFilter.value = normalized
    }
  }
  if (payload.leaveType !== undefined) {
    const normalizedType = String(payload.leaveType || 'ALL').toUpperCase()
    typeFilter.value = normalizedType in TYPE_META ? normalizedType : 'ALL'
  }
  if (payload.month !== undefined) {
    monthFilter.value = String(payload.month || '').trim()
  }
}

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
  () => Boolean(loadError.value) && leaves.value.length === 0 && !switchingGrade.value,
)

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return
  runWithoutUrlSync(() => {
    if (ctx.overdueOnly !== undefined) {
      userPickedStatus.value = true
      overdueOnly.value = Boolean(ctx.overdueOnly)
      if (overdueOnly.value) statusFilter.value = 'ALL'
    }
    if (!overdueOnly.value && ctx.status !== undefined) {
      const normalized = String(ctx.status || 'ALL').toUpperCase()
      if (VALID_STATUS_KEYS.has(normalized)) {
        userPickedStatus.value = true
        statusFilter.value = normalized
      }
    }
    const rawType = ctx.leaveType ?? ctx.type
    if (rawType !== undefined) {
      const normalizedType = String(rawType || 'ALL').toUpperCase()
      typeFilter.value = normalizedType in TYPE_META ? normalizedType : 'ALL'
    }
    const rawSearch = ctx.search ?? ctx.keyword
    if (typeof rawSearch === 'string') {
      applyDebouncedSearch.cancel()
      const trimmed = rawSearch.trim()
      searchInput.value = trimmed
      searchQuery.value = trimmed
    }
    if (typeof ctx.month === 'string') {
      monthFilter.value = ctx.month.trim()
    }
    if (isTeacher.value && typeof ctx.onlyMyMentees === 'boolean') {
      onlyMyMentees.value = ctx.onlyMyMentees
    }
  })
}

function restoreLeavesFromUrl() {
  const snap = readUrlParams({ isTeacher: isTeacher.value })
  if (snap.hasExplicitModule && snap.module !== 'leaves') return

  let strippedUnauthorizedTab = false

  runWithoutUrlSync(() => {
    if (snap.overdue) {
      userPickedStatus.value = true
      overdueOnly.value = true
      statusFilter.value = 'ALL'
    } else if (snap.status && VALID_STATUS_KEYS.has(snap.status)) {
      userPickedStatus.value = true
      overdueOnly.value = false
      statusFilter.value = snap.status
    }

    const rawTab = String(snap.tab || '').trim().toLowerCase()
    if (rawTab) {
      if (rawTab === 'table') {
        if (isTeacher.value) {
          viewMode.value = 'table'
        } else {
          viewMode.value = 'cards'
          strippedUnauthorizedTab = true
        }
      } else if (rawTab === 'cards') {
        viewMode.value = 'cards'
      }
    }

    if (snap.q) {
      applyDebouncedSearch.cancel()
      searchInput.value = snap.q
      searchQuery.value = snap.q
    }
  })

  if (strippedUnauthorizedTab) {
    syncUrlParams({ tab: null }, { isTeacher: false })
  }
}

function syncLeaveUrl() {
  if (!urlSyncReady || suppressUrlSyncDepth > 0) return
  const currentSnap = readUrlParams({ isTeacher: isTeacher.value })
  if (currentSnap.hasExplicitModule && currentSnap.module !== 'leaves') return

  const statusParam =
    !overdueOnly.value && userPickedStatus.value && statusFilter.value !== 'ALL'
      ? statusFilter.value
      : null
  const tabParam = isTeacher.value && viewMode.value === 'table' ? 'table' : null
  syncUrlParams(
    {
      status: statusParam,
      overdue: overdueOnly.value ? true : null,
      tab: tabParam,
      q: searchQuery.value || null,
    },
    { isTeacher: isTeacher.value },
  )
}

watch(isTeacher, (teacher) => {
  runWithoutUrlSync(() => {
    userPickedStatus.value = false
    overdueOnly.value = false
    onlyMyMentees.value = false
    onlyConflicts.value = false
    monthFilter.value = ''
    if (!teacher) viewMode.value = 'cards'
    applyDefaultStatusFilter()
    if (props.initialContext) applyInitialContext(props.initialContext)
  })
  if (urlSyncReady && !teacher) {
    syncUrlParams({ tab: null }, { isTeacher: false })
  }
}, { immediate: true })

watch([statusFilter, overdueOnly, viewMode, searchQuery], () => {
  syncLeaveUrl()
})

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)

const filteredLeaves = computed(() => {
  const kw = searchQuery.value.toLowerCase()
  const monthTarget = monthFilter.value
  return leaves.value.filter((item) => {
    if (isTeacher.value && onlyMyMentees.value && !item.is_my_mentee) return false
    if (isTeacher.value && onlyConflicts.value && !hasConflictingActivities(item)) return false
    if (overdueOnly.value) {
      if (!isOverdueLeave(item)) return false
    } else if (statusFilter.value !== 'ALL' && item.approval_status !== statusFilter.value) {
      return false
    }
    if (typeFilter.value !== 'ALL' && String(item.leave_type || '').toUpperCase() !== typeFilter.value) return false
    if (monthTarget) {
      const itemMonth = String(item.start_time || item.created_at || '').slice(0, 7)
      if (itemMonth !== monthTarget) return false
    }
    if (kw) {
      const conflictTitles = Array.isArray(item.conflicting_activities)
        ? item.conflicting_activities.map((a) => a?.title || '').join(' ')
        : ''
      const haystack = `${item.leave_no || ''} ${item.real_name || item.student_name || ''} ${item.student_no || ''} ${item.destination || ''} ${item.reason || ''} ${item.activity_title || ''} ${item.mentor_name || ''} ${item.return_note || ''} ${conflictTitles}`.toLowerCase()
      if (!haystack.includes(kw)) return false
    }
    return true
  })
})

const STATUS_SORT_ORDER = {
  PENDING: 1,
  APPROVED: 2,
  REPORTED_BACK: 3,
  REJECTED: 4,
}

function parseLeaveTimeMs(raw) {
  if (!raw) return 0
  const ms = new Date(String(raw).replace(' ', 'T')).getTime()
  return Number.isFinite(ms) ? ms : 0
}

function resolveLeaveDurationDays(item) {
  const hours = Number(item?.leave_hours)
  if (Number.isFinite(hours) && hours > 0) return hours / 24
  const startMs = parseLeaveTimeMs(item?.start_time)
  const endMs = parseLeaveTimeMs(item?.end_time)
  if (startMs > 0 && endMs >= startMs) return (endMs - startMs) / 86400000
  return 0
}

const {
  sortKey: tableSortKey,
  sortDir: tableSortDir,
  sortedRows: sortedTableLeaves,
  toggleSort: toggleTableSort,
  getAriaSort: getTableAriaSort,
  resetSort: resetTableSort,
} = useTableSort(filteredLeaves, {
  defaultKey: '',
  defaultDir: 'desc',
  accessors: {
    submittedAt: (item) => parseLeaveTimeMs(item?.created_at || item?.start_time) || Number(item?.leave_id || 0),
    duration: (item) => resolveLeaveDurationDays(item),
    status: (item) => STATUS_SORT_ORDER[String(item?.approval_status || '').toUpperCase()] ?? 99,
  },
})

usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !showApplyModal.value &&
    !reviewTarget.value &&
    !reportBackTarget.value &&
    !withdrawTarget.value,
})

const hasActiveFilter = computed(() =>
  overdueOnly.value ||
  statusFilter.value !== 'ALL' ||
  typeFilter.value !== 'ALL' ||
  Boolean(monthFilter.value) ||
  Boolean(searchQuery.value) ||
  (isTeacher.value && (onlyMyMentees.value || onlyConflicts.value)),
)

const emptyLeaveCopy = computed(() => {
  if (overdueOnly.value) {
    return {
      title: isTeacher.value ? '当前没有逾期未销假的学生' : '您当前没有逾期未销假的假条',
      description: isTeacher.value
        ? '所有已过返校时间的请假单均已完成核验销假，可切换查看全部记录'
        : '所有已批准的请假均按期返校销假，保持良好守纪记录',
    }
  }
  if (isTeacher.value && onlyMyMentees.value && myMenteeCount.value === 0) {
    return { title: '名下指导学生暂无请假记录', description: '当前班级下您指导的学生未提交过请假申请，可取消勾选查看全班记录' }
  }
  if (isTeacher.value && onlyConflicts.value && conflictCount.value === 0) {
    return { title: '当前没有活动日程冲突的请假单', description: '所有请假记录均未与班级活动时段发生重叠' }
  }
  if (searchQuery.value) {
    return { title: '没有找到匹配的请假记录', description: '试试更换姓名、单号或目的地关键词，或重置筛选查看全部记录' }
  }
  if (statusFilter.value === 'PENDING' && typeFilter.value === 'ALL' && !onlyMyMentees.value && !monthFilter.value) {
    return {
      title: isTeacher.value ? '目前没有待审批的请假单' : '目前没有待批复的请假申请',
      description: isTeacher.value ? '当前班级待审批请假单均已处理完毕' : '您提交的请假申请均已批复',
    }
  }
  if (statusFilter.value === 'APPROVED' && typeFilter.value === 'ALL' && !onlyMyMentees.value && !monthFilter.value) {
    return {
      title: isTeacher.value ? '当前没有外出未销假的学生' : '当前没有待返校销假的请假单',
      description: isTeacher.value ? '已获批外出的同学均已完成返校销假' : '所有已批准的请假均已完成返校销假',
    }
  }
  if (hasActiveFilter.value) {
    return { title: '没有符合条件的请假记录', description: '切换筛选条件或重置筛选，即可查看全部记录' }
  }
  return {
    title: isTeacher.value ? '目前班级暂无请假记录' : '您目前还没有请假申请记录',
    description: !isTeacher.value
      ? '需要外出参赛、就医或因事请假时，点击上方「提交请假申请」即可线上办理'
      : '同学提交请假申请后，将同步汇总至此处等待审批与销假督导',
  }
})

function resetLeaveFilters() {
  userPickedStatus.value = true
  overdueOnly.value = false
  statusFilter.value = 'ALL'
  typeFilter.value = 'ALL'
  monthFilter.value = ''
  onlyMyMentees.value = false
  onlyConflicts.value = false
  clearSearch()
  resetTableSort()
}

function formatOverdueHours(hours) {
  const num = Number(hours)
  if (!Number.isFinite(num) || num <= 0) return '0'
  const rounded = Math.round(num * 10) / 10
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1)
}

function formatOverdueBadge(item) {
  const hrs = formatOverdueHours(item?.overdue_hours)
  return Number(hrs) > 0 ? `逾期 ${hrs} 小时未销假` : '已逾期未销假'
}

function formatLeaveHours(hours) {
  const num = Number(hours)
  if (!Number.isFinite(num) || num <= 0) return ''
  const rounded = Math.round(num * 10) / 10
  return Number.isInteger(rounded) ? `${rounded} 小时` : `${rounded.toFixed(1)} 小时`
}

function formatReturnChannelLabel(item) {
  const channel = String(item?.return_channel || '').toUpperCase()
  if (channel === 'TEACHER_CONFIRM' || item?.return_confirm_by) {
    const teacherName = String(item?.return_confirm_teacher_name || '').trim()
    return teacherName ? `教师核验销假 · ${teacherName}` : '教师核验销假'
  }
  return '学生自助销假'
}

function conflictBadgeLabel(item) {
  const count = Array.isArray(item?.conflicting_activities) ? item.conflicting_activities.length : 0
  return count > 1 ? `日程冲突 · ${count} 场` : '日程冲突'
}

function formatConflictSummary(item) {
  if (!hasConflictingActivities(item)) return ''
  const list = item.conflicting_activities
  const first = cleanBookTitle(list[0]?.title || `活动 #${list[0]?.activity_id || ''}`)
  return list.length === 1
    ? `与《${first}》时段重叠，准假后可联动考勤免签`
    : `与《${first}》等 ${list.length} 场活动时段重叠，准假后可联动免签`
}

function formatConflictTooltip(item) {
  if (!hasConflictingActivities(item)) return ''
  return item.conflicting_activities
    .map((act) => `《${cleanBookTitle(act?.title || `活动 #${act?.activity_id || ''}`)}》`)
    .join('、')
}

function formatScheduleParts(start, end) {
  const full = formatDateRange(start, end)
  const sep = ' 至 '
  const idx = full.indexOf(sep)
  if (idx === -1) return { single: full, startPart: '', endPart: '' }
  return { single: '', startPart: full.slice(0, idx), endPart: full.slice(idx + sep.length) }
}

function formatDateTimeParts(raw) {
  const full = formatDateTime(raw)
  const spaceIdx = full.indexOf(' ')
  if (spaceIdx === -1) return { date: full, time: '' }
  return { date: full.slice(0, spaceIdx), time: full.slice(spaceIdx + 1) }
}

function buildLeaveTimeline(lv) {
  const st = String(lv?.approval_status || 'PENDING').toUpperCase()
  const isApproved = st === 'APPROVED'
  const isReported = st === 'REPORTED_BACK'
  const isRejected = st === 'REJECTED'
  const isOverdue = isOverdueLeave(lv)
  return [
    { key: 'submitted', label: '已提交', state: 'done', detail: lv.created_at ? formatDateTime(lv.created_at) : '已登记' },
    {
      key: 'reviewed',
      label: '教师批复',
      state: isRejected ? 'rejected' : isApproved || isReported ? 'done' : 'active',
      detail: isRejected ? '已驳回' : isApproved || isReported ? (lv.reviewed_at ? formatDateTime(lv.reviewed_at) : '已准假') : '审批中',
    },
    {
      key: 'away',
      label: '准假外出',
      state: isRejected ? 'muted' : isApproved ? 'active' : isReported ? 'done' : 'pending',
      detail: isRejected ? '未通过' : isApproved ? '外出中' : isReported ? '已结束' : '待准假',
    },
    {
      key: 'reported',
      label: '返校销假',
      state: isRejected ? 'muted' : isReported ? 'done' : isOverdue ? 'rejected' : isApproved ? 'active' : 'pending',
      detail: isRejected
        ? '已终止'
        : isReported
          ? (lv.report_back_time ? formatDateTime(lv.report_back_time) : '已销假')
          : isOverdue
            ? `逾期 ${formatOverdueHours(lv.overdue_hours)} 小时`
            : isApproved
              ? '待销假'
              : '待完成',
    },
  ]
}

const isMyOwnLeave = (item) =>
  !isTeacher.value && (myStudentId.value === null || Number(item.student_id) === Number(myStudentId.value))
const canStudentReportBack = (item) => isMyOwnLeave(item) && item.approval_status === 'APPROVED'
const canStudentWithdraw = (item) => isMyOwnLeave(item) && item.approval_status === 'PENDING'
const canStudentResubmit = (item) => isMyOwnLeave(item) && item.approval_status === 'REJECTED'
const canTeacherAssistReportBack = (item) => isTeacher.value && item.approval_status === 'APPROVED'

const openCreateLeaveModal = () => {
  if (!isTeacher.value && !submittingLeave.value) {
    applyDraft.value = null
    showApplyModal.value = true
  }
}

const openResubmitLeaveModal = (leave) => {
  if (!canStudentResubmit(leave) || submittingLeave.value) return
  applyDraft.value = leave
  showApplyModal.value = true
}

const closeApplyModal = () => {
  showApplyModal.value = false
  applyDraft.value = null
}

const openReviewDialog = (leave, decision) => {
  if (!isTeacher.value || reviewSubmitting.value || !leave?.leave_id || busyLeaveId.value === leave.leave_id) return
  reviewTarget.value = { leave, decision }
}

const openReportBackDialog = (leave) => {
  if (!leave?.leave_id || reportBackSubmitting.value || busyLeaveId.value === leave.leave_id) return
  if (!canTeacherAssistReportBack(leave) && !canStudentReportBack(leave)) return
  reportBackTarget.value = leave
}

const openWithdrawDialog = (leave) => {
  if (!canStudentWithdraw(leave) || withdrawSubmitting.value || busyLeaveId.value === leave.leave_id) return
  withdrawTarget.value = leave
}

async function copyOverdueReminderList() {
  if (!isTeacher.value) return
  const scoped = onlyMyMentees.value
    ? overdueLeaves.value.filter((item) => Boolean(item.is_my_mentee))
    : overdueLeaves.value
  const targets = scoped.length > 0 ? scoped : overdueLeaves.value
  if (!targets.length) {
    pushToast({ type: 'info', title: '暂无逾期未销假记录', message: '当前班级学生均已按期返校销假' })
    return
  }
  const nowStr = formatDateTime(new Date())
  const lines = targets.map((lv, idx) => {
    const name = lv.real_name || lv.student_name || '未命名学生'
    const stuNo = lv.student_no ? `（${lv.student_no}）` : ''
    const dueTime = formatDateTime(lv.end_time)
    const overdueTxt = formatOverdueHours(lv.overdue_hours)
    const contact = lv.emergency_contact || '未登记'
    return `${idx + 1}. ${name}${stuNo}｜应返校：${dueTime}｜已逾期 ${overdueTxt} 小时｜紧急联系人：${contact}`
  })
  const text = [
    `【未销假返校催办名单】（共 ${targets.length} 人，统计时间：${nowStr}）`,
    ...lines,
    '请以上同学返校后尽快登录系统办理返校销假，或联系指导教师/辅导员核验销假。',
  ].join('\n')

  return copyOverdueText(text, {
    successToast: {
      type: 'success',
      title: '已复制未销假催办名单',
      message: `已复制 ${targets.length} 条逾期未销假学生信息，可直接粘贴至班级群催办`,
    },
    errorToast: {
      type: 'warning',
      title: '复制失败',
      message: '当前浏览器环境限制剪贴板写入，请手动核对逾期未销假名单',
    },
  })
}

const notifyError = (err, title, fallback) => {
  const message = extractErrorMessage(err, fallback)
  if (message) pushToast({ type: 'danger', title, message })
}

let requestSeq = 0

async function loadLeaves() {
  const seq = ++requestSeq
  loading.value = true
  try {
    const res = await api.get('/governance/leaves')
    if (seq !== requestSeq) return
    loadError.value = null
    const root = res?.data && !Array.isArray(res.data) ? res.data : res
    rawLeaves.value = Array.isArray(root)
      ? root
      : Array.isArray(root?.leaves || root?.items)
        ? root?.leaves || root?.items
        : []
    openActivities.value = Array.isArray(root?.open_activities || root?.activities)
      ? root?.open_activities || root?.activities
      : []
    serverOverdueCount.value =
      root && !Array.isArray(root) && root.overdue_count !== undefined && root.overdue_count !== null
        ? Number(root.overdue_count)
        : null
    monthlyTypeTrend.value = Array.isArray(root?.monthly_type_trend) ? root.monthly_type_trend : []
    applyDefaultStatusFilter()
  } catch (err) {
    if (seq === requestSeq && err?.code !== 'REQUEST_ABORTED') {
      loadError.value = buildLoadError(err, '加载请假记录失败，请检查网络连接或稍后重试')
      notifyError(err, '加载请假记录失败', '请稍后重试')
    }
  } finally {
    if (seq === requestSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
}

function retryLoadLeaves() {
  if (loading.value) return
  loadLeaves()
}

async function handleCreateLeave(payload) {
  if (isTeacher.value || submittingLeave.value) return
  const wasResubmit = Boolean(applyDraft.value)
  submittingLeave.value = true
  try {
    const res = await api.post('/governance/leaves', payload)
    showApplyModal.value = false
    applyDraft.value = null
    pushToast({
      type: 'success',
      title: wasResubmit ? '请假申请已修改并重提' : '请假申请已提交',
      message: res?.message || '已发送给指导教师审批',
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, wasResubmit ? '重新提交请假失败' : '提交请假失败', '请核对起止时间及填写内容')
  } finally {
    submittingLeave.value = false
  }
}

async function submitReviewDecision({ leave, decision, comment }) {
  if (!isTeacher.value || reviewSubmitting.value || !leave?.leave_id || busyLeaveId.value === leave.leave_id) return
  reviewSubmitting.value = true
  busyLeaveId.value = leave.leave_id
  try {
    const res = await api.post(`/governance/leaves/${leave.leave_id}/review`, {
      decision, approval_status: decision, status: decision, review_comment: comment, comment,
    })
    reviewTarget.value = null
    pushToast({
      type: 'success',
      title: decision === 'APPROVED' ? '已批准该请假单' : '已驳回该请假单',
      message: res?.message || '审批结果已保存',
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '审批操作失败', '请检查当前角色权限')
  } finally {
    reviewSubmitting.value = false
    busyLeaveId.value = null
  }
}

async function submitReportBack({ leave, return_note }) {
  if (!leave?.leave_id || reportBackSubmitting.value || busyLeaveId.value === leave.leave_id) return
  reportBackSubmitting.value = true
  busyLeaveId.value = leave.leave_id
  try {
    const payload = return_note ? { return_note } : {}
    const res = await reportBackLeave(leave.leave_id, payload)
    reportBackTarget.value = null
    pushToast({
      type: 'success',
      title: isTeacher.value ? '已核验返校并销假' : '返校销假成功',
      message: res?.message || `请假单 ${leave.leave_no} 已完成销假登记`,
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '销假操作失败', '请稍后重试')
  } finally {
    reportBackSubmitting.value = false
    busyLeaveId.value = null
  }
}

async function submitWithdraw(leave) {
  if (!leave?.leave_id || withdrawSubmitting.value || busyLeaveId.value === leave.leave_id) return
  withdrawSubmitting.value = true
  busyLeaveId.value = leave.leave_id
  try {
    const res = await withdrawLeaveRequest(leave.leave_id)
    withdrawTarget.value = null
    pushToast({
      type: 'success',
      title: '已撤回待审请假申请',
      message: res?.message || `请假单 ${leave.leave_no || `LV-${leave.leave_id}`} 已撤回`,
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '撤回请假申请失败', '该假条可能已进入审批终态')
  } finally {
    withdrawSubmitting.value = false
    busyLeaveId.value = null
  }
}

watch(() => authState.activeClassId, (nextCid, prevCid) => {
  if (nextCid !== prevCid) {
    switchingGrade.value = true
    loadError.value = null
    showApplyModal.value = false
    applyDraft.value = null
    reviewTarget.value = null
    reportBackTarget.value = null
    withdrawTarget.value = null
    userPickedStatus.value = false
    overdueOnly.value = false
    monthFilter.value = ''
    onlyConflicts.value = false
    clearSearch()
    resetTableSort()
    rawLeaves.value = []
    openActivities.value = []
    serverOverdueCount.value = null
    monthlyTypeTrend.value = []
    loadLeaves()
  }
})

useRoleRefresh(() => props.currentUser, () => {
  userPickedStatus.value = false
  overdueOnly.value = false
  monthFilter.value = ''
  loadLeaves()
}, { delay: 80 })

onMounted(() => {
  if (props.initialContext) applyInitialContext(props.initialContext)
  else restoreLeavesFromUrl()
  urlSyncReady = true
  loadLeaves()
})

onBeforeUnmount(() => {
  urlSyncReady = false
  requestSeq += 1
  applyDebouncedSearch.cancel()
})
</script>

<template>
  <div class="leave-page">
    <header class="leave-head ed-page-head ed-page-head--tech clip-reveal" style="--i: 0">
      <div class="head-title-group">
        <h1 class="display-title leave-title">{{ pageTitle }}</h1>
        <StatusBadge :tone="isTeacher ? 'accent' : 'tech'" dot :label="pageRoleTag" />
      </div>

      <div class="head-right">
        <div v-if="isTeacher" class="teacher-head-stats tabular-nums" aria-label="请假单状态概览">
          <span class="head-stat-cell"><span class="head-stat-label">待审批</span><strong class="text-brass">{{ pendingCount }}</strong></span>
          <span class="text-muted" aria-hidden="true">/</span>
          <span class="head-stat-cell"><span class="head-stat-label">外出未销假</span><strong class="text-tech">{{ approvedOnlyCount }}</strong></span>
          <span class="text-muted" aria-hidden="true">/</span>
          <span class="head-stat-cell"><span class="head-stat-label">已销假</span><strong class="text-jade">{{ reportedBackCount }}</strong></span>
          <template v-if="overdueCount > 0">
            <span class="text-muted" aria-hidden="true">·</span>
            <span class="head-stat-cell"><span class="head-stat-label">逾期未销假</span><strong class="text-danger">{{ overdueCount }}</strong></span>
          </template>
          <template v-if="conflictCount > 0">
            <span class="text-muted" aria-hidden="true">·</span>
            <span class="head-stat-cell"><span class="head-stat-label">日程冲突</span><strong class="text-accent">{{ conflictCount }}</strong></span>
          </template>
        </div>

        <button v-if="!isTeacher" type="button" class="ed-btn ed-btn--accent" @click="openCreateLeaveModal">
          <Plus :size="15" aria-hidden="true" /><span>提交请假申请</span>
        </button>

        <button type="button" class="ed-icon-btn" title="刷新列表" aria-label="刷新列表" :disabled="loading" @click="loadLeaves">
          <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <LeaveAnalyticsBanner
      :is-teacher="isTeacher"
      :my-display-name="myDisplayName"
      :leaves="leaves"
      :pending-count="pendingCount"
      :approved-only-count="approvedOnlyCount"
      :reported-back-count="reportedBackCount"
      :rejected-count="rejectedCount"
      :linked-exemption-count="linkedExemptionCount"
      :overdue-count="overdueCount"
      :monthly-trend="monthlyTypeTrend"
      :active-leave-type="typeFilter"
      :active-status="statusFilter"
      :active-overdue-only="overdueOnly"
      :active-month="monthFilter"
      @apply="openCreateLeaveModal"
      @filter-select="handleBannerFilterSelect"
    />

    <div class="filter-bar">
      <div class="status-filter-row">
        <EditorialTabs
          :model-value="activeTabValue"
          :items="statusTabs"
          class="filter-tabs"
          @update:model-value="handleStatusTabChange"
        />

        <button
          type="button"
          class="overdue-filter-chip"
          :class="{ 'has-overdue': overdueCount > 0, 'is-active': overdueOnly }"
          :aria-pressed="overdueOnly"
          @click="toggleOverdueOnly"
        >
          <AlertTriangle :size="13" aria-hidden="true" />
          <span>逾期未销假</span>
          <span v-if="overdueCount > 0" class="overdue-chip-badge tabular-nums">{{ overdueCount }}</span>
        </button>
      </div>

      <div class="filter-tools">
        <div class="search-wrap">
          <label class="sr-only" for="leave-search-input">搜索请假记录</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="leave-search-input"
            ref="searchInputRef"
            v-model="searchInput"
            name="leave_search"
            type="search"
            autocomplete="off"
            aria-keyshortcuts="/"
            class="ed-input search-input leave-search-input"
            :placeholder="isTeacher ? '搜学生、单号或去向' : '搜单号、去向或事由'"
          />
          <button v-if="searchInput" type="button" class="ed-search-clear" aria-label="清空搜索" @click="clearSearch(true)">
            <X :size="13" aria-hidden="true" />
          </button>
        </div>

        <button
          v-if="isTeacher"
          type="button"
          class="filter-chip-btn"
          :class="{ 'is-active-brass': onlyMyMentees }"
          :aria-pressed="onlyMyMentees"
          @click="toggleOnlyMyMentees"
        >
          <UserCheck :size="14" aria-hidden="true" />
          <span>仅看我指导的学生</span>
          <span class="chip-count tabular-nums">{{ myMenteeCount }}</span>
        </button>

        <button
          v-if="isTeacher && conflictCount > 0"
          type="button"
          class="filter-chip-btn"
          :class="{ 'is-active-accent': onlyConflicts }"
          :aria-pressed="onlyConflicts"
          @click="toggleOnlyConflicts"
        >
          <AlertTriangle :size="13" aria-hidden="true" />
          <span>日程冲突</span>
          <span class="chip-count tabular-nums">{{ conflictCount }}</span>
        </button>

        <button
          v-if="isTeacher && overdueCount > 0"
          type="button"
          class="filter-chip-btn is-copy-reminder"
          @click="copyOverdueReminderList"
        >
          <Check v-if="copiedOverdueReminder" :size="13" aria-hidden="true" />
          <Copy v-else :size="13" aria-hidden="true" />
          <span>{{ copiedOverdueReminder ? '已复制催办名单' : '复制未销假催办名单' }}</span>
        </button>

        <label class="sr-only" for="leave-type-filter">按请假类型筛选</label>
        <select id="leave-type-filter" v-model="typeFilter" name="leave_type_filter" class="ed-select type-select">
          <option value="ALL">全部请假类型</option>
          <option v-for="[val, text] in filterLeaveTypes" :key="val" :value="val">{{ text }}</option>
        </select>

        <div v-if="isTeacher" class="view-switch" role="group" aria-label="请假列表视图切换">
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'cards' }" :aria-pressed="viewMode === 'cards'" @click="viewMode = 'cards'">
            <LayoutGrid :size="13" aria-hidden="true" /><span>审批卡片</span>
          </button>
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'table' }" :aria-pressed="viewMode === 'table'" @click="viewMode = 'table'">
            <Table2 :size="13" aria-hidden="true" /><span>审批总表</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="leaves.length > 0 && hasActiveFilter" class="result-summary-bar">
      <div class="result-summary-left">
        <span class="mono-meta text-secondary tabular-nums">
          当前筛选命中 <strong>{{ filteredLeaves.length }}</strong> / {{ leaves.length }} 条请假记录
        </span>
        <span v-if="overdueOnly" class="active-filter-pill is-danger">仅看逾期未销假</span>
        <span v-if="monthFilter" class="active-filter-pill tabular-nums">
          月份：{{ monthFilter }}
          <button type="button" class="pill-dismiss-btn" aria-label="清除月份筛选" @click="monthFilter = ''">
            <X :size="11" aria-hidden="true" />
          </button>
        </span>
      </div>
      <button type="button" class="reset-inline-btn" @click="resetLeaveFilters">重置筛选</button>
    </div>

    <section class="leave-content-zone" :aria-label="pageTitle">
      <Transition name="leave-view-swap" mode="out-in">
        <SkeletonLoader
          v-if="switchingGrade || (loading && leaves.length === 0 && !loadError)"
          key="loading"
          variant="card-grid"
          :count="4"
          :label="switchingGrade ? '正在切换年级并加载请假记录…' : '正在加载请假记录'"
        />

        <div v-else-if="showLoadErrorState" key="error" class="empty-box">
          <EmptyState
            variant="document"
            :code="loadError.codeLabel"
            title="请假记录加载失败"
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
                :disabled="loading"
                :aria-busy="loading"
                @click="retryLoadLeaves"
              >
                <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
                <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
              </button>
            </template>
          </EmptyState>
        </div>

        <div v-else-if="!loading && filteredLeaves.length === 0" key="empty" class="empty-box">
          <EmptyState variant="document" :title="emptyLeaveCopy.title" :description="emptyLeaveCopy.description">
            <template v-if="hasActiveFilter" #action>
              <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetLeaveFilters">查看全部记录</button>
            </template>
            <template v-else-if="!isTeacher" #action>
              <button type="button" class="ed-btn ed-btn--accent" @click="openCreateLeaveModal">
                <Plus :size="15" aria-hidden="true" /><span>提交请假申请</span>
              </button>
            </template>
          </EmptyState>
        </div>

        <div v-else-if="viewMode === 'cards' || !isTeacher" key="cards" class="leave-bento-grid">
          <article
            v-for="(lv, idx) in filteredLeaves"
            :key="lv.leave_id"
            class="leave-bento-card stagger-item"
            :class="[
              statusMeta(lv.approval_status).ruleClass,
              {
                'has-conflict': hasConflictingActivities(lv),
                'is-overdue-card': isOverdueLeave(lv),
              },
            ]"
            :style="{ '--i': Math.min(idx, 8) }"
          >
            <header class="leave-card-header">
              <div class="header-meta">
                <StatusBadge :tone="typeMeta(lv.leave_type).tone" :label="typeMeta(lv.leave_type).label" size="sm" />
                <span class="strip-no mono-meta tabular-nums">{{ lv.leave_no || `LV-${lv.leave_id}` }}</span>
                <template v-if="isTeacher">
                  <span class="strip-applicant">
                    <span class="applicant-name-inline">{{ lv.real_name || lv.student_name }}</span><span v-if="lv.dorm_room" class="applicant-dorm"> · {{ lv.dorm_room }}</span>
                  </span>
                  <span class="mentor-chip"><GraduationCap :size="13" class="chip-icon" aria-hidden="true" /><span>{{ lv.mentor_name || '暂未指定导师' }}</span></span>
                  <StatusBadge v-if="lv.is_my_mentee" tone="brass" size="sm" label="我指导" />
                </template>
              </div>
              <div class="header-status-group">
                <span v-if="isOverdueLeave(lv)" class="overdue-alert-pill tabular-nums" role="status">
                  <AlertTriangle :size="12" aria-hidden="true" />
                  <span>{{ formatOverdueBadge(lv) }}</span>
                </span>
                <StatusBadge class="card-status-badge" :tone="statusMeta(lv.approval_status).tone" :label="statusDisplayLabel(lv.approval_status)" dot />
              </div>
            </header>

            <div class="leave-card-body">
              <h2 class="leave-bento-headline">{{ typeMeta(lv.leave_type).shortLabel }} · 前往 {{ lv.destination }}</h2>

              <div class="leave-date-band">
                <Clock :size="15" class="date-icon" aria-hidden="true" />
                <span class="date-range-text tabular-nums">{{ formatDateRange(lv.start_time, lv.end_time) }}</span>
                <span v-if="formatLeaveHours(lv.leave_hours)" class="leave-hours-pill mono-meta tabular-nums">
                  共 {{ formatLeaveHours(lv.leave_hours) }}
                </span>
              </div>

              <p class="leave-bento-reason">{{ lv.reason }}</p>

              <div v-if="lv.activity_id" class="exempt-banner">
                <BookmarkCheck :size="15" class="banner-icon" aria-hidden="true" />
                <span class="banner-text">关联活动免考勤：<strong>《{{ cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`) }}》</strong></span>
              </div>

              <div v-if="hasConflictingActivities(lv)" class="conflict-callout" role="status" :title="formatConflictTooltip(lv)">
                <span class="conflict-tag"><AlertTriangle :size="12" aria-hidden="true" /><span>{{ conflictBadgeLabel(lv) }}</span></span>
                <span class="conflict-text">{{ formatConflictSummary(lv) }}</span>
              </div>

              <ol v-if="!isTeacher" class="leave-timeline" aria-label="请假审批与销假进度">
                <li v-for="step in buildLeaveTimeline(lv)" :key="step.key" class="timeline-node" :class="`is-${step.state}`">
                  <div class="timeline-head">
                    <span class="timeline-dot" aria-hidden="true"></span>
                    <strong class="timeline-label">{{ step.label }}</strong>
                  </div>
                  <div class="timeline-copy">
                    <span class="timeline-detail tabular-nums" :title="step.detail">{{ step.detail }}</span>
                  </div>
                </li>
              </ol>

              <div v-if="lv.review_comment || lv.report_back_time || lv.approval_status === 'REPORTED_BACK'" class="review-feedback-box">
                <p v-if="lv.review_comment" class="review-text">
                  <strong>{{ lv.reviewer_teacher_name || lv.reviewer_name || '审批教师意见' }}：</strong>{{ lv.review_comment }}
                </p>
                <div v-if="lv.report_back_time || lv.approval_status === 'REPORTED_BACK'" class="report-back-meta-block">
                  <p class="report-back-note tabular-nums">
                    <CheckCircle2 :size="14" class="note-icon" aria-hidden="true" />
                    <span v-if="lv.report_back_time">
                      已于 <span class="nowrap-piece">{{ formatDateTime(lv.report_back_time) }}</span> 返校销假归队
                    </span>
                    <span v-else>已完成返校销假归队</span>
                    <span class="return-channel-tag">
                      <ShieldCheck :size="12" aria-hidden="true" />
                      <span>{{ formatReturnChannelLabel(lv) }}</span>
                    </span>
                  </p>
                  <p v-if="lv.return_note" class="return-note-detail">
                    <strong>销假备注：</strong>{{ lv.return_note }}
                  </p>
                </div>
              </div>
            </div>

            <footer class="leave-card-foot">
              <div class="foot-contact-chips">
                <span v-if="!isTeacher && lv.mentor_name" class="contact-chip is-mentor"><GraduationCap :size="13" class="chip-icon" aria-hidden="true" /><span>指导导师：{{ lv.mentor_name }}</span></span>
                <span v-if="lv.emergency_contact" class="contact-chip tabular-nums" :title="lv.emergency_contact"><Phone :size="13" class="chip-icon" aria-hidden="true" /><span class="contact-chip-text">{{ lv.emergency_contact }}</span></span>
                <span v-if="lv.proof_file_name" class="contact-chip is-proof" :title="lv.proof_file_name"><Paperclip :size="13" class="chip-icon" aria-hidden="true" /><span class="contact-chip-text">{{ lv.proof_file_name }}</span></span>
              </div>

              <div class="foot-actions">
                <template v-if="isTeacher && lv.approval_status === 'PENDING'">
                  <button type="button" class="ed-btn ed-btn--tech ed-btn--sm" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'APPROVED')">
                    <Check :size="14" aria-hidden="true" /><span>批准请假</span>
                  </button>
                  <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'REJECTED')">
                    <X :size="14" aria-hidden="true" /><span>驳回</span>
                  </button>
                </template>
                <button
                  v-else-if="canTeacherAssistReportBack(lv)"
                  type="button"
                  class="ed-btn btn-sage ed-btn--sm"
                  :disabled="busyLeaveId === lv.leave_id"
                  :aria-busy="busyLeaveId === lv.leave_id"
                  @click="openReportBackDialog(lv)"
                >
                  <Undo2 :size="14" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '登记中…' : '确认返校' }}</span>
                </button>
                <button
                  v-else-if="canStudentReportBack(lv)"
                  type="button"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="busyLeaveId === lv.leave_id"
                  :aria-busy="busyLeaveId === lv.leave_id"
                  @click="openReportBackDialog(lv)"
                >
                  <Undo2 :size="14" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '提交销假中…' : '返校销假' }}</span>
                </button>
                <button
                  v-else-if="canStudentWithdraw(lv)"
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="busyLeaveId === lv.leave_id"
                  :aria-busy="busyLeaveId === lv.leave_id"
                  @click="openWithdrawDialog(lv)"
                >
                  <Trash2 :size="14" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '撤回中…' : '撤回申请' }}</span>
                </button>
                <button
                  v-else-if="canStudentResubmit(lv)"
                  type="button"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="submittingLeave"
                  @click="openResubmitLeaveModal(lv)"
                >
                  <RotateCcw :size="14" aria-hidden="true" /><span>修改并重提</span>
                </button>
              </div>
            </footer>
          </article>
        </div>

        <div v-else-if="isTeacher" key="table" class="ed-table-wrap table-surface">
          <table class="ed-table leave-table">
            <colgroup>
              <col class="col-no-type" />
              <col class="col-applicant" />
              <col class="col-schedule" />
              <col class="col-exempt" />
              <col class="col-status" />
              <col class="col-actions" />
            </colgroup>
            <thead>
              <tr>
                <th scope="col" :aria-sort="getTableAriaSort('submittedAt')">
                  <button
                    type="button"
                    class="th-sort-btn"
                    :class="{ 'is-sorted': tableSortKey === 'submittedAt' }"
                    title="按提交时间排序"
                    @click="toggleTableSort('submittedAt')"
                  >
                    <span>单号 / 提交时间</span>
                    <ArrowUp v-if="tableSortKey === 'submittedAt' && tableSortDir === 'asc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowDown v-else-if="tableSortKey === 'submittedAt' && tableSortDir === 'desc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowUpDown v-else :size="12" class="th-sort-icon" aria-hidden="true" />
                  </button>
                </th>
                <th scope="col">申请人 / 指导导师</th>
                <th scope="col" :aria-sort="getTableAriaSort('duration')">
                  <button
                    type="button"
                    class="th-sort-btn"
                    :class="{ 'is-sorted': tableSortKey === 'duration' }"
                    title="按请假天数排序"
                    @click="toggleTableSort('duration')"
                  >
                    <span>请假天数、去向与材料</span>
                    <ArrowUp v-if="tableSortKey === 'duration' && tableSortDir === 'asc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowDown v-else-if="tableSortKey === 'duration' && tableSortDir === 'desc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowUpDown v-else :size="12" class="th-sort-icon" aria-hidden="true" />
                  </button>
                </th>
                <th scope="col">关联活动 / 日程冲突</th>
                <th scope="col" :aria-sort="getTableAriaSort('status')">
                  <button
                    type="button"
                    class="th-sort-btn"
                    :class="{ 'is-sorted': tableSortKey === 'status' }"
                    title="按审批状态排序"
                    @click="toggleTableSort('status', 'asc')"
                  >
                    <span>审批状态与销假</span>
                    <ArrowUp v-if="tableSortKey === 'status' && tableSortDir === 'asc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowDown v-else-if="tableSortKey === 'status' && tableSortDir === 'desc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                    <ArrowUpDown v-else :size="12" class="th-sort-icon" aria-hidden="true" />
                  </button>
                </th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="lv in sortedTableLeaves"
                :key="lv.leave_id"
                :class="[
                  statusMeta(lv.approval_status).ruleClass,
                  {
                    'has-conflict-row': hasConflictingActivities(lv),
                    'is-overdue-row': isOverdueLeave(lv),
                  },
                ]"
              >
                <td>
                  <div class="no-type-cell">
                    <StatusBadge
                      :tone="typeMeta(lv.leave_type).tone"
                      :label="typeMeta(lv.leave_type).shortLabel"
                      :title="typeMeta(lv.leave_type).label"
                      size="sm"
                    />
                    <span class="mono-meta leave-no-sub tabular-nums">{{ lv.leave_no || `LV-${lv.leave_id}` }}</span>
                    <span
                      v-if="lv.created_at"
                      class="mono-meta leave-created-sub tabular-nums"
                      :title="`提交于 ${formatDateTime(lv.created_at)}`"
                    >
                      {{ formatDateTimeParts(lv.created_at).date }}
                    </span>
                  </div>
                </td>
                <td>
                  <div class="applicant-cell">
                    <div class="applicant-name-row">
                      <strong class="applicant-name">{{ lv.real_name || lv.student_name }}</strong>
                      <StatusBadge v-if="lv.is_my_mentee" tone="brass" size="sm" label="我指导" />
                    </div>
                    <div v-if="lv.student_no || lv.dorm_room" class="applicant-sub-meta mono-meta text-muted">
                      <span v-if="lv.student_no" class="nowrap-piece tabular-nums">{{ lv.student_no }}</span>
                      <span v-if="lv.student_no && lv.dorm_room" aria-hidden="true">·</span>
                      <span v-if="lv.dorm_room" class="nowrap-piece">{{ lv.dorm_room }}</span>
                    </div>
                    <span class="mentor-row-meta">
                      <span class="nowrap-piece">导师：{{ lv.mentor_name || '暂未指定' }}</span>
                    </span>
                  </div>
                </td>
                <td>
                  <div class="schedule-cell">
                    <div class="mono-meta schedule-time tabular-nums" :title="formatDateRange(lv.start_time, lv.end_time)">
                      <template v-if="formatScheduleParts(lv.start_time, lv.end_time).single">
                        <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).single }}</span>
                      </template>
                      <template v-else>
                        <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).startPart }} 至</span>
                        <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).endPart }}</span>
                      </template>
                      <span v-if="formatLeaveHours(lv.leave_hours)" class="schedule-hours-tag nowrap-piece">
                        ({{ formatLeaveHours(lv.leave_hours) }})
                      </span>
                    </div>
                    <div class="schedule-dest">
                      <span class="dest-tag" :title="lv.destination"><MapPin :size="12" class="chip-icon" aria-hidden="true" /><span class="dest-tag-text">{{ lv.destination }}</span></span>
                      <span class="text-muted dest-sep" aria-hidden="true">·</span>
                      <span class="dest-reason" :title="lv.reason">{{ lv.reason }}</span>
                    </div>
                    <div v-if="lv.emergency_contact || lv.proof_file_name" class="schedule-extra mono-meta">
                      <span v-if="lv.emergency_contact" class="extra-chip tabular-nums" :title="lv.emergency_contact"><Phone :size="11" class="chip-icon" aria-hidden="true" /><span class="extra-chip-text">{{ lv.emergency_contact }}</span></span>
                      <span v-if="lv.proof_file_name" class="extra-chip is-proof" :title="lv.proof_file_name"><Paperclip :size="11" class="chip-icon" aria-hidden="true" /><span class="extra-chip-text">{{ lv.proof_file_name }}</span></span>
                    </div>
                  </div>
                </td>
                <td>
                  <div v-if="lv.activity_id || hasConflictingActivities(lv)" class="exempt-cell">
                    <template v-if="lv.activity_id">
                      <span class="ed-tag is-tech">公假免签</span>
                      <span class="exempt-title" :title="cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`)">
                        {{ cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`) }}
                      </span>
                    </template>
                    <div v-if="hasConflictingActivities(lv)" class="conflict-callout is-table" role="status" :title="formatConflictTooltip(lv)">
                      <span class="conflict-tag is-compact"><AlertTriangle :size="11" aria-hidden="true" /><span>{{ conflictBadgeLabel(lv) }}</span></span>
                      <span class="conflict-text">{{ formatConflictSummary(lv) }}</span>
                    </div>
                  </div>
                  <span v-else class="mono-meta text-muted">—</span>
                </td>
                <td>
                  <div class="status-cell">
                    <StatusBadge :tone="statusMeta(lv.approval_status).tone" :label="statusDisplayLabel(lv.approval_status)" dot size="sm" />
                    <span v-if="isOverdueLeave(lv)" class="overdue-alert-pill is-table tabular-nums" role="status">
                      <AlertTriangle :size="11" aria-hidden="true" />
                      <span>{{ formatOverdueBadge(lv) }}</span>
                    </span>
                    <template v-if="lv.report_back_time || lv.approval_status === 'REPORTED_BACK'">
                      <div v-if="lv.report_back_time" class="mono-meta status-sub text-jade tabular-nums" :title="`${formatDateTime(lv.report_back_time)} 归队`">
                        <span class="nowrap-piece">{{ formatDateTimeParts(lv.report_back_time).date }}</span>
                        <span v-if="formatDateTimeParts(lv.report_back_time).time" class="nowrap-piece">{{ formatDateTimeParts(lv.report_back_time).time }} 归队</span>
                      </div>
                      <span class="table-return-channel">{{ formatReturnChannelLabel(lv) }}</span>
                      <span v-if="lv.return_note" class="table-return-note" :title="lv.return_note">{{ lv.return_note }}</span>
                    </template>
                  </div>
                </td>
                <td>
                  <div class="table-actions">
                    <template v-if="lv.approval_status === 'PENDING'">
                      <button type="button" class="ed-btn ed-btn--tech ed-btn--sm table-action-btn" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'APPROVED')">
                        <Check :size="13" aria-hidden="true" /><span>批准请假</span>
                      </button>
                      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm table-action-btn" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'REJECTED')">
                        <X :size="13" aria-hidden="true" /><span>驳回</span>
                      </button>
                    </template>
                    <button
                      v-else-if="lv.approval_status === 'APPROVED'"
                      type="button"
                      class="ed-btn btn-sage ed-btn--sm table-action-btn"
                      :disabled="busyLeaveId === lv.leave_id"
                      :aria-busy="busyLeaveId === lv.leave_id"
                      @click="openReportBackDialog(lv)"
                    >
                      <Undo2 :size="13" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '登记中…' : '确认返校' }}</span>
                    </button>
                    <span v-else class="mono-meta text-muted nowrap-piece table-archived-status">已归档</span>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Transition>
    </section>

    <LeaveFormModals
      :is-teacher="isTeacher"
      :my-display-name="myDisplayName"
      :open-activities="openActivities"
      :leave-types="LEAVE_TYPES"
      :type-meta="typeMeta"
      :show-apply="showApplyModal"
      :initial-draft="applyDraft"
      :submitting-leave="submittingLeave"
      :review-target="reviewTarget"
      :review-submitting="reviewSubmitting"
      :report-back-target="reportBackTarget"
      :report-back-submitting="reportBackSubmitting"
      :withdraw-target="withdrawTarget"
      :withdraw-submitting="withdrawSubmitting"
      @close-apply="closeApplyModal"
      @submit-create="handleCreateLeave"
      @close-review="reviewTarget = null"
      @submit-review="submitReviewDecision"
      @close-report-back="reportBackTarget = null"
      @confirm-report-back="submitReportBack"
      @close-withdraw="withdrawTarget = null"
      @confirm-withdraw="submitWithdraw"
    />
  </div>
</template>

<style scoped>
.leave-page { display: flex; flex-direction: column; gap: 24px; min-width: 0; }

.leave-head {
  align-items: center;
  gap: 14px 20px;
  padding-bottom: 16px;
}

.head-title-group,
.head-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.leave-title { font-size: clamp(1.6rem, 2.3vw, 2rem); color: var(--ink-primary); }

.teacher-head-stats {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
  padding: 6px 14px;
  min-height: 36px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  font-size: 13px;
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.head-stat-cell { display: inline-flex; align-items: baseline; gap: 5px; white-space: nowrap; flex-shrink: 0; }
.head-stat-label { color: var(--ink-secondary); font-size: 12.5px; white-space: nowrap; flex-shrink: 0; }
.text-danger { color: var(--danger); }
.head-right .ed-btn { flex-shrink: 0; }

.status-filter-row {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex: 1 1 auto;
  min-width: 0;
  flex-wrap: wrap;
}

.status-filter-row .filter-tabs {
  flex: 1 1 320px;
  min-width: 0;
}

.overdue-filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  margin-bottom: 6px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    transform 160ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.overdue-filter-chip:hover {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
  transform: translateY(-1px);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.overdue-filter-chip:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.overdue-filter-chip.has-overdue {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}

.overdue-filter-chip.is-active {
  background-color: var(--danger);
  border-color: var(--danger);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
}

.overdue-chip-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  background-color: var(--danger);
  color: var(--ink-on-brand);
}

.overdue-filter-chip.is-active .overdue-chip-badge {
  background-color: rgba(255, 255, 255, 0.22);
  color: var(--ink-on-brand);
}

.filter-tools {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.leave-search-input { width: 228px; padding-right: 34px; }

.filter-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    transform 160ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.filter-chip-btn:hover {
  background-color: var(--surface-hover);
  border-color: var(--border-strong);
  color: var(--ink-primary);
  transform: translateY(-1px);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.filter-chip-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.filter-chip-btn.is-active-brass { background-color: var(--brass-soft); border-color: var(--brass); color: var(--brass); }
.filter-chip-btn.is-active-accent { background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.filter-chip-btn.is-copy-reminder {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}
.filter-chip-btn.is-copy-reminder:hover {
  background-color: var(--danger);
  border-color: var(--danger);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), var(--shadow-xs);
}

.chip-count { padding: 0 5px; font-family: var(--font-mono); font-size: 11.5px; background-color: rgba(20, 28, 38, 0.06); white-space: nowrap; flex-shrink: 0; }
.filter-chip-btn.is-active-brass .chip-count { background-color: rgba(138, 106, 47, 0.16); }
.filter-chip-btn.is-active-accent .chip-count { background-color: rgba(122, 12, 53, 0.14); }

.type-select { width: 148px; height: 34px; font-size: 13px; flex-shrink: 0; }

.result-summary-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 8px 14px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  font-size: 12.5px;
}

.result-summary-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.active-filter-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 1px 8px;
  font-size: 12px;
  font-weight: 600;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
}

.active-filter-pill.is-danger {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}

.pill-dismiss-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  min-height: 18px;
  padding: 0;
  color: inherit;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-editorial),
    transform 140ms var(--ease-editorial);
}
.pill-dismiss-btn:hover { background-color: color-mix(in srgb, var(--tech-blue) 12%, transparent); }
.pill-dismiss-btn:active { transform: scale(0.92); }

.reset-inline-btn {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  text-decoration: underline;
  text-underline-offset: 3px;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: color 160ms var(--ease-editorial), transform 140ms var(--ease-editorial);
}
.reset-inline-btn:hover { color: var(--accent); }
.reset-inline-btn:active { transform: scale(0.97); }

.leave-content-zone { min-width: 0; }
.empty-box, .table-surface { border: 1px solid var(--border-default); background-color: var(--surface-card); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }
.table-surface { border-top: 2px solid var(--tech-blue); }

.leave-view-swap-enter-active {
  transition:
    opacity 210ms var(--ease-editorial),
    transform 230ms var(--ease-editorial);
}

.leave-view-swap-leave-active {
  transition:
    opacity 125ms var(--ease-in-fast),
    transform 125ms var(--ease-in-fast);
}

.leave-view-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.leave-view-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.is-rule-pending { --leave-tone: var(--brass); }
.is-rule-approved { --leave-tone: var(--tech-blue); }
.is-rule-reported { --leave-tone: var(--jade); }
.is-rule-rejected { --leave-tone: var(--accent); }

.leave-bento-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  min-width: 0;
}

.leave-bento-card {
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  transition:
    transform 220ms var(--ease-editorial),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.leave-bento-card.has-conflict {
  border-color: var(--accent-border);
  border-top-color: var(--accent);
}

.leave-bento-card.is-overdue-card {
  border-color: var(--danger-border);
  border-top-color: var(--danger);
}

.leave-bento-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-strong);
  border-top-color: var(--leave-tone, var(--tech-blue));
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.leave-bento-card.has-conflict:hover,
.leave-bento-card.is-overdue-card:hover {
  border-color: var(--border-shimmer-wine);
  border-top-color: var(--danger);
}

.leave-card-header,
.leave-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  flex-wrap: wrap;
  padding: 12px 18px;
  background-color: var(--bg-canvas);
}

.leave-card-header { border-bottom: 1px solid var(--border-default); }
.leave-card-foot { border-top: 1px solid var(--border-default); }

.header-meta, .foot-contact-chips { display: flex; align-items: center; gap: 8px 12px; flex-wrap: wrap; min-width: 0; flex: 1 1 auto; }
.header-status-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  flex-shrink: 0;
}
.card-status-badge { flex-shrink: 0; }
.strip-no { font-size: 12px; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.strip-applicant { display: inline-flex; align-items: baseline; flex-wrap: wrap; font-size: 14px; font-weight: 700; color: var(--ink-primary); min-width: 0; }
.applicant-name-inline { white-space: nowrap; flex-shrink: 0; }
.applicant-dorm { font-weight: 500; color: var(--ink-secondary); white-space: nowrap; flex-shrink: 0; }

.overdue-alert-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background-color: var(--danger);
  border: 1px solid var(--danger);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  flex-shrink: 0;
}

.overdue-alert-pill.is-table {
  padding: 1px 6px;
  font-size: 11.5px;
}

.mentor-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.chip-icon,
.banner-icon,
.note-icon { flex-shrink: 0; }

.leave-card-body {
  flex: 1;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.leave-bento-headline {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--ink-primary);
  overflow-wrap: break-word;
  transition: color 180ms var(--ease-editorial);
}

.leave-bento-card:hover .leave-bento-headline { color: var(--tech-blue); }
.leave-bento-card.has-conflict:hover .leave-bento-headline,
.leave-bento-card.is-overdue-card:hover .leave-bento-headline,
.leave-bento-card.is-rule-rejected:hover .leave-bento-headline { color: var(--accent-ink); }

.leave-date-band {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 7px 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  min-width: 0;
  transition: border-color 180ms var(--ease-editorial), background-color 180ms var(--ease-editorial);
}

.leave-bento-card:hover .leave-date-band {
  background-color: var(--bg-subtle);
  border-color: var(--border-default);
  border-top-color: var(--leave-tone, var(--tech-blue));
}

.date-icon { color: var(--leave-tone, var(--tech-blue)); flex-shrink: 0; }
.date-range-text { white-space: nowrap; }
.leave-hours-pill {
  margin-left: auto;
  padding: 1px 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  white-space: nowrap;
}

.leave-bento-reason { font-size: 14.5px; line-height: 1.62; color: var(--ink-secondary); overflow-wrap: break-word; }

.exempt-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 11px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  color: var(--tech-blue);
  font-size: 13px;
  line-height: 1.48;
  min-width: 0;
}

.exempt-banner .banner-icon { margin-top: 2px; }
.banner-text { min-width: 0; overflow-wrap: break-word; }

.conflict-callout {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  flex-wrap: wrap;
  padding: 10px 12px;
  background: linear-gradient(180deg, rgba(122, 12, 53, 0.06) 0%, var(--danger-soft) 100%);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), 0 1px 3px rgba(122, 12, 53, 0.06);
  font-size: 13px;
  line-height: 1.48;
  min-width: 0;
  transition: border-color 180ms var(--ease-editorial), box-shadow 200ms var(--ease-editorial);
}

.leave-bento-card:hover .conflict-callout {
  border-color: var(--border-shimmer-wine);
  border-top-color: var(--accent);
  box-shadow: var(--shadow-inset-top), 0 2px 8px -2px rgba(122, 12, 53, 0.14);
}

.conflict-callout.is-table {
  width: 100%;
  padding: 6px 7px;
  gap: 4px 6px;
  font-size: 11.5px;
  line-height: 1.4;
  box-shadow: none;
}

.conflict-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background-color: var(--accent);
  border: 1px solid var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), 0 1px 2px rgba(122, 12, 53, 0.16);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
  flex-shrink: 0;
}

.conflict-tag.is-compact { padding: 1px 6px; font-size: 11.5px; }
.conflict-text { flex: 1 1 160px; min-width: 0; font-weight: 600; color: var(--accent-ink); overflow-wrap: break-word; }
.conflict-callout.is-table .conflict-text { flex: 1 1 100%; }

.leave-timeline {
  list-style: none;
  margin: 2px 0 0;
  padding: 8px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
}

.timeline-node {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 5px 6px;
  border: 1px solid transparent;
  min-width: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.timeline-node:hover {
  background-color: var(--surface-card);
  border-color: var(--border-default);
  transform: translateY(-1px);
}

.timeline-head { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
.timeline-dot {
  width: 8px;
  height: 8px;
  flex-shrink: 0;
  border: 1px solid var(--border-strong);
  background-color: var(--surface-card);
  transition: transform 180ms var(--ease-editorial), box-shadow 180ms var(--ease-editorial);
}
.timeline-node.is-done .timeline-dot { background-color: var(--jade); border-color: var(--jade); box-shadow: 0 0 0 2px rgba(31, 106, 88, 0.14); }
.timeline-node.is-active .timeline-dot { background-color: var(--brass); border-color: var(--brass); box-shadow: 0 0 0 2px rgba(138, 106, 47, 0.22); }
.timeline-node.is-rejected .timeline-dot { background-color: var(--accent); border-color: var(--accent); box-shadow: 0 0 0 2px rgba(122, 12, 53, 0.18); }
.timeline-node:hover .timeline-dot { transform: scale(1.18); }
.timeline-copy { display: flex; flex-direction: column; min-width: 0; }
.timeline-label { font-size: 12px; font-weight: 600; line-height: 1.3; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; transition: color 180ms var(--ease-editorial); }
.timeline-node.is-muted .timeline-label, .timeline-node.is-pending .timeline-label { color: var(--ink-muted); }
.timeline-node:hover .timeline-label { color: var(--ink-primary); }
.timeline-detail {
  display: block;
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.35;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: color 180ms var(--ease-editorial);
}
.timeline-node.is-rejected .timeline-detail { color: var(--danger); font-weight: 600; }
.timeline-node:hover .timeline-detail { color: var(--ink-secondary); }

.review-feedback-box {
  margin-top: auto;
  padding: 9px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.leave-bento-card.is-rule-rejected .review-feedback-box { background-color: var(--accent-soft); }
.review-text { margin: 0; font-size: 13px; line-height: 1.55; color: var(--ink-secondary); overflow-wrap: break-word; }

.report-back-meta-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.report-back-note {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 6px 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--jade);
  flex-wrap: wrap;
}

.return-channel-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade);
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  white-space: nowrap;
}

.return-note-detail {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--ink-secondary);
  overflow-wrap: break-word;
}

.contact-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--ink-secondary); min-width: 0; max-width: 100%; }
.contact-chip.is-mentor { white-space: nowrap; flex-shrink: 0; }
.contact-chip.is-proof { color: var(--tech-blue); font-weight: 600; }
.contact-chip-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.foot-actions { display: inline-flex; align-items: center; gap: 8px; margin-left: auto; flex-shrink: 0; }
.foot-actions .ed-btn { flex-shrink: 0; }

.btn-sage { background-color: var(--jade-soft); color: var(--jade); border: 1px solid var(--jade-border); box-shadow: var(--shadow-inset-top); }
.btn-sage:hover:not(:disabled) { background-color: var(--jade); border-color: var(--jade); color: var(--ink-on-brand); box-shadow: var(--shadow-inset-brand), var(--shadow-xs); }
.btn-sage:active:not(:disabled) { box-shadow: var(--shadow-inset-press); }

.nowrap-piece { white-space: nowrap; flex-shrink: 0; }

.leave-table { table-layout: fixed; width: 100%; min-width: 980px; }
.leave-table .col-no-type { width: 14%; }
.leave-table .col-applicant { width: 17%; }
.leave-table .col-schedule { width: 23%; }
.leave-table .col-exempt { width: 17%; }
.leave-table .col-status { width: 15%; }
.leave-table .col-actions { width: 14%; }

.leave-table thead th {
  border-top: none;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-brand-navy);
  padding: 11px 12px;
  font-size: 12px;
}

.th-sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  font-weight: inherit;
  letter-spacing: inherit;
  line-height: 1.25;
  text-align: left;
  vertical-align: middle;
  cursor: pointer;
  white-space: nowrap;
  transition: color 140ms var(--ease-editorial);
}

.th-sort-btn > span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.th-sort-btn:hover,
.th-sort-btn.is-sorted {
  color: var(--tech-blue);
}

.th-sort-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.th-sort-icon {
  flex-shrink: 0;
  color: var(--ink-muted);
  opacity: 0.65;
  transition: color 140ms var(--ease-editorial), opacity 140ms var(--ease-editorial);
}

.th-sort-btn:hover .th-sort-icon,
.th-sort-btn.is-sorted .th-sort-icon {
  color: var(--tech-blue);
  opacity: 1;
}

.leave-table tbody td {
  padding: 13px 12px;
  vertical-align: top;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.leave-table tbody tr.is-rule-pending td {
  background-color: color-mix(in srgb, var(--brass-soft) 72%, var(--surface-card));
}

.leave-table tbody tr.has-conflict-row td {
  background-color: color-mix(in srgb, var(--accent-soft) 76%, var(--surface-card));
}

.leave-table tbody tr.is-overdue-row td {
  background-color: color-mix(in srgb, var(--danger-soft) 84%, var(--surface-card));
}

.leave-table tbody tr:hover td {
  background-color: var(--surface-hover);
  border-bottom-color: var(--border-hover-paper);
  box-shadow: var(--shadow-inset-top);
}

.leave-table tbody tr.is-rule-pending:hover td { background-color: var(--brass-soft); }
.leave-table tbody tr.has-conflict-row:hover td { background-color: var(--accent-soft); }
.leave-table tbody tr.is-overdue-row:hover td { background-color: var(--danger-soft); }

.no-type-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; }
.leave-no-sub { font-size: 11.5px; line-height: 1.35; color: var(--ink-secondary); white-space: nowrap; }
.leave-created-sub { font-size: 11px; line-height: 1.3; color: var(--ink-muted); white-space: nowrap; }

.applicant-cell { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.applicant-name-row { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 6px; min-width: 0; }
.applicant-name { font-size: 13.5px; font-weight: 600; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.applicant-sub-meta { display: flex; align-items: center; flex-wrap: wrap; column-gap: 4px; font-size: 11.5px; line-height: 1.35; min-width: 0; }
.mentor-row-meta { font-size: 12px; color: var(--ink-secondary); line-height: 1.35; min-width: 0; }

.schedule-cell { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.schedule-time { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 5px; row-gap: 1px; font-size: 12px; line-height: 1.35; color: var(--ink-primary); }
.schedule-hours-tag { color: var(--ink-muted); font-size: 11.5px; }
.schedule-dest { display: flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--ink-secondary); min-width: 0; }
.dest-tag { display: inline-flex; align-items: center; gap: 3px; color: var(--ink-primary); font-weight: 600; max-width: 56%; min-width: 0; flex-shrink: 0; }
.dest-tag-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.dest-sep { flex-shrink: 0; }
.dest-reason { flex: 1 1 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.schedule-extra { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; font-size: 11.5px; color: var(--ink-muted); min-width: 0; }
.extra-chip { display: inline-flex; align-items: center; gap: 4px; max-width: 100%; min-width: 0; }
.extra-chip.is-proof { color: var(--tech-blue); }
.extra-chip-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }

.exempt-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; min-width: 0; }
.exempt-title { display: block; font-size: 12.5px; color: var(--ink-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }
.status-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; }
.status-sub { display: flex; flex-wrap: wrap; column-gap: 4px; font-size: 11.5px; line-height: 1.35; }
.table-return-channel {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade);
  line-height: 1.35;
}
.table-return-note {
  display: block;
  max-width: 100%;
  font-size: 11.5px;
  color: var(--ink-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-actions { display: flex; align-items: center; flex-wrap: nowrap; gap: 6px; }
.table-action-btn { flex-shrink: 0; }
.table-archived-status { display: inline-flex; align-items: center; min-height: 28px; font-size: 12px; }

@media (max-width: 1240px) {
  .leave-table thead th,
  .leave-table tbody td { padding: 11px 8px; }

  .leave-table .col-no-type { width: 14.5%; }
  .leave-table .col-applicant { width: 17%; }
  .leave-table .col-schedule { width: 23%; }
  .leave-table .col-exempt { width: 17%; }
  .leave-table .col-status { width: 15%; }
  .leave-table .col-actions { width: 13.5%; }

  .leave-table thead th:last-child { text-align: center; }
  .leave-no-sub { font-size: 11.5px; }
  .table-actions { flex-direction: column; align-items: stretch; gap: 6px; }
  .table-action-btn { width: 100%; justify-content: center; padding: 0 8px; font-size: 12px; min-height: 29px; gap: 4px; }
  .table-archived-status { width: 100%; justify-content: center; text-align: center; }
}

@media (max-width: 1220px) {
  .leave-timeline { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 14px; }
}

@media (max-width: 1120px) {
  .leave-table { min-width: 1000px; }
}

@media (max-width: 860px) {
  .leave-bento-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 720px) {
  .leave-head { padding-bottom: 14px; }
  .filter-tools, .search-wrap, .leave-search-input { width: 100%; }
}

@media (max-width: 520px) {
  .leave-timeline { grid-template-columns: 1fr; }
  .date-range-text { white-space: normal; }
  .leave-card-header, .leave-card-body, .leave-card-foot { padding-left: 14px; padding-right: 14px; }
}

@media (prefers-reduced-motion: reduce) {
  .leave-bento-card,
  .leave-bento-headline,
  .leave-date-band,
  .conflict-callout,
  .timeline-node,
  .timeline-dot,
  .timeline-label,
  .timeline-detail,
  .filter-chip-btn,
  .overdue-filter-chip,
  .pill-dismiss-btn,
  .reset-inline-btn,
  .leave-table tbody td,
  .th-sort-btn,
  .th-sort-icon,
  .leave-view-swap-enter-active,
  .leave-view-swap-leave-active {
    transition-duration: 0.01ms !important;
  }
  .leave-bento-card:hover,
  .timeline-node:hover,
  .timeline-node:hover .timeline-dot,
  .filter-chip-btn:hover,
  .filter-chip-btn:active,
  .overdue-filter-chip:hover,
  .overdue-filter-chip:active,
  .pill-dismiss-btn:active,
  .reset-inline-btn:active {
    transform: none;
  }
  .leave-view-swap-enter-from,
  .leave-view-swap-leave-to {
    transform: none;
  }
}

.load-error-req {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-muted);
  word-break: break-all;
}
</style>
