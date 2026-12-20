<script setup>
import { ref, computed, watch, nextTick, defineAsyncComponent, onMounted, onBeforeUnmount, h } from 'vue'
import {
  Menu,
  X,
  UserCog,
  Search,
  ChevronDown,
  LayoutDashboard,
  FileText,
  BookOpen,
  KeyRound,
  LogOut,
} from 'lucide-vue-next'
import api, {
  authState,
  initAuthSession,
  getActivePersona,
  setAuthSession,
  setActiveClassContext,
  logoutSession,
  syncSandboxPersonas,
  closeDbInspector,
  clearTriggerIntercept,
  pushToast,
} from './api/client'
import { extractErrorMessage } from './utils/format'
import { formatJointClassName } from './utils/brandMeta'
import { useSlidingThumb, prefersReducedMotion } from './composables/useMotion'
import WelcomePortalView from './views/WelcomePortalView.vue'
import AppToastStack from './components/ui/AppToastStack.vue'
import BaseModal from './components/ui/BaseModal.vue'
import SzuJointBrand from './components/ui/SzuJointBrand.vue'
import TriggerInterceptModal from './components/TriggerInterceptModal.vue'
import CommandPalette from './components/CommandPalette.vue'

const AsyncViewSkeleton = {
  render() {
    return h('div', { class: 'page-stack' }, [
      h('div', { class: 'skeleton', style: 'height: 112px;' }),
      h('div', { class: 'skeleton', style: 'height: 340px;' }),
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
const currentUser = ref(authState.user || null)
const workspaceContext = ref(null)
const showCommandPalette = ref(false)
const mobileNavOpen = ref(false)
const userMenuOpen = ref(false)
const isScrolled = ref(false)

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

const navTrackRef = ref(null)
const gradeSwitcherRef = ref(null)
const userMenuWrapRef = ref(null)
const userMenuBtnRef = ref(null)
const { thumbStyle: navThumbStyle, remeasure: remeasureNav } = useSlidingThumb(
  navTrackRef,
  activeModuleKey,
)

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

watch(navBadges, remeasureNav, { deep: true })
watch(currentRoleUpper, () => nextTick(remeasureNav))
watch(isLoggedIn, (logged) => {
  if (logged) remeasureNav()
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

const { thumbStyle: gradeThumbStyle, remeasure: remeasureGrade } = useSlidingThumb(
  gradeSwitcherRef,
  activeGradeClassId,
)

const hasGradeThumb = computed(() => Number(gradeThumbStyle.value?.opacity) > 0)

watch(teacherGradeOptions, () => nextTick(remeasureGrade), { deep: true })
watch(currentRoleUpper, (role) => {
  if (role === 'TEACHER') nextTick(remeasureGrade)
})
watch(isLoggedIn, (logged) => {
  if (logged && currentRoleUpper.value === 'TEACHER') nextTick(remeasureGrade)
})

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

const userQuickLinks = computed(() => {
  const role = currentRoleUpper.value
  return [
    {
      key: 'dashboard',
      label:
        role === 'TEACHER'
          ? '前往督导总览'
          : role === 'COMMITTEE'
            ? '前往班委工作台'
            : '前往个人工作台',
      icon: LayoutDashboard,
    },
    {
      key: 'leaves',
      label: role === 'TEACHER' ? '待批请假审批' : '我的请假申请',
      icon: FileText,
      badge: navBadges.value.leaves?.count || 0,
    },
    {
      key: 'chronicle',
      label: role === 'STUDENT' ? '我的个人档案' : role === 'TEACHER' ? '班级档案总览' : '班级年鉴',
      icon: BookOpen,
    },
  ]
})

const PROFILE_AVATAR_PRESETS = Object.freeze([
  { hex: '#7A0C35', label: '荔园绛红' },
  { hex: '#182F53', label: '深大智算蓝' },
  { hex: '#1F6A58', label: '文山青玉' },
  { hex: '#8A6A2F', label: '荔枝古铜' },
  { hex: '#4A3B69', label: '南山黛紫' },
  { hex: '#36536E', label: '沧海石青' },
])

const PROFILE_PHONE_RE = /^1[3-9]\d{9}$/
const PROFILE_LANDLINE_RE = /^0\d{2,3}-\d{7,8}$/
const PROFILE_EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/
const PROFILE_HEX_RE = /^#[0-9A-Fa-f]{6}$/

const showProfileModal = ref(false)
const profileSubmitting = ref(false)
const profileError = ref('')
const profileForm = ref({
  phone: '',
  email: '',
  avatarColor: '#182F53',
  officeLocation: '',
})

const isTeacherProfile = computed(() => currentRoleUpper.value === 'TEACHER')

const activeAvatarColor = computed(() => {
  if (isTeacherProfile.value) return '#7A0C35'
  const u = currentUser.value || workspaceContext.value?.user || authState.user || {}
  const raw = String(u.avatar_color || '').trim().toUpperCase()
  return PROFILE_HEX_RE.test(raw) ? raw : '#182F53'
})

const normalizedProfileColor = computed(() => {
  const raw = String(profileForm.value.avatarColor || '').trim()
  return PROFILE_HEX_RE.test(raw) ? raw.toUpperCase() : '#182F53'
})

const profileAvatarPreview = computed(() => {
  if (isTeacherProfile.value) return '#7A0C35'
  return normalizedProfileColor.value
})

const profileAvatarInitial = computed(() => {
  const name = String(userSummary.value.name || '').trim()
  return name ? name.slice(0, 1) : '用'
})

function openProfileModal() {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  profileError.value = ''
  const u = currentUser.value || workspaceContext.value?.user || {}
  const rawColor = String(u.avatar_color || '#182F53').trim().toUpperCase()
  profileForm.value = {
    phone: String(u.phone || '').trim(),
    email: String(u.email || '').trim(),
    avatarColor: PROFILE_HEX_RE.test(rawColor) ? rawColor : '#182F53',
    officeLocation: String(u.office_location || u.office_room || '').trim(),
  }
  showProfileModal.value = true
}

function closeProfileModal() {
  if (profileSubmitting.value) return
  showProfileModal.value = false
  profileError.value = ''
}

watch(showProfileModal, (open) => {
  if (!open) profileError.value = ''
})

watch(
  profileForm,
  () => {
    if (profileError.value) profileError.value = ''
  },
  { deep: true },
)

function selectProfileColor(hex) {
  profileForm.value.avatarColor = String(hex || '#182F53').toUpperCase()
}

function handleProfileColorPicker(event) {
  const val = String(event?.target?.value || '').trim().toUpperCase()
  if (PROFILE_HEX_RE.test(val)) {
    profileForm.value.avatarColor = val
  }
}

async function submitProfileUpdate() {
  if (profileSubmitting.value) return
  profileError.value = ''
  const phone = String(profileForm.value.phone || '').trim()
  const email = String(profileForm.value.email || '').trim()

  if (isTeacherProfile.value) {
    if (phone !== '' && !PROFILE_PHONE_RE.test(phone) && !PROFILE_LANDLINE_RE.test(phone)) {
      profileError.value = '联系电话格式不合法，请输入 11 位手机号、区号座机（如 0755-26946801）或留空'
      return
    }
  } else if (phone !== '' && !PROFILE_PHONE_RE.test(phone)) {
    profileError.value = '手机号格式不合法，请输入 11 位中国大陆手机号或留空'
    return
  }

  if (!email || email.length > 100 || !PROFILE_EMAIL_RE.test(email)) {
    profileError.value = '请输入有效的电子邮箱地址（不超过 100 个字符）'
    return
  }

  const payload = { phone, email }
  if (isTeacherProfile.value) {
    const officeLocation = String(profileForm.value.officeLocation || '').trim()
    if (!officeLocation || officeLocation.length > 80) {
      profileError.value = '办公地点不能为空且长度不能超过 80 个字符'
      return
    }
    payload.office_location = officeLocation
  } else {
    const color = String(profileForm.value.avatarColor || '').trim().toUpperCase()
    if (!PROFILE_HEX_RE.test(color)) {
      profileError.value = '头像主题色请使用 #RRGGBB 十六进制格式（例如 #182F53）'
      return
    }
    payload.avatar_color = color
  }

  profileSubmitting.value = true
  try {
    const res = await api.put('/api/auth/profile', payload)
    const serverUser = res?.user || res?.profile || null
    const baseUser = currentUser.value || authState.user || {}
    const preservedClassId = activeGradeClassId.value
    const mergedUser = {
      ...baseUser,
      ...(serverUser && typeof serverUser === 'object' ? serverUser : {}),
      phone: res?.phone !== undefined ? res.phone : payload.phone,
      email: res?.email !== undefined ? res.email : payload.email,
      ...(isTeacherProfile.value
        ? {
            office_room: res?.office_room ?? res?.office_location ?? payload.office_location,
            office_location: res?.office_location ?? res?.office_room ?? payload.office_location,
          }
        : {
            avatar_color: res?.avatar_color ?? payload.avatar_color,
          }),
      active_class_id: preservedClassId,
    }

    currentUser.value = mergedUser
    if (workspaceContext.value && typeof workspaceContext.value === 'object') {
      workspaceContext.value = {
        ...workspaceContext.value,
        user: mergedUser,
      }
    }
    if (authState.mode === 'jwt' && authState.token) {
      setAuthSession({ token: authState.token, user: mergedUser })
    } else {
      authState.user = mergedUser
    }

    showProfileModal.value = false
    pushToast({
      type: 'success',
      title: '个人资料已更新',
      message: res?.message || '您的个人资料已保存并同步生效',
    })
  } catch (err) {
    const msg = extractErrorMessage(err, '保存个人资料失败，请检查输入信息后重试')
    if (msg) profileError.value = msg
  } finally {
    profileSubmitting.value = false
  }
}

const showPasswordModal = ref(false)
const passwordSubmitting = ref(false)
const passwordError = ref('')
const passwordForm = ref({ oldPassword: '', newPassword: '', confirmPassword: '' })

function openPasswordModal() {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  passwordError.value = ''
  passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
  showPasswordModal.value = true
}

function closePasswordModal() {
  if (passwordSubmitting.value) return
  showPasswordModal.value = false
  passwordError.value = ''
}

watch(showPasswordModal, (open) => {
  if (!open) {
    passwordError.value = ''
    passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
  }
})

watch(
  passwordForm,
  () => {
    if (passwordError.value) passwordError.value = ''
  },
  { deep: true },
)

async function submitPasswordChange() {
  if (passwordSubmitting.value) return
  const { oldPassword: oldPwd, newPassword: newPwd, confirmPassword: confirmPwd } = passwordForm.value
  passwordError.value = ''

  if (!oldPwd) {
    passwordError.value = '请输入原密码'
    return
  }
  if (!newPwd || newPwd.length < 6) {
    passwordError.value = '新密码长度不能少于 6 位'
    return
  }
  if (newPwd !== confirmPwd) {
    passwordError.value = '两次输入的新密码不一致，请核对'
    return
  }
  if (newPwd === oldPwd) {
    passwordError.value = '新密码不能与原密码相同'
    return
  }

  passwordSubmitting.value = true
  try {
    const res = await api.put('/auth/password', { old_password: oldPwd, new_password: newPwd })
    showPasswordModal.value = false
    passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
    pushToast({
      type: 'success',
      title: '登录密码修改成功',
      message: res?.message || '您的登录密码已更新，下次登录请使用新密码',
    })
  } catch (err) {
    const msg = extractErrorMessage(err, '修改登录密码失败，请核对原密码后重试')
    if (msg) passwordError.value = msg
  } finally {
    passwordSubmitting.value = false
  }
}

let meReqSeq = 0

function handleLogout({ silent = false } = {}) {
  meReqSeq += 1
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showCommandPalette.value = false
  showProfileModal.value = false
  profileError.value = ''
  showPasswordModal.value = false
  passwordError.value = ''
  closeDbInspector()
  clearTriggerIntercept()

  logoutSession()
  currentUser.value = null
  workspaceContext.value = null
  activeModuleKey.value = 'dashboard'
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
    if (currentUser.value && typeof currentUser.value === 'object') {
      currentUser.value = { ...currentUser.value, active_class_id: targetId, class_id: targetId }
    }
    await fetchCurrentUser()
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
  userMenuOpen.value = false
  mobileNavOpen.value = false
  await fetchCurrentUser()
  scrollPageToTop({ instant: true })
}

function handleNavigate(targetKey) {
  if (!navModules.value.some((m) => m.key === targetKey)) return
  const isSame = activeModuleKey.value === targetKey
  activeModuleKey.value = targetKey
  userMenuOpen.value = false
  mobileNavOpen.value = false
  if (isSame && typeof window !== 'undefined' && window.scrollY > 0) {
    scrollPageToTop()
  }
}

function handleQuickNavigate(payload) {
  const targetView = typeof payload === 'string' ? payload : payload?.targetView
  userMenuOpen.value = false
  if (targetView) handleNavigate(targetView)
}

function toggleUserMenu() {
  mobileNavOpen.value = false
  userMenuOpen.value = !userMenuOpen.value
}

function openCommandPalette(forceOpen) {
  userMenuOpen.value = false
  mobileNavOpen.value = false
  showCommandPalette.value = typeof forceOpen === 'boolean' ? forceOpen : !showCommandPalette.value
}

function handleSelectSearchRecord(record) {
  if (!record?.targetView) return
  handleNavigate(record.targetView)
  pushToast({
    type: 'info',
    title: `已找到${record.groupLabel || '相关'}记录`,
    message: record.title || '已跳转至对应页面',
  })
}

function handleGlobalPointerDown(e) {
  if (!userMenuOpen.value) return
  const wrap = userMenuWrapRef.value
  if (wrap && e.target instanceof Node && !wrap.contains(e.target)) {
    userMenuOpen.value = false
  }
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
  if (showProfileModal.value || showPasswordModal.value) return true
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
    return
  }

  if (e.key === 'Escape') {
    if (userMenuOpen.value) {
      userMenuOpen.value = false
      userMenuBtnRef.value?.focus({ preventScroll: true })
      return
    }
    if (mobileNavOpen.value && !showCommandPalette.value) {
      mobileNavOpen.value = false
    }
  }
}

let scrollRafId = 0

function syncScrollState() {
  if (typeof window === 'undefined') return
  const nextScrolled = window.scrollY > 8
  if (isScrolled.value !== nextScrolled) {
    isScrolled.value = nextScrolled
  }
}

function handleWindowScroll() {
  if (typeof window === 'undefined' || scrollRafId) return
  scrollRafId = window.requestAnimationFrame(() => {
    scrollRafId = 0
    syncScrollState()
  })
}

onMounted(async () => {
  window.addEventListener('keydown', handleGlobalKeydown)
  document.addEventListener('pointerdown', handleGlobalPointerDown)
  window.addEventListener('scroll', handleWindowScroll, { passive: true })
  syncScrollState()

  if (!isLoggedIn.value) return

  try {
    const demoRes = await api.get('/auth/demo-accounts')
    const list = demoRes?.accounts || demoRes?.items || []
    if (Array.isArray(list) && list.length > 0) {
      syncSandboxPersonas(list)
    }
  } catch {}

  await fetchCurrentUser()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
  document.removeEventListener('pointerdown', handleGlobalPointerDown)
  window.removeEventListener('scroll', handleWindowScroll)
  if (scrollRafId && typeof window !== 'undefined') {
    window.cancelAnimationFrame(scrollRafId)
    scrollRafId = 0
  }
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

    <header class="masthead" :class="{ 'is-scrolled': isScrolled }">
      <div class="masthead-crown" aria-hidden="true"></div>
      <div class="masthead-inner" :class="{ 'has-grade-switcher': currentRoleUpper === 'TEACHER' }">
        <button
          type="button"
          class="brand-anchor"
          aria-label="深圳大学人工智能学院与大数据国家工程实验室 · 返回总览"
          @click="handleNavigate('dashboard')"
        >
          <SzuJointBrand
            variant="on-dark"
            size="xl"
            :full-university-logo="true"
            :show-text="false"
            class="masthead-joint-brand"
          />
        </button>

        <nav ref="navTrackRef" class="masthead-nav" aria-label="主导航">
          <button
            v-for="mod in navModules"
            :key="mod.key"
            type="button"
            class="masthead-nav-btn"
            :class="{ 'is-active': activeModuleKey === mod.key }"
            :data-seg-active="activeModuleKey === mod.key ? 'true' : 'false'"
            :aria-current="activeModuleKey === mod.key ? 'page' : undefined"
            @click="handleNavigate(mod.key)"
          >
            <span class="nav-text">{{ mod.title }}</span>
            <sup v-if="navBadges[mod.key]" class="nav-sup tabular-nums">
              {{ navBadges[mod.key].count }}
            </sup>
          </button>
          <span class="nav-active-bar" :style="navThumbStyle" aria-hidden="true"></span>
        </nav>

        <div class="masthead-right">
          <div
            v-if="currentRoleUpper === 'TEACHER'"
            ref="gradeSwitcherRef"
            class="masthead-grade-switcher"
            :class="{ 'has-thumb': hasGradeThumb }"
            role="group"
            aria-label="切换所管理的 IEEE 荣誉班年级"
          >
            <span class="grade-pill-thumb" :style="gradeThumbStyle" aria-hidden="true"></span>
            <button
              v-for="cls in teacherGradeOptions"
              :key="cls.class_id"
              type="button"
              class="grade-pill-btn tabular-nums"
              :class="{ 'is-active': activeGradeClassId === Number(cls.class_id) }"
              :data-seg-active="activeGradeClassId === Number(cls.class_id) ? 'true' : 'false'"
              :aria-pressed="activeGradeClassId === Number(cls.class_id)"
              :disabled="switchingGrade"
              :title="`切换至 ${cls.fullLabel}${cls.student_count ? `（${cls.student_count}人）` : ''}`"
              @click="handleSwitchTeacherGrade(cls)"
            >
              {{ cls.label }}
            </button>
          </div>

          <button
            type="button"
            class="masthead-cmd-btn"
            :class="{ 'is-open': showCommandPalette }"
            :aria-expanded="showCommandPalette"
            aria-haspopup="dialog"
            aria-label="搜索 (Ctrl+K 或 /)"
            title="搜索 (Ctrl+K 或 /)"
            @click="openCommandPalette"
          >
            <Search :size="14" :stroke-width="2.1" class="masthead-cmd-icon" aria-hidden="true" />
            <span class="masthead-cmd-text">搜索</span>
            <kbd class="masthead-cmd-kbd" translate="no">Ctrl+K</kbd>
          </button>

          <div ref="userMenuWrapRef" class="user-menu-wrap">
            <button
              ref="userMenuBtnRef"
              type="button"
              class="user-menu-trigger"
              :class="{ 'is-open': userMenuOpen }"
              :aria-expanded="userMenuOpen"
              aria-haspopup="menu"
              aria-controls="masthead-user-dropdown"
              :aria-label="`当前登录：${userSummary.name} · ${userSummary.identity}，展开个人菜单`"
              :title="`${userSummary.name} · ${userSummary.identity}`"
              @click="toggleUserMenu"
            >
              <span
                class="user-trigger-icon user-trigger-avatar"
                :style="{ backgroundColor: activeAvatarColor }"
                aria-hidden="true"
              ></span>
              <span
                class="user-trigger-name truncate"
                :title="currentUser?.real_name || userSummary.name"
              >
                {{ userSummary.name }}
              </span>
              <span class="user-trigger-dot" aria-hidden="true">·</span>
              <span class="user-trigger-role">{{ userSummary.identity }}</span>
              <ChevronDown
                :size="13"
                class="user-trigger-caret"
                :class="{ 'is-open': userMenuOpen }"
                aria-hidden="true"
              />
            </button>

            <Transition name="user-drop">
              <div
                v-if="userMenuOpen"
                id="masthead-user-dropdown"
                class="user-dropdown"
                role="menu"
                aria-label="个人账户菜单"
              >
                <div class="user-drop-crown" aria-hidden="true"></div>
                <div class="user-drop-header">
                  <span
                    class="user-drop-avatar"
                    :style="{ backgroundColor: activeAvatarColor }"
                    aria-hidden="true"
                  >
                    {{ profileAvatarInitial }}
                  </span>
                  <div class="user-drop-info">
                    <div class="user-drop-top">
                      <strong
                        class="user-drop-name truncate"
                        :title="currentUser?.real_name || userSummary.name"
                      >
                        {{ userSummary.name }}
                      </strong>
                      <span class="user-drop-badge">{{ userSummary.identity }}</span>
                    </div>
                    <div class="user-drop-meta tabular-nums">
                      <span>{{ userSummary.accountLabel }} {{ userSummary.accountNo }}</span>
                    </div>
                    <div class="user-drop-class">{{ userSummary.classLabel }}</div>
                  </div>
                </div>

                <div class="user-drop-actions">
                  <button
                    v-for="link in userQuickLinks"
                    :key="link.key"
                    type="button"
                    role="menuitem"
                    class="user-drop-item"
                    :class="{ 'is-current': activeModuleKey === link.key }"
                    @click="handleNavigate(link.key)"
                  >
                    <component
                      :is="link.icon"
                      :size="14"
                      :stroke-width="2"
                      class="user-item-icon"
                      aria-hidden="true"
                    />
                    <span class="user-item-label">{{ link.label }}</span>
                    <span
                      v-if="activeModuleKey === link.key"
                      class="user-item-current-dot"
                      aria-hidden="true"
                    ></span>
                    <span v-if="link.badge > 0" class="user-item-badge tabular-nums">
                      {{ link.badge }}
                    </span>
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    class="user-drop-item"
                    @click="openProfileModal"
                  >
                    <UserCog :size="14" :stroke-width="2" class="user-item-icon" aria-hidden="true" />
                    <span class="user-item-label">个人资料</span>
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    class="user-drop-item"
                    @click="openPasswordModal"
                  >
                    <KeyRound :size="14" :stroke-width="2" class="user-item-icon" aria-hidden="true" />
                    <span class="user-item-label">修改登录密码</span>
                  </button>
                </div>

                <div class="user-drop-footer">
                  <button
                    type="button"
                    role="menuitem"
                    class="user-logout-btn"
                    @click="handleLogout()"
                  >
                    <LogOut :size="14" :stroke-width="2.1" aria-hidden="true" />
                    <span>退出登录</span>
                  </button>
                </div>
              </div>
            </Transition>
          </div>

          <button
            type="button"
            class="mobile-toggle-btn"
            :aria-expanded="mobileNavOpen"
            aria-controls="mobile-nav-panel"
            aria-label="展开或收起导航菜单"
            @click="
              userMenuOpen = false;
              mobileNavOpen = !mobileNavOpen
            "
          >
            <X v-if="mobileNavOpen" :size="18" aria-hidden="true" />
            <Menu v-else :size="18" aria-hidden="true" />
          </button>
        </div>
      </div>

      <Transition name="mobile-drop">
        <div
          v-if="mobileNavOpen"
          id="mobile-nav-panel"
          class="mobile-dropdown"
          role="region"
          aria-label="移动端导航菜单"
        >
          <div v-if="currentRoleUpper === 'TEACHER'" class="mobile-drop-section">
            <div class="mobile-drop-label">切换 IEEE 荣誉班年级</div>
            <div class="mobile-grade-grid" role="group" aria-label="移动端切换年级">
              <button
                v-for="cls in teacherGradeOptions"
                :key="cls.class_id"
                type="button"
                class="mobile-grade-cell tabular-nums"
                :class="{ 'is-active': activeGradeClassId === Number(cls.class_id) }"
                :aria-pressed="activeGradeClassId === Number(cls.class_id)"
                :disabled="switchingGrade"
                @click="handleSwitchTeacherGrade(cls)"
              >
                <span>{{ cls.label }}</span>
                <small v-if="cls.student_count" class="mobile-grade-cnt">{{ cls.student_count }}人</small>
              </button>
            </div>
          </div>

          <div class="mobile-drop-section">
            <div class="mobile-drop-label">业务模块导航</div>
            <nav class="mobile-nav-grid" aria-label="移动端主导航">
              <button
                v-for="mod in navModules"
                :key="mod.key"
                type="button"
                class="mobile-nav-cell"
                :class="{ 'is-active': activeModuleKey === mod.key }"
                :aria-current="activeModuleKey === mod.key ? 'page' : undefined"
                @click="handleNavigate(mod.key)"
              >
                <span>{{ mod.title }}</span>
                <span v-if="navBadges[mod.key]" class="mobile-nav-count tabular-nums">
                  {{ navBadges[mod.key].count }}
                </span>
              </button>
            </nav>
          </div>

          <div class="mobile-drop-foot">
            <div class="mobile-user-summary">
              <span
                class="mobile-account-avatar"
                :style="{ backgroundColor: activeAvatarColor }"
                aria-hidden="true"
              >
                {{ profileAvatarInitial }}
              </span>
              <div class="mobile-user-text">
                <span class="mobile-account-identity truncate">
                  {{ userSummary.name }} · {{ userSummary.identity }}
                </span>
                <span class="mobile-account-sub tabular-nums">
                  {{ userSummary.accountLabel }} {{ userSummary.accountNo }} · {{ userSummary.classLabel }}
                </span>
              </div>
            </div>

            <div class="mobile-foot-actions">
              <button type="button" class="mobile-password-btn" @click="openProfileModal">
                <UserCog :size="14" :stroke-width="2.1" aria-hidden="true" />
                <span>个人资料</span>
              </button>
              <button type="button" class="mobile-password-btn" @click="openPasswordModal">
                <KeyRound :size="14" :stroke-width="2.1" aria-hidden="true" />
                <span>修改登录密码</span>
              </button>
              <button type="button" class="mobile-logout-btn mobile-logout-btn--full" @click="handleLogout()">
                <LogOut :size="14" :stroke-width="2.1" aria-hidden="true" />
                <span>退出登录</span>
              </button>
            </div>
          </div>
        </div>
      </Transition>

      <div
        v-if="gradeProgressVisible"
        :key="gradeProgressSeq"
        class="masthead-grade-progress"
        aria-hidden="true"
      >
        <span class="masthead-grade-progress-bar"></span>
      </div>
    </header>

    <Transition name="drawer-fade">
      <div
        v-if="mobileNavOpen"
        class="mobile-backdrop"
        aria-hidden="true"
        @click="mobileNavOpen = false"
      ></div>
    </Transition>

    <main id="main-content" class="editorial-main" tabindex="-1">
      <Transition name="page-morph" mode="out-in">
        <component
          :is="activeModule.component"
          :key="activeModuleKey"
          :current-user="currentUser"
          :workspace="workspaceContext"
          @refresh-user="fetchCurrentUser"
          @navigate="handleNavigate"
          @quick-lab="handleQuickNavigate"
        />
      </Transition>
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
      :open="showCommandPalette"
      :active-module-key="activeModuleKey"
      :current-user="currentUser"
      @close="showCommandPalette = false"
      @navigate="handleNavigate"
      @select-record="handleSelectSearchRecord"
    />

    <BaseModal
      :model-value="showPasswordModal"
      :close-on-overlay="!passwordSubmitting"
      title="修改登录密码"
      subtitle="校验原密码后更新当前账号登录密码（不少于 6 位）"
      max-width="420px"
      @update:model-value="(val) => { if (!val) closePasswordModal() }"
    >
      <form id="change-password-form" class="pwd-modal-form" @submit.prevent="submitPasswordChange">
        <div class="field">
          <label class="field-label" for="pwd-old-input">原密码</label>
          <input
            id="pwd-old-input"
            v-model="passwordForm.oldPassword"
            type="password"
            class="ed-input"
            autocomplete="current-password"
            placeholder="请输入当前登录密码"
            :disabled="passwordSubmitting"
            required
          />
        </div>

        <div class="field">
          <label class="field-label" for="pwd-new-input">新密码</label>
          <input
            id="pwd-new-input"
            v-model="passwordForm.newPassword"
            type="password"
            class="ed-input"
            autocomplete="new-password"
            placeholder="请输入新密码（至少 6 位）"
            :disabled="passwordSubmitting"
            required
          />
        </div>

        <div class="field">
          <label class="field-label" for="pwd-confirm-input">确认新密码</label>
          <input
            id="pwd-confirm-input"
            v-model="passwordForm.confirmPassword"
            type="password"
            class="ed-input"
            autocomplete="new-password"
            placeholder="请再次输入新密码"
            :disabled="passwordSubmitting"
            required
          />
        </div>

        <p v-if="passwordError" class="pwd-form-error" role="alert">
          {{ passwordError }}
        </p>
      </form>

      <template #footer>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="passwordSubmitting"
          @click="closePasswordModal"
        >
          取消
        </button>
        <button
          type="submit"
          form="change-password-form"
          class="ed-btn ed-btn--accent ed-btn--sm"
          :disabled="passwordSubmitting"
        >
          {{ passwordSubmitting ? '正在保存…' : '确认修改' }}
        </button>
      </template>
    </BaseModal>

    <BaseModal
      :model-value="showProfileModal"
      :close-on-overlay="!profileSubmitting"
      title="个人资料设置"
      :subtitle="
        isTeacherProfile
          ? '维护本人联系电话、校园邮箱与办公地点信息'
          : '维护本人联系方式、校园邮箱与个人头像主题色'
      "
      max-width="460px"
      @update:model-value="(val) => { if (!val) closeProfileModal() }"
    >
      <form id="edit-profile-form" class="profile-modal-form" @submit.prevent="submitProfileUpdate">
        <div class="profile-identity-strip">
          <span
            class="profile-avatar-badge"
            :style="{ backgroundColor: profileAvatarPreview }"
            aria-hidden="true"
          >
            {{ profileAvatarInitial }}
          </span>
          <div class="profile-identity-copy">
            <div class="profile-identity-top">
              <strong class="profile-identity-name">{{ userSummary.name }}</strong>
              <span class="profile-identity-role">{{ userSummary.identity }}</span>
            </div>
            <div class="profile-identity-sub tabular-nums">
              {{ userSummary.accountLabel }} {{ userSummary.accountNo }}
            </div>
          </div>
        </div>

        <div class="field">
          <label class="field-label" for="profile-phone-input">
            {{ isTeacherProfile ? '联系电话（选填）' : '手机号码（选填）' }}
          </label>
          <input
            id="profile-phone-input"
            v-model="profileForm.phone"
            type="tel"
            class="ed-input tabular-nums"
            autocomplete="tel"
            maxlength="20"
            :placeholder="
              isTeacherProfile
                ? '11 位手机号或区号座机（如 0755-26946801），可留空'
                : '请输入 11 位中国大陆手机号，可留空'
            "
            :disabled="profileSubmitting"
          />
        </div>

        <div class="field">
          <label class="field-label" for="profile-email-input">电子邮箱</label>
          <input
            id="profile-email-input"
            v-model="profileForm.email"
            type="email"
            class="ed-input"
            autocomplete="email"
            maxlength="100"
            placeholder="请输入有效邮箱（如 name@szu.edu.cn）"
            :disabled="profileSubmitting"
            required
          />
        </div>

        <div v-if="isTeacherProfile" class="field">
          <label class="field-label" for="profile-office-input">办公地点</label>
          <input
            id="profile-office-input"
            v-model="profileForm.officeLocation"
            type="text"
            class="ed-input"
            maxlength="80"
            placeholder="例如：深圳大学沧海校区致真楼 L1-1015"
            :disabled="profileSubmitting"
            required
          />
        </div>

        <div v-else class="field">
          <span class="field-label">头像主题色</span>
          <div class="profile-color-presets" role="group" aria-label="预设深大与AI学术色快选">
            <button
              v-for="preset in PROFILE_AVATAR_PRESETS"
              :key="preset.hex"
              type="button"
              class="profile-swatch-btn"
              :class="{ 'is-selected': normalizedProfileColor === preset.hex }"
              :aria-pressed="normalizedProfileColor === preset.hex"
              :aria-label="`${preset.label} ${preset.hex}`"
              :title="`${preset.label}（${preset.hex}）`"
              :disabled="profileSubmitting"
              @click="selectProfileColor(preset.hex)"
            >
              <span class="profile-swatch-dot" :style="{ backgroundColor: preset.hex }"></span>
            </button>
          </div>
          <div class="profile-color-custom">
            <label class="profile-color-picker-wrap" title="打开自定义取色盘">
              <input
                type="color"
                class="profile-color-picker"
                :value="normalizedProfileColor"
                :disabled="profileSubmitting"
                aria-label="自定义取色盘"
                @input="handleProfileColorPicker"
              />
              <span
                class="profile-color-chip"
                :style="{ backgroundColor: normalizedProfileColor }"
                aria-hidden="true"
              ></span>
            </label>
            <input
              id="profile-color-input"
              v-model="profileForm.avatarColor"
              type="text"
              class="ed-input profile-color-hex tabular-nums"
              maxlength="7"
              placeholder="#182F53"
              aria-label="自定义十六进制色值"
              :disabled="profileSubmitting"
            />
          </div>
        </div>

        <p v-if="profileError" class="pwd-form-error" role="alert">
          {{ profileError }}
        </p>
      </form>

      <template #footer>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="profileSubmitting"
          @click="closeProfileModal"
        >
          取消
        </button>
        <button
          type="submit"
          form="edit-profile-form"
          class="ed-btn ed-btn--accent ed-btn--sm"
          :disabled="profileSubmitting"
        >
          {{ profileSubmitting ? '正在保存…' : '保存资料' }}
        </button>
      </template>
    </BaseModal>
  </div>

  <AppToastStack />
</template>

<style scoped>
.editorial-shell {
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
  transform: translateY(-160%);
  transition: transform 140ms var(--ease-out-expo);
}

.skip-link:focus-visible {
  transform: translateY(0);
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.masthead {
  position: sticky;
  top: 0;
  z-index: 40;
  width: 100%;
  background-color: var(--accent);
  background-image: linear-gradient(180deg, #7A0C35 0%, #630829 100%);
  border-bottom: 1px solid rgba(207, 175, 112, 0.28);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.09),
    inset 0 -1px 0 rgba(232, 207, 160, 0.12),
    0 2px 10px rgba(20, 28, 38, 0.12);
  transition:
    box-shadow 220ms var(--ease-editorial),
    border-color 220ms var(--ease-editorial);
}

.masthead::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 1px;
  pointer-events: none;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(232, 207, 160, 0.28) 18%,
    rgba(243, 223, 180, 0.68) 50%,
    rgba(232, 207, 160, 0.28) 82%,
    transparent 100%
  );
  opacity: 0.72;
  transition: opacity 220ms var(--ease-editorial);
}

.masthead.is-scrolled {
  border-bottom-color: rgba(207, 175, 112, 0.46);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.12),
    inset 0 -1px 0 rgba(232, 207, 160, 0.18),
    0 8px 24px -6px rgba(18, 28, 45, 0.24),
    0 2px 8px rgba(20, 28, 38, 0.14);
}

.masthead.is-scrolled::after {
  opacity: 1;
}

.masthead-crown {
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, var(--brass-bright) 0%, var(--brass-bright) 22%, var(--tech-blue) 22%, var(--tech-blue) 100%);
}

.masthead-grade-progress {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background-color: rgba(207, 175, 112, 0.16);
  pointer-events: none;
  overflow: hidden;
  z-index: 5;
}

.masthead-grade-progress-bar {
  display: block;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--brass) 32%,
    var(--brass-bright) 58%,
    var(--brass) 82%,
    var(--accent) 100%
  );
  background-size: 200% 100%;
  transform-origin: left center;
  animation: masthead-grade-shimmer 420ms var(--ease-out-expo) forwards;
}

@keyframes masthead-grade-shimmer {
  0% {
    transform: scaleX(0.08);
    background-position: 100% 0;
    opacity: 0.92;
  }
  65% {
    transform: scaleX(1);
    background-position: 0% 0;
    opacity: 1;
  }
  100% {
    transform: scaleX(1);
    background-position: -60% 0;
    opacity: 0;
  }
}

.masthead-inner {
  width: 100%;
  max-width: 1560px;
  height: 82px;
  margin: 0 auto;
  padding: 0 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 12px;
  min-width: 0;
}

.brand-anchor {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  height: 100%;
  cursor: pointer;
  flex-shrink: 0;
  text-align: left;
  color: #FFFFFF;
  transition: opacity 150ms var(--ease-out-quart);
}

.brand-anchor:hover {
  opacity: 0.92;
}

.brand-anchor:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 3px;
}

.masthead-nav {
  position: relative;
  height: 100%;
  display: flex;
  align-items: stretch;
  justify-content: center;
  flex-wrap: nowrap;
  gap: 2px;
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
}

.masthead-nav-btn {
  position: relative;
  height: 100%;
  padding: 0 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: rgba(255, 255, 255, 0.86);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  user-select: none;
  isolation: isolate;
  transition:
    color 160ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.masthead-nav-btn::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.02) 0%,
    rgba(255, 255, 255, 0.1) 66%,
    rgba(232, 207, 160, 0.16) 100%
  );
  opacity: 0;
  transition: opacity 180ms var(--ease-editorial);
}

