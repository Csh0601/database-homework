<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import {
  Search,
  X,
  Plus,
  LayoutGrid,
  CalendarDays,
  Table2,
  Ticket,
  CalendarPlus,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Timer,
  MapPin,
  Pencil,
  Trash2,
  Ban,
  FileText,
  Zap,
} from 'lucide-vue-next'
import api, { authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import { useRoleRefresh, useEscapeKey, prefersReducedMotion } from '../composables/useMotion'
import {
  clampNumber,
  cleanBookTitle,
  debounce,
  extractErrorMessage,
  formatCountdown,
  formatDateRange,
} from '../utils/format'
import { downloadActivityIcs, downloadBatchActivitiesIcs } from '../utils/icsCalendar'
import BaseModal from '../components/ui/BaseModal.vue'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import VernierRule from '../components/ui/VernierRule.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import ActivityTelemetrySection from '../components/activities/ActivityTelemetrySection.vue'
import ActivitySummaryTable from '../components/activities/ActivitySummaryTable.vue'
import ActivityRowCard from '../components/activities/ActivityRowCard.vue'
import ActivityAgendaTimeline from '../components/activities/ActivityAgendaTimeline.vue'
import ActivityDetailDrawer from '../components/activities/ActivityDetailDrawer.vue'
import ActivityFormModals from '../components/activities/ActivityFormModals.vue'
import ActivityPassModal from '../components/activities/ActivityPassModal.vue'

const props = defineProps({
  currentUser: { type: Object, default: null },
  workspace: { type: Object, default: null },
  highlightLab: { type: String, default: '' },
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
const ATT_MAP = { PRESENT: '已核验入场', LATE: '已核验入场 · 迟到', LEAVE: '公假免签' }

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
const nowTick = ref(0)
const categories = ref([])
const activities = ref([])
const approvedBudgets = ref([])
const selectedStatus = ref('ALL')
const selectedCategoryId = ref('')
const searchKeyword = ref('')
const debouncedKeyword = ref('')
const searchInputRef = ref(null)
const heroSpotlightHostRef = ref(null)
const heroSpotlightOverlayRef = ref(null)
const viewMode = ref('cards')
const checkinInputs = reactive({})
const busyMap = reactive({})

useDraftingSpotlight(heroSpotlightHostRef, heroSpotlightOverlayRef, {
  damping: 0.18,
  activeOpacity: 1,
})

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
    Boolean(debouncedKeyword.value),
)

const activePassActivity = computed(() => {
  if (!passTargetAct.value) return null
  return (
    activities.value.find((a) => Number(a.activity_id) === Number(passTargetAct.value.activity_id)) ||
    passTargetAct.value
  )
})

const filteredActivities = computed(() => {
  const kw = debouncedKeyword.value
  const catId = selectedCategoryId.value === '' ? null : Number(selectedCategoryId.value)
  const includeBudget = canManageActivity.value || isTeacher.value
  return activities.value.filter((act) => {
    if (selectedStatus.value !== 'ALL' && act.activity_status !== selectedStatus.value) return false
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

function getActivityStatusInfo(act) {
  if (act?.active_session) return { label: '签到中', tone: 'jade' }
  const st = String(act?.activity_status || '').toUpperCase()
  if (st === 'OPEN') return { label: '可报名', tone: 'jade' }
  if (st === 'FULL') return { label: '已满员', tone: 'accent' }
  if (st === 'CANCELLED') return { label: '已取消', tone: 'muted' }
  return { label: '已结束', tone: 'muted' }
}

function getRemainingSlots(act) {
  const raw =
    act?.remaining_slots != null
      ? Number(act.remaining_slots)
      : Number(act?.max_participants || 0) - Number(act?.current_participants || 0)
  return clampNumber(raw, 0, Number.MAX_SAFE_INTEGER, 0)
}

function getFillPercent(act) {
  const raw =
    act?.fill_rate_pct != null
      ? Number(act.fill_rate_pct)
      : Number(act?.max_participants) > 0
        ? (Number(act?.current_participants || 0) * 100) / Number(act.max_participants)
        : 0
  return clampNumber(raw, 0, 100, 0)
}

function getTableBarTone(act) {
  if (act?.active_session) return 'is-live'
  if (act?.activity_status === 'ENDED' || act?.activity_status === 'CANCELLED') return 'is-ended'
  if (act?.activity_status === 'FULL' || getRemainingSlots(act) <= 0) return 'is-full'
  if (act?.activity_status === 'OPEN') return 'is-open'
  return 'is-ended'
}

const formatActivityTimeRange = (act) =>
  formatDateRange(act?.start_time, act?.end_time, { fallback: '待定', short: true })

function isActCheckedIn(act) {
  const reg = String(act?.my_reg_status || '').toUpperCase()
  const activeAtt = String(act?.active_session?.my_attendance_status || '').toUpperCase()
  const latestAtt = String(act?.latest_session?.my_attendance_status || '').toUpperCase()
  return (
    reg === 'CHECKED_IN' ||
    activeAtt === 'PRESENT' ||
    activeAtt === 'LATE' ||
    latestAtt === 'PRESENT' ||
    latestAtt === 'LATE'
  )
}

const isActRegistered = (act) => String(act?.my_reg_status || '').toUpperCase() === 'REGISTERED'
const isActLiveLifecycle = (act) => act?.activity_status !== 'ENDED' && act?.activity_status !== 'CANCELLED'
const isActFull = (act) => act?.activity_status === 'FULL' || getRemainingSlots(act) <= 0
const canSelfRegister = (act) =>
  canParticipate.value && act?.activity_status === 'OPEN' && getRemainingSlots(act) > 0 && !isActRegistered(act) && !isActCheckedIn(act)
const canSelfCancelReg = (act) =>
  canParticipate.value && isActRegistered(act) && !isActCheckedIn(act) && isActLiveLifecycle(act)
const getAttendanceLabel = (act) =>
  ATT_MAP[String(act?.active_session?.my_attendance_status || '').toUpperCase()] || '已核验入场'
const openDefaultDetail = (act) =>
  openDetail(act, act?.activity_status === 'ENDED' ? 'summary' : 'attendance')

const spotlightTicketLabel = computed(() => {
  if (isTeacher.value) return '考勤与报名督导摘要'
  if (spotlightActivity.value?.active_session) {
    return canManageActivity.value ? '班委现场签到管控' : '现场考勤核验通道'
  }
  return '实时席位与报名通道'
})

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

async function scrollToHighlighted() {
  const id = highlightedActivityId.value
  if (!id) return
  if (!filteredActivities.value.some((a) => Number(a.activity_id) === Number(id))) resetFilters()
  await nextTick()
  document
    .getElementById(`activity-row-${id}`)
    ?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' })
}

async function fetchActivities() {
  const seq = ++fetchSeq
  loading.value = true
  try {
    const res = await api.get('/activities')
    if (seq !== fetchSeq) return
    nowTick.value = 0
    categories.value = res?.categories || []
    activities.value = res?.activities || []
    approvedBudgets.value = res?.approved_budgets || []
    for (const act of activities.value) {
      if (act.active_session && checkinInputs[act.activity_id] === undefined) {
        checkinInputs[act.activity_id] = ''
      }
    }
    if (props.highlightLab) await scrollToHighlighted()
  } catch (err) {
    if (seq === fetchSeq) handleApiError(err, '加载活动列表失败')
  } finally {
    if (seq === fetchSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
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
      pushToast({
        type: 'info',
        title: '已取消报名',
        message: res?.message || '名额已释放',
      })
      await fetchActivities()
      emit('refresh-user')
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

function handleSettleSession(act, sessionObj = null) {
  if (!canManageActivity.value) return
  const sess = sessionObj || act.active_session
  if (!sess) return
  return runAction({
    key: `settle_${sess.session_id}`,
    errTitle: '结算考勤失败',
    errFallback: '请检查签到状态',
    run: () => api.post(`/activities/sessions/${sess.session_id}/settle`),
    onOk: async (res) => {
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

function handleGlobalKeydown(e) {
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return
  const tag = String(e.target?.tagName || '').toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable) return
  e.preventDefault()
  searchInputRef.value?.focus()
}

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

watch(hasLiveCountdown, syncCountdownTimer, { immediate: true })

watch(
  () => authState.activeClassId,
  (nextCid, prevCid) => {
    if (nextCid === prevCid) return
    switchingGrade.value = true
    activities.value = []
    approvedBudgets.value = []
    showDetailModal.value = false
    detailData.value = null
    showCreateModal.value = false
    editingActivity.value = null
    showSessionModal.value = false
    showPassModal.value = false
    pendingActionModal.value = null
    settleReport.value = null
    resetFilters()
    fetchActivities()
  },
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
      pendingActionModal.value ||
        showPassModal.value ||
        settleReport.value ||
        showSessionModal.value ||
        showCreateModal.value ||
        showDetailModal.value,
    ),
  () => {
    if (pendingActionModal.value) pendingActionModal.value = null
    else if (showPassModal.value) showPassModal.value = false
    else if (settleReport.value) settleReport.value = null
    else if (showSessionModal.value) showSessionModal.value = false
    else if (showCreateModal.value) closeCreateActivityModal()
    else if (showDetailModal.value) showDetailModal.value = false
  },
)

useRoleRefresh(() => props.currentUser, fetchActivities, { delay: 80 })

onMounted(() => {
  fetchActivities()
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleGlobalKeydown)
  }
})

onBeforeUnmount(() => {
  stopCountdownTimer()
  syncDebouncedSearch.cancel()
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleGlobalKeydown)
  }
})
</script>

<template>
  <div class="activities-page">
    <header class="act-head clip-reveal" style="--i: 0">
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
            class="ed-input search-input act-search-input"
            placeholder="搜索活动或地点… ( / )"
          />
          <button
            v-if="searchKeyword"
            type="button"
            class="search-clear-btn"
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
      v-if="switchingGrade || (loading && activities.length === 0)"
      variant="card-grid"
      :count="4"
      :label="switchingGrade ? '正在切换年级并加载活动列表…' : '正在加载活动列表…'"
    />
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
        <section
          v-if="spotlightActivity"
          :id="`activity-row-${spotlightActivity.activity_id}`"
          class="spotlight-hero-banner"
          :class="{
            'is-live': Boolean(spotlightActivity.active_session),
            'is-highlighted': Number(spotlightActivity.activity_id) === Number(highlightedActivityId),
          }"
          aria-label="焦点推荐活动"
        >
          <div ref="heroSpotlightHostRef" class="hero-dark-stage">
            <div ref="heroSpotlightOverlayRef" class="hero-drafting-spotlight" aria-hidden="true" />
            <div class="hero-kicker-row">
            <span
              v-if="spotlightActivity.active_session"
              class="hero-pill is-live"
              :title="
                getLiveRemainingSeconds(spotlightActivity) > 0
                  ? `现场签到剩余 ${formatCountdown(getLiveRemainingSeconds(spotlightActivity))}`
                  : '现场签到进行中'
              "
            >
              <i class="hero-live-dot" aria-hidden="true" />
              <span>现场签到中</span>
              <span
                v-if="getLiveRemainingSeconds(spotlightActivity) > 0"
                class="hero-live-countdown tabular-nums"
              >
                · {{ formatCountdown(getLiveRemainingSeconds(spotlightActivity)) }}
              </span>
            </span>
            <span v-else class="hero-pill is-gold">焦点推荐</span>
            <span class="hero-pill" :title="spotlightActivity.category_name || '特色班活动'">
              {{ shortCategoryName(spotlightActivity.category_name) || '特色班活动' }}
            </span>
            <span class="hero-pill mono-meta tabular-nums">+{{ spotlightActivity.reward_points }} 素拓分</span>
            <span v-if="Number(spotlightActivity.is_mandatory) === 1" class="hero-pill is-mandatory">
              必修
            </span>
            <span v-if="canParticipate && isActCheckedIn(spotlightActivity)" class="hero-pill is-jade">
              <CheckCircle2 :size="13" aria-hidden="true" />已核验入场
            </span>
            <span v-else-if="canParticipate && isActRegistered(spotlightActivity)" class="hero-pill is-jade">
              已报名
            </span>
          </div>

          <h2 class="hero-event-title">
            <button
              type="button"
              class="hero-title-btn"
              :title="spotlightActivity.title"
              @click="openDefaultDetail(spotlightActivity)"
            >
              {{ spotlightActivity.title }}
            </button>
          </h2>

          <div class="hero-schedule-facts">
            <p class="hero-fact-line tabular-nums">
              <Clock :size="15" class="fact-icon" aria-hidden="true" />
              <span
                class="hero-fact-text truncate"
                :title="formatDateRange(spotlightActivity.start_time, spotlightActivity.end_time, { fallback: '待定' })"
              >
                {{ formatActivityTimeRange(spotlightActivity) }}
              </span>
            </p>
            <p class="hero-fact-line">
              <MapPin :size="15" class="fact-icon" aria-hidden="true" />
              <span
                class="hero-fact-text truncate"
                :title="spotlightActivity.location || '深圳大学沧海校区致真楼'"
              >
                {{ spotlightActivity.location || '深圳大学沧海校区致真楼' }}
              </span>
            </p>
          </div>

          <div class="hero-utility-links">
            <button type="button" class="hero-util-btn" @click="openDefaultDetail(spotlightActivity)">
              <span>查看活动详情</span>
              <ArrowUpRight :size="15" aria-hidden="true" />
            </button>
            <button type="button" class="hero-util-btn" @click="handleAddCalendar(spotlightActivity)">
              <CalendarPlus :size="14" aria-hidden="true" />
              <span>加入日历</span>
            </button>
          </div>
        </div>

        <div class="hero-ticket-stub" :class="{ 'is-live': Boolean(spotlightActivity.active_session) }">
          <div class="ticket-head-row">
            <span class="ticket-head-label">{{ spotlightTicketLabel }}</span>
            <StatusBadge
              class="ticket-status-badge"
              :tone="getActivityStatusInfo(spotlightActivity).tone"
              :label="getActivityStatusInfo(spotlightActivity).label"
              dot
              size="sm"
            />
          </div>

          <div class="ticket-big-stat">
            <template v-if="spotlightActivity.active_session">
              <div class="ticket-live-head">
                <strong class="ticket-headline-num is-status-text">现场签到进行中</strong>
                <span
                  v-if="getLiveRemainingSeconds(spotlightActivity) > 0"
                  class="ticket-countdown-badge mono-meta tabular-nums"
                  :title="`现场签到剩余 ${formatCountdown(getLiveRemainingSeconds(spotlightActivity))}`"
                >
                  <Timer :size="13" aria-hidden="true" />
                  <span>{{ formatCountdown(getLiveRemainingSeconds(spotlightActivity)) }}</span>
                </span>
              </div>
              <span class="ticket-sub-stat mono-meta tabular-nums">
                已报 {{ spotlightActivity.current_participants }}/{{ spotlightActivity.max_participants }}
                <template v-if="canManageActivity || isTeacher">
                  · 已签 {{ spotlightActivity.active_session.checked_in_count ?? 0 }} 人
                </template>
              </span>
            </template>
            <template v-else>
              <div class="ticket-ratio-line">
                <strong class="ticket-headline-num tabular-nums">
                  {{ spotlightActivity.current_participants }} / {{ spotlightActivity.max_participants }}
                </strong>
                <span class="ticket-unit">已报名</span>
                <span class="ticket-pct mono-meta tabular-nums">{{ Math.round(getFillPercent(spotlightActivity)) }}%</span>
              </div>
              <span class="ticket-sub-stat">
                <template v-if="spotlightActivity.activity_status === 'CANCELLED'">活动已取消</template>
                <template v-else-if="spotlightActivity.activity_status === 'ENDED'">活动已圆满结束</template>
                <template
                  v-else-if="
                    spotlightActivity.activity_status === 'FULL' || getRemainingSlots(spotlightActivity) <= 0
                  "
                >
                  名额已满员
                </template>
                <template v-else>余 {{ getRemainingSlots(spotlightActivity) }} 席开放中</template>
              </span>
            </template>

            <div class="ticket-progress-track" aria-hidden="true">
              <div
                class="ticket-progress-fill"
                :class="getTableBarTone(spotlightActivity)"
                :style="{ width: `${getFillPercent(spotlightActivity)}%` }"
              />
            </div>
          </div>

          <div class="ticket-cta-zone">
            <template v-if="isTeacher">
              <div v-if="spotlightActivity.active_session" class="ticket-supervisor-box">
                <span
                  v-if="spotlightActivity.active_session.checkin_code"
                  class="ticket-supervisor-code mono-meta"
                >
                  现场口令：<strong>{{ spotlightActivity.active_session.checkin_code }}</strong>
                </span>
                <span class="ticket-supervisor-meta mono-meta">
                  已签到 {{ spotlightActivity.active_session.checked_in_count ?? 0 }} 人 · 督导只读
                </span>
              </div>
              <button
                type="button"
                class="btn-ticket-accent"
                @click="openDefaultDetail(spotlightActivity)"
              >
                <span>审阅考勤与名册详情</span>
                <ArrowUpRight :size="15" aria-hidden="true" />
              </button>
              <button
                v-if="spotlightActivity.summary_detail"
                type="button"
                class="btn-ticket-outline"
                @click="openDetail(spotlightActivity, 'summary')"
              >
                <FileText :size="14" aria-hidden="true" />
                <span>查看活动总结</span>
              </button>
            </template>

            <template v-else-if="canManageActivity">
              <div v-if="spotlightActivity.active_session" class="ticket-admin-box">
                <div class="admin-panel-head">
                  <span class="admin-panel-title">现场签到管控</span>
                  <span class="admin-panel-count mono-meta tabular-nums">
                    已签 {{ spotlightActivity.active_session.checked_in_count ?? 0 }} 人
                  </span>
                </div>

                <div v-if="spotlightActivity.active_session.checkin_code" class="admin-code-banner mono-meta">
                  <span class="admin-code-label">6 位现场口令</span>
                  <strong class="admin-code-value">{{ spotlightActivity.active_session.checkin_code }}</strong>
                </div>

                <div v-if="canParticipate" class="admin-self-row">
                  <div
                    v-if="
                      spotlightActivity.active_session.my_attendance_status || isActCheckedIn(spotlightActivity)
                    "
                    class="ticket-verified-box"
                  >
                    <CheckCircle2 :size="15" aria-hidden="true" />
                    <span>本人{{ getAttendanceLabel(spotlightActivity) }}</span>
                  </div>
                  <button
                    v-else-if="isActRegistered(spotlightActivity)"
                    type="button"
                    class="btn-ticket-outline"
                    :disabled="Boolean(busyMap[`chk_${spotlightActivity.active_session.session_id}`])"
                    @click="handleCommitteeQuickCheckin(spotlightActivity)"
                  >
                    <Zap :size="14" aria-hidden="true" />
                    <span>
                      {{
                        busyMap[`chk_${spotlightActivity.active_session.session_id}`]
                          ? '正在快速签到…'
                          : '本人快速签到'
                      }}
                    </span>
                  </button>
                  <button
                    v-else-if="
                      spotlightActivity.activity_status === 'OPEN' && getRemainingSlots(spotlightActivity) > 0
                    "
                    type="button"
                    class="btn-ticket-outline"
                    :disabled="Boolean(busyMap[`reg_${spotlightActivity.activity_id}`])"
                    @click="handleRegister(spotlightActivity)"
                  >
                    {{ busyMap[`reg_${spotlightActivity.activity_id}`] ? '报名中…' : '本人先报名参与' }}
                  </button>
                </div>

                <button
                  type="button"
                  class="btn-ticket-accent"
                  :disabled="Boolean(busyMap[`settle_${spotlightActivity.active_session.session_id}`])"
                  @click="handleSettleSession(spotlightActivity)"
                >
                  {{
                    busyMap[`settle_${spotlightActivity.active_session.session_id}`]
                      ? '结算中…'
                      : '结算考勤与积分'
                  }}
                </button>
              </div>

              <template v-else>
                <button
                  v-if="canSelfRegister(spotlightActivity)"
                  type="button"
                  class="btn-ticket-accent"
                  :disabled="Boolean(busyMap[`reg_${spotlightActivity.activity_id}`])"
                  @click="handleRegister(spotlightActivity)"
                >
                  {{ busyMap[`reg_${spotlightActivity.activity_id}`] ? '报名提交中…' : '立即报名' }}
                </button>

                <template v-else-if="canParticipate && (isActRegistered(spotlightActivity) || isActCheckedIn(spotlightActivity))">
                  <button type="button" class="btn-ticket-accent" @click="openPassModal(spotlightActivity)">
                    <Ticket :size="16" aria-hidden="true" />
                    <span>电子入场券</span>
                  </button>
                  <button
                    v-if="canSelfCancelReg(spotlightActivity)"
                    type="button"
                    class="btn-ticket-outline"
                    :disabled="Boolean(busyMap[`cancel_${spotlightActivity.activity_id}`])"
                    @click="handleCancelReg(spotlightActivity)"
                  >
                    {{ busyMap[`cancel_${spotlightActivity.activity_id}`] ? '取消中…' : '取消报名' }}
                  </button>
                </template>

                <button
                  v-if="isActLiveLifecycle(spotlightActivity)"
                  type="button"
                  class="btn-ticket-outline"
                  @click="openCreateSessionModal(spotlightActivity)"
                >
                  开启现场签到
                </button>
              </template>

              <div class="ticket-committee-ops" role="group" aria-label="活动管理操作">
                <button type="button" class="ops-chip-btn" @click="openEditActivityModal(spotlightActivity)">
                  <Pencil :size="12" aria-hidden="true" /><span>编辑</span>
                </button>
                <button type="button" class="ops-chip-btn" @click="openDetail(spotlightActivity, 'summary')">
                  <FileText :size="12" aria-hidden="true" /><span>{{ spotlightActivity.summary_detail ? '查看总结' : '撰写总结' }}</span>
                </button>
                <button
                  v-if="isActLiveLifecycle(spotlightActivity)"
                  type="button"
                  class="ops-chip-btn is-warn"
                  @click="openConfirmActivityAction('CANCEL', spotlightActivity)"
                >
                  <Ban :size="12" aria-hidden="true" /><span>取消活动</span>
                </button>
                <button type="button" class="ops-chip-btn is-danger" @click="openConfirmActivityAction('DELETE', spotlightActivity)">
                  <Trash2 :size="12" aria-hidden="true" /><span>删除</span>
                </button>
              </div>
            </template>

            <template v-else>
              <template v-if="spotlightActivity.active_session">
                <div
                  v-if="spotlightActivity.active_session.my_attendance_status || isActCheckedIn(spotlightActivity)"
                  class="ticket-verified-box"
                >
                  <CheckCircle2 :size="16" aria-hidden="true" />
                  <span>{{ getAttendanceLabel(spotlightActivity) }}</span>
                </div>
                <div v-else class="ticket-checkin-form">
                  <label :for="`hero-chk-${spotlightActivity.activity_id}`" class="sr-only">输入 6 位签到口令</label>
                  <input
                    :id="`hero-chk-${spotlightActivity.activity_id}`"
                    v-model="checkinInputs[spotlightActivity.activity_id]"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="6"
                    class="ticket-code-input mono-meta"
                    placeholder="输入 6 位口令"
                    @keyup.enter="handleStudentCheckin(spotlightActivity)"
                  />
                  <button
                    type="button"
                    class="btn-ticket-accent"
                    :disabled="Boolean(busyMap[`chk_${spotlightActivity.active_session.session_id}`])"
                    @click="handleStudentCheckin(spotlightActivity)"
                  >
                    {{ busyMap[`chk_${spotlightActivity.active_session.session_id}`] ? '签到中…' : '输入口令签到' }}
                  </button>
                </div>
                <button
                  v-if="isActRegistered(spotlightActivity) || isActCheckedIn(spotlightActivity)"
                  type="button"
                  class="btn-ticket-outline"
                  @click="openPassModal(spotlightActivity)"
                >
                  <Ticket :size="15" aria-hidden="true" /><span>电子入场券</span>
                </button>
              </template>

              <template v-else>
                <button
                  v-if="canSelfRegister(spotlightActivity)"
                  type="button"
                  class="btn-ticket-accent"
                  :disabled="Boolean(busyMap[`reg_${spotlightActivity.activity_id}`])"
                  @click="handleRegister(spotlightActivity)"
                >
                  {{ busyMap[`reg_${spotlightActivity.activity_id}`] ? '报名提交中…' : '立即报名' }}
                </button>

                <template v-else-if="canParticipate && (isActRegistered(spotlightActivity) || isActCheckedIn(spotlightActivity))">
                  <button type="button" class="btn-ticket-accent" @click="openPassModal(spotlightActivity)">
                    <Ticket :size="16" aria-hidden="true" /><span>电子入场券</span>
                  </button>
                  <button
                    v-if="canSelfCancelReg(spotlightActivity)"
                    type="button"
                    class="btn-ticket-outline"
                    :disabled="Boolean(busyMap[`cancel_${spotlightActivity.activity_id}`])"
                    @click="handleCancelReg(spotlightActivity)"
                  >
                    {{ busyMap[`cancel_${spotlightActivity.activity_id}`] ? '取消中…' : '取消报名' }}
                  </button>
                </template>

                <button
                  v-else-if="canParticipate && isActFull(spotlightActivity) && isActLiveLifecycle(spotlightActivity)"
                  type="button"
                  class="btn-ticket-outline"
                  @click="openDefaultDetail(spotlightActivity)"
                >
                  名额已满 · 查看详情
                </button>

                <button v-else type="button" class="btn-ticket-accent" @click="openDefaultDetail(spotlightActivity)">
                  查看活动详情
                </button>
              </template>
            </template>
          </div>
        </div>
      </section>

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
          @open-session="openCreateSessionModal(act)"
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
  gap: 20px;
  min-width: 0;
  max-width: 100%;
}

.act-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  border-bottom: 2px solid var(--tech-blue);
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
  font-size: clamp(1.7rem, 2.4vw, 2.15rem);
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
  position: relative;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--jade);
  flex-shrink: 0;
}

.head-live-dot::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background-color: var(--jade);
  pointer-events: none;
  animation: actLiveSonar 1.9s var(--ease-out-quart) infinite;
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
  width: 210px;
  padding-right: 28px;
}

.search-clear-btn {
  position: absolute;
  right: 6px;
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-muted);
  cursor: pointer;
  transition: color 140ms var(--ease-snap);
}

.search-clear-btn:hover {
  color: var(--ink-primary);
}

.active-filter-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
  padding: 7px 12px;
  margin-top: -10px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--hairline);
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
  margin-top: 2px;
  margin-bottom: -8px;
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
  gap: 18px;
  min-width: 0;
}

