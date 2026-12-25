<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import {
  Calendar,
  CalendarPlus,
  Clock,
  MapPin,
  ArrowRight,
  RotateCcw,
  LayoutGrid,
  List,
} from 'lucide-vue-next'
import api, { pushToast } from '../../api/client'
import { getCappedStaggerMs, useRoleRefresh } from '../../composables/useMotion'
import { cleanBookTitle, toIsoDate } from '../../utils/format'
import { downloadActivityIcs } from '../../utils/icsCalendar'
import './workbench-shared.css'

const props = defineProps({
  overview: { type: Object, default: () => ({}) },
  userRole: { type: String, default: 'STUDENT' },
})

const emit = defineEmits(['navigate'])

const SZU_FALL_WEEK1_MONDAY_UTC = Date.UTC(2026, 7, 31)
const SZU_WINTER_VACATION_UTC = Date.UTC(2027, 0, 25)
const DAY_MS = 86400000
const AGENDA_DEFAULT_LIMIT = 6

const MONTH_OPTIONS = [
  { key: '2026-11', year: 2026, month: 11, label: '11月' },
  { key: '2026-12', year: 2026, month: 12, label: '12月' },
  { key: '2027-01', year: 2027, month: 1, label: '2027年1月' },
]

const WEEKDAY_HEADERS = ['一', '二', '三', '四', '五', '六', '日']
const CN_WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

const FILTER_TABS = [
  { key: 'ALL', label: '全部日程' },
  { key: 'MEETING', label: '班会与团日' },
  { key: 'ACTIVITY', label: '班级活动' },
  { key: 'ACADEMIC', label: '深大校历' },
]

const SZU_KEY_MILESTONES = [
  { key: 'ms-mentor-lunch', title: '导师盒饭交流会', dateText: '11.25', monthKey: '2026-11', dateKey: '2026-11-25' },
  { key: 'ms-cet', title: '四六级笔试', dateText: '12.12', monthKey: '2026-12', dateKey: '2026-12-12' },
  { key: 'ms-classmeet', title: '致真楼主题班会', dateText: '12.18', monthKey: '2026-12', dateKey: '2026-12-18' },
  { key: 'ms-study-night', title: '同伴互助串讲夜', dateText: '12.24', monthKey: '2026-12', dateKey: '2026-12-24' },
  { key: 'ms-exam', title: '期末考试周', dateText: '01.04–01.15', monthKey: '2027-01', dateKey: '2027-01-04' },
  { key: 'ms-vacation', title: '寒假开始', dateText: '01.25', monthKey: '2027-01', dateKey: '2027-01-25' },
]

const SZU_STATIC_EVENTS = [
  {
    id: 'szu-meet-1113',
    group: 'MEETING',
    tagLabel: '主题班会',
    tone: 'wine',
    title: '人工智能（IEEE荣誉班）期中学情复盘与科创赛事班会',
    startDate: '2026-11-13',
    endDate: '2026-11-13',
    startTime: '2026-11-13T16:30:00',
    endTime: '2026-11-13T18:00:00',
    timeDisplay: '16:30–18:00',
    location: '沧海校区致真楼10楼 1006会议室',
    note: '辅导员陆承安主持 · 期中学习复盘与科创赛事组队指引',
  },
  {
    id: 'szu-meet-1120',
    group: 'MEETING',
    tagLabel: '宿舍走访',
    tone: 'wine',
    title: '沧海社区冬季宿舍用电安全班委走访',
    startDate: '2026-11-20',
    endDate: '2026-11-20',
    startTime: '2026-11-20T18:30:00',
    endTime: '2026-11-20T20:30:00',
    timeDisplay: '18:30–20:30',
    location: '沧海校区学生宿舍楼栋（各寝室逐一走访）',
    note: '生活委员与安全联络员联合开展冬季宿舍排插与违规电器排查提醒',
  },
  {
    id: 'szu-meet-1125',
    group: 'MEETING',
    tagLabel: '导师交流',
    tone: 'wine',
    title: '周三午间本班导师盒饭交流会（致真楼1015）',
    startDate: '2026-11-25',
    endDate: '2026-11-25',
    startTime: '2026-11-25T12:15:00',
    endTime: '2026-11-25T13:30:00',
    timeDisplay: '12:15–13:30',
    location: '沧海校区致真楼 1015 研讨室',
    note: '本班本科生导师与同学面对面聊实验室课题方向与日常选课困惑',
  },
  {
    id: 'szu-acad-1212',
    group: 'ACADEMIC',
    tagLabel: '全国统考',
    tone: 'brass',
    title: '全国大学英语四六级笔试（CET-4 / CET-6）',
    startDate: '2026-12-12',
    endDate: '2026-12-12',
    startTime: '2026-12-12T09:00:00',
    endTime: '2026-12-12T17:25:00',
    timeDisplay: '09:00–17:25',
    location: '沧海校区汇智楼南馆 / 致信楼标准化考场',
    note: '请携带准考证、身份证、学生证及调频耳机提前 30 分钟入场',
  },
  {
    id: 'szu-meet-1218',
    group: 'MEETING',
    tagLabel: '主题班会',
    tone: 'wine',
    title: '人工智能（IEEE荣誉班）期末学风建设主题班会',
    startDate: '2026-12-18',
    endDate: '2026-12-18',
    startTime: '2026-12-18T16:30:00',
    endTime: '2026-12-18T18:00:00',
    timeDisplay: '16:30–18:00',
    location: '沧海校区致真楼 801 会议室',
    note: '辅导员陆承安主持 · 期末考场纪律提醒并签署诚信应考承诺书',
  },
  {
    id: 'szu-meet-1224',
    group: 'MEETING',
    tagLabel: '学风互助',
    tone: 'wine',
    title: '期末核心课班级同伴互助串讲夜',
    startDate: '2026-12-24',
    endDate: '2026-12-24',
    startTime: '2026-12-24T19:00:00',
    endTime: '2026-12-24T21:30:00',
    timeDisplay: '19:00–21:30',
    location: '沧海校区致真楼 1006 研讨室',
    note: '学习委员组织数理基础与算法核心课重难点串讲与往年习题答疑',
  },
  {
    id: 'szu-acad-0101',
    group: 'ACADEMIC',
    tagLabel: '法定节假',
    tone: 'brass',
    title: '元旦法定节假日休假',
    startDate: '2027-01-01',
    endDate: '2027-01-01',
    startTime: '2027-01-01T08:30:00',
    endTime: '2027-01-01T21:30:00',
    timeDisplay: '全天休假',
    location: '深圳大学粤海 / 沧海校区',
    note: '全校停课休假，留校同学遵守宿舍安全管理',
  },
  {
    id: 'szu-acad-0104',
    group: 'ACADEMIC',
    tagLabel: '期末考周',
    tone: 'brass',
    title: '深圳大学本科生期末集中考试周（第19–20周）',
    startDate: '2027-01-04',
    endDate: '2027-01-15',
    startTime: '2027-01-04T09:00:00',
    endTime: '2027-01-15T17:00:00',
    timeDisplay: '01.04–01.15',
    location: '深圳大学教务部排考考场（凭校园卡与学生证）',
    note: '具体科目考场与座位号请以学校系统个人考表为准',
  },
  {
    id: 'szu-meet-0116',
    group: 'MEETING',
    tagLabel: '主题班会',
    tone: 'wine',
    title: '寒假留校科研安全教育暨学期班务总结班会',
    startDate: '2027-01-16',
    endDate: '2027-01-16',
    startTime: '2027-01-16T15:00:00',
    endTime: '2027-01-16T16:20:00',
    timeDisplay: '15:00–16:20',
    location: '沧海校区致真楼10楼 1006会议室',
    note: '寒假返乡离校登记与留校科研实验室安全报备',
  },
  {
    id: 'szu-acad-0125',
    group: 'ACADEMIC',
    tagLabel: '深大校历',
    tone: 'brass',
    title: '深圳大学寒假正式开始',
    startDate: '2027-01-25',
    endDate: '2027-01-25',
    startTime: '2027-01-25T08:30:00',
    endTime: '2027-01-25T18:00:00',
    timeDisplay: '01.25 起放假',
    location: '深圳大学粤海 / 沧海校区',
    note: '离宿同学请确认切断电源、锁好门窗',
  },
]