.masthead-nav-btn:hover {
  color: #FFFFFF;
}

.masthead-nav-btn:hover::before {
  opacity: 1;
}

.masthead-nav-btn.is-active {
  color: #FFFFFF;
  font-weight: 700;
  background-color: rgba(20, 4, 12, 0.26);
  box-shadow:
    inset 0 2px 0 rgba(232, 207, 160, 0.34),
    inset 0 -10px 18px -12px rgba(232, 207, 160, 0.24);
}

.masthead-nav-btn.is-active::before {
  opacity: 0;
}

.masthead-nav-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: -3px;
}

.nav-text {
  position: relative;
  z-index: 1;
  line-height: 1;
}

.nav-sup {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  background-color: rgba(255, 255, 255, 0.14);
  color: #F5E3BE;
  border: 1px solid rgba(207, 175, 112, 0.42);
  transform: translateY(-5px);
  margin-left: 1px;
}

.masthead-nav-btn.is-active .nav-sup {
  background-color: rgba(232, 207, 160, 0.24);
  color: #FFF3D6;
  border-color: rgba(207, 175, 112, 0.65);
}

.nav-active-bar {
  position: absolute;
  bottom: 0;
  left: 0;
  z-index: 2;
  height: 3px;
  background: linear-gradient(90deg, #CFAF70 0%, #F5E2B8 48%, #E8CFA0 74%, #CFAF70 100%);
  box-shadow:
    0 -1px 8px rgba(232, 207, 160, 0.54),
    0 -3px 14px rgba(207, 175, 112, 0.24);
  pointer-events: none;
  will-change: transform, width;
  transition:
    transform 240ms var(--ease-out-expo),
    width 240ms var(--ease-out-expo),
    opacity 160ms var(--ease-out-expo);
}

.masthead-right {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 8px;
  flex-shrink: 0;
}

.masthead-grade-switcher {
  position: relative;
  display: inline-flex;
  align-items: stretch;
  height: 36px;
  border: 1px solid rgba(207, 175, 112, 0.44);
  background-color: rgba(24, 3, 12, 0.3);
  flex-shrink: 0;
  overflow: hidden;
  transition: border-color 180ms var(--ease-editorial);
}

.masthead-grade-switcher:hover {
  border-color: rgba(232, 207, 160, 0.64);
}

.grade-pill-thumb {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 0;
  background-color: #FAF6EC;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    inset 0 -2px 0 var(--brass-bright);
  pointer-events: none;
  will-change: transform, width;
  transition:
    transform 210ms var(--ease-out-expo),
    width 210ms var(--ease-out-expo),
    opacity 140ms var(--ease-editorial);
}

.grade-pill-btn {
  position: relative;
  z-index: 1;
  height: 100%;
  padding: 0 9px;
  color: rgba(249, 243, 232, 0.88);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.01em;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-editorial),
    border-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial),
    transform 110ms var(--ease-spring-soft);
}