.spotlight-hero-banner {
  display: grid;
  grid-template-columns: minmax(0, 1.32fr) minmax(290px, 0.68fr);
  border: 1px solid var(--hairline-strong);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-sm);
  min-width: 0;
  transition:
    border-color 200ms var(--ease-out-quart),
    box-shadow 220ms var(--ease-out-quart);
}

.spotlight-hero-banner:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}

.spotlight-hero-banner.is-highlighted {
  outline: 2px solid var(--brass);
  outline-offset: -2px;
}

.hero-dark-stage {
  position: relative;
  overflow: hidden;
  padding: 24px 28px;
  background: linear-gradient(135deg, var(--stage-dark) 0%, var(--stage-dark-2) 100%);
  border-top: 3px solid var(--tech-blue);
  color: var(--stage-ink);
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.hero-dark-stage > :not(.hero-drafting-spotlight) {
  position: relative;
  z-index: 1;
}

.hero-drafting-spotlight {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    400px circle at var(--spot-x, 50%) var(--spot-y, 50%),
    rgba(207, 175, 112, 0.14),
    rgba(24, 47, 83, 0.1) 46%,
    transparent 72%
  );
}

.spotlight-hero-banner.is-live .hero-dark-stage {
  border-top-color: var(--jade-bright);
}

