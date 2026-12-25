<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { CalendarPlus, Check, Clock, Copy, MapPin, Printer, User } from 'lucide-vue-next'
import BaseModal from '../ui/BaseModal.vue'
import SzuJointBrand from '../ui/SzuJointBrand.vue'
import { pushToast } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { getCappedStaggerMs } from '../../composables/useMotion'
import { usePrecisionTilt } from '../../composables/usePrecisionTilt'
import { formatJointClassName } from '../../utils/brandMeta'
import { SZU_PALETTE } from '../../utils/themePalette'
import { cleanBookTitle, formatDateRange } from '../../utils/format'
import { downloadActivityIcs } from '../../utils/icsCalendar'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  activity: { type: Object, default: null },
  holderName: { type: String, default: '' },
  holderNo: { type: String, default: '' },
  studentId: { type: [Number, String], default: 0 },
})

const emit = defineEmits(['update:modelValue', 'close'])

const passTicketRef = ref(null)
usePrecisionTilt(passTicketRef, {
  maxDeg: 2.2,
  perspective: 1100,
  damping: 0.16,
  returnDamping: 0.11,
  glareMaxOpacity: 1,
})

function hashSeed(actId, stuId) {
  let h = ((Number(actId) || 1) * 2654435761) ^ ((Number(stuId) || 7) * 2246822519)
  h = Math.imul(h ^ (h >>> 16), 0x45d9f3b)
  h = Math.imul(h ^ (h >>> 16), 0x45d9f3b)
  return (h ^ (h >>> 16)) >>> 0
}

const statusMode = computed(() => {
  const act = props.activity
  if (!act) return 'preview'
  const reg = String(act.my_reg_status || '').toUpperCase()
  const activeAtt = String(act.active_session?.my_attendance_status || '').toUpperCase()
  const latestAtt = String(act.latest_session?.my_attendance_status || '').toUpperCase()
  if (
    reg === 'CHECKED_IN' ||
    activeAtt === 'PRESENT' ||
    activeAtt === 'LATE' ||
    latestAtt === 'PRESENT' ||
    latestAtt === 'LATE'
  ) {
    return 'checked_in'
  }
  if (reg === 'REGISTERED') return 'registered'
  return 'preview'
})

const passCodeParts = computed(() => {
  const actId = Math.max(0, Number(props.activity?.activity_id) || 0)
  const stuId = Math.max(0, Number(props.studentId) || 0)
  const prefix = `A${String(actId % 100).padStart(2, '0')}`
  const suffix = String(hashSeed(actId, stuId) % 1000).padStart(3, '0')
  return {
    full: `${prefix}-${suffix}`,
    left: Array.from(prefix),
    right: Array.from(suffix),
  }
})

const PASS_ORG_LABEL = '深圳大学 · AI学院 × 大数据国家工程实验室'

const activityTitleText = computed(() => String(props.activity?.title || '').trim() || '班级活动')
const jointClassText = computed(() => formatJointClassName(props.activity?.class_name))
const locationText = computed(() => String(props.activity?.location || '').trim() || '待通知')

const timeText = computed(() =>
  formatDateRange(props.activity?.start_time, props.activity?.end_time, { fallback: '时间待定' }),
)

const displayHolderName = computed(() => String(props.holderName || '').trim() || '荣誉班同学')
const displayHolderNo = computed(() => String(props.holderNo || '').trim() || '—')

const stubHint = computed(() => {
  if (statusMode.value === 'checked_in') return '已完成现场签到核验'
  if (statusMode.value === 'registered') return '到场出示入场券，或输入现场口令签到'
  return '报名成功后即可用于现场核验'
})

