<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import {
  Check,
  X,
  ShieldCheck,
  Copy,
  KeyRound,
  AlertTriangle,
  CheckCircle2,
  Search,
} from 'lucide-vue-next'
import { api } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { formatDateTime, extractErrorMessage } from '../../utils/format'

const props = defineProps({
  isTeacher: { type: Boolean, default: false },
  pollId: { type: [Number, String], default: null },
  verifyOpen: { type: Boolean, default: false },
  receipt: { type: Object, default: null },
})

const emit = defineEmits(['update:verifyOpen', 'dismiss-receipt'])

const verifyCode = ref('')
const verifyLoading = ref(false)
const verifyResult = ref(null)
const { copiedKey: copiedReceiptCode, copy: copyReceipt, reset: resetCopiedReceipt } = useCopyFeedback({
  duration: 2200,
  successToast: {
    type: 'success',
    title: '凭证码已复制',
    message: '可随时用于核验选票是否安全计入',
  },
  errorToast: {
    type: 'warning',
    title: '未能自动复制',
    message: '请手动选中凭证码进行复制',
  },
})

let verifySeq = 0
let isUnmounted = false

watch(
  () => props.pollId,
  () => {
    verifySeq += 1
    verifyLoading.value = false
    verifyResult.value = null
  },
)

watch(
  () => props.verifyOpen,
  (open) => {
    if (!open) verifyResult.value = null
  },
)

watch(
  () => props.isTeacher,
  (teacher) => {
    if (teacher) {
      verifySeq += 1
      verifyLoading.value = false
      verifyResult.value = null
      resetCopiedReceipt()
    }
  },
)

onBeforeUnmount(() => {
  isUnmounted = true
  verifySeq += 1
})

function copyReceiptCode(code) {
  const text = String(code || '').trim()
  if (!text) return
  return copyReceipt(text, { key: text })
}

async function handleVerifyReceipt(overrideCode) {
  if (props.isTeacher || !props.pollId) return
  const codeToCheck = String(typeof overrideCode === 'string' ? overrideCode : verifyCode.value).trim()
  if (!codeToCheck) {
    verifyResult.value = {
      valid: false,
      code: '',
      message: '请先输入匿名投票凭证码再进行核验',
      votedAt: null,
    }
    return
  }
  const seq = ++verifySeq
  verifyCode.value = codeToCheck
  verifyLoading.value = true
  verifyResult.value = null

  try {
    const res = await api.get(`/governance/polls/${props.pollId}/verify-receipt`, {
      code: codeToCheck,
    })
    if (isUnmounted || seq !== verifySeq) return
    const isValid = Boolean(
      res?.verified === true ||
        res?.valid === true ||
        res?.found === true ||
        res?.exists === true ||
        res?.is_valid === true ||
        (res?.status && String(res.status).toUpperCase() === 'VERIFIED'),
    )
    verifyResult.value = {
      valid: isValid,
      code: String(res?.vote_receipt_code || res?.receipt_code || res?.code || codeToCheck),
      votedAt: res?.voted_at || res?.recorded_at || res?.created_at || null,
      message:
        res?.message ||
        (isValid
          ? '系统已计入总票数，不会公开您投给了谁'
          : '未在本轮评优中找到该凭证记录，请检查凭证码或切换对应评优场次'),
    }
  } catch (err) {
    if (isUnmounted || seq !== verifySeq) return
    if (err?.status === 404) {
      verifyResult.value = {
        valid: false,
        code: codeToCheck,
        votedAt: null,
        message: '未在本轮评优中找到该凭证记录，请检查凭证码是否完整或核对评优场次',
      }
    } else {
      const msg = extractErrorMessage(err, '凭证核验服务暂不可用，请稍后重试')
      verifyResult.value = {
        valid: false,
        code: codeToCheck,
        votedAt: null,
        message: msg || '凭证核验未能完成，请稍后重试',
      }
    }
  } finally {
    if (!isUnmounted && seq === verifySeq) {
      verifyLoading.value = false
    }
  }
}

function quickVerifyReceipt(code) {
  if (props.isTeacher) return
  emit('update:verifyOpen', true)
  verifyCode.value = code
  handleVerifyReceipt(code)
}
</script>

