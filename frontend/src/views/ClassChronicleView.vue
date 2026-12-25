<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick, defineAsyncComponent } from 'vue'
import { Search, ArrowUpDown, Layers, Award, Users, ShieldCheck, ArrowUpRight, RefreshCw, BarChart3, Boxes, FileText, GraduationCap } from 'lucide-vue-next'
import api, { authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { formatMoney, formatDate, formatNumber, formatPercent, debounce, extractErrorMessage } from '../utils/format'
import { formatJointClassName, formatJointDepartment, formatJointMajorName } from '../utils/brandMeta'
import { SZU_PALETTE, DARK_STAGE_TOOLTIP_BASE, escapeTooltipHtml } from '../utils/themePalette'
import { prefersReducedMotion, useCountUp, useRoleRefresh } from '../composables/useMotion'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import { usePrecisionTilt } from '../composables/usePrecisionTilt'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import ArchitecturalGridCanvas from '../components/ui/ArchitecturalGridCanvas.vue'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import VernierRule from '../components/ui/VernierRule.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import ChronicleTimelineFeed from '../components/chronicle/ChronicleTimelineFeed.vue'
import TranscriptVerifyModal from '../components/chronicle/TranscriptVerifyModal.vue'
import FacultyDirectoryDrawer from '../components/chronicle/FacultyDirectoryDrawer.vue'

const EChartCanvas = defineAsyncComponent(
  () => import('../components/ui/EChartCanvas.vue'),
)
const StudentDossierDrawer = defineAsyncComponent(
  () => import('../components/chronicle/StudentDossierDrawer.vue'),
)
const IsometricActivitySkyline = defineAsyncComponent(
  () => import('../components/chronicle/IsometricActivitySkyline.vue'),
)

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['navigate'])
const { isTeacher, isStudent, myStudentId, myAccountNo, myDisplayName, myPositionName } = useCurrentUser(() => props.currentUser)

const VALID_TRACKS = new Set(['ALL', 'ACTIVITY', 'ANNOUNCEMENT', 'POLL', 'FINANCE'])
const VALID_CHART_MODES = new Set(['trend', 'skyline'])

function normalizeTrackParam(raw) {
  const token = String(raw || '').trim().toUpperCase()
  if (!VALID_TRACKS.has(token)) return ''
  if (isStudent.value && token === 'FINANCE') return 'ALL'
  return token
}

function normalizeChartTabParam(raw) {
  const token = String(raw || '').trim().toLowerCase()
  return VALID_CHART_MODES.has(token) ? token : ''
}

const initialUrlState = readUrlParams({ isTeacher: isTeacher.value })
const initialUrlTrack = normalizeTrackParam(initialUrlState.track)
const initialUrlChartTab = normalizeChartTabParam(initialUrlState.tab)

const loading = ref(true)
const errorMsg = ref('')
const overview = ref(null)
const activeTrack = ref(initialUrlTrack || 'ALL')
const sortOrder = ref('desc')
const fullDetail = ref(true)
const chartMode = ref(initialUrlChartTab || 'trend')
const searchQuery = ref('')
const debouncedSearchQuery = ref('')
const rosterQuery = ref('')
const highlightedMonth = ref('')
const searchInputRef = ref(null)
const dossierOpen = ref(false)
const verifyModalOpen = ref(false)
const facultyDrawerOpen = ref(false)
const activeStudentId = ref(null)
const activeStudentSeed = ref(null)
const heroHostRef = ref(null)
const spotlightRef = ref(null)
const honorLeadRef = ref(null)

useDraftingSpotlight(heroHostRef, spotlightRef, { damping: 0.18, activeOpacity: 1 })
usePrecisionTilt(honorLeadRef, { maxDeg: 2.0, perspective: 1100 })

let fetchSeq = 0
let isUnmounted = false
let highlightTimer = null
let pendingMonth = ''

const syncDebouncedSearch = debounce((val) => {
  if (!isUnmounted) debouncedSearchQuery.value = val
}, 140)

watch(searchQuery, (val) => {
  if (!val.trim()) {
    syncDebouncedSearch.cancel()
    debouncedSearchQuery.value = ''
  } else {
    syncDebouncedSearch(val)
  }
})

const ov = computed(() => overview.value || {})
const classInfo = computed(() => ov.value.class_info || {})
const displayClassName = computed(() => formatJointClassName(classInfo.value.class_name))
const displayMajorName = computed(() => formatJointMajorName(classInfo.value.major_name))
const displayDepartment = computed(() => formatJointDepartment(classInfo.value.department_name))
const heroSubtitle = computed(() => {
  const cls = String(displayClassName.value || '').trim()
  const major = String(displayMajorName.value || '').trim()
  const dept = String(displayDepartment.value || '').trim()
  const modeLabel = isStudent.value ? '个人成长档案' : '学期年鉴'
  const normalize = (s) => s.replace(/[\s()（）·]/g, '').toLowerCase()
  const clsNorm = normalize(cls)
  const majorNorm = normalize(major)
  const majorRedundant =
    !majorNorm || (clsNorm && (clsNorm.includes(majorNorm) || majorNorm.includes(clsNorm)))
  const parts = [cls, modeLabel]
  if (!majorRedundant) parts.push(major)
  if (dept) parts.push(dept)
  return parts.filter(Boolean).join(' · ')
})
const monthlyPulse = computed(() => (Array.isArray(ov.value.monthly_pulse) ? ov.value.monthly_pulse : []))
const timelineEvents = computed(() => (Array.isArray(ov.value.timeline_events) ? ov.value.timeline_events : []))
const teachers = computed(() => (Array.isArray(ov.value.governance_roster?.teachers) ? ov.value.governance_roster.teachers : []))

const currentClassId = computed(() => {
  const raw = classInfo.value.class_id ?? authState.activeClassId ?? props.currentUser?.class_id ?? null
  const num = Number(raw)
  return Number.isFinite(num) && num > 0 ? num : null
})

const coreClassTeachers = computed(() => {
  const list = teachers.value
  if (!list.length) return []
  const picked = []
  const counselor = list.find((t) => String(t.role_type || '').toUpperCase() === 'COUNSELOR')
  if (counselor) picked.push(counselor)
  const cid = currentClassId.value
  const headTeacher =
    (cid != null
      ? list.find(
          (t) =>
            String(t.role_type || '').toUpperCase() === 'HEAD_TEACHER' &&
            Number(t.class_id) === cid,
        )
      : null) ||
    list.find((t) => String(t.role_type || '').toUpperCase() === 'HEAD_TEACHER')
  if (headTeacher && !picked.some((item) => Number(item.teacher_id) === Number(headTeacher.teacher_id))) {
    picked.push(headTeacher)
  }
  return picked.slice(0, 2)
})

function formatCoreLeadPrefix(teacher) {
  const rt = String(teacher?.role_type || '').toUpperCase()
  if (rt === 'COUNSELOR') return '专职辅导员'
  if (rt === 'HEAD_TEACHER') return '本班班主任'
  return teacher?.role_label || '指导教师'
}

function formatCoreTeacherTitle(teacher) {
  const prefix = formatCoreLeadPrefix(teacher)
  const raw = String(teacher?.title_name || teacher?.role_label || '').trim()
  return raw && raw !== prefix ? raw : ''
}

