<script setup>
import { ref, computed, watch, defineAsyncComponent, onMounted, onBeforeUnmount, h } from 'vue'
import { X, WifiOff, AlertTriangle, RotateCw } from 'lucide-vue-next'
import api, {
  authState,
  initAuthSession,
  getActivePersona,
  setAuthSession,
  setActiveClassContext,
  logoutSession,
  syncSandboxPersonas,
  getAuthInbox,
  closeDbInspector,
  clearTriggerIntercept,
  pushToast,
} from './api/client'
import { formatJointClassName } from './utils/brandMeta'
import { prefersReducedMotion } from './composables/useMotion'
import { useUrlState } from './composables/useUrlState'
import { useNetworkStatus } from './composables/useNetworkStatus'
import AppMasthead from './components/layout/AppMasthead.vue'
import AppErrorBoundary from './components/ui/AppErrorBoundary.vue'
import AppToastStack from './components/ui/AppToastStack.vue'
import SkeletonLoader from './components/ui/SkeletonLoader.vue'
import TriggerInterceptModal from './components/TriggerInterceptModal.vue'

const WelcomePortalView = defineAsyncComponent(() => import('./views/WelcomePortalView.vue'))
const CommandPalette = defineAsyncComponent(() => import('./components/CommandPalette.vue'))
const NotificationCenterDrawer = defineAsyncComponent(
  () => import('./components/NotificationCenterDrawer.vue'),
)
const ProfileAndPasswordModals = defineAsyncComponent(
  () => import('./components/ProfileAndPasswordModals.vue'),
)

const AsyncViewSkeleton = {
  render() {
    return h('div', { class: 'page-stack' }, [
      h(SkeletonLoader, { variant: 'kpi-row', count: 4, label: '正在加载模块概览' }),
      h(SkeletonLoader, { variant: 'card-grid', count: 3, label: '正在加载页面内容' }),
    ])
  },
}

const makeAsyncView = (loader) =>
  defineAsyncComponent({ loader, loadingComponent: AsyncViewSkeleton, delay: 90 })

const MODULE_SPECS = [
  { key: 'dashboard', component: makeAsyncView(() => import('./views/DashboardView.vue')) },
  { key: 'activities', component: makeAsyncView(() => import('./views/ActivitiesView.vue')) },
  { key: 'finance', component: makeAsyncView(() => import('./views/FinanceView.vue')) },
  { key: 'notices', component: makeAsyncView(() => import('./views/NoticesView.vue')) },
  { key: 'leaves', component: makeAsyncView(() => import('./views/LeaveView.vue')) },
  { key: 'voting', component: makeAsyncView(() => import('./views/VotingView.vue')) },
  { key: 'announcements', component: makeAsyncView(() => import('./views/AnnouncementsView.vue')) },
  { key: 'chronicle', component: makeAsyncView(() => import('./views/ClassChronicleView.vue')) },
]

const ROLE_NAV_TITLES = {
  TEACHER: {
    dashboard: '督导总览',
    activities: '活动考勤',
    finance: '经费审批',
    notices: '通知督导',
    leaves: '请假审批',
    voting: '评优审查',
    announcements: '公告与总结',
    chronicle: '班级档案',
  },
  COMMITTEE: {
    dashboard: '班委工作台',
    activities: '活动组织',
    finance: '班费管理',
    notices: '通知督办',
    leaves: '请假申请',
    voting: '评优投票',
    announcements: '公告与总结',
    chronicle: '班级年鉴',
  },
  STUDENT: {
    dashboard: '个人工作台',
    activities: '班级活动',
    finance: '班费申请',
    notices: '班级通知',
    leaves: '请假申请',
    voting: '评优投票',
    announcements: '公告与总结',
    chronicle: '个人档案',
  },
}

const DEFAULT_GRADE_CLASSES = [
  { class_id: 1, label: '2024级', fullLabel: '2024级人工智能（IEEE荣誉班）', student_count: 60 },
  { class_id: 2, label: '2025级', fullLabel: '2025级人工智能（IEEE荣誉班）', student_count: 62 },
  { class_id: 3, label: '2026级', fullLabel: '2026级人工智能（IEEE荣誉班）', student_count: 49 },
]

initAuthSession()

const isLoggedIn = computed(
  () =>
    authState.initialized &&
    !authState.loggedOut &&
    ((authState.mode === 'jwt' && Boolean(authState.token)) ||
      (authState.mode === 'sandbox' && Boolean(authState.sandboxActor))),
)

const activeModuleKey = ref('dashboard')
const activeModuleContext = ref(null)
const currentUser = ref(authState.user || null)
const workspaceContext = ref(null)
const showCommandPalette = ref(false)
const commandPaletteMounted = ref(false)
const showInboxDrawer = ref(false)
const inboxDrawerMounted = ref(false)
const inboxCount = ref(0)
const inboxUrgentCount = ref(0)
const mobileNavOpen = ref(false)
const userMenuOpen = ref(false)
const retryingNetwork = ref(false)

