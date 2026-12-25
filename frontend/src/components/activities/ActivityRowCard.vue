<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  FileText,
  MapPin,
  Monitor,
  Pencil,
  Ticket,
  Timer,
  UserMinus,
  UserPlus,
} from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import { clampNumber, formatCountdown } from '../../utils/format'
import { getCappedStaggerMs } from '../../composables/useMotion'

const props = defineProps({
  activity: { type: Object, required: true },
  index: { type: Number, default: 0 },
  canParticipate: { type: Boolean, default: false },
  canSettle: { type: Boolean, default: false },
  isCommittee: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  checkinCode: { type: String, default: '' },
  busyMap: { type: Object, default: () => ({}) },
  highlighted: { type: Boolean, default: false },
  countdownSeconds: { type: [Number, String], default: null },
})

const emit = defineEmits([
  'update:checkinCode',
  'checkin',
  'quick-checkin',
  'settle',
  'register',
  'cancel',
  'join-waitlist',
  'leave-waitlist',
  'open-session',
  'open-projector',
  'open-detail',
  'open-summary',
  'open-pass',
  'edit',
])

const WEEKDAY_NAMES = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const ATT_MAP = {
  PRESENT: '已核验入场',
  LATE: '已核验入场 · 迟到',
  LEAVE: '公假免签',
  ABSENT: '缺勤未签',
}
const CAT_LABELS = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']

function parseLocalTime(raw) {
  if (!raw) return null
  const m = String(raw)
    .trim()
    .match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s](\d{1,2}):(\d{1,2}))?/)
  if (!m) return null
  const year = Number(m[1])
  const month = Number(m[2])
  const day = Number(m[3])
  const hour = m[4] !== undefined ? Number(m[4]) : 0
  const minute = m[5] !== undefined ? Number(m[5]) : 0
  const dt = new Date(year, month - 1, day, hour, minute)
  if (Number.isNaN(dt.getTime())) return null
  const pad = (n) => String(n).padStart(2, '0')
  return {
    mm: pad(month),
    dd: pad(day),
    hhmm: `${pad(hour)}:${pad(minute)}`,
    weekday: WEEKDAY_NAMES[dt.getDay()] || '',
  }
}

const activityStatus = computed(() => String(props.activity?.activity_status || 'OPEN').toUpperCase())
const isEnded = computed(() => activityStatus.value === 'ENDED')
const isCancelled = computed(() => activityStatus.value === 'CANCELLED')
const isClosed = computed(() => isEnded.value || isCancelled.value)
const isMandatory = computed(() => Number(props.activity?.is_mandatory) === 1)

const activeSession = computed(() => props.activity?.active_session || null)
const hasActiveCheckin = computed(() => Boolean(props.activity?.has_active_checkin || activeSession.value))

const localElapsedSeconds = ref(0)
let countdownInterval = null

function stopLocalCountdown() {
  if (countdownInterval !== null) {
    clearInterval(countdownInterval)
    countdownInterval = null
  }
}

const rawActivityRemaining = computed(() => {
  const raw = props.activity?.active_session_remaining_seconds ?? activeSession.value?.remaining_seconds
  const n = Number(raw)
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0
})

const hasExternalCountdown = computed(
  () => props.countdownSeconds !== null && props.countdownSeconds !== undefined && props.countdownSeconds !== '',
)

function syncLocalCountdown() {
  if (hasExternalCountdown.value || !hasActiveCheckin.value || rawActivityRemaining.value <= 0) {
    stopLocalCountdown()
    return
  }
  if (countdownInterval === null) {
    countdownInterval = setInterval(() => {
      localElapsedSeconds.value += 1
      if (rawActivityRemaining.value - localElapsedSeconds.value <= 0) {
        stopLocalCountdown()
      }
    }, 1000)
  }
}

watch(
  () => [
    props.activity?.activity_id,
    activeSession.value?.session_id,
    props.activity?.active_session_remaining_seconds,
    activeSession.value?.remaining_seconds,
    props.countdownSeconds,
    hasActiveCheckin.value,
  ],
  () => {
    localElapsedSeconds.value = 0
    syncLocalCountdown()
  },
  { immediate: true },
)

onBeforeUnmount(stopLocalCountdown)

const countdownRemainingSeconds = computed(() => {
  if (!hasActiveCheckin.value) return 0
  if (hasExternalCountdown.value) {
    const n = Number(props.countdownSeconds)
    return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0
  }
  return Math.max(0, rawActivityRemaining.value - localElapsedSeconds.value)
})

