<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick, defineAsyncComponent } from 'vue'
import {
  Search,
  X,
  Plus,
  LayoutGrid,
  CalendarDays,
  Table2,
  CalendarPlus,
  RefreshCw,
} from 'lucide-vue-next'
import api, {
  authState,
  joinActivityWaitlist,
  leaveActivityWaitlist,
  pushToast,
} from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh, useEscapeKey, prefersReducedMotion } from '../composables/useMotion'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  clampNumber,
  cleanBookTitle,
  debounce,
  extractErrorMessage,
} from '../utils/format'
import { downloadActivityIcs, downloadBatchActivitiesIcs } from '../utils/icsCalendar'
import BaseModal from '../components/ui/BaseModal.vue'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import VernierRule from '../components/ui/VernierRule.vue'
import ActivitySummaryTable from '../components/activities/ActivitySummaryTable.vue'
import ActivitySpotlightBanner from '../components/activities/ActivitySpotlightBanner.vue'
import ActivityRowCard from '../components/activities/ActivityRowCard.vue'
import ActivityAgendaTimeline from '../components/activities/ActivityAgendaTimeline.vue'
import ActivityDetailDrawer from '../components/activities/ActivityDetailDrawer.vue'
import ActivityFormModals from '../components/activities/ActivityFormModals.vue'
import ActivityPassModal from '../components/activities/ActivityPassModal.vue'
import CheckinProjectorModal from '../components/activities/CheckinProjectorModal.vue'

const ActivityTelemetrySection = defineAsyncComponent(
  () => import('../components/activities/ActivityTelemetrySection.vue'),
)

const props = defineProps({
  currentUser: { type: Object, default: null },
  workspace: { type: Object, default: null },
  highlightLab: { type: String, default: '' },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['refresh-user'])

const {
  userRole,
  isCommittee,
  isTeacher,
  isStudentOrCommittee,
  myStudentId,
  myAccountNo,
  myDisplayName,
} = useCurrentUser(() => props.currentUser)

const canManageActivity = computed(() => isCommittee.value)
const canParticipate = computed(
  () => !isTeacher.value && (Boolean(myStudentId.value) || isStudentOrCommittee.value),
)

const CAT_LABELS = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']

const makeCreateForm = (cat) => ({
  title: '',
  subtitle: '',
  category_id: cat?.category_id || 1,
  budget_id: '',
  location: '沧海校区致信楼 N306 研讨室',
  start_time: '2027-01-18T14:30',
  end_time: '2027-01-18T17:00',
  reg_deadline: '2027-01-17T22:00',
  max_participants: 24,
  reward_points: cat?.default_points ?? 3,
  is_mandatory: false,
  description: '',
})

const loading = ref(true)
const switchingGrade = ref(false)
const loadError = ref(null)
const nowTick = ref(0)
const categories = ref([])
const activities = ref([])
const approvedBudgets = ref([])
const selectedStatus = ref('ALL')
const selectedCategoryId = ref('')
const onlyCheckinActive = ref(false)
const contextHighlightedId = ref(null)
const pendingContextTarget = ref(null)
const searchKeyword = ref('')
const debouncedKeyword = ref('')
const searchInputRef = ref(null)
const viewMode = ref('cards')
const checkinInputs = reactive({})
const busyMap = reactive({})

const showCreateModal = ref(false)
const creatingActivity = ref(false)
const editingActivity = ref(null)
const createForm = reactive(makeCreateForm())

const showSessionModal = ref(false)
const creatingSession = ref(false)
const sessionTargetAct = ref(null)
const sessionForm = reactive({
  session_title: '',
  checkin_code: '',
  duration_minutes: 60,
  checkin_method: 'CODE',
})

const settleReport = ref(null)
const showPassModal = ref(false)
const passTargetAct = ref(null)
const showProjectorModal = ref(false)
const projectorTargetAct = ref(null)
const projectorSessionId = ref(null)
const pendingActionModal = ref(null)
const runningPendingAction = ref(false)

const showDetailModal = ref(false)
const detailLoading = ref(false)
const detailTab = ref('attendance')
const detailData = ref(null)
const editingSummary = ref(false)
const savingSummary = ref(false)
const summaryForm = reactive({
  actual_participants: 0,
  attendance_rate: 100,
  actual_expense: 0,
  satisfaction_score: 4.9,
  highlights: '',
  summary_content: '',
  attachment_name: '',
})

let fetchSeq = 0
let detailSeq = 0
let countdownTimer = null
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
  () => Boolean(loadError.value) && activities.value.length === 0 && !switchingGrade.value,
)

const syncDebouncedSearch = debounce((val) => {
  debouncedKeyword.value = String(val || '').trim().toLowerCase()
}, 180)

watch(searchKeyword, (val) => {
  if (!String(val || '').trim()) {
    syncDebouncedSearch.cancel()
    debouncedKeyword.value = ''
    return
  }
  syncDebouncedSearch(val)
})

function getLiveRemainingSeconds(act) {
  const raw = act?.active_session_remaining_seconds ?? act?.active_session?.remaining_seconds
  if (raw === null || raw === undefined || raw === '') return null
  const base = Number(raw)
  if (!Number.isFinite(base) || base <= 0) return null
  return Math.max(0, Math.floor(base) - nowTick.value)
}

const hasLiveCountdown = computed(() =>
  activities.value.some((act) => (getLiveRemainingSeconds(act) ?? 0) > 0),
)

function stopCountdownTimer() {
  if (countdownTimer !== null) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function syncCountdownTimer() {
  if (hasLiveCountdown.value) {
    if (countdownTimer === null) {
      countdownTimer = setInterval(() => {
        nowTick.value += 1
      }, 1000)
    }
  } else {
    stopCountdownTimer()
  }
}

const shortCategoryName = (name) =>
  CAT_LABELS.find((l) => String(name || '').includes(l)) || String(name || '')

function toDatetimeLocalValue(raw) {
  if (!raw) return ''
  const s = String(raw).trim().replace(' ', 'T')
  const m = s.match(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})/)
  return m ? m[1] : s.slice(0, 16)
}

const pageTitleText = computed(() => {
  if (isTeacher.value) return '班级活动与出勤督导'
  if (isCommittee.value) return '班级活动与签到'
  return '班级活动报名与打卡'
})

const pageSubtitleText = computed(() => {
  if (isTeacher.value) return '查看本班活动开展、签到出勤与总结归档'
  if (isCommittee.value) return '发布班级活动、管理现场签到与考勤结算'
  return '浏览开放报名活动、填写现场签到口令并查看电子入场券'
})

const statusCounts = computed(() => {
  let open = 0
  let full = 0
  let ended = 0
  let cancelled = 0
  let live = 0
  for (const a of activities.value) {
    if (a.activity_status === 'OPEN') open += 1
    else if (a.activity_status === 'FULL') full += 1
    else if (a.activity_status === 'ENDED') ended += 1
    else if (a.activity_status === 'CANCELLED') cancelled += 1
    if (a.active_session) live += 1
  }
  return { total: activities.value.length, open, full, ended, cancelled, live }
})

