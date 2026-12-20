<script setup>
import { computed, ref, watch } from 'vue'
import {
  Ban,
  Calendar,
  Clock,
  FileText,
  MapPin,
  Pencil,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
  Wallet,
} from 'lucide-vue-next'
import BaseDrawer from '../ui/BaseDrawer.vue'
import EditorialTabs from '../ui/EditorialTabs.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import { clampNumber, formatDateRange, formatDateTime, formatMoney } from '../../utils/format'

const VALID_TABS = new Set(['overview', 'attendance', 'registrations', 'summary'])

const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  detail: { type: Object, default: null },
  activeTab: { type: String, default: '' },
  initialTab: { type: String, default: '' },
  userRole: { type: String, default: '' },
  myStudentId: { type: [Number, String], default: null },
  canManage: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  isStudent: { type: Boolean, default: false },
  editingSummary: { type: Boolean, default: false },
  savingSummary: { type: Boolean, default: false },
  summaryForm: {
    type: Object,
    default: () => ({
      actual_participants: 0,
      attendance_rate: 100,
      actual_expense: 0,
      satisfaction_score: 4.9,
      highlights: '',
      summary_content: '',
      attachment_name: '',
    }),
  },
})

const emit = defineEmits([
  'close',
  'update:activeTab',
  'start-edit-summary',
  'cancel-edit-summary',
  'save-summary',
  'edit-activity',
  'cancel-activity',
  'delete-activity',
])

const normalizedRole = computed(() => String(props.userRole || '').trim().toUpperCase())
const effectiveIsTeacher = computed(() => Boolean(props.isTeacher) || normalizedRole.value === 'TEACHER')
const effectiveIsStudent = computed(() => {
  if (props.isStudent) return true
  if (effectiveIsTeacher.value) return false
  if (normalizedRole.value === 'STUDENT') return true
  if (normalizedRole.value === 'COMMITTEE') return false
  return !props.canManage
})
const effectiveCanManage = computed(() => {
  if (effectiveIsTeacher.value || effectiveIsStudent.value) return false
  return Boolean(props.canManage) || normalizedRole.value === 'COMMITTEE'
})

function normalizeTab(tab) {
  const key = String(tab || '').trim()
  if (effectiveIsStudent.value && key === 'registrations') return 'overview'
  return VALID_TABS.has(key) ? key : 'overview'
}

const internalTab = ref(normalizeTab(props.initialTab || props.activeTab || 'overview'))

watch(
  () => props.activeTab,
  (val) => {
    if (val && VALID_TABS.has(String(val))) {
      internalTab.value = normalizeTab(val)
    }
  },
)

watch(
  () => effectiveIsStudent.value,
  (isStu) => {
    if (isStu && internalTab.value === 'registrations') {
      internalTab.value = 'overview'
      if (props.activeTab !== 'overview') {
        emit('update:activeTab', 'overview')
      }
    }
  },
)

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) return
    const nextTab = normalizeTab(props.initialTab || props.activeTab || 'overview')
    internalTab.value = nextTab
    if (props.activeTab !== nextTab) {
      emit('update:activeTab', nextTab)
    }
  },
)

watch(
  () => props.initialTab,
  (val) => {
    if (!props.open || !val) return
    const nextTab = normalizeTab(val)
    internalTab.value = nextTab
    if (props.activeTab !== nextTab) {
      emit('update:activeTab', nextTab)
    }
  },
)

function handleTabChange(nextKey) {
  const nextTab = normalizeTab(nextKey)
  internalTab.value = nextTab
  emit('update:activeTab', nextTab)
}

const activity = computed(() => props.detail?.activity || null)
const sessions = computed(() => props.detail?.sessions || [])
const attendanceList = computed(() => props.detail?.checkin_records || props.detail?.attendance_records || [])
const registrations = computed(() => props.detail?.registrations || [])
const summary = computed(() => props.detail?.summary || null)

const showBudget = computed(
  () =>
    !effectiveIsStudent.value &&
    Boolean(
      activity.value?.budget_title ||
        activity.value?.planned_amount != null ||
        activity.value?.budget_id != null,
    ),
)

const currentParticipants = computed(() => clampNumber(activity.value?.current_participants, 0, Number.MAX_SAFE_INTEGER, 0))
const maxParticipants = computed(() => clampNumber(activity.value?.max_participants, 0, Number.MAX_SAFE_INTEGER, 0))
const remainingSlots = computed(() => {
  if (activity.value?.remaining_slots != null) {
    return clampNumber(activity.value.remaining_slots, 0, Number.MAX_SAFE_INTEGER, 0)
  }
  return Math.max(0, maxParticipants.value - currentParticipants.value)
})
const fillRatePct = computed(() => {
  if (activity.value?.fill_rate_pct != null && Number.isFinite(Number(activity.value.fill_rate_pct))) {
    return clampNumber(activity.value.fill_rate_pct, 0, 100, 0)
  }
  if (maxParticipants.value <= 0) return 0
  return clampNumber(Math.round((currentParticipants.value * 1000) / maxParticipants.value) / 10, 0, 100, 0)
})

const normalPresentCount = computed(
  () => attendanceList.value.filter((r) => String(r.attendance_status || '').toUpperCase() === 'PRESENT').length,
)
const lateCount = computed(
  () => attendanceList.value.filter((r) => String(r.attendance_status || '').toUpperCase() === 'LATE').length,
)
const leaveCount = computed(
  () => attendanceList.value.filter((r) => String(r.attendance_status || '').toUpperCase() === 'LEAVE').length,
)
const absentCount = computed(
  () => attendanceList.value.filter((r) => String(r.attendance_status || '').toUpperCase() === 'ABSENT').length,
)
const presentCount = computed(() => normalPresentCount.value + lateCount.value)

const myRegistrationRecord = computed(() => {
  if (props.detail?.my_registration) return props.detail.my_registration
  if (!props.myStudentId) return null
  return registrations.value.find((r) => Number(r.student_id) === Number(props.myStudentId)) || null
})

