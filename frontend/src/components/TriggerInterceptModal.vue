<script setup>
import { computed, nextTick, ref, watch, onMounted, onBeforeUnmount } from 'vue'
import { ShieldAlert, X } from 'lucide-vue-next'
import {
  lastTriggerIntercept,
  clearTriggerIntercept,
} from '../api/client'

const intercept = computed(() => lastTriggerIntercept.value)
const dialogRef = ref(null)
let previouslyFocusedEl = null
let isUnmounted = false

watch(
  intercept,
  async (val) => {
    if (val) {
      previouslyFocusedEl = typeof document !== 'undefined' ? document.activeElement : null
      await nextTick()
      if (isUnmounted || !intercept.value) return
      dialogRef.value?.focus({ preventScroll: true })
    } else if (previouslyFocusedEl && typeof previouslyFocusedEl.focus === 'function') {
      previouslyFocusedEl.focus({ preventScroll: true })
      previouslyFocusedEl = null
    }
  },
)

function cleanBusinessMessage(raw) {
  const s = String(raw || '').trim()
  if (!s) return ''
  return s
    .replace(/\[?\s*SQLSTATE\s*\[?'?45000'?\]?\s*\]?\s*[:：·\-]?\s*/gi, '')
    .replace(/^\(\d{3,5}\s*,\s*['"]?|['"]?\)$/g, '')
    .replace(/\b(?:trg|sp|uk|fk|idx)_[a-z0-9_]+\b\s*[:：·\-]?\s*/gi, '')
    .replace(/[（(]\s*(?:触发器|存储过程|约束|SQLSTATE)[^)）]*[)）]/gi, '')
    .trim()
}

const ruleCategory = computed(() => {
  const item = intercept.value
  if (!item) return ''
  const trg = String(item.triggerName || '').toLowerCase()
  const msg = String(item.message || '')
  const url = String(item.endpoint || '')

  if (trg.includes('uk_cand_voter') || msg.includes('uk_cand_voter') || msg.includes('重复投票')) {
    return 'duplicate_vote'
  }
  if (trg.includes('register_activity') || msg.includes('重复报名')) {
    return 'duplicate_signup'
  }
  if (trg.includes('activity_reg_update') || msg.includes('退报') || (url.includes('/activities') && item.method === 'DELETE')) {
    return 'cancel_signup_locked'
  }
  if (trg.includes('activity_reg') || msg.includes('名额') || msg.includes('报名') || url.includes('/activities')) {
    return 'activity_full'
  }
  if (trg.includes('fund_trans') || msg.includes('流水') || msg.includes('篡改') || msg.includes('历史账目')) {
    return 'ledger_immutable'
  }
  if (trg.includes('expense_claim') || msg.includes('预算') || msg.includes('报销') || url.includes('/claim') || url.includes('/finance')) {
    return 'over_budget'
  }
  if (trg.includes('award_vote') || msg.includes('投票') || msg.includes('选票') || msg.includes('候选人') || url.includes('/vot') || url.includes('/poll')) {
    return msg.includes('资格') || msg.includes('未通过') || msg.includes('状态')
      ? 'candidate_ineligible'
      : 'vote_quota_reached'
  }
  if (trg.includes('settle') || msg.includes('结算') || url.includes('/settle')) {
    return 'settle_not_ready'
  }
  if (trg.includes('fee_payment') || msg.includes('班费缴纳') || msg.includes('重复入账')) {
    return 'duplicate_fee'
  }
  return 'general'
})

const plainSummary = computed(() => {
  switch (ruleCategory.value) {
    case 'duplicate_signup':
      return {
        headline: '您已报名该活动，无需重复提交',
        explanation: '当前活动已有您的有效报名记录，原有报名状态保持不变。',
      }
    case 'cancel_signup_locked':
      return {
        headline: '当前阶段暂不支持取消报名',
        explanation: '该活动报名已截止或已进入签到考勤阶段，为保证出勤统计准确，暂不支持退报。',
      }
    case 'activity_full':
      return {
        headline: '名额已满，未能完成报名',
        explanation: '当前活动报名人数已达上限或已过报名截止时间，请留意班级后续发布的其他活动。',
      }
    case 'ledger_immutable':
      return {
        headline: '历史账目受审计保护不可更改',
        explanation: '为保障班级班费台账清晰可查，历史收支记录归档后不支持直接修改或删除。',
      }
    case 'over_budget':
      return {
        headline: '超出专项预算可用余额',
        explanation: '本次报销金额高于对应专项预算的可用余额，请核对报销金额或先调整专项预算额度后再办理。',
      }
    case 'duplicate_vote':
      return {
        headline: '您已为该同学投过票，请勿重复提交',
        explanation: '每位同学在同一评优项目中对同一候选人仅限投出 1 票。',
      }
    case 'candidate_ineligible':
      return {
        headline: '该候选人暂未满足投票条件',
        explanation: '仅通过参评资格审核的候选人可接收选票，请确认候选人资格状态。',
      }
    case 'vote_quota_reached':
      return {
        headline: '选票已达本轮上限',
        explanation: '您在本轮评优项目中的投票额度已全部使用完毕，无法继续增加选票。',
      }
    case 'settle_not_ready':
      return {
        headline: '当前暂未满足考勤结算条件',
        explanation: '请确认活动签到状态与出勤记录核对无误后，再执行积分结算。',
      }
    case 'duplicate_fee':
      return {
        headline: '该笔班费已登记入账，请勿重复确认',
        explanation: '系统已记录该笔班费的缴清状态，无需重复提交缴费确认。',
      }
    default:
      return {
        headline: '未满足办理条件',
        explanation: '当前操作未满足班级业务规则校验条件，请核对填写信息或事项状态后重试。',
      }
  }
})

const displayReason = computed(() => {
  const cleaned = cleanBusinessMessage(intercept.value?.message)
  return cleaned || plainSummary.value.explanation
})

function handleKeydown(e) {
  if (e.key === 'Escape' && intercept.value) {
    clearTriggerIntercept()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  isUnmounted = true
  window.removeEventListener('keydown', handleKeydown)
  previouslyFocusedEl = null
})
</script>

<template>
  <Teleport to="body">
    <Transition name="intercept-modal">
      <div
        v-if="intercept"
        class="modal-overlay intercept-overlay"
        @click.self="clearTriggerIntercept"
      >
        <div
          :key="intercept.id"
          ref="dialogRef"
          class="modal-box intercept-card"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="intercept-title"
          aria-describedby="intercept-reason-text"
          tabindex="-1"
        >
          <header class="intercept-head">
            <div class="intercept-head-left">
              <div class="intercept-icon" aria-hidden="true">
                <ShieldAlert :size="19" :stroke-width="1.9" aria-hidden="true" />
              </div>
              <div class="intercept-titles">
                <div class="intercept-eyebrow">
                  <span class="intercept-badge-tag">数据库内核规则拦截</span>
                  <span class="intercept-sqlstate-plate">
                    <span class="intercept-sqlstate-key">SQLSTATE</span>
                    <span class="intercept-sqlstate-code tabular-nums">{{ intercept.sqlState || '45000' }}</span>
                  </span>
                  <span v-if="intercept.timestamp" class="intercept-time tabular-nums">
                    {{ intercept.timestamp }}
                  </span>
                </div>
                <h2 id="intercept-title" class="intercept-title">{{ plainSummary.headline }}</h2>
                <div class="intercept-sub">本次操作未生效，原有记录保持不变</div>
              </div>
            </div>

            <button
              type="button"
              class="intercept-close"
              aria-label="关闭操作提示"
              @click="clearTriggerIntercept"
            >
              <X :size="16" :stroke-width="2" aria-hidden="true" />
            </button>
          </header>

          <div class="intercept-body">
            <div class="reason-block">
              <div class="reason-header">
                <span class="reason-label">拦截说明</span>
                <code v-if="intercept.triggerName" class="reason-trigger-chip">{{ intercept.triggerName }}</code>
              </div>
              <p id="intercept-reason-text" class="reason-text">{{ displayReason }}</p>
            </div>

            <p v-if="displayReason !== plainSummary.explanation" class="guard-note">
              {{ plainSummary.explanation }}
            </p>

            <details class="rule-details">
              <summary class="rule-details-summary">查看数据库规则校验明细</summary>
              <div class="rule-details-body">
                <div class="rule-detail-row">
                  <span class="rule-detail-key">校验规则</span>
                  <code class="rule-detail-val">{{ intercept.triggerName || 'BEFORE / AFTER Trigger' }}</code>
                </div>
                <div class="rule-detail-row">
                  <span class="rule-detail-key">返回状态</span>
                  <code class="rule-detail-val rule-detail-state">SQLSTATE {{ intercept.sqlState || '45000' }}</code>
                </div>
                <div v-if="intercept.endpoint" class="rule-detail-row">
                  <span class="rule-detail-key">请求接口</span>
                  <code class="rule-detail-val">{{ intercept.method }} {{ intercept.endpoint }}</code>
                </div>
                <div v-if="intercept.message" class="rule-detail-row is-full">
                  <span class="rule-detail-key">原始校验信息</span>
                  <code class="rule-detail-val">{{ intercept.message }}</code>
                </div>
              </div>
            </details>
          </div>

          <footer class="intercept-foot">
            <span class="intercept-foot-stamp">
              <span class="intercept-foot-dot" aria-hidden="true"></span>
              <span>事务已安全回滚</span>
            </span>
            <button type="button" class="intercept-confirm-btn" @click="clearTriggerIntercept">
              我知道了
            </button>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.intercept-overlay {
  z-index: 1500;
  padding: 24px 16px;
  background-color: var(--backdrop-scrim);
  backdrop-filter: blur(6px);
  overscroll-behavior: contain;
  overflow-y: auto;
}

.intercept-card {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  max-width: 548px;
  max-height: calc(100vh - 48px);
  padding-top: 2px;
  overflow: hidden;
  border-radius: var(--radius-none);
  background-color: var(--surface-elevated);
  border: 1px solid var(--border-default);
  border-top: 0;
  box-shadow:
    inset 0 3px 0 rgba(255, 255, 255, 0.85),
    0 22px 48px -12px rgba(18, 33, 56, 0.22),
    0 6px 16px -4px rgba(18, 33, 56, 0.09);
  overscroll-behavior: contain;
}

.intercept-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent) 58%, var(--brass) 84%, var(--brass-bright) 100%);
  pointer-events: none;
  z-index: 2;
}