const pad2 = (n) => String(n).padStart(2, '0')
const toDateKey = (y, m, d) => `${y}-${pad2(m)}-${pad2(d)}`
const todayKey = toIsoDate(new Date())

function resolveDefaultMonthKey() {
  const key = todayKey.slice(0, 7)
  return MONTH_OPTIONS.some((m) => m.key === key) ? key : '2026-12'
}

const activeMonthKey = ref(resolveDefaultMonthKey())
const monthTransitionName = ref('sc-month-next')
const selectedDate = ref('')
const monthScopeOnly = ref(false)
const activeFilter = ref('ALL')
const viewMode = ref('split')
const isListLayout = ref(false)
const showAllAgenda = ref(false)
const liveActivities = ref([])
let fetchSeq = 0

function parseDateParts(dateStr) {
  const m = String(dateStr || '').trim().match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
  if (!m) return null
  const y = Number(m[1])
  const mo = Number(m[2])
  const d = Number(m[3])
  return y && mo >= 1 && mo <= 12 && d >= 1 && d <= 31 ? { y, m: mo, d } : null
}

function getSzuTeachingWeek(y, m, d) {
  const targetUtc = Date.UTC(y, m - 1, d)
  if (targetUtc >= SZU_WINTER_VACATION_UTC) return { weekNum: 22, label: '寒假' }
  const diffDays = Math.floor((targetUtc - SZU_FALL_WEEK1_MONDAY_UTC) / DAY_MS)
  if (diffDays < 0) return { weekNum: 0, label: '开学前' }
  const weekNum = Math.floor(diffDays / 7) + 1
  return weekNum <= 21 ? { weekNum, label: `第${weekNum}周` } : { weekNum: 22, label: '寒假' }
}

function getTeachingWeekByDateKey(dateKey) {
  const parts = parseDateParts(dateKey)
  return parts ? getSzuTeachingWeek(parts.y, parts.m, parts.d) : { weekNum: 0, label: '本学期' }
}

function buildDateSquareMeta(startDate, endDate) {
  const sp = parseDateParts(startDate)
  if (!sp) return { mdText: '--.--', subText: '待定', weekText: '' }
  const mdText = `${pad2(sp.m)}.${pad2(sp.d)}`
  const sw = getSzuTeachingWeek(sp.y, sp.m, sp.d)
  const ep = endDate && endDate !== startDate ? parseDateParts(endDate) : null
  if (ep) return { mdText, subText: `至${pad2(ep.m)}.${pad2(ep.d)}`, weekText: sw.label }
  const dow = new Date(Date.UTC(sp.y, sp.m - 1, sp.d)).getUTCDay()
  return { mdText, subText: CN_WEEKDAYS[dow] || sw.label, weekText: sw.label }
}

function shortActivityCategory(rawName) {
  const labels = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']
  return labels.find((item) => String(rawName || '').includes(item)) || '班级活动'
}

function formatDbActivityTime(startRaw, endRaw) {
  const s = String(startRaw || '').replace('T', ' ').trim()
  const e = String(endRaw || '').replace('T', ' ').trim()
  if (!s) return '时间待定'
  const sTime = s.length >= 16 ? s.slice(11, 16) : ''
  const eTime = e.length >= 16 ? e.slice(11, 16) : ''
  if (s.slice(0, 10) === e.slice(0, 10) && sTime && eTime) return `${sTime}–${eTime}`
  return sTime || s.slice(5, 10)
}

async function fetchLiveActivities() {
  const seq = ++fetchSeq
  try {
    const res = await api.get('/activities')
    if (seq !== fetchSeq) return
    liveActivities.value = Array.isArray(res)
      ? res
      : Array.isArray(res?.activities)
        ? res.activities
        : []
  } catch {}
}

const mergedDbActivities = computed(() => {
  const fromApi = Array.isArray(liveActivities.value) ? liveActivities.value : []
  const fromOverview = Array.isArray(props.overview?.activity_stats?.spotlight_activities)
    ? props.overview.activity_stats.spotlight_activities
    : []
  const source = fromApi.length > 0 ? fromApi : fromOverview
  const seen = new Set()
  const result = []

  for (const act of source) {
    if (!act?.title) continue
    const idKey = act.activity_id != null ? String(act.activity_id) : act.title
    if (seen.has(idKey)) continue
    seen.add(idKey)

    const rawStart = String(act.start_time || '').trim()
    const sp = parseDateParts(rawStart)
    if (!sp) continue
    const startDate = toDateKey(sp.y, sp.m, sp.d)

    const rawEnd = String(act.end_time || rawStart).trim()
    const ep = parseDateParts(rawEnd) || sp
    const endDate = toDateKey(ep.y, ep.m, ep.d)

    const status = String(act.activity_status || '').toUpperCase()
    const statusText = status === 'OPEN' ? '开放报名' : status === 'FULL' ? '名额已满' : '已结束'

    result.push({
      id: `db-act-${idKey}`,
      activityId: act.activity_id,
      group: 'ACTIVITY',
      tagLabel: shortActivityCategory(act.category_name),
      tone: 'navy',
      title: String(act.title).trim(),
      startDate,
      endDate: endDate >= startDate ? endDate : startDate,
      startTime: rawStart,
      endTime: rawEnd || rawStart,
      timeDisplay: formatDbActivityTime(rawStart, rawEnd),
      location: String(act.location || '深圳大学沧海校区').trim(),
      note: act.subtitle ? String(act.subtitle).trim() : statusText,
      status,
      rawActivity: act,
    })
  }
  return result
})