.spotlight-hero-banner.is-live .hero-drafting-spotlight {
  background: radial-gradient(
    400px circle at var(--spot-x, 50%) var(--spot-y, 50%),
    rgba(107, 179, 160, 0.16),
    rgba(207, 175, 112, 0.08) 44%,
    transparent 72%
  );
}

.hero-kicker-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.hero-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  background-color: rgba(255, 255, 255, 0.11);
  color: var(--stage-ink);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.hero-pill.is-gold {
  background-color: rgba(181, 148, 91, 0.22);
  border: 1px solid rgba(207, 175, 112, 0.45);
  color: var(--brass-bright);
  font-weight: 700;
}

.hero-pill.is-live {
  background-color: var(--jade);
  border: 1px solid rgba(107, 179, 160, 0.5);
  color: var(--stage-ink);
  font-weight: 700;
}

.hero-pill.is-mandatory {
  background-color: var(--accent);
  border: 1px solid rgba(255, 255, 255, 0.26);
  color: var(--stage-ink);
}

.hero-pill.is-jade {
  background-color: rgba(31, 106, 88, 0.28);
  border: 1px solid rgba(107, 179, 160, 0.5);
  color: var(--stage-ink);
}

.hero-live-dot {
  position: relative;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--jade-bright);
  flex-shrink: 0;
}

