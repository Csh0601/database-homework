<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  CheckCircle2,
  Clock,
  MapPin,
  Maximize2,
  Minimize2,
  Monitor,
  Plus,
  RefreshCw,
  Timer,
  Users,
  X,
} from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import {
  extendCheckinSession,
  extractErrorMessage,
  getCheckinLiveBoard,
  pushToast,
} from '../../api/client'
import { clampNumber, formatCountdown } from '../../utils/format'
import { getCappedStaggerMs, useCountUp } from '../../composables/useMotion'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sessionId: { type: [Number, String], default: null },
  activity: { type: Object, default: null },
  canSettle: { type: Boolean, default: false },
  settling: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'close', 'extended', 'settle'])

const POLL_INTERVAL_MS = 5000

const stageRef = ref(null)
const board = ref(null)
const initialLoading = ref(false)
const refreshing = ref(false)
const extending = ref(false)
const errorMessage = ref('')
const localRemaining = ref(0)
const totalDurationSec = ref(3600)
const lastSyncedLabel = ref('')
const isFullscreen = ref(false)

let pollTimer = null
let tickTimer = null
let requestSeq = 0
let previouslyFocusedEl = null

function parseDateMs(raw) {
  if (!raw) return null
  const text = String(raw).trim().replace(' ', 'T')
  const dt = new Date(text)
  return Number.isNaN(dt.getTime()) ? null : dt.getTime()
}

function formatClockTime(raw) {
  if (!raw) return '--:--:--'
  const text = String(raw).trim()
  const match = text.match(/(\d{2}:\d{2}(?::\d{2})?)/)
  if (match) return match[1]
  const dt = new Date(text)
  if (Number.isNaN(dt.getTime())) return text
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(dt.getHours())}:${pad(dt.getMinutes())}:${pad(dt.getSeconds())}`
}

function formatNowClock() {
  const dt = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(dt.getHours())}:${pad(dt.getMinutes())}:${pad(dt.getSeconds())}`
}

const resolvedSessionId = computed(() => {
  const id = props.sessionId ?? props.activity?.active_session?.session_id
  const num = Number(id)
  return Number.isFinite(num) && num > 0 ? num : null
})

const displayTitle = computed(
  () => board.value?.activity_title || props.activity?.title || '现场签到投屏',
)

const displaySessionTitle = computed(
  () => board.value?.session_title || props.activity?.active_session?.session_title || '口令签到场次',
)

const displayLocation = computed(
  () => board.value?.location || props.activity?.location || '深圳大学沧海校区',
)

const rawCode = computed(() => {
  const code = String(
    board.value?.checkin_code || props.activity?.active_session?.checkin_code || '------',
  )
    .trim()
    .toUpperCase()
  return code.padEnd(6, '-').slice(0, 6)
})

const codeFirstHalf = computed(() => rawCode.value.slice(0, 3).split(''))
const codeSecondHalf = computed(() => rawCode.value.slice(3, 6).split(''))

const sessionStatus = computed(() =>
  String(board.value?.session_status || props.activity?.active_session?.session_status || 'ACTIVE').toUpperCase(),
)

const isActiveSession = computed(() => sessionStatus.value === 'ACTIVE')

const expectedCount = computed(() =>
  clampNumber(board.value?.expected_count ?? props.activity?.current_participants, 0, 99999, 0),
)

const checkedInCount = computed(() =>
  clampNumber(
    board.value?.checked_in_count ?? props.activity?.active_session?.checked_in_count,
    0,
    99999,
    0,
  ),
)

const presentCount = computed(() => clampNumber(board.value?.present_count, 0, 99999, checkedInCount.value))
const lateCount = computed(() => clampNumber(board.value?.late_count, 0, 99999, 0))
const leaveCount = computed(() => clampNumber(board.value?.leave_count, 0, 99999, 0))

const checkinRate = computed(() => {
  if (board.value?.checkin_rate != null && Number.isFinite(Number(board.value.checkin_rate))) {
    return clampNumber(Number(board.value.checkin_rate), 0, 100, 0)
  }
  if (expectedCount.value <= 0) return 0
  return clampNumber((checkedInCount.value * 100) / expectedCount.value, 0, 100, 0)
})

const checkinRateText = computed(() => `${Math.round(checkinRate.value)}%`)
const animCheckedInCount = useCountUp(() => checkedInCount.value, { duration: 420 })
const animCheckinRate = useCountUp(() => Math.round(checkinRate.value), { duration: 420 })

const countdownProgressPct = computed(() => {
  if (!isActiveSession.value || localRemaining.value <= 0) return 0
  const total = Math.max(totalDurationSec.value, localRemaining.value, 60)
  return clampNumber((localRemaining.value * 100) / total, 0, 100, 0)
})

const countdownScaleX = computed(() => (countdownProgressPct.value / 100).toFixed(4))
const checkinRateScaleX = computed(() => (checkinRate.value / 100).toFixed(4))