const {
  isOnline,
  hasServerIssue,
  lastRequestId,
  lastIssueMessage,
  dismissIssue,
} = useNetworkStatus()

const showNetworkBanner = computed(() => !isOnline.value || hasServerIssue.value)
const networkBannerMode = computed(() => (!isOnline.value ? 'offline' : 'server'))
const networkBannerText = computed(() => {
  if (!isOnline.value) {
    return '当前网络连接已断开，恢复联网后将自动同步'
  }
  return lastIssueMessage.value || '服务连接出现临时异常，请稍后重试'
})

const currentRoleUpper = computed(() => {
  const u = currentUser.value || workspaceContext.value?.user || getActivePersona() || {}
  const raw = String(u.role || workspaceContext.value?.role || '').trim().toUpperCase()
  if (raw === 'TEACHER' || u.is_teacher || Number(u.teacher_id) > 0) return 'TEACHER'
  if (raw === 'COMMITTEE' || u.is_committee || Number(u.committee_id) > 0) return 'COMMITTEE'
  return 'STUDENT'
})

const navModules = computed(() => {
  const titles = ROLE_NAV_TITLES[currentRoleUpper.value] || ROLE_NAV_TITLES.STUDENT
  return MODULE_SPECS.map((spec) => ({ ...spec, title: titles[spec.key] }))
})

const activeModule = computed(
  () => navModules.value.find((m) => m.key === activeModuleKey.value) || navModules.value[0],
)

const navBadges = computed(() => {
  const ws = workspaceContext.value
  if (!ws) return {}
  const role = currentRoleUpper.value
  const bd = ws.pending_breakdown || {}
  const map = {}
  const put = (key, count, tone) => {
    const n = Number(count || 0)
    if (n > 0) map[key] = { count: n, tone }
  }

  if (role === 'TEACHER') {
    put('finance', Number(bd.fund_budgets || 0) + Number(bd.expense_claims || 0), 'danger')
    put('leaves', bd.leave_requests, 'warn')
    put('voting', bd.award_candidates, 'neutral')
  } else if (role === 'STUDENT') {
    put('notices', ws.unread_mandatory_notice_count, 'danger')
    put('finance', ws.unpaid_fee_batch_count, 'warn')
    put(
      'leaves',
      Number(bd.my_pending_leaves || 0) + Number(bd.my_unreported_leaves || 0) ||
        ws.pending_approval_count,
      'neutral',
    )
  } else if (role === 'COMMITTEE') {
    put('activities', bd.active_checkin_sessions, 'accent')
    put('finance', bd.unconfirmed_fee_payments, 'warn')
    put('notices', ws.unread_mandatory_notice_count, 'warn')
    put('leaves', Number(bd.my_pending_leaves || 0) + Number(bd.my_unreported_leaves || 0), 'neutral')
  }

  return map
})

const switchingGrade = ref(false)
const gradeProgressVisible = ref(false)
const gradeProgressSeq = ref(0)
let gradeProgressTimer = null

const teacherGradeOptions = computed(() => {
  const raw = workspaceContext.value?.available_classes || currentUser.value?.available_classes
  if (!Array.isArray(raw) || raw.length === 0) return DEFAULT_GRADE_CLASSES
  return raw.map((item, idx) => {
    const cid = Number(item.class_id ?? item.id ?? idx + 1)
    const fullName = String(item.class_name || item.name || '').trim()
    const gradeMatch = fullName.match(/(20\d{2})\s*级/)
    const shortLabel =
      item.short_label ||
      item.grade_label ||
      (item.grade_year ? `${item.grade_year}级` : '') ||
      (item.entry_year ? `${item.entry_year}级` : '') ||
      (item.label && String(item.label).length <= 6 ? String(item.label) : '') ||
      (gradeMatch ? `${gradeMatch[1]}级` : `班级${cid}`)
    return {
      class_id: cid,
      label: shortLabel,
      fullLabel: fullName || `${shortLabel}人工智能（IEEE荣誉班）`,
      student_count: Number(item.student_count ?? item.headcount ?? 0) || null,
    }
  })
})

const activeGradeClassId = computed(() =>
  Number(
    authState.activeClassId ||
      workspaceContext.value?.class_info?.class_id ||
      currentUser.value?.active_class_id ||
      currentUser.value?.class_id ||
      1,
  ),
)

const activeClassDisplayName = computed(() => {
  if (currentRoleUpper.value === 'TEACHER') {
    const matched = teacherGradeOptions.value.find(
      (c) => Number(c.class_id) === activeGradeClassId.value,
    )
    const wsClass = workspaceContext.value?.class_info
    if (
      wsClass?.class_name &&
      (!wsClass.class_id || Number(wsClass.class_id) === activeGradeClassId.value)
    ) {
      return formatJointClassName(wsClass.class_name)
    }
    if (matched?.fullLabel) return formatJointClassName(matched.fullLabel)
  }
  return formatJointClassName(
    workspaceContext.value?.class_info?.class_name || currentUser.value?.class_name || '',
  )
})

