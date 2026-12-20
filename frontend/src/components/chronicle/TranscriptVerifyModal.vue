<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { ShieldCheck, ShieldAlert, RotateCcw, Search, CheckCircle2, Copy, Check } from 'lucide-vue-next'
import api, { pushToast } from '../../api/client'
import { copyToClipboard, extractErrorMessage, formatDateTime } from '../../utils/format'
import { SZU_BRAND, formatJointClassName } from '../../utils/brandMeta'
import { buildMatrixCells } from '../../utils/svgQrGenerator'
import BaseModal from '../ui/BaseModal.vue'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  initialCode: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'close', 'verified'])

const inputRef = ref(null)
const codeInput = ref('')
const loading = ref(false)
const verifyState = ref('idle')
const verifiedRecord = ref(null)
const failMessage = ref('')
const lastQueriedCode = ref('')
const resultAnimKey = ref(0)
const copiedVerifiedCode = ref(false)
const copyAnnouncement = ref('')
let verifySeq = 0
let copyResetTimer = null
let isUnmounted = false

const normalizedInput = computed(() => String(codeInput.value || '').trim().toUpperCase())

const matrixRects = computed(() => {
  const code = verifiedRecord.value?.code || normalizedInput.value
  if (!code) return []
  const cells = buildMatrixCells(code)
  const rects = []
  for (let r = 0; r < cells.length; r += 1) {
    for (let c = 0; c < cells[r].length; c += 1) {
      if (cells[r][c]) rects.push({ x: c + 1, y: r + 1, k: `${r}-${c}` })
    }
  }
  return rects
})

function resolveFeeStatus(res, stu, summary) {
  const rawLabel =
    res?.fee_status_label ??
    res?.fee_status_text ??
    summary?.fee_status_label ??
    stu?.fee_status_label
  if (typeof rawLabel === 'string' && rawLabel.trim()) {
    const label = rawLabel.trim()
    return { label, tone: /已缴|缴清|结清|正常|免缴/.test(label) ? 'jade' : 'accent' }
  }

  const rawCode = String(res?.fee_status ?? summary?.fee_status ?? stu?.fee_status ?? '').trim().toUpperCase()
  if (rawCode) {
    if (['PAID', 'CLEARED', 'SETTLED', 'ALL_PAID', 'EXEMPT', '已缴清'].includes(rawCode)) {
      return { label: '已缴清', tone: 'jade' }
    }
    if (['PARTIAL', 'UNPAID', 'PENDING', 'OVERDUE', '待缴纳'].includes(rawCode)) {
      return { label: '存在待缴', tone: 'accent' }
    }
    return { label: rawCode, tone: 'brass' }
  }

  const boolFlag = res?.fee_paid ?? summary?.fee_paid ?? stu?.fee_paid
  if (typeof boolFlag === 'boolean') {
    return boolFlag ? { label: '已缴清', tone: 'jade' } : { label: '存在待缴', tone: 'accent' }
  }

  const paidCnt = Number(res?.fee_paid_batches ?? summary?.fee_paid_batches ?? NaN)
  const totalCnt = Number(res?.fee_total_batches ?? summary?.fee_total_batches ?? NaN)
  if (Number.isFinite(paidCnt) && Number.isFinite(totalCnt)) {
    if (totalCnt === 0 || paidCnt >= totalCnt) return { label: '已缴清', tone: 'jade' }
    return { label: `已缴 ${paidCnt}/${totalCnt} 期`, tone: 'accent' }
  }

  return { label: '档案已核对', tone: 'jade' }
}