function getDigitDelayStyle(slotIndex) {
  return { '--digit-delay': `${getCappedStaggerMs(slotIndex, 42, 240)}ms` }
}

function getFeedItemKey(item, idx) {
  if (item?.checkin_id != null) return `chk-${item.checkin_id}`
  const idPart = item?.student_id ?? item?.student_no_last4 ?? item?.student_no_tail ?? idx
  const timePart = item?.checkin_time ?? ''
  return `stu-${idPart}-${timePart}`
}

const isLowTime = computed(() => isActiveSession.value && localRemaining.value > 0 && localRemaining.value <= 180)
const isExpired = computed(() => isActiveSession.value && localRemaining.value <= 0)

function formatProjectorCountdown(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0))
  if (total >= 3600) {
    const pad = (n) => String(n).padStart(2, '0')
    const hours = Math.floor(total / 3600)
    const minutes = Math.floor((total % 3600) / 60)
    const secs = total % 60
    return `${pad(hours)}:${pad(minutes)}:${pad(secs)}`
  }
  return formatCountdown(total)
}

const formattedRemaining = computed(() => {
  if (!isActiveSession.value) return '00:00'
  return formatProjectorCountdown(localRemaining.value)
})

const recentCheckins = computed(() => {
  const list = board.value?.recent_checkins
  return Array.isArray(list) ? list.slice(0, 10) : []
})

function stopTimers() {
  if (pollTimer !== null) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  if (tickTimer !== null) {
    clearInterval(tickTimer)
    tickTimer = null
  }
}

function startTimers() {
  stopTimers()
  if (!props.modelValue || !resolvedSessionId.value) return

  tickTimer = setInterval(() => {
    if (isActiveSession.value && localRemaining.value > 0) {
      localRemaining.value -= 1
    }
  }, 1000)

  pollTimer = setInterval(() => {
    if (props.modelValue && isActiveSession.value) {
      fetchLiveBoard({ silent: true })
    }
  }, POLL_INTERVAL_MS)
}

function syncDurationFromBoard(data) {
  const rem = clampNumber(data?.remaining_seconds, 0, 86400 * 7, 0)
  localRemaining.value = rem

  const startMs = parseDateMs(data?.opened_at)
  const endMs = parseDateMs(data?.valid_until)
  if (startMs && endMs && endMs > startMs) {
    totalDurationSec.value = Math.max(Math.round((endMs - startMs) / 1000), rem, 60)
  } else if (rem > totalDurationSec.value) {
    totalDurationSec.value = rem
  }
}

async function fetchLiveBoard({ silent = false } = {}) {
  const sid = resolvedSessionId.value
  if (!sid) return
  if (refreshing.value && silent) return

  const seq = ++requestSeq
  if (!board.value && !silent) {
    initialLoading.value = true
  }
  refreshing.value = true
  if (!silent) {
    errorMessage.value = ''
  }

  try {
    const res = await getCheckinLiveBoard(sid)
    if (seq !== requestSeq || !props.modelValue) return
    board.value = res
    errorMessage.value = ''
    syncDurationFromBoard(res)
    lastSyncedLabel.value = formatNowClock()
    if (String(res?.session_status || '').toUpperCase() !== 'ACTIVE') {
      stopTimers()
    }
  } catch (err) {
    if (seq !== requestSeq || !props.modelValue) return
    const msg = extractErrorMessage(err, '实时签到看板同步失败，请稍后重试')
    errorMessage.value = msg
    if (!silent) {
      pushToast({ type: 'danger', title: '刷新投屏数据失败', message: msg })
    }
  } finally {
    if (seq === requestSeq) {
      initialLoading.value = false
      refreshing.value = false
    }
  }
}

async function handleExtendSession() {
  const sid = resolvedSessionId.value
  if (!sid || !isActiveSession.value || extending.value) return
  extending.value = true
  try {
    const res = await extendCheckinSession(sid, 15)
    pushToast({
      type: 'success',
      title: '签到已顺延 15 分钟',
      message: res?.message || '当前签到场次有效时长已顺延 15 分钟',
    })
    emit('extended', res)
    await fetchLiveBoard({ silent: false })
  } catch (err) {
    pushToast({
      type: 'danger',
      title: '顺延签到失败',
      message: extractErrorMessage(err, '无法延长当前签到场次'),
    })
  } finally {
    extending.value = false
  }
}

function handleSettleClick() {
  if (!isActiveSession.value || props.settling) return
  emit('settle', {
    sessionId: resolvedSessionId.value,
    activity: props.activity,
  })
}

async function toggleFullscreen() {
  if (typeof document === 'undefined') return
  try {
    if (!document.fullscreenElement) {
      if (stageRef.value?.requestFullscreen) {
        await stageRef.value.requestFullscreen()
      }
    } else if (document.exitFullscreen) {
      await document.exitFullscreen()
    }
  } catch {
    // 浏览器环境受限时静默忽略，保留模态全屏视图
  }
}