const matrixCells = computed(() => {
  const actId = Number(props.activity?.activity_id) || 1
  const stuId = Number(props.studentId) || 0
  let state = hashSeed(actId, stuId) || 0x9e3779b9
  const nextBit = () => {
    state ^= state << 13
    state ^= state >>> 17
    state ^= state << 5
    return (state >>> 0) % 100 < 50
  }

  const size = 13
  const cells = []

  const inFinder = (r, c, r0, c0) => r >= r0 && r < r0 + 3 && c >= c0 && c < c0 + 3
  const isFinderBorderOrCenter = (r, c, r0, c0) => {
    const dr = r - r0
    const dc = c - c0
    return dr === 0 || dr === 2 || dc === 0 || dc === 2 || (dr === 1 && dc === 1)
  }
  const inQuietZone = (r, c) =>
    (r <= 3 && c <= 3) ||
    (r <= 3 && c >= size - 4) ||
    (r >= size - 4 && c <= 3) ||
    (r >= 5 && r <= 7 && c >= 5 && c <= 7)

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      let fill = null

      if (inFinder(r, c, 0, 0) && isFinderBorderOrCenter(r, c, 0, 0)) {
        fill = SZU_PALETTE.aiBlue
      } else if (inFinder(r, c, 0, size - 3) && isFinderBorderOrCenter(r, c, 0, size - 3)) {
        fill = SZU_PALETTE.aiBlue
      } else if (inFinder(r, c, size - 3, 0) && isFinderBorderOrCenter(r, c, size - 3, 0)) {
        fill = SZU_PALETTE.aiBlue
      } else if (r === 6 && c === 6) {
        fill = SZU_PALETTE.szuRed
      } else if (r >= 5 && r <= 7 && c >= 5 && c <= 7) {
        if (r === 5 || r === 7 || c === 5 || c === 7) fill = SZU_PALETTE.aiBlue
      } else if (!inQuietZone(r, c) && nextBit()) {
        fill = SZU_PALETTE.stageNavy
      }

      if (fill) {
        cells.push({ key: `${r}-${c}`, x: c + 1, y: r + 1, fill })
      }
    }
  }
  return cells
})

const { copied: copiedPassCode, copy: copyPassCode, reset: resetCopyPassCode } = useCopyFeedback({ duration: 2000 })
const isPrinting = ref(false)
const exportedIcs = ref(false)
let printLaunchTimer = null
let printFallbackTimer = null
let icsResetTimer = null

function clearFeedbackTimers() {
  if (printLaunchTimer) {
    clearTimeout(printLaunchTimer)
    printLaunchTimer = null
  }
  if (printFallbackTimer) {
    clearTimeout(printFallbackTimer)
    printFallbackTimer = null
  }
  if (icsResetTimer) {
    clearTimeout(icsResetTimer)
    icsResetTimer = null
  }
}

function resetActionFeedback() {
  clearFeedbackTimers()
  resetCopyPassCode()
  isPrinting.value = false
  exportedIcs.value = false
}

watch(
  () => [props.modelValue, props.activity?.activity_id],
  () => {
    resetActionFeedback()
  },
)

onBeforeUnmount(clearFeedbackTimers)

function getFlapDelayStyle(idx) {
  return { '--flap-delay': `${getCappedStaggerMs(idx, 36, 216)}ms` }
}

function handleClose() {
  emit('update:modelValue', false)
  emit('close')
}

function handleCopyPassCode() {
  const code = passCodeParts.value.full
  if (!code) return
  return copyPassCode(code, {
    successToast: {
      type: 'success',
      title: '入场码已复制',
      message: `入场码 ${code} 已复制到剪贴板`,
    },
    errorToast: {
      type: 'warning',
      title: '未能自动复制',
      message: `请手动记录入场码：${code}`,
    },
  })
}

function handlePrintPass() {
  if (!props.activity || isPrinting.value) return
  if (typeof window === 'undefined' || typeof window.print !== 'function') {
    pushToast({
      type: 'warning',
      title: '当前环境不支持直接打印',
      message: '请使用浏览器快捷键 Ctrl+P 打印或另存为 PDF',
    })
    return
  }

  isPrinting.value = true
  const finishPrint = () => {
    isPrinting.value = false
    if (printFallbackTimer) {
      clearTimeout(printFallbackTimer)
      printFallbackTimer = null
    }
  }

  window.addEventListener('afterprint', finishPrint, { once: true })
  printFallbackTimer = setTimeout(() => {
    window.removeEventListener('afterprint', finishPrint)
    finishPrint()
  }, 3500)

  printLaunchTimer = setTimeout(() => {
    printLaunchTimer = null
    try {
      window.print()
    } catch {
      window.removeEventListener('afterprint', finishPrint)
      finishPrint()
      pushToast({
        type: 'warning',
        title: '调起打印失败',
        message: '请按 Ctrl+P 手动打印电子入场券',
      })
    }
  }, 80)
}