function normalizeVerifyResponse(res, queriedCode) {
  if (!res || typeof res !== 'object') {
    return { ok: false, message: '未查到对应证明记录，请核对核验码。' }
  }

  const statusText = String(res.status || res.verify_status || '').trim().toUpperCase()
  const explicitlyInvalid =
    res.valid === false ||
    res.verified === false ||
    res.is_valid === false ||
    res.matched === false ||
    statusText === 'INVALID' ||
    statusText === 'NOT_FOUND' ||
    statusText === 'EXPIRED'

  if (explicitlyInvalid) {
    return {
      ok: false,
      message: res.message || res.reason || res.detail || '核验码与系统档案不匹配，请检查后重试。',
    }
  }

  const stu = res.student || res.profile || res.student_info || {}
  const summary = res.summary || res.stats || res.snapshot || res.metrics || {}
  const code = String(res.verification_code || res.cert_code || res.code || queriedCode).trim().toUpperCase()
  const studentName = String(
    stu.real_name || stu.student_name || stu.name || res.real_name || res.student_name || res.name || '',
  ).trim()
  const studentNo = String(stu.student_no || res.student_no || '').trim()

  if (!studentName && !studentNo && res.valid !== true && res.verified !== true && res.is_valid !== true) {
    return { ok: false, message: '未查到对应学生档案，请确认编号完整。' }
  }

  const rawActCount =
    summary.attended_count ??
    res.attended_count ??
    res.attended_activity_count ??
    res.activity_count ??
    res.activities_count ??
    summary.attended_activity_count ??
    summary.activity_count ??
    summary.attended_session_count ??
    stu.activity_count ??
    (Array.isArray(res.activities) ? res.activities.length : null) ??
    (Array.isArray(res.activity_records) ? res.activity_records.length : null)

  const rawHonorCount =
    summary.awards_count ??
    res.awards_count ??
    res.honor_count ??
    res.honors_count ??
    res.award_count ??
    summary.honor_count ??
    summary.award_count ??
    stu.honor_count ??
    (Array.isArray(res.honors) ? res.honors.length : null) ??
    (Array.isArray(res.award_candidacies) ? res.award_candidacies.length : null) ??
    0

  const rawPoints = summary.activity_points ?? res.activity_points ?? stu.activity_points ?? null
  const feeMeta = resolveFeeStatus(res, stu, summary)
  const verifiedAt = res.verified_at || res.issued_at || res.generated_at || res.created_at || new Date().toISOString()

  return {
    ok: true,
    record: {
      code,
      studentName: studentName || '—',
      studentNo: studentNo || '—',
      className: formatJointClassName(stu.class_full_name || res.class_name || stu.class_name || SZU_BRAND.classDisplay),
      positionName: String(stu.role_title || stu.position_name || res.role_title || res.position_name || '班级成员'),
      activityCount: rawActCount != null && Number.isFinite(Number(rawActCount)) ? Number(rawActCount) : 0,
      feeStatusLabel: feeMeta.label,
      feeStatusTone: feeMeta.tone,
      honorCount: rawHonorCount != null && Number.isFinite(Number(rawHonorCount)) ? Number(rawHonorCount) : 0,
      activityPoints: rawPoints != null && Number.isFinite(Number(rawPoints)) ? Number(rawPoints) : null,
      verifiedAt: formatDateTime(verifiedAt),
    },
  }
}

function clearCopyState() {
  if (copyResetTimer) {
    clearTimeout(copyResetTimer)
    copyResetTimer = null
  }
  copiedVerifiedCode.value = false
  copyAnnouncement.value = ''
}

async function handleVerify() {
  if (loading.value) return
  const code = normalizedInput.value
  clearCopyState()
  if (!code) {
    verifyState.value = 'invalid'
    verifiedRecord.value = null
    failMessage.value = '请输入证明右下角的防伪核验码。'
    nextTick(() => inputRef.value?.focus())
    return
  }

  const seq = ++verifySeq
  loading.value = true
  failMessage.value = ''
  lastQueriedCode.value = code

  try {
    const res = await api.get(`/chronicle/verify/${encodeURIComponent(code)}`, { silentTriggerBanner: true })
    if (seq !== verifySeq) return
    const parsed = normalizeVerifyResponse(res, code)
    if (parsed.ok) {
      verifiedRecord.value = parsed.record
      verifyState.value = 'valid'
      resultAnimKey.value += 1
      emit('verified', parsed.record)
    } else {
      verifiedRecord.value = null
      verifyState.value = 'invalid'
      failMessage.value = parsed.message
    }
  } catch (err) {
    if (seq !== verifySeq) return
    verifiedRecord.value = null
    verifyState.value = 'invalid'
    const fallback =
      err?.status === 404 || err?.status === 400
        ? '未查到对应证明记录，请核对编号后重试。'
        : '核验服务暂时不可用，请稍后重试。'
    failMessage.value = extractErrorMessage(err, fallback) || fallback
  } finally {
    if (seq === verifySeq) loading.value = false
  }
}

async function handleCopyCode() {
  const code = verifiedRecord.value?.code
  if (!code) return
  const ok = await copyToClipboard(code)
  if (isUnmounted || !props.modelValue) return
  if (ok) {
    if (copyResetTimer) clearTimeout(copyResetTimer)
    copiedVerifiedCode.value = true
    copyAnnouncement.value = `已复制核验编号 ${code}`
    copyResetTimer = setTimeout(() => {
      copiedVerifiedCode.value = false
      copyAnnouncement.value = ''
      copyResetTimer = null
    }, 2000)
    pushToast({ type: 'success', title: '核验编号已复制', message: code })
  } else {
    pushToast({ type: 'warning', title: '复制失败', message: '未能自动复制，请手动选中复制' })
  }
}