const statusTabs = computed(() => {
  const tabs = [
    { key: 'ALL', label: '全部', count: statusCounts.value.total },
    { key: 'OPEN', label: '可报名', count: statusCounts.value.open },
    { key: 'FULL', label: '名额已满', count: statusCounts.value.full },
    { key: 'ENDED', label: '已结束', count: statusCounts.value.ended },
  ]
  if (statusCounts.value.cancelled > 0 || canManageActivity.value || isTeacher.value) {
    tabs.push({ key: 'CANCELLED', label: '已取消', count: statusCounts.value.cancelled })
  }
  return tabs
})

const activeStatusLabel = computed(() => {
  const hit = statusTabs.value.find((t) => t.key === selectedStatus.value)
  return hit ? hit.label : '全部'
})

const hasActiveFilters = computed(
  () =>
    selectedStatus.value !== 'ALL' ||
    selectedCategoryId.value !== '' ||
    onlyCheckinActive.value ||
    Boolean(debouncedKeyword.value),
)

const activePassActivity = computed(() => {
  if (!passTargetAct.value) return null
  return (
    activities.value.find((a) => Number(a.activity_id) === Number(passTargetAct.value.activity_id)) ||
    passTargetAct.value
  )
})

const activeProjectorActivity = computed(() => {
  if (!projectorTargetAct.value) return null
  return (
    activities.value.find((a) => Number(a.activity_id) === Number(projectorTargetAct.value.activity_id)) ||
    projectorTargetAct.value
  )
})

const filteredActivities = computed(() => {
  const kw = debouncedKeyword.value
  const catId = selectedCategoryId.value === '' ? null : Number(selectedCategoryId.value)
  const includeBudget = canManageActivity.value || isTeacher.value
  return activities.value.filter((act) => {
    if (selectedStatus.value !== 'ALL' && act.activity_status !== selectedStatus.value) return false
    if (onlyCheckinActive.value && !act.active_session) return false
    if (catId !== null && Number(act.category_id) !== catId) return false
    if (!kw) return true
    const fields = [act.title, act.subtitle, act.location, act.category_name, act.publisher_name]
    if (includeBudget) fields.push(act.budget_title)
    return fields.filter(Boolean).join(' ').toLowerCase().includes(kw)
  })
})

const spotlightActivity = computed(() => {
  const list = filteredActivities.value
  if (!list.length) return null
  return (
    list.find((a) => Boolean(a.active_session)) ||
    list.find((a) => a.activity_status === 'OPEN') ||
    list[0]
  )
})

const galleryActivities = computed(() => {
  const spot = spotlightActivity.value
  if (!spot) return []
  return filteredActivities.value.filter((a) => Number(a.activity_id) !== Number(spot.activity_id))
})

const highlightedActivityId = computed(() => {
  if (contextHighlightedId.value != null) return contextHighlightedId.value
  const lab = String(props.highlightLab || '').trim()
  const list = activities.value
  if (!lab || !list.length) return null
  if (lab === 'lab_full_block')
    return (
      (
        list.find((a) => a.activity_status === 'FULL' && String(a.title || '').includes('华为')) ||
        list.find((a) => a.activity_status === 'FULL')
      )?.activity_id ?? null
    )
  if (lab === 'lab_last_slot')
    return (
      (
        list.find((a) => String(a.title || '').includes('图书角')) ||
        list.find((a) => a.activity_status === 'OPEN' && Number(a.remaining_slots) === 1)
      )?.activity_id ?? null
    )
  if (lab === 'lab_checkin_settle') return list.find((a) => Boolean(a.active_session))?.activity_id ?? null
  return null
})

function getRemainingSlots(act) {
  const raw =
    act?.remaining_slots != null
      ? Number(act.remaining_slots)
      : Number(act?.max_participants || 0) - Number(act?.current_participants || 0)
  return clampNumber(raw, 0, Number.MAX_SAFE_INTEGER, 0)
}

const openDefaultDetail = (act) =>
  openDetail(act, act?.activity_status === 'ENDED' ? 'summary' : 'attendance')

const currentClassLabel = computed(() => {
  const activeCid = Number(authState.activeClassId || 0)
  const wsClass = props.workspace?.class_info
  if (wsClass?.class_name && (!activeCid || !wsClass.class_id || Number(wsClass.class_id) === activeCid)) {
    return String(wsClass.class_name).trim()
  }
  const avail = props.workspace?.available_classes || props.currentUser?.available_classes
  if (Array.isArray(avail) && activeCid) {
    const matched = avail.find((c) => Number(c?.class_id ?? c?.id) === activeCid)
    const matchedName = String(matched?.class_name || matched?.name || matched?.fullLabel || '').trim()
    if (matchedName) return matchedName
  }
  const fallback = String(wsClass?.class_name || props.currentUser?.class_name || '').trim()
  return fallback || 'IEEE荣誉班'
})

function handleAddCalendar(act) {
  const res = downloadActivityIcs(act)
  if (res.ok) {
    pushToast({
      type: 'success',
      title: '已加入日历',
      message: `已下载《${cleanBookTitle(act.title)}》日程文件 (.ics)`,
    })
  } else {
    pushToast({
      type: 'danger',
      title: '日历导出失败',
      message: res.error || '请稍后重试',
    })
  }
}

function handleExportBatchCalendar() {
  const exportable = activities.value.map((act) => ({
    ...act,
    status: act?.status ?? act?.activity_status,
  }))
  const res = downloadBatchActivitiesIcs(exportable, currentClassLabel.value)
  if (res.ok) {
    pushToast({
      type: 'success',
      title: '日程已导出',
      message: `已导出 ${res.count} 场班级活动日程（${res.filename}）`,
    })
  } else {
    pushToast({
      type: 'warning',
      title: '暂无可导出日程',
      message: res.error || '当前暂无未取消的活动可导出',
    })
  }
}

const handleApiError = (err, title, fallback = '操作未完成，请稍后重试') => {
  const msg = extractErrorMessage(err, fallback)
  if (msg) pushToast({ type: 'danger', title, message: msg })
}

const resetFilters = () => {
  syncDebouncedSearch.cancel()
  selectedStatus.value = 'ALL'
  selectedCategoryId.value = ''
  onlyCheckinActive.value = false
  contextHighlightedId.value = null
  searchKeyword.value = ''
  debouncedKeyword.value = ''
}

const clearSearch = () => {
  syncDebouncedSearch.cancel()
  searchKeyword.value = ''
  debouncedKeyword.value = ''
  searchInputRef.value?.focus()
}

const openPassModal = (act) => {
  if (!canParticipate.value) return
  passTargetAct.value = act
  showPassModal.value = true
}

function openProjectorModal(act, sessionObj = null) {
  if (!canManageActivity.value && !isTeacher.value) return
  const targetSession = sessionObj || act?.active_session
  const sessionStatus = String(targetSession?.session_status || 'ACTIVE').toUpperCase()
  if (!targetSession?.session_id || (sessionStatus !== 'ACTIVE' && sessionStatus !== 'OPEN')) return
  projectorTargetAct.value = act
  projectorSessionId.value = Number(targetSession.session_id)
  showProjectorModal.value = true
}

function closeProjectorModal() {
  showProjectorModal.value = false
}

async function handleProjectorExtended() {
  await fetchActivities()
  if (
    showDetailModal.value &&
    activeProjectorActivity.value &&
    Number(detailData.value?.activity?.activity_id) === Number(activeProjectorActivity.value.activity_id)
  ) {
    await openDetail(activeProjectorActivity.value, detailTab.value)
  }
}