const formattedCountdown = computed(() => formatCountdown(countdownRemainingSeconds.value))

const isTeacherRole = computed(
  () => props.isTeacher || (props.canSettle && !props.isCommittee && !props.canParticipate && !props.canManage),
)
const isCommitteeRole = computed(
  () => !isTeacherRole.value && (props.isCommittee || props.canManage || props.canSettle),
)
const isStudentRole = computed(
  () => !isTeacherRole.value && !isCommitteeRole.value && props.canParticipate,
)

const shortCategory = computed(() => {
  const name = String(props.activity?.category_name || '')
  return CAT_LABELS.find((l) => name.includes(l)) || name || '班级活动'
})

const dateStampText = computed(() => {
  const start = parseLocalTime(props.activity?.start_time)
  if (!start) return '近期活动'
  return `${start.mm}月${start.dd}日 ${start.weekday}`
})

const clockSpanText = computed(() => {
  const start = parseLocalTime(props.activity?.start_time)
  const end = parseLocalTime(props.activity?.end_time)
  if (!start) return ''
  return end ? `${start.hhmm}–${end.hhmm}` : start.hhmm
})

const remainingSlots = computed(() => {
  const act = props.activity
  const raw =
    act.remaining_slots != null
      ? Number(act.remaining_slots)
      : Number(act.max_participants || 0) - Number(act.current_participants || 0)
  return clampNumber(raw, 0, Number.MAX_SAFE_INTEGER, 0)
})

const isFullCapacity = computed(
  () => activityStatus.value === 'FULL' || (!isClosed.value && remainingSlots.value <= 0),
)

const cardToneClass = computed(() => {
  if (hasActiveCheckin.value) return 'tone-live'
  if (isClosed.value) return 'tone-ended'
  if (isFullCapacity.value || isMandatory.value) return 'tone-accent'
  return 'tone-tech'
})

const statusBadgeMeta = computed(() => {
  if (hasActiveCheckin.value) return { tone: 'jade', dot: true, label: '签到中' }
  if (isCancelled.value) return { tone: 'muted', dot: false, label: '已取消' }
  if (isEnded.value) return { tone: 'muted', dot: false, label: '已结束' }
  if (isFullCapacity.value) return { tone: 'accent', dot: false, label: '已满员' }
  return { tone: 'jade', dot: true, label: '可报名' }
})

const seatProgressRatio = computed(() => {
  const cur = Number(props.activity?.current_participants || 0)
  const max = Number(props.activity?.max_participants || 0)
  return `${cur} / ${max}`
})

const waitlistCount = computed(() =>
  clampNumber(props.activity?.waitlist_count, 0, Number.MAX_SAFE_INTEGER, 0),
)

const seatProgressHint = computed(() => {
  if (isCancelled.value) return '已取消'
  if (isEnded.value) return '已结束'
  if (isFullCapacity.value) {
    return waitlistCount.value > 0 ? `已满员 · ${waitlistCount.value} 人候补` : '已满员'
  }
  return `余 ${remainingSlots.value} 席`
})

const fillPercent = computed(() => {
  const act = props.activity
  const raw =
    act.fill_rate_pct != null
      ? Number(act.fill_rate_pct)
      : Number(act.max_participants) > 0
        ? (Number(act.current_participants || 0) * 100) / Number(act.max_participants)
        : 0
  return clampNumber(raw, 0, 100, 0)
})

const fillScaleX = computed(() => (fillPercent.value / 100).toFixed(4))
const cardStaggerDelay = computed(() => `${getCappedStaggerMs(props.index, 32, 224)}ms`)

const barToneClass = computed(() => {
  if (isClosed.value) return 'is-ended'
  if (hasActiveCheckin.value) return 'is-live'
  if (isFullCapacity.value || remainingSlots.value <= 2) return 'is-accent'
  return 'is-tech'
})

const myCheckinStatus = computed(() =>
  String(
    props.activity?.my_checkin_status ||
      activeSession.value?.my_attendance_status ||
      props.activity?.latest_session?.my_attendance_status ||
      '',
  ).toUpperCase(),
)

const myCheckinNote = computed(() =>
  String(
    props.activity?.my_checkin_note ||
      activeSession.value?.my_checkin_note ||
      props.activity?.latest_session?.my_checkin_note ||
      '',
  ).trim(),
)

const isAbsentStatus = computed(() => myCheckinStatus.value === 'ABSENT')
const isLeaveStatus = computed(() => myCheckinStatus.value === 'LEAVE')