.intercept-card:focus {
  outline: none;
}

.intercept-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.intercept-head {
  padding: 18px 24px 16px;
  background: linear-gradient(180deg, #F5F7FA 0%, var(--bg-subtle) 100%);
  border-bottom: 1px solid var(--border-default);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    inset 0 -1px 0 rgba(20, 28, 38, 0.03);
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-shrink: 0;
  min-width: 0;
}

.intercept-head-left {
  display: flex;
  align-items: flex-start;
  gap: 13px;
  min-width: 0;
  flex: 1 1 0%;
}

.intercept-icon {
  width: 38px;
  height: 38px;
  border-radius: var(--radius-none);
  background: linear-gradient(180deg, #FCF8FA 0%, var(--accent-soft) 100%);
  border: 1px solid var(--border-brand-wine);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), var(--shadow-xs);
  color: var(--accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.intercept-titles {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  flex: 1 1 0%;
}

.intercept-eyebrow {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px 8px;
  min-width: 0;
}

.intercept-badge-tag {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--accent-ink);
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.intercept-sqlstate-plate {
  display: inline-flex;
  align-items: stretch;
  border: 1px solid var(--border-brand-navy);
  border-radius: var(--radius-none);
  background-color: var(--surface-card);
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1;
  letter-spacing: 0.04em;
  overflow: hidden;
  flex-shrink: 0;
}

.intercept-sqlstate-key {
  padding: 3px 6px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  font-weight: 600;
}

.intercept-sqlstate-code {
  padding: 3px 7px;
  background-color: var(--accent-soft);
  color: var(--accent-ink);
  font-weight: 700;
}

.intercept-time {
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
}

.intercept-title {
  margin: 0;
  min-width: 0;
  font-family: var(--font-display);
  font-size: 17.5px;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink-primary);
  line-height: 1.32;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.intercept-sub {
  min-width: 0;
  font-size: 12.5px;
  color: var(--ink-secondary);
  line-height: 1.45;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.intercept-close {
  width: 30px;
  height: 30px;
  border-radius: var(--radius-none);
  border: 1px solid var(--border-default);
  background-color: rgba(255, 255, 255, 0.68);
  color: var(--ink-secondary);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), var(--shadow-xs);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 120ms cubic-bezier(0.22, 1, 0.36, 1);
}

.intercept-close :deep(svg) {
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1);
}

.intercept-close:hover {
  background-color: #FFFFFF;
  border-color: var(--border-brand-wine);
  color: var(--accent);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 1), var(--shadow-sm);
}

.intercept-close:hover :deep(svg) {
  transform: rotate(90deg);
}

.intercept-close:active {
  transform: translateY(1px);
}

.intercept-close:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.intercept-body {
  padding: 20px 24px 22px;
  background-color: var(--surface-elevated);
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  scroll-behavior: smooth;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
}

.reason-block {
  min-width: 0;
  padding: 14px 16px 15px;
  border-radius: var(--radius-none);
  background: linear-gradient(180deg, #FBF6F8 0%, var(--accent-soft) 100%);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
}

.reason-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}

.reason-label {
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--accent-ink);
}