async function handleProjectorSettle({ activity, sessionId }) {
  const targetAct = activity || activeProjectorActivity.value
  const targetSid = sessionId || projectorSessionId.value
  if (!targetAct || !targetSid) return
  await handleSettleSession(targetAct, { session_id: targetSid }, { allowTeacher: true, closeProjectorOnOk: true })
}

async function handleAttendanceAdjusted() {
  const currentAct = detailData.value?.activity
  await fetchActivities()
  emit('refresh-user')
  if (showDetailModal.value && currentAct?.activity_id) {
    await openDetail(currentAct, detailTab.value)
  }
}

async function runAction({ key, flag, errTitle, errFallback, run, onOk }) {
  if (key) busyMap[key] = true
  if (flag) flag.value = true
  try {
    const res = await run()
    await onOk?.(res)
  } catch (err) {
    handleApiError(err, errTitle, errFallback)
  } finally {
    if (key) busyMap[key] = false
    if (flag) flag.value = false
  }
}

async function scrollToActivityById(id) {
  if (!id) return
  await nextTick()
  document
    .getElementById(`activity-row-${id}`)
    ?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' })
}

async function scrollToHighlighted() {
  const id = highlightedActivityId.value
  if (!id) return
  if (!filteredActivities.value.some((a) => Number(a.activity_id) === Number(id))) resetFilters()
  await scrollToActivityById(id)
}

const VALID_ACTIVITY_STATUSES = new Set(['ALL', 'OPEN', 'FULL', 'ENDED', 'CANCELLED'])
const ACTIVITY_VIEW_MODES = new Set(['cards', 'timeline', 'table'])
const ACTIVITY_DETAIL_TAB_ALIASES = {
  overview: 'overview',
  attendance: 'attendance',
  checkin: 'attendance',
  registrations: 'registrations',
  waitlist: 'registrations',
  roster: 'registrations',
  summary: 'summary',
}

function parseBoolFlag(val) {
  if (typeof val === 'boolean') return val
  if (typeof val === 'number') return val !== 0
  const norm = String(val ?? '').trim().toLowerCase()
  return norm === '1' || norm === 'true' || norm === 'yes'
}

async function resolvePendingContextTarget() {
  const target = pendingContextTarget.value
  if (!target || !activities.value.length) return
  pendingContextTarget.value = null

  let matched = null
  if (target.activityId) {
    matched = activities.value.find((a) => Number(a.activity_id) === Number(target.activityId)) || null
  } else if (target.checkinActive) {
    matched =
      filteredActivities.value.find((a) => Boolean(a.active_session)) ||
      activities.value.find((a) => Boolean(a.active_session)) ||
      null
  } else if (target.openDetail) {
    matched = filteredActivities.value[0] || spotlightActivity.value || null
  }

  if (!matched) return

  if (!filteredActivities.value.some((a) => Number(a.activity_id) === Number(matched.activity_id))) {
    selectedStatus.value = 'ALL'
    selectedCategoryId.value = ''
    onlyCheckinActive.value = false
    if (debouncedKeyword.value) {
      syncDebouncedSearch.cancel()
      searchKeyword.value = ''
      debouncedKeyword.value = ''
    }
  }

  contextHighlightedId.value = Number(matched.activity_id)
  await scrollToActivityById(matched.activity_id)

  if (target.openDetail) {
    const fallbackTab = matched.activity_status === 'ENDED' ? 'summary' : 'attendance'
    await openDetail(matched, target.detailTab || fallbackTab)
  }
}

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return

  runWithoutUrlSync(() => {
    const rawStatus = typeof ctx.status === 'string' ? ctx.status.trim().toUpperCase() : ''
    if (rawStatus && VALID_ACTIVITY_STATUSES.has(rawStatus)) {
      selectedStatus.value = rawStatus
    }

    const rawQuery = ctx.q ?? ctx.search ?? ctx.keyword
    if (typeof rawQuery === 'string') {
      syncDebouncedSearch.cancel()
      const trimmed = rawQuery.trim()
      searchKeyword.value = trimmed
      debouncedKeyword.value = trimmed.toLowerCase()
    }

    const rawAction = String(ctx.action || '').trim().toLowerCase()
    const rawCheckin = ctx.checkinActive ?? ctx.checkin_active
    const wantCheckinActive =
      rawCheckin !== undefined ? parseBoolFlag(rawCheckin) : rawAction === 'checkin'
    if (rawCheckin !== undefined) {
      onlyCheckinActive.value = wantCheckinActive
      if (wantCheckinActive && !rawStatus) {
        selectedStatus.value = 'ALL'
      }
    } else if (rawStatus) {
      onlyCheckinActive.value = false
    }

    const rawTab = String(ctx.tab || '').trim().toLowerCase()
    let resolvedDetailTab = ''
    if (rawTab) {
      if (ACTIVITY_VIEW_MODES.has(rawTab)) {
        viewMode.value = rawTab === 'table' && !(isCommittee.value || isTeacher.value) ? 'cards' : rawTab
      } else if (rawTab === 'checkin' || rawTab === 'live') {
        onlyCheckinActive.value = true
        if (!rawStatus) selectedStatus.value = 'ALL'
      } else if (rawTab in ACTIVITY_DETAIL_TAB_ALIASES) {
        resolvedDetailTab = ACTIVITY_DETAIL_TAB_ALIASES[rawTab]
      }
    }

    const rawId = Number(ctx.activityId ?? ctx.activity_id)
    const activityId = Number.isInteger(rawId) && rawId > 0 ? rawId : null
    const explicitOpen =
      ctx.openDetail !== undefined
        ? parseBoolFlag(ctx.openDetail)
        : ctx.open_detail !== undefined
          ? parseBoolFlag(ctx.open_detail)
          : false
    const openDetailFlag =
      explicitOpen || Boolean(resolvedDetailTab) || rawAction === 'settle'

    if (activityId || openDetailFlag || wantCheckinActive) {
      pendingContextTarget.value = {
        activityId,
        openDetail: openDetailFlag,
        detailTab: resolvedDetailTab || (rawAction === 'settle' ? 'attendance' : ''),
        checkinActive: wantCheckinActive,
      }
      if (activities.value.length > 0) {
        resolvePendingContextTarget()
      }
    }
  })
}

function restoreFiltersFromUrl() {
  const snap = readUrlParams({ isTeacher: isTeacher.value })
  if (snap.hasExplicitModule && snap.module !== 'activities') return

  const isAdmin = isCommittee.value || isTeacher.value
  let strippedUnauthorizedTab = false

  runWithoutUrlSync(() => {
    if (snap.status && VALID_ACTIVITY_STATUSES.has(snap.status)) {
      selectedStatus.value = snap.status
    }
    const rawTab = String(snap.tab || '').trim().toLowerCase()
    if (rawTab) {
      if (ACTIVITY_VIEW_MODES.has(rawTab)) {
        if (rawTab === 'table' && !isAdmin) {
          viewMode.value = 'cards'
          strippedUnauthorizedTab = true
        } else {
          viewMode.value = rawTab
        }
      } else if (rawTab === 'checkin' || rawTab === 'live') {
        onlyCheckinActive.value = true
      }
    }
    if (snap.q) {
      syncDebouncedSearch.cancel()
      searchKeyword.value = snap.q
      debouncedKeyword.value = snap.q.toLowerCase()
    }
  })

  if (strippedUnauthorizedTab) {
    syncUrlParams({ tab: null }, { isTeacher: isTeacher.value })
  }
}