const attendanceLabel = computed(() => ATT_MAP[myCheckinStatus.value] || '已核验入场')

const myCheckedIn = computed(() => {
  if (props.activity?.my_checked_in) return true
  const reg = String(props.activity?.my_reg_status || '').toUpperCase()
  return reg === 'CHECKED_IN' || myCheckinStatus.value === 'PRESENT' || myCheckinStatus.value === 'LATE'
})

const isRegistered = computed(() => String(props.activity?.my_reg_status || '').toUpperCase() === 'REGISTERED')

const myWaitlistStatus = computed(() => String(props.activity?.my_waitlist_status || '').toUpperCase())
const myWaitlistPosition = computed(() => {
  const n = Number(props.activity?.my_waitlist_position)
  return Number.isFinite(n) && n >= 1 ? Math.floor(n) : null
})
const isWaitlistWaiting = computed(() => myWaitlistStatus.value === 'WAITING')
const isWaitlistPromoted = computed(
  () => myWaitlistStatus.value === 'PROMOTED' && (isRegistered.value || myCheckedIn.value),
)
const canJoinWaitlist = computed(
  () =>
    props.canParticipate &&
    activityStatus.value === 'FULL' &&
    !isClosed.value &&
    !isRegistered.value &&
    !myCheckedIn.value &&
    !isWaitlistWaiting.value,
)
const waitlistBadgeText = computed(() =>
  myWaitlistPosition.value ? `候补第 ${myWaitlistPosition.value} 位` : '候补排队中',
)
const joinWaitlistLabel = computed(() =>
  waitlistCount.value > 0 ? `加入候补（当前 ${waitlistCount.value} 人排队）` : '加入候补',
)

const showStudentCheckinTray = computed(
  () => isStudentRole.value && hasActiveCheckin.value && isRegistered.value && !myCheckedIn.value,
)
const showCommitteeCheckinTray = computed(() => isCommitteeRole.value && hasActiveCheckin.value)
const showTeacherCheckinTray = computed(() => isTeacherRole.value && hasActiveCheckin.value)

const regBusy = computed(() => Boolean(props.busyMap[`reg_${props.activity.activity_id}`]))
const cancelBusy = computed(() => Boolean(props.busyMap[`cancel_${props.activity.activity_id}`]))
const joinWaitlistBusy = computed(() => Boolean(props.busyMap[`wl_join_${props.activity.activity_id}`]))
const leaveWaitlistBusy = computed(() => Boolean(props.busyMap[`wl_leave_${props.activity.activity_id}`]))
const checkinBusy = computed(() => Boolean(activeSession.value && props.busyMap[`chk_${activeSession.value.session_id}`]))
const settleBusy = computed(() => Boolean(activeSession.value && props.busyMap[`settle_${activeSession.value.session_id}`]))

function openDefaultDetail() {
  emit('open-detail', props.activity, isEnded.value ? 'summary' : 'attendance')
}

function handleOpenSummary() {
  emit('open-detail', props.activity, 'summary')
}

function handleCommitteeSelfCheckin() {
  emit('quick-checkin')
}
</script>