function getAgendaPriorityTier(item) {
  if (item.endDate >= todayKey) return 0
  if (item.status === 'OPEN') return 1
  if (item.endDate >= '2026-11-01') return 2
  return 3
}

const allScheduleItems = computed(() =>
  [...SZU_STATIC_EVENTS, ...mergedDbActivities.value]
    .map((item) => {
      const sq = buildDateSquareMeta(item.startDate, item.endDate)
      return {
        ...item,
        mdText: sq.mdText,
        subText: sq.subText,
        weekText: sq.weekText,
        sortTimestamp: String(item.startTime || item.startDate).replace('T', ' '),
      }
    })
    .sort((a, b) => {
      const tierDiff = getAgendaPriorityTier(a) - getAgendaPriorityTier(b)
      return tierDiff !== 0 ? tierDiff : a.sortTimestamp.localeCompare(b.sortTimestamp, 'en')
    }),
)

const dateMarkersMap = computed(() => {
  const map = new Map()
  for (const ev of allScheduleItems.value) {
    const sp = parseDateParts(ev.startDate)
    const ep = parseDateParts(ev.endDate)
    if (!sp) continue
    const startUtc = Date.UTC(sp.y, sp.m - 1, sp.d)
    const endUtc = ep ? Date.UTC(ep.y, ep.m - 1, ep.d) : startUtc
    const spanDays = Math.min(25, Math.max(0, Math.round((endUtc - startUtc) / DAY_MS)))
    for (let offset = 0; offset <= spanDays; offset += 1) {
      const dt = new Date(startUtc + offset * DAY_MS)
      const key = toDateKey(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate())
      if (!map.has(key)) {
        map.set(key, { meeting: false, activity: false, academic: false, count: 0 })
      }
      const entry = map.get(key)
      if (ev.group === 'MEETING') entry.meeting = true
      else if (ev.group === 'ACTIVITY') entry.activity = true
      else if (ev.group === 'ACADEMIC') entry.academic = true
      entry.count += 1
    }
  }
  return map
})

const currentMonthOption = computed(
  () => MONTH_OPTIONS.find((m) => m.key === activeMonthKey.value) || MONTH_OPTIONS[1],
)

const TOTAL_TEACHING_WEEKS = 21

const semesterProgress = computed(() => {
  const info = getTeachingWeekByDateKey(todayKey)
  if (info.weekNum <= 0) {
    return { label: '开学前', ratioText: `0/${TOTAL_TEACHING_WEEKS} 周`, pct: 0 }
  }
  if (info.weekNum > TOTAL_TEACHING_WEEKS) {
    return {
      label: '寒假阶段',
      ratioText: `${TOTAL_TEACHING_WEEKS}/${TOTAL_TEACHING_WEEKS} 周`,
      pct: 100,
    }
  }
  const pct = Math.min(100, Math.max(0, Math.round((info.weekNum / TOTAL_TEACHING_WEEKS) * 100)))
  return {
    label: `2026秋 · ${info.label}`,
    ratioText: `${info.weekNum}/${TOTAL_TEACHING_WEEKS} 周`,
    pct,
  }
})

const activeMonthSummary = computed(() => {
  const start = `${activeMonthKey.value}-01`
  const end = `${activeMonthKey.value}-31`
  const items = allScheduleItems.value.filter((i) => i.startDate <= end && i.endDate >= start)
  let activityCount = 0
  for (const item of items) {
    if (item.group === 'ACTIVITY') activityCount += 1
  }
  return {
    total: items.length,
    activityCount,
  }
})

const calendarWeeks = computed(() => {
  const { year, month } = currentMonthOption.value
  const firstDayUtc = Date.UTC(year, month - 1, 1)
  const firstDowMonday = (new Date(firstDayUtc).getUTCDay() + 6) % 7
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate()
  const rowCount = Math.ceil((firstDowMonday + daysInMonth) / 7)
  const gridStartUtc = firstDayUtc - firstDowMonday * DAY_MS

  const rows = []
  for (let r = 0; r < rowCount; r += 1) {
    const rowMondayUtc = gridStartUtc + r * 7 * DAY_MS
    const monDt = new Date(rowMondayUtc)
    const weekInfo = getSzuTeachingWeek(
      monDt.getUTCFullYear(),
      monDt.getUTCMonth() + 1,
      monDt.getUTCDate(),
    )

    const days = []
    for (let c = 0; c < 7; c += 1) {
      const dt = new Date(rowMondayUtc + c * DAY_MS)
      const y = dt.getUTCFullYear()
      const m = dt.getUTCMonth() + 1
      const d = dt.getUTCDate()
      const dateKey = toDateKey(y, m, d)
      const markers = dateMarkersMap.value.get(dateKey) || null
      const dayWeekLabel = getSzuTeachingWeek(y, m, d).label
      days.push({
        dateKey,
        monthKey: `${y}-${pad2(m)}`,
        dayNum: d,
        isCurrentMonth: y === year && m === month,
        isToday: dateKey === todayKey,
        isWeekend: c >= 5,
        markers,
        tooltipText: `${dateKey} · ${dayWeekLabel}${markers ? ` · ${markers.count} 项日程` : ''}`,
      })
    }

    rows.push({
      rowKey: `${currentMonthOption.value.key}-w-${r}`,
      weekLabel: weekInfo.label,
      isVacation: weekInfo.label === '寒假',
      days,
    })
  }
  return rows
})

const scopedItemsBeforeTab = computed(() => {
  const list = allScheduleItems.value
  if (selectedDate.value) {
    return list.filter((i) => i.startDate <= selectedDate.value && i.endDate >= selectedDate.value)
  }
  if (monthScopeOnly.value) {
    const start = `${activeMonthKey.value}-01`
    const end = `${activeMonthKey.value}-31`
    return list.filter((i) => i.startDate <= end && i.endDate >= start)
  }
  return list
})

const tabCounts = computed(() => {
  const base = scopedItemsBeforeTab.value
  let meeting = 0
  let activity = 0
  let academic = 0
  for (const item of base) {
    if (item.group === 'MEETING') meeting += 1
    else if (item.group === 'ACTIVITY') activity += 1
    else if (item.group === 'ACADEMIC') academic += 1
  }
  return { ALL: base.length, MEETING: meeting, ACTIVITY: activity, ACADEMIC: academic }
})

const filteredAgendaItems = computed(() => {
  const base = scopedItemsBeforeTab.value
  return activeFilter.value === 'ALL' ? base : base.filter((i) => i.group === activeFilter.value)
})