const userSummary = computed(() => {
  const u = currentUser.value || getActivePersona() || {}
  const role = currentRoleUpper.value
  const accountNo =
    String(u.account || u.account_no || u.student_no || u.teacher_no || u.accountNo || '').trim() ||
    '—'

  if (role === 'TEACHER') {
    const rawName = String(u.name || u.real_name || '陆承安').trim()
    return {
      name: rawName.replace(/教授$/, '') || rawName,
      identity: u.position_name || u.duty || u.title || '辅导员',
      accountLabel: '教工号',
      accountNo,
      classLabel: activeClassDisplayName.value,
    }
  }

  if (role === 'STUDENT') {
    const rawPos = String(u.position_name || u.duty || '').trim()
    const identity =
      rawPos && !['班级成员', '普通学生', '荣誉班学生', '学生'].includes(rawPos) ? rawPos : '学生'
    return {
      name: String(u.name || u.real_name || '荣誉班同学').trim(),
      identity,
      accountLabel: '学号',
      accountNo,
      classLabel: activeClassDisplayName.value,
    }
  }

  return {
    name: String(u.name || u.real_name || '班委成员').trim(),
    identity: u.position_name || u.duty || u.title || '班委',
    accountLabel: '学号',
    accountNo,
    classLabel: activeClassDisplayName.value,
  }
})

const PROFILE_HEX_RE = /^#[0-9A-Fa-f]{6}$/

const showProfileModal = ref(false)
const showPasswordModal = ref(false)
const profileModalMounted = ref(false)

const activeAvatarColor = computed(() => {
  if (currentRoleUpper.value === 'TEACHER') return '#7A0C35'
  const u = currentUser.value || workspaceContext.value?.user || authState.user || {}
  const raw = String(u.avatar_color || '').trim().toUpperCase()
  return PROFILE_HEX_RE.test(raw) ? raw : '#182F53'
})

const profileAvatarInitial = computed(() => {
  const name = String(userSummary.value.name || '').trim()
  return name ? name.slice(0, 1) : '用'
})

function openProfileModal() {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  profileModalMounted.value = true
  showProfileModal.value = true
}

function openPasswordModal() {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  profileModalMounted.value = true
  showPasswordModal.value = true
}

function handleProfileUpdated(mergedUser) {
  if (!mergedUser || typeof mergedUser !== 'object') return
  const nextUser = {
    ...(currentUser.value || {}),
    ...mergedUser,
    active_class_id: activeGradeClassId.value,
  }
  currentUser.value = nextUser
  if (workspaceContext.value && typeof workspaceContext.value === 'object') {
    workspaceContext.value = {
      ...workspaceContext.value,
      user: nextUser,
    }
  }
}

function handlePasswordUpdated(payload) {
  if (payload?.user && typeof payload.user === 'object') {
    currentUser.value = {
      ...(currentUser.value || {}),
      ...payload.user,
      active_class_id: activeGradeClassId.value,
    }
  }
}

let meReqSeq = 0
let inboxReqSeq = 0

const allowedModuleKeys = computed(() => navModules.value.map((m) => m.key))
const allowedTeacherClassIds = computed(() =>
  teacherGradeOptions.value.map((c) => Number(c.class_id)).filter((n) => Number.isInteger(n) && n > 0),
)
const isTeacherRole = computed(() => currentRoleUpper.value === 'TEACHER')

function normalizeNavContext(rawCtx) {
  if (!rawCtx || typeof rawCtx !== 'object') return null
  const next = {}
  for (const [k, v] of Object.entries(rawCtx)) {
    if (v !== undefined && v !== null && v !== '') {
      next[k] = v
    }
  }
  if ('overdue_only' in next && next.overdueOnly === undefined) {
    next.overdueOnly = Boolean(next.overdue_only)
  }
  if ('overdue' in next && next.overdueOnly === undefined) {
    next.overdueOnly = Boolean(next.overdue)
  }
  if ('overdueOnly' in next && next.overdue_only === undefined) {
    next.overdue_only = Boolean(next.overdueOnly)
  }
  if (typeof next.q === 'string' && next.search === undefined) {
    next.search = next.q
  }
  if (typeof next.search === 'string' && next.q === undefined) {
    next.q = next.search
  }
  if (Object.keys(next).length === 0) return null
  return { ...next, _navTs: Date.now() }
}