const committeeMembers = computed(() => (Array.isArray(ov.value.governance_roster?.committee) ? ov.value.governance_roster.committee : []))
const studentDirectory = computed(() => (Array.isArray(ov.value.student_directory) ? ov.value.student_directory : []))
const featuredHonors = computed(() => (Array.isArray(ov.value.honor_hall?.featured_honors) ? ov.value.honor_hall.featured_honors : []))
const leadHonor = computed(() => featuredHonors.value[0] || null)
const extraHonors = computed(() => featuredHonors.value.slice(1, 4))
const awardWinners = computed(() => (Array.isArray(ov.value.honor_hall?.award_winners) ? ov.value.honor_hall.award_winners.slice(0, 6) : []))

const skylineTimeline = computed(() => {
  const extraByMonth = new Map()
  for (const ev of timelineEvents.value) {
    const mk = String(ev?.month_key || '').match(/^\d{4}-\d{2}/)?.[0] || String(ev?.event_time || '').slice(0, 7)
    if (!mk) continue
    if (!extraByMonth.has(mk)) {
      extraByMonth.set(mk, { activityParticipants: 0, pollVotes: 0, announcementViews: 0 })
    }
    const bucket = extraByMonth.get(mk)
    const trk = String(ev?.track || '').toUpperCase()
    const m = ev?.metrics || {}
    if (trk === 'ACTIVITY') bucket.activityParticipants += Number(m.actual_participants ?? m.current_participants ?? 0)
    else if (trk === 'POLL') bucket.pollVotes += Number(m.votes_cast ?? 0)
    else if (trk === 'ANNOUNCEMENT') bucket.announcementViews += Number(m.view_count ?? 0)
  }
  return monthlyPulse.value.map((item) => {
    const extra = extraByMonth.get(String(item.month_key || ''))
    const base = {
      ...item,
      activity_participants: extra?.activityParticipants ?? 0,
      poll_votes: extra?.pollVotes ?? 0,
      announcement_views: extra?.announcementViews ?? 0,
    }
    if (isStudent.value) {
      return {
        ...base,
        finance_events: 0,
        income_amount: null,
        expense_amount: null,
        closing_balance: null,
      }
    }
    return base
  })
})

const animatedEvents = useCountUp(
  () => Number(ov.value.milestone_kpis?.total_events ?? timelineEvents.value.length ?? 0),
  { duration: 480 },
)
const animatedPersonTimes = useCountUp(
  () => Number(ov.value.milestone_kpis?.total_activity_person_times ?? 0),
  { duration: 520 },
)
const animatedAttendance = useCountUp(
  () => Number(ov.value.milestone_kpis?.avg_attendance_rate || 0),
  { duration: 520, decimals: 2 },
)
const animatedSatisfaction = useCountUp(
  () => Number(ov.value.milestone_kpis?.avg_satisfaction_score || 0),
  { duration: 480, decimals: 1 },
)
const animatedFundBalance = useCountUp(
  () =>
    !isStudent.value && ov.value.milestone_kpis?.fund_current_balance != null
      ? Number(ov.value.milestone_kpis.fund_current_balance)
      : 0,
  { duration: 540, decimals: 2 },
)
const animatedHonorCount = useCountUp(
  () => Number(ov.value.milestone_kpis?.honor_bulletin_count ?? 0),
  { duration: 460 },
)
const animatedVotesCast = useCountUp(
  () => Number(ov.value.milestone_kpis?.total_votes_cast ?? 0),
  { duration: 500 },
)
const animatedPollCount = useCountUp(
  () => Number(ov.value.milestone_kpis?.poll_count ?? 0),
  { duration: 460 },
)

const heroKpis = computed(() => {
  const k = ov.value.milestone_kpis || {}
  const att = Number(k.avg_attendance_rate || 0)
  const sat = Number(k.avg_satisfaction_score || 0)
  const hasVoteCount = k.total_votes_cast !== null && k.total_votes_cast !== undefined
  const totalEventsRaw = k.total_events ?? timelineEvents.value.length ?? 0
  const personTimesRaw = k.total_activity_person_times ?? 0
  const fifthKpi = !isStudent.value
    ? {
        label: '班费结余',
        val: k.fund_current_balance != null ? formatMoney(animatedFundBalance.value) : '—',
        unit: '',
        title: k.fund_current_balance != null ? formatMoney(k.fund_current_balance) : '—',
        cls: 'is-brass',
      }
    : {
        label: '荣誉喜报',
        val: `${animatedHonorCount.value}`,
        unit: '篇',
        title: `${k.honor_bulletin_count ?? 0}篇`,
        cls: 'is-brass',
      }
  const sixthKpi = hasVoteCount
    ? {
        label: '评优投票',
        val: `${animatedVotesCast.value}`,
        unit: '张',
        title: `${k.total_votes_cast}张`,
        cls: 'is-crimson',
      }
    : {
        label: '评优推选项目',
        val: k.poll_count != null && Number(k.poll_count) > 0 ? `${animatedPollCount.value}` : '无记名保护',
        unit: k.poll_count != null && Number(k.poll_count) > 0 ? '项' : '',
        title: k.poll_count != null && Number(k.poll_count) > 0 ? `${k.poll_count}项` : '无记名保护',
        cls: 'is-crimson',
      }
  return [
    { label: '记录大事', val: `${animatedEvents.value}`, unit: '项', title: `${totalEventsRaw}项`, cls: '' },
    { label: '活动参与', val: `${animatedPersonTimes.value}`, unit: '人次', title: `${personTimesRaw}人次`, cls: '' },
    {
      label: '平均出勤',
      val: att ? formatPercent(animatedAttendance.value, 2) : '—',
      unit: '',
      title: att ? formatPercent(att, 2) : '—',
      cls: 'is-jade',
    },
    {
      label: '活动评分',
      val: sat ? `${formatNumber(animatedSatisfaction.value, 1)}/5.0` : '—',
      unit: '',
      title: sat ? `${formatNumber(sat, 1)}/5.0` : '—',
      cls: '',
    },
    fifthKpi,
    sixthKpi,
  ]
})

const trackTabItems = computed(() => {
  const tc = ov.value.track_counts || {}
  const items = [
    { key: 'ALL', label: '全部', count: tc.ALL ?? timelineEvents.value.length },
    { key: 'ACTIVITY', label: '活动', count: tc.ACTIVITY ?? 0 },
    { key: 'ANNOUNCEMENT', label: '公告喜报', count: tc.ANNOUNCEMENT ?? 0 },
    { key: 'POLL', label: '评优', count: tc.POLL ?? 0 },
  ]
  if (!isStudent.value) {
    items.push({ key: 'FINANCE', label: '班费', count: tc.FINANCE ?? 0 })
  }
  return items
})

const baseTrackEvents = computed(() =>
  isStudent.value
    ? timelineEvents.value.filter((ev) => String(ev?.track || '').toUpperCase() !== 'FINANCE')
    : timelineEvents.value,
)

const filteredEvents = computed(() => {
  const kw = debouncedSearchQuery.value.trim().toLowerCase()
  if (!kw) return baseTrackEvents.value
  return baseTrackEvents.value.filter((ev) => {
    const fields = [
      ev.title,
      ev.subtitle,
      ev.excerpt,
      ev.actor_name,
      ev.subtype_label,
      ev.metrics?.location,
      ev.month_key,
    ]
    if (!isStudent.value) fields.push(ev.metrics?.budget_category)
    return fields.filter(Boolean).join(' ').toLowerCase().includes(kw)
  })
})