<template>
  <article
    :id="`activity-row-${activity.activity_id}`"
    class="activity-poster-card poster-card"
    :class="[
      cardToneClass,
      { 'is-highlighted': highlighted, 'has-live': hasActiveCheckin },
    ]"
    :style="{ '--card-index': index, '--card-stagger-delay': cardStaggerDelay }"
  >
    <header class="card-header-strip">
      <div class="card-date-group">
        <span class="card-date-stamp tabular-nums">{{ dateStampText }}</span>
        <span v-if="clockSpanText" class="card-clock mono-meta tabular-nums">{{ clockSpanText }}</span>
      </div>

      <div class="card-badges">
        <span class="card-cat-label" :title="activity.category_name || shortCategory">{{ shortCategory }}</span>
        <StatusBadge v-if="isMandatory" class="card-badge-chip" tone="accent" size="sm" label="必修" />
        <StatusBadge
          class="card-badge-chip"
          :tone="statusBadgeMeta.tone"
          :dot="statusBadgeMeta.dot"
          :pulse="false"
          size="sm"
          :label="statusBadgeMeta.label"
        />
      </div>
    </header>

    <div class="card-body">
      <div class="card-title-wrap">
        <h3 class="card-heading">
          <button
            type="button"
            class="card-title-btn"
            :title="activity.title"
            @click="openDefaultDetail"
          >
            {{ activity.title }}
          </button>
        </h3>
        <div class="card-pills-row">
          <span class="points-pill mono-meta tabular-nums" :class="{ 'is-accent': isMandatory }">
            +{{ activity.reward_points }} 素拓分
          </span>
          <span
            v-if="countdownRemainingSeconds > 0"
            class="countdown-pill mono-meta tabular-nums"
            role="timer"
            :aria-label="`现场签到剩余 ${formattedCountdown}`"
            :title="`现场签到剩余 ${formattedCountdown}`"
          >
            <span class="countdown-pulse-dot" aria-hidden="true" />
            <Timer :size="12" class="countdown-pill-icon" aria-hidden="true" />
            <span>{{ formattedCountdown }}</span>
          </span>
          <StatusBadge v-if="canParticipate && myCheckedIn" class="card-badge-chip" tone="jade" size="sm">
            <CheckCircle2 :size="12" aria-hidden="true" />
            <span>{{ attendanceLabel }}</span>
          </StatusBadge>
          <StatusBadge
            v-else-if="canParticipate && isLeaveStatus"
            class="card-badge-chip"
            tone="brass"
            size="sm"
            label="公假免签"
            :title="myCheckinNote || '已关联已批请假单，自动免签'"
          />
          <StatusBadge
            v-else-if="canParticipate && isAbsentStatus"
            class="card-badge-chip"
            tone="accent"
            size="sm"
            :title="myCheckinNote || '考勤结算未到/缺勤'"
          >
            <AlertCircle :size="12" aria-hidden="true" />
            <span>缺勤未签</span>
          </StatusBadge>
          <StatusBadge v-else-if="canParticipate && isRegistered" class="card-badge-chip" tone="tech" size="sm" label="已报名" />
          <StatusBadge
            v-else-if="canParticipate && isWaitlistWaiting"
            class="card-badge-chip waitlist-rank-chip"
            tone="brass"
            dot
            :pulse="false"
            size="sm"
            :label="waitlistBadgeText"
          />
          <StatusBadge
            v-if="canParticipate && isWaitlistPromoted"
            class="card-badge-chip waitlist-promoted-chip"
            tone="jade"
            size="sm"
            label="候补已转正"
          />
        </div>
      </div>

      <p class="card-location">
        <MapPin :size="14" class="loc-icon" aria-hidden="true" />
        <span
          class="loc-label truncate"
          :title="activity.location || '深圳大学沧海校区'"
        >
          {{ activity.location || '深圳大学沧海校区' }}
        </span>
      </p>

      <p
        v-if="canParticipate && (isAbsentStatus || isLeaveStatus) && myCheckinNote"
        class="checkin-feedback-note"
        :class="isAbsentStatus ? 'is-absent' : 'is-leave'"
        :title="myCheckinNote"
      >
        <span class="truncate">{{ myCheckinNote }}</span>
      </p>

      <div class="seat-meter">
        <div class="seat-meter-head mono-meta tabular-nums">
          <span class="seat-meter-ratio" :class="barToneClass">{{ seatProgressRatio }} 人</span>
          <span class="seat-meter-hint" :class="barToneClass">{{ seatProgressHint }} · {{ Math.round(fillPercent) }}%</span>
        </div>
        <div class="seat-track" aria-hidden="true">
          <div class="seat-fill" :class="barToneClass" :style="{ '--seat-scale': fillScaleX }" />
        </div>
      </div>
    </div>

    <div v-if="showStudentCheckinTray" class="checkin-tray">
      <div class="checkin-row">
        <label :for="`checkin-code-${activity.activity_id}`" class="sr-only">{{ activity.title }} 现场签到口令</label>
        <input
          :id="`checkin-code-${activity.activity_id}`"
          :value="checkinCode"
          name="checkin_code"
          type="text"
          inputmode="numeric"
          autocomplete="off"
          spellcheck="false"
          maxlength="6"
          class="ed-input code-input mono-meta tabular-nums"
          placeholder="输入 6 位签到口令"
          @input="emit('update:checkinCode', $event.target.value)"
          @keyup.enter="emit('checkin')"
        />
        <button type="button" class="ed-btn ed-btn--accent ed-btn--sm" :disabled="checkinBusy" @click="emit('checkin')">
          {{ checkinBusy ? '核验中…' : '立即签到' }}
        </button>
      </div>
    </div>

    <div v-else-if="showCommitteeCheckinTray" class="checkin-tray">
      <div class="checkin-row checkin-tray-between">
        <span class="admin-code-meta mono-meta tabular-nums">
          <template v-if="activeSession?.checkin_code">
            口令 <strong class="code-strong">{{ activeSession.checkin_code }}</strong> ·
          </template>
          已签 {{ activeSession?.checked_in_count ?? 0 }} 人
        </span>
        <div class="checkin-tray-actions">
          <button
            type="button"
            class="ed-btn ed-btn--tech ed-btn--sm"
            @click="emit('open-projector')"
          >
            <Monitor :size="13" aria-hidden="true" />
            <span>投屏大屏</span>
          </button>
          <button
            v-if="canParticipate && isRegistered && !myCheckedIn"
            type="button"
            class="ed-btn ed-btn--accent ed-btn--sm"
            :disabled="checkinBusy"
            @click="handleCommitteeSelfCheckin"
          >
            {{ checkinBusy ? '签到中…' : '本人签到' }}
          </button>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="settleBusy"
            @click="emit('settle')"
          >
            {{ settleBusy ? '结算中…' : '结算考勤' }}
          </button>
        </div>
      </div>
    </div>

    <div v-else-if="showTeacherCheckinTray" class="checkin-tray is-readonly">
      <div class="checkin-row checkin-tray-between">
        <span class="admin-code-meta mono-meta tabular-nums">
          <template v-if="activeSession?.checkin_code">
            口令 <strong class="code-strong">{{ activeSession.checkin_code }}</strong> ·
          </template>
          已签 {{ activeSession?.checked_in_count ?? 0 }} 人
        </span>
        <div class="checkin-tray-actions">
          <button
            type="button"
            class="ed-btn ed-btn--tech ed-btn--sm"
            @click="emit('open-projector')"
          >
            <Monitor :size="13" aria-hidden="true" />
            <span>投屏大屏</span>
          </button>
          <StatusBadge tone="tech" size="sm" label="督导只读" />
        </div>
      </div>
    </div>

    <footer class="card-footer">
      <template v-if="isStudentRole">
        <div class="footer-primary-ops">
          <button
            v-if="activityStatus === 'OPEN' && !isFullCapacity && !isRegistered && !myCheckedIn"
            type="button"
            class="ed-btn ed-btn--sm card-cta-btn"
            :class="isMandatory ? 'ed-btn--accent' : 'ed-btn--tech'"
            :disabled="regBusy"
            @click="emit('register')"
          >
            {{ regBusy ? '报名提交中…' : '立即报名' }}
          </button>

          <template v-else-if="isRegistered || myCheckedIn">
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="emit('open-pass')"
            >
              <Ticket :size="14" aria-hidden="true" />
              <span>电子入场券</span>
            </button>
            <button
              v-if="isRegistered && !myCheckedIn && !isClosed"
              type="button"
              class="ed-btn ed-btn--ghost ed-btn--sm"
              :disabled="cancelBusy"
              @click="emit('cancel')"
            >
              {{ cancelBusy ? '处理中…' : '取消报名' }}
            </button>
          </template>

          <button
            v-else-if="isWaitlistWaiting && !isClosed"
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="leaveWaitlistBusy"
            @click="emit('leave-waitlist')"
          >
            <UserMinus :size="13" aria-hidden="true" />
            <span>{{ leaveWaitlistBusy ? '退出中…' : '退出候补' }}</span>
          </button>

          <button
            v-else-if="canJoinWaitlist"
            type="button"
            class="ed-btn ed-btn--accent ed-btn--sm card-cta-btn"
            :disabled="joinWaitlistBusy"
            @click="emit('join-waitlist')"
          >
            <UserPlus :size="13" aria-hidden="true" />
            <span>{{ joinWaitlistBusy ? '入队中…' : joinWaitlistLabel }}</span>
          </button>

          <button
            v-else-if="isFullCapacity && !isClosed"
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm btn-full-disabled"
            disabled
          >
            名额已满
          </button>
        </div>

        <button type="button" class="detail-link-btn" @click="openDefaultDetail">
          <span>查看详情</span>
          <ArrowUpRight :size="15" class="detail-arrow" aria-hidden="true" />
        </button>
      </template>

      <template v-else-if="isCommitteeRole">
        <div class="footer-primary-ops">
          <template v-if="!isClosed">
            <button
              v-if="!hasActiveCheckin"
              type="button"
              class="ed-btn ed-btn--tech ed-btn--sm"
              @click="emit('open-session')"
            >
              开启签到
            </button>
            <button
              v-if="canJoinWaitlist"
              type="button"
              class="ed-btn ed-btn--accent ed-btn--sm"
              :disabled="joinWaitlistBusy"
              @click="emit('join-waitlist')"
            >
              <UserPlus :size="13" aria-hidden="true" />
              <span>{{ joinWaitlistBusy ? '入队中…' : joinWaitlistLabel }}</span>
            </button>
            <button
              v-else-if="canParticipate && isWaitlistWaiting"
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              :disabled="leaveWaitlistBusy"
              @click="emit('leave-waitlist')"
            >
              <UserMinus :size="13" aria-hidden="true" />
              <span>{{ leaveWaitlistBusy ? '退出中…' : '退出候补' }}</span>
            </button>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="emit('edit', activity)"
            >
              <Pencil :size="13" aria-hidden="true" />
              <span>编辑</span>
            </button>
          </template>

          <button
            v-else
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            @click="handleOpenSummary"
          >
            <FileText :size="13" aria-hidden="true" />
            <span>活动总结</span>
          </button>
        </div>

        <button type="button" class="detail-link-btn" @click="emit('open-detail', activity, 'attendance')">
          <span>查看详情</span>
          <ArrowUpRight :size="15" class="detail-arrow" aria-hidden="true" />
        </button>
      </template>

      <template v-else>
        <span class="teacher-supervision-hint">督导视图</span>
        <button type="button" class="detail-link-btn" @click="openDefaultDetail">
          <span>出勤与详情</span>
          <ArrowUpRight :size="15" class="detail-arrow" aria-hidden="true" />
        </button>
      </template>
    </footer>
  </article>