function extractUrlFilterPatch(ctx) {
  if (!ctx || typeof ctx !== 'object') {
    return { status: null, q: null, overdue: null, tab: null }
  }
  const hasOverdue = Boolean(ctx.overdue ?? ctx.overdueOnly ?? ctx.overdue_only)
  const rawStatus = typeof ctx.status === 'string' ? ctx.status.trim().toUpperCase() : ''
  const rawQuery =
    typeof ctx.q === 'string'
      ? ctx.q.trim()
      : typeof ctx.search === 'string'
        ? ctx.search.trim()
        : typeof ctx.keyword === 'string'
          ? ctx.keyword.trim()
          : ''
  const rawTab = typeof ctx.tab === 'string' ? ctx.tab.trim() : ''
  return {
    status: rawStatus && rawStatus !== 'ALL' ? rawStatus : null,
    q: rawQuery || null,
    overdue: hasOverdue ? true : null,
    tab: rawTab || null,
  }
}

function applyUrlStateSnapshot(snapshot, { syncBack = false } = {}) {
  if (!snapshot || !isLoggedIn.value) return
  const safeModule = allowedModuleKeys.value.includes(snapshot.module) ? snapshot.module : 'dashboard'
  activeModuleKey.value = safeModule
  activeModuleContext.value = normalizeNavContext(snapshot.filters)

  if (syncBack) {
    const patch = {
      module: safeModule,
      ...extractUrlFilterPatch(snapshot.filters),
    }
    if (isTeacherRole.value) {
      patch.class_id = activeGradeClassId.value
    }
    syncUrlParams(patch)
  }
}

const { readUrlParams, syncUrlParams, clearModuleUrlParams } = useUrlState({
  isTeacher: isTeacherRole,
  allowedModules: allowedModuleKeys,
  allowedClassIds: allowedTeacherClassIds,
  onPopState: async (snapshot) => {
    if (!isLoggedIn.value) return
    if (
      isTeacherRole.value &&
      snapshot.class_id &&
      Number(snapshot.class_id) !== activeGradeClassId.value
    ) {
      setActiveClassContext(Number(snapshot.class_id))
      await fetchCurrentUser()
      fetchInboxCountSilently()
    }
    applyUrlStateSnapshot(snapshot)
  },
})

async function fetchInboxCountSilently() {
  if (!isLoggedIn.value) {
    inboxCount.value = 0
    inboxUrgentCount.value = 0
    return
  }
  const seq = ++inboxReqSeq
  try {
    const res = await getAuthInbox()
    if (seq !== inboxReqSeq) return
    const items = Array.isArray(res?.items) ? res.items : []
    inboxCount.value = Number(res?.total_count ?? items.length) || 0
    inboxUrgentCount.value =
      Number(
        res?.urgent_count ??
          items.filter((it) => String(it?.urgency || '').toUpperCase() === 'HIGH').length,
      ) || 0
  } catch {
    // 静默拉取失败不打扰用户主流程
  }
}

function handleInboxLoaded(meta) {
  if (!meta || typeof meta !== 'object') return
  if (Number.isFinite(Number(meta.totalCount))) {
    inboxCount.value = Math.max(0, Number(meta.totalCount))
  }
  if (Number.isFinite(Number(meta.urgentCount))) {
    inboxUrgentCount.value = Math.max(0, Number(meta.urgentCount))
  }
}

function openInboxDrawer() {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showCommandPalette.value = false
  inboxDrawerMounted.value = true
  showInboxDrawer.value = true
}

function handleLogout({ silent = false } = {}) {
  meReqSeq += 1
  inboxReqSeq += 1
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showCommandPalette.value = false
  showInboxDrawer.value = false
  inboxCount.value = 0
  inboxUrgentCount.value = 0
  showProfileModal.value = false
  showPasswordModal.value = false
  closeDbInspector()
  clearTriggerIntercept()
  dismissIssue()

  logoutSession()
  currentUser.value = null
  workspaceContext.value = null
  activeModuleKey.value = 'dashboard'
  activeModuleContext.value = null
  clearModuleUrlParams({ includeModule: true, includeClassId: true })
  scrollPageToTop({ instant: true })

  if (!silent) {
    pushToast({
      type: 'info',
      title: '已退出登录',
      message: '已安全退出并返回系统登录门户',
    })
  }
}

async function fetchCurrentUser() {
  if (!isLoggedIn.value) return
  const seq = ++meReqSeq
  try {
    const ws = await api.get('/auth/me')
    if (seq !== meReqSeq) return
    workspaceContext.value = ws
    if (ws?.user) {
      const roleRaw = String(ws.user.role || ws.role || '').trim().toUpperCase()
      const isTeacherUser =
        roleRaw === 'TEACHER' || ws.user.is_teacher || Number(ws.user.teacher_id) > 0
      const resolvedCid = isTeacherUser
        ? Number(authState.activeClassId || ws.class_info?.class_id || ws.user.class_id || 1)
        : Number(ws.user.class_id || ws.class_info?.class_id || authState.activeClassId || 1)
      if (!isTeacherUser && resolvedCid > 0 && resolvedCid !== Number(authState.activeClassId)) {
        authState.activeClassId = resolvedCid
      }
      const nextUser = { ...ws.user, active_class_id: resolvedCid }
      currentUser.value = nextUser
      if (authState.mode === 'jwt') authState.user = nextUser
    }
  } catch (err) {
    if (seq !== meReqSeq) return
    if (Number(err?.status) === 401) handleLogout({ silent: true })
  }
}