const filteredStudents = computed(() => {
  const kw = rosterQuery.value.trim().toLowerCase()
  return !kw
    ? studentDirectory.value
    : studentDirectory.value.filter((s) =>
        `${s.real_name || ''} ${s.student_no || ''} ${s.position_name || ''} ${s.mentor_name || ''} ${s.dorm_room || ''}`
          .toLowerCase()
          .includes(kw),
      )
})

const hasAnyFilter = computed(() => activeTrack.value !== 'ALL' || Boolean(debouncedSearchQuery.value.trim()))

const pulseOption = computed(() => {
  const list = monthlyPulse.value
  if (!list.length) return {}
  const showFinance = !isStudent.value && list.some((m) => m.closing_balance != null)
  const months = list.map((m) => String(m.month_key || ''))
  const counts = list.map((m) => Number(m.total_events || 0))
  const balances = list.map((m) => Number(m.closing_balance || 0))
  const yAxes = [
    {
      type: 'value',
      name: '事项数',
      minInterval: 1,
      nameTextStyle: { color: SZU_PALETTE.inkMuted, fontSize: 12 },
      splitLine: { lineStyle: { color: SZU_PALETTE.hairline, type: 'dashed' } },
      axisLabel: { color: SZU_PALETTE.inkSecondary, fontSize: 12, fontFamily: 'JetBrains Mono, monospace' },
    },
  ]
  if (showFinance) {
    yAxes.push({
      type: 'value',
      name: '月末结余',
      splitLine: { show: false },
      nameTextStyle: { color: SZU_PALETTE.szuGold, fontSize: 12 },
      axisLabel: {
        color: SZU_PALETTE.szuGold,
        fontSize: 12,
        fontFamily: 'JetBrains Mono, monospace',
        formatter: (v) => `¥${v}`,
      },
    })
  }
  const series = [
    {
      name: '当月大事',
      type: 'bar',
      barMaxWidth: 26,
      cursor: 'pointer',
      emphasis: { itemStyle: { color: SZU_PALETTE.aiBlueBright } },
      data: counts.map((v, i) => ({
        value: v,
        itemStyle: {
          color: highlightedMonth.value === months[i] ? SZU_PALETTE.szuRed : SZU_PALETTE.aiBlue,
          borderRadius: 0,
        },
      })),
    },
  ]
  if (showFinance) {
    series.push({
      name: '月末结余',
      type: 'line',
      yAxisIndex: 1,
      smooth: 0.14,
      symbol: 'rect',
      symbolSize: 6,
      lineStyle: { color: SZU_PALETTE.szuGoldMetal, width: 2.2 },
      itemStyle: { color: SZU_PALETTE.szuGoldMetal, borderColor: SZU_PALETTE.stageNavy, borderWidth: 1.2 },
      data: balances,
    })
  }
  return {
    backgroundColor: 'transparent',
    animation: !prefersReducedMotion(),
    animationDuration: 300,
    grid: { top: 26, left: 8, right: 12, bottom: 6, containLabel: true },
    tooltip: {
      ...DARK_STAGE_TOOLTIP_BASE,
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.06)' } },
      formatter(params) {
        const i = params?.[0]?.dataIndex ?? 0
        if (!list[i]) return ''
        const titleText = escapeTooltipHtml(list[i].label || months[i])
        const rowStyle = 'display:flex;align-items:baseline;justify-content:space-between;gap:18px;line-height:1.75;font-variant-numeric:tabular-nums'
        const financeLine = showFinance
          ? `<div style="${rowStyle}"><span style="color:${SZU_PALETTE.stageMuted}">月末结余</span><strong style="font-family:'JetBrains Mono',Consolas,monospace;color:${SZU_PALETTE.szuGoldBright};font-weight:600">${escapeTooltipHtml(formatMoney(balances[i]))}</strong></div>`
          : ''
        return (
          `<div style="font-weight:600;color:#F5F4F0;padding-bottom:6px;margin-bottom:6px;border-bottom:1px solid rgba(200,162,106,0.24)">${titleText}</div>` +
          `<div style="${rowStyle}"><span style="color:${SZU_PALETTE.stageMuted}">当月大事</span><strong style="font-family:'JetBrains Mono',Consolas,monospace;color:${SZU_PALETTE.szuRedBright};font-weight:600">${counts[i]} 项</strong></div>` +
          financeLine +
          `<div style="font-size:11px;color:${SZU_PALETTE.aiCyanBright};margin-top:5px">点击柱条跳转到该月章节</div>`
        )
      },
    },
    xAxis: {
      type: 'category',
      data: months,
      axisLine: { lineStyle: { color: SZU_PALETTE.aiBlue, width: 1 } },
      axisTick: { show: false },
      axisLabel: { color: SZU_PALETTE.inkSecondary, fontSize: 12, fontFamily: 'JetBrains Mono, monospace', margin: 8 },
    },
    yAxis: yAxes,
    series,
  }
})

async function loadOverview() {
  const seq = ++fetchSeq
  loading.value = true
  errorMsg.value = ''
  try {
    const reqTrack = isStudent.value && activeTrack.value === 'FINANCE' ? 'ALL' : activeTrack.value
    const params = {
      track: reqTrack,
      order: sortOrder.value,
      include_upcoming: fullDetail.value,
      include_expense_items: fullDetail.value,
    }
    if (isTeacher.value && authState.activeClassId) {
      params.class_id = authState.activeClassId
    }
    const res = await api.get('/chronicle/overview', params)
    if (!isUnmounted && seq === fetchSeq) {
      overview.value = res || {}
      if (pendingMonth) {
        const mk = pendingMonth
        pendingMonth = ''
        await nextTick()
        if (!isUnmounted && seq === fetchSeq) {
          scrollToMonth(mk)
        }
      }
    }
  } catch (err) {
    if (isUnmounted || seq !== fetchSeq) return
    const msg = extractErrorMessage(err, '加载班级年鉴失败，请稍后重试')
    errorMsg.value = msg || '加载班级年鉴失败，请检查网络后重试'
    if (msg) pushToast({ type: 'danger', title: '加载失败', message: msg })
  } finally {
    if (!isUnmounted && seq === fetchSeq) loading.value = false
  }
}

function handleRetryOverview() {
  if (loading.value) return
  loadOverview()
}

function scrollToMonth(monthKey) {
  if (!monthKey || typeof document === 'undefined') return false
  highlightedMonth.value = monthKey
  const performScroll = () => {
    const target = document.getElementById(`chronicle-month-${monthKey}`)
    if (!target) return false
    target.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'start' })
    if (highlightTimer) clearTimeout(highlightTimer)
    highlightTimer = setTimeout(() => { if (!isUnmounted) highlightedMonth.value = '' }, 2600)
    return true
  }
  if (performScroll()) return true
  nextTick(() => { performScroll() })
  return Boolean(document.getElementById(`chronicle-month-${monthKey}`))
}

async function jumpToMonth(monthKey) {
  if (!monthKey) return
  highlightedMonth.value = monthKey
  await nextTick()
  if (scrollToMonth(monthKey)) return
  pendingMonth = monthKey
  if (activeTrack.value !== 'ALL' || !fullDetail.value || searchQuery.value.trim()) {
    searchQuery.value = ''
    debouncedSearchQuery.value = ''
    fullDetail.value = true
    activeTrack.value = 'ALL'
    await nextTick()
    scrollToMonth(monthKey)
  }
}

function handleMonthClick(params) {
  const mk = monthlyPulse.value[params?.dataIndex ?? -1]?.month_key || params?.name
  if (mk) jumpToMonth(mk)
}