const myAttendanceRecord = computed(() => {
  if (props.detail?.my_attendance) return props.detail.my_attendance
  if (!props.myStudentId) return null
  return attendanceList.value.find((r) => Number(r.student_id) === Number(props.myStudentId)) || null
})

const myRegStatusMeta = computed(() => {
  const raw = String(
    myRegistrationRecord.value?.reg_status || activity.value?.my_reg_status || '',
  ).toUpperCase()
  if (raw === 'CHECKED_IN') return { label: '已核验入场', tone: 'jade' }
  if (raw === 'REGISTERED') return { label: '已报名', tone: 'jade' }
  if (raw === 'CANCELLED') return { label: '已取消报名', tone: 'muted' }
  return { label: '未报名', tone: 'muted' }
})

const myAttStatusMeta = computed(() => {
  const raw = String(
    myAttendanceRecord.value?.attendance_status ||
      activity.value?.active_session?.my_attendance_status ||
      activity.value?.latest_session?.my_attendance_status ||
      '',
  ).toUpperCase()
  if (raw === 'PRESENT') return { label: '正常出席', tone: 'jade' }
  if (raw === 'LATE') return { label: '迟到', tone: 'tech' }
  if (raw === 'LEAVE') return { label: '公假自动免签', tone: 'brass' }
  if (raw === 'ABSENT') return { label: '未到/缺勤', tone: 'accent' }
  if (activity.value?.active_session) return { label: '现场签到进行中', tone: 'brass' }
  return { label: '待开展考勤', tone: 'muted' }
})

const tabItems = computed(() => {
  if (effectiveIsStudent.value) {
    return [
      { key: 'overview', label: '活动概览' },
      { key: 'attendance', label: '我的考勤' },
      { key: 'summary', label: '活动总结' },
    ]
  }
  return [
    { key: 'overview', label: '活动概览' },
    { key: 'attendance', label: '考勤签到', count: attendanceList.value.length },
    { key: 'registrations', label: '报名名册', count: registrations.value.length },
    { key: 'summary', label: '活动总结' },
  ]
})

const resolvedActiveTab = computed(() => {
  if (effectiveIsStudent.value && internalTab.value === 'registrations') return 'overview'
  return internalTab.value
})

const ACT_MAP = {
  OPEN: { label: '可报名', tone: 'jade' },
  FULL: { label: '已满员', tone: 'accent' },
  CANCELLED: { label: '已取消', tone: 'muted' },
  ENDED: { label: '已结束', tone: 'muted' },
}
const ATT_MAP = {
  PRESENT: { label: '正常出席', tone: 'jade' },
  LATE: { label: '迟到', tone: 'tech' },
  LEAVE: { label: '公假自动免签', tone: 'brass' },
  ABSENT: { label: '未到/缺勤', tone: 'accent' },
}
const SESS_MAP = {
  ACTIVE: { label: '签到中', tone: 'jade' },
  SETTLED: { label: '已结算', tone: 'tech' },
}
const REG_MAP = {
  REGISTERED: { label: '已报名', tone: 'tech' },
  CHECKED_IN: { label: '已核验入场', tone: 'jade' },
  CANCELLED: { label: '已取消', tone: 'muted' },
}

const actMeta = (s) => ACT_MAP[String(s || '').toUpperCase()] || { label: '已结束', tone: 'muted' }
const attMeta = (s) => ATT_MAP[String(s || '').toUpperCase()] || { label: '未到/缺勤', tone: 'accent' }
const sessMeta = (s) => SESS_MAP[String(s || '').toUpperCase()] || { label: '已关闭', tone: 'muted' }
const regMeta = (s) => REG_MAP[String(s || '').toUpperCase()] || { label: '已取消', tone: 'muted' }
const isLeave = (s) => String(s || '').toUpperCase() === 'LEAVE'
const isAbsent = (s) => String(s || '').toUpperCase() === 'ABSENT'

const activeRegCount = computed(
  () =>
    registrations.value.filter((r) => {
      const st = String(r.reg_status || '').toUpperCase()
      return st === 'REGISTERED' || st === 'CHECKED_IN'
    }).length,
)
const cancelledRegCount = computed(
  () => registrations.value.filter((r) => String(r.reg_status || '').toUpperCase() === 'CANCELLED').length,
)

const canCancelActivity = computed(() => {
  const st = String(activity.value?.activity_status || '').toUpperCase()
  return st !== 'ENDED' && st !== 'CANCELLED'
})

function formatLeaveNote(row) {
  if (!row) return '已关联已批请假单，自动免除缺勤'
  if (row.operator_note) return row.operator_note
  if (row.remark) return row.remark
  if (row.leave_id) return `关联已批请假单 #${row.leave_id} · 自动免签`
  return '已关联已批请假单 · 自动免签'
}

function formatSessionWindowMeta(s) {
  if (!s) return ''
  const win = `有效窗口：${formatDateRange(s.valid_from, s.valid_until)}`
  if (!s.creator_name) return win
  const creator = `${s.creator_position ? `${s.creator_position} ` : ''}${s.creator_name}`
  return `${win} · 发起：${creator}`
}

function handleSaveSummarySubmit() {
  if (!effectiveCanManage.value) return
  emit('save-summary', { ...props.summaryForm })
}
</script>

