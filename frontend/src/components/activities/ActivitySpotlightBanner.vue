<script setup>
import { ref, computed } from 'vue'
import {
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
  Monitor,
  AlertCircle,
  UserPlus,
  UserMinus,
} from 'lucide-vue-next'
import { useDraftingSpotlight } from '../../composables/useDraftingSpotlight'
import { clampNumber, formatCountdown, formatDateRange } from '../../utils/format'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  activity: { type: Object, required: true },
  highlighted: { type: Boolean, default: false },
  canParticipate: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  checkinCode: { type: String, default: '' },
  countdownSeconds: { type: [Number, String], default: null },
  busyMap: { type: Object, default: () => ({}) },
})

const emit = defineEmits([
  'update:checkinCode',
  'open-detail',
  'open-summary',
  'add-calendar',
  'open-projector',
  'quick-checkin',
  'register',
  'settle',
  'open-pass',
  'cancel',
  'leave-waitlist',
  'join-waitlist',
  'open-session',
  'edit',
  'cancel-activity',
  'delete-activity',
  'checkin',
])

const CAT_LABELS = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']
const ATT_MAP = {
  PRESENT: '已核验入场',
  LATE: '已核验入场 · 迟到',
  LEAVE: '公假免签',
  ABSENT: '缺勤未签',
}

const heroSpotlightHostRef = ref(null)
const heroSpotlightOverlayRef = ref(null)

useDraftingSpotlight(heroSpotlightHostRef, heroSpotlightOverlayRef, {
  damping: 0.18,
  activeOpacity: 1,
})

const checkinCodeModel = computed({
  get: () => props.checkinCode,
  set: (val) => emit('update:checkinCode', val),
})

const liveRemainingSeconds = computed(() => {
  if (
    props.countdownSeconds === null ||
    props.countdownSeconds === undefined ||
    props.countdownSeconds === ''
  ) {
    return 0
  }
  const n = Number(props.countdownSeconds)
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0
})

const shortCategoryName = (name) =>
  CAT_LABELS.find((l) => String(name || '').includes(l)) || String(name || '')

const statusInfo = computed(() => {
  const act = props.activity
  if (act?.active_session) return { label: '签到中', tone: 'jade' }
  const st = String(act?.activity_status || '').toUpperCase()
  if (st === 'OPEN') return { label: '可报名', tone: 'jade' }
  if (st === 'FULL') return { label: '已满员', tone: 'accent' }
  if (st === 'CANCELLED') return { label: '已取消', tone: 'muted' }
  return { label: '已结束', tone: 'muted' }
})

const remainingSlots = computed(() => {
  const act = props.activity
  const raw =
    act?.remaining_slots != null
      ? Number(act.remaining_slots)
      : Number(act?.max_participants || 0) - Number(act?.current_participants || 0)
  return clampNumber(raw, 0, Number.MAX_SAFE_INTEGER, 0)
})

const fillPercent = computed(() => {
  const act = props.activity
  const raw =
    act?.fill_rate_pct != null
      ? Number(act.fill_rate_pct)
      : Number(act?.max_participants) > 0
        ? (Number(act?.current_participants || 0) * 100) / Number(act.max_participants)
        : 0
  return clampNumber(raw, 0, 100, 0)
})

const progressBarTone = computed(() => {
  const act = props.activity
  if (act?.active_session) return 'is-live'
  if (act?.activity_status === 'ENDED' || act?.activity_status === 'CANCELLED') return 'is-ended'
  if (act?.activity_status === 'FULL' || remainingSlots.value <= 0) return 'is-full'
  if (act?.activity_status === 'OPEN') return 'is-open'
  return 'is-ended'
})

const activityTimeRangeShort = computed(() =>
  formatDateRange(props.activity?.start_time, props.activity?.end_time, {
    fallback: '待定',
    short: true,
  }),
)