function handleDownloadIcs() {
  if (!props.activity) return
  const res = downloadActivityIcs(props.activity)
  if (res.ok) {
    exportedIcs.value = true
    if (icsResetTimer) clearTimeout(icsResetTimer)
    icsResetTimer = setTimeout(() => {
      exportedIcs.value = false
      icsResetTimer = null
    }, 2000)
    pushToast({
      type: 'success',
      title: '已下载日程文件',
      message: `《${cleanBookTitle(props.activity.title)}》日程已保存，可双击导入日历`,
    })
  } else {
    pushToast({
      type: 'danger',
      title: '日历导出失败',
      message: res.error || '请稍后重试',
    })
  }
}
</script>

<template>
  <BaseModal
    :model-value="modelValue"
    title="活动电子入场券"
    max-width="500px"
    @update:model-value="emit('update:modelValue', $event)"
    @close="emit('close')"
  >
    <div v-if="activity" ref="passTicketRef" class="pass-ticket">
      <section class="pass-head" aria-label="活动入场信息">
        <div class="pass-top-bar">
          <div class="pass-brand">
            <SzuJointBrand class="pass-crest" variant="on-dark" size="sm" :show-text="false" />
            <div class="pass-brand-meta">
              <span class="pass-brand-org" :title="PASS_ORG_LABEL">{{ PASS_ORG_LABEL }}</span>
              <span class="pass-brand-code">
                <span class="pass-brand-class" :title="jointClassText">{{ jointClassText }}</span>
                <span
                  v-if="Number(activity.reward_points) > 0"
                  class="pass-pts mono-meta"
                  :title="`出席核验后发放 +${activity.reward_points} 第二课堂积分`"
                >+{{ activity.reward_points }} 分</span>
              </span>
            </div>
          </div>

          <div
            v-if="modelValue && statusMode === 'checked_in'"
            :key="`stamp-${activity.activity_id}`"
            class="verified-stamp"
            role="status"
            aria-label="已核验入场"
            title="已核验入场（VERIFIED）"
          >
            <span class="verified-stamp-zh">已核验入场</span>
            <span class="verified-stamp-en mono-meta" translate="no">VERIFIED</span>
          </div>
          <span
            v-else-if="statusMode === 'registered'"
            class="pass-status-chip is-brass"
            title="待现场签到"
          >待现场签到</span>
          <span
            v-else-if="statusMode === 'preview'"
            class="pass-status-chip is-preview"
            title="活动预览票"
          >活动预览票</span>
        </div>

        <h3 class="pass-title" :title="activityTitleText">
          {{ activityTitleText }}
        </h3>

        <dl class="pass-meta-grid">
          <div class="pass-meta-item is-full">
            <dt class="meta-label">
              <Clock class="meta-icon" :size="12" aria-hidden="true" />
              <span>活动时间</span>
            </dt>
            <dd class="meta-val mono-meta" :title="timeText">{{ timeText }}</dd>
          </div>

          <div class="pass-meta-item is-full">
            <dt class="meta-label">
              <MapPin class="meta-icon" :size="12" aria-hidden="true" />
              <span>活动地点</span>
            </dt>
            <dd class="meta-val" :title="locationText">{{ locationText }}</dd>
          </div>

          <div class="pass-meta-item">
            <dt class="meta-label">
              <User class="meta-icon" :size="12" aria-hidden="true" />
              <span>持票人</span>
            </dt>
            <dd class="meta-val" :title="displayHolderName">{{ displayHolderName }}</dd>
          </div>

          <div class="pass-meta-item">
            <dt class="meta-label">
              <span>学号</span>
            </dt>
            <dd class="meta-val mono-meta" :title="displayHolderNo">{{ displayHolderNo }}</dd>
          </div>
        </dl>
      </section>

      <div class="pass-tear" aria-hidden="true">
        <span class="tear-notch tear-notch--left" />
        <span class="tear-line" />
        <span class="tear-notch tear-notch--right" />
      </div>

      <section class="pass-stub" aria-label="入场核验码">
        <div class="stub-code-col">
          <div class="stub-head-row">
            <span class="stub-label">电子入场码</span>
            <div class="stub-head-actions">
              <span
                class="stub-serial mono-meta tabular-nums"
                :title="`防伪票号 NO.${passCodeParts.full}`"
                translate="no"
              >NO.{{ passCodeParts.full }}</span>
              <button
                type="button"
                class="stub-copy-btn"
                :class="{ 'is-copied': copiedPassCode }"
                :aria-label="copiedPassCode ? `已复制入场码 ${passCodeParts.full}` : `复制入场码 ${passCodeParts.full}`"
                :title="copiedPassCode ? '已复制到剪贴板' : `复制入场码 ${passCodeParts.full}`"
                @click="handleCopyPassCode"
              >
                <Check v-if="copiedPassCode" class="meta-icon" :size="11" aria-hidden="true" />
                <Copy v-else class="meta-icon" :size="11" aria-hidden="true" />
                <span>{{ copiedPassCode ? '已复制' : '复制' }}</span>
              </button>
            </div>
          </div>
          <div
            class="flap-row"
            :title="`电子入场码 ${passCodeParts.full}`"
            :aria-label="`入场码 ${passCodeParts.full}`"
          >
            <span
              v-for="(ch, i) in passCodeParts.left"
              :key="`l-${i}`"
              class="flap-tile is-tech mono-meta"
              :style="getFlapDelayStyle(i)"
              translate="no"
            >{{ ch }}</span>
            <span class="flap-dash mono-meta" aria-hidden="true">-</span>
            <span
              v-for="(ch, i) in passCodeParts.right"
              :key="`r-${i}`"
              class="flap-tile mono-meta"
              :style="getFlapDelayStyle(i + 3)"
              translate="no"
            >{{ ch }}</span>
          </div>
          <p class="stub-hint" :title="stubHint">{{ stubHint }}</p>
        </div>

        <div class="stub-matrix-col">
          <div class="matrix-frame" :title="`核验码 ${passCodeParts.full}`">
            <svg
              class="matrix-svg"
              viewBox="0 0 15 15"
              width="86"
              height="86"
              shape-rendering="crispEdges"
              role="img"
              :aria-label="`活动核验码图形 ${passCodeParts.full}`"
            >
              <rect x="0" y="0" width="15" height="15" fill="#FFFFFF" />
              <rect
                v-for="cell in matrixCells"
                :key="cell.key"
                :x="cell.x"
                :y="cell.y"
                width="1"
                height="1"
                :fill="cell.fill"
              />
            </svg>
          </div>
          <span class="matrix-caption mono-meta" :title="passCodeParts.full" translate="no">{{ passCodeParts.full }}</span>
        </div>
      </section>
    </div>

    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline pass-footer-btn"
        :disabled="!activity || isPrinting"
        :aria-busy="isPrinting"
        title="打印或另存为 PDF 电子入场券"
        @click="handlePrintPass"
      >
        <Printer class="meta-icon" :size="15" aria-hidden="true" />
        <span>{{ isPrinting ? '正在准备打印…' : '打印通行证' }}</span>
      </button>
      <button
        type="button"
        class="ed-btn ed-btn--ink pass-footer-btn"
        :class="{ 'is-done': exportedIcs }"
        :disabled="!activity"
        title="导出 .ics 日程文件到系统日历"
        @click="handleDownloadIcs"
      >
        <Check v-if="exportedIcs" class="meta-icon" :size="15" aria-hidden="true" />
        <CalendarPlus v-else class="meta-icon" :size="15" aria-hidden="true" />
        <span>{{ exportedIcs ? '已导出日程' : '下载到日历 (.ics)' }}</span>
      </button>
      <button type="button" class="ed-btn ed-btn--outline pass-footer-btn" @click="handleClose">
        关闭
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.pass-ticket {
  position: relative;
  min-width: 0;
  max-width: 100%;
  border: 1px solid var(--tech-blue);
  border-radius: 0;
  background-color: var(--bg-canvas);
  box-shadow:
    0 16px 36px -14px rgba(15, 27, 45, 0.3),
    0 4px 12px -2px rgba(15, 27, 45, 0.13);
  overflow: hidden;
  animation: passTicketArrive 300ms var(--ease-out-expo) both;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

@keyframes passTicketArrive {
  0% {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  100% {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.pass-ticket::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 4;
  pointer-events: none;
  contain: strict;
  opacity: var(--tilt-glare-opacity, 0);
  background-image:
    radial-gradient(
      250px circle at var(--glare-x, 50%) var(--glare-y, 35%),
      rgba(255, 252, 245, 0.26) 0%,
      rgba(207, 175, 112, 0.16) 36%,
      rgba(24, 47, 83, 0.04) 62%,
      transparent 78%
    ),
    linear-gradient(
      var(--glare-angle, 118deg),
      transparent 28%,
      rgba(255, 250, 242, 0.13) 44%,
      rgba(207, 175, 112, 0.18) 51%,
      rgba(255, 252, 246, 0.09) 57%,
      transparent 72%
    );
  mix-blend-mode: soft-light;
}

.pass-ticket::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 3;
  pointer-events: none;
  box-shadow:
    inset 0 1px 0 rgba(255, 252, 245, 0.22),
    inset 0 0 0 1px rgba(207, 175, 112, 0.16);
}

.pass-head {
  position: relative;
  padding: 20px 22px 18px;
  background-color: var(--tech-blue);
  background-image:
    linear-gradient(155deg, rgba(255, 252, 245, 0.05) 0%, transparent 48%, rgba(15, 27, 45, 0.18) 100%),
    repeating-linear-gradient(
      90deg,
      rgba(255, 255, 255, 0.018) 0 1px,
      transparent 1px 18px
    );
  border-top: 2px solid var(--brass-bright);
  color: var(--stage-ink);
  min-width: 0;
}

.pass-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-width: 0;
  margin-bottom: 14px;
}

.pass-brand {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: 1 1 auto;
  min-width: 0;
}

.pass-crest {
  flex-shrink: 0;
}

.pass-brand-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.pass-brand-org {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--stage-ink);
  letter-spacing: 0.01em;
}