function syncActivityUrl() {
  if (!urlSyncReady || suppressUrlSyncDepth > 0) return
  const currentSnap = readUrlParams({ isTeacher: isTeacher.value })
  if (currentSnap.hasExplicitModule && currentSnap.module !== 'activities') return

  const isAdmin = isCommittee.value || isTeacher.value
  const safeTab =
    viewMode.value === 'table' && !isAdmin
      ? null
      : viewMode.value && viewMode.value !== 'cards'
        ? viewMode.value
        : null
  syncUrlParams(
    {
      status: selectedStatus.value !== 'ALL' ? selectedStatus.value : null,
      tab: safeTab,
      q: debouncedKeyword.value ? searchKeyword.value.trim() : null,
    },
    { isTeacher: isTeacher.value },
  )
}

async function fetchActivities() {
  const seq = ++fetchSeq
  loading.value = true
  try {
    const res = await api.get('/activities')
    if (seq !== fetchSeq) return
    loadError.value = null
    nowTick.value = 0
    categories.value = res?.categories || []
    activities.value = res?.activities || []
    approvedBudgets.value = res?.approved_budgets || []
    for (const act of activities.value) {
      if (act.active_session && checkinInputs[act.activity_id] === undefined) {
        checkinInputs[act.activity_id] = ''
      }
    }
    if (pendingContextTarget.value) {
      await resolvePendingContextTarget()
    } else if (props.highlightLab) {
      await scrollToHighlighted()
    }
  } catch (err) {
    if (seq === fetchSeq && err?.code !== 'REQUEST_ABORTED') {
      loadError.value = buildLoadError(err, '加载活动列表失败，请检查网络连接或稍后重试')
      handleApiError(err, '加载活动列表失败')
    }
  } finally {
    if (seq === fetchSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
}

function retryFetchActivities() {
  if (loading.value) return
  fetchActivities()
}

const handleRegister = (act) => {
  if (!canParticipate.value) return
  if (act.activity_status === 'FULL' || getRemainingSlots(act) <= 0) return
  return runAction({
    key: `reg_${act.activity_id}`,
    errTitle: '报名未成功',
    errFallback: '请求失败',
    run: () =>
      api.post(`/activities/${act.activity_id}/register`, {
        remark: `${myDisplayName.value}在线报名`,
      }),
    onOk: async (res) => {
      pushToast({
        type: 'success',
        title: '报名成功',
        message: res?.message || `已报名《${cleanBookTitle(act.title)}》`,
      })
      await fetchActivities()
      emit('refresh-user')
    },
  })
}

const handleCancelReg = (act) => {
  if (!canParticipate.value) return
  return runAction({
    key: `cancel_${act.activity_id}`,
    errTitle: '取消报名失败',
    errFallback: '请求失败',
    run: () => api.post(`/activities/${act.activity_id}/cancel`),
    onOk: async (res) => {
      const promoted = Boolean(res?.waitlist_promoted)
      pushToast({
        type: promoted ? 'success' : 'info',
        title: '已取消报名',
        message: promoted
          ? '已取消报名，系统已自动按序递补 1 位候补同学'
          : res?.message || '名额已释放',
      })
      await fetchActivities()
      emit('refresh-user')
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, detailTab.value)
      }
    },
  })
}

const handleJoinWaitlist = (act) => {
  if (!canParticipate.value) return
  return runAction({
    key: `wl_join_${act.activity_id}`,
    errTitle: '加入候补失败',
    errFallback: '当前活动暂不可加入候补队列',
    run: () => joinActivityWaitlist(act.activity_id),
    onOk: async (res) => {
      const pos = Number(res?.my_waitlist_position ?? res?.queue_position)
      pushToast({
        type: 'success',
        title: '已加入候补队列',
        message:
          res?.message ||
          (Number.isFinite(pos) && pos >= 1
            ? `已加入《${cleanBookTitle(act.title)}》候补，当前排位第 ${pos} 位`
            : `已加入《${cleanBookTitle(act.title)}》候补队列`),
      })
      await fetchActivities()
      emit('refresh-user')
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, detailTab.value)
      }
    },
  })
}

const handleLeaveWaitlist = (act) => {
  if (!canParticipate.value) return
  return runAction({
    key: `wl_leave_${act.activity_id}`,
    errTitle: '退出候补失败',
    errFallback: '请稍后重试',
    run: () => leaveActivityWaitlist(act.activity_id),
    onOk: async (res) => {
      pushToast({
        type: 'info',
        title: '已退出候补队列',
        message: res?.message || `已退出《${cleanBookTitle(act.title)}》候补队列`,
      })
      await fetchActivities()
      emit('refresh-user')
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, detailTab.value)
      }
    },
  })
}

function handleStudentCheckin(act) {
  if (!canParticipate.value) return
  const sess = act.active_session
  if (!sess) return
  const code = String(checkinInputs[act.activity_id] || '').trim()
  if (code.length !== 6) {
    return pushToast({
      type: 'warning',
      title: '请输入 6 位签到口令',
      message: '请向现场组织班委确认 6 位签到口令',
    })
  }
  return runAction({
    key: `chk_${sess.session_id}`,
    errTitle: '签到未通过',
    errFallback: '请检查口令或报名状态',
    run: () => api.post(`/activities/sessions/${sess.session_id}/checkin`, { checkin_code: code }),
    onOk: async (res) => {
      pushToast({
        type: 'success',
        title: '签到成功',
        message: res?.message || '已核验入场',
      })
      await fetchActivities()
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, detailTab.value)
      }
    },
  })
}

function handleCommitteeQuickCheckin(act) {
  if (!canManageActivity.value || !canParticipate.value) return
  const sess = act?.active_session
  const code = String(sess?.checkin_code || '').trim()
  if (!sess || !code) {
    return pushToast({
      type: 'warning',
      title: '暂无可用口令',
      message: '请确认现场签到场次已开启',
    })
  }
  return runAction({
    key: `chk_${sess.session_id}`,
    errTitle: '快速签到未通过',
    errFallback: '请确认本人已报名且尚未打卡',
    run: () => api.post(`/activities/sessions/${sess.session_id}/checkin`, { checkin_code: code }),
    onOk: async (res) => {
      pushToast({
        type: 'success',
        title: '本人快速签到成功',
        message: res?.message || '已使用现场口令完成核验入场',
      })
      await fetchActivities()
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, detailTab.value)
      }
    },
  })
}

function handleSettleSession(act, sessionObj = null, options = {}) {
  const allowTeacher = Boolean(options?.allowTeacher)
  if (!canManageActivity.value && !(allowTeacher && isTeacher.value)) return
  const sess = sessionObj || act.active_session
  if (!sess) return
  return runAction({
    key: `settle_${sess.session_id}`,
    errTitle: '结算考勤失败',
    errFallback: '请检查签到状态',
    run: () => api.post(`/activities/sessions/${sess.session_id}/settle`),
    onOk: async (res) => {
      if (options?.closeProjectorOnOk) {
        showProjectorModal.value = false
      }
      settleReport.value = {
        activityId: act.activity_id,
        activity_id: act.activity_id,
        activityTitle: act.title,
        activity_title: act.title,
        rewardPoints: act.reward_points,
        reward_points: act.reward_points,
        presentCount: res?.present_count ?? 0,
        present_count: res?.present_count ?? 0,
        leaveCount: res?.leave_count ?? 0,
        leave_count: res?.leave_count ?? 0,
        absentCount: res?.absent_count ?? 0,
        absent_count: res?.absent_count ?? 0,
      }
      await fetchActivities()
      emit('refresh-user')
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(act.activity_id)) {
        await openDetail(act, 'attendance')
      }
    },
  })
}