function handleFullscreenChange() {
  if (typeof document === 'undefined') return
  isFullscreen.value = Boolean(document.fullscreenElement)
}

function exitFullscreenIfNeeded() {
  if (typeof document !== 'undefined' && document.fullscreenElement && document.exitFullscreen) {
    document.exitFullscreen().catch(() => {})
  }
}

function restoreFocus() {
  const target = previouslyFocusedEl
  previouslyFocusedEl = null
  if (target instanceof HTMLElement && typeof document !== 'undefined' && document.contains(target)) {
    target.focus({ preventScroll: true })
  }
}

function handleClose() {
  if (!props.modelValue) return
  stopTimers()
  exitFullscreenIfNeeded()
  emit('update:modelValue', false)
  emit('close')
}

function handleKeydown(event) {
  if (!props.modelValue) return
  if (event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    event.stopImmediatePropagation()
    handleClose()
  }
}

function attachListeners() {
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleKeydown, true)
  }
  if (typeof document !== 'undefined') {
    document.addEventListener('fullscreenchange', handleFullscreenChange)
  }
}

function detachListeners() {
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleKeydown, true)
  }
  if (typeof document !== 'undefined') {
    document.removeEventListener('fullscreenchange', handleFullscreenChange)
  }
}

watch(
  () => [props.modelValue, resolvedSessionId.value],
  async ([isOpen, sid]) => {
    if (isOpen && sid) {
      previouslyFocusedEl = typeof document !== 'undefined' ? document.activeElement : null
      board.value = null
      errorMessage.value = ''
      totalDurationSec.value = Math.max(
        clampNumber(
          props.activity?.active_session_remaining_seconds ?? props.activity?.active_session?.remaining_seconds,
          0,
          86400,
          3600,
        ),
        60,
      )
      localRemaining.value = clampNumber(
        props.activity?.active_session_remaining_seconds ?? props.activity?.active_session?.remaining_seconds,
        0,
        86400,
        0,
      )
      attachListeners()
      await fetchLiveBoard({ silent: false })
      if (props.modelValue && isActiveSession.value) {
        startTimers()
      }
      await nextTick()
      stageRef.value?.focus({ preventScroll: true })
    } else {
      requestSeq += 1
      stopTimers()
      detachListeners()
      exitFullscreenIfNeeded()
      restoreFocus()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  requestSeq += 1
  stopTimers()
  detachListeners()
  exitFullscreenIfNeeded()
  restoreFocus()
})
</script>

<template>
  <Teleport to="body">
    <Transition name="projector-stage">
      <div
        v-if="modelValue"
        class="projector-overlay"
        @click.self="handleClose"
      >
        <div
          ref="stageRef"
          class="projector-shell"
          role="dialog"
          aria-modal="true"
          :aria-label="`${displayTitle} 现场签到投屏大屏`"
          tabindex="-1"
        >
          <header class="projector-topbar">
            <div class="topbar-brand">
              <span class="topbar-live-pill" :class="{ 'is-ended': !isActiveSession }">
                <span class="topbar-dot" aria-hidden="true" />
                <Monitor :size="14" aria-hidden="true" />
                <span>{{ isActiveSession ? '现场签到投屏 · 实时同步' : '签到场次已结算' }}</span>
              </span>
              <span v-if="lastSyncedLabel" class="topbar-sync mono-meta tabular-nums">
                最近同步 {{ lastSyncedLabel }} · 每 5 秒自动刷新
              </span>
            </div>

            <div class="topbar-actions">
              <button
                type="button"
                class="stage-icon-btn"
                :aria-label="isFullscreen ? '退出全屏' : '进入全屏投屏'"
                :title="isFullscreen ? '退出全屏' : '全屏投屏'"
                @click="toggleFullscreen"
              >
                <Minimize2 v-if="isFullscreen" :size="16" aria-hidden="true" />
                <Maximize2 v-else :size="16" aria-hidden="true" />
                <span>{{ isFullscreen ? '退出全屏' : '全屏' }}</span>
              </button>
              <button
                type="button"
                class="stage-icon-btn is-close"
                aria-label="关闭投屏大屏（ESC）"
                title="关闭投屏大屏（ESC）"
                @click="handleClose"
              >
                <X :size="16" aria-hidden="true" />
                <span>关闭</span>
              </button>
            </div>
          </header>

          <div class="projector-hero-meta">
            <div class="hero-title-block">
              <h2 class="projector-title">{{ displayTitle }}</h2>
              <div class="projector-facts">
                <span class="fact-item">
                  <MapPin :size="16" class="fact-icon" aria-hidden="true" />
                  <span>{{ displayLocation }}</span>
                </span>
                <span class="fact-sep" aria-hidden="true">·</span>
                <span class="fact-item">
                  <Clock :size="16" class="fact-icon" aria-hidden="true" />
                  <span>{{ displaySessionTitle }}</span>
                </span>
              </div>
            </div>

            <div class="countdown-card" :class="{ 'is-low': isLowTime, 'is-expired': isExpired || !isActiveSession }">
              <div class="countdown-head">
                <span class="countdown-label">
                  <Timer :size="15" aria-hidden="true" />
                  <span>{{ isActiveSession ? (isExpired ? '签到窗口已到期' : '距离口令失效') : '本场签到已结束' }}</span>
                </span>
                <strong class="countdown-value mono-meta tabular-nums">{{ formattedRemaining }}</strong>
              </div>
              <div
                class="countdown-track"
                role="progressbar"
                :aria-valuenow="Math.round(countdownProgressPct)"
                aria-valuemin="0"
                aria-valuemax="100"
              >
                <div class="countdown-fill" :style="{ transform: `scaleX(${countdownScaleX})` }" />
              </div>
            </div>
          </div>

          <div v-if="errorMessage" class="projector-alert" role="alert">
            <span>{{ errorMessage }}</span>
            <button type="button" class="stage-mini-btn" @click="fetchLiveBoard({ silent: false })">
              重新同步
            </button>
          </div>

          <div class="projector-grid">
            <section class="code-panel" aria-label="现场 6 位签到口令">
              <div class="panel-header">
                <span class="panel-label">现场 6 位签到口令</span>
                <span class="panel-hint">请同学们登录系统「班级活动」输入下方 6 位数字完成核验</span>
              </div>

              <div class="code-stage" :class="{ 'is-ended': !isActiveSession }" :aria-label="`签到口令 ${rawCode}`">
                <div class="code-stage-ruler" aria-hidden="true">
                  <span class="ruler-end-mark is-left" />
                  <span class="ruler-breath-bar" />
                  <span class="ruler-end-mark is-right" />
                </div>

                <div class="code-digits-row">
                  <div class="code-group" role="presentation">
                    <span
                      v-for="(digit, idx) in codeFirstHalf"
                      :key="`c1-${idx}-${digit}`"
                      class="code-digit tabular-nums"
                      :style="getDigitDelayStyle(idx)"
                    >
                      <span class="code-digit-glyph">{{ digit }}</span>
                    </span>
                  </div>
                  <span class="code-divider" aria-hidden="true">
                    <span class="code-divider-dot" />
                    <span class="code-divider-bar" />
                    <span class="code-divider-dot" />
                  </span>
                  <div class="code-group" role="presentation">
                    <span
                      v-for="(digit, idx) in codeSecondHalf"
                      :key="`c2-${idx}-${digit}`"
                      class="code-digit tabular-nums"
                      :style="getDigitDelayStyle(idx + 3)"
                    >
                      <span class="code-digit-glyph">{{ digit }}</span>
                    </span>
                  </div>
                </div>
              </div>

              <div class="kpi-strip">
                <div class="kpi-box is-jade">
                  <span class="kpi-label">已签到 / 应到人数</span>
                  <strong class="kpi-val mono-meta tabular-nums">
                    {{ animCheckedInCount }} <span class="kpi-denom">/ {{ expectedCount }}</span>
                  </strong>
                </div>
                <div class="kpi-box is-brass">
                  <span class="kpi-label">实时到场率</span>
                  <strong class="kpi-val mono-meta tabular-nums">{{ animCheckinRate }}%</strong>
                </div>
                <div class="kpi-box">
                  <span class="kpi-label">正常 · 迟到 · 公假</span>
                  <strong class="kpi-val kpi-val--sub mono-meta tabular-nums">
                    {{ presentCount }} · {{ lateCount }} · {{ leaveCount }}
                  </strong>
                </div>
              </div>

              <div class="attendance-bar-wrap">
                <div class="attendance-bar-head mono-meta tabular-nums">
                  <span>实时签到进度</span>
                  <span>{{ checkedInCount }} / {{ expectedCount }} 人（{{ checkinRateText }}）</span>
                </div>
                <div class="attendance-bar-track" aria-hidden="true">
                  <div class="attendance-bar-fill" :style="{ transform: `scaleX(${checkinRateScaleX})` }" />
                </div>
              </div>
            </section>

            <aside class="feed-panel" aria-label="最近签到实时播报">
              <div class="panel-header">
                <div class="feed-title-wrap">
                  <Users :size="16" class="feed-title-icon" aria-hidden="true" />
                  <h3 class="feed-heading">最近签到播报</h3>
                </div>
                <span class="feed-count mono-meta tabular-nums">最新 {{ recentCheckins.length }} 条</span>
              </div>

              <div v-if="initialLoading && !recentCheckins.length" class="feed-empty">
                <span>正在同步现场签到流水…</span>
              </div>

              <div v-else-if="!recentCheckins.length" class="feed-empty">
                <CheckCircle2 :size="26" class="feed-empty-icon" aria-hidden="true" />
                <p class="feed-empty-title">等待首位同学完成签到</p>
                <p class="feed-empty-desc">同学们输入 6 位口令后，大屏将自动滚动播报姓名与尾号</p>
              </div>

              <TransitionGroup v-else name="feed-slide" tag="ul" class="feed-list">
                <li
                  v-for="(item, idx) in recentCheckins"
                  :key="getFeedItemKey(item, idx)"
                  class="feed-item"
                  :class="{ 'is-newest': idx === 0 }"
                >
                  <div class="feed-person">
                    <span class="feed-index mono-meta tabular-nums">{{ String(idx + 1).padStart(2, '0') }}</span>
                    <strong class="feed-name">{{ item.real_name || item.student_name }}</strong>
                    <span class="feed-tail mono-meta tabular-nums">尾号 {{ item.student_no_last4 || item.student_no_tail || '----' }}</span>
                    <StatusBadge
                      v-if="String(item.attendance_status || '').toUpperCase() === 'LATE'"
                      tone="brass"
                      size="sm"
                      label="迟到"
                    />
                  </div>
                  <span class="feed-time mono-meta tabular-nums">{{ formatClockTime(item.checkin_time) }}</span>
                </li>
              </TransitionGroup>
            </aside>
          </div>

          <footer class="projector-footer">
            <div class="footer-note">
              <span>提示：按 <kbd class="kbd-chip">ESC</kbd> 可随时退出大屏；投屏画面仅展示姓名与学号末 4 位。</span>
            </div>

            <div class="footer-actions">
              <button
                type="button"
                class="stage-btn stage-btn--outline"
                :disabled="!isActiveSession || extending"
                @click="handleExtendSession"
              >
                <Plus :size="15" aria-hidden="true" />
                <span>{{ extending ? '顺延中…' : '顺延 15 分钟' }}</span>
              </button>
              <button
                type="button"
                class="stage-btn stage-btn--outline"
                :disabled="refreshing"
                @click="fetchLiveBoard({ silent: false })"
              >
                <RefreshCw :size="15" :class="{ 'is-spinning': refreshing }" aria-hidden="true" />
                <span>{{ refreshing ? '刷新中…' : '立即刷新' }}</span>
              </button>
              <button
                v-if="canSettle"
                type="button"
                class="stage-btn stage-btn--accent"
                :disabled="!isActiveSession || settling"
                @click="handleSettleClick"
              >
                <CheckCircle2 :size="15" aria-hidden="true" />
                <span>{{ settling ? '结算中…' : '结束并结算考勤' }}</span>
              </button>
            </div>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.projector-overlay {
  position: fixed;
  inset: 0;
  z-index: 1350;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background-color: rgba(10, 18, 32, 0.78);
  backdrop-filter: blur(8px);
  overscroll-behavior: contain;
}

.projector-shell {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(1180px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  background: linear-gradient(155deg, #0E1B30 0%, var(--stage-dark) 48%, #162844 100%);
  color: var(--stage-ink);
  border: 1px solid rgba(207, 175, 112, 0.28);
  border-top: 3px solid var(--accent);
  box-shadow:
    0 28px 64px -12px rgba(6, 12, 24, 0.65),
    inset 0 1px 0 rgba(255, 255, 255, 0.12);
  font-family: var(--font-sans);
}

.projector-shell:fullscreen {
  width: 100vw;
  height: 100vh;
  max-height: 100vh;
  border-left: none;
  border-right: none;
  border-bottom: none;
}

.projector-shell:focus {
  outline: none;
}

.projector-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  flex-shrink: 0;
  padding: 14px 24px;
  background-color: rgba(10, 19, 34, 0.62);
  border-bottom: 1px solid var(--stage-hairline);
}

.topbar-brand {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  min-width: 0;
}

.topbar-live-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px;
  background-color: rgba(31, 106, 88, 0.28);
  border: 1px solid rgba(107, 179, 160, 0.45);
  color: var(--jade-bright);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
}

.topbar-live-pill.is-ended {
  background-color: rgba(159, 176, 199, 0.14);
  border-color: rgba(159, 176, 199, 0.3);
  color: var(--stage-muted);
}

.topbar-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: var(--jade-bright);
  flex-shrink: 0;
  animation: projectorPulse 1.8s var(--ease-out-quart) infinite;
}