.pass-brand-code {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  max-width: 100%;
  font-size: 11.5px;
  letter-spacing: 0.02em;
  color: var(--stage-muted);
}

.pass-brand-class {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pass-pts {
  padding: 1px 6px;
  border: 1px solid var(--brass);
  background-color: rgba(138, 106, 47, 0.24);
  color: var(--brass-bright);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.pass-status-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
  flex-shrink: 0;
}

.pass-status-chip.is-brass {
  border: 1px solid var(--brass);
  background-color: rgba(138, 106, 47, 0.26);
  color: var(--brass-bright);
}

.pass-status-chip.is-preview {
  border: 1px solid var(--stage-hairline);
  background-color: rgba(244, 246, 250, 0.08);
  color: var(--stage-muted);
}

.verified-stamp {
  position: relative;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 5px 11px 4px;
  margin: 2px 2px 0 0;
  border: 1.5px solid var(--accent-bright);
  background-color: var(--accent);
  background-image: linear-gradient(160deg, rgba(255, 248, 242, 0.14) 0%, transparent 55%, rgba(61, 5, 24, 0.24) 100%);
  color: var(--ink-on-brand);
  outline: 1px solid rgba(250, 232, 238, 0.36);
  outline-offset: -4px;
  box-shadow:
    inset 0 1px 0 rgba(255, 250, 245, 0.22),
    0 5px 12px -4px rgba(77, 6, 32, 0.56);
  transform: rotate(-3deg);
  transform-origin: center;
  white-space: nowrap;
  flex-shrink: 0;
  user-select: none;
  animation: passStampDrop 420ms var(--ease-out-expo) 90ms both;
}

.verified-stamp-zh {
  font-size: 12px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: 0.06em;
  color: var(--ink-on-brand);
  white-space: nowrap;
}

.verified-stamp-en {
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.05;
  letter-spacing: 0.1em;
  color: var(--accent-soft);
  white-space: nowrap;
}

@keyframes passStampDrop {
  0% {
    opacity: 0;
    transform: translate3d(0, -10px, 0) rotate(-6deg) scale(1.26);
  }
  100% {
    opacity: 1;
    transform: translate3d(0, 0, 0) rotate(-3deg) scale(1);
  }
}

.pass-title {
  margin: 0 0 16px;
  min-width: 0;
  max-width: 100%;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  font-family: var(--font-display);
  font-size: 19.5px;
  font-weight: 500;
  line-height: 1.32;
  color: var(--stage-ink);
  overflow-wrap: anywhere;
}

.pass-meta-grid {
  margin: 0;
  padding-top: 14px;
  border-top: 1px solid var(--stage-hairline);
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 11px 16px;
  min-width: 0;
  max-width: 100%;
}

.pass-meta-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
}