<template>
  <BaseDrawer
    :model-value="open"
    width="660px"
    :title="activity?.title || '活动详情'"
    :subtitle="activity?.subtitle || activity?.category_name || ''"
    @close="emit('close')"
  >
    <template #header-actions>
      <StatusBadge
        v-if="effectiveIsTeacher && activity"
        class="drawer-status-badge"
        tone="tech"
        label="督导只读"
        size="sm"
      />
      <StatusBadge
        v-if="activity"
        class="drawer-status-badge"
        :tone="actMeta(activity.activity_status).tone"
        :label="actMeta(activity.activity_status).label"
        dot
        size="sm"
      />
    </template>

    <div v-if="loading" class="drawer-stack" role="status" aria-busy="true" aria-label="正在加载活动详情…">
      <div class="skeleton sk-band" />
      <div class="skeleton sk-line" />
      <div class="skeleton sk-table" />
    </div>

    <div v-else-if="detail && activity" class="drawer-stack">
      <section class="dark-stage stage-band">
        <div class="stage-meta-grid mono-meta">
          <div class="stage-meta-item">
            <span class="stage-label">活动时间</span>
            <span class="stage-val" :title="formatDateRange(activity.start_time, activity.end_time)">
              {{ formatDateRange(activity.start_time, activity.end_time) }}
            </span>
          </div>
          <div class="stage-meta-item">
            <span class="stage-label">举办地点</span>
            <span class="stage-val" :title="activity.location || '—'">{{ activity.location || '—' }}</span>
          </div>
          <div v-if="showBudget" class="stage-meta-item">
            <span class="stage-label">关联预算</span>
            <span
              class="stage-val tabular-nums"
              :title="
                activity.planned_amount != null
                  ? `${activity.budget_title || '专项预算'}（核定 ${formatMoney(activity.planned_amount)}）`
                  : activity.budget_title || '已关联专项预算'
              "
            >
              {{ activity.budget_title || '专项预算' }}
              <template v-if="activity.planned_amount != null"> · {{ formatMoney(activity.planned_amount) }}</template>
            </span>
          </div>
          <div v-else class="stage-meta-item">
            <span class="stage-label">组织负责</span>
            <span
              class="stage-val"
              :title="`${activity.publisher_position ? `${activity.publisher_position} · ` : ''}${activity.publisher_name || '班委'}`"
            >
              {{ activity.publisher_position ? `${activity.publisher_position} · ` : '' }}{{ activity.publisher_name || '班委' }}
            </span>
          </div>
          <div class="stage-meta-item">
            <span class="stage-label">奖励积分</span>
            <span
              class="stage-val tabular-nums"
              :title="`+${activity.reward_points ?? 0} 分 · ${Number(activity.is_mandatory) === 1 ? '全员必修' : '自主报名'}`"
            >
              +{{ activity.reward_points ?? 0 }} 分 · {{ Number(activity.is_mandatory) === 1 ? '全员必修' : '自主报名' }}
            </span>
          </div>
        </div>

        <div v-if="!effectiveIsStudent" class="stage-kpi-row">
          <div class="stage-kpi">
            <span class="stage-label">已报 / 上限</span>
            <strong class="stage-num mono-meta tabular-nums">{{ currentParticipants }} / {{ maxParticipants }}</strong>
          </div>
          <div class="stage-kpi">
            <span class="stage-label">到场出席</span>
            <strong class="stage-num mono-meta tabular-nums is-jade">{{ presentCount }} 人</strong>
          </div>
          <div class="stage-kpi">
            <span class="stage-label">公假免签 / 缺勤</span>
            <strong class="stage-num mono-meta tabular-nums is-brass">{{ leaveCount }} / {{ absentCount }}</strong>
          </div>
        </div>
        <div v-else class="stage-kpi-row">
          <div class="stage-kpi">
            <span class="stage-label">报名名额</span>
            <strong class="stage-num mono-meta tabular-nums">{{ currentParticipants }} / {{ maxParticipants }}</strong>
          </div>
          <div class="stage-kpi">
            <span class="stage-label">我的报名</span>
            <strong class="stage-num mono-meta is-jade truncate" :title="myRegStatusMeta.label">
              {{ myRegStatusMeta.label }}
            </strong>
          </div>
          <div class="stage-kpi">
            <span class="stage-label">我的考勤</span>
            <strong class="stage-num mono-meta is-brass truncate" :title="myAttStatusMeta.label">
              {{ myAttStatusMeta.label }}
            </strong>
          </div>
        </div>
      </section>

      <div v-if="effectiveIsTeacher" class="teacher-audit-banner">
        <ShieldCheck :size="15" class="teacher-audit-icon" aria-hidden="true" />
        <div class="teacher-audit-copy">
          <strong>教师督导审计只读视图</strong>
          <span>可查看关联预算、报名名册、公假免签与活动总结；活动修改与取消由班委负责。</span>
        </div>
      </div>

      <EditorialTabs
        :items="tabItems"
        :model-value="resolvedActiveTab"
        @update:model-value="handleTabChange"
      />

      <section v-if="resolvedActiveTab === 'overview'" class="tab-pane">
        <article class="detail-card">
          <div class="capacity-head">
            <div class="capacity-title-wrap">
              <Users :size="15" class="meta-icon" aria-hidden="true" />
              <h3 class="card-heading">名额与报名容量</h3>
            </div>
            <div class="capacity-nums mono-meta tabular-nums">
              <strong>已报 {{ currentParticipants }} / {{ maxParticipants }}</strong>
              <span class="capacity-sep">·</span>
              <span :class="remainingSlots === 0 ? 'text-accent' : 'text-jade'">
                {{ remainingSlots === 0 ? '名额已满' : `余 ${remainingSlots} 席` }}
              </span>
              <span class="capacity-sep">·</span>
              <span class="text-muted">{{ fillRatePct }}%</span>
            </div>
          </div>
          <div class="capacity-track" role="progressbar" :aria-valuenow="fillRatePct" aria-valuemin="0" aria-valuemax="100">
            <div
              class="capacity-fill"
              :class="{ 'is-full': remainingSlots === 0 }"
              :style="{ width: `${fillRatePct}%` }"
            />
          </div>
        </article>

        <div class="hairline-grid overview-grid">
          <div class="overview-cell">
            <span class="overview-label"><Calendar :size="13" aria-hidden="true" /> 活动时间窗口</span>
            <strong class="overview-value mono-meta tabular-nums">{{ formatDateRange(activity.start_time, activity.end_time) }}</strong>
          </div>
          <div class="overview-cell">
            <span class="overview-label"><Clock :size="13" aria-hidden="true" /> 报名截止时间</span>
            <strong class="overview-value mono-meta tabular-nums">
              {{ activity.reg_deadline ? formatDateTime(activity.reg_deadline) : '活动开始前开放' }}
            </strong>
          </div>
          <div class="overview-cell">
            <span class="overview-label"><MapPin :size="13" aria-hidden="true" /> 校区与场地</span>
            <strong class="overview-value">{{ activity.location || '待通知具体课室' }}</strong>
          </div>
          <div class="overview-cell">
            <span class="overview-label"><UserCheck :size="13" aria-hidden="true" /> 组织负责班委</span>
            <strong class="overview-value">
              {{ activity.publisher_position ? `${activity.publisher_position} · ` : '' }}{{ activity.publisher_name || '班委' }}
            </strong>
          </div>
          <div class="overview-cell">
            <span class="overview-label"><FileText :size="13" aria-hidden="true" /> 分类与积分</span>
            <strong class="overview-value mono-meta tabular-nums">
              {{ activity.category_name || activity.cover_tag || '班级活动' }} · +{{ activity.reward_points ?? 0 }} 分
            </strong>
          </div>
          <div v-if="showBudget" class="overview-cell">
            <span class="overview-label"><Wallet :size="13" aria-hidden="true" /> 关联专项预算</span>
            <strong class="overview-value">
              {{ activity.budget_title || '专项预算' }}
              <span v-if="activity.planned_amount != null" class="overview-sub mono-meta tabular-nums">
                （核定额度 {{ formatMoney(activity.planned_amount) }}）
              </span>
            </strong>
          </div>
          <div v-else class="overview-cell">
            <span class="overview-label"><Users :size="13" aria-hidden="true" /> 参与规则</span>
            <strong class="overview-value">
              {{ Number(activity.is_mandatory) === 1 ? '全员必修（纳入考勤结算）' : '自主报名（额满截止）' }}
            </strong>
          </div>
        </div>

        <article class="detail-card">
          <div class="card-head-row">
            <h3 class="card-heading">活动详情与安排说明</h3>
            <span
              v-if="activity.class_name"
              class="card-head-meta mono-meta text-muted truncate"
              :title="activity.class_name"
            >
              {{ activity.class_name }}
            </span>
          </div>
          <p class="desc-prose">
            {{ activity.description || '请已报名同学按活动时间窗口提前到达指定场地，配合现场班委完成签到核验。' }}
          </p>
        </article>

        <article v-if="effectiveIsStudent" class="detail-card student-snapshot-card">
          <div class="card-head-row">
            <h3 class="card-heading">我的参与状态</h3>
            <button
              type="button"
              class="ed-btn ed-btn--ghost ed-btn--sm card-head-btn"
              @click="handleTabChange('attendance')"
            >
              查看考勤与签到窗口
            </button>
          </div>
          <div class="hairline-grid student-status-grid">
            <div class="student-status-cell">
              <span class="mono-meta text-muted">报名状态</span>
              <div class="student-status-val">
                <StatusBadge class="drawer-status-badge" :tone="myRegStatusMeta.tone" :label="myRegStatusMeta.label" size="sm" />
                <span v-if="myRegistrationRecord?.registered_at" class="mono-meta tabular-nums text-muted whitespace-nowrap">
                  {{ formatDateTime(myRegistrationRecord.registered_at) }}
                </span>
              </div>
            </div>
            <div class="student-status-cell">
              <span class="mono-meta text-muted">考勤核验</span>
              <div class="student-status-val">
                <StatusBadge class="drawer-status-badge" :tone="myAttStatusMeta.tone" :label="myAttStatusMeta.label" dot size="sm" />
                <span v-if="myAttendanceRecord && Number(myAttendanceRecord.points_awarded) > 0" class="mono-meta tabular-nums text-jade whitespace-nowrap">
                  +{{ myAttendanceRecord.points_awarded }} 分
                </span>
              </div>
            </div>
          </div>
        </article>
      </section>

      <section v-else-if="effectiveIsStudent && resolvedActiveTab === 'attendance'" class="tab-pane">
        <article class="detail-card">
          <div class="card-head-row">
            <h3 class="card-heading">考勤签到窗口</h3>
            <span class="card-head-btn mono-meta tabular-nums text-muted">{{ sessions.length ? `共 ${sessions.length} 场` : '尚未开启' }}</span>
          </div>
          <div v-if="sessions.length" class="session-strip">
            <div v-for="s in sessions" :key="s.session_id" class="session-row">
              <div class="session-left">
                <span class="session-title truncate" :title="s.session_title">{{ s.session_title }}</span>
                <span
                  class="session-window mono-meta tabular-nums text-muted truncate"
                  :title="`窗口：${formatDateRange(s.valid_from, s.valid_until)}`"
                >
                  窗口：{{ formatDateRange(s.valid_from, s.valid_until) }}
                </span>
              </div>
              <div class="session-right">
                <StatusBadge class="drawer-status-badge" :tone="sessMeta(s.session_status).tone" :label="sessMeta(s.session_status).label" size="sm" />
              </div>
            </div>
          </div>
          <EmptyState
            v-else
            variant="ledger"
            compact
            title="暂未开启现场签到"
            description="活动开始后，组织班委将开启签到窗口并公布现场核验方式"
          />
        </article>

        <article class="detail-card">
          <div class="card-head-row">
            <h3 class="card-heading">我的报名与考勤明细</h3>
            <StatusBadge class="drawer-status-badge" :tone="myAttStatusMeta.tone" :label="myAttStatusMeta.label" dot size="sm" />
          </div>

          <div class="hairline-grid student-status-grid">
            <div class="student-status-cell">
              <span class="mono-meta text-muted">报名状态</span>
              <div class="student-status-val">
                <StatusBadge class="drawer-status-badge" :tone="myRegStatusMeta.tone" :label="myRegStatusMeta.label" size="sm" />
                <span v-if="myRegistrationRecord?.registered_at" class="mono-meta tabular-nums text-muted whitespace-nowrap">
                  {{ formatDateTime(myRegistrationRecord.registered_at) }}
                </span>
              </div>
            </div>
            <div class="student-status-cell">
              <span class="mono-meta text-muted">考勤核验与积分</span>
              <div class="student-status-val">
                <strong class="mono-meta whitespace-nowrap">{{ myAttStatusMeta.label }}</strong>
                <span v-if="myAttendanceRecord && Number(myAttendanceRecord.points_awarded) > 0" class="mono-meta tabular-nums text-jade whitespace-nowrap">
                  +{{ myAttendanceRecord.points_awarded }} 分
                </span>
                <span v-else-if="myAttendanceRecord?.checkin_time" class="mono-meta tabular-nums text-muted whitespace-nowrap">
                  {{ formatDateTime(myAttendanceRecord.checkin_time) }}
                </span>
              </div>
            </div>
          </div>

          <div
            v-if="myAttendanceRecord && isLeave(myAttendanceRecord.attendance_status)"
            class="leave-banner"
          >
            <StatusBadge class="drawer-status-badge" tone="brass" label="公假自动免签" dot size="sm" />
            <span class="leave-banner-note" :title="formatLeaveNote(myAttendanceRecord)">
              {{ formatLeaveNote(myAttendanceRecord) }}
            </span>
          </div>

          <p class="privacy-footnote mono-meta">
            依据班级事务隐私保护规则，全班同学考勤明细、缺勤记录及请假审批联单仅对组织班委与指导教师开放。
          </p>
        </article>
      </section>

      <section v-else-if="!effectiveIsStudent && resolvedActiveTab === 'attendance'" class="tab-pane">
        <div class="hairline-grid att-counter-grid">
          <div class="att-counter-cell is-jade">
            <span class="att-counter-label">正常出席</span>
            <strong class="att-counter-val tabular-nums">{{ normalPresentCount }}</strong>
          </div>
          <div class="att-counter-cell is-tech">
            <span class="att-counter-label">迟到</span>
            <strong class="att-counter-val tabular-nums">{{ lateCount }}</strong>
          </div>
          <div class="att-counter-cell is-brass">
            <span class="att-counter-label">公假免签</span>
            <strong class="att-counter-val tabular-nums">{{ leaveCount }}</strong>
          </div>
          <div class="att-counter-cell is-accent">
            <span class="att-counter-label">未到/缺勤</span>
            <strong class="att-counter-val tabular-nums">{{ absentCount }}</strong>
          </div>
        </div>

        <div v-if="sessions.length" class="session-strip">
          <div v-for="s in sessions" :key="s.session_id" class="session-row">
            <div class="session-left">
              <span class="session-title truncate" :title="s.session_title">{{ s.session_title }}</span>
              <span
                class="session-window mono-meta tabular-nums text-muted truncate"
                :title="formatSessionWindowMeta(s)"
              >
                {{ formatSessionWindowMeta(s) }}
              </span>
            </div>
            <div class="session-right">
              <span v-if="s.checkin_code" class="code-chip mono-meta tabular-nums">口令 {{ s.checkin_code }}</span>
              <StatusBadge class="drawer-status-badge" :tone="sessMeta(s.session_status).tone" :label="sessMeta(s.session_status).label" size="sm" />
            </div>
          </div>
        </div>

        <EmptyState
          v-if="!attendanceList.length"
          variant="ledger"
          compact
          title="暂无考勤明细"
          description="开启现场签到或完成考勤结算后，出勤与公假免签记录将显示在这里"
        />

        <div v-else class="ed-table-wrap drawer-table-scroll">
          <table class="ed-table detail-table detail-table--attendance">
            <colgroup>
              <col class="col-att-no" />
              <col class="col-att-name" />
              <col class="col-att-status" />
              <col class="col-att-time" />
              <col class="col-att-pts" />
              <col class="col-att-note" />
            </colgroup>
            <thead>
              <tr>
                <th>学号</th>
                <th>姓名</th>
                <th>考勤状态</th>
                <th>核验时间</th>
                <th class="num-col">积分</th>
                <th>说明 / 请假联单</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in attendanceList"
                :key="row.checkin_id || `${row.session_id}-${row.student_id}`"
                :class="{
                  'is-leave-row': isLeave(row.attendance_status),
                  'is-absent-row': isAbsent(row.attendance_status),
                }"
              >
                <td class="mono-meta tabular-nums text-secondary">
                  <span class="roster-cell-clip roster-time-text truncate" :title="row.student_no">
                    {{ row.student_no }}
                  </span>
                </td>
                <td>
                  <div
                    class="roster-name-cell"
                    :title="
                      row.position_name
                        ? `${row.real_name || row.student_name}（${row.position_name}）`
                        : row.real_name || row.student_name
                    "
                  >
                    <span class="name-main truncate" :title="row.real_name || row.student_name">
                      {{ row.real_name || row.student_name }}
                    </span>
                    <span v-if="row.position_name" class="pos-sub truncate" :title="row.position_name">
                      {{ row.position_name }}
                    </span>
                  </div>
                </td>
                <td>
                  <StatusBadge
                    class="drawer-status-badge"
                    :tone="attMeta(row.attendance_status).tone"
                    :label="attMeta(row.attendance_status).label"
                    dot
                    size="sm"
                  />
                </td>
                <td class="mono-meta tabular-nums text-secondary">
                  <span
                    class="roster-cell-clip roster-time-text truncate"
                    :title="row.checkin_time ? formatDateTime(row.checkin_time) : '系统结算'"
                  >
                    {{ row.checkin_time ? formatDateTime(row.checkin_time) : '系统结算' }}
                  </span>
                </td>
                <td class="num-col tabular-nums whitespace-nowrap">
                  <span v-if="Number(row.points_awarded) > 0" class="text-jade">+{{ row.points_awarded }}</span>
                  <span v-else class="text-muted">0</span>
                </td>
                <td>
                  <div
                    v-if="isLeave(row.attendance_status)"
                    class="leave-note-pill truncate"
                    :title="formatLeaveNote(row)"
                  >
                    {{ formatLeaveNote(row) }}
                  </div>
                  <span
                    v-else
                    class="note-text roster-cell-clip truncate"
                    :title="row.operator_note || row.remark || '—'"
                  >
                    {{ row.operator_note || row.remark || '—' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-else-if="!effectiveIsStudent && resolvedActiveTab === 'registrations'" class="tab-pane">
        <div class="hairline-grid reg-counter-grid">
          <div class="att-counter-cell is-jade">
            <span class="att-counter-label">有效报名</span>
            <strong class="att-counter-val tabular-nums">{{ activeRegCount }} / {{ maxParticipants }}</strong>
          </div>
          <div class="att-counter-cell is-tech">
            <span class="att-counter-label">名额占满率</span>
            <strong class="att-counter-val tabular-nums">{{ fillRatePct }}%</strong>
          </div>
          <div class="att-counter-cell">
            <span class="att-counter-label">已取消记录</span>
            <strong class="att-counter-val tabular-nums">{{ cancelledRegCount }}</strong>
          </div>
        </div>

        <EmptyState
          v-if="!registrations.length"
          variant="document"
          compact
          title="暂无报名记录"
          description="学生提交在线报名后将实时同步至本班名册"
        />
        <div v-else class="ed-table-wrap drawer-table-scroll">
          <table class="ed-table detail-table detail-table--registrations">
            <colgroup>
              <col class="col-reg-no" />
              <col class="col-reg-name" />
              <col class="col-reg-status" />
              <col class="col-reg-time" />
              <col class="col-reg-remark" />
            </colgroup>
            <thead>
              <tr>
                <th>学号</th>
                <th>姓名</th>
                <th>状态</th>
                <th>报名时间</th>
                <th>备注</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="reg in registrations" :key="reg.reg_id || reg.student_id">
                <td class="mono-meta tabular-nums text-secondary">
                  <span class="roster-cell-clip roster-time-text truncate" :title="reg.student_no">
                    {{ reg.student_no }}
                  </span>
                </td>
                <td>
                  <div
                    class="roster-name-cell"
                    :title="
                      reg.position_name
                        ? `${reg.real_name || reg.student_name}（${reg.position_name}）`
                        : reg.real_name || reg.student_name
                    "
                  >
                    <span class="name-main truncate" :title="reg.real_name || reg.student_name">
                      {{ reg.real_name || reg.student_name }}
                    </span>
                    <span v-if="reg.position_name" class="pos-sub truncate" :title="reg.position_name">
                      {{ reg.position_name }}
                    </span>
                  </div>
                </td>
                <td>
                  <StatusBadge
                    class="drawer-status-badge"
                    :tone="regMeta(reg.reg_status).tone"
                    :label="regMeta(reg.reg_status).label"
                    size="sm"
                  />
                </td>
                <td class="mono-meta tabular-nums text-secondary">
                  <span
                    class="roster-cell-clip roster-time-text truncate"
                    :title="formatDateTime(reg.registered_at)"
                  >
                    {{ formatDateTime(reg.registered_at) }}
                  </span>
                </td>
                <td>
                  <span
                    class="note-text roster-cell-clip truncate"
                    :title="reg.apply_remark || '—'"
                  >
                    {{ reg.apply_remark || '—' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-else class="tab-pane">
        <div class="summary-section-head">
          <span class="mono-meta text-muted">活动总结</span>
          <span v-if="effectiveIsTeacher" class="mono-meta text-muted">教师督导只读</span>
        </div>

        <form v-if="effectiveCanManage && editingSummary" class="summary-form" @submit.prevent="handleSaveSummarySubmit">
          <div class="form-grid-2">
            <div class="field">
              <label for="act-sum-actual" class="field-label">实际到场（人）</label>
              <input
                id="act-sum-actual"
                v-model.number="summaryForm.actual_participants"
                name="actual_participants"
                type="number"
                inputmode="numeric"
                autocomplete="off"
                min="0"
                class="ed-input tabular-nums"
              />
            </div>
            <div class="field">
              <label for="act-sum-rate" class="field-label">出勤率（%）</label>
              <input
                id="act-sum-rate"
                v-model.number="summaryForm.attendance_rate"
                name="attendance_rate"
                type="number"
                inputmode="decimal"
                autocomplete="off"
                step="0.01"
                min="0"
                max="100"
                class="ed-input tabular-nums"
              />
            </div>
            <div class="field">
              <label for="act-sum-expense" class="field-label">实际支出（元）</label>
              <input
                id="act-sum-expense"
                v-model.number="summaryForm.actual_expense"
                name="actual_expense"
                type="number"
                inputmode="decimal"
                autocomplete="off"
                step="0.01"
                min="0"
                class="ed-input tabular-nums"
              />
            </div>
            <div class="field">
              <label for="act-sum-score" class="field-label">满意度评分（0-5）</label>
              <input
                id="act-sum-score"
                v-model.number="summaryForm.satisfaction_score"
                name="satisfaction_score"
                type="number"
                inputmode="decimal"
                autocomplete="off"
                step="0.1"
                min="0"
                max="5"
                class="ed-input tabular-nums"
              />
            </div>
          </div>
          <div class="field">
            <label for="act-sum-highlights" class="field-label">成果亮点摘要 *</label>
            <input
              id="act-sum-highlights"
              v-model="summaryForm.highlights"
              name="highlights"
              type="text"
              autocomplete="off"
              class="ed-input"
              required
            />
          </div>
          <div class="field">
            <label for="act-sum-content" class="field-label">活动总结正文 *</label>
            <textarea
              id="act-sum-content"
              v-model="summaryForm.summary_content"
              name="summary_content"
              class="ed-textarea"
              rows="5"
              required
            />
          </div>
          <div class="field">
            <label for="act-sum-attach" class="field-label">归档附件名</label>
            <input
              id="act-sum-attach"
              v-model="summaryForm.attachment_name"
              name="attachment_name"
              type="text"
              autocomplete="off"
              spellcheck="false"
              class="ed-input"
              placeholder="可选：活动纪要或资料包文件名…"
            />
          </div>
          <div class="sum-actions">
            <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="emit('cancel-edit-summary')">
              取消
            </button>
            <button type="submit" class="ed-btn ed-btn--ink ed-btn--sm" :disabled="savingSummary">
              {{ savingSummary ? '保存中…' : '保存活动总结' }}
            </button>
          </div>
        </form>

        <template v-else-if="summary">
          <div class="hairline-grid sum-kpi-grid">
            <div class="sum-kpi-cell">
              <span class="mono-meta text-muted">实际到场</span>
              <strong class="sum-kpi-val tabular-nums">{{ summary.actual_participants }} 人</strong>
            </div>
            <div class="sum-kpi-cell">
              <span class="mono-meta text-muted">出勤率</span>
              <strong class="sum-kpi-val text-accent tabular-nums">{{ summary.attendance_rate }}%</strong>
            </div>
            <div class="sum-kpi-cell">
              <span class="mono-meta text-muted">实际支出</span>
              <strong class="sum-kpi-val tabular-nums">{{ formatMoney(summary.actual_expense) }}</strong>
            </div>
            <div class="sum-kpi-cell">
              <span class="mono-meta text-muted">满意度评分</span>
              <strong class="sum-kpi-val text-jade tabular-nums">{{ summary.satisfaction_score }} / 5.0</strong>
            </div>
          </div>

          <article class="sum-article">
            <h3 class="sum-highlights">{{ summary.highlights }}</h3>
            <p class="sum-prose">{{ summary.summary_content }}</p>
            <footer class="sum-meta mono-meta text-muted">
              <span class="sum-meta-author">归档：{{ summary.author_position ? `${summary.author_position} · ` : '' }}{{ summary.author_name || '班委' }}</span>
              <span class="tabular-nums whitespace-nowrap">{{ formatDateTime(summary.published_at) }}</span>
            </footer>
            <p
              v-if="summary.attachment_name"
              class="sum-attach mono-meta truncate"
              :title="summary.attachment_name"
            >
              归档附件：{{ summary.attachment_name }}
            </p>
          </article>

          <div v-if="effectiveCanManage" class="sum-actions">
            <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="emit('start-edit-summary')">
              <Pencil :size="13" aria-hidden="true" />
              <span>编辑总结</span>
            </button>
          </div>
        </template>

        <EmptyState
          v-else
          variant="document"
          compact
          title="尚未归档活动总结"
          :description="effectiveCanManage ? '活动结束后可在此记录实际到场、实际支出、满意度与活动总结' : '活动结束后，组织班委将在此归档活动总结'"
        >
          <template v-if="effectiveCanManage" #action>
            <button type="button" class="ed-btn ed-btn--ink ed-btn--sm" @click="emit('start-edit-summary')">
              <Pencil :size="13" aria-hidden="true" />
              <span>编辑总结</span>
            </button>
          </template>
        </EmptyState>
      </section>
    </div>

    <template v-if="!loading && detail && activity && effectiveCanManage" #footer>
      <div class="drawer-manage-footer">
        <div class="manage-footer-left">
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            @click="emit('edit-activity', activity)"
          >
            <Pencil :size="13" aria-hidden="true" />
            <span>修改活动信息</span>
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="!canCancelActivity"
            :title="canCancelActivity ? '取消本次活动并停止报名' : '当前状态不可重复取消'"
            @click="emit('cancel-activity', activity)"
          >
            <Ban :size="13" aria-hidden="true" />
            <span>取消活动</span>
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--ghost ed-btn--sm manage-delete-btn"
            @click="emit('delete-activity', activity)"
          >
            <Trash2 :size="13" aria-hidden="true" />
            <span>删除活动</span>
          </button>
        </div>
        <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="emit('close')">
          关闭
        </button>
      </div>
    </template>
  </BaseDrawer>
</template>

<style scoped>
.drawer-stack,
.tab-pane,
.summary-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
  max-width: 100%;
}

.drawer-status-badge {
  white-space: nowrap;
  flex-shrink: 0;
}

.drawer-table-scroll {
  max-height: 380px;
  overflow: auto;
  border: 1px solid var(--hairline);
}

.detail-table {
  width: 100%;
  table-layout: fixed;
}

.col-att-no {
  width: 88px;
}

.col-att-name {
  width: 98px;
}

.col-att-status {
  width: 112px;
}

.col-att-time {
  width: 122px;
}

.col-att-pts {
  width: 44px;
}

.col-att-note {
  width: auto;
}

.col-reg-no {
  width: 94px;
}

.col-reg-name {
  width: 118px;
}

.col-reg-status {
  width: 104px;
}

.col-reg-time {
  width: 126px;
}

.col-reg-remark {
  width: auto;
}

.detail-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 8px 8px;
  overflow: hidden;
  border-top: none;
  box-shadow: 0 1px 0 var(--border-brand-navy);
}

.detail-table tbody td {
  padding: 8px 8px;
  font-size: 13px;
  overflow: hidden;
}

.detail-table thead th:first-child,
.detail-table tbody td:first-child {
  padding-left: 10px;
}

.detail-table thead th:last-child,
.detail-table tbody td:last-child {
  padding-right: 10px;
}

.roster-cell-clip {
  display: block;
  max-width: 100%;
  min-width: 0;
}

.roster-time-text {
  font-size: 11.5px;
  letter-spacing: 0;
}

.roster-name-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.sk-band {
  height: 132px;
}

.sk-line {
  height: 36px;
  width: 60%;
}

.sk-table {
  height: 220px;
}

.stage-band {
  padding: 16px 18px;
  border: 1px solid var(--border-default);
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.stage-meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
}

.stage-meta-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.stage-label {
  font-size: 11px;
  color: var(--stage-muted);
  letter-spacing: 0.04em;
}

.stage-val {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--stage-ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-kpi-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--stage-hairline);
}

.stage-kpi {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.stage-num {
  font-size: 17px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--stage-ink);
  line-height: 1.25;
}

.stage-num.is-jade {
  color: var(--jade-bright);
}

.stage-num.is-brass {
  color: var(--brass-bright);
}

.teacher-audit-banner {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 14px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
}

.teacher-audit-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
  margin-top: 2px;
}