function closeCreateActivityModal() {
  showCreateModal.value = false
  editingActivity.value = null
}

function openCreateActivityModal() {
  if (!canManageActivity.value) return
  editingActivity.value = null
  Object.assign(createForm, makeCreateForm(categories.value[0]))
  showCreateModal.value = true
}

function openEditActivityModal(act) {
  if (!canManageActivity.value || !act) return
  editingActivity.value = act
  Object.assign(createForm, {
    title: act.title || '',
    subtitle: act.subtitle || '',
    category_id: act.category_id || categories.value[0]?.category_id || 1,
    budget_id: act.budget_id ? Number(act.budget_id) : '',
    location: act.location || '',
    start_time: toDatetimeLocalValue(act.start_time),
    end_time: toDatetimeLocalValue(act.end_time),
    reg_deadline: toDatetimeLocalValue(act.reg_deadline || act.start_time),
    max_participants: Number(act.max_participants || 24),
    reward_points: Number(act.reward_points ?? 0),
    is_mandatory: Boolean(Number(act.is_mandatory) === 1),
    description: act.description || '',
  })
  showCreateModal.value = true
}

function handleCreateActivity(incoming) {
  if (!canManageActivity.value) return
  const form = incoming && typeof incoming === 'object' ? incoming : createForm
  if (!String(form.title || '').trim() || !String(form.location || '').trim()) {
    return pushToast({ type: 'warning', title: '请填写必填项', message: '活动名称与地点不能为空' })
  }
  const payload = {
    ...form,
    budget_id: form.budget_id ? Number(form.budget_id) : null,
    is_mandatory: form.is_mandatory ? 1 : 0,
  }
  const target = editingActivity.value
  if (target?.activity_id) {
    const targetId = target.activity_id
    return runAction({
      key: `edit_${targetId}`,
      flag: creatingActivity,
      errTitle: '更新活动失败',
      errFallback: '请检查时间顺序与人数上限',
      run: () => api.put(`/activities/${targetId}`, payload),
      onOk: async (res) => {
        pushToast({
          type: 'success',
          title: '活动已更新',
          message: res?.message || `《${cleanBookTitle(form.title)}》信息已更新`,
        })
        closeCreateActivityModal()
        await fetchActivities()
        if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(targetId)) {
          await openDetail({ activity_id: targetId }, detailTab.value)
        }
      },
    })
  }
  return runAction({
    flag: creatingActivity,
    errTitle: '发布失败',
    errFallback: '请检查时间顺序',
    run: () => api.post('/activities', payload),
    onOk: async (res) => {
      pushToast({
        type: 'success',
        title: '活动已发布',
        message: res?.message || `《${cleanBookTitle(form.title)}》已开放报名`,
      })
      closeCreateActivityModal()
      await fetchActivities()
    },
  })
}

function openConfirmActivityAction(type, act) {
  if (!canManageActivity.value || !act) return
  pendingActionModal.value = { type, activity: act }
}

async function executePendingActivityAction() {
  if (!canManageActivity.value || !pendingActionModal.value) return
  const { type, activity: act } = pendingActionModal.value
  const actId = act?.activity_id
  if (!actId) return

  if (type === 'CANCEL') {
    await runAction({
      key: `status_${actId}`,
      flag: runningPendingAction,
      errTitle: '取消活动失败',
      errFallback: '请稍后重试',
      run: () => api.patch(`/activities/${actId}/status`, { activity_status: 'CANCELLED' }),
      onOk: async (res) => {
        pushToast({
          type: 'info',
          title: '活动已取消',
          message: res?.message || `《${cleanBookTitle(act.title)}》已标记为已取消`,
        })
        pendingActionModal.value = null
        await fetchActivities()
        if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(actId)) {
          await openDetail({ activity_id: actId }, detailTab.value)
        }
      },
    })
    return
  }

  if (type === 'DELETE') {
    runningPendingAction.value = true
    busyMap[`del_${actId}`] = true
    try {
      const res = await api.delete(`/activities/${actId}`)
      pushToast({
        type: 'success',
        title: '活动已删除',
        message: res?.message || `《${cleanBookTitle(act.title)}》已删除`,
      })
      pendingActionModal.value = null
      if (showDetailModal.value && Number(detailData.value?.activity?.activity_id) === Number(actId)) {
        showDetailModal.value = false
        detailData.value = null
      }
      await fetchActivities()
    } catch (err) {
      pendingActionModal.value = null
      handleApiError(err, '删除活动失败', '已结算活动受数据库触发器保护，无法删除')
    } finally {
      runningPendingAction.value = false
      busyMap[`del_${actId}`] = false
    }
  }
}

function openCreateSessionModal(act) {
  if (!canManageActivity.value) return
  sessionTargetAct.value = act
  Object.assign(sessionForm, {
    session_title: `${act.title} 现场签到`,
    checkin_code: String(Math.floor(100000 + Math.random() * 900000)),
    duration_minutes: 60,
    checkin_method: 'CODE',
  })
  showSessionModal.value = true
}

function handleCreateSession(incoming) {
  if (!canManageActivity.value || !sessionTargetAct.value) return
  const form = incoming && typeof incoming === 'object' ? incoming : sessionForm
  return runAction({
    flag: creatingSession,
    errTitle: '开启签到失败',
    errFallback: '请检查口令格式',
    run: () => api.post(`/activities/${sessionTargetAct.value.activity_id}/sessions`, form),
    onOk: async (res) => {
      pushToast({
        type: 'success',
        title: '已开启现场签到',
        message: res?.message || `现场口令：${res?.checkin_code}`,
      })
      showSessionModal.value = false
      await fetchActivities()
      if (
        showDetailModal.value &&
        Number(detailData.value?.activity?.activity_id) === Number(sessionTargetAct.value.activity_id)
      ) {
        await openDetail(sessionTargetAct.value, 'attendance')
      }
    },
  })
}

function initSummaryFormFromDetail(res) {
  const sm = res?.summary
  const act = res?.activity || {}
  const chks = res?.checkin_records || []
  const presentCnt = chks.filter(
    (c) => c.attendance_status === 'PRESENT' || c.attendance_status === 'LATE',
  ).length
  const totalCnt = chks.length || Number(act.current_participants || 0)
  const calcRate = totalCnt > 0 ? Number(((presentCnt * 100) / totalCnt).toFixed(2)) : 100
  Object.assign(
    summaryForm,
    sm
      ? {
          actual_participants: sm.actual_participants ?? presentCnt,
          attendance_rate: sm.attendance_rate ?? calcRate,
          actual_expense: sm.actual_expense ?? 0,
          satisfaction_score: sm.satisfaction_score ?? 4.9,
          highlights: sm.highlights || '',
          summary_content: sm.summary_content || '',
          attachment_name: sm.attachment_name || '',
        }
      : {
          actual_participants: presentCnt || Number(act.current_participants || 0),
          attendance_rate: calcRate,
          actual_expense: 0,
          satisfaction_score: 4.9,
          highlights: `《${cleanBookTitle(act.title)}》顺利开展，同学参与度高`,
          summary_content: '',
          attachment_name: '',
        },
  )
}