.pass-meta-item.is-full {
  grid-column: 1 / -1;
}

.meta-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--stage-muted);
  line-height: 1.2;
  white-space: nowrap;
  flex-shrink: 0;
}

.meta-icon {
  flex-shrink: 0;
}

.meta-val {
  margin: 0;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--stage-ink);
  line-height: 1.38;
}

.pass-tear {
  position: relative;
  height: 20px;
  display: flex;
  align-items: center;
  background: linear-gradient(
    to bottom,
    var(--tech-blue) 0 47%,
    rgba(15, 27, 45, 0.24) 47% 50%,
    rgba(255, 252, 245, 0.65) 50% 53%,
    var(--bg-canvas) 53% 100%
  );
}

.tear-line {
  width: 100%;
  height: 6px;
  margin: 0 15px;
  background-image:
    radial-gradient(circle, var(--surface-card) 1.5px, rgba(24, 47, 83, 0.34) 1.8px, transparent 2.4px),
    linear-gradient(to right, rgba(24, 47, 83, 0.16), rgba(138, 106, 47, 0.32) 50%, rgba(24, 47, 83, 0.16));
  background-size: 10px 6px, 100% 1px;
  background-position: center center, center center;
  background-repeat: repeat-x, no-repeat;
}

.tear-notch {
  position: absolute;
  top: 2px;
  width: 10px;
  height: 16px;
  background-color: var(--tech-blue);
  pointer-events: none;
}