</template>

<style scoped>
.activity-poster-card {
  --card-accent: var(--tech-blue);
  --card-accent-bright: var(--tech-blue-bright);
  --card-accent-rest: var(--tech-blue-border);
  position: relative;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--card-accent-rest);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  transition:
    transform 240ms var(--ease-out-expo),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.activity-poster-card::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -1px;
  right: -1px;
  height: 2px;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-accent-bright) 100%);
  transform: scaleX(0.26);
  transform-origin: left center;
  pointer-events: none;
  z-index: 2;
  transition: transform 280ms var(--ease-out-expo);
}

.activity-poster-card.tone-live {
  --card-accent: var(--jade);
  --card-accent-bright: var(--jade-bright);
  --card-accent-rest: var(--jade-border);
}

.activity-poster-card.tone-live::before {
  transform: scaleX(0.54);
}

.activity-poster-card.tone-accent {
  --card-accent: var(--accent);
  --card-accent-bright: var(--accent-bright);
  --card-accent-rest: var(--accent-border);
}

.activity-poster-card.tone-tech {
  --card-accent: var(--tech-blue);
  --card-accent-bright: var(--tech-blue-bright);
  --card-accent-rest: var(--tech-blue-border);
}

.activity-poster-card.tone-ended {
  --card-accent: var(--border-strong);
  --card-accent-bright: var(--ink-muted);
  --card-accent-rest: var(--border-default);
  background-color: var(--bg-canvas);
}