<template>
  <Transition name="panel-slide">
    <section
      v-if="!isTeacher && verifyOpen"
      id="receipt-verify-panel"
      class="verify-strip"
      aria-label="查验我的选票凭证"
    >
      <div class="verify-strip-head">
        <div class="verify-strip-title">
          <KeyRound :size="15" class="text-accent" aria-hidden="true" />
          <strong>查验我的选票</strong>
          <span class="verify-strip-hint">输入匿名投票凭证码，核实选票是否已安全计入本轮总票数</span>
        </div>
        <button
          type="button"
          class="strip-close-btn"
          aria-label="收起查验面板"
          @click="emit('update:verifyOpen', false)"
        >
          <X :size="14" aria-hidden="true" />
        </button>
      </div>

      <form class="verify-form" @submit.prevent="handleVerifyReceipt()">
        <label for="receipt-verify-input" class="sr-only">匿名投票凭证码</label>
        <input
          id="receipt-verify-input"
          v-model="verifyCode"
          name="receipt_code"
          type="text"
          autocomplete="off"
          class="ed-input verify-input mono-meta"
          placeholder="粘贴您的匿名投票凭证码…"
        />
        <button
          type="submit"
          class="ed-btn ed-btn--ink ed-btn--sm verify-submit-btn"
          :disabled="verifyLoading || !verifyCode.trim()"
        >
          <Search :size="13" aria-hidden="true" />
          <span>{{ verifyLoading ? '核验中…' : '立即核验' }}</span>
        </button>
      </form>

      <div
        v-if="verifyResult"
        class="verify-result"
        :class="verifyResult.valid ? 'is-valid' : 'is-invalid'"
        role="status"
      >
        <CheckCircle2 v-if="verifyResult.valid" :size="16" class="verify-result-icon" aria-hidden="true" />
        <AlertTriangle v-else :size="16" class="verify-result-icon" aria-hidden="true" />
        <div class="verify-result-body">
          <div class="verify-result-title">
            <strong>{{ verifyResult.valid ? '核验通过 · 选票已安全计入' : '未查到该选票凭证' }}</strong>
            <code v-if="verifyResult.code" class="verify-result-code mono-meta" :title="verifyResult.code">{{ verifyResult.code }}</code>
            <span v-if="verifyResult.valid && verifyResult.votedAt" class="mono-meta verify-result-time">
              计票时间 {{ formatDateTime(verifyResult.votedAt) }}
            </span>
          </div>
          <p class="verify-result-msg">{{ verifyResult.message }}</p>
        </div>
      </div>
    </section>
  </Transition>

  <Transition name="panel-slide">
    <section
      v-if="!isTeacher && receipt"
      class="receipt-card"
      aria-label="匿名投票凭证"
      role="status"
    >
      <div class="receipt-head">
        <div class="receipt-title-group">
          <ShieldCheck :size="15" class="receipt-icon" aria-hidden="true" />
          <h3 class="receipt-title">匿名投票凭证</h3>
          <span class="receipt-stamp">已安全计入</span>
        </div>
        <div class="receipt-meta-right">
          <span class="mono-meta receipt-time">{{ formatDateTime(receipt.votedAt) }}</span>
          <button
            type="button"
            class="receipt-close-btn"
            aria-label="关闭凭证提示"
            @click="emit('dismiss-receipt')"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div class="receipt-main">
        <div class="receipt-code-col">
          <div class="receipt-code-box">
            <span class="receipt-code-label mono-meta">凭证码</span>
            <code class="receipt-code-val mono-meta" :title="receipt.code">{{ receipt.code }}</code>
          </div>
          <p class="receipt-note">系统已计入总票数，不会公开您投给了谁</p>
        </div>

        <div class="receipt-actions">
          <button
            type="button"
            class="receipt-btn receipt-btn--primary"
            @click="copyReceiptCode(receipt.code)"
          >
            <Check v-if="copiedReceiptCode === receipt.code" :size="13" aria-hidden="true" />
            <Copy v-else :size="13" aria-hidden="true" />
            <span>{{ copiedReceiptCode === receipt.code ? '已复制' : '一键复制' }}</span>
          </button>
          <button
            v-if="receipt.verifiable"
            type="button"
            class="receipt-btn receipt-btn--ghost"
            @click="quickVerifyReceipt(receipt.code)"
          >
            <KeyRound :size="13" aria-hidden="true" />
            <span>立即查验</span>
          </button>
        </div>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.verify-strip {
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  padding: 16px 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  max-width: 100%;
}

.verify-strip-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-width: 0; }
.verify-strip-title { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; font-size: 13.5px; color: var(--ink-primary); min-width: 0; }
.verify-strip-hint { font-size: 12.5px; color: var(--ink-muted); }
.verify-form { display: flex; align-items: stretch; gap: 10px; flex-wrap: wrap; min-width: 0; }

.verify-input {
  flex: 1 1 260px;
  min-width: 0;
  height: 36px;
  padding: 0 12px;
  border-color: var(--border-strong);
  background-color: var(--bg-canvas);
  font-size: 13px;
  letter-spacing: 0.04em;
}
.verify-input:focus {
  background-color: var(--surface-elevated);
  border-color: var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--focus-ring-navy);
}
.verify-submit-btn { min-height: 36px; padding: 0 16px; white-space: nowrap; flex-shrink: 0; }