.grade-pill-btn + .grade-pill-btn {
  border-left: 1px solid rgba(207, 175, 112, 0.28);
}

.masthead-grade-switcher.has-thumb .grade-pill-btn.is-active,
.masthead-grade-switcher.has-thumb .grade-pill-btn.is-active + .grade-pill-btn {
  border-left-color: transparent;
}

.grade-pill-btn:hover:not(.is-active):not(:disabled) {
  background-color: rgba(255, 255, 255, 0.12);
  color: #FFFFFF;
}

.grade-pill-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.grade-pill-btn.is-active {
  color: #5C0826;
  font-weight: 800;
}

.masthead-grade-switcher:not(.has-thumb) .grade-pill-btn.is-active {
  background-color: #FAF6EC;
  box-shadow: inset 0 -2px 0 var(--brass-bright);
}

.grade-pill-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: -2px;
}

.grade-pill-btn:disabled {
  opacity: 0.65;
  cursor: wait;
}

.masthead-cmd-btn {
  height: 36px;
  padding: 0 10px;
  border: 1px solid rgba(232, 207, 160, 0.36);
  background-color: rgba(24, 3, 12, 0.28);
  color: #F9F3E8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 110ms var(--ease-spring-soft);
}

.masthead-cmd-btn:hover,
.masthead-cmd-btn.is-open {
  background-color: var(--tech-blue);
  border-color: #E8CFA0;
  color: #FFFFFF;
  box-shadow:
    inset 0 1px 0 rgba(255, 245, 224, 0.22),
    0 0 0 1px rgba(232, 207, 160, 0.28),
    0 4px 12px -2px rgba(20, 28, 38, 0.22);
}