function handleClearAndRetry() {
  verifySeq += 1
  loading.value = false
  codeInput.value = ''
  verifyState.value = 'idle'
  verifiedRecord.value = null
  failMessage.value = ''
  lastQueriedCode.value = ''
  clearCopyState()
  nextTick(() => inputRef.value?.focus())
}

function handleCloseModal() {
  emit('update:modelValue', false)
  emit('close')
}

watch(
  () => [props.modelValue, props.initialCode],
  ([open, nextCode], [prevOpen, prevCode] = []) => {
    if (!open) {
      verifySeq += 1
      loading.value = false
      clearCopyState()
      return
    }
    const cleaned = String(nextCode || '').trim().toUpperCase()
    const prevCleaned = String(prevCode || '').trim().toUpperCase()
    if (!prevOpen) {
      if (cleaned) codeInput.value = cleaned
      if (cleaned !== lastQueriedCode.value) {
        verifyState.value = 'idle'
        verifiedRecord.value = null
        failMessage.value = ''
      }
      nextTick(() => {
        if (!cleaned) inputRef.value?.focus()
      })
    } else if (cleaned && cleaned !== prevCleaned) {
      codeInput.value = cleaned
      verifyState.value = 'idle'
      verifiedRecord.value = null
      failMessage.value = ''
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  isUnmounted = true
  verifySeq += 1
  clearCopyState()
})
</script>

<template>
  <BaseModal
    :model-value="modelValue"
    title="第二课堂与班务实践核验证明"
    subtitle="输入证明右下角防伪核验码，核对学院系统档案"
    max-width="560px"
    @update:model-value="emit('update:modelValue', $event)"
    @close="emit('close')"
  >
    <div class="verify-stack">
      <span class="sr-only" aria-live="polite">{{ copyAnnouncement }}</span>
      <form class="verify-form" @submit.prevent="handleVerify">
        <label class="field-label" for="transcript-verify-input">
          <span>防伪核验码</span>
          <span class="mono-meta text-muted">格式如 IEEE-CCT-2026-XXXXXXXX</span>
        </label>
        <div class="verify-input-row">
          <input
            id="transcript-verify-input"
            ref="inputRef"
            v-model="codeInput"
            type="text"
            class="ed-input verify-code-input mono-meta"
            placeholder="输入防伪核验码，如 IEEE-CCT-2026-XXXXXXXX"
            autocomplete="off"
            spellcheck="false"
            :disabled="loading"
          />
          <button
            type="submit"
            class="ed-btn ed-btn--ink verify-submit-btn"
            :disabled="loading || !normalizedInput"
          >
            <Search :size="14" aria-hidden="true" />
            <span>{{ loading ? '核验中…' : '立即核验' }}</span>
          </button>
        </div>
      </form>

      <section
        v-if="verifyState === 'valid' && verifiedRecord"
        :key="resultAnimKey"
        class="verify-result-card"
        aria-live="polite"
        aria-label="深圳大学人工智能学院 · 第二课堂与班务实践核验证明"
      >
        <div class="verify-cert-banner">
          <span class="verify-cert-title truncate" title="深圳大学人工智能学院 · 第二课堂与班务实践核验证明">深圳大学人工智能学院 · 第二课堂与班务实践核验证明</span>
          <span class="verify-cert-code mono-meta">OFFICIAL VERIFICATION</span>
        </div>

        <header class="verify-result-head">
          <div class="verify-seal-wrap">
            <span class="verify-seal-stamp">
              <ShieldCheck :size="15" :stroke-width="2.2" aria-hidden="true" />
              <span>核验通过</span>
            </span>
            <p class="verify-seal-note">
              <CheckCircle2 :size="13" aria-hidden="true" />
              <span>与系统档案核对一致</span>
            </p>
          </div>
          <span class="mono-meta verify-class-tag truncate" :title="verifiedRecord.className">{{ verifiedRecord.className }}</span>
        </header>

        <div class="verify-identity-bar">
          <div class="verify-student-main">
            <div class="verify-student-top">
              <strong class="verify-student-name" :title="verifiedRecord.studentName">{{ verifiedRecord.studentName }}</strong>
              <StatusBadge tone="ink" :label="verifiedRecord.positionName" size="sm" />
            </div>
            <div class="verify-student-meta mono-meta">
              <span>学号 {{ verifiedRecord.studentNo }}</span>
              <span v-if="verifiedRecord.activityPoints !== null">
                · 第二课堂积分 {{ verifiedRecord.activityPoints }} 分
              </span>
            </div>
            <div class="verify-code-row">
              <span class="verify-code-echo mono-meta" :title="verifiedRecord.code">核验编号：{{ verifiedRecord.code }}</span>
              <button
                type="button"
                class="verify-copy-btn mono-meta"
                :class="{ 'is-copied': copiedVerifiedCode }"
                :aria-pressed="copiedVerifiedCode"
                :aria-label="copiedVerifiedCode ? '已复制核验编号' : `复制核验编号 ${verifiedRecord.code}`"
                @click="handleCopyCode"
              >
                <Check v-if="copiedVerifiedCode" :size="11" aria-hidden="true" />
                <Copy v-else :size="11" aria-hidden="true" />
                <span>{{ copiedVerifiedCode ? '已复制' : '复制' }}</span>
              </button>
            </div>
          </div>

          <div class="verify-qr-frame" aria-hidden="true">
            <svg class="verify-qr-svg" width="66" height="66" viewBox="0 0 23 23" shape-rendering="crispEdges">
              <rect width="23" height="23" fill="#FFFFFF" />
              <rect
                v-for="cell in matrixRects"
                :key="cell.k"
                :x="cell.x"
                :y="cell.y"
                width="1"
                height="1"
                fill="#182F53"
              />
              <rect x="10" y="10" width="3" height="3" fill="#7A0C35" />
              <rect x="11" y="11" width="1" height="1" fill="#FFFFFF" />
            </svg>
          </div>
        </div>

        <div class="verify-kpi-grid">
          <div class="verify-kpi-cell">
            <span class="verify-kpi-label">第二课堂出勤</span>
            <strong class="verify-kpi-val mono-meta">{{ verifiedRecord.activityCount }} 场</strong>
          </div>
          <div class="verify-kpi-cell">
            <span class="verify-kpi-label">班费履约状态</span>
            <div class="verify-kpi-badge">
              <StatusBadge :tone="verifiedRecord.feeStatusTone" :label="verifiedRecord.feeStatusLabel" dot size="sm" />
            </div>
          </div>
          <div class="verify-kpi-cell">
            <span class="verify-kpi-label">荣誉评优记录</span>
            <strong class="verify-kpi-val mono-meta">{{ verifiedRecord.honorCount }} 项</strong>
          </div>
        </div>

        <footer class="verify-card-foot mono-meta">
          <span class="verify-foot-time">核对时间：{{ verifiedRecord.verifiedAt }}</span>
          <span>深圳大学人工智能学院 · 第二课堂与班务实践核验证明</span>
        </footer>
      </section>

      <section v-else-if="verifyState === 'invalid'" class="verify-fail-bar" role="alert" aria-live="assertive">
        <div class="verify-fail-body">
          <ShieldAlert :size="17" class="verify-fail-icon" aria-hidden="true" />
          <div class="verify-fail-text">
            <strong class="verify-fail-title">核验未通过</strong>
            <p class="verify-fail-desc">{{ failMessage }}</p>
          </div>
        </div>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm verify-reset-btn" @click="handleClearAndRetry">
          <RotateCcw :size="13" aria-hidden="true" />
          <span>清空重输</span>
        </button>
      </section>

      <div v-else class="verify-guide-box">
        <p class="verify-guide-text">
          每份实践证明右下角均附有防伪核验码。输入后可核对学生姓名、学号、活动出勤、班费与荣誉记录。
        </p>
      </div>
    </div>

    <template #footer>
      <button v-if="verifyState !== 'idle'" type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="handleClearAndRetry">
        <RotateCcw :size="13" aria-hidden="true" />
        <span>重新输入</span>
      </button>
      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="handleCloseModal">关闭</button>
    </template>
  </BaseModal>
</template>

<style scoped>
.verify-stack,
.verify-form,
.verify-seal-wrap,
.verify-student-main,
.verify-kpi-cell,
.verify-fail-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.verify-stack { gap: 16px; }
.verify-form { gap: 8px; }
.verify-input-row { display: flex; align-items: stretch; gap: 8px; }
.verify-code-input { flex: 1 1 auto; min-width: 0; letter-spacing: 0.04em; text-transform: uppercase; }
.verify-submit-btn { flex-shrink: 0; min-width: 108px; }

.verify-result-card {
  border: 1px solid var(--tech-blue);
  border-top: 2px solid var(--accent);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-xs);
  animation: verifyCardReveal 240ms var(--ease-expo) both;
}

