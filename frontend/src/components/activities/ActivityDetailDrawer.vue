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
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import ActivityAttendanceTab from './ActivityAttendanceTab.vue'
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
  'attendance-adjusted',
  'open-projector',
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
const waitlistRoster = computed(() => (effectiveIsStudent.value ? [] : props.detail?.waitlist_roster || []))
const waitlistCount = computed(() =>
  clampNumber(
    props.detail?.waitlist_count ?? activity.value?.waitlist_count,
    0,
    Number.MAX_SAFE_INTEGER,
    waitlistRoster.value.length,
  ),
)
const myWaitlistStatus = computed(() =>
  String(props.detail?.my_waitlist_status || activity.value?.my_waitlist_status || '').toUpperCase(),
)
const myWaitlistPosition = computed(() => {
  const n = Number(props.detail?.my_waitlist_position ?? activity.value?.my_waitlist_position)
  return Number.isFinite(n) && n >= 1 ? Math.floor(n) : null
})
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
const REG_MAP = {
  REGISTERED: { label: '已报名', tone: 'tech' },
  CHECKED_IN: { label: '已核验入场', tone: 'jade' },
  CANCELLED: { label: '已取消', tone: 'muted' },
}

const actMeta = (s) => ACT_MAP[String(s || '').toUpperCase()] || { label: '已结束', tone: 'muted' }
const regMeta = (s) => REG_MAP[String(s || '').toUpperCase()] || { label: '已取消', tone: 'muted' }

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