.masthead-cmd-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.masthead-cmd-btn:active {
  transform: scale(0.97);
}

.masthead-cmd-icon {
  flex-shrink: 0;
  color: #E8CFA0;
  transition:
    color 160ms var(--ease-editorial),
    transform 160ms var(--ease-spring-soft);
}

.masthead-cmd-btn:hover .masthead-cmd-icon,
.masthead-cmd-btn.is-open .masthead-cmd-icon {
  color: #F6E4BE;
  transform: scale(1.06);
}

.masthead-cmd-text {
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
}

.masthead-cmd-kbd {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: 0.02em;
  padding: 3px 5px;
  background-color: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(232, 207, 160, 0.26);
  color: #F3E2BE;
  transition: border-color 150ms var(--ease-out-quart);
}

.masthead-cmd-btn:hover .masthead-cmd-kbd,
.masthead-cmd-btn.is-open .masthead-cmd-kbd {
  border-color: rgba(207, 175, 112, 0.56);
}

.user-menu-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
}

.user-menu-trigger {
  height: 36px;
  padding: 0 11px;
  border: 1px solid rgba(232, 207, 160, 0.56);
  background-color: #FCF9F2;
  color: var(--ink-primary);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 248px;
  font-size: 13.5px;
  cursor: pointer;
  box-shadow: var(--shadow-inset-top);
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.user-menu-trigger:hover {
  border-color: #E8CFA0;
  background-color: #FFFFFF;
  box-shadow:
    var(--shadow-inset-top),
    0 0 0 1px rgba(232, 207, 160, 0.28),
    0 4px 12px -3px rgba(20, 28, 38, 0.18);
}

.user-menu-trigger:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.user-menu-trigger.is-open {
  border-color: #E8CFA0;
  background-color: var(--tech-blue);
  color: #FFFFFF;
  box-shadow:
    inset 0 1px 0 rgba(255, 245, 224, 0.2),
    0 0 0 1px rgba(232, 207, 160, 0.32);
}

.user-trigger-avatar {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  flex-shrink: 0;
  border: 1.5px solid rgba(255, 255, 255, 0.94);
  box-shadow:
    0 0 0 1px rgba(20, 28, 38, 0.16),
    inset 0 1px 1px rgba(255, 255, 255, 0.34);
  transition:
    background-color 200ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 160ms var(--ease-spring-soft);
}

.user-menu-trigger:hover .user-trigger-avatar {
  transform: scale(1.08);
  box-shadow:
    0 0 0 1px rgba(138, 106, 47, 0.36),
    inset 0 1px 1px rgba(255, 255, 255, 0.42);
}

.user-menu-trigger.is-open .user-trigger-avatar {
  border-color: #F3E2BE;
  box-shadow:
    0 0 0 1px rgba(232, 207, 160, 0.44),
    inset 0 1px 1px rgba(255, 255, 255, 0.36);
}

.user-trigger-name {
  font-weight: 700;
  min-width: 0;
  max-width: 124px;
}

.user-trigger-dot {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.user-menu-trigger.is-open .user-trigger-dot {
  color: rgba(245, 248, 255, 0.56);
}

.user-trigger-role {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 150ms var(--ease-out-quart);
}

.user-menu-trigger.is-open .user-trigger-role {
  color: #F3E2BE;
}

.user-trigger-caret {
  color: var(--ink-secondary);
  flex-shrink: 0;
  transition:
    transform 160ms var(--ease-out-quart),
    color 150ms var(--ease-out-quart);
}

.user-trigger-caret.is-open {
  transform: rotate(180deg);
  color: #FFFFFF;
}

.user-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  z-index: 60;
  width: 304px;
  background-color: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px) saturate(1.16);
  border: 1px solid rgba(20, 28, 38, 0.14);
  box-shadow: var(--shadow-floating-glass);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transform-origin: top right;
}