.verify-result {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid transparent;
  border-top-width: 2px;
  min-width: 0;
}
.verify-result.is-valid { background-color: var(--jade-soft); border-color: var(--jade-border); border-top-color: var(--jade); color: var(--ink-primary); }
.verify-result.is-valid .verify-result-icon { color: var(--jade); flex-shrink: 0; margin-top: 2px; }
.verify-result.is-invalid { background-color: var(--accent-soft); border-color: var(--accent-border); border-top-color: var(--accent); color: var(--ink-primary); }
.verify-result.is-invalid .verify-result-icon { color: var(--accent); flex-shrink: 0; margin-top: 2px; }
.verify-result-body { display: flex; flex-direction: column; gap: 3px; min-width: 0; max-width: 100%; }
.verify-result-title { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; font-size: 13px; min-width: 0; }
.verify-result-code {
  padding: 1px 6px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-primary);
  max-width: 100%;
  min-width: 0;
  word-break: break-all;
  overflow-wrap: anywhere;
}
.verify-result-time { font-size: 12px; color: var(--ink-secondary); white-space: nowrap; }
.verify-result-msg { font-size: 12.5px; color: var(--ink-secondary); line-height: 1.5; word-break: break-all; overflow-wrap: anywhere; }

.receipt-card {
  background-color: var(--tech-blue);
  color: var(--stage-ink);
  border: 1px solid var(--border-strong);
  border-top: 2px solid var(--jade);
  padding: 18px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}

.receipt-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding-bottom: 10px; border-bottom: 1px solid var(--stage-hairline); min-width: 0; }
.receipt-title-group { display: inline-flex; align-items: center; gap: 8px; min-width: 0; }
.receipt-icon { color: var(--brass-bright); flex-shrink: 0; }
.receipt-title { margin: 0; font-size: 14px; font-weight: 700; line-height: 1.35; color: var(--stage-ink); white-space: nowrap; flex-shrink: 0; }
.receipt-stamp { padding: 1px 7px; background-color: var(--jade); border: 1px solid rgba(207, 175, 112, 0.4); color: var(--stage-ink); font-size: 11.5px; font-weight: 600; white-space: nowrap; flex-shrink: 0; }
.receipt-meta-right { display: inline-flex; align-items: center; gap: 12px; flex-shrink: 0; }
.receipt-time { font-size: 12px; color: var(--stage-muted); white-space: nowrap; }

.receipt-close-btn,
.strip-close-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid transparent;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}
.receipt-close-btn:active,
.strip-close-btn:active { transform: scale(0.95); }
.receipt-close-btn { color: var(--stage-muted); }
.receipt-close-btn:hover { color: var(--stage-ink); border-color: var(--stage-hairline); background-color: var(--stage-dark-2); }
.strip-close-btn { color: var(--ink-muted); }
.strip-close-btn:hover { color: var(--ink-primary); border-color: var(--border-default); background-color: var(--surface-hover); }

.receipt-main { display: flex; align-items: center; justify-content: space-between; gap: 18px; flex-wrap: wrap; min-width: 0; }
.receipt-code-col { flex: 1 1 240px; display: flex; flex-direction: column; gap: 8px; min-width: 0; max-width: 100%; }
.receipt-code-box { display: inline-flex; align-items: center; gap: 12px; padding: 8px 14px; background-color: var(--stage-dark); border: 1px solid rgba(196, 210, 230, 0.22); min-width: 0; max-width: 100%; }
.receipt-code-label { font-size: 12px; color: var(--stage-muted); white-space: nowrap; flex-shrink: 0; }
.receipt-code-val { font-size: 14px; font-weight: 700; letter-spacing: 0.08em; color: var(--stage-ink); user-select: all; min-width: 0; word-break: break-all; overflow-wrap: anywhere; }
.receipt-note { font-size: 12.5px; color: var(--stage-muted); }
.receipt-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; flex-shrink: 0; }

.receipt-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border: 1px solid transparent;
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}
.receipt-btn:active { transform: translateY(1px) scale(0.985); }
.receipt-btn--primary { background-color: var(--surface-card); border-color: var(--surface-card); color: var(--stage-dark); }
.receipt-btn--primary:hover { background-color: var(--jade); border-color: var(--jade); color: var(--ink-on-brand); }
.receipt-btn--ghost { background-color: transparent; border-color: rgba(255, 255, 255, 0.28); color: var(--stage-ink); }
.receipt-btn--ghost:hover { border-color: var(--brass-bright); color: var(--brass-bright); }

.panel-slide-enter-active,
.panel-slide-leave-active { transition: opacity 220ms var(--ease-editorial), transform 220ms var(--ease-editorial); }
.panel-slide-enter-from,
.panel-slide-leave-to { opacity: 0; transform: translateY(-8px); }

@media (prefers-reduced-motion: reduce) {
  .receipt-btn, .receipt-close-btn, .strip-close-btn, .panel-slide-enter-active, .panel-slide-leave-active { transition: none; }
  .receipt-btn:active, .receipt-close-btn:active, .strip-close-btn:active { transform: none; }
}
@media (max-width: 768px) {
  .receipt-card, .verify-strip { padding: 16px 18px; }
}
</style>