const visibleAgendaItems = computed(() =>
  selectedDate.value || showAllAgenda.value
    ? filteredAgendaItems.value
    : filteredAgendaItems.value.slice(0, AGENDA_DEFAULT_LIMIT),
)

const selectedDateSummary = computed(() => {
  if (!selectedDate.value) return ''
  const parts = parseDateParts(selectedDate.value)
  if (!parts) return selectedDate.value
  const wk = getSzuTeachingWeek(parts.y, parts.m, parts.d)
  return `${pad2(parts.m)}月${pad2(parts.d)}日（${wk.label}）`
})

const agendaTransitionKey = computed(
  () =>
    `${viewMode.value}-${activeFilter.value}-${selectedDate.value || (monthScopeOnly.value ? activeMonthKey.value : 'all')}`,
)

watch(activeMonthKey, (nextKey, prevKey) => {
  const nextIdx = MONTH_OPTIONS.findIndex((m) => m.key === nextKey)
  const prevIdx = MONTH_OPTIONS.findIndex((m) => m.key === prevKey)
  monthTransitionName.value = nextIdx < prevIdx ? 'sc-month-prev' : 'sc-month-next'
})

watch(viewMode, (nextMode) => {
  if (nextMode === 'split') {
    isListLayout.value = false
  }
})

watch([activeFilter, monthScopeOnly, activeMonthKey], () => {
  showAllAgenda.value = false
})

function handleLeftPaneBeforeEnter() {
  isListLayout.value = false
}

function handleLeftPaneAfterLeave() {
  if (viewMode.value === 'list') {
    isListLayout.value = true
  }
}

function selectMonth(monthKey) {
  activeMonthKey.value = monthKey
  showAllAgenda.value = false
  if (selectedDate.value && !selectedDate.value.startsWith(monthKey)) {
    selectedDate.value = ''
  }
}

function handleDayClick(cell) {
  if (!cell) return
  if (!cell.isCurrentMonth && MONTH_OPTIONS.some((m) => m.key === cell.monthKey)) {
    activeMonthKey.value = cell.monthKey
  }
  selectedDate.value = selectedDate.value === cell.dateKey ? '' : cell.dateKey
}

function selectFullSemesterScope() {
  selectedDate.value = ''
  monthScopeOnly.value = false
  showAllAgenda.value = false
}

function showCurrentMonthAll() {
  selectedDate.value = ''
  monthScopeOnly.value = true
  showAllAgenda.value = false
}

function showFullSemesterAll() {
  selectedDate.value = ''
  monthScopeOnly.value = false
  activeFilter.value = 'ALL'
  showAllAgenda.value = false
}

function jumpToMilestone(ms) {
  if (ms.monthKey) activeMonthKey.value = ms.monthKey
  selectedDate.value = ms.dateKey || ''
}

function getAgendaStaggerStyle(index) {
  return {
    '--stagger-i': index,
    animationDelay: `${getCappedStaggerMs(index, 32, 280)}ms`,
  }
}

function handleExportIcs(item) {
  const payload = item.rawActivity || {
    activity_id: item.id,
    title: `【${item.tagLabel}】${item.title}`,
    subtitle: `${item.mdText} · ${item.weekText}`,
    description: item.note || `${item.tagLabel} · ${item.location}`,
    location: item.location,
    start_time: item.startTime,
    end_time: item.endTime,
  }
  const res = downloadActivityIcs(payload)
  if (res.ok) {
    pushToast({
      type: 'success',
      title: '已导出日历日程',
      message: `已生成《${cleanBookTitle(item.title)}》标准 .ics 日历文件`,
    })
  } else {
    pushToast({
      type: 'danger',
      title: '日历导出未完成',
      message: res.error || '请稍后重试',
    })
  }
}

useRoleRefresh(() => props.userRole, fetchLiveActivities, { delay: 100 })
onMounted(fetchLiveActivities)
</script>