.user-drop-crown {
  height: 3px;
  width: 100%;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent) 68%, var(--tech-blue) 68%, var(--tech-blue) 100%);
}

.user-drop-header {
  padding: 14px 16px 13px;
  background-color: rgba(239, 241, 244, 0.86);
  color: var(--ink-primary);
  border-bottom: 1px solid var(--border-default);
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.user-drop-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #FFFFFF;
  font-size: 14px;
  font-weight: 700;
  margin-top: 2px;
  border: 1.5px solid rgba(255, 255, 255, 0.92);
  box-shadow:
    0 0 0 1px rgba(20, 28, 38, 0.14),
    0 2px 6px rgba(18, 33, 56, 0.14);
  transition: background-color 200ms var(--ease-editorial);
}

.user-drop-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.user-drop-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.user-drop-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
  min-width: 0;
}

.user-drop-badge {
  padding: 2px 8px;
  border: 1px solid var(--accent-border);
  background-color: var(--surface-card);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  flex-shrink: 0;
}

.user-drop-meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-secondary);
}

.user-drop-class {
  font-size: 12.5px;
  color: var(--ink-muted);
  line-height: 1.4;
}

.user-drop-actions {
  display: flex;
  flex-direction: column;
  padding: 4px 0;
  background-color: rgba(255, 255, 255, 0.88);
  border-bottom: 1px solid var(--border-default);
}