const activityTimeRangeFull = computed(() =>
  formatDateRange(props.activity?.start_time, props.activity?.end_time, { fallback: '待定' }),
)

const myCheckinStatus = computed(() =>
  String(
    props.activity?.my_checkin_status ||
      props.activity?.active_session?.my_attendance_status ||
      props.activity?.latest_session?.my_attendance_status ||
      '',
  ).toUpperCase(),
)

const myCheckinNote = computed(() =>
  String(
    props.activity?.my_checkin_note ||
      props.activity?.active_session?.my_checkin_note ||
      props.activity?.latest_session?.my_checkin_note ||
      '',
  ).trim(),
)

const isCheckedIn = computed(() => {
  const reg = String(props.activity?.my_reg_status || '').toUpperCase()
  const st = myCheckinStatus.value
  return reg === 'CHECKED_IN' || st === 'PRESENT' || st === 'LATE'
})

const isAbsent = computed(() => myCheckinStatus.value === 'ABSENT')
const isLeave = computed(() => myCheckinStatus.value === 'LEAVE')
const isRegistered = computed(
  () => String(props.activity?.my_reg_status || '').toUpperCase() === 'REGISTERED',
)
const isLiveLifecycle = computed(
  () =>
    props.activity?.activity_status !== 'ENDED' &&
    props.activity?.activity_status !== 'CANCELLED',
)
const isFull = computed(
  () => props.activity?.activity_status === 'FULL' || remainingSlots.value <= 0,
)

const myWaitlistStatus = computed(() =>
  String(props.activity?.my_waitlist_status || '').toUpperCase(),
)
const myWaitlistPos = computed(() => {
  const n = Number(props.activity?.my_waitlist_position)
  return Number.isFinite(n) && n >= 1 ? Math.floor(n) : null
})
const isWaitlistWaiting = computed(() => myWaitlistStatus.value === 'WAITING')
const isWaitlistPromoted = computed(
  () => myWaitlistStatus.value === 'PROMOTED' && (isRegistered.value || isCheckedIn.value),
)

const canSelfJoinWaitlist = computed(
  () =>
    props.canParticipate &&
    props.activity?.activity_status === 'FULL' &&
    isLiveLifecycle.value &&
    !isRegistered.value &&
    !isCheckedIn.value &&
    !isWaitlistWaiting.value,
)

const waitlistBadgeText = computed(() =>
  myWaitlistPos.value ? `候补第 ${myWaitlistPos.value} 位` : '候补排队中',
)

const joinWaitlistLabel = computed(() => {
  const count = clampNumber(props.activity?.waitlist_count, 0, Number.MAX_SAFE_INTEGER, 0)
  return count > 0 ? `加入候补（当前 ${count} 人排队）` : '加入候补'
})

const canSelfRegister = computed(
  () =>
    props.canParticipate &&
    props.activity?.activity_status === 'OPEN' &&
    remainingSlots.value > 0 &&
    !isRegistered.value &&
    !isCheckedIn.value,
)

const canSelfCancelReg = computed(
  () =>
    props.canParticipate &&
    isRegistered.value &&
    !isCheckedIn.value &&
    isLiveLifecycle.value,
)

const attendanceLabel = computed(() => ATT_MAP[myCheckinStatus.value] || '已核验入场')

const ticketLabel = computed(() => {
  if (props.isTeacher) return '考勤与报名督导摘要'
  if (props.activity?.active_session) {
    return props.canManage ? '班委现场签到管控' : '现场考勤核验通道'
  }
  return '实时席位与报名通道'
})
</script>