<template>
  <section
    id="class-schedule-calendar"
    class="sc-stage"
    :class="{ 'is-list-only': isListLayout }"
    aria-label="班级日程与深圳大学校历"
  >
    <Transition
      name="sc-pane-reveal"
      @before-enter="handleLeftPaneBeforeEnter"
      @after-leave="handleLeftPaneAfterLeave"
    >
      <div v-if="viewMode === 'split'" class="sc-left-pane">
      <header class="sc-pane-head is-wine">
        <div class="sc-head-top">
          <div class="sc-title-stack">
            <h3 class="sc-pane-title">深圳大学学期校历 · 2026秋</h3>
            <span class="sc-pane-sub">教学周次与学期节点一览</span>
          </div>
          <button
            v-if="selectedDate"
            type="button"
            class="sc-reset-pill"
            @click="showCurrentMonthAll"
          >
            <RotateCcw :size="12" aria-hidden="true" />
            <span>当月全部</span>
          </button>
        </div>

        <div class="wb-seg-group sc-month-grid" role="tablist" aria-label="切换学期月份">
          <button
            v-for="m in MONTH_OPTIONS"
            :key="m.key"
            type="button"
            role="tab"
            class="wb-seg-btn sc-month-btn"
            :class="{ 'is-active': activeMonthKey === m.key }"
            :aria-selected="activeMonthKey === m.key"
            @click="selectMonth(m.key)"
          >
            {{ m.label }}
          </button>
        </div>
      </header>

      <div class="sc-left-body">
        <div class="sc-legend-bar">
          <span class="sc-legend-item">
            <i class="sc-dot is-meeting" aria-hidden="true" />
            <span>班会 / 团日</span>
          </span>
          <span class="sc-legend-item">
            <i class="sc-dot is-activity" aria-hidden="true" />
            <span>班级活动</span>
          </span>
          <span class="sc-legend-item">
            <i class="sc-dot is-academic" aria-hidden="true" />
            <span>深大校历</span>
          </span>
          <span class="sc-legend-item sc-legend-today">
            <i class="sc-today-swatch" aria-hidden="true" />
            <span>当天</span>
          </span>
        </div>

        <div class="sc-cal-grid-wrap">
          <div class="sc-cal-head" role="row">
            <span class="sc-cal-wk-head">周次</span>
            <span
              v-for="(wd, idx) in WEEKDAY_HEADERS"
              :key="wd"
              class="sc-cal-wd-head"
              :class="{ 'is-weekend': idx >= 5 }"
            >
              {{ wd }}
            </span>
          </div>

          <Transition :name="monthTransitionName" mode="out-in">
            <div :key="activeMonthKey" class="sc-cal-rows">
              <div v-for="row in calendarWeeks" :key="row.rowKey" class="sc-cal-row" role="row">
                <span class="sc-cal-wk-cell" :class="{ 'is-vacation': row.isVacation }">
                  {{ row.weekLabel }}
                </span>

                <button
                  v-for="cell in row.days"
                  :key="cell.dateKey"
                  type="button"
                  class="sc-day-cell"
                  :class="{
                    'is-outside': !cell.isCurrentMonth,
                    'is-today': cell.isToday,
                    'is-selected': selectedDate === cell.dateKey,
                    'has-events': Boolean(cell.markers),
                    'is-weekend': cell.isWeekend,
                  }"
                  :title="cell.tooltipText"
                  :aria-pressed="selectedDate === cell.dateKey"
                  :aria-label="`${cell.dateKey}，${getTeachingWeekByDateKey(cell.dateKey).label}${cell.markers ? `，有 ${cell.markers.count} 项日程` : ''}`"
                  @click="handleDayClick(cell)"
                >
                  <span class="sc-day-num tabular-nums">{{ cell.dayNum }}</span>
                  <span v-if="cell.markers" class="sc-day-markers" aria-hidden="true">
                    <i v-if="cell.markers.meeting" class="sc-dot is-meeting" />
                    <i v-if="cell.markers.activity" class="sc-dot is-activity" />
                    <i v-if="cell.markers.academic" class="sc-dot is-academic" />
                  </span>
                </button>
              </div>
            </div>
          </Transition>
        </div>

        <div class="sc-milestones-grid" role="group" aria-label="本学期重点日程节点">
          <button
            v-for="ms in SZU_KEY_MILESTONES"
            :key="ms.key"
            type="button"
            class="sc-ms-chip"
            :class="{ 'is-active': selectedDate === ms.dateKey }"
            :title="`${ms.dateText} ${ms.title}`"
            @click="jumpToMilestone(ms)"
          >
            <strong class="sc-ms-date tabular-nums">{{ ms.dateText }}</strong>
            <span class="sc-ms-name" :title="`${ms.dateText} ${ms.title}`">{{ ms.title }}</span>
          </button>
        </div>
      </div>

      <footer class="sc-left-footer" aria-label="学期进度与当月日程统计">
        <div class="sc-foot-row">
          <span class="sc-foot-label">
            <strong>{{ semesterProgress.label }}</strong>
            <span class="sc-foot-sep" aria-hidden="true">·</span>
            <span class="tabular-nums">{{ semesterProgress.ratioText }}</span>
          </span>
          <span class="sc-foot-meta tabular-nums">
            {{ currentMonthOption.label }}日程 {{ activeMonthSummary.total }} 项
            <template v-if="activeMonthSummary.activityCount > 0">
              （活动 {{ activeMonthSummary.activityCount }}）
            </template>
          </span>
        </div>
        <div
          class="sc-foot-track"
          role="progressbar"
          :aria-valuenow="semesterProgress.pct"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-label="`2026秋季学期教学进度 ${semesterProgress.ratioText}`"
        >
          <span class="sc-foot-fill" :style="{ width: `${semesterProgress.pct}%` }" />
        </div>
      </footer>
      </div>
    </Transition>

    <div class="sc-right-pane">
      <header class="sc-pane-head is-navy">
        <div class="sc-head-top">
          <div class="sc-title-stack">
            <h3 class="sc-pane-title">IEEE荣誉班日常排期与学期节点</h3>
            <span class="sc-pane-sub">班会团日、班级活动与校历事项统筹</span>
          </div>

          <div class="sc-right-controls">
            <div class="wb-seg-group" role="group" aria-label="日程时间范围">
              <button
                type="button"
                class="wb-seg-btn"
                :class="{ 'is-active': !selectedDate && !monthScopeOnly }"
                @click="selectFullSemesterScope"
              >
                全学期
              </button>
              <button
                type="button"
                class="wb-seg-btn"
                :class="{ 'is-active': !selectedDate && monthScopeOnly }"
                @click="showCurrentMonthAll"
              >
                仅看{{ currentMonthOption.label }}
              </button>
            </div>

            <div class="view-switch" role="group" aria-label="视图模式切换">
              <button
                type="button"
                class="view-switch-btn"
                :class="{ 'is-active': viewMode === 'split' }"
                :aria-pressed="viewMode === 'split'"
                @click="viewMode = 'split'"
              >
                <LayoutGrid :size="13" aria-hidden="true" />
                <span>月历</span>
              </button>
              <button
                type="button"
                class="view-switch-btn"
                :class="{ 'is-active': viewMode === 'list' }"
                :aria-pressed="viewMode === 'list'"
                @click="viewMode = 'list'"
              >
                <List :size="13" aria-hidden="true" />
                <span>清单</span>
              </button>
            </div>
          </div>
        </div>

        <div class="sc-filter-bar">
          <div class="wb-seg-group" role="tablist" aria-label="日程类别筛选">
            <button
              v-for="tab in FILTER_TABS"
              :key="tab.key"
              type="button"
              role="tab"
              class="wb-seg-btn sc-filter-tab"
              :class="{ 'is-active': activeFilter === tab.key }"
              :aria-selected="activeFilter === tab.key"
              @click="activeFilter = tab.key"
            >
              <span>{{ tab.label }}</span>
              <span class="sc-tab-cnt tabular-nums">{{ tabCounts[tab.key] ?? 0 }}</span>
            </button>
          </div>

          <div v-if="selectedDate" class="sc-selected-banner">
            <Calendar :size="13" aria-hidden="true" />
            <span>{{ selectedDateSummary }}</span>
            <button type="button" class="sc-banner-reset" @click="showFullSemesterAll">
              恢复全部
            </button>
          </div>
        </div>
      </header>

      <Transition name="sc-agenda-swap" mode="out-in">
        <div :key="agendaTransitionKey" class="sc-agenda-body">
          <div
            v-if="filteredAgendaItems.length > 0"
            class="sc-agenda-list"
            :class="{ 'is-expanded': showAllAgenda && filteredAgendaItems.length > AGENDA_DEFAULT_LIMIT }"
          >
            <article
              v-for="(item, idx) in visibleAgendaItems"
              :key="item.id"
              class="sc-bento-card sc-stagger-item"
              :class="`is-tone-${item.tone}`"
              :style="getAgendaStaggerStyle(idx)"
            >
              <div class="sc-date-square" :class="`is-tone-${item.tone}`">
                <strong class="sc-sq-md tabular-nums">{{ item.mdText }}</strong>
                <span class="sc-sq-sub">{{ item.subText }}</span>
              </div>

              <div class="sc-card-main">
                <div class="sc-card-title-row">
                  <h4 class="sc-card-title" :title="item.title">{{ item.title }}</h4>
                  <span class="wb-badge sc-card-badge" :class="`is-${item.tone}`">{{ item.tagLabel }}</span>
                </div>

                <div class="sc-card-venue">
                  <span class="wb-meta-item sc-venue-loc" :title="item.location">
                    <MapPin :size="13" class="sc-meta-icon" aria-hidden="true" />
                    <span class="sc-venue-text" :title="item.location">{{ item.location }}</span>
                  </span>
                  <span class="wb-meta-item sc-venue-time">
                    <Clock :size="13" class="sc-meta-icon" aria-hidden="true" />
                    <span class="tabular-nums">{{ item.timeDisplay }}</span>
                  </span>
                </div>
              </div>

              <div class="sc-card-action">
                <button
                  v-if="item.group === 'ACTIVITY'"
                  type="button"
                  class="sc-single-btn is-primary"
                  @click="emit('navigate', 'activities')"
                >
                  <span>查看活动</span>
                  <ArrowRight :size="14" class="sc-btn-arrow" aria-hidden="true" />
                </button>

                <button
                  v-else
                  type="button"
                  class="sc-single-btn"
                  :title="`导出《${item.title}》标准 .ics 日历文件`"
                  @click="handleExportIcs(item)"
                >
                  <CalendarPlus :size="14" aria-hidden="true" />
                  <span>导出日历</span>
                </button>
              </div>
            </article>
          </div>

          <div
            v-if="!selectedDate && filteredAgendaItems.length > AGENDA_DEFAULT_LIMIT"
            class="sc-agenda-footer"
          >
            <button
              type="button"
              class="sc-expand-btn"
              :aria-expanded="showAllAgenda"
              @click="showAllAgenda = !showAllAgenda"
            >
              <span class="tabular-nums">
                {{ showAllAgenda ? `收起至近期 ${AGENDA_DEFAULT_LIMIT} 项 ↑` : `展开全部 ${filteredAgendaItems.length} 项日程 ↓` }}
              </span>
            </button>
          </div>

          <div v-if="filteredAgendaItems.length === 0" class="sc-empty-state">
            <p class="sc-empty-title">
              {{ selectedDate ? `${selectedDateSummary} 暂无日程安排` : '当前分类暂无日程安排' }}
            </p>
            <button type="button" class="sc-single-btn is-primary" @click="showFullSemesterAll">
              查看全学期全部日程
            </button>
          </div>
        </div>
      </Transition>
    </div>
  </section>