.activity-poster-card:hover,
.activity-poster-card:focus-within {
  transform: translate3d(0, -2px, 0);
  border-color: var(--border-strong);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.activity-poster-card:hover::before,
.activity-poster-card:focus-within::before,
.activity-poster-card.is-highlighted::before {
  transform: scaleX(1);
}

.activity-poster-card.tone-live:hover,
.activity-poster-card.tone-live:focus-within {
  border-color: var(--jade-border);
}

.activity-poster-card.tone-accent:hover,
.activity-poster-card.tone-accent:focus-within {
  border-color: var(--border-shimmer-wine);
}

.activity-poster-card.tone-tech:hover,
.activity-poster-card.tone-tech:focus-within {
  border-color: var(--border-shimmer-navy);
}

.activity-poster-card.is-highlighted {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
  box-shadow: var(--shadow-inset-top), var(--shadow-md);
}

.card-header-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 18px;
  background-color: var(--bg-canvas);
  border-bottom: 1px solid var(--border-subtle);
}

.activity-poster-card.tone-live .card-header-strip {
  background-color: var(--jade-soft);
}

.card-date-group {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.card-date-stamp {
  font-size: 13.5px;
  font-weight: 700;
  letter-spacing: 0.01em;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.card-clock {
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.card-badges {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.card-badge-chip {
  white-space: nowrap;
  flex-shrink: 0;
}

.waitlist-rank-chip {
  border-top: 2px solid var(--brass);
  box-shadow:
    var(--shadow-inset-top),
    0 2px 6px -3px rgba(138, 106, 47, 0.24);
  font-variant-numeric: tabular-nums;
  transition:
    transform 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.activity-poster-card:hover .waitlist-rank-chip {
  transform: translate3d(0, -1px, 0);
  border-color: var(--brass);
}

.waitlist-promoted-chip {
  border-top: 2px solid var(--jade);
  box-shadow:
    var(--shadow-inset-top),
    0 2px 6px -3px rgba(31, 106, 88, 0.22);
}

.card-cat-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  padding: 1px 6px;
  background-color: var(--surface-card);
  border: 1px solid var(--hairline);
  white-space: nowrap;
  flex-shrink: 0;
}

.card-body {
  flex: 1;
  padding: 16px 18px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.card-title-wrap {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.card-heading {
  margin: 0;
  line-height: 1.38;
  min-width: 0;
}

.card-title-btn {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  width: 100%;
  font-family: var(--font-display);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.36;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  overflow-wrap: break-word;
  transition: color 160ms var(--ease-out-quart);
}

.activity-poster-card.tone-ended .card-title-btn {
  color: var(--ink-secondary);
}

.activity-poster-card.tone-tech .card-title-btn:hover {
  color: var(--tech-blue);
}

.activity-poster-card.tone-accent .card-title-btn:hover {
  color: var(--accent);
}

.activity-poster-card.tone-live .card-title-btn:hover {
  color: var(--jade);
}

.activity-poster-card.tone-ended .card-title-btn:hover {
  color: var(--ink-primary);
}

.card-pills-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.points-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 7px;
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  border: 1px solid var(--tech-blue-border);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.points-pill.is-accent {
  background-color: var(--accent-soft);
  color: var(--accent-ink);
  border-color: var(--accent-border);
}

.countdown-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 9px;
  background-color: var(--stage-dark);
  color: var(--jade-bright);
  border: 1px solid var(--jade);
  box-shadow: inset 0 1px 0 rgba(107, 179, 160, 0.18);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  flex-shrink: 0;
}

.countdown-pulse-dot {
  position: relative;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--jade-bright);
  flex-shrink: 0;
}

.countdown-pulse-dot::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background-color: var(--jade-bright);
  opacity: 0;
  pointer-events: none;
  animation: countdownSonarRing 2.6s var(--ease-editorial) infinite;
}

@keyframes countdownSonarRing {
  0% {
    transform: scale(1);
    opacity: 0.38;
  }
  65%,
  100% {
    transform: scale(1.9);
    opacity: 0;
  }
}

.countdown-pill-icon {
  flex-shrink: 0;
}

.card-location {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  min-width: 0;
  font-size: 13.5px;
  font-weight: 500;
  line-height: 1.45;
  color: var(--ink-secondary);
}

.loc-icon {
  flex-shrink: 0;
  color: var(--ink-muted);
}

.loc-label {
  min-width: 0;
  flex: 1 1 auto;
}

.checkin-feedback-note {
  display: flex;
  align-items: center;
  margin: 0;
  padding: 5px 10px;
  font-size: 12px;
  line-height: 1.45;
  min-width: 0;
}

.checkin-feedback-note.is-absent {
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  color: var(--accent-ink);
}

.checkin-feedback-note.is-leave {
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  color: var(--brass);
}

.seat-meter {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding-top: 4px;
  min-width: 0;
}

.seat-meter-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  font-size: 12px;
}

.seat-meter-ratio {
  font-weight: 700;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}

.seat-meter-hint {
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.seat-meter-ratio.is-live,
.seat-meter-hint.is-live {
  color: var(--jade);
}

.seat-meter-ratio.is-accent,
.seat-meter-hint.is-accent {
  color: var(--accent-ink);
}

.seat-meter-ratio.is-ended,
.seat-meter-hint.is-ended {
  color: var(--ink-muted);
  font-weight: 500;
}

.seat-track {
  width: 100%;
  height: 5px;
  background-color: var(--bg-muted);
  border: 1px solid var(--hairline);
  overflow: hidden;
}

.seat-fill {
  width: 100%;
  height: 100%;
  background-color: var(--tech-blue);
  background-image: linear-gradient(90deg, rgba(255, 255, 255, 0) 0%, rgba(255, 255, 255, 0.24) 100%);
  transform-origin: left center;
  transform: scaleX(var(--seat-scale, 0));
  animation: seatFillReveal 480ms var(--ease-out-expo) both;
  animation-delay: var(--card-stagger-delay, 0ms);
  transition:
    transform 460ms var(--ease-out-expo),
    background-color 200ms var(--ease-out-quart);
}

@keyframes seatFillReveal {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(var(--seat-scale, 0));
  }
}

.seat-fill.is-live {
  background-color: var(--jade);
}

.seat-fill.is-accent {
  background-color: var(--accent);
}

.seat-fill.is-ended {
  background-color: var(--ink-muted);
  background-image: none;
}

.checkin-tray {
  margin: 0 18px 12px;
  padding: 9px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
}

.checkin-tray.is-readonly {
  border-color: var(--tech-blue-border);
  border-top-color: var(--tech-blue);
}

.checkin-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.checkin-row > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.checkin-tray-between {
  justify-content: space-between;
}

.checkin-tray-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.checkin-tray-actions > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.code-input {
  flex: 1 1 136px;
  min-width: 0;
  height: 32px;
  padding: 0 10px;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-align: center;
  background-color: var(--surface-card);
}

.code-input::placeholder {
  font-weight: 400;
  letter-spacing: 0;
}

.admin-code-meta {
  min-width: 0;
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.code-strong {
  color: var(--accent);
  font-size: 13.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 18px;
  background-color: var(--bg-canvas);
  border-top: 1px solid var(--border-subtle);
}

.footer-primary-ops {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.footer-primary-ops > .ed-btn,
.checkin-row > .ed-btn,
.checkin-tray-actions > .ed-btn {
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    transform 150ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.footer-primary-ops > .ed-btn:hover:not(:disabled),
.checkin-row > .ed-btn:hover:not(:disabled),
.checkin-tray-actions > .ed-btn:hover:not(:disabled) {
  transform: translate3d(0, -1px, 0);
}

.footer-primary-ops > .ed-btn:active:not(:disabled),
.checkin-row > .ed-btn:active:not(:disabled),
.checkin-tray-actions > .ed-btn:active:not(:disabled) {
  transform: translate3d(0, 0, 0) scale(0.975);
}

.card-cta-btn {
  padding: 0 15px;
}

.btn-full-disabled {
  color: var(--ink-muted);
  border-color: var(--border-default);
  background-color: var(--bg-canvas);
  cursor: not-allowed;
}

.teacher-supervision-hint {
  min-width: 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  letter-spacing: 0.02em;
  white-space: nowrap;
  flex-shrink: 0;
}

.detail-link-btn {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: var(--tech-blue);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    color 160ms var(--ease-out-quart),
    transform 150ms var(--ease-editorial);
}

.detail-link-btn:active {
  transform: scale(0.975);
}

.activity-poster-card.tone-accent .detail-link-btn {
  color: var(--accent);
}

.activity-poster-card.tone-live .detail-link-btn {
  color: var(--jade);
}

.activity-poster-card.tone-ended .detail-link-btn {
  color: var(--ink-secondary);
}

.detail-link-btn:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.detail-arrow {
  transition: transform 180ms var(--ease-out-expo);
}

.activity-poster-card:hover .detail-arrow {
  transform: translate3d(1px, -1px, 0);
}

.detail-link-btn:hover .detail-arrow {
  transform: translate3d(2px, -2px, 0);
}

@media (max-width: 560px) {
  .card-header-strip,
  .card-body,
  .card-footer {
    padding-left: 14px;
    padding-right: 14px;
  }
  .checkin-tray {
    margin-left: 14px;
    margin-right: 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .activity-poster-card,
  .activity-poster-card::before,
  .card-title-btn,
  .waitlist-rank-chip,
  .seat-fill,
  .footer-primary-ops > .ed-btn,
  .checkin-row > .ed-btn,
  .checkin-tray-actions > .ed-btn,
  .detail-link-btn,
  .detail-arrow {
    transition: none;
  }
  .seat-fill,
  .countdown-pulse-dot::after {
    animation: none;
  }
  .countdown-pulse-dot::after {
    display: none;
  }
  .activity-poster-card:hover,
  .activity-poster-card:focus-within,
  .activity-poster-card:hover .waitlist-rank-chip,
  .footer-primary-ops > .ed-btn:hover:not(:disabled),
  .footer-primary-ops > .ed-btn:active:not(:disabled),
  .checkin-row > .ed-btn:hover:not(:disabled),
  .checkin-row > .ed-btn:active:not(:disabled),
  .checkin-tray-actions > .ed-btn:hover:not(:disabled),
  .checkin-tray-actions > .ed-btn:active:not(:disabled),
  .detail-link-btn:active,
  .activity-poster-card:hover .detail-arrow,
  .detail-link-btn:hover .detail-arrow {
    transform: none;
  }
}
</style>