.teacher-audit-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--ink-secondary);
}

.teacher-audit-copy strong {
  color: var(--tech-blue);
  font-weight: 600;
}

.detail-card {
  padding: 16px 18px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.card-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.card-heading {
  margin: 0;
  min-width: 0;
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.card-head-meta {
  min-width: 0;
  max-width: 100%;
}

.card-head-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.meta-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
}

.capacity-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.capacity-title-wrap {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.capacity-nums {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.capacity-sep {
  color: var(--ink-muted);
}

.capacity-track {
  width: 100%;
  height: 7px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  overflow: hidden;
}

.capacity-fill {
  height: 100%;
  background-color: var(--jade);
  transition: width 220ms var(--ease-out-quart);
}

.capacity-fill.is-full {
  background-color: var(--accent);
}

.overview-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.overview-cell {
  padding: 12px 14px;
  background-color: var(--bg-subtle);
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.overview-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.overview-value {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.overview-sub {
  font-weight: 500;
  color: var(--ink-secondary);
}

.desc-prose {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ink-secondary);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.student-snapshot-card {
  background-color: var(--bg-subtle);
}

.student-status-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.student-status-cell {
  padding: 12px 14px;
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.student-status-val {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  color: var(--ink-primary);
}

.leave-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
}

.leave-banner-note {
  min-width: 0;
  font-size: 12.5px;
  color: var(--brass);
  font-weight: 500;
}

.privacy-footnote {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-muted);
  padding-top: 2px;
}

.att-counter-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.reg-counter-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.att-counter-cell {
  padding: 12px 14px;
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  border-top: 2px solid var(--border-default);
}

.att-counter-cell.is-jade {
  border-top-color: var(--jade);
}

.att-counter-cell.is-tech {
  border-top-color: var(--tech-blue);
}

.att-counter-cell.is-brass {
  border-top-color: var(--brass);
}

.att-counter-cell.is-accent {
  border-top-color: var(--accent);
}

.att-counter-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.att-counter-val {
  font-family: var(--font-mono);
  font-size: 18px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--ink-primary);
}

.att-counter-cell.is-jade .att-counter-val {
  color: var(--jade);
}

.att-counter-cell.is-tech .att-counter-val {
  color: var(--tech-blue);
}

.att-counter-cell.is-brass .att-counter-val {
  color: var(--brass);
}

.att-counter-cell.is-accent .att-counter-val {
  color: var(--accent);
}

.session-strip {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.session-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
}

.session-left {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1 1 200px;
  min-width: 0;
}

.session-title {
  display: block;
  max-width: 100%;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.session-window {
  display: block;
  max-width: 100%;
}

.session-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
  white-space: nowrap;
}

.code-chip {
  padding: 2px 8px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
  flex-shrink: 0;
}

.name-main {
  display: block;
  max-width: 100%;
  font-weight: 600;
  color: var(--ink-primary);
}

.pos-sub {
  display: block;
  max-width: 100%;
  font-size: 11px;
  line-height: 1.25;
  color: var(--ink-muted);
}

.note-text {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.ed-table tbody tr.is-leave-row td {
  background-color: var(--brass-soft);
}

.ed-table tbody tr.is-absent-row td {
  background-color: var(--accent-soft);
}

.leave-note-pill {
  display: block;
  max-width: 100%;
  padding: 2px 7px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--brass);
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
}

.summary-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
}

.sum-kpi-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.sum-kpi-cell {
  background-color: var(--bg-subtle);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.sum-kpi-val {
  font-family: var(--font-mono);
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-primary);
}

.sum-article {
  padding: 16px 18px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.sum-highlights {
  margin: 0;
  font-family: var(--font-display);
  font-size: 17px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.sum-prose {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.68;
  color: var(--ink-secondary);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.sum-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  flex-wrap: wrap;
  min-width: 0;
  padding-top: 10px;
  border-top: 1px solid var(--border-default);
  font-size: 12px;
}

.sum-meta-author {
  min-width: 0;
}

.sum-attach {
  margin: 0;
  max-width: 100%;
  font-size: 12px;
  color: var(--jade);
}

.sum-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.sum-actions > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.drawer-manage-footer {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.drawer-manage-footer > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.manage-footer-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.manage-footer-left > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.manage-delete-btn {
  color: var(--accent);
}

.manage-delete-btn:hover:not(:disabled) {
  background-color: var(--accent-soft);
  color: var(--accent-ink);
  border-color: var(--accent-border);
}

@media (max-width: 620px) {
  .detail-table--attendance {
    min-width: 560px;
  }

  .detail-table--registrations {
    min-width: 520px;
  }
}

@media (max-width: 560px) {
  .stage-band {
    padding: 14px;
  }

  .stage-meta-grid,
  .overview-grid,
  .student-status-grid,
  .reg-counter-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .stage-num {
    font-size: 15px;
  }

  .att-counter-grid,
  .sum-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