.verify-cert-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 16px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  border-bottom: 2px solid var(--brass);
}
.verify-cert-title { min-width: 0; font-size: 11.5px; font-weight: 600; letter-spacing: 0.04em; }
.verify-cert-code { font-size: 10px; letter-spacing: 0.08em; color: var(--brass-bright); white-space: nowrap; flex-shrink: 0; }

@keyframes verifyCardReveal {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}

.verify-result-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  background-color: var(--jade-soft);
  border-bottom: 1px solid var(--jade-border);
}
.verify-seal-wrap { gap: 6px; }

@keyframes sealStampDrop {
  0% { opacity: 0; transform: scale(1.12); }
  100% { opacity: 1; transform: scale(1); }
}

.verify-seal-stamp {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  align-self: flex-start;
  padding: 4px 10px;
  border: 1.5px solid var(--jade);
  background-color: var(--jade);
  color: var(--ink-on-brand);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.06em;
  line-height: 1.2;
  transform-origin: left center;
  animation: sealStampDrop 300ms var(--ease-expo) both;
}
.verify-seal-note { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 500; color: var(--jade); }
.verify-class-tag { flex: 0 1 auto; min-width: 0; max-width: 48%; padding: 2px 8px; border: 1px solid var(--brass-border); background-color: var(--brass-soft); color: var(--brass); font-size: 11px; white-space: nowrap; }