<template>
  <section
    :id="`activity-row-${activity.activity_id}`"
    class="spotlight-hero-banner"
    :class="{
      'is-live': Boolean(activity.active_session),
      'is-highlighted': highlighted,
    }"
    aria-label="焦点推荐活动"
  >
    <div ref="heroSpotlightHostRef" class="hero-dark-stage">
      <div ref="heroSpotlightOverlayRef" class="hero-drafting-spotlight" aria-hidden="true" />
      <div class="hero-status-row">
        <span
          v-if="activity.active_session"
          class="hero-pill is-live"
          :title="
            liveRemainingSeconds > 0
              ? `现场签到剩余 ${formatCountdown(liveRemainingSeconds)}`
              : '现场签到进行中'
          "
        >
          <i
            class="hero-live-dot"
            :class="{ 'is-counting': liveRemainingSeconds > 0 }"
            aria-hidden="true"
          />
          <span>现场签到中</span>
          <span
            v-if="liveRemainingSeconds > 0"
            class="hero-live-countdown tabular-nums"
          >
            · {{ formatCountdown(liveRemainingSeconds) }}
          </span>
        </span>
        <span v-else class="hero-pill is-gold">焦点推荐</span>
        <span class="hero-pill" :title="activity.category_name || '特色班活动'">
          {{ shortCategoryName(activity.category_name) || '特色班活动' }}
        </span>
        <span class="hero-pill mono-meta tabular-nums">+{{ activity.reward_points }} 素拓分</span>
        <span v-if="Number(activity.is_mandatory) === 1" class="hero-pill is-mandatory">
          必修
        </span>
        <span v-if="canParticipate && isCheckedIn" class="hero-pill is-jade">
          <CheckCircle2 :size="13" aria-hidden="true" />{{ attendanceLabel }}
        </span>
        <span
          v-else-if="canParticipate && isLeave"
          class="hero-pill is-gold"
          :title="myCheckinNote || '已关联已批请假单，自动免签'"
        >
          公假免签
        </span>
        <span
          v-else-if="canParticipate && isAbsent"
          class="hero-pill is-mandatory"
          :title="myCheckinNote || '考勤结算未到/缺勤'"
        >
          <AlertCircle :size="13" aria-hidden="true" />缺勤未签
        </span>
        <span v-else-if="canParticipate && isRegistered" class="hero-pill is-jade">
          已报名
        </span>
        <span v-else-if="canParticipate && isWaitlistWaiting" class="hero-pill is-gold">
          {{ waitlistBadgeText }}
        </span>
        <span v-if="canParticipate && isWaitlistPromoted" class="hero-pill is-jade">
          候补已转正
        </span>
      </div>

      <h2 class="hero-event-title">
        <button
          type="button"
          class="hero-title-btn"
          :title="activity.title"
          @click="emit('open-detail', activity)"
        >
          {{ activity.title }}
        </button>
      </h2>

      <div class="hero-schedule-facts">
        <p class="hero-fact-line tabular-nums">
          <Clock :size="15" class="fact-icon" aria-hidden="true" />
          <span class="hero-fact-text truncate" :title="activityTimeRangeFull">
            {{ activityTimeRangeShort }}
          </span>
        </p>
        <p class="hero-fact-line">
          <MapPin :size="15" class="fact-icon" aria-hidden="true" />
          <span
            class="hero-fact-text truncate"
            :title="activity.location || '深圳大学沧海校区致真楼'"
          >
            {{ activity.location || '深圳大学沧海校区致真楼' }}
          </span>
        </p>
      </div>

      <div class="hero-utility-links">
        <button type="button" class="hero-util-btn" @click="emit('open-detail', activity)">
          <span>查看活动详情</span>
          <ArrowUpRight :size="15" aria-hidden="true" />
        </button>
        <button type="button" class="hero-util-btn" @click="emit('add-calendar', activity)">
          <CalendarPlus :size="14" aria-hidden="true" />
          <span>加入日历</span>
        </button>
      </div>
    </div>

    <div class="hero-ticket-stub" :class="{ 'is-live': Boolean(activity.active_session) }">
      <div class="ticket-head-row">
        <span class="ticket-head-label">{{ ticketLabel }}</span>
        <StatusBadge
          class="ticket-status-badge"
          :tone="statusInfo.tone"
          :label="statusInfo.label"
          dot
          :pulse="false"
          size="sm"
        />
      </div>

      <div class="ticket-big-stat">
        <template v-if="activity.active_session">
          <div class="ticket-live-head">
            <strong class="ticket-headline-num is-status-text">现场签到进行中</strong>
            <span
              v-if="liveRemainingSeconds > 0"
              class="ticket-countdown-badge mono-meta tabular-nums"
              :title="`现场签到剩余 ${formatCountdown(liveRemainingSeconds)}`"
            >
              <Timer :size="13" aria-hidden="true" />
              <span>{{ formatCountdown(liveRemainingSeconds) }}</span>
            </span>
          </div>
          <span class="ticket-sub-stat mono-meta tabular-nums">
            已报 {{ activity.current_participants }}/{{ activity.max_participants }}
            <template v-if="canManage || isTeacher">
              · 已签 {{ activity.active_session.checked_in_count ?? 0 }} 人
            </template>
          </span>
        </template>
        <template v-else>
          <div class="ticket-ratio-line">
            <strong class="ticket-headline-num tabular-nums">
              {{ activity.current_participants }} / {{ activity.max_participants }}
            </strong>
            <span class="ticket-unit">已报名</span>
            <span class="ticket-pct mono-meta tabular-nums">{{ Math.round(fillPercent) }}%</span>
          </div>
          <span class="ticket-sub-stat">
            <template v-if="activity.activity_status === 'CANCELLED'">活动已取消</template>
            <template v-else-if="activity.activity_status === 'ENDED'">活动已圆满结束</template>
            <template v-else-if="isFull">
              {{
                Number(activity.waitlist_count || 0) > 0
                  ? `名额已满员 · ${activity.waitlist_count} 人候补排队中`
                  : '名额已满员'
              }}
            </template>
            <template v-else>余 {{ remainingSlots }} 席开放中</template>
          </span>
        </template>

        <div class="ticket-progress-track" aria-hidden="true">
          <div
            class="ticket-progress-fill"
            :class="progressBarTone"
            :style="{ width: `${fillPercent}%` }"
          />
        </div>

        <div
          v-if="canParticipate && (isAbsent || isLeave) && myCheckinNote"
          class="ticket-feedback-callout"
          :class="isAbsent ? 'is-absent' : 'is-leave'"
        >
          <strong>{{ isAbsent ? '缺勤未签' : '公假免签' }}</strong>
          <span>{{ myCheckinNote }}</span>
        </div>
      </div>

      <div class="ticket-cta-zone">
        <template v-if="isTeacher">
          <div v-if="activity.active_session" class="ticket-supervisor-box">
            <span
              v-if="activity.active_session.checkin_code"
              class="ticket-supervisor-code mono-meta"
            >
              现场口令：<strong>{{ activity.active_session.checkin_code }}</strong>
            </span>
            <span class="ticket-supervisor-meta mono-meta">
              已签到 {{ activity.active_session.checked_in_count ?? 0 }} 人 · 督导只读
            </span>
          </div>
          <button
            v-if="activity.active_session"
            type="button"
            class="btn-ticket-tech"
            @click="emit('open-projector', activity)"
          >
            <Monitor :size="15" aria-hidden="true" />
            <span>投屏大屏</span>
          </button>
          <button
            type="button"
            class="btn-ticket-accent"
            @click="emit('open-detail', activity)"
          >
            <span>审阅考勤与名册详情</span>
            <ArrowUpRight :size="15" aria-hidden="true" />
          </button>
          <button
            v-if="activity.summary_detail"
            type="button"
            class="btn-ticket-outline"
            @click="emit('open-summary', activity)"
          >
            <FileText :size="14" aria-hidden="true" />
            <span>查看活动总结</span>
          </button>
        </template>

        <template v-else-if="canManage">
          <div v-if="activity.active_session" class="ticket-admin-box">
            <div class="admin-panel-head">
              <span class="admin-panel-title">现场签到管控</span>
              <span class="admin-panel-count mono-meta tabular-nums">
                已签 {{ activity.active_session.checked_in_count ?? 0 }} 人
              </span>
            </div>

            <div v-if="activity.active_session.checkin_code" class="admin-code-banner mono-meta">
              <span class="admin-code-label">6 位现场口令</span>
              <strong class="admin-code-value">{{ activity.active_session.checkin_code }}</strong>
            </div>

            <button
              type="button"
              class="btn-ticket-tech"
              @click="emit('open-projector', activity)"
            >
              <Monitor :size="15" aria-hidden="true" />
              <span>投屏大屏</span>
            </button>

            <div v-if="canParticipate" class="admin-self-row">
              <div
                v-if="activity.active_session.my_attendance_status || isCheckedIn"
                class="ticket-verified-box"
              >
                <CheckCircle2 :size="15" aria-hidden="true" />
                <span>本人{{ attendanceLabel }}</span>
              </div>
              <button
                v-else-if="isRegistered"
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`chk_${activity.active_session.session_id}`])"
                @click="emit('quick-checkin', activity)"
              >
                <Zap :size="14" aria-hidden="true" />
                <span>
                  {{
                    busyMap[`chk_${activity.active_session.session_id}`]
                      ? '正在快速签到…'
                      : '本人快速签到'
                  }}
                </span>
              </button>
              <button
                v-else-if="activity.activity_status === 'OPEN' && remainingSlots > 0"
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`reg_${activity.activity_id}`])"
                @click="emit('register', activity)"
              >
                {{ busyMap[`reg_${activity.activity_id}`] ? '报名中…' : '本人先报名参与' }}
              </button>
            </div>

            <button
              type="button"
              class="btn-ticket-accent"
              :disabled="Boolean(busyMap[`settle_${activity.active_session.session_id}`])"
              @click="emit('settle', activity)"
            >
              {{
                busyMap[`settle_${activity.active_session.session_id}`]
                  ? '结算中…'
                  : '结算考勤与积分'
              }}
            </button>
          </div>

          <template v-else>
            <button
              v-if="canSelfRegister"
              type="button"
              class="btn-ticket-accent"
              :disabled="Boolean(busyMap[`reg_${activity.activity_id}`])"
              @click="emit('register', activity)"
            >
              {{ busyMap[`reg_${activity.activity_id}`] ? '报名提交中…' : '立即报名' }}
            </button>

            <template v-else-if="canParticipate && (isRegistered || isCheckedIn)">
              <button type="button" class="btn-ticket-accent" @click="emit('open-pass', activity)">
                <Ticket :size="16" aria-hidden="true" />
                <span>电子入场券</span>
              </button>
              <button
                v-if="canSelfCancelReg"
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`cancel_${activity.activity_id}`])"
                @click="emit('cancel', activity)"
              >
                {{ busyMap[`cancel_${activity.activity_id}`] ? '取消中…' : '取消报名' }}
              </button>
            </template>

            <template v-else-if="canParticipate && isWaitlistWaiting && isLiveLifecycle">
              <div class="ticket-waitlist-box">
                <span>{{ waitlistBadgeText }}</span>
              </div>
              <button
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`wl_leave_${activity.activity_id}`])"
                @click="emit('leave-waitlist', activity)"
              >
                <UserMinus :size="14" aria-hidden="true" />
                <span>{{ busyMap[`wl_leave_${activity.activity_id}`] ? '退出中…' : '退出候补' }}</span>
              </button>
            </template>

            <button
              v-else-if="canSelfJoinWaitlist"
              type="button"
              class="btn-ticket-accent"
              :disabled="Boolean(busyMap[`wl_join_${activity.activity_id}`])"
              @click="emit('join-waitlist', activity)"
            >
              <UserPlus :size="15" aria-hidden="true" />
              <span>{{ busyMap[`wl_join_${activity.activity_id}`] ? '入队中…' : joinWaitlistLabel }}</span>
            </button>

            <button
              v-if="isLiveLifecycle"
              type="button"
              class="btn-ticket-outline"
              @click="emit('open-session', activity)"
            >
              开启现场签到
            </button>
          </template>

          <div class="ticket-committee-ops" role="group" aria-label="活动管理操作">
            <button type="button" class="ops-chip-btn" @click="emit('edit', activity)">
              <Pencil :size="12" aria-hidden="true" /><span>编辑</span>
            </button>
            <button type="button" class="ops-chip-btn" @click="emit('open-summary', activity)">
              <FileText :size="12" aria-hidden="true" /><span>{{ activity.summary_detail ? '查看总结' : '撰写总结' }}</span>
            </button>
            <button
              v-if="isLiveLifecycle"
              type="button"
              class="ops-chip-btn is-warn"
              @click="emit('cancel-activity', activity)"
            >
              <Ban :size="12" aria-hidden="true" /><span>取消活动</span>
            </button>
            <button type="button" class="ops-chip-btn is-danger" @click="emit('delete-activity', activity)">
              <Trash2 :size="12" aria-hidden="true" /><span>删除</span>
            </button>
          </div>
        </template>

        <template v-else>
          <template v-if="activity.active_session">
            <div
              v-if="activity.active_session.my_attendance_status || isCheckedIn"
              class="ticket-verified-box"
            >
              <CheckCircle2 :size="16" aria-hidden="true" />
              <span>{{ attendanceLabel }}</span>
            </div>
            <div v-else class="ticket-checkin-form">
              <label :for="`hero-chk-${activity.activity_id}`" class="sr-only">输入 6 位签到口令</label>
              <input
                :id="`hero-chk-${activity.activity_id}`"
                v-model="checkinCodeModel"
                type="text"
                inputmode="numeric"
                autocomplete="off"
                maxlength="6"
                class="ticket-code-input mono-meta"
                placeholder="输入 6 位口令"
                @keyup.enter="emit('checkin', activity)"
              />
              <button
                type="button"
                class="btn-ticket-accent"
                :disabled="Boolean(busyMap[`chk_${activity.active_session.session_id}`])"
                @click="emit('checkin', activity)"
              >
                {{ busyMap[`chk_${activity.active_session.session_id}`] ? '签到中…' : '输入口令签到' }}
              </button>
            </div>
            <button
              v-if="isRegistered || isCheckedIn"
              type="button"
              class="btn-ticket-outline"
              @click="emit('open-pass', activity)"
            >
              <Ticket :size="15" aria-hidden="true" /><span>电子入场券</span>
            </button>
          </template>

          <template v-else>
            <button
              v-if="canSelfRegister"
              type="button"
              class="btn-ticket-accent"
              :disabled="Boolean(busyMap[`reg_${activity.activity_id}`])"
              @click="emit('register', activity)"
            >
              {{ busyMap[`reg_${activity.activity_id}`] ? '报名提交中…' : '立即报名' }}
            </button>

            <template v-else-if="canParticipate && (isRegistered || isCheckedIn)">
              <button type="button" class="btn-ticket-accent" @click="emit('open-pass', activity)">
                <Ticket :size="16" aria-hidden="true" /><span>电子入场券</span>
              </button>
              <button
                v-if="canSelfCancelReg"
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`cancel_${activity.activity_id}`])"
                @click="emit('cancel', activity)"
              >
                {{ busyMap[`cancel_${activity.activity_id}`] ? '取消中…' : '取消报名' }}
              </button>
            </template>

            <template v-else-if="canParticipate && isWaitlistWaiting && isLiveLifecycle">
              <div class="ticket-waitlist-box">
                <span>{{ waitlistBadgeText }}</span>
              </div>
              <button
                type="button"
                class="btn-ticket-outline"
                :disabled="Boolean(busyMap[`wl_leave_${activity.activity_id}`])"
                @click="emit('leave-waitlist', activity)"
              >
                <UserMinus :size="14" aria-hidden="true" />
                <span>{{ busyMap[`wl_leave_${activity.activity_id}`] ? '退出中…' : '退出候补' }}</span>
              </button>
            </template>

            <button
              v-else-if="canSelfJoinWaitlist"
              type="button"
              class="btn-ticket-accent"
              :disabled="Boolean(busyMap[`wl_join_${activity.activity_id}`])"
              @click="emit('join-waitlist', activity)"
            >
              <UserPlus :size="15" aria-hidden="true" />
              <span>{{ busyMap[`wl_join_${activity.activity_id}`] ? '入队中…' : joinWaitlistLabel }}</span>
            </button>

            <button
              v-else-if="canParticipate && isFull && isLiveLifecycle"
              type="button"
              class="btn-ticket-outline"
              @click="emit('open-detail', activity)"
            >
              名额已满 · 查看详情
            </button>

            <button v-else type="button" class="btn-ticket-accent" @click="emit('open-detail', activity)">
              查看活动详情
            </button>
          </template>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.spotlight-hero-banner {
  display: grid;
  grid-template-columns: minmax(0, 1.24fr) minmax(320px, 0.76fr);
  border: 1px solid var(--border-strong);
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
  padding: 26px 28px;
  background: linear-gradient(135deg, var(--stage-dark) 0%, var(--stage-dark-2) 100%);
  border-top: 2px solid var(--tech-blue);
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

.hero-status-row {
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

.hero-live-dot.is-counting::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background-color: var(--jade-bright);
  opacity: 0;
  pointer-events: none;
  animation: actLiveSonar 2.6s var(--ease-editorial) infinite;
}

@keyframes actLiveSonar {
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
  padding: 24px 24px;
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border-top: 2px solid var(--accent);
  border-left: 1px solid var(--border-default);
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
  background-color: var(--surface-elevated);
  border: 1px solid var(--border-strong);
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

.btn-ticket-tech {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  min-height: 36px;
  padding: 0 14px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  border: 1px solid var(--tech-blue);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap);
}

.btn-ticket-tech:hover:not(:disabled) {
  background-color: var(--tech-blue-hover);
  border-color: var(--tech-blue-hover);
}

.ticket-waitlist-box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 8px 12px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  color: var(--brass);
  font-size: 13px;
  font-weight: 700;
}