async function openDetail(act, defaultTab = 'attendance') {
  const seq = ++detailSeq
  showDetailModal.value = true
  detailTab.value = defaultTab
  detailLoading.value = true
  editingSummary.value = false
  try {
    const res = await api.get(`/activities/${act.activity_id}/detail`)
    if (seq !== detailSeq) return
    const merged = res ? { ...res, activity: { ...act, ...(res.activity || {}) } } : null
    detailData.value = merged
    initSummaryFormFromDetail(merged)
  } catch (err) {
    if (seq === detailSeq) handleApiError(err, '加载活动详情失败')
  } finally {
    if (seq === detailSeq) detailLoading.value = false
  }
}

const startEditSummary = () => {
  if (!canManageActivity.value) return
  initSummaryFormFromDetail(detailData.value)
  editingSummary.value = true
}

function handleSaveSummary(incoming) {
  if (!canManageActivity.value) return
  const actId = detailData.value?.activity?.activity_id
  if (!actId) return
  const form = incoming && typeof incoming === 'object' ? incoming : summaryForm
  if (!String(form.highlights || '').trim() || !String(form.summary_content || '').trim()) {
    return pushToast({ type: 'warning', title: '请填写活动总结', message: '活动亮点与总结内容不能为空' })
  }
  return runAction({
    flag: savingSummary,
    errTitle: '保存失败',
    errFallback: '请检查输入数值',
    run: () => api.post(`/activities/${actId}/summary`, form),
    onOk: async (res) => {
      pushToast({ type: 'success', title: '活动总结已保存', message: res?.message || '总结已更新' })
      editingSummary.value = false
      await openDetail({ activity_id: actId }, 'summary')
      await fetchActivities()
    },
  })
}

usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !showProjectorModal.value &&
    !pendingActionModal.value &&
    !showPassModal.value &&
    !settleReport.value &&
    !showSessionModal.value &&
    !showCreateModal.value &&
    !showDetailModal.value,
})

watch(
  () => createForm.category_id,
  (nextId) => {
    if (!showCreateModal.value || editingActivity.value) return
    const matched = categories.value.find((c) => Number(c.category_id) === Number(nextId))
    if (matched?.default_points != null) createForm.reward_points = matched.default_points
  },
)

watch(
  () => isCommittee.value || isTeacher.value,
  (isAdmin) => {
    if (!isAdmin && viewMode.value === 'table') viewMode.value = 'cards'
  },
  { immediate: true },
)

watch([selectedStatus, viewMode, debouncedKeyword], () => {
  syncActivityUrl()
})

watch(showDetailModal, (open) => {
  if (!open) {
    detailSeq += 1
    detailLoading.value = false
  }
})

watch(hasLiveCountdown, syncCountdownTimer, { immediate: true })

watch(
  () => authState.activeClassId,
  (nextCid, prevCid) => {
    if (nextCid === prevCid) return
    switchingGrade.value = true
    loadError.value = null
    detailSeq += 1
    activities.value = []
    approvedBudgets.value = []
    showDetailModal.value = false
    detailData.value = null
    showCreateModal.value = false
    editingActivity.value = null
    showSessionModal.value = false
    showPassModal.value = false
    showProjectorModal.value = false
    projectorTargetAct.value = null
    projectorSessionId.value = null
    pendingActionModal.value = null
    settleReport.value = null
    resetFilters()
    fetchActivities()
  },
)

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)

watch(
  () => props.highlightLab,
  (val) => {
    if (val && activities.value.length) scrollToHighlighted()
  },
)

useEscapeKey(
  () =>
    Boolean(
      showProjectorModal.value ||
        pendingActionModal.value ||
        showPassModal.value ||
        settleReport.value ||
        showSessionModal.value ||
        showCreateModal.value ||
        showDetailModal.value,
    ),
  () => {
    if (showProjectorModal.value) showProjectorModal.value = false
    else if (pendingActionModal.value) pendingActionModal.value = null
    else if (showPassModal.value) showPassModal.value = false
    else if (settleReport.value) settleReport.value = null
    else if (showSessionModal.value) showSessionModal.value = false
    else if (showCreateModal.value) closeCreateActivityModal()
    else if (showDetailModal.value) showDetailModal.value = false
  },
)

useRoleRefresh(() => props.currentUser, fetchActivities, { delay: 80 })

onMounted(() => {
  if (props.initialContext) applyInitialContext(props.initialContext)
  else restoreFiltersFromUrl()
  urlSyncReady = true
  fetchActivities()
})

onBeforeUnmount(() => {
  urlSyncReady = false
  fetchSeq += 1
  detailSeq += 1
  stopCountdownTimer()
  syncDebouncedSearch.cancel()
})
</script>