.reason-trigger-chip {
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.3;
  color: var(--tech-blue);
  background-color: rgba(255, 255, 255, 0.78);
  border: 1px solid var(--tech-blue-border);
  padding: 2px 7px;
  max-width: 100%;
  word-break: break-all;
}

.reason-text {
  margin: 0;
  min-width: 0;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.56;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.guard-note {
  margin: 0;
  min-width: 0;
  padding: 10px 14px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  font-size: 13px;
  color: var(--ink-secondary);
  line-height: 1.6;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.rule-details {
  min-width: 0;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-none);
  background-color: var(--bg-canvas);
}

.rule-details-summary {
  padding: 10px 14px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  cursor: pointer;
  user-select: none;
  transition:
    color 160ms cubic-bezier(0.22, 1, 0.36, 1),
    background-color 160ms cubic-bezier(0.22, 1, 0.36, 1);
}

.rule-details-summary:hover {
  color: var(--tech-blue);
  background-color: var(--surface-hover);
}

.rule-details[open] .rule-details-summary {
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  color: var(--tech-blue);
}

.rule-details-body {
  min-width: 0;
  padding: 4px 14px;
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
}

.rule-detail-row {
  min-width: 0;
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 12px;
  line-height: 1.48;
}

.rule-detail-row:last-child {
  border-bottom: 0;
}

.rule-detail-row.is-full {
  flex-direction: column;
  gap: 4px;
}

.rule-detail-key {
  color: var(--ink-muted);
  min-width: 70px;
  font-weight: 600;
  flex-shrink: 0;
}

.rule-detail-val {
  min-width: 0;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  color: var(--ink-primary);
  word-break: break-all;
  overflow-wrap: anywhere;
}

.rule-detail-state {
  color: var(--accent-ink);
  font-weight: 700;
}

.intercept-foot {
  padding: 13px 24px;
  border-top: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  flex-shrink: 0;
  min-width: 0;
}

.intercept-foot-stamp {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.intercept-foot-dot {
  width: 6px;
  height: 6px;
  background-color: var(--jade);
  flex-shrink: 0;
}

.intercept-confirm-btn {
  height: 36px;
  padding: 0 22px;
  border-radius: var(--radius-none);
  border: 1px solid var(--tech-blue-hover);
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-dark), var(--shadow-xs);
  font-size: 13.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    background-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    border-color 180ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 140ms cubic-bezier(0.22, 1, 0.36, 1);
}

.intercept-confirm-btn:hover {
  background-color: var(--tech-blue-hover);
  border-color: var(--tech-blue-hover);
  box-shadow: var(--shadow-inset-dark), var(--shadow-sm);
  transform: translateY(-1px);
}

.intercept-confirm-btn:active {
  transform: translateY(0);
}

.intercept-confirm-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.intercept-modal-enter-active {
  transition: opacity 240ms cubic-bezier(0.22, 1, 0.36, 1);
}

.intercept-modal-leave-active {
  transition: opacity 160ms var(--ease-in-fast);
}

.intercept-modal-enter-active .intercept-card {
  will-change: opacity, transform;
  transition:
    opacity 220ms cubic-bezier(0.22, 1, 0.36, 1),
    transform 260ms cubic-bezier(0.22, 1, 0.36, 1);
}

.intercept-modal-leave-active .intercept-card {
  will-change: opacity, transform;
  transition:
    opacity 160ms var(--ease-in-fast),
    transform 160ms var(--ease-in-fast);
}

.intercept-modal-enter-from,
.intercept-modal-leave-to {
  opacity: 0;
}

.intercept-modal-enter-from .intercept-card {
  opacity: 0;
  transform: translate3d(0, 14px, 0) scale(0.98);
}

.intercept-modal-leave-to .intercept-card {
  opacity: 0;
  transform: translate3d(0, 8px, 0) scale(0.988);
}

@media (max-height: 800px) {
  .intercept-head {
    padding: 14px 22px 13px;
  }

  .intercept-body {
    padding: 16px 22px 18px;
  }

  .intercept-foot {
    padding: 11px 22px;
  }
}

@media (max-width: 540px) {
  .intercept-overlay {
    padding: 12px;
  }

  .intercept-head,
  .intercept-body {
    padding: 16px;
  }

  .intercept-foot {
    padding: 12px 16px;
  }

  .intercept-confirm-btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .intercept-body {
    scroll-behavior: auto;
  }

  .intercept-modal-enter-active,
  .intercept-modal-leave-active,
  .intercept-modal-enter-active .intercept-card,
  .intercept-modal-leave-active .intercept-card,
  .intercept-close,
  .intercept-close :deep(svg),
  .rule-details-summary,
  .intercept-confirm-btn {
    transition-duration: 0.01ms !important;
  }

  .intercept-modal-enter-from .intercept-card,
  .intercept-modal-leave-to .intercept-card,
  .intercept-close:hover :deep(svg),
  .intercept-close:active,
  .intercept-confirm-btn:hover,
  .intercept-confirm-btn:active {
    transform: none;
  }
}
</style>