.tear-notch::after {
  content: '';
  position: absolute;
  inset: 1px 0;
  background-color: var(--surface-card);
}

.tear-notch--left {
  left: -1px;
  border-radius: 0 10px 10px 0;
}

.tear-notch--left::after {
  left: 0;
  right: 1px;
  border-radius: 0 9px 9px 0;
}

.tear-notch--right {
  right: -1px;
  border-radius: 10px 0 0 10px;
}

.tear-notch--right::after {
  left: 1px;
  right: 0;
  border-radius: 9px 0 0 9px;
}

.pass-stub {
  position: relative;
  padding: 19px 22px 21px;
  background-color: #f6f3ec;
  background-image:
    linear-gradient(180deg, rgba(255, 253, 248, 0.72) 0%, rgba(246, 243, 236, 0.45) 48%, rgba(235, 230, 218, 0.52) 100%),
    repeating-linear-gradient(
      0deg,
      rgba(138, 106, 47, 0.032) 0 1px,
      transparent 1px 6px
    ),
    repeating-linear-gradient(
      -45deg,
      rgba(24, 47, 83, 0.022) 0 1px,
      transparent 1px 11px
    );
  box-shadow:
    inset 0 1px 0 rgba(255, 252, 245, 0.85),
    inset 0 -10px 18px -12px rgba(138, 106, 47, 0.14);
  color: var(--ink-primary);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
}

.pass-stub::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: 0.055;
  background-image: var(--paper-grain-svg);
  background-repeat: repeat;
  background-size: var(--paper-grain-size, 220px 220px);
}

.pass-stub > * {
  position: relative;
  z-index: 1;
}

.stub-code-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  max-width: 100%;
  flex: 1 1 auto;
}

.stub-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 8px;
  min-width: 0;
  max-width: 100%;
  padding-bottom: 5px;
  border-bottom: 1px solid var(--hairline);
}

.stub-head-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  min-width: 0;
  max-width: 100%;
}

.stub-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  letter-spacing: 0.05em;
  white-space: nowrap;
  flex-shrink: 0;
}

.stub-serial {
  padding: 1px 6px;
  border: 1px solid rgba(138, 106, 47, 0.34);
  background-color: rgba(138, 106, 47, 0.08);
  color: var(--brass);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  white-space: nowrap;
  flex-shrink: 0;
}

.stub-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 24px;
  padding: 0 8px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 150ms var(--ease-editorial),
    border-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial),
    transform 140ms var(--ease-editorial);
}

.stub-copy-btn:hover {
  border-color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
}

.stub-copy-btn:active {
  transform: scale(0.96);
}

.stub-copy-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.stub-copy-btn.is-copied {
  border-color: var(--jade);
  background-color: var(--jade-soft);
  color: var(--jade);
}

.flap-row {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: nowrap;
  white-space: nowrap;
  max-width: 100%;
}

.flap-tile {
  position: relative;
  width: 30px;
  height: 38px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background-color: var(--stage-dark);
  background-image: linear-gradient(
    to bottom,
    rgba(255, 255, 255, 0.08) 0%,
    transparent 49%,
    rgba(0, 0, 0, 0.14) 51%,
    rgba(0, 0, 0, 0.04) 100%
  );
  color: var(--stage-ink);
  border: 1px solid var(--stage-dark);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.12),
    0 2px 5px -2px rgba(15, 27, 45, 0.24);
  font-size: 17px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1;
  animation: flapTileReveal 280ms var(--ease-out-expo) both;
  animation-delay: var(--flap-delay, 0ms);
}

@keyframes flapTileReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 5px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.flap-tile.is-tech {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue-hover);
  box-shadow:
    inset 0 1px 0 rgba(207, 175, 112, 0.24),
    0 1px 2px rgba(24, 47, 83, 0.18);
}