.verify-identity-bar { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 14px 16px; border-bottom: 1px solid var(--border-default); }
.verify-student-main { gap: 5px; flex: 1 1 auto; }
.verify-student-top { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.verify-student-name { min-width: 0; font-family: var(--font-display); font-size: 20px; font-weight: 600; line-height: 1.15; color: var(--ink-primary); overflow-wrap: anywhere; }
.verify-student-meta { font-size: 12px; color: var(--ink-secondary); overflow-wrap: anywhere; }
.verify-code-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.verify-code-echo { min-width: 0; max-width: 100%; word-break: break-all; overflow-wrap: anywhere; font-size: 11.5px; color: var(--tech-blue); background-color: var(--bg-subtle); border: 1px solid var(--tech-blue-border); padding: 3px 8px; }
.verify-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 7px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.verify-copy-btn:hover { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--ink-on-brand); }
.verify-copy-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.verify-copy-btn.is-copied,
.verify-copy-btn.is-copied:hover { background-color: var(--jade-soft); border-color: var(--jade-border); color: var(--jade); }

.verify-qr-frame { flex-shrink: 0; padding: 3px; border: 1px solid var(--tech-blue); background-color: var(--surface-card); line-height: 0; }
.verify-qr-svg { display: block; width: clamp(48px, 8.6vh, 66px); height: auto; aspect-ratio: 1; }

.verify-kpi-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background-color: var(--border-default); border-bottom: 1px solid var(--border-default); }
.verify-kpi-cell { gap: 6px; padding: 12px 14px; background-color: var(--surface-card); }
.verify-kpi-label { font-size: 12px; color: var(--ink-muted); }
.verify-kpi-val { font-size: 16px; font-weight: 700; color: var(--tech-blue); line-height: 1.2; }
.verify-kpi-badge { display: flex; align-items: center; min-height: 22px; }
.verify-card-foot { min-width: 0; overflow-wrap: anywhere; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding: 9px 16px; background-color: var(--bg-subtle); font-size: 12px; color: var(--ink-secondary); }

.verify-fail-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 14px 16px; border: 1px solid var(--accent); border-left: 3px solid var(--accent); background-color: var(--accent-soft); }
.verify-fail-body { display: flex; align-items: flex-start; gap: 10px; min-width: 0; }
.verify-fail-icon { color: var(--accent); flex-shrink: 0; margin-top: 2px; }
.verify-fail-text { gap: 3px; }
.verify-fail-title { font-size: 13.5px; font-weight: 700; color: var(--accent); }
.verify-fail-desc { font-size: 12.5px; line-height: 1.5; color: var(--ink-secondary); overflow-wrap: anywhere; word-break: break-all; }
.verify-reset-btn { flex-shrink: 0; border-color: var(--accent); color: var(--accent); background-color: var(--surface-card); }
.verify-reset-btn:hover:not(:disabled) { background-color: var(--accent); border-color: var(--accent); color: var(--ink-on-brand); }