.user-drop-item {
  width: 100%;
  padding: 10px 16px;
  background-color: transparent;
  color: var(--ink-primary);
  font-size: 14px;
  font-weight: 600;
  text-align: left;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial);
}

.user-drop-item:hover {
  background-color: var(--accent-soft);
  color: var(--accent);
}

.user-drop-item.is-current {
  background-color: var(--accent-soft);
  color: var(--accent);
  font-weight: 700;
}

.user-item-current-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(122, 12, 53, 0.14);
  flex-shrink: 0;
}

.user-item-icon {
  color: var(--ink-secondary);
  flex-shrink: 0;
  transition: color 140ms var(--ease-editorial);
}

.user-drop-item:hover .user-item-icon,
.user-drop-item.is-current .user-item-icon {
  color: var(--accent);
}

.user-item-label {
  flex: 1;
  min-width: 0;
}

.user-item-badge {
  padding: 1px 7px;
  background-color: var(--accent);
  color: #FFFFFF;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.45;
  flex-shrink: 0;
}

.user-drop-footer {
  padding: 8px;
  background-color: rgba(255, 255, 255, 0.92);
}

.user-logout-btn {
  width: 100%;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 13.5px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-editorial),
    border-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial);
}

.user-logout-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}

.user-drop-enter-active {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 210ms var(--ease-out-expo);
  will-change: opacity, transform;
}