async function handleRefreshWorkspace() {
  await fetchCurrentUser()
  fetchInboxCountSilently()
}

async function handleRetryNetwork() {
  if (retryingNetwork.value) return
  retryingNetwork.value = true
  try {
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      pushToast({
        type: 'warning',
        title: '网络尚未恢复',
        message: '请检查本地网络连接后再重试刷新',
      })
      return
    }
    await handleRefreshWorkspace()
  } finally {
    retryingNetwork.value = false
  }
}

watch(isOnline, (online, prev) => {
  if (online && prev === false && isLoggedIn.value) {
    handleRefreshWorkspace()
  }
})

async function handleSwitchTeacherGrade(cls) {
  if (!cls || currentRoleUpper.value !== 'TEACHER') return
  const targetId = Number(cls.class_id)
  if (!Number.isFinite(targetId) || targetId <= 0) return
  if (targetId === activeGradeClassId.value && !switchingGrade.value) return
  switchingGrade.value = true
  userMenuOpen.value = false

  const progressSeq = (gradeProgressSeq.value += 1)
  if (gradeProgressTimer) {
    clearTimeout(gradeProgressTimer)
    gradeProgressTimer = null
  }
  gradeProgressVisible.value = true
  const minDurationMs = prefersReducedMotion() ? 180 : 420
  let minElapsed = false
  let fetchDone = false
  const tryHideProgress = () => {
    if (progressSeq === gradeProgressSeq.value && minElapsed && fetchDone) {
      gradeProgressVisible.value = false
    }
  }
  if (typeof window !== 'undefined') {
    gradeProgressTimer = window.setTimeout(() => {
      gradeProgressTimer = null
      minElapsed = true
      tryHideProgress()
    }, minDurationMs)
  } else {
    minElapsed = true
  }

  try {
    setActiveClassContext(targetId)
    syncUrlParams({ class_id: targetId })
    if (currentUser.value && typeof currentUser.value === 'object') {
      currentUser.value = { ...currentUser.value, active_class_id: targetId, class_id: targetId }
    }
    await fetchCurrentUser()
    fetchInboxCountSilently()
    const countText = cls.student_count ? `（${cls.student_count}人）` : ''
    pushToast({
      type: 'info',
      title: `已切换至 ${cls.label} IEEE荣誉班`,
      message: `当前工作台已同步至 ${cls.fullLabel}${countText}`,
    })
  } finally {
    switchingGrade.value = false
    fetchDone = true
    tryHideProgress()
  }
}

function scrollPageToTop({ instant = false } = {}) {
  if (typeof window === 'undefined') return
  window.scrollTo({
    top: 0,
    behavior: instant || prefersReducedMotion() ? 'instant' : 'smooth',
  })
}

watch(activeModuleKey, () => {
  if (isLoggedIn.value) scrollPageToTop()
})

async function handleWelcomeLoginSuccess(payload) {
  meReqSeq += 1
  if (payload && typeof payload === 'object' && (payload.token || payload.access_token) && payload.user) {
    setAuthSession({ token: payload.token || payload.access_token, user: payload.user })
  }
  const resolvedUser =
    payload && typeof payload === 'object' && payload.user && typeof payload.user === 'object'
      ? payload.user
      : payload
  if (resolvedUser && typeof resolvedUser === 'object') {
    currentUser.value = resolvedUser
  }
  activeModuleKey.value = 'dashboard'
  activeModuleContext.value = null
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showInboxDrawer.value = false
  await fetchCurrentUser()
  syncUrlParams({
    module: 'dashboard',
    ...(isTeacherRole.value ? { class_id: activeGradeClassId.value } : {}),
    status: null,
    q: null,
    overdue: null,
    tab: null,
  })
  fetchInboxCountSilently()
  scrollPageToTop({ instant: true })
}

function handleNavigate(targetKey, ctx = null) {
  let resolvedKey = targetKey
  let resolvedCtx = ctx

  if (targetKey && typeof targetKey === 'object') {
    resolvedKey = targetKey.module || targetKey.targetModule || targetKey.targetView || targetKey.key
    resolvedCtx = targetKey.context || targetKey.query || targetKey.targetQuery || ctx
  }

  const keyStr = String(resolvedKey || '').trim().toLowerCase()
  if (!navModules.value.some((m) => m.key === keyStr)) return

  const isSame = activeModuleKey.value === keyStr
  const normalizedCtx = normalizeNavContext(resolvedCtx)

  if (normalizedCtx) {
    activeModuleContext.value = normalizedCtx
  } else if (!isSame || resolvedCtx === null) {
    activeModuleContext.value = null
  }

  activeModuleKey.value = keyStr
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showInboxDrawer.value = false

  syncUrlParams({
    module: keyStr,
    ...(isTeacherRole.value ? { class_id: activeGradeClassId.value } : {}),
    ...extractUrlFilterPatch(normalizedCtx),
  })

  if (isSame && typeof window !== 'undefined' && window.scrollY > 0) {
    scrollPageToTop()
  }
}