const myDirectoryProfile = computed(() => {
  const sid = Number(myStudentId.value || 0)
  const acc = String(myAccountNo.value || '').trim()
  return (
    studentDirectory.value.find(
      (s) => (sid > 0 && Number(s.student_id) === sid) || (acc && String(s.student_no || '').trim() === acc),
    ) || null
  )
})

const resolvedMyStudentId = computed(() => {
  const direct = Number(myStudentId.value || 0)
  if (direct > 0) return direct
  const fromDir = Number(myDirectoryProfile.value?.student_id || 0)
  return fromDir > 0 ? fromDir : null
})

const myMentorTeacherId = computed(() => {
  if (isTeacher.value) return null
  const direct = Number(
    myDirectoryProfile.value?.mentor_teacher_id ?? props.currentUser?.mentor_teacher_id ?? 0,
  )
  if (Number.isFinite(direct) && direct > 0) return direct
  const mentorName = String(
    myDirectoryProfile.value?.mentor_name || props.currentUser?.mentor_name || '',
  ).trim()
  if (mentorName) {
    const matched = teachers.value.find((t) => String(t.real_name || '').trim() === mentorName)
    if (matched && Number(matched.teacher_id) > 0) return Number(matched.teacher_id)
  }
  return null
})

const myPersonalCard = computed(() => {
  const dir = myDirectoryProfile.value || {}
  const rawPos = String(dir.position_name || myPositionName.value || '').trim()
  const pos = rawPos && !['班级成员', '普通学生', '人工智能荣誉班学生'].includes(rawPos) ? rawPos : '学生'
  return {
    student_id: resolvedMyStudentId.value,
    real_name: dir.real_name || myDisplayName.value || '当前学生',
    student_no: dir.student_no || myAccountNo.value || '—',
    position_name: pos,
    mentor_name: dir.mentor_name || props.currentUser?.mentor_name || '',
    activity_points: dir.activity_points ?? null,
    dorm_room: dir.dorm_room || '',
  }
})

function extractStudentId(target) {
  const raw = target && typeof target === 'object' ? (target.student_id ?? target.id) : target
  const sid = Number(raw)
  return Number.isFinite(sid) && sid > 0 ? sid : null
}

function canInspectStudent(target) {
  const sid = extractStudentId(target)
  if (!sid) return false
  if (!isStudent.value) return true
  return Boolean(resolvedMyStudentId.value && sid === Number(resolvedMyStudentId.value))
}

function resetFilters() {
  activeTrack.value = 'ALL'
  searchQuery.value = ''
  debouncedSearchQuery.value = ''
}

function clearSearch() {
  syncDebouncedSearch.cancel()
  searchQuery.value = ''
  debouncedSearchQuery.value = ''
  searchInputRef.value?.focus()
}

usePageSearchShortcut(searchInputRef, {
  enabled: () => !dossierOpen.value && !verifyModalOpen.value && !facultyDrawerOpen.value,
})

function openDossier(target) {
  const sid = extractStudentId(target)
  if (!sid || !canInspectStudent(sid)) return
  activeStudentId.value = sid
  activeStudentSeed.value =
    studentDirectory.value.find((s) => Number(s.student_id) === sid) ||
    (typeof target === 'object' ? target : null)
  dossierOpen.value = true
}

function openMyPersonalDossier() {
  const sid = resolvedMyStudentId.value
  if (!sid) return
  activeStudentId.value = sid
  activeStudentSeed.value = myDirectoryProfile.value || myPersonalCard.value
  dossierOpen.value = true
}

function switchDossierStudent(id) {
  const sid = extractStudentId(id)
  if (!sid || !canInspectStudent(sid)) return
  activeStudentId.value = sid
  activeStudentSeed.value = studentDirectory.value.find((s) => Number(s.student_id) === sid) || null
}

function handleDossierNavigate(tabKey) {
  dossierOpen.value = false
  if (tabKey) emit('navigate', tabKey)
}

function syncChronicleUrlState() {
  const safeTrack = normalizeTrackParam(activeTrack.value) || 'ALL'
  const safeTab = normalizeChartTabParam(chartMode.value) || 'trend'
  syncUrlParams(
    {
      track: safeTrack === 'ALL' ? null : safeTrack,
      tab: safeTab === 'trend' ? null : safeTab,
    },
    { isTeacher: isTeacher.value },
  )
}

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return
  const ctxTrack = normalizeTrackParam(ctx.track)
  if (ctxTrack) activeTrack.value = ctxTrack
  const ctxTab = normalizeChartTabParam(ctx.tab)
  if (ctxTab) chartMode.value = ctxTab
}

if (props.initialContext) {
  applyInitialContext(props.initialContext)
}

watch([activeTrack, chartMode], () => {
  syncChronicleUrlState()
})

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)

watch([activeTrack, sortOrder, fullDetail], () => { loadOverview() })
watch(isStudent, (stu) => {
  if (stu && activeTrack.value === 'FINANCE') activeTrack.value = 'ALL'
})
watch(
  () => authState.activeClassId,
  (nextCid, prevCid) => {
    if (nextCid !== prevCid) {
      overview.value = null
      errorMsg.value = ''
      searchQuery.value = ''
      debouncedSearchQuery.value = ''
      dossierOpen.value = false
      facultyDrawerOpen.value = false
      activeStudentId.value = null
      highlightedMonth.value = ''
      loadOverview()
    }
  },
)
useRoleRefresh(() => props.currentUser, loadOverview, { delay: 80 })

onMounted(() => {
  if (
    (initialUrlState.track && initialUrlState.track !== activeTrack.value) ||
    (initialUrlState.tab && initialUrlState.tab.toLowerCase() !== chartMode.value)
  ) {
    syncChronicleUrlState()
  }
  loadOverview()
})

onBeforeUnmount(() => {
  isUnmounted = true
  fetchSeq += 1
  syncDebouncedSearch.cancel()
  if (highlightTimer) clearTimeout(highlightTimer)
})
</script>