</template>

<style scoped>
.sc-stage {
  display: grid;
  grid-template-columns: 446px minmax(0, 1fr);
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  overflow-x: clip;
}

.sc-stage.is-list-only {
  grid-template-columns: minmax(0, 1fr);
}

.sc-left-pane {
  display: flex;
  flex-direction: column;
  background-color: var(--bg-canvas);
  border-right: 1px solid var(--border-default);
  min-width: 0;
}

.sc-pane-reveal-enter-active {
  transition:
    opacity 220ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.sc-pane-reveal-leave-active {
  transition:
    opacity 150ms var(--ease-in-fast),
    transform 150ms var(--ease-in-fast);
}

.sc-pane-reveal-enter-from,
.sc-pane-reveal-leave-to {
  opacity: 0;
  transform: translate3d(-12px, 0, 0);
}

.sc-right-pane {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background-color: var(--surface-card);
}

.sc-pane-head {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 22px 14px;
  background-color: var(--surface-elevated);
  border-top: 2px solid var(--tech-blue);
  border-bottom: 1px solid var(--border-default);
}

.sc-pane-head.is-wine { border-top-color: var(--accent); }
.sc-pane-head.is-navy { border-top-color: var(--tech-blue); }

.sc-head-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
}

.sc-title-stack {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.sc-pane-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink-primary);
}

.sc-pane-sub {
  font-size: 12px;
  font-weight: 500;
  line-height: 1.4;
  color: var(--ink-muted);
}

.sc-reset-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 140ms var(--ease-snap);
}

.sc-reset-pill:hover { background-color: var(--accent-soft-hover); }

.sc-month-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  width: 100%;
}

.sc-month-btn {
  position: relative;
  min-width: 0;
  padding: 0 6px;
  white-space: nowrap;
}

.sc-month-btn::after {
  content: '';
  position: absolute;
  left: 6px;
  right: 6px;
  bottom: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: center;
  background: linear-gradient(90deg, var(--accent) 0%, var(--brass) 100%);
  transition:
    transform 260ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.sc-month-btn.is-active {
  color: var(--accent);
}

.sc-month-btn.is-active::after {
  opacity: 1;
  transform: scaleX(1);
}

.sc-left-body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px 20px 20px;
}

.sc-left-footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 20px 14px;
  background-color: var(--surface-card);
  border-top: 1px solid var(--border-default);
}

.sc-foot-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 12px;
  font-size: 12px;
  line-height: 1.4;
  color: var(--ink-secondary);
}

.sc-foot-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.sc-foot-label strong {
  font-weight: 700;
  color: var(--ink-primary);
}

.sc-foot-sep {
  color: var(--ink-muted);
  opacity: 0.65;
}

.sc-foot-meta {
  color: var(--tech-blue);
  font-weight: 600;
  white-space: nowrap;
}

.sc-foot-track {
  width: 100%;
  height: 3px;
  background-color: var(--bg-muted);
  overflow: hidden;
}

.sc-foot-fill {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--accent) 0%, var(--tech-blue) 100%);
  transition: width 360ms var(--ease-out-expo);
}

.sc-legend-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 14px;
}

.sc-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.sc-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  transition:
    transform 170ms var(--ease-editorial),
    filter 170ms var(--ease-editorial),
    box-shadow 170ms var(--ease-editorial),
    background-color 170ms var(--ease-editorial);
}

.sc-dot.is-meeting { background-color: var(--accent); }
.sc-dot.is-activity { background-color: var(--tech-blue); }
.sc-dot.is-academic { background-color: var(--brass); }

.sc-today-swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
  background-color: var(--tech-blue-soft);
  border: 1.5px solid var(--tech-blue);
  flex-shrink: 0;
}

.sc-cal-grid-wrap {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border-default);
  background-color: var(--border-subtle);
  gap: 1px;
  overflow: hidden;
}

.sc-cal-rows {
  display: flex;
  flex-direction: column;
  gap: 1px;
  background-color: var(--border-subtle);
}

.sc-month-next-enter-active,
.sc-month-prev-enter-active {
  transition:
    opacity 260ms var(--ease-out-expo),
    transform 260ms var(--ease-out-expo);
}

.sc-month-next-leave-active,
.sc-month-prev-leave-active {
  transition:
    opacity 140ms var(--ease-in-fast),
    transform 140ms var(--ease-in-fast);
}

.sc-month-next-enter-from {
  opacity: 0;
  transform: translate3d(22px, 0, 0) scale(0.988);
}

.sc-month-next-leave-to {
  opacity: 0;
  transform: translate3d(-16px, 0, 0) scale(0.992);
}