.flap-tile::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  height: 1px;
  background-color: rgba(196, 210, 230, 0.26);
  box-shadow: 0 -1px 0 rgba(10, 18, 30, 0.28);
  pointer-events: none;
}

.flap-dash {
  padding: 0 2px;
  font-size: 16px;
  font-weight: 700;
  color: var(--brass);
  flex-shrink: 0;
}

.stub-hint {
  margin: 2px 0 0;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink-secondary);
}

.stub-matrix-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.matrix-frame {
  padding: 6px;
  background-color: var(--surface-card);
  background-image:
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass)),
    linear-gradient(var(--brass), var(--brass));
  background-size:
    8px 1.5px, 1.5px 8px,
    8px 1.5px, 1.5px 8px,
    8px 1.5px, 1.5px 8px,
    8px 1.5px, 1.5px 8px;
  background-position:
    top left, top left,
    top right, top right,
    bottom left, bottom left,
    bottom right, bottom right;
  background-repeat: no-repeat;
  border: 1px solid var(--tech-blue-border);
  box-shadow: inset 0 0 0 1px rgba(24, 47, 83, 0.04);
  line-height: 0;
}

.matrix-svg {
  display: block;
  width: 86px;
  height: 86px;
}

.matrix-caption {
  padding: 1px 7px;
  background-color: var(--surface-card);
  border: 1px solid var(--hairline);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  letter-spacing: 0.06em;
  white-space: nowrap;
  flex-shrink: 0;
}

.pass-footer-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.pass-footer-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.pass-footer-btn.is-done {
  background-color: var(--jade);
  border-color: var(--jade);
  color: var(--ink-on-brand);
}

@media (max-width: 480px) {
  .pass-head {
    padding: 16px 16px 14px;
  }

  .pass-top-bar {
    flex-wrap: wrap;
    align-items: flex-start;
  }

  .verified-stamp {
    transform: none;
    margin: 0;
  }

  .pass-stub {
    padding: 16px;
    flex-direction: column;
    align-items: flex-start;
    gap: 14px;
  }

  .stub-code-col {
    width: 100%;
  }

  .stub-matrix-col {
    align-self: flex-start;
    flex-direction: row;
    align-items: center;
    gap: 10px;
  }

  .flap-tile {
    width: 28px;
    height: 36px;
    font-size: 16px;
  }
}