<template>
  <div class="page-stack chronicle-page">
    <section ref="heroHostRef" class="dark-stage stage-curtain stage-reticle hero-stage" aria-label="班级数字年鉴刊头">
      <ArchitecturalGridCanvas :step="54" />
      <div ref="spotlightRef" class="drafting-spotlight" aria-hidden="true" />
      <div class="hero-inner">
        <div class="hero-left">
          <h1 class="display-title hero-title">{{ isStudent ? '个人档案与班级大事记' : '班级数字年鉴' }}</h1>
          <p class="hero-sub">
            {{ heroSubtitle }}
          </p>
          <div v-if="isStudent" class="hero-cta-row">
            <button
              type="button"
              class="hero-cta-btn"
              :disabled="!resolvedMyStudentId"
              @click="openMyPersonalDossier"
            >
              <FileText :size="14" aria-hidden="true" />
              <span>查看我的第二课堂档案与证明 →</span>
            </button>
            <button
              type="button"
              class="hero-cta-btn is-secondary"
              @click="verifyModalOpen = true"
            >
              <ShieldCheck :size="14" aria-hidden="true" />
              <span>核验实践证明</span>
            </button>
          </div>
          <div class="faculty-plaque">
            <div class="plaque-leads">
              <span class="plaque-tag mono-meta">指导教师</span>
              <template v-if="coreClassTeachers.length">
                <span v-for="(t, idx) in coreClassTeachers" :key="t.teacher_id" class="plaque-person">
                  <span v-if="idx > 0" class="plaque-sep" aria-hidden="true">·</span>
                  <span class="plaque-role">{{ formatCoreLeadPrefix(t) }}：</span>
                  <strong>{{ t.real_name }}</strong>
                </span>
              </template>
              <span v-else class="plaque-person">
                <span class="plaque-role">专职辅导员：</span>
                <strong>陆承安</strong>
              </span>
            </div>
            <button
              type="button"
              class="faculty-dir-btn"
              @click="facultyDrawerOpen = true"
            >
              <GraduationCap :size="13" aria-hidden="true" />
              <span>导师档案与联系方式（{{ teachers.length }} 位）→</span>
            </button>
          </div>
        </div>
        <div class="hero-kpi-grid" aria-label="本学期核心统计">
          <div v-for="kpi in heroKpis" :key="kpi.label" class="hero-kpi-cell">
            <span class="kpi-label">{{ kpi.label }}</span>
            <strong
              class="kpi-val hero-kpi-val display-num tabular-nums"
              :class="kpi.cls"
              :title="kpi.title"
            >
              {{ kpi.val }}<small v-if="kpi.unit" class="kpi-unit">{{ kpi.unit }}</small>
            </strong>
          </div>
        </div>
      </div>
    </section>

    <div v-if="errorMsg && overview" class="err-banner" role="alert">
      <span>{{ errorMsg }}</span>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="loading"
        @click="handleRetryOverview"
      >
        <RefreshCw :size="13" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
      </button>
    </div>

    <EmptyState
      v-if="errorMsg && !overview && !loading"
      variant="grid"
      bordered
      code="LOAD FAILED"
      title="班级数字年鉴加载失败"
      :description="errorMsg"
    >
      <template #action>
        <button
          type="button"
          class="ed-btn ed-btn--ink ed-btn--sm"
          :disabled="loading"
          @click="handleRetryOverview"
        >
          <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
          <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
        </button>
      </template>
    </EmptyState>

    <template v-else>
    <section class="pulse-panel" :aria-label="isStudent ? '学期月度大事分布' : '学期月度大事与班费结余'">
      <VernierRule index="01" :label="isStudent ? '学期月度大事分布' : '学期月度大事与班费结余'" meta="点击月份直达下方章节" accent>
        <template #right>
          <div class="pulse-right-bar">
            <span v-if="chartMode === 'trend'" class="pulse-legend mono-meta">
              <span><i class="swatch swatch-ink" />当月大事</span>
              <span v-if="!isStudent"><i class="swatch swatch-brass" />月末结余</span>
            </span>
            <div class="view-switch" role="tablist" aria-label="视图模式切换">
              <button
                type="button"
                role="tab"
                class="view-switch-btn"
                :class="{ 'is-active': chartMode === 'trend' }"
                :aria-selected="chartMode === 'trend'"
                @click="chartMode = 'trend'"
              >
                <BarChart3 :size="13" aria-hidden="true" />
                <span>月度趋势图</span>
              </button>
              <button
                type="button"
                role="tab"
                class="view-switch-btn"
                :class="{ 'is-active': chartMode === 'skyline' }"
                :aria-selected="chartMode === 'skyline'"
                @click="chartMode = 'skyline'"
              >
                <Boxes :size="13" aria-hidden="true" />
                <span>月度大事立体分布</span>
              </button>
            </div>
          </div>
        </template>
      </VernierRule>

      <div class="pulse-chart-box">
        <template v-if="monthlyPulse.length">
          <IsometricActivitySkyline
            v-if="chartMode === 'skyline'"
            :timeline="skylineTimeline"
            :active-month="highlightedMonth"
            :hide-finance="isStudent"
            @select-month="jumpToMonth"
          />
          <EChartCanvas
            v-else
            :option="pulseOption"
            theme="light"
            height="216px"
            :aria-label="isStudent ? '月度大事趋势图' : '月度大事与班费结余趋势图'"
            @chart-click="handleMonthClick"
          />
        </template>
        <SkeletonLoader
          v-else-if="loading"
          variant="kpi-row"
          :count="3"
          label="正在加载月度大事趋势"
        />
        <EmptyState v-else variant="grid" compact title="暂无月度数据" />
      </div>
    </section>

    <section class="filter-bar chronicle-control-bar" aria-label="年鉴筛选与排序">
      <div class="filter-tabs">
        <EditorialTabs v-model="activeTrack" :items="trackTabItems" aria-label="年鉴分类切换" />
      </div>
      <div class="control-tools">
        <div class="search-wrap chronicle-search-wrap">
          <label for="chronicle-search-input" class="sr-only">检索大事记标题、地点或关键词</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="chronicle-search-input"
            ref="searchInputRef"
            v-model="searchQuery"
            name="chronicle_search"
            type="text"
            autocomplete="off"
            aria-keyshortcuts="/"
            class="ed-input search-input chronicle-search-input"
            :class="{ 'has-clear': Boolean(searchQuery) }"
            placeholder="检索大事记标题、地点或关键词 (/)"
            aria-label="检索大事记标题、地点或关键词"
          />
          <button
            v-if="searchQuery"
            type="button"
            class="search-clear-btn mono-meta"
            aria-label="清空关键词"
            @click="clearSearch"
          >
            清空
          </button>
        </div>
        <span v-if="debouncedSearchQuery.trim()" class="search-match-pill mono-meta tabular-nums">
          命中 {{ filteredEvents.length }}/{{ baseTrackEvents.length }}
        </span>
        <button type="button" class="mech-toggle mono-meta" @click="sortOrder = sortOrder === 'desc' ? 'asc' : 'desc'">
          <ArrowUpDown :size="13" aria-hidden="true" />
          <span>{{ sortOrder === 'desc' ? '最新优先' : '从早到晚' }}</span>
        </button>
        <button type="button" class="mech-toggle mono-meta" :class="{ 'is-active': !fullDetail }" @click="fullDetail = !fullDetail">
          <Layers :size="13" aria-hidden="true" />
          <span>{{ fullDetail ? '全部记录' : '仅看大事' }}</span>
        </button>
      </div>
    </section>

    <div class="chronicle-stage">
      <section class="stage-main" aria-label="月度大事时间轴">
        <SkeletonLoader
          v-if="loading && !overview"
          variant="card-grid"
          :count="3"
          label="正在加载班级年鉴大事记…"
        />
        <ChronicleTimelineFeed
          v-else
          :events="filteredEvents"
          :loading="loading"
          :active-month="highlightedMonth"
          :has-filter="hasAnyFilter"
          :search-query="debouncedSearchQuery"
          :can-inspect-any-student="!isStudent"
          :is-student="isStudent"
          :my-student-id="resolvedMyStudentId"
          @select-student="openDossier"
          @navigate="emit('navigate', $event)"
          @reset-filters="resetFilters"
        />
      </section>

      <aside class="curator-rail" aria-label="荣誉榜与班级成员">
        <section class="rail-section">
          <VernierRule index="02" label="荣誉榜" meta="喜报与评优" accent />
          <article
            v-if="leadHonor"
            ref="honorLeadRef"
            class="dark-stage honor-lead-card"
            role="button"
            tabindex="0"
            :aria-label="`查看班级喜报：${leadHonor.title}`"
            @click="emit('navigate', 'announcements')"
            @keydown.enter.self.prevent="emit('navigate', 'announcements')"
            @keydown.space.self.prevent="emit('navigate', 'announcements')"
          >
            <div class="tilt-sheen" aria-hidden="true" />
            <div class="honor-head">
              <span class="honor-stamp mono-meta"><Award :size="12" aria-hidden="true" />班级喜报</span>
              <span class="mono-meta honor-date">{{ formatDate(leadHonor.published_at) }}</span>
            </div>
            <h3 class="honor-title">{{ leadHonor.title }}</h3>
            <p v-if="leadHonor.summary_excerpt" class="honor-excerpt" :title="leadHonor.summary_excerpt">{{ leadHonor.summary_excerpt }}</p>
            <span class="honor-cta mono-meta">查看全文 <ArrowUpRight :size="12" aria-hidden="true" /></span>
          </article>
          <ul v-if="extraHonors.length" class="sub-honor-list">
            <li v-for="h in extraHonors" :key="h.announcement_id">
              <button type="button" class="sub-honor-row" @click="emit('navigate', 'announcements')">
                <span class="sub-honor-title truncate" :title="h.title">{{ h.title }}</span>
                <ArrowUpRight :size="13" class="rail-arrow-ico" aria-hidden="true" />
              </button>
            </li>
          </ul>
          <div v-if="awardWinners.length" class="leader-box">
            <div class="sub-bar">
              <span class="sub-title">{{ isTeacher ? '评优前排' : '评优当选公示' }}</span>
              <span class="mono-meta text-muted">{{ isStudent ? '当选实绩公示' : '点名字看档案' }}</span>
            </div>
            <component
              :is="canInspectStudent(ld) ? 'button' : 'div'"
              v-for="(ld, idx) in awardWinners"
              :key="ld.candidate_id || idx"
              :type="canInspectStudent(ld) ? 'button' : undefined"
              class="leader-row"
              :class="{ 'is-static': !canInspectStudent(ld) }"
              @click="canInspectStudent(ld) && openDossier(ld)"
            >
              <span class="leader-rank mono-meta">{{ ld.vote_rank != null ? `#${ld.vote_rank}` : '当选' }}</span>
              <span class="leader-info">
                <strong class="leader-name" :title="ld.real_name">{{ ld.real_name }}</strong>
                <span
                  class="mono-meta text-muted truncate"
                  :title="`${ld.poll_title}${ld.mentor_name ? ` · 导师：${ld.mentor_name}` : ''}`"
                >{{ ld.poll_title }}{{ ld.mentor_name ? ` · 导师：${ld.mentor_name}` : '' }}</span>
              </span>
              <span class="mono-meta leader-votes">
                <template v-if="ld.vote_count != null">{{ ld.vote_count }} 票</template>
                <template v-else-if="ld.milestone_count">代表性实绩 {{ ld.milestone_count }} 项</template>
                <template v-else>当选公示</template>
              </span>
            </component>
          </div>
        </section>

        <section class="rail-section">
          <VernierRule index="03" label="班委分工" :meta="`${committeeMembers.length} 位班委`" />
          <div class="gov-panel">
            <div v-for="t in coreClassTeachers" :key="t.teacher_id" class="teacher-strip">
              <ShieldCheck :size="14" class="teacher-strip-ico text-brass" aria-hidden="true" />
              <strong class="teacher-strip-name">{{ t.real_name }}</strong>
              <span class="teacher-strip-role mono-meta">{{ formatCoreLeadPrefix(t) }}</span>
              <span
                v-if="formatCoreTeacherTitle(t)"
                class="teacher-strip-title mono-meta text-muted truncate"
                :title="formatCoreTeacherTitle(t)"
              >{{ formatCoreTeacherTitle(t) }}</span>
            </div>
            <button
              v-if="teachers.length > coreClassTeachers.length"
              type="button"
              class="teacher-more-btn mono-meta"
              @click="facultyDrawerOpen = true"
            >
              <span class="teacher-more-label truncate" :title="`导师档案与联系方式（${teachers.length} 位）`">导师档案与联系方式（{{ teachers.length }} 位）</span>
              <ArrowUpRight :size="13" class="rail-arrow-ico" aria-hidden="true" />
            </button>
            <div class="committee-grid">
              <component
                :is="canInspectStudent(cm) ? 'button' : 'div'"
                v-for="cm in committeeMembers"
                :key="cm.committee_id"
                :type="canInspectStudent(cm) ? 'button' : undefined"
                class="committee-cell"
                :class="{ 'is-static': !canInspectStudent(cm) }"
                @click="canInspectStudent(cm) && openDossier(cm)"
              >
                <span class="cm-pos mono-meta" :title="cm.position_name">{{ cm.position_name }}</span>
                <strong class="cm-name" :title="cm.real_name">{{ cm.real_name }}</strong>
              </component>
            </div>
          </div>
        </section>

        <section v-if="isStudent" class="rail-section">
          <VernierRule index="04" label="个人档案" meta="仅本人可见" accent />
          <div class="personal-dossier-card">
            <div class="pd-head">
              <div class="pd-title-row">
                <FileText :size="15" class="pd-icon" aria-hidden="true" />
                <h3 class="pd-title">我的个人成长档案与实践成绩单</h3>
              </div>
              <StatusBadge class="pd-badge" tone="ink" :label="myPersonalCard.position_name" size="sm" />
            </div>
            <div class="pd-meta mono-meta">
              <span>{{ myPersonalCard.real_name }}</span>
              <span>·</span>
              <span>学号 {{ myPersonalCard.student_no }}</span>
              <template v-if="myPersonalCard.mentor_name">
                <span>·</span>
                <span>导师 {{ myPersonalCard.mentor_name }}</span>
              </template>
              <template v-if="myPersonalCard.activity_points !== null">
                <span>·</span>
                <span class="pd-pts">第二课堂 {{ myPersonalCard.activity_points }} 分</span>
              </template>
            </div>
            <p class="pd-desc">
              查阅本人的第二课堂考勤记录、班费缴纳状态、通知回执与请假评优明细，并可打印带防伪核验码的官方实践成绩单。
            </p>
            <button
              type="button"
              class="ed-btn ed-btn--ink pd-open-btn"
              :disabled="!resolvedMyStudentId"
              @click="openMyPersonalDossier"
            >
              <span>查看我的成长档案与成绩单</span>
              <ArrowUpRight :size="14" aria-hidden="true" />
            </button>
          </div>
        </section>

        <section v-else class="rail-section">
          <VernierRule index="04" label="全班同学" :meta="`${filteredStudents.length}/${studentDirectory.length || 60} 人`" />
          <div class="roster-panel">
            <label class="search-wrap roster-search">
              <Users :size="13" class="search-icon roster-search-ico" aria-hidden="true" />
              <input
                v-model="rosterQuery"
                type="search"
                class="ed-input search-input roster-input"
                placeholder="搜姓名、学号、导师或职务…"
                aria-label="搜索班级成员"
              />
            </label>
            <div class="roster-list">
              <button v-for="stu in filteredStudents" :key="stu.student_id" type="button" class="roster-row" @click="openDossier(stu)">
                <span class="stu-no mono-meta">{{ String(stu.student_no || '').slice(-4) }}</span>
                <span class="stu-main">
                  <span class="stu-name" :title="stu.real_name">{{ stu.real_name }}</span>
                  <span v-if="stu.mentor_name" class="stu-mentor mono-meta truncate" :title="`导师 ${stu.mentor_name}`">导师 {{ stu.mentor_name }}</span>
                </span>
                <StatusBadge v-if="stu.position_name && stu.position_name !== '班级成员'" class="stu-pos-badge" tone="ink" :label="stu.position_name" size="sm" />
                <span class="stu-pts mono-meta">{{ stu.activity_points ?? 0 }}分</span>
              </button>
              <p v-if="!filteredStudents.length" class="roster-empty">没有找到对应同学</p>
            </div>
          </div>
        </section>
      </aside>
    </div>
    </template>

    <StudentDossierDrawer
      v-model="dossierOpen"
      :student-id="activeStudentId"
      :seed="activeStudentSeed"
      :allow-switch-student="!isStudent"
      @select-student="switchDossierStudent"
      @navigate="handleDossierNavigate"
    />
    <TranscriptVerifyModal v-model="verifyModalOpen" />
    <FacultyDirectoryDrawer
      v-model="facultyDrawerOpen"
      :teachers="teachers"
      :class-name="displayClassName"
      :current-class-id="currentClassId"
      :my-mentor-teacher-id="myMentorTeacherId"
    />
  </div>