.sc-month-prev-enter-from {
  opacity: 0;
  transform: translate3d(-22px, 0, 0) scale(0.988);
}

.sc-month-prev-leave-to {
  opacity: 0;
  transform: translate3d(16px, 0, 0) scale(0.992);
}

.sc-cal-head,
.sc-cal-row {
  display: grid;
  grid-template-columns: 60px repeat(7, minmax(0, 1fr));
  gap: 1px;
  background-color: var(--border-subtle);
}

.sc-cal-wk-head,
.sc-cal-wd-head {
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: var(--bg-subtle);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 700;
}

.sc-cal-wk-head { color: var(--tech-blue); }
.sc-cal-wd-head.is-weekend { color: var(--ink-muted); }

.sc-cal-wk-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 4px;
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.sc-cal-wk-cell.is-vacation {
  background-color: var(--brass-soft);
  color: var(--brass);
}

.sc-day-cell {
  position: relative;
  min-width: 0;
  height: 44px;
  padding: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  background-color: var(--surface-card);
  color: var(--ink-primary);
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.sc-day-cell::before {
  content: '';
  position: absolute;
  inset: 2px;
  border: 1.5px solid var(--brass-bright);
  pointer-events: none;
  opacity: 0;
  transform: scale(0.92);
  transition:
    transform 220ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.sc-day-cell:focus-visible {
  z-index: 3;
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.sc-day-cell:focus-visible:not(.is-selected)::before {
  opacity: 0.72;
  transform: scale(1);
  border-color: var(--brass);
}

.sc-day-cell:active:not(:disabled) {
  transform: translate3d(0, 0, 0) scale(0.955);
}

.sc-day-cell.is-weekend { background-color: var(--bg-canvas); }

.sc-day-cell.is-outside {
  background-color: var(--bg-subtle);
  color: var(--ink-muted);
  opacity: 0.62;
}

.sc-day-cell.is-today {
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  box-shadow:
    inset 0 0 0 1.5px var(--tech-blue),
    inset 0 1px 0 var(--border-luminous);
}

.sc-day-cell.is-today::after {
  content: '';
  position: absolute;
  top: 4px;
  right: 4px;
  width: 5px;
  height: 5px;
  background-color: var(--accent);
}

.sc-day-cell:hover:not(.is-selected) {
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  box-shadow: inset 0 0 0 1px var(--border-shimmer-brass);
}

.sc-day-cell.has-events:hover:not(.is-selected) {
  z-index: 1;
  background-color: var(--surface-elevated);
  color: var(--tech-blue);
  transform: translate3d(0, -1px, 0);
  box-shadow:
    inset 0 0 0 1px var(--border-shimmer-wine),
    var(--shadow-sm);
}

.sc-day-cell.has-events:hover:not(.is-selected) .sc-dot {
  transform: scale(1.18);
}

.sc-day-cell.is-selected {
  z-index: 2;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  outline: 1.5px solid var(--accent);
  outline-offset: -1px;
  box-shadow:
    var(--shadow-inset-brand),
    var(--shadow-md);
  opacity: 1;
}

.sc-day-cell.is-selected::before {
  opacity: 1;
  transform: scale(1);
  border-color: var(--brass-bright);
}

.sc-day-cell.is-selected:focus-visible {
  outline: 2px solid var(--accent-bright);
  outline-offset: -1px;
}

.sc-day-cell.is-selected::after {
  background-color: var(--brass-bright);
}

.sc-day-num {
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  flex-shrink: 0;
}

.sc-day-markers {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 7px;
  flex-shrink: 0;
}

.sc-day-cell.is-selected .sc-dot.is-meeting { background-color: var(--accent-bright); }
.sc-day-cell.is-selected .sc-dot.is-activity { background-color: var(--jade-bright); }
.sc-day-cell.is-selected .sc-dot.is-academic { background-color: var(--brass-bright); }

.sc-milestones-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.sc-ms-chip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
  padding: 7px 10px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  color: var(--ink-primary);
  cursor: pointer;
  text-align: left;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 170ms var(--ease-editorial),
    transform 170ms var(--ease-editorial);
}

.sc-ms-chip:nth-child(odd) { border-top-color: var(--accent); }

.sc-ms-chip:hover {
  background-color: var(--surface-elevated);
  border-color: var(--border-hover-paper);
  box-shadow: var(--shadow-xs);
  transform: translate3d(0, -1px, 0);
}

.sc-ms-chip:nth-child(odd):hover { border-top-color: var(--accent); }
.sc-ms-chip:nth-child(even):hover { border-top-color: var(--tech-blue); }

.sc-ms-chip.is-active {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue-border);
  border-top-color: var(--tech-blue);
  color: var(--tech-blue);
  box-shadow: var(--shadow-inset-top);
}

.sc-ms-chip.is-active:nth-child(odd) {
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
  border-top-color: var(--accent);
  color: var(--accent-ink);
}

.sc-ms-date {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--accent);
  white-space: nowrap;
  flex-shrink: 0;
}

.sc-ms-chip:nth-child(even) .sc-ms-date { color: var(--tech-blue); }
.sc-ms-chip.is-active .sc-ms-date { color: var(--accent); }

.sc-ms-name {
  min-width: 0;
  font-size: 12px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sc-right-controls {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  max-width: 100%;
}

.sc-filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.sc-filter-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.sc-tab-cnt {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.sc-filter-tab.is-active .sc-tab-cnt { color: var(--tech-blue); }

.sc-selected-banner {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  color: var(--accent);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  max-width: 100%;
}

.sc-banner-reset {
  font-size: 12px;
  font-weight: 700;
  color: var(--tech-blue);
  text-decoration: underline;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}

.sc-agenda-body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.sc-agenda-swap-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 200ms var(--ease-editorial);
}

.sc-agenda-swap-leave-active {
  transition:
    opacity 120ms var(--ease-in-fast),
    transform 120ms var(--ease-in-fast);
}

.sc-agenda-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 6px, 0);
}

.sc-agenda-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.sc-agenda-list {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 20px 18px;
  background-color: var(--bg-canvas);
  overflow-x: hidden;
}

.sc-agenda-list.is-expanded {
  max-height: 620px;
  overflow-y: auto;
}

.sc-agenda-footer {
  padding: 12px 20px;
  background-color: var(--surface-card);
  border-top: 1px solid var(--border-default);
}

.sc-expand-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 36px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  color: var(--tech-blue);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    transform 160ms var(--ease-editorial);
}

.sc-expand-btn:hover {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  transform: translate3d(0, -1px, 0);
}

.sc-stagger-item {
  animation: edFadeRise 320ms var(--ease-out-expo) backwards;
}

.sc-bento-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
  padding: 13px 16px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  transition:
    border-color 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo),
    transform 200ms var(--ease-out-expo);
}