function handleQuickNavigate(payload) {
  const targetView = typeof payload === 'string' ? payload : payload?.targetView || payload?.module
  const targetCtx = payload && typeof payload === 'object' ? payload.context || payload.query || null : null
  userMenuOpen.value = false
  if (targetView) handleNavigate(targetView, targetCtx)
}

function openCommandPalette(forceOpen) {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showInboxDrawer.value = false
  const nextOpen = typeof forceOpen === 'boolean' ? forceOpen : !showCommandPalette.value
  if (nextOpen) commandPaletteMounted.value = true
  showCommandPalette.value = nextOpen
}

function handleSelectSearchRecord(record) {
  if (!record?.targetView) return
  const ctx = record.targetQuery || record.context || (record.keyword ? { q: record.keyword } : null)
  handleNavigate(record.targetView, ctx)
  pushToast({
    type: 'info',
    title: `已找到${record.groupLabel || '相关'}记录`,
    message: record.title || '已跳转至对应页面',
  })
}

function isEditableTarget(target) {
  if (!(target instanceof Element)) return false
  if (target instanceof HTMLElement && target.isContentEditable) return true
  return Boolean(
    target.closest(
      'input, textarea, select, [contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]',
    ),
  )
}

function hasOtherModalOpen() {
  if (showProfileModal.value || showPasswordModal.value || showInboxDrawer.value) return true
  if (typeof document === 'undefined') return false
  const modals = document.querySelectorAll('[aria-modal="true"]')
  for (const modal of modals) {
    if (!modal.classList.contains('cmd-dialog')) return true
  }
  return false
}

function handleGlobalKeydown(e) {
  if (!isLoggedIn.value || e.defaultPrevented || e.isComposing) return
  const activeEl = typeof document !== 'undefined' ? document.activeElement : null
  const inEditable = isEditableTarget(e.target) || isEditableTarget(activeEl)

  if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && String(e.key || '').toLowerCase() === 'k') {
    if (hasOtherModalOpen()) return
    e.preventDefault()
    openCommandPalette()
    return
  }

  if (e.key === '/' && !e.metaKey && !e.ctrlKey && !e.altKey) {
    if (inEditable || showCommandPalette.value || hasOtherModalOpen()) return
    e.preventDefault()
    openCommandPalette(true)
  }
}

onMounted(async () => {
  window.addEventListener('keydown', handleGlobalKeydown)

  if (!isLoggedIn.value) return

  // 刷新首帧前预恢复 URL 中的模块与（仅限教师的）年级上下文
  const initialUrlState = readUrlParams()
  if (initialUrlState.module && allowedModuleKeys.value.includes(initialUrlState.module)) {
    activeModuleKey.value = initialUrlState.module
  }
  if (initialUrlState.filters && Object.keys(initialUrlState.filters).length > 0) {
    activeModuleContext.value = normalizeNavContext(initialUrlState.filters)
  }
  if (
    isTeacherRole.value &&
    initialUrlState.class_id &&
    Number(initialUrlState.class_id) !== Number(authState.activeClassId)
  ) {
    setActiveClassContext(Number(initialUrlState.class_id))
  }

  try {
    const demoRes = await api.get('/auth/demo-accounts')
    const list = demoRes?.accounts || demoRes?.items || []
    if (Array.isArray(list) && list.length > 0) {
      syncSandboxPersonas(list)
    }
  } catch {}

  await fetchCurrentUser()
  if (!isLoggedIn.value) return

  // 权威身份加载后再按角色白名单核验一次 URL 状态（教师同步年级、非教师自动剥离 class_id）
  const verifiedUrlState = readUrlParams()
  if (
    isTeacherRole.value &&
    verifiedUrlState.class_id &&
    Number(verifiedUrlState.class_id) !== activeGradeClassId.value
  ) {
    setActiveClassContext(Number(verifiedUrlState.class_id))
    await fetchCurrentUser()
  }
  applyUrlStateSnapshot(verifiedUrlState, { syncBack: true })
  fetchInboxCountSilently()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
  if (gradeProgressTimer) {
    clearTimeout(gradeProgressTimer)
    gradeProgressTimer = null
  }
})
</script>