.user-drop-leave-active {
  transition:
    opacity 130ms var(--ease-in-fast),
    transform 130ms var(--ease-in-fast);
  will-change: opacity, transform;
}

.user-drop-enter-from,
.user-drop-leave-to {
  opacity: 0;
  transform: translate3d(0, -6px, 0) scale(0.98);
}

.mobile-toggle-btn {
  display: none;
  width: 36px;
  height: 36px;
  border: 1px solid rgba(232, 207, 160, 0.38);
  background-color: rgba(24, 3, 12, 0.28);
  color: #FFFFFF;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background-color 150ms var(--ease-out-quart),
    border-color 150ms var(--ease-out-quart);
}

.mobile-toggle-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--brass-bright);
}

.mobile-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  z-index: 45;
  max-height: calc(100dvh - 85px);
  overflow-y: auto;
  overscroll-behavior: contain;
  background-color: rgba(246, 247, 248, 0.96);
  backdrop-filter: blur(12px) saturate(1.1);
  border-top: 2px solid var(--brass-bright);
  border-bottom: 1px solid var(--border-default);
  box-shadow: var(--shadow-floating-glass);
  padding: 16px 18px 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mobile-drop-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mobile-drop-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink-secondary);
}

.mobile-grade-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-top: 1px solid var(--border-default);
  border-left: 1px solid var(--border-default);
}

.mobile-grade-cell {
  height: 42px;
  padding: 0 8px;
  background-color: var(--surface-card);
  border-right: 1px solid var(--border-default);
  border-bottom: 1px solid var(--border-default);
  color: var(--ink-primary);
  font-size: 14px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-grade-cell.is-active {
  background-color: var(--accent);
  color: #FFFFFF;
}

.mobile-grade-cnt {
  font-size: 11.5px;
  font-weight: 600;
  opacity: 0.82;
}

.mobile-nav-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid var(--border-default);
  border-left: 1px solid var(--border-default);
}