</template>

<style scoped>
.chronicle-page { gap: 24px; }
.hero-stage { position: relative; overflow: hidden; border: 1px solid var(--border-strong); border-top: 2px solid var(--accent); padding: 24px 28px 26px; }
.drafting-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 1;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    440px circle at var(--spot-x, var(--mx, 50%)) var(--spot-y, var(--my, 50%)),
    var(--spotlight-on-dark) 0%,
    var(--spotlight-on-dark-wine) 40%,
    transparent 74%
  );
}
.hero-inner { position: relative; z-index: 2; display: grid; grid-template-columns: minmax(0, 1.16fr) minmax(0, 1fr); gap: 24px; align-items: stretch; }
.hero-left, .pulse-panel, .curator-rail, .rail-section, .roster-list, .leader-info, .stu-main { display: flex; flex-direction: column; min-width: 0; }
.hero-left { justify-content: space-between; gap: 11px; }
.hero-title { font-size: clamp(2rem, 3.2vw, 2.8rem); color: var(--stage-ink); margin: 0; }
.hero-sub { font-size: 13.5px; color: var(--stage-muted); line-height: 1.5; }
.hero-cta-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 2px; }
.hero-cta-btn { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border: 1px solid var(--brass-bright); background-color: var(--brass-bright); color: var(--stage-dark); font-size: 12.5px; font-weight: 700; cursor: pointer; transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.hero-cta-btn:hover:not(:disabled) { background-color: #DEC48F; border-color: #DEC48F; }
.hero-cta-btn:disabled { opacity: 0.55; cursor: not-allowed; }
.hero-cta-btn.is-secondary { background-color: rgba(24, 47, 83, 0.72); border-color: rgba(196, 210, 230, 0.28); color: var(--stage-ink); font-weight: 600; }
.hero-cta-btn.is-secondary:hover:not(:disabled) { background-color: var(--tech-blue); border-color: var(--brass-bright); }

.faculty-plaque { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 14px; padding-top: 12px; border-top: 1px solid var(--stage-hairline); }
.plaque-leads { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; min-width: 0; }
.plaque-tag { padding: 2px 7px; border: 1px solid rgba(207, 175, 112, 0.45); color: var(--brass-bright); font-size: 11.5px; flex-shrink: 0; }
.plaque-person { display: inline-flex; align-items: baseline; gap: 2px; font-size: 13px; color: var(--stage-ink); white-space: nowrap; }
.plaque-sep { color: var(--stage-muted); margin-right: 6px; }
.plaque-role { font-size: 12px; color: var(--stage-muted); }
.faculty-dir-btn { display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border: 1px solid rgba(207, 175, 112, 0.48); background-color: rgba(24, 47, 83, 0.72); color: var(--stage-ink); font-size: 12px; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; cursor: pointer; transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.faculty-dir-btn:hover { background-color: var(--brass-bright); border-color: var(--brass-bright); color: var(--stage-dark); }

.hero-kpi-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background-color: rgba(196, 210, 230, 0.16); border: 1px solid rgba(196, 210, 230, 0.22); }
.hero-kpi-cell {
  background-color: rgba(18, 33, 56, 0.88);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
  transition: background-color 180ms var(--ease-editorial), box-shadow 200ms var(--ease-editorial);
}
.hero-kpi-cell:hover {
  background-color: rgba(24, 47, 83, 0.94);
  box-shadow: inset 0 1px 0 rgba(207, 175, 112, 0.28);
}
.hero-kpi-cell .kpi-label { white-space: nowrap; }
.hero-kpi-val { font-size: clamp(1.05rem, 1.55vw, 1.45rem); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-unit { font-family: var(--font-sans); font-size: 12px; font-weight: 400; color: var(--stage-muted); margin-left: 3px; }

.err-banner { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 14px; border: 1px solid var(--accent); background-color: var(--accent-soft); color: var(--accent); font-size: 13px; }
.pulse-panel { gap: 12px; padding: 18px 20px; border: 1px solid var(--border-strong); background-color: var(--bg-elevated); box-shadow: var(--shadow-xs); }
.pulse-right-bar { display: inline-flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.pulse-legend, .pulse-legend > span { display: inline-flex; align-items: center; gap: 12px; font-size: 11.5px; color: var(--ink-secondary); }
.pulse-legend > span { gap: 5px; }
.swatch { display: inline-block; width: 9px; height: 9px; }
.swatch-ink { background-color: var(--tech-blue); }
.swatch-brass { width: 14px; height: 2px; background-color: var(--brass-bright); }
.pulse-chart-box, .stage-main { width: 100%; min-width: 0; }

.chronicle-control-bar { padding-bottom: 0; }
.control-tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding-bottom: 6px; }
.chronicle-search-input { width: 268px; height: 34px; }
.chronicle-search-input.has-clear { padding-right: 52px; }
.search-clear-btn { position: absolute; right: 5px; height: 24px; padding: 0 7px; border: 1px solid var(--border-strong); background-color: var(--bg-canvas); color: var(--ink-secondary); font-size: 11.5px; line-height: 1; cursor: pointer; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.search-clear-btn:hover { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--stage-ink); }
.search-match-pill { padding: 3px 8px; border: 1px solid var(--tech-blue-border); background-color: var(--tech-blue-soft); color: var(--tech-blue); font-size: 11.5px; font-weight: 600; white-space: nowrap; }
.mech-toggle { height: 34px; padding: 0 11px; display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--border-strong); background-color: var(--bg-elevated); color: var(--ink-primary); font-size: 12px; cursor: pointer; white-space: nowrap; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.mech-toggle:hover, .mech-toggle.is-active { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--stage-ink); }

.chronicle-stage { display: grid; grid-template-columns: minmax(0, 8fr) minmax(0, 4fr); gap: 26px; align-items: start; }
.curator-rail { position: sticky; top: calc(var(--masthead-h, 84px) + 12px); gap: 22px; }
.rail-section { gap: 10px; }

.honor-lead-card { position: relative; overflow: hidden; padding: 18px 18px 15px; border: 1px solid var(--border-strong); cursor: pointer; display: flex; flex-direction: column; gap: 8px; transition: border-color 150ms var(--ease-snap); }
.honor-lead-card:hover { border-color: var(--brass-bright); }
.honor-lead-card:focus-visible { border-color: var(--brass-bright); outline: 2px solid var(--brass-bright); outline-offset: 2px; }
.tilt-sheen {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: var(--tilt-glare-opacity, 0);
  background: radial-gradient(
    240px circle at var(--glare-x, var(--gx, 50%)) var(--glare-y, var(--gy, 50%)),
    rgba(207, 175, 112, 0.2),
    transparent 66%
  );
}
.honor-head, .sub-bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.honor-head, .honor-title, .honor-excerpt, .honor-cta { position: relative; }
.honor-stamp { display: inline-flex; align-items: center; gap: 5px; padding: 2px 7px; background-color: var(--brass-bright); color: var(--stage-dark); font-size: 11.5px; font-weight: 700; }
.honor-date { font-size: 11.5px; color: var(--stage-muted); }
.honor-title { font-family: var(--font-display); font-size: 16.5px; font-weight: 500; line-height: 1.32; color: var(--stage-ink); }
.honor-excerpt { font-size: 12.5px; line-height: 1.55; color: var(--stage-muted); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.honor-cta { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; color: var(--brass-bright); margin-top: 2px; }

.sub-honor-list { list-style: none; margin: 0; padding: 0; border: 1px solid var(--border-default); background-color: var(--bg-elevated); }
.sub-honor-row { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; padding: 9px 12px; font-size: 12.5px; color: var(--ink-primary); border-bottom: 1px solid var(--border-default); cursor: pointer; text-align: left; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.sub-honor-title { flex: 1 1 auto; min-width: 0; }
.rail-arrow-ico { flex-shrink: 0; }
.sub-honor-list li:last-child .sub-honor-row { border-bottom: none; }
.sub-honor-row:hover { background-color: var(--bg-surface); color: var(--accent); }

.leader-box, .gov-panel, .roster-panel { border: 1px solid var(--border-default); background-color: var(--bg-elevated); }
.sub-bar { padding: 8px 12px; border-bottom: 1px solid var(--border-default); background-color: var(--bg-canvas); }
.sub-title { font-size: 12.5px; font-weight: 600; color: var(--ink-primary); }
.leader-row, .roster-row { width: 100%; flex-shrink: 0; display: flex; align-items: center; gap: 9px; min-width: 0; padding: 8px 12px; border-bottom: 1px solid var(--border-default); text-align: left; cursor: pointer; transition: background-color 140ms var(--ease-snap); }
.leader-row:last-child, .roster-row:last-child { border-bottom: none; }
.leader-row:not(.is-static):hover, .roster-row:hover { background-color: var(--bg-surface); }
.leader-row.is-static { cursor: default; }
.leader-rank { min-width: 28px; font-size: 11.5px; font-weight: 700; color: var(--accent); flex-shrink: 0; white-space: nowrap; }
.leader-info { flex: 1; gap: 1px; }
.leader-name { font-size: 13px; color: var(--ink-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.leader-votes { font-size: 11.5px; font-weight: 600; color: var(--ink-primary); flex-shrink: 0; white-space: nowrap; }

.teacher-strip { display: flex; align-items: center; gap: 8px; min-width: 0; padding: 10px 12px; border-bottom: 1px solid var(--border-default); background-color: var(--bg-canvas); font-size: 13px; }
.teacher-strip-ico { flex-shrink: 0; }
.teacher-strip-name { color: var(--ink-primary); font-weight: 700; white-space: nowrap; flex-shrink: 0; }
.teacher-strip-role { padding: 1px 6px; border: 1px solid var(--border-default); background-color: var(--bg-elevated); color: var(--ink-secondary); font-size: 11.5px; line-height: 1.4; white-space: nowrap; flex-shrink: 0; }
.teacher-strip-title { flex: 1 1 0; min-width: 0; font-size: 12px; }
.teacher-more-btn { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; padding: 8px 12px; border-bottom: 1px solid var(--border-default); background-color: var(--bg-elevated); color: var(--tech-blue); font-size: 12px; font-weight: 600; font-variant-numeric: tabular-nums; cursor: pointer; text-align: left; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.teacher-more-label { flex: 1 1 auto; min-width: 0; }
.teacher-more-btn:hover { background-color: var(--tech-blue-soft); color: var(--accent); }

.committee-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; background-color: var(--border-default); }
.committee-cell { background-color: var(--bg-elevated); padding: 10px 12px; display: flex; flex-direction: column; gap: 2px; min-width: 0; text-align: left; cursor: pointer; transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap); }
.committee-cell:not(.is-static):hover, .committee-cell:not(.is-static):hover .cm-pos, .committee-cell:not(.is-static):hover .cm-name { background-color: var(--ink-primary); color: var(--stage-ink); }
.committee-cell.is-static { cursor: default; }
.cm-pos { font-size: 12px; color: var(--ink-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cm-name { font-size: 13.5px; color: var(--ink-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.personal-dossier-card { border: 1px solid var(--border-strong); border-top: 2px solid var(--accent); background-color: var(--bg-elevated); padding: 15px 16px; display: flex; flex-direction: column; gap: 10px; }
.pd-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.pd-title-row { display: inline-flex; align-items: center; gap: 7px; flex: 1 1 auto; min-width: 0; }
.pd-badge { flex-shrink: 0; }
.pd-icon { color: var(--accent); flex-shrink: 0; }
.pd-title { margin: 0; font-size: 14px; font-weight: 700; color: var(--ink-primary); line-height: 1.35; }
.pd-meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 12px; color: var(--ink-secondary); }
.pd-meta > span { white-space: nowrap; }
.pd-pts { color: var(--jade); font-weight: 600; }
.pd-desc { margin: 0; font-size: 12.5px; line-height: 1.56; color: var(--ink-secondary); }
.pd-open-btn { width: 100%; justify-content: center; gap: 6px; }

.roster-search { padding: 8px; border-bottom: 1px solid var(--border-default); background-color: var(--bg-canvas); }
.roster-search-ico { left: 18px; }
.roster-input { width: 100%; height: 32px; padding-left: 32px; font-size: 12.5px; }
.roster-list { max-height: 340px; overflow-y: auto; }
.stu-no { width: 36px; font-size: 11.5px; color: var(--ink-muted); flex-shrink: 0; white-space: nowrap; }
.stu-main { flex: 1; gap: 1px; }
.stu-name { font-size: 13px; font-weight: 600; color: var(--ink-primary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stu-mentor { font-size: 11.5px; color: var(--ink-muted); }
.stu-pos-badge { flex-shrink: 0; }
.stu-pts { font-size: 12px; font-weight: 600; color: var(--ink-secondary); flex-shrink: 0; white-space: nowrap; }
.roster-empty { padding: 18px 12px; text-align: center; font-size: 12.5px; color: var(--ink-muted); }

@media (max-width: 1280px) {
  .hero-kpi-cell { padding: 12px 13px; }
}
@media (max-width: 1080px) {
  .hero-inner, .chronicle-stage { grid-template-columns: minmax(0, 1fr); }
  .curator-rail { position: static; }
}
@media (max-width: 640px) {
  .hero-stage { padding: 20px 16px; }
  .pulse-panel { padding: 14px; }
  .hero-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .chronicle-search-wrap, .chronicle-search-input, .control-tools { width: 100%; }
}
@media (prefers-reduced-motion: reduce) {
  .drafting-spotlight, .tilt-sheen { display: none; }
  .hero-kpi-cell, .hero-cta-btn, .faculty-dir-btn, .teacher-more-btn, .mech-toggle, .search-clear-btn, .honor-lead-card, .sub-honor-row, .leader-row, .committee-cell, .roster-row { transition: none; }
}
</style>