.topbar-live-pill.is-ended .topbar-dot {
  background-color: var(--stage-muted);
  animation: none;
}

@keyframes projectorPulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.42;
  }
}

.topbar-sync {
  font-size: 12px;
  color: var(--stage-muted);
}

.topbar-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.stage-icon-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  background-color: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(196, 210, 230, 0.24);
  color: var(--stage-ink);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    color 160ms var(--ease-out-quart);
}

.stage-icon-btn:hover {
  background-color: rgba(255, 255, 255, 0.16);
  border-color: rgba(207, 175, 112, 0.52);
  color: var(--brass-bright);
}

.stage-icon-btn.is-close:hover {
  background-color: rgba(122, 12, 53, 0.42);
  border-color: var(--accent-bright);
  color: #ffffff;
}

.projector-hero-meta {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 320px);
  align-items: center;
  gap: 20px;
  flex-shrink: 0;
  padding: 20px 24px 16px;
  border-bottom: 1px solid var(--stage-hairline);
}

.hero-title-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.projector-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(1.45rem, 2.5vw, 2.05rem);
  font-weight: 700;
  line-height: 1.25;
  color: #ffffff;
  overflow-wrap: anywhere;
}

.projector-facts {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 14px;
  color: var(--stage-muted);
}

.fact-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.fact-icon {
  color: var(--brass-bright);
  flex-shrink: 0;
}