.mobile-nav-cell {
  height: 44px;
  padding: 0 12px;
  background-color: var(--surface-card);
  border-right: 1px solid var(--border-default);
  border-bottom: 1px solid var(--border-default);
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-nav-cell:hover {
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-nav-cell.is-active {
  background-color: var(--accent);
  color: #FFFFFF;
  font-weight: 700;
}

.mobile-nav-count {
  padding: 1px 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-nav-cell.is-active .mobile-nav-count {
  background-color: #FAF6EC;
  color: #5C0826;
}

.mobile-drop-foot {
  border-top: 1px solid var(--border-default);
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mobile-user-summary {
  padding: 11px 13px;
  border: 1px solid var(--border-default);
  border-left: 3px solid var(--accent);
  background-color: var(--surface-card);
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.mobile-account-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #FFFFFF;
  font-size: 13px;
  font-weight: 700;
  border: 1.5px solid rgba(255, 255, 255, 0.92);
  box-shadow: 0 0 0 1px rgba(20, 28, 38, 0.14);
  transition: background-color 200ms var(--ease-editorial);
}

.mobile-user-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.mobile-account-identity {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.mobile-account-sub {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.mobile-foot-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.mobile-password-btn,
.mobile-logout-btn {
  width: 100%;
  height: 40px;
  padding: 0 12px;
  font-size: 14px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    border-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-password-btn {
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-primary);
}

.mobile-password-btn:hover {
  background-color: var(--bg-subtle);
  border-color: var(--ink-primary);
}

.mobile-logout-btn {
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-logout-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}

.mobile-logout-btn--full {
  grid-column: 1 / -1;
}

.mobile-backdrop {
  position: fixed;
  inset: 85px 0 0 0;
  z-index: 35;
  background-color: rgba(18, 28, 45, 0.42);
  backdrop-filter: blur(3px);
}

.pwd-modal-form,
.profile-modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.profile-identity-strip {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 13px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-left: 3px solid var(--accent);
}

.profile-avatar-badge {
  width: 38px;
  height: 38px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: #FFFFFF;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.02em;
  border: 1px solid rgba(20, 28, 38, 0.14);
  transition: background-color 160ms var(--ease-out-quart);
}

.profile-identity-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.profile-identity-top {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.profile-identity-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.profile-identity-role {
  padding: 1px 7px;
  border: 1px solid var(--accent-border);
  background-color: var(--surface-card);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.4;
  white-space: nowrap;
  flex-shrink: 0;
}

.profile-identity-sub {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-secondary);
}

.profile-color-presets {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.profile-swatch-btn {
  width: 30px;
  height: 30px;
  padding: 3px;
  border: 1px solid var(--border-default);
  border-radius: 50%;
  background-color: var(--surface-card);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    border-color 140ms var(--ease-out-quart),
    transform 120ms var(--ease-out-quart),
    box-shadow 140ms var(--ease-out-quart);
}

.profile-swatch-btn:hover:not(:disabled) {
  border-color: var(--ink-primary);
  transform: scale(1.06);
}

.profile-swatch-btn.is-selected {
  border-color: var(--ink-primary);
  box-shadow: 0 0 0 2px rgba(20, 28, 38, 0.16);
}

.profile-swatch-dot {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  display: block;
}

.profile-color-custom {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.profile-color-picker-wrap {
  position: relative;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  padding: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.profile-color-picker {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.profile-color-chip {
  width: 100%;
  height: 100%;
  display: block;
  border: 1px solid rgba(20, 28, 38, 0.14);
}

.profile-color-hex {
  font-family: var(--font-mono);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.pwd-form-error {
  margin: 0;
  padding: 9px 11px;
  border: 1px solid var(--danger-border);
  border-left: 3px solid var(--danger);
  background-color: var(--danger-soft);
  color: var(--accent-ink);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
}

.mobile-drop-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
  will-change: opacity, transform;
}

.mobile-drop-leave-active {
  transition:
    opacity 140ms var(--ease-in-fast),
    transform 140ms var(--ease-in-fast);
  will-change: opacity, transform;
}

.mobile-drop-enter-from,
.mobile-drop-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0);
}

.editorial-main {
  width: 100%;
  max-width: 1380px;
  margin: 0 auto;
  padding: 30px 32px 64px;
  flex: 1;
  min-width: 0;
  scroll-margin-top: 98px;
}

.editorial-main > :deep(.page-morph-enter-active) {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 210ms var(--ease-out-expo);
  will-change: opacity, transform;
}

.editorial-main > :deep(.page-morph-leave-active) {
  transition:
    opacity 110ms var(--ease-in-fast),
    transform 110ms var(--ease-in-fast);
  will-change: opacity, transform;
}

.editorial-main > :deep(.page-morph-enter-from) {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.editorial-main > :deep(.page-morph-leave-to) {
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

.masthead-joint-brand {
  --crest-h: 44px;
  --crest-word-h: 45px;
  --crest-gap: 10px;
}

.masthead-inner .masthead-joint-brand :deep(.brand-copy) {
  display: none;
}

.masthead-joint-brand :deep(.crest-trio) {
  gap: var(--crest-gap);
}

.masthead-joint-brand :deep(.crest-img) {
  height: var(--crest-h);
}

.masthead-joint-brand :deep(.crest-img.is-round-emblem) {
  width: var(--crest-h);
  height: var(--crest-h);
}

.masthead-joint-brand :deep(.crest-slot.is-wordmark .crest-img) {
  height: var(--crest-word-h);
}

.masthead-inner.has-grade-switcher .masthead-cmd-text,
.masthead-inner.has-grade-switcher .masthead-cmd-kbd {
  display: none;
}

.masthead-inner.has-grade-switcher .masthead-cmd-btn {
  width: 34px;
  height: 34px;
  padding: 0;
  justify-content: center;
}

.masthead-inner.has-grade-switcher .masthead-nav-btn {
  padding: 0 7px;
  font-size: 14px;
  gap: 3px;
}

.masthead-inner.has-grade-switcher .grade-pill-btn {
  padding: 0 8px;
  font-size: 12px;
}

@media (max-width: 1500px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 18px;
    gap: 10px;
  }

  .masthead-nav-btn {
    padding: 0 7.5px;
    font-size: 14px;
  }

  .masthead-cmd-kbd {
    display: none;
  }

  .user-menu-trigger {
    max-width: 214px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav {
    gap: 1px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 6px;
    font-size: 13.5px;
    gap: 2px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 7px;
    font-size: 12px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-dot,
  .masthead-inner.has-grade-switcher .user-trigger-role {
    display: none;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 168px;
    padding: 0 9px;
    gap: 5px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 112px;
  }

  .masthead-inner.has-grade-switcher .masthead-right {
    gap: 6px;
  }
}

@media (max-width: 1380px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 14px;
    gap: 8px;
  }

  .masthead-joint-brand {
    --crest-h: 38px;
    --crest-word-h: 39px;
    --crest-gap: 7px;
  }

  .masthead-nav {
    gap: 1px;
  }

  .masthead-nav-btn {
    padding: 0 6px;
    font-size: 13.5px;
    gap: 3px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 4.5px;
    font-size: 13px;
    gap: 2px;
  }

  .masthead-inner.has-grade-switcher .nav-sup {
    min-width: 16px;
    height: 16px;
    padding: 0 4px;
    font-size: 10.5px;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 34px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 6px;
    font-size: 11.5px;
  }

  .masthead-cmd-text,
  .masthead-cmd-kbd {
    display: none;
  }

  .masthead-cmd-btn {
    width: 34px;
    height: 34px;
    padding: 0;
    justify-content: center;
  }

  .user-menu-trigger {
    height: 34px;
    max-width: 184px;
    padding: 0 9px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 164px;
    padding: 0 8px;
    gap: 4px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 112px;
  }

  .masthead-right {
    gap: 6px;
  }
}

@media (max-width: 1260px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 12px;
    gap: 6px;
  }

  .masthead-joint-brand {
    --crest-h: 33px;
    --crest-word-h: 34px;
    --crest-gap: 5px;
  }

  .masthead-nav-btn {
    padding: 0 5px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 3.5px;
    font-size: 12.5px;
    gap: 1.5px;
  }

  .nav-sup {
    min-width: 16px;
    height: 16px;
    padding: 0 3.5px;
    font-size: 10px;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 32px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 5px;
    font-size: 11.5px;
  }

  .masthead-cmd-btn {
    width: 32px;
    height: 32px;
  }

  .user-menu-trigger {
    height: 32px;
    padding: 0 8px;
    max-width: 158px;
    font-size: 12.5px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 156px;
    padding: 0 7px;
    gap: 4px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 108px;
  }

  .masthead-right {
    gap: 5px;
  }
}

@media (max-width: 1150px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 10px;
    gap: 5px;
  }

  .masthead-joint-brand {
    --crest-h: 29px;
    --crest-word-h: 30px;
    --crest-gap: 4px;
  }

  .masthead-inner.has-grade-switcher .masthead-joint-brand {
    --crest-h: 27px;
    --crest-word-h: 28px;
    --crest-gap: 4px;
  }

  .masthead-nav {
    gap: 0;
  }

  .masthead-nav-btn {
    padding: 0 3.5px;
    font-size: 12.5px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 2.5px;
    font-size: 12px;
    gap: 1px;
    letter-spacing: 0;
  }

  .nav-sup {
    min-width: 15px;
    height: 15px;
    padding: 0 3px;
    font-size: 9.5px;
    margin-left: 0;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 32px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 4.5px;
    font-size: 11px;
    letter-spacing: 0;
  }

  .masthead-cmd-btn {
    width: 30px;
    height: 32px;
  }

  .user-trigger-dot,
  .user-trigger-role,
  .user-trigger-icon {
    display: none;
  }

  .user-menu-trigger {
    height: 32px;
    max-width: 132px;
    padding: 0 6px;
    gap: 3px;
    font-size: 12px;
  }

  .user-trigger-name {
    max-width: 102px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 128px;
    padding: 0 6px;
    gap: 3px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 102px;
  }

  .masthead-right {
    gap: 4px;
  }
}

@media (max-width: 1023px) {
  .masthead-inner {
    height: 76px;
    padding: 0 18px;
  }

  .masthead-joint-brand {
    --crest-h: 42px;
    --crest-word-h: 43px;
  }

  .masthead-nav,
  .masthead-cmd-kbd {
    display: none;
  }

  .mobile-toggle-btn {
    display: inline-flex;
  }

  .mobile-dropdown {
    max-height: calc(100dvh - 79px);
  }

  .mobile-backdrop {
    inset: 79px 0 0 0;
  }

  .editorial-main {
    padding: 24px 18px 48px;
  }

  .editorial-footer {
    padding: 0 18px 24px;
  }
}

@media (max-width: 860px) {
  .masthead-joint-brand {
    --crest-h: 38px;
    --crest-word-h: 39px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-dot,
  .masthead-inner.has-grade-switcher .user-trigger-role {
    display: none;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 136px;
    padding: 0 8px;
  }
}

@media (max-width: 720px) {
  .masthead-grade-switcher {
    display: none;
  }
}

@media (max-width: 640px) {
  .masthead-inner {
    height: 72px;
    padding: 0 14px;
    gap: 8px;
  }

  .masthead-joint-brand {
    --crest-h: 34px;
    --crest-word-h: 35px;
  }

  .masthead-cmd-text,
  .user-trigger-dot,
  .user-trigger-role {
    display: none;
  }

  .masthead-cmd-btn {
    width: 36px;
    height: 36px;
    padding: 0;
  }

  .user-menu-trigger {
    max-width: 112px;
    padding: 0 8px;
  }

  .user-dropdown {
    right: -42px;
    width: min(296px, calc(100vw - 24px));
  }

  .mobile-dropdown {
    max-height: calc(100dvh - 75px);
  }

  .mobile-backdrop {
    inset: 75px 0 0 0;
  }

  .editorial-main {
    padding: 20px 14px 40px;
  }

  .editorial-footer {
    padding: 0 14px 20px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skip-link,
  .masthead,
  .masthead::after,
  .brand-anchor,
  .masthead-nav-btn,
  .masthead-nav-btn::before,
  .masthead-grade-switcher,
  .grade-pill-btn,
  .grade-pill-thumb,
  .masthead-cmd-btn,
  .masthead-cmd-icon,
  .masthead-cmd-kbd,
  .user-menu-trigger,
  .user-trigger-avatar,
  .user-trigger-role,
  .user-trigger-caret,
  .user-drop-avatar,
  .user-drop-item,
  .user-item-icon,
  .user-logout-btn,
  .mobile-toggle-btn,
  .mobile-grade-cell,
  .mobile-nav-cell,
  .mobile-account-avatar,
  .mobile-password-btn,
  .mobile-logout-btn,
  .profile-avatar-badge,
  .profile-swatch-btn,
  .nav-active-bar,
  .user-drop-enter-active,
  .user-drop-leave-active,
  .mobile-drop-enter-active,
  .mobile-drop-leave-active,
  .editorial-main > :deep(.page-morph-enter-active),
  .editorial-main > :deep(.page-morph-leave-active) {
    transition-duration: 0.01ms !important;
  }

  .user-drop-enter-from,
  .user-drop-leave-to,
  .mobile-drop-enter-from,
  .mobile-drop-leave-to,
  .editorial-main > :deep(.page-morph-enter-from),
  .editorial-main > :deep(.page-morph-leave-to),
  .grade-pill-btn:active:not(:disabled),
  .masthead-cmd-btn:active,
  .masthead-cmd-btn:hover .masthead-cmd-icon,
  .masthead-cmd-btn.is-open .masthead-cmd-icon,
  .user-menu-trigger:hover .user-trigger-avatar {
    transform: none;
  }

  .masthead-grade-progress-bar {
    animation: none;
    transform: none;
    background: var(--brass-bright);
    opacity: 0.92;
  }
}
</style>