<template>
  <WelcomePortalView v-if="!isLoggedIn" @login-success="handleWelcomeLoginSuccess" />

  <div v-else class="editorial-shell">
    <a href="#main-content" class="skip-link">跳至正文内容</a>

    <AppMasthead
      v-model:user-menu-open="userMenuOpen"
      v-model:mobile-nav-open="mobileNavOpen"
      :current-role-upper="currentRoleUpper"
      :nav-modules="navModules"
      :active-module-key="activeModuleKey"
      :nav-badges="navBadges"
      :teacher-grade-options="teacherGradeOptions"
      :active-grade-class-id="activeGradeClassId"
      :switching-grade="switchingGrade"
      :grade-progress-visible="gradeProgressVisible"
      :grade-progress-seq="gradeProgressSeq"
      :inbox-count="inboxCount"
      :inbox-urgent-count="inboxUrgentCount"
      :show-inbox-drawer="showInboxDrawer"
      :show-command-palette="showCommandPalette"
      :current-user="currentUser"
      :user-summary="userSummary"
      :active-avatar-color="activeAvatarColor"
      :profile-avatar-initial="profileAvatarInitial"
      @navigate="handleNavigate"
      @switch-grade="handleSwitchTeacherGrade"
      @open-inbox="openInboxDrawer"
      @open-command-palette="openCommandPalette()"
      @open-profile="openProfileModal"
      @open-password="openPasswordModal"
      @logout="handleLogout()"
    />

    <main id="main-content" class="editorial-main" tabindex="-1">
      <Transition name="net-banner">
        <div
          v-if="showNetworkBanner"
          class="network-status-banner"
          :class="`is-${networkBannerMode}`"
          role="alert"
          aria-live="polite"
        >
          <div class="network-status-lead">
            <span class="network-status-icon" aria-hidden="true">
              <WifiOff v-if="networkBannerMode === 'offline'" :size="15" :stroke-width="2" />
              <AlertTriangle v-else :size="15" :stroke-width="2" />
            </span>
            <p class="network-status-text">{{ networkBannerText }}</p>
            <code
              v-if="networkBannerMode === 'server' && lastRequestId"
              class="network-status-trace tabular-nums"
            >
              请求追踪码: {{ lastRequestId }}
            </code>
          </div>

          <div v-if="networkBannerMode === 'server'" class="network-status-actions">
            <button
              type="button"
              class="network-status-btn is-primary"
              :disabled="retryingNetwork"
              @click="handleRetryNetwork"
            >
              <RotateCw
                :size="13"
                :stroke-width="2.1"
                class="network-status-btn-icon"
                :class="{ 'is-spinning': retryingNetwork }"
                aria-hidden="true"
              />
              <span>{{ retryingNetwork ? '重试中…' : '重试刷新' }}</span>
            </button>
            <button
              type="button"
              class="network-status-btn is-dismiss"
              aria-label="收起服务异常提示"
              @click="dismissIssue"
            >
              <X :size="13" :stroke-width="2.1" aria-hidden="true" />
              <span>收起</span>
            </button>
          </div>
        </div>
      </Transition>

      <AppErrorBoundary
        :reset-key="`${activeModuleKey}:${activeGradeClassId}`"
        @recover-home="handleNavigate('dashboard')"
      >
        <Transition name="page-morph" mode="out-in">
          <component
            :is="activeModule.component"
            :key="activeModuleKey"
            :current-user="currentUser"
            :workspace="workspaceContext"
            :initial-context="activeModuleContext"
            @refresh-user="handleRefreshWorkspace"
            @navigate="handleNavigate"
            @quick-lab="handleQuickNavigate"
          />
        </Transition>
      </AppErrorBoundary>
    </main>

    <footer class="editorial-footer">
      <div class="editorial-footer-inner">
        <span class="footer-org-copy">
          深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室 · {{ activeClassDisplayName }}
        </span>
        <span class="footer-tech">班级事务与活动管理平台</span>
      </div>
    </footer>

    <TriggerInterceptModal />
    <CommandPalette
      v-if="commandPaletteMounted || showCommandPalette"
      :open="showCommandPalette"
      :active-module-key="activeModuleKey"
      :current-user="currentUser"
      @close="showCommandPalette = false"
      @navigate="handleNavigate"
      @select-record="handleSelectSearchRecord"
    />

    <NotificationCenterDrawer
      v-if="inboxDrawerMounted || showInboxDrawer"
      v-model="showInboxDrawer"
      :current-user="currentUser"
      :active-class-label="activeClassDisplayName"
      @navigate="handleNavigate"
      @loaded="handleInboxLoaded"
    />

    <ProfileAndPasswordModals
      v-if="profileModalMounted || showProfileModal || showPasswordModal"
      v-model:profile-open="showProfileModal"
      v-model:password-open="showPasswordModal"
      :current-user="currentUser || workspaceContext?.user || authState.user || null"
      :auth-mode="authState.mode"
      @profile-updated="handleProfileUpdated"
      @password-updated="handlePasswordUpdated"
    />
  </div>

  <AppToastStack />
</template>

<style scoped>
.editorial-shell {
  --masthead-h: 84px;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
}