.fact-sep {
  opacity: 0.5;
}

.countdown-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  background-color: rgba(10, 19, 34, 0.58);
  border: 1px solid rgba(107, 179, 160, 0.35);
  border-top: 2px solid var(--jade-bright);
}

.countdown-card.is-low {
  border-color: rgba(207, 175, 112, 0.45);
  border-top-color: var(--brass-bright);
}

.countdown-card.is-expired {
  border-color: rgba(200, 90, 124, 0.48);
  border-top-color: var(--accent-bright);
}

.countdown-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.countdown-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--stage-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.countdown-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1;
  color: var(--jade-bright);
  letter-spacing: 0.04em;
  white-space: nowrap;
  flex-shrink: 0;
}

.countdown-card.is-low .countdown-value {
  color: var(--brass-bright);
}

.countdown-card.is-expired .countdown-value {
  color: var(--accent-bright);
}

.countdown-track {
  width: 100%;
  height: 7px;
  background-color: rgba(255, 255, 255, 0.1);
  overflow: hidden;
}

.countdown-fill {
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, var(--jade) 0%, var(--jade-bright) 100%);
  transform-origin: left center;
  transition: transform 920ms linear;
}

.countdown-card.is-low .countdown-fill {
  background: linear-gradient(90deg, var(--brass) 0%, var(--brass-bright) 100%);
}