.hero-live-dot::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background-color: var(--jade-bright);
  pointer-events: none;
  animation: actLiveSonar 1.9s var(--ease-out-quart) infinite;
}

@keyframes actLiveSonar {
  0% {
    transform: scale(1);
    opacity: 0.72;
  }
  75%,
  100% {
    transform: scale(2.8);
    opacity: 0;
  }
}

.hero-live-countdown {
  font-family: var(--font-mono);
  font-weight: 700;
  color: var(--stage-ink);
}

.hero-event-title {
  margin: 0;
  line-height: 1.28;
  min-width: 0;
}

.hero-title-btn {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  width: 100%;
  font-family: var(--font-display);
  font-size: 24px;
  font-weight: 700;
  line-height: 1.28;
  color: var(--stage-ink);
  text-align: left;
  cursor: pointer;
  overflow-wrap: break-word;
  transition: color 140ms var(--ease-snap);
}

.hero-title-btn:hover {
  color: var(--brass-bright);
}

.hero-schedule-facts {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.hero-fact-line {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.45;
  color: var(--stage-ink);
}

.hero-fact-text {
  min-width: 0;
  flex: 1 1 auto;
}

.fact-icon {
  flex-shrink: 0;
  color: var(--stage-muted);
}

.hero-utility-links {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--stage-hairline);
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}