.skip-link {
  position: fixed;
  top: 8px;
  left: 16px;
  z-index: 200;
  padding: 8px 14px;
  background-color: var(--stage-dark);
  color: #FFFFFF;
  border: 1px solid var(--brass-bright);
  font-size: 13.5px;
  font-weight: 600;
  opacity: 0;
  pointer-events: none;
  transform: translateY(-160%);
  transition:
    transform 140ms var(--ease-out-expo),
    opacity 140ms var(--ease-out-expo);
}

.skip-link:focus,
.skip-link:focus-visible {
  opacity: 1;
  pointer-events: auto;
  transform: translateY(0);
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.editorial-main {
  width: 100%;
  max-width: 1380px;
  margin: 0 auto;
  padding: 30px 32px 64px;
  flex: 1;
  min-width: 0;
  scroll-margin-top: calc(var(--masthead-h) + 14px);
}

.network-status-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  margin-bottom: 18px;
  padding: 10px 14px;
  border-radius: var(--radius-none, 0px);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  background-color: var(--brass-soft);
  color: var(--ink-primary);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.network-status-banner.is-server {
  border-color: var(--danger-border);
  border-top-color: var(--accent);
  background-color: var(--danger-soft);
}

.network-status-lead {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 10px;
  min-width: 0;
  flex: 1 1 280px;
}

.network-status-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  border: 1px solid var(--brass-border);
  background-color: var(--surface-card);
  color: var(--brass);
}

.network-status-banner.is-server .network-status-icon {
  border-color: var(--danger-border);
  color: var(--accent);
}

.network-status-text {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
  color: var(--ink-primary);
}

.network-status-trace {
  padding: 2px 8px;
  border: 1px solid var(--danger-border);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}

.network-status-actions {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex-shrink: 0;
}

.network-status-btn {
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-primary);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 150ms var(--ease-editorial),
    border-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial);
}

.network-status-btn.is-primary {
  border-color: var(--accent-border);
  color: var(--accent);
}

.network-status-btn.is-primary:hover:not(:disabled) {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}

.network-status-btn.is-dismiss:hover {
  background-color: var(--bg-subtle);
  border-color: var(--ink-secondary);
  color: var(--ink-primary);
}

.network-status-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.network-status-btn:disabled {
  opacity: 0.65;
  cursor: wait;
}

.network-status-btn-icon {
  flex-shrink: 0;
}

.network-status-btn-icon.is-spinning {
  animation: network-spin 900ms linear infinite;
}

@keyframes network-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.net-banner-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
}

.net-banner-leave-active {
  transition:
    opacity 140ms var(--ease-in-fast),
    transform 140ms var(--ease-in-fast);
}

.net-banner-enter-from,
.net-banner-leave-to {
  opacity: 0;
  transform: translate3d(0, -6px, 0);
}

.editorial-main :deep(.page-morph-enter-active) {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 210ms var(--ease-out-expo);
}

.editorial-main :deep(.page-morph-leave-active) {
  transition:
    opacity 110ms var(--ease-in-fast),
    transform 110ms var(--ease-in-fast);
}

.editorial-main :deep(.page-morph-enter-from) {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.editorial-main :deep(.page-morph-leave-to) {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.editorial-main:focus {
  outline: none;
}

.editorial-main:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.editorial-footer {
  width: 100%;
  padding: 0 32px 26px;
}

.editorial-footer-inner {
  width: 100%;
  max-width: 1316px;
  margin: 0 auto;
  padding-top: 14px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.footer-org-copy {
  color: var(--ink-secondary);
  font-weight: 600;
  line-height: 1.45;
}

.footer-tech {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  letter-spacing: 0.02em;
}

@media (max-width: 1023px) {
  .editorial-shell {
    --masthead-h: 78px;
  }

  .editorial-main {
    padding: 24px 18px 48px;
  }

  .editorial-footer {
    padding: 0 18px 24px;
  }
}

@media (max-width: 640px) {
  .editorial-shell {
    --masthead-h: 74px;
  }

  .editorial-main {
    padding: 20px 14px 40px;
  }

  .network-status-banner {
    padding: 10px 12px;
    margin-bottom: 14px;
  }

  .network-status-actions {
    width: 100%;
    justify-content: flex-end;
  }

  .editorial-footer {
    padding: 0 14px 20px;
  }
}

@media (max-width: 520px) {
  .editorial-shell {
    --masthead-h: 66px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skip-link,
  .network-status-btn,
  .net-banner-enter-active,
  .net-banner-leave-active,
  .editorial-main :deep(.page-morph-enter-active),
  .editorial-main :deep(.page-morph-leave-active) {
    transition-duration: 0.01ms !important;
  }

  .net-banner-enter-from,
  .net-banner-leave-to,
  .editorial-main :deep(.page-morph-enter-from),
  .editorial-main :deep(.page-morph-leave-to) {
    transform: none;
  }

  .network-status-btn-icon.is-spinning {
    animation: none;
  }
}
</style>