.countdown-card.is-expired .countdown-fill {
  background: var(--accent-bright);
}

.projector-alert {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 14px 24px 0;
  padding: 10px 14px;
  background-color: rgba(142, 27, 58, 0.28);
  border: 1px solid rgba(200, 90, 124, 0.5);
  color: #ffd9e3;
  font-size: 13px;
}

.stage-mini-btn {
  padding: 4px 10px;
  background-color: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.3);
  color: #ffffff;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.projector-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.85fr);
  gap: 20px;
  padding: 22px 24px;
  flex: 1 1 auto;
  min-height: 0;
}

.code-panel,
.feed-panel {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 20px;
  background-color: rgba(10, 19, 34, 0.52);
  border: 1px solid var(--stage-hairline);
  min-width: 0;
}

.code-panel {
  border-top: 2px solid var(--brass-bright);
}

.feed-panel {
  border-top: 2px solid var(--jade-bright);
}

.panel-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.panel-label {
  font-size: 14px;
  font-weight: 700;
  color: var(--brass-bright);
  letter-spacing: 0.04em;
}

.panel-hint {
  font-size: 12.5px;
  color: var(--stage-muted);
}

.code-stage {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: clamp(28px, 4.4vw, 44px) 18px clamp(24px, 3.8vw, 38px);
  background:
    radial-gradient(circle at 50% 34%, rgba(207, 175, 112, 0.13), rgba(10, 19, 34, 0.88) 72%),
    linear-gradient(180deg, rgba(16, 30, 54, 0.92) 0%, rgba(9, 17, 30, 0.96) 100%);
  border: 1px solid rgba(207, 175, 112, 0.34);
  box-shadow:
    inset 0 1px 0 rgba(255, 246, 229, 0.12),
    0 14px 32px -14px rgba(4, 9, 18, 0.65);
  overflow: hidden;
}

.code-stage-ruler {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 7px;
  pointer-events: none;
  border-bottom: 1px solid rgba(207, 175, 112, 0.22);
  background: linear-gradient(
    90deg,
    rgba(207, 175, 112, 0.08) 0%,
    rgba(207, 175, 112, 0.03) 50%,
    rgba(207, 175, 112, 0.08) 100%
  );
}

.ruler-end-mark {
  position: absolute;
  top: 0;
  width: 1px;
  height: 7px;
  background-color: rgba(207, 175, 112, 0.52);
}

.ruler-end-mark.is-left {
  left: 24px;
}

.ruler-end-mark.is-right {
  right: 24px;
}