function handleSaveSummarySubmit() {
  if (!effectiveCanManage.value || props.savingSummary) return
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
        :pulse="false"
        size="sm"
      />
    </template>

    <div v-if="loading" class="drawer-stack">
      <SkeletonLoader variant="kpi-row" :count="2" label="正在加载活动详情…" />
      <SkeletonLoader variant="table" :count="4" label="正在加载活动明细…" />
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
        aria-label="活动详情板块切换"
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
          <div
            class="capacity-track"
            role="progressbar"
            :aria-valuenow="fillRatePct"
            aria-valuemin="0"
            aria-valuemax="100"
            aria-label="活动报名名额占满率"
          >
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
              aria-label="切换到我的考勤与签到窗口标签页"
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
                <StatusBadge
                  v-if="myWaitlistStatus === 'WAITING'"
                  class="drawer-status-badge"
                  tone="brass"
                  dot
                  :pulse="false"
                  :label="myWaitlistPosition ? `候补第 ${myWaitlistPosition} 位` : '候补排队中'"
                  size="sm"
                />
                <StatusBadge
                  v-else-if="myWaitlistStatus === 'PROMOTED'"
                  class="drawer-status-badge"
                  tone="jade"
                  label="候补已转正"
                  size="sm"
                />
                <span v-if="myRegistrationRecord?.registered_at" class="mono-meta tabular-nums text-muted whitespace-nowrap">
                  {{ formatDateTime(myRegistrationRecord.registered_at) }}
                </span>
              </div>
            </div>
            <div class="student-status-cell">
              <span class="mono-meta text-muted">考勤核验</span>
              <div class="student-status-val">
                <StatusBadge class="drawer-status-badge" :tone="myAttStatusMeta.tone" :label="myAttStatusMeta.label" dot :pulse="false" size="sm" />
                <span v-if="myAttendanceRecord && Number(myAttendanceRecord.points_awarded) > 0" class="mono-meta tabular-nums text-jade whitespace-nowrap">
                  +{{ myAttendanceRecord.points_awarded }} 分
                </span>
              </div>
            </div>
          </div>
        </article>
      </section>

      <ActivityAttendanceTab
        v-else-if="resolvedActiveTab === 'attendance'"
        :open="open"
        :activity="activity"
        :sessions="sessions"
        :attendance-list="attendanceList"
        :registrations="registrations"
        :is-student="effectiveIsStudent"
        :can-manage="effectiveCanManage"
        :is-teacher="effectiveIsTeacher"
        :my-registration-record="myRegistrationRecord"
        :my-attendance-record="myAttendanceRecord"
        :my-reg-status-meta="myRegStatusMeta"
        :my-att-status-meta="myAttStatusMeta"
        @attendance-adjusted="emit('attendance-adjusted', $event)"
        @open-projector="(act, sess) => emit('open-projector', act, sess)"
      />

      <section v-else-if="!effectiveIsStudent && resolvedActiveTab === 'registrations'" class="tab-pane">
        <div class="hairline-grid reg-counter-grid reg-counter-grid--4">
          <div class="att-counter-cell is-jade">
            <span class="att-counter-label">有效报名</span>
            <strong class="att-counter-val tabular-nums">{{ activeRegCount }} / {{ maxParticipants }}</strong>
          </div>
          <div class="att-counter-cell is-tech">
            <span class="att-counter-label">名额占满率</span>
            <strong class="att-counter-val tabular-nums">{{ fillRatePct }}%</strong>
          </div>
          <div class="att-counter-cell is-brass">
            <span class="att-counter-label">候补排队</span>
            <strong class="att-counter-val tabular-nums">{{ waitlistCount }} 人</strong>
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
          description="同学提交在线报名后，名单将实时同步至本班报名名册。"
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

        <article v-if="!effectiveIsStudent" class="detail-card waitlist-roster-card">
          <div class="card-head-row">
            <h3 class="card-heading">候补排队名单（按入队先后顺序）</h3>
            <StatusBadge
              class="drawer-status-badge"
              :tone="waitlistRoster.length ? 'brass' : 'muted'"
              :label="waitlistRoster.length ? `共 ${waitlistRoster.length} 人排队` : '暂无候补'"
              size="sm"
            />
          </div>

          <EmptyState
            v-if="!waitlistRoster.length"
            variant="document"
            compact
            title="当前暂无候补排队同学"
            description="活动满员后，同学加入候补将按入队先后顺次排列；如有空余名额，系统将自动为首位同学递补转正。"
          />

          <div v-else class="ed-table-wrap drawer-table-scroll drawer-table-scroll--compact">
            <table class="ed-table detail-table detail-table--waitlist">
              <colgroup>
                <col class="col-wl-pos" />
                <col class="col-wl-name" />
                <col class="col-wl-no" />
                <col class="col-wl-time" />
                <col class="col-wl-note" />
              </colgroup>
              <thead>
                <tr>
                  <th>顺位</th>
                  <th>姓名</th>
                  <th>学号</th>
                  <th>入队时间</th>
                  <th>候补说明</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(wl, idx) in waitlistRoster" :key="wl.waitlist_id || wl.student_id">
                  <td class="mono-meta tabular-nums">
                    <span class="wl-rank-chip">#{{ wl.queue_pos || idx + 1 }}</span>
                  </td>
                  <td>
                    <span class="name-main truncate" :title="wl.real_name || wl.student_name">
                      {{ wl.real_name || wl.student_name }}
                    </span>
                  </td>
                  <td class="mono-meta tabular-nums text-secondary">
                    <span class="roster-cell-clip roster-time-text truncate" :title="wl.student_no">
                      {{ wl.student_no }}
                    </span>
                  </td>
                  <td class="mono-meta tabular-nums text-secondary">
                    <span
                      class="roster-cell-clip roster-time-text truncate"
                      :title="formatDateTime(wl.joined_at)"
                    >
                      {{ formatDateTime(wl.joined_at) }}
                    </span>
                  </td>
                  <td>
                    <span class="note-text roster-cell-clip truncate" :title="wl.queue_note || '—'">
                      {{ wl.queue_note || '—' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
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
                :disabled="savingSummary"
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
                :disabled="savingSummary"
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
                :disabled="savingSummary"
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
                :disabled="savingSummary"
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
              :disabled="savingSummary"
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
              :disabled="savingSummary"
              required
              @keydown.ctrl.enter.prevent="handleSaveSummarySubmit"
              @keydown.meta.enter.prevent="handleSaveSummarySubmit"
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
              :disabled="savingSummary"
              class="ed-input"
              placeholder="可选：活动纪要或资料包文件名…"
            />
          </div>
          <div class="sum-actions">
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              :disabled="savingSummary"
              @click="emit('cancel-edit-summary')"
            >
              取消
            </button>
            <button
              type="submit"
              class="ed-btn ed-btn--ink ed-btn--sm"
              :disabled="savingSummary"
              :aria-busy="savingSummary"
            >
              {{ savingSummary ? '正在保存…' : '保存活动总结' }}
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
          :description="effectiveCanManage ? '活动结束后，可在此归档实际到场人数、经费支出、满意度评价与活动纪要。' : '活动结束后，组织班委将在此归档活动纪要与成效总结。'"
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

    <EmptyState
      v-else
      variant="document"
      compact
      title="暂未获取到活动详情"
      description="该活动信息可能已更新或暂不可访问，请关闭抽屉后刷新列表查看。"
    />

    <template v-if="!loading && detail && activity && effectiveCanManage" #footer>
      <div class="drawer-manage-footer">
        <div class="manage-footer-left">
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="savingSummary"
            :aria-label="`修改活动「${activity.title}」信息`"
            @click="emit('edit-activity', activity)"
          >
            <Pencil :size="13" aria-hidden="true" />
            <span>修改活动信息</span>
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="!canCancelActivity || savingSummary"
            :title="canCancelActivity ? '取消本次活动并停止报名' : '当前活动已结束或已取消，无需再次取消'"
            :aria-label="`取消活动「${activity.title}」`"
            @click="emit('cancel-activity', activity)"
          >
            <Ban :size="13" aria-hidden="true" />
            <span>取消活动</span>
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--ghost ed-btn--sm manage-delete-btn"
            :disabled="savingSummary"
            :aria-label="`删除活动「${activity.title}」`"
            @click="emit('delete-activity', activity)"
          >
            <Trash2 :size="13" aria-hidden="true" />
            <span>删除活动</span>
          </button>
        </div>
        <button
          type="button"
          class="ed-btn ed-btn--ghost ed-btn--sm"
          aria-label="关闭活动详情抽屉"
          @click="emit('close')"
        >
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

.drawer-table-scroll--compact {
  max-height: 260px;
}

.detail-table {
  width: 100%;
  table-layout: fixed;
}

.col-wl-pos {
  width: 58px;
}

.col-wl-name {
  width: 96px;
}

.col-wl-no {
  width: 94px;
}

.col-wl-time {
  width: 122px;
}

.col-wl-note {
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
  font-size: 11.5px;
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
  background-color: var(--bg-canvas);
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
  background-color: var(--bg-canvas);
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
  background-color: var(--bg-canvas);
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

.waitlist-roster-card {
  border-top: 2px solid var(--brass);
}

.wl-rank-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 30px;
  padding: 2px 6px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  color: var(--brass);
  font-size: 12px;
  font-weight: 700;
}

.reg-counter-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.reg-counter-grid.reg-counter-grid--4 {
  grid-template-columns: repeat(4, minmax(0, 1fr));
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

.name-main {
  display: block;
  max-width: 100%;
  font-weight: 600;
  color: var(--ink-primary);
}

.pos-sub {
  display: block;
  max-width: 100%;
  font-size: 11.5px;
  line-height: 1.25;
  color: var(--ink-muted);
}

.note-text {
  font-size: 12.5px;
  color: var(--ink-secondary);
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
  background-color: var(--bg-canvas);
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
  .detail-table--registrations,
  .detail-table--waitlist {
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

  .reg-counter-grid.reg-counter-grid--4 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .stage-num {
    font-size: 15px;
  }

  .sum-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