@media (max-width: 400px) {
  .pass-meta-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media print {
  .pass-ticket {
    box-shadow: none;
    transform: none !important;
    border: 1.5px solid #182F53;
    background-color: #FFFFFF;
    color: #141C26;
    break-inside: avoid;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }

  .pass-ticket::before,
  .pass-ticket::after {
    display: none !important;
    opacity: 0 !important;
  }

  .pass-head {
    background-color: #FFFFFF;
    background-image: none;
    color: #141C26;
    border-top: 3px solid #7A0C35;
    border-bottom: 1px dashed rgba(24, 47, 83, 0.28);
  }

  .pass-head :deep(.crest-slot.is-szu .crest-img) {
    filter: brightness(0);
  }

  .pass-head :deep(.crest-slot.is-ai),
  .pass-head :deep(.crest-slot.is-bdsc) {
    box-shadow: none;
  }

  .pass-head :deep(.crest-slot.is-bdsc .crest-img) {
    filter: none;
  }

  .pass-head :deep(.crest-sep) {
    background-color: rgba(24, 47, 83, 0.28);
  }

  .pass-brand-org {
    color: #182F53;
  }

  .pass-brand-code,
  .meta-label {
    color: #425063;
  }

  .pass-pts,
  .pass-status-chip.is-brass {
    background-color: #F8F4EC;
    border-color: #8A6A2F;
    color: #8A6A2F;
  }

  .pass-status-chip.is-preview {
    background-color: #ECEAE4;
    border-color: rgba(24, 47, 83, 0.28);
    color: #425063;
  }

  .verified-stamp {
    background-color: #F6EFF2;
    border: 1.5px solid #7A0C35;
    outline-color: rgba(122, 12, 53, 0.42);
    color: #7A0C35;
    animation: none;
    opacity: 1;
    transform: rotate(-3deg) scale(1);
  }

  .verified-stamp-zh,
  .verified-stamp-en {
    color: #7A0C35;
  }

  .pass-title {
    display: block;
    -webkit-line-clamp: unset;
    overflow: visible;
    color: #141C26;
  }

  .meta-val {
    white-space: normal;
    overflow: visible;
    text-overflow: clip;
    color: #141C26;
  }

  .stub-hint {
    white-space: normal;
    overflow: visible;
    text-overflow: clip;
  }

  .pass-meta-grid {
    border-top-color: rgba(24, 47, 83, 0.22);
  }

  .pass-tear {
    background: #FFFFFF;
  }

  .tear-line {
    height: 0;
    background: none;
    border-top: 1px dashed #182F53;
  }

  .tear-notch {
    background-color: #182F53;
  }

  .tear-notch::after {
    background-color: #FFFFFF;
  }

  .pass-stub {
    background-color: #F5F4F0;
    background-image: none;
    box-shadow: none;
    color: #141C26;
  }

  .pass-stub::before {
    display: none;
  }

  .stub-head-row {
    border-bottom-color: rgba(24, 47, 83, 0.2);
  }

  .stub-serial {
    background-color: #FFFFFF;
    border-color: #182F53;
    color: #182F53;
  }

  .stub-copy-btn {
    display: none !important;
  }

  .stub-label,
  .stub-hint,
  .matrix-caption {
    color: #425063;
  }

  .flap-tile {
    background-color: #FFFFFF;
    background-image: none;
    box-shadow: none;
    color: #141C26;
    border: 1.5px solid #182F53;
  }

  .flap-tile.is-tech {
    background-color: #F6EFF2;
    box-shadow: none;
    color: #7A0C35;
    border-color: #7A0C35;
  }

  .flap-tile::after {
    background-color: rgba(24, 47, 83, 0.16);
    box-shadow: none;
  }

  .flap-dash {
    color: #182F53;
  }

  .matrix-frame {
    padding: 4px;
    border-color: #182F53;
    background-color: #FFFFFF;
    background-image: none;
    box-shadow: none;
  }

  .matrix-caption {
    background-color: #FFFFFF;
    border-color: rgba(24, 47, 83, 0.24);
  }
}

@media (prefers-reduced-motion: reduce) {
  .pass-ticket {
    animation: none;
    transform: none !important;
  }

  .pass-ticket::before {
    display: none;
    opacity: 0;
  }

  .verified-stamp {
    animation: none;
    opacity: 1;
    transform: rotate(-3deg) scale(1);
  }

  .flap-tile {
    animation: none;
  }

  .stub-copy-btn {
    transition: none;
  }

  .stub-copy-btn:active {
    transform: none;
  }
}
</style>

<style>
@media screen {
  .ed-modal-panel:has(.pass-ticket) {
    max-height: calc(100vh - 48px);
    max-height: calc(100dvh - 48px);
    overflow: hidden;
  }

  @media (max-height: 800px) {
    .ed-modal-overlay:has(.pass-ticket) {
      padding-top: 16px;
      padding-bottom: 16px;
    }

    .ed-modal-panel:has(.pass-ticket) {
      max-height: calc(100vh - 32px);
      max-height: calc(100dvh - 32px);
    }
  }
}

@media print {
  body:has(.ed-modal-overlay .pass-ticket) > *:not(.ed-modal-overlay) {
    display: none !important;
  }

  .ed-modal-overlay:has(.pass-ticket) {
    position: static !important;
    inset: auto !important;
    display: block !important;
    padding: 0 !important;
    background: transparent !important;
    background-color: transparent !important;
    backdrop-filter: none !important;
    overflow: visible !important;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }

  .ed-modal-overlay:has(.pass-ticket) .ed-modal-panel {
    max-width: 100% !important;
    max-height: none !important;
    box-shadow: none !important;
    border: none !important;
    background-color: #FFFFFF !important;
    color: #141C26 !important;
  }

  .ed-modal-overlay:has(.pass-ticket) .ed-modal-header {
    background-color: #FFFFFF !important;
    border-bottom: 2px solid #7A0C35 !important;
    padding: 0 0 10px !important;
    margin-bottom: 14px !important;
  }

  .ed-modal-overlay:has(.pass-ticket) .ed-modal-title {
    color: #141C26 !important;
  }

  .ed-modal-overlay:has(.pass-ticket) .ed-modal-body {
    overflow: visible !important;
    padding: 0 !important;
  }

  .ed-modal-overlay:has(.pass-ticket) .ed-modal-close,
  .ed-modal-overlay:has(.pass-ticket) .ed-modal-footer {
    display: none !important;
  }
}
</style>