<template>
  <div class="activities-page">
    <header class="act-head ed-page-head ed-page-head--tech clip-reveal" style="--i: 0">
      <div class="act-title-stack">
        <div class="act-title-group">
          <h1 class="display-title act-title">{{ pageTitleText }}</h1>
          <span class="szu-campus-badge">深大沧海 · 粤海校区</span>
        </div>
        <p class="act-subtitle">{{ pageSubtitleText }}</p>
      </div>

      <div class="act-head-right">
        <span class="head-stats-pill mono-meta tabular-nums" :class="{ 'is-live': statusCounts.live > 0 }">
          <span v-if="statusCounts.live > 0" class="head-live-dot" aria-hidden="true" />
          <span>
            {{
              statusCounts.live > 0
                ? `${statusCounts.open} 场开放 · ${statusCounts.live} 场签到中`
                : `${statusCounts.open} 场开放 · 共 ${statusCounts.total} 场`
            }}
          </span>
        </span>
        <button
          type="button"
          class="ed-btn ed-btn--outline"
          title="一键导出本班全部未取消活动至系统日历 (.ics)"
          :disabled="activities.length === 0"
          @click="handleExportBatchCalendar"
        >
          <CalendarPlus :size="15" aria-hidden="true" /><span>导出日程</span>
        </button>
        <button
          v-if="canManageActivity"
          type="button"
          class="ed-btn ed-btn--accent"
          @click="openCreateActivityModal"
        >
          <Plus :size="15" aria-hidden="true" /><span>发起活动</span>
        </button>
      </div>
    </header>

    <ActivityTelemetrySection
      v-if="isCommittee || isTeacher"
      v-model:selected-status="selectedStatus"
      class="clip-reveal"
      style="--i: 1"
      :activities="activities"
      :categories="categories"
      :loading="loading"
      :status-counts="statusCounts"
      :active-status-label="activeStatusLabel"
      :is-teacher="isTeacher"
    />

    <div class="filter-bar act-filter-bar clip-reveal" style="--i: 2">
      <div class="filter-tabs"><EditorialTabs v-model="selectedStatus" :items="statusTabs" /></div>
      <div class="filter-controls">
        <label for="act-cat-filter" class="sr-only">按活动分类筛选</label>
        <select
          id="act-cat-filter"
          v-model="selectedCategoryId"
          name="category_filter"
          class="ed-select cat-select"
        >
          <option value="">全部分类</option>
          <option v-for="cat in categories" :key="cat.category_id" :value="cat.category_id">
            {{ shortCategoryName(cat.category_name) }}
          </option>
        </select>

        <div class="search-wrap">
          <label for="act-search-input" class="sr-only">搜索活动或地点（按 / 聚焦）</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="act-search-input"
            ref="searchInputRef"
            v-model="searchKeyword"
            name="activity_search"
            type="text"
            autocomplete="off"
            aria-keyshortcuts="/"
            class="ed-input search-input act-search-input"
            placeholder="搜索活动或地点… ( / )"
          />
          <button
            v-if="searchKeyword"
            type="button"
            class="ed-search-clear"
            aria-label="清空搜索关键词"
            @click="clearSearch"
          >
            <X :size="13" aria-hidden="true" />
          </button>
        </div>

        <div class="view-switch" role="group" aria-label="活动列表视图切换">
          <button
            type="button"
            class="view-switch-btn"
            :class="{ 'is-active': viewMode === 'cards' }"
            :aria-pressed="viewMode === 'cards'"
            @click="viewMode = 'cards'"
          >
            <LayoutGrid :size="14" aria-hidden="true" />
            <span>卡片</span>
          </button>
          <button
            type="button"
            class="view-switch-btn"
            :class="{ 'is-active': viewMode === 'timeline' }"
            :aria-pressed="viewMode === 'timeline'"
            @click="viewMode = 'timeline'"
          >
            <CalendarDays :size="14" aria-hidden="true" />
            <span>日程轴</span>
          </button>
          <button
            v-if="isCommittee || isTeacher"
            type="button"
            class="view-switch-btn"
            :class="{ 'is-active': viewMode === 'table' }"
            :aria-pressed="viewMode === 'table'"
            @click="viewMode = 'table'"
          >
            <Table2 :size="14" aria-hidden="true" />
            <span>汇总表</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="hasActiveFilters && !loading" class="active-filter-strip">
      <span class="mono-meta tabular-nums text-secondary">
        筛选命中 <strong>{{ filteredActivities.length }}</strong> / {{ activities.length }} 场活动
        <template v-if="onlyCheckinActive"> · 仅看现场签到中</template>
      </span>
      <button type="button" class="filter-reset-link" @click="resetFilters">清空筛选</button>
    </div>

    <VernierRule
      v-if="isCommittee || isTeacher"
      class="act-list-rule clip-reveal"
      style="--i: 3"
      index="02"
      :label="
        viewMode === 'table'
          ? '班级活动考勤汇总表'
          : viewMode === 'timeline'
            ? '班级活动月度日程轴'
            : '焦点活动与海报画廊'
      "
      :meta="`共 ${filteredActivities.length} 场`"
    />

    <SkeletonLoader
      v-if="switchingGrade || (loading && activities.length === 0 && !loadError)"
      variant="card-grid"
      :count="4"
      :label="switchingGrade ? '正在切换年级并加载活动列表…' : '正在加载活动列表…'"
    />
    <div v-else-if="showLoadErrorState" class="ledger-frame">
      <EmptyState
        variant="ledger"
        :code="loadError.codeLabel"
        title="活动列表加载失败"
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
            @click="retryFetchActivities"
          >
            <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
            <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
          </button>
        </template>
      </EmptyState>
    </div>
    <div v-else-if="filteredActivities.length === 0" class="ledger-frame">
      <EmptyState variant="ledger" title="暂无符合条件的活动" description="切换状态或换个关键词试试">
        <template #action>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetFilters">
            重置筛选
          </button>
        </template>
      </EmptyState>
    </div>

    <Transition v-else name="act-view-swap" mode="out-in">
      <ActivityAgendaTimeline
        v-if="viewMode === 'timeline'"
        key="view-timeline"
        :activities="filteredActivities"
        :now-tick="nowTick"
        :highlighted-id="highlightedActivityId"
        :can-participate="canParticipate"
        :is-committee="isCommittee"
        :is-teacher="isTeacher"
        @open-detail="openDefaultDetail"
      />

      <div
        v-else-if="viewMode === 'cards' || !(isCommittee || isTeacher)"
        key="view-cards"
        class="gallery-stack"
      >
        <ActivitySpotlightBanner
          v-if="spotlightActivity"
          :activity="spotlightActivity"
          :highlighted="Number(spotlightActivity.activity_id) === Number(highlightedActivityId)"
          :can-participate="canParticipate"
          :can-manage="canManageActivity"
          :is-teacher="isTeacher"
          :checkin-code="checkinInputs[spotlightActivity.activity_id] || ''"
          :countdown-seconds="getLiveRemainingSeconds(spotlightActivity)"
          :busy-map="busyMap"
          @update:checkin-code="(val) => (checkinInputs[spotlightActivity.activity_id] = val)"
          @open-detail="openDefaultDetail"
          @open-summary="(act) => openDetail(act, 'summary')"
          @add-calendar="handleAddCalendar"
          @open-projector="openProjectorModal"
          @quick-checkin="handleCommitteeQuickCheckin"
          @register="handleRegister"
          @settle="handleSettleSession"
          @open-pass="openPassModal"
          @cancel="handleCancelReg"
          @leave-waitlist="handleLeaveWaitlist"
          @join-waitlist="handleJoinWaitlist"
          @open-session="openCreateSessionModal"
          @edit="openEditActivityModal"
          @cancel-activity="(act) => openConfirmActivityAction('CANCEL', act)"
          @delete-activity="(act) => openConfirmActivityAction('DELETE', act)"
          @checkin="handleStudentCheckin"
        />

      <section v-if="galleryActivities.length > 0" class="bento-poster-grid" aria-label="班级活动海报画廊">
        <ActivityRowCard
          v-for="(act, idx) in galleryActivities"
          :key="act.activity_id"
          :activity="act"
          :index="idx"
          :can-participate="canParticipate"
          :can-settle="canManageActivity"
          :is-committee="isCommittee"
          :is-teacher="isTeacher"
          :checkin-code="checkinInputs[act.activity_id] || ''"
          :countdown-seconds="getLiveRemainingSeconds(act)"
          :busy-map="busyMap"
          :highlighted="Number(act.activity_id) === Number(highlightedActivityId)"
          @update:checkin-code="(val) => (checkinInputs[act.activity_id] = val)"
          @checkin="handleStudentCheckin(act)"
          @quick-checkin="handleCommitteeQuickCheckin(act)"
          @settle="handleSettleSession(act)"
          @register="handleRegister(act)"
          @cancel="handleCancelReg(act)"
          @join-waitlist="handleJoinWaitlist(act)"
          @leave-waitlist="handleLeaveWaitlist(act)"
          @open-session="openCreateSessionModal(act)"
          @open-projector="openProjectorModal(act)"
          @open-detail="openDetail"
          @open-summary="openDetail(act, 'summary')"
          @open-pass="openPassModal(act)"
          @edit="openEditActivityModal(act)"
        />
      </section>
    </div>

      <ActivitySummaryTable
        v-else-if="isCommittee || isTeacher"
        key="view-table"
        :activities="filteredActivities"
        :now-tick="nowTick"
        :highlighted-id="highlightedActivityId"
        :can-participate="canParticipate"
        :can-manage="canManageActivity"
        :is-teacher="isTeacher"
        :busy-map="busyMap"
        @open-detail="openDefaultDetail"
        @open-summary="(act) => openDetail(act, 'summary')"
        @open-pass="openPassModal"
        @add-calendar="handleAddCalendar"
        @register="handleRegister"
        @cancel="handleCancelReg"
        @quick-checkin="handleCommitteeQuickCheckin"
        @settle="handleSettleSession"
        @create-session="openCreateSessionModal"
        @edit="openEditActivityModal"
        @cancel-activity="(act) => openConfirmActivityAction('CANCEL', act)"
        @delete="(act) => openConfirmActivityAction('DELETE', act)"
      />
    </Transition>

    <ActivityDetailDrawer
      :open="showDetailModal"
      :loading="detailLoading"
      :detail="detailData"
      v-model:active-tab="detailTab"
      :user-role="userRole"
      :my-student-id="myStudentId"
      :can-manage="canManageActivity"
      :is-teacher="isTeacher"
      :editing-summary="editingSummary"
      :saving-summary="savingSummary"
      :summary-form="summaryForm"
      @close="showDetailModal = false"
      @start-edit-summary="startEditSummary"
      @cancel-edit-summary="editingSummary = false"
      @save-summary="handleSaveSummary"
      @edit-activity="openEditActivityModal"
      @cancel-activity="(act) => openConfirmActivityAction('CANCEL', act)"
      @delete-activity="(act) => openConfirmActivityAction('DELETE', act)"
      @attendance-adjusted="handleAttendanceAdjusted"
      @open-projector="openProjectorModal"
    />

    <ActivityFormModals
      :show-create="showCreateModal"
      :creating="creatingActivity"
      :create-form="createForm"
      :editing-activity="editingActivity"
      :categories="categories"
      :approved-budgets="approvedBudgets"
      :show-session="showSessionModal"
      :creating-session="creatingSession"
      :session-target="sessionTargetAct"
      :session-form="sessionForm"
      :settle-report="settleReport"
      @close-create="closeCreateActivityModal"
      @submit-create="handleCreateActivity"
      @close-session="showSessionModal = false"
      @submit-session="handleCreateSession"
      @close-settle="settleReport = null"
    />

    <ActivityPassModal
      v-model="showPassModal"
      :activity="activePassActivity"
      :holder-name="myDisplayName"
      :holder-no="myAccountNo"
      :student-id="myStudentId || 0"
    />

    <CheckinProjectorModal
      v-model="showProjectorModal"
      :session-id="projectorSessionId"
      :activity="activeProjectorActivity"
      :can-settle="canManageActivity || isTeacher"
      :settling="Boolean(projectorSessionId && busyMap[`settle_${projectorSessionId}`])"
      @close="closeProjectorModal"
      @extended="handleProjectorExtended"
      @settle="handleProjectorSettle"
    />

    <BaseModal
      :model-value="Boolean(pendingActionModal)"
      :title="pendingActionModal?.type === 'CANCEL' ? '确认取消该活动？' : '确认删除该活动？'"
      :subtitle="pendingActionModal?.activity?.title || ''"
      max-width="440px"
      :close-on-overlay="!runningPendingAction"
      @close="pendingActionModal = null"
    >
      <p class="confirm-body-text">
        <template v-if="pendingActionModal?.type === 'CANCEL'">
          取消后将同步关闭该活动下仍在进行中的签到场次，活动状态将标记为「已取消」，不重复发放积分。
        </template>
        <template v-else>
          未结算的草稿活动将被永久删除；若活动已存在结算考勤记录，数据库触发器
          <code class="inline-code">trg_before_activity_delete</code> 将自动拦截保护。
        </template>
      </p>
      <template #footer>
        <button
          type="button"
          class="ed-btn ed-btn--outline"
          :disabled="runningPendingAction"
          @click="pendingActionModal = null"
        >
          返回
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--accent"
          :disabled="runningPendingAction"
          @click="executePendingActivityAction"
        >
          {{
            runningPendingAction
              ? '处理中…'
              : pendingActionModal?.type === 'CANCEL'
                ? '确认取消活动'
                : '确认删除活动'
          }}
        </button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.activities-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
  max-width: 100%;
}