.ticket-feedback-callout {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.45;
}

.ticket-feedback-callout.is-absent {
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  color: var(--accent-ink);
}

.ticket-feedback-callout.is-leave {
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  color: var(--brass);
}

.btn-ticket-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  min-height: 35px;
  padding: 0 14px;
  background-color: var(--surface-card);
  color: var(--ink-primary);
  border: 1px solid var(--border-strong);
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
  background-color: var(--surface-hover);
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
  min-height: 26px;
  padding: 4px 9px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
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
  border-color: var(--border-strong);
  background-color: var(--surface-hover);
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

@media (max-width: 1040px) {
  .spotlight-hero-banner {
    grid-template-columns: minmax(0, 1fr);
  }

  .hero-ticket-stub {
    border-left: none;
    padding: 20px 24px;
  }
}

@media (max-width: 1040px) and (min-width: 641px) {
  .hero-ticket-stub {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(260px, 336px);
    align-items: start;
    gap: 14px 24px;
  }

  .ticket-head-row {
    grid-column: 1 / -1;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--border-subtle);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spotlight-hero-banner,
  .ops-chip-btn,
  .hero-title-btn,
  .hero-util-btn,
  .ticket-progress-fill,
  .btn-ticket-accent,
  .btn-ticket-tech,
  .btn-ticket-outline {
    transition: none;
  }

  .hero-drafting-spotlight {
    display: none;
    opacity: 0;
  }

  .hero-live-dot.is-counting::after {
    animation: none;
    display: none;
  }
}
</style>