.ruler-breath-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(
    90deg,
    rgba(207, 175, 112, 0.22) 0%,
    var(--brass-bright) 34%,
    #fff1d0 50%,
    var(--brass-bright) 66%,
    rgba(207, 175, 112, 0.22) 100%
  );
  transform-origin: center;
  animation: brassRulerBreath 3.6s ease-in-out infinite;
}

.code-stage.is-ended .ruler-breath-bar {
  animation: none;
  opacity: 0.35;
}

@keyframes brassRulerBreath {
  0%,
  100% {
    opacity: 0.56;
    transform: scaleX(0.92);
  }
  50% {
    opacity: 1;
    transform: scaleX(1);
  }
}

.code-digits-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(16px, 2.6vw, 30px);
  width: 100%;
}

.code-group {
  display: inline-flex;
  align-items: center;
  gap: clamp(7px, 1.05vw, 12px);
}

.code-digit {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: clamp(58px, 7.2vw, 90px);
  height: clamp(82px, 10vw, 124px);
  background: linear-gradient(
    180deg,
    #11213a 0%,
    #0c182c 48.5%,
    #08101f 51.5%,
    #0e1b31 100%
  );
  border: 1px solid rgba(207, 175, 112, 0.46);
  border-top: 2px solid var(--brass-bright);
  font-family: var(--font-mono);
  font-size: clamp(2.75rem, 5.5vw, 4.75rem);
  font-weight: 700;
  font-variant-numeric: tabular-nums lining-nums;
  line-height: 1;
  color: #fff8eb;
  box-shadow:
    inset 0 1px 0 rgba(255, 248, 235, 0.18),
    0 12px 24px -10px rgba(4, 9, 18, 0.78);
  animation: digitTileReveal 340ms var(--ease-out-expo) both;
  animation-delay: var(--digit-delay, 0ms);
}

.code-digit::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  height: 1px;
  background-color: rgba(207, 175, 112, 0.22);
  box-shadow: 0 -1px 0 rgba(4, 9, 18, 0.56);
  pointer-events: none;
}

.code-digit-glyph {
  position: relative;
  z-index: 1;
  text-shadow: 0 2px 6px rgba(4, 9, 18, 0.55);
}

@keyframes digitTileReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0) scale(0.96);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) scale(1);
  }
}

.code-divider {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  flex-shrink: 0;
}

.code-divider-dot {
  width: 4px;
  height: 4px;
  background-color: rgba(207, 175, 112, 0.78);
}

.code-divider-bar {
  width: 14px;
  height: 2px;
  background-color: var(--accent-bright);
}

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.kpi-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px 16px;
  background-color: rgba(24, 47, 83, 0.42);
  border: 1px solid var(--stage-hairline);
  border-top: 2px solid var(--tech-blue-bright);
  min-width: 0;
}

.kpi-box.is-jade {
  border-top-color: var(--jade-bright);
}

.kpi-box.is-brass {
  border-top-color: var(--brass-bright);
}

.kpi-label {
  font-size: 12px;
  color: var(--stage-muted);
}

.kpi-val {
  font-size: clamp(1.35rem, 2.2vw, 1.9rem);
  font-weight: 700;
  line-height: 1.15;
  color: #ffffff;
}

.kpi-box.is-jade .kpi-val {
  color: var(--jade-bright);
}

.kpi-box.is-brass .kpi-val {
  color: var(--brass-bright);
}

.kpi-denom {
  font-size: 0.72em;
  font-weight: 500;
  color: var(--stage-muted);
}

.kpi-val--sub {
  font-size: clamp(1.1rem, 1.6vw, 1.4rem);
}

.attendance-bar-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.attendance-bar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
  color: var(--stage-muted);
}

.attendance-bar-track {
  width: 100%;
  height: 10px;
  background-color: rgba(255, 255, 255, 0.1);
  overflow: hidden;
}

.attendance-bar-fill {
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, var(--accent) 0%, var(--brass-bright) 52%, var(--jade-bright) 100%);
  transform-origin: left center;
  transition: transform 480ms var(--ease-out-expo);
}

.feed-title-wrap {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.feed-title-icon {
  color: var(--jade-bright);
}

.feed-heading {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: #ffffff;
}

.feed-count {
  font-size: 12px;
  color: var(--stage-muted);
}

.feed-empty {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 28px 16px;
  text-align: center;
  color: var(--stage-muted);
  border: 1px dashed rgba(196, 210, 230, 0.22);
}

.feed-empty-icon {
  color: var(--jade-bright);
  opacity: 0.75;
}

.feed-empty-title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--stage-ink);
}

.feed-empty-desc {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--stage-muted);
}

.feed-list {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  overflow-x: hidden;
  max-height: 360px;
}

.feed-item {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-shrink: 0;
  padding: 10px 12px;
  background-color: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(196, 210, 230, 0.14);
  border-top: 2px solid transparent;
  transition:
    background-color 220ms var(--ease-editorial),
    border-color 220ms var(--ease-editorial),
    box-shadow 220ms var(--ease-editorial);
}