.verify-guide-box { padding: 12px 14px; border: 1px solid var(--tech-blue-border); border-left: 3px solid var(--brass); background-color: var(--bg-subtle); }
.verify-guide-text { font-size: 12.5px; line-height: 1.6; color: var(--ink-secondary); }

@media (max-height: 800px) {
  .verify-stack { gap: 12px; }
  .verify-result-head { padding: 10px 14px; }
  .verify-identity-bar { padding: 10px 14px; gap: 12px; }
  .verify-kpi-cell { padding: 9px 12px; gap: 4px; }
  .verify-card-foot { padding: 7px 14px; font-size: 11.5px; }
  .verify-guide-text { line-height: 1.5; }
}
@media (max-width: 540px) {
  .verify-class-tag { max-width: 100%; }
  .verify-input-row { flex-direction: column; }
  .verify-kpi-grid { grid-template-columns: minmax(0, 1fr); }
  .verify-fail-bar { flex-direction: column; align-items: flex-start; }
}
@media (prefers-reduced-motion: reduce) {
  .verify-result-card, .verify-seal-stamp { animation: none; }
  .verify-copy-btn { transition: none; }
}

@media print {
  .verify-stack { -webkit-print-color-adjust: exact; print-color-adjust: exact; color: #141C26; }
  .verify-submit-btn, .verify-reset-btn, .verify-copy-btn, .verify-stack:has(.verify-result-card) .verify-form { display: none !important; }
  .verify-result-card { background-color: #FFFFFF; color: #141C26; border: 1px solid #182F53; border-top: 2px solid #7A0C35; box-shadow: none; animation: none; break-inside: avoid; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .verify-cert-banner { background-color: #EFF1F4; color: #182F53; border-bottom: 2px solid #7A0C35; }
  .verify-cert-code { color: #7A0C35; }
  .verify-result-head { background-color: #EDF5F2; border-bottom-color: rgba(31, 106, 88, 0.28); }
  .verify-seal-stamp { background-color: #EDF5F2; color: #1F6A58; border: 1.5px solid #1F6A58; animation: none; }
  .verify-seal-note { color: #1F6A58; }
  .verify-class-tag { background-color: #F8F4EC; border-color: #8A6A2F; color: #8A6A2F; }
  .verify-identity-bar { background-color: #FFFFFF; border-bottom-color: rgba(24, 47, 83, 0.22); }
  .verify-student-name { color: #141C26; }
  .verify-student-meta, .verify-kpi-label { color: #425063; }
  .verify-code-echo { color: #182F53; background-color: #EFF1F4; border-color: #182F53; }
  .verify-qr-frame { border-color: #182F53; background-color: #FFFFFF; }
  .verify-kpi-grid { background-color: rgba(24, 47, 83, 0.22); border-bottom-color: rgba(24, 47, 83, 0.22); }
  .verify-kpi-cell { background-color: #FFFFFF; }
  .verify-kpi-val { color: #182F53; }
  .verify-card-foot { background-color: #EFF1F4; color: #141C26; }
  .verify-fail-bar { background-color: #F6EFF2; border-color: #7A0C35; color: #141C26; }
  .verify-fail-title { color: #7A0C35; }
  .verify-fail-desc, .verify-guide-text { color: #141C26; }
  .verify-guide-box { background-color: #EFF1F4; border-color: rgba(24, 47, 83, 0.24); border-left-color: #8A6A2F; }
}
</style>

<style>
@media print {
  body:has(.ed-modal-overlay .verify-stack) > *:not(.ed-modal-overlay) { display: none !important; }
  .ed-modal-overlay:has(.verify-stack) { position: static !important; inset: auto !important; display: block !important; padding: 0 !important; background: transparent !important; backdrop-filter: none !important; overflow: visible !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-panel { max-width: 100% !important; max-height: none !important; box-shadow: none !important; border: none !important; background-color: #FFFFFF !important; color: #141C26 !important; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-header { background-color: #FFFFFF !important; border-bottom: 2px solid #7A0C35 !important; padding: 0 0 10px !important; margin-bottom: 14px !important; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-title { color: #141C26 !important; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-subtitle { color: #425063 !important; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-body { overflow: visible !important; padding: 0 !important; }
  .ed-modal-overlay:has(.verify-stack) .ed-modal-close,
  .ed-modal-overlay:has(.verify-stack) .ed-modal-footer { display: none !important; }
}
</style>