.act-head {
  gap: 16px 24px;
}

.act-title-stack {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1 1 280px;
  min-width: 0;
}

.act-title-group {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.act-title {
  font-size: clamp(1.65rem, 2.25vw, 2rem);
  color: var(--ink-primary);
}

.act-subtitle {
  font-size: 13.5px;
  line-height: 1.5;
  color: var(--ink-secondary);
}

.szu-campus-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.03em;
  white-space: nowrap;
  flex-shrink: 0;
}

.act-head-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.act-head-right > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.head-stats-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 12px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  color: var(--accent);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.head-stats-pill.is-live {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
  color: var(--jade);
}

.head-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--jade);
  flex-shrink: 0;
}

.act-filter-bar {
  max-width: 100%;
}

.filter-controls {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 8px;
  flex-wrap: wrap;
}

.cat-select {
  width: auto;
  min-width: 112px;
  height: 34px;
  font-size: 13px;
  flex-shrink: 0;
}

.act-search-input {
  width: 224px;
  padding-right: 34px;
}

.active-filter-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
  padding: 8px 14px;
  margin-top: -12px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  font-size: 12.5px;
}

.active-filter-strip > span {
  min-width: 0;
}

.filter-reset-link {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--accent);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
}

.filter-reset-link:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.act-list-rule {
  margin-top: 0;
  margin-bottom: -10px;
}

.act-view-swap-enter-active {
  transition:
    opacity 210ms var(--ease-out-quart),
    transform 220ms var(--ease-out-quart);
}

.act-view-swap-leave-active {
  transition:
    opacity 120ms var(--ease-in-fast),
    transform 120ms var(--ease-in-fast);
}

.act-view-swap-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.act-view-swap-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.gallery-stack {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}

.bento-poster-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  min-width: 0;
}

.ledger-frame {
  border: 1px solid var(--border-strong);
  background-color: var(--surface-card);
  min-width: 0;
  max-width: 100%;
  overflow-x: clip;
}

.confirm-body-text {
  font-size: 14px;
  line-height: 1.65;
  color: var(--ink-secondary);
}

.inline-code {
  padding: 1px 5px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--accent);
}

@media (max-width: 820px) {
  .bento-poster-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 768px) {
  .activities-page {
    gap: 20px;
  }

  .act-list-rule {
    margin-top: 0;
    margin-bottom: -8px;
  }

  .act-filter-bar {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
  }

  .act-filter-bar .filter-tabs {
    flex: none;
    width: 100%;
    margin-bottom: 0;
    border-bottom: 1px solid var(--border-default);
  }

  .filter-controls {
    width: 100%;
    padding-bottom: 10px;
  }

  .search-wrap {
    flex: 1;
    min-width: 140px;
  }

  .search-wrap .act-search-input {
    width: 100%;
  }
}

@media (max-width: 520px) {
  .act-head-right {
    width: 100%;
    justify-content: space-between;
  }

  .filter-controls {
    flex-direction: column;
    align-items: stretch;
  }

  .cat-select {
    width: 100%;
  }

  .filter-controls .view-switch {
    width: 100%;
  }

  .filter-controls .view-switch-btn {
    flex: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .act-view-swap-enter-active,
  .act-view-swap-leave-active {
    transition: none;
  }

  .act-view-swap-enter-from,
  .act-view-swap-leave-to {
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