.feed-item.is-newest {
  background-color: rgba(31, 106, 88, 0.24);
  border-color: rgba(107, 179, 160, 0.44);
  border-top-color: var(--jade-bright);
  box-shadow:
    inset 0 1px 0 rgba(107, 179, 160, 0.22),
    0 6px 16px -8px rgba(4, 9, 18, 0.55);
}

.feed-slide-enter-active {
  transition:
    opacity 320ms var(--ease-out-expo),
    transform 360ms var(--ease-out-expo);
}

.feed-slide-leave-active {
  position: absolute;
  left: 0;
  right: 0;
  transition:
    opacity 180ms var(--ease-in-fast),
    transform 200ms var(--ease-in-fast);
}

.feed-slide-move {
  transition: transform 340ms var(--ease-out-expo);
}

.feed-slide-enter-from {
  opacity: 0;
  transform: translate3d(20px, -6px, 0);
}

.feed-slide-leave-to {
  opacity: 0;
  transform: translate3d(-14px, 0, 0);
}

.feed-person {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
  flex-wrap: wrap;
}

.feed-index {
  font-size: 12px;
  color: var(--brass-bright);
  font-weight: 700;
}

.feed-name {
  font-size: 14.5px;
  font-weight: 700;
  color: #ffffff;
}

.feed-tail {
  font-size: 12px;
  color: var(--stage-muted);
}

.feed-time {
  font-size: 12.5px;
  color: var(--jade-bright);
  white-space: nowrap;
  flex-shrink: 0;
}

.projector-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  flex-shrink: 0;
  padding: 14px 24px;
  background-color: rgba(10, 19, 34, 0.72);
  border-top: 1px solid var(--stage-hairline);
}

.footer-note {
  font-size: 12.5px;
  color: var(--stage-muted);
}

.kbd-chip {
  display: inline-block;
  padding: 1px 6px;
  background-color: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.24);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--stage-ink);
}

.footer-actions {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.stage-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 36px;
  padding: 0 16px;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-out-quart),
    border-color 160ms var(--ease-out-quart),
    color 160ms var(--ease-out-quart),
    transform 150ms var(--ease-editorial);
}

.stage-btn:hover:not(:disabled) {
  transform: translate3d(0, -1px, 0);
}

.stage-btn:active:not(:disabled) {
  transform: translate3d(0, 0, 0) scale(0.98);
}

.stage-btn:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}

.stage-btn--outline {
  background-color: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(196, 210, 230, 0.3);
  color: var(--stage-ink);
}

.stage-btn--outline:hover:not(:disabled) {
  background-color: rgba(255, 255, 255, 0.16);
  border-color: var(--brass-bright);
  color: var(--brass-bright);
}

.stage-btn--accent {
  background-color: var(--accent);
  border: 1px solid var(--accent-bright);
  color: #ffffff;
}

.stage-btn--accent:hover:not(:disabled) {
  background-color: var(--accent-hover);
}

.is-spinning {
  animation: projectorSpin 0.85s linear infinite;
}

@keyframes projectorSpin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.projector-stage-enter-active {
  transition: opacity 240ms var(--ease-out-expo);
}

.projector-stage-leave-active {
  transition: opacity 150ms var(--ease-in-fast);
}

.projector-stage-enter-active .projector-shell {
  transition: transform 300ms var(--ease-out-expo);
}

.projector-stage-leave-active .projector-shell {
  transition: transform 150ms var(--ease-in-fast);
}

.projector-stage-enter-from,
.projector-stage-leave-to {
  opacity: 0;
}

.projector-stage-enter-from .projector-shell {
  transform: translate3d(0, 12px, 0) scale(0.986);
}

.projector-stage-leave-to .projector-shell {
  transform: translate3d(0, 6px, 0) scale(0.992);
}

@media (max-width: 920px) {
  .projector-hero-meta,
  .projector-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 600px) {
  .projector-overlay {
    padding: 10px;
  }

  .projector-topbar,
  .projector-hero-meta,
  .projector-grid,
  .projector-footer {
    padding-left: 14px;
    padding-right: 14px;
  }

  .kpi-strip {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .topbar-dot,
  .is-spinning,
  .ruler-breath-bar,
  .code-digit {
    animation: none;
  }

  .countdown-fill,
  .attendance-bar-fill,
  .stage-btn,
  .stage-icon-btn,
  .feed-item,
  .feed-slide-enter-active,
  .feed-slide-leave-active,
  .feed-slide-move,
  .projector-stage-enter-active,
  .projector-stage-leave-active,
  .projector-stage-enter-active .projector-shell,
  .projector-stage-leave-active .projector-shell {
    transition: none;
  }

  .feed-slide-enter-from,
  .feed-slide-leave-to,
  .projector-stage-enter-from .projector-shell,
  .projector-stage-leave-to .projector-shell {
    transform: none;
  }
}
</style>