.hero-util-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 600;
  color: var(--stage-muted);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 140ms var(--ease-snap);
}

.hero-util-btn:hover {
  color: var(--brass-bright);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.hero-ticket-stub {
  padding: 22px 24px;
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border-top: 3px solid var(--accent);
  border-left: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  min-width: 0;
}

.hero-ticket-stub.is-live {
  border-top-color: var(--jade);
}

.ticket-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.ticket-head-label {
  min-width: 0;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
  white-space: nowrap;
}

.ticket-status-badge {
  white-space: nowrap;
  flex-shrink: 0;
}

.hero-ticket-stub.is-live .ticket-head-label {
  color: var(--jade);
}

.ticket-big-stat {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.ticket-ratio-line {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.ticket-headline-num {
  min-width: 0;
  font-size: 30px;
  font-weight: 700;
  line-height: 1.08;
  letter-spacing: -0.02em;
  color: var(--ink-primary);
  white-space: nowrap;
}

.ticket-headline-num.is-status-text {
  font-family: var(--font-display);
  font-size: 21px;
  line-height: 1.25;
}

.ticket-pct {
  margin-left: auto;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}

.ticket-live-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.ticket-countdown-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  background-color: var(--stage-dark);
  border: 1px solid var(--jade);
  color: var(--jade-bright);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.ticket-unit {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.ticket-sub-stat {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.ticket-progress-track {
  width: 100%;
  height: 6px;
  background-color: var(--bg-muted);
  border: 1px solid var(--hairline);
  overflow: hidden;
}

.ticket-progress-fill {
  height: 100%;
  background-color: var(--tech-blue);
  transition: width 360ms var(--ease-expo);
}

.ticket-progress-fill.is-live {
  background-color: var(--jade);
}

.ticket-progress-fill.is-full {
  background-color: var(--accent);
}

.ticket-progress-fill.is-ended {
  background-color: var(--ink-muted);
}

.ticket-cta-zone {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ticket-checkin-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ticket-code-input {
  width: 100%;
  height: 38px;
  padding: 0 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--hairline-strong);
  color: var(--ink-primary);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-align: center;
}

.ticket-code-input::placeholder {
  color: var(--ink-muted);
  font-weight: 400;
  letter-spacing: 0;
}

.btn-ticket-accent {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  min-height: 38px;
  padding: 0 16px;
  background-color: var(--accent);
  color: var(--ink-on-brand);
  border: 1px solid var(--accent);
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap);
}

.btn-ticket-accent:hover:not(:disabled) {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
}

.btn-ticket-accent:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.btn-ticket-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  min-height: 35px;
  padding: 0 14px;
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
  border: 1px solid var(--hairline-strong);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap);
}

.btn-ticket-outline:hover:not(:disabled) {
  background-color: var(--bg-surface);
}

.btn-ticket-outline:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.ticket-verified-box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  padding: 8px 12px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  color: var(--jade);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.ticket-admin-box {
  padding: 11px 13px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
  display: flex;
  flex-direction: column;
  gap: 9px;
  min-width: 0;
}

.admin-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.admin-panel-title {
  min-width: 0;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}

.admin-panel-count {
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.admin-code-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
  padding: 7px 11px;
  background-color: var(--stage-dark);
  color: var(--stage-ink);
}

.admin-code-label {
  min-width: 0;
  font-size: 11.5px;
  color: var(--stage-muted);
  white-space: nowrap;
}

.admin-code-value {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--brass-bright);
  white-space: nowrap;
  flex-shrink: 0;
}

.admin-self-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ticket-supervisor-box {
  padding: 9px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ticket-supervisor-code {
  font-size: 12.5px;
  color: var(--ink-primary);
}

.ticket-supervisor-code strong {
  color: var(--accent);
  letter-spacing: 0.08em;
}

.ticket-supervisor-meta {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.ticket-committee-ops {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px solid var(--hairline);
}

.ops-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border: 1px solid var(--hairline);
  background-color: var(--bg-canvas);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.ops-chip-btn:hover {
  border-color: var(--hairline-strong);
  background-color: var(--bg-surface);
  color: var(--ink-primary);
}

.ops-chip-btn.is-warn:hover {
  border-color: var(--brass);
  background-color: var(--brass-soft);
  color: var(--brass);
}

.ops-chip-btn.is-danger:hover {
  border-color: var(--accent);
  background-color: var(--accent-soft);
  color: var(--accent);
}

.bento-poster-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  min-width: 0;
}

.ledger-frame {
  border: 1px solid var(--hairline-strong);
  background-color: var(--bg-elevated);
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
  background-color: var(--bg-surface);
  border: 1px solid var(--hairline);
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--accent);
}

@media (max-width: 960px) {
  .spotlight-hero-banner {
    grid-template-columns: minmax(0, 1fr);
  }

  .hero-ticket-stub {
    border-left: none;
  }
}

@media (max-width: 820px) {
  .bento-poster-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 768px) {
  .activities-page {
    gap: 16px;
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
    border-bottom: 1px solid var(--hairline);
  }

  .filter-controls {
    width: 100%;
    padding-bottom: 10px;
  }

  .search-wrap {
    flex: 1;
    min-width: 140px;
  }

  .act-search-input {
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
  .spotlight-hero-banner,
  .act-view-swap-enter-active,
  .act-view-swap-leave-active,
  .ops-chip-btn,
  .search-clear-btn,
  .hero-title-btn,
  .hero-util-btn,
  .ticket-progress-fill,
  .btn-ticket-accent,
  .btn-ticket-outline {
    transition: none;
  }

  .act-view-swap-enter-from,
  .act-view-swap-leave-to {
    transform: none;
  }

  .hero-drafting-spotlight {
    display: none;
    opacity: 0;
  }

  .head-live-dot::after,
  .hero-live-dot::after {
    animation: none;
    display: none;
  }
}
</style>