.sc-bento-card::before {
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

.sc-bento-card.is-tone-wine::before {
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 56%,
    var(--brass-bright) 100%
  );
}

.sc-bento-card.is-tone-brass::before {
  background: linear-gradient(
    90deg,
    var(--brass) 0%,
    var(--brass-bright) 68%,
    var(--accent-bright) 100%
  );
}

.sc-bento-card:hover {
  border-color: var(--border-shimmer-navy);
  background-color: var(--surface-elevated);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
  transform: translate3d(0, -2px, 0);
}

.sc-bento-card:hover::before {
  opacity: 1;
  transform: scaleX(1);
}

.sc-bento-card.is-tone-wine:hover { border-color: var(--border-shimmer-wine); }
.sc-bento-card.is-tone-brass:hover { border-color: var(--border-shimmer-brass); }

.sc-date-square {
  min-width: 58px;
  height: 54px;
  padding: 0 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-top);
  flex-shrink: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 200ms var(--ease-editorial),
    transform 200ms var(--ease-editorial);
}

.sc-date-square.is-tone-wine { border-top-color: var(--accent); }
.sc-date-square.is-tone-brass { border-top-color: var(--brass); }

.sc-bento-card:hover .sc-date-square {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  box-shadow: var(--shadow-inset-brand), var(--shadow-sm);
  transform: translate3d(0, -1px, 0);
}

.sc-bento-card.is-tone-wine:hover .sc-date-square {
  background-color: var(--accent);
  border-color: var(--accent);
  box-shadow: var(--shadow-inset-brand), var(--shadow-sm);
}

.sc-bento-card.is-tone-brass:hover .sc-date-square {
  background-color: var(--brass);
  border-color: var(--brass);
  box-shadow: var(--shadow-inset-brand), var(--shadow-sm);
}

.sc-sq-md {
  font-family: var(--font-mono);
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 180ms var(--ease-editorial);
}

.sc-sq-sub {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  line-height: 1.15;
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 180ms var(--ease-editorial);
}

.sc-bento-card:hover .sc-sq-md {
  color: var(--ink-on-brand);
}

.sc-bento-card:hover .sc-sq-sub {
  color: color-mix(in srgb, var(--ink-on-brand) 86%, transparent);
}

.sc-card-main {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.sc-card-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.sc-card-title {
  margin: 0;
  flex: 0 1 auto;
  min-width: 0;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--ink-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sc-card-badge {
  flex-shrink: 0;
  white-space: nowrap;
}

.sc-card-venue {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 14px;
  min-width: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.sc-venue-loc {
  flex: 0 1 auto;
  min-width: 0;
  max-width: 100%;
}

.sc-venue-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sc-venue-time {
  flex-shrink: 0;
  white-space: nowrap;
}

.sc-meta-icon {
  flex-shrink: 0;
}

.sc-card-action { flex-shrink: 0; }

.sc-single-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--tech-blue-border);
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 170ms var(--ease-editorial),
    transform 170ms var(--ease-editorial);
}

.sc-single-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), var(--shadow-navy-glow);
  transform: translate3d(0, -1px, 0);
}

.sc-single-btn:active {
  transform: translate3d(0, 0, 0) scale(0.98);
}

.sc-single-btn.is-primary {
  border-color: var(--accent);
  background-color: var(--accent);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand);
}

.sc-single-btn.is-primary:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), var(--shadow-brand-glow);
}

.sc-btn-arrow {
  flex-shrink: 0;
  transition: transform 170ms var(--ease-editorial);
}

.sc-single-btn:hover .sc-btn-arrow {
  transform: translate3d(2.5px, 0, 0);
}

.sc-empty-state {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 44px 24px;
  text-align: center;
  background-color: var(--bg-canvas);
}

.sc-empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-secondary);
}

@media (max-width: 1360px) {
  .sc-stage {
    grid-template-columns: 396px minmax(0, 1fr);
  }

  .sc-pane-head {
    padding: 14px 18px 12px;
  }

  .sc-left-body {
    padding: 14px 16px 18px;
  }

  .sc-left-footer {
    padding: 12px 16px 14px;
  }

  .sc-cal-head,
  .sc-cal-row {
    grid-template-columns: 54px repeat(7, minmax(0, 1fr));
  }

  .sc-agenda-list {
    padding: 14px 16px 16px;
  }

  .sc-bento-card {
    gap: 12px;
    padding: 12px 14px;
  }
}

@media (max-width: 1080px) {
  .sc-stage { grid-template-columns: minmax(0, 1fr); }

  .sc-left-pane {
    border-right: none;
    border-bottom: 1px solid var(--border-default);
  }
}

@media (max-width: 640px) {
  .sc-bento-card { flex-wrap: wrap; }
  .sc-card-venue {
    flex-wrap: wrap;
    gap: 4px 12px;
  }
  .sc-card-action,
  .sc-single-btn { width: 100%; }

  .sc-cal-head,
  .sc-cal-row {
    grid-template-columns: 50px repeat(7, minmax(0, 1fr));
  }

  .sc-milestones-grid { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
  .sc-stagger-item {
    animation: none;
  }

  .sc-reset-pill,
  .sc-month-btn::after,
  .sc-dot,
  .sc-day-cell,
  .sc-day-cell::before,
  .sc-ms-chip,
  .sc-bento-card,
  .sc-bento-card::before,
  .sc-date-square,
  .sc-sq-md,
  .sc-sq-sub,
  .sc-single-btn,
  .sc-btn-arrow,
  .sc-expand-btn,
  .sc-foot-fill,
  .sc-pane-reveal-enter-active,
  .sc-pane-reveal-leave-active,
  .sc-month-next-enter-active,
  .sc-month-next-leave-active,
  .sc-month-prev-enter-active,
  .sc-month-prev-leave-active,
  .sc-agenda-swap-enter-active,
  .sc-agenda-swap-leave-active {
    transition: none;
  }

  .sc-day-cell:active:not(:disabled),
  .sc-day-cell.has-events:hover:not(.is-selected),
  .sc-day-cell.has-events:hover:not(.is-selected) .sc-dot,
  .sc-ms-chip:hover,
  .sc-bento-card:hover,
  .sc-bento-card:hover .sc-date-square,
  .sc-single-btn:hover,
  .sc-single-btn:active,
  .sc-single-btn:hover .sc-btn-arrow,
  .sc-expand-btn:hover,
  .sc-pane-reveal-enter-from,
  .sc-pane-reveal-leave-to,
  .sc-month-next-enter-from,
  .sc-month-next-leave-to,
  .sc-month-prev-enter-from,
  .sc-month-prev-leave-to,
  .sc-agenda-swap-enter-from,
  .sc-agenda-swap-leave-to {
    transform: none;
  }
}
</style>
