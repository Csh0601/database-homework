<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ShieldCheck, CheckCircle2, AlertTriangle, RefreshCw, Copy, Check } from 'lucide-vue-next'
import BaseModal from '../ui/BaseModal.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import { copyToClipboard, formatMoney, formatDateTime } from '../../utils/format'

const DEFAULT_LOG_PREVIEW = 20

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  checkedAt: { type: String, default: '' },
  chainData: { type: Object, default: null },
  ledgerSummary: {
    type: Object,
    default: () => ({
      currentBalance: 0,
      totalIncome: 0,
      totalExpense: 0,
      openingAmount: 0,
      feeIncome: 0,
      isBalanced: true,
    }),
  },
})

const emit = defineEmits(['update:modelValue', 'reverify'])

const copiedHash = ref(false)
const showAllRecords = ref(false)
let copyTimer = null

watch(
  () => props.modelValue,
  (open) => {
    if (open) showAllRecords.value = false
  },
)

onBeforeUnmount(() => {
  if (copyTimer) clearTimeout(copyTimer)
})

const modalVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const AUDIT_TARGET_LABEL = {
  fund_budget: '专项预算',
  expense_claim: '报销单据',
  fund_transaction: '班费流水',
  fee_payment: '同学缴费记录',
  fee_collection_batch: '收缴批次',
  class_fund_account: '班费专户',
  leave_request: '请假申请',
  award_candidate: '评优候选人',
}

const AUDIT_OP_LABEL = {
  INSERT: '新增',
  UPDATE: '变更',
  DELETE: '删除',
}

function formatAuditActor(raw) {
  const s = String(raw || '').trim()
  if (!s) return '系统自动记录'
  if (s.includes('trg_after_expense_claim_approve')) return '报销核销自动入账'
  if (s.includes('sp_confirm_fee_payment')) return '班费缴费自动入账'
  if (/^(触发器|存储过程)[·:]/.test(s)) return '系统自动核验入账'
  return s
}

function formatAuditAmountHint(entry) {
  const row = entry?.new_row_json && typeof entry.new_row_json === 'object' ? entry.new_row_json : null
  if (!row) return ''
  const amt = row.claim_amount ?? row.planned_amount ?? row.paid_amount ?? row.amount ?? row.current_balance
  const num = Number(amt)
  return amt !== undefined && amt !== null && Number.isFinite(num) ? formatMoney(num) : ''
}

const auditVerifySummary = computed(() => {
  const sum = props.ledgerSummary || {}
  const totalIncome = Number(sum.totalIncome ?? 0)
  const openingAmount = Number(sum.openingAmount ?? 0)
  const feeIncome = Number(sum.feeIncome ?? 0)
  const totalExpense = Number(sum.totalExpense ?? 0)
  const currentBalance = Number(sum.currentBalance ?? 0)
  const otherIncome = Math.max(0, Number((totalIncome - openingAmount - feeIncome).toFixed(2)))
  const computedBalance = Number((totalIncome - totalExpense).toFixed(2))
  const diff = Number((currentBalance - computedBalance).toFixed(2))

  const chain = props.chainData || {}
  const entries = Array.isArray(chain.entries)
    ? chain.entries
    : Array.isArray(chain.logs)
      ? chain.logs
      : []
  const tableExists = chain.table_exists !== false
  const totalLogs = Number(chain.total_entries ?? chain.total_logs ?? entries.length ?? 0)
  const brokenIds = Array.isArray(chain.broken_audit_ids)
    ? chain.broken_audit_ids
    : chain.broken_at_log_id != null
      ? [chain.broken_at_log_id]
      : []
  const chainValid =
    chain.is_chain_intact !== undefined
      ? Boolean(chain.is_chain_intact)
      : chain.chain_valid !== undefined
        ? Boolean(chain.chain_valid)
        : brokenIds.length === 0
  const verifiedCount =
    chain.verified_count != null
      ? Number(chain.verified_count)
      : entries.length > 0
        ? entries.filter((e) => e.is_valid !== false).length
        : chainValid
          ? totalLogs
          : Math.max(0, totalLogs - brokenIds.length)
  const latestHash = String(chain.latest_hash || entries[entries.length - 1]?.entry_hash || '').trim()
  const shortLatestHash = latestHash
    ? latestHash.length > 24
      ? `${latestHash.slice(0, 12)}…${latestHash.slice(-8)}`
      : latestHash
    : '暂无摘要指纹'

  const allRecords = entries
    .slice()
    .reverse()
    .map((entry, idx) => {
      const tbl = String(entry?.table_name || '').toLowerCase()
      const op = String(entry?.operation_type || '').toUpperCase()
      const pk = entry?.record_pk != null && entry.record_pk !== '' ? `#${entry.record_pk}` : ''
      const auditNo = entry?.audit_id != null ? `流水 #${entry.audit_id}` : ''
      const hashStr = String(entry?.entry_hash || '').trim()
      const baseTitle = `${AUDIT_TARGET_LABEL[tbl] || '业务记录'}${pk ? ` ${pk}` : ''} · ${AUDIT_OP_LABEL[op] || '更新'}`
      return {
        key: entry?.audit_id ?? `${tbl}_${idx}`,
        auditNo,
        title: baseTitle,
        actor: formatAuditActor(entry?.actor_desc),
        amountHint: formatAuditAmountHint(entry),
        timeText: entry?.created_at ? formatDateTime(entry.created_at) : '—',
        isValid: entry?.is_valid !== false,
        shortHash: hashStr ? `${hashStr.slice(0, 8)}…${hashStr.slice(-6)}` : '—',
        fullHash: hashStr,
      }
    })

  let displayedRecords = allRecords
  if (!showAllRecords.value && allRecords.length > DEFAULT_LOG_PREVIEW) {
    const headSlice = allRecords.slice(0, DEFAULT_LOG_PREVIEW)
    const brokenExtra = allRecords
      .slice(DEFAULT_LOG_PREVIEW)
      .filter((item) => !item.isValid)
      .slice(0, 10)
    displayedRecords = brokenExtra.length > 0 ? [...brokenExtra, ...headSlice] : headSlice
  }

  return {
    openingAmount,
    feeIncome,
    otherIncome,
    totalIncome,
    totalExpense,
    currentBalance,
    computedBalance,
    diff,
    isBalanced: Boolean(sum.isBalanced),
    tableExists,
    totalLogs,
    verifiedCount,
    chainValid,
    brokenCount: brokenIds.length,
    latestHash,
    shortLatestHash,
    allRecords,
    displayedRecords,
    hasMoreRecords: allRecords.length > DEFAULT_LOG_PREVIEW,
  }
})

async function handleCopyLatestHash() {
  const hash = auditVerifySummary.value.latestHash
  if (!hash) return
  const ok = await copyToClipboard(hash)
  if (!ok) return
  copiedHash.value = true
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => {
    copiedHash.value = false
  }, 1800)
}
</script>

<template>
  <BaseModal
    v-model="modalVisible"
    title="账实与流水核验"
    subtitle="同步核对专户收支账面平衡与防篡改变更记录"
    max-width="640px"
  >
    <div v-if="loading" class="audit-loading-box" role="status" aria-live="polite">
      <div class="audit-loading-bar" />
      <p class="audit-loading-text">正在核对专户收支账目与防篡改流水记录…</p>
    </div>

    <div v-else class="audit-modal-stack">
      <section class="audit-card" aria-label="收支账实恒等校验">
        <div class="audit-card-head">
          <div class="audit-card-title-group">
            <CheckCircle2 v-if="auditVerifySummary.isBalanced" :size="18" class="text-jade" aria-hidden="true" />
            <AlertTriangle v-else :size="18" class="text-accent" aria-hidden="true" />
            <h3 class="audit-card-title">专户收支账实核验</h3>
          </div>
          <StatusBadge
            :tone="auditVerifySummary.isBalanced ? 'jade' : 'accent'"
            size="sm"
            dot
            :label="auditVerifySummary.isBalanced ? '收支恒等校验通过' : '存在待核对差额'"
          />
        </div>

        <div class="audit-balance-hero">
          <span class="audit-balance-label">当前账面结余</span>
          <strong class="audit-balance-val tabular-nums">{{ formatMoney(auditVerifySummary.currentBalance) }}</strong>
        </div>

        <div class="audit-equation-grid">
          <div class="audit-eq-item">
            <span class="audit-eq-k">期初结转</span>
            <span class="audit-eq-v tabular-nums">{{ formatMoney(auditVerifySummary.openingAmount) }}</span>
          </div>
          <div class="audit-eq-item">
            <span class="audit-eq-k">累计收缴</span>
            <span class="audit-eq-v tabular-nums text-jade">+{{ formatMoney(auditVerifySummary.feeIncome) }}</span>
          </div>
          <div v-if="auditVerifySummary.otherIncome > 0" class="audit-eq-item">
            <span class="audit-eq-k">其他入账</span>
            <span class="audit-eq-v tabular-nums text-jade">+{{ formatMoney(auditVerifySummary.otherIncome) }}</span>
          </div>
          <div class="audit-eq-item">
            <span class="audit-eq-k">累计支出</span>
            <span class="audit-eq-v tabular-nums text-accent">−{{ formatMoney(auditVerifySummary.totalExpense) }}</span>
          </div>
          <div class="audit-eq-item is-result">
            <span class="audit-eq-k">核对结余</span>
            <span class="audit-eq-v tabular-nums">{{ formatMoney(auditVerifySummary.computedBalance) }}</span>
          </div>
        </div>
        <p class="audit-equation-note">
          核对公式：期初 + 累计收缴{{ auditVerifySummary.otherIncome > 0 ? ' + 其他入账' : '' }} − 累计支出 = 当前结余
          <template v-if="!auditVerifySummary.isBalanced">（当前差额 {{ formatMoney(auditVerifySummary.diff) }}）</template>
        </p>
      </section>

      <section class="audit-card" aria-label="底层流水链条核验">
        <div class="audit-card-head">
          <div class="audit-card-title-group">
            <ShieldCheck :size="18" class="text-tech" aria-hidden="true" />
            <h3 class="audit-card-title">防篡改流水链条校验</h3>
          </div>
          <StatusBadge
            v-if="!error"
            :tone="auditVerifySummary.chainValid ? 'jade' : 'accent'"
            size="sm"
            dot
            :label="
              !auditVerifySummary.tableExists || auditVerifySummary.totalLogs === 0
                ? '暂未产生变更记录'
                : auditVerifySummary.chainValid
                  ? '链条完整 · 未发现篡改'
                  : `发现 ${auditVerifySummary.brokenCount} 条异常`
            "
          />
          <StatusBadge v-else tone="brass" size="sm" label="未能完成校验" />
        </div>

        <div v-if="error" class="audit-error-box">{{ error }}</div>

        <template v-else>
          <div class="form-grid-2">
            <div class="audit-meta-cell">
              <span class="audit-meta-label">已校验流水条数</span>
              <strong class="audit-meta-val tabular-nums">
                {{ auditVerifySummary.verifiedCount }} / {{ auditVerifySummary.totalLogs }} 条
              </strong>
            </div>
            <div class="audit-meta-cell">
              <div class="audit-hash-head">
                <span class="audit-meta-label">最新摘要指纹</span>
                <button
                  v-if="auditVerifySummary.latestHash"
                  type="button"
                  class="hash-copy-btn"
                  @click="handleCopyLatestHash"
                >
                  <Check v-if="copiedHash" :size="12" aria-hidden="true" />
                  <Copy v-else :size="12" aria-hidden="true" />
                  <span>{{ copiedHash ? '已复制' : '复制' }}</span>
                </button>
              </div>
              <code
                class="audit-hash-pill truncate"
                :title="auditVerifySummary.latestHash ? `最新摘要指纹：${auditVerifySummary.latestHash}` : '暂无摘要指纹'"
              >
                {{ auditVerifySummary.shortLatestHash }}
              </code>
            </div>
          </div>

          <div class="audit-logs-block">
            <div class="audit-logs-head">
              <span class="audit-logs-title">
                {{
                  auditVerifySummary.hasMoreRecords && !showAllRecords
                    ? `最近 ${auditVerifySummary.displayedRecords.length} 条关键变更记录（共 ${auditVerifySummary.totalLogs} 条）`
                    : `关键变更记录明细（共 ${auditVerifySummary.displayedRecords.length} 条）`
                }}
              </span>
              <div class="audit-logs-tools">
                <span v-if="checkedAt" class="audit-checked-time mono-meta tabular-nums">核验于 {{ checkedAt }}</span>
                <button
                  v-if="auditVerifySummary.hasMoreRecords"
                  type="button"
                  class="audit-toggle-all-btn mono-meta tabular-nums"
                  @click="showAllRecords = !showAllRecords"
                >
                  {{ showAllRecords ? `收起至最近 ${DEFAULT_LOG_PREVIEW} 条` : `展开全部 ${auditVerifySummary.totalLogs} 条` }}
                </button>
              </div>
            </div>

            <ul v-if="auditVerifySummary.displayedRecords.length > 0" class="audit-log-list" aria-label="防篡改流水核验列表">
              <li v-for="rec in auditVerifySummary.displayedRecords" :key="rec.key" class="audit-log-item">
                <div class="audit-log-main">
                  <div class="audit-log-top">
                    <span v-if="rec.auditNo" class="audit-log-seq mono-meta tabular-nums">{{ rec.auditNo }}</span>
                    <span class="audit-log-title truncate" :title="rec.title">{{ rec.title }}</span>
                    <span v-if="rec.amountHint" class="audit-log-amt tabular-nums">{{ rec.amountHint }}</span>
                  </div>
                  <div class="audit-log-sub">
                    <span class="audit-log-actor truncate" :title="rec.actor">{{ rec.actor }}</span>
                    <span aria-hidden="true">·</span>
                    <span class="audit-log-time tabular-nums">{{ rec.timeText }}</span>
                  </div>
                </div>
                <div class="audit-log-right">
                  <StatusBadge
                    :tone="rec.isValid ? 'jade' : 'accent'"
                    size="sm"
                    :label="rec.isValid ? '完整有效' : '异常'"
                  />
                  <code
                    class="audit-log-hash truncate"
                    :title="rec.fullHash ? `摘要指纹：${rec.fullHash}` : '暂无摘要指纹'"
                  >
                    {{ rec.shortHash }}
                  </code>
                </div>
              </li>
            </ul>
            <p v-else class="audit-empty-note">当前尚未记录关键变更流水，后续预算、报销或收缴变动将自动记入防篡改链条。</p>
          </div>
        </template>
      </section>
    </div>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="loading" @click="emit('reverify')">
        <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        <span>{{ loading ? '核验中…' : '重新核验' }}</span>
      </button>
      <button type="button" class="ed-btn ed-btn--ink ed-btn--sm" @click="modalVisible = false">关闭</button>
    </template>
  </BaseModal>
</template>

<style scoped>
.audit-loading-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 28px 16px;
  align-items: center;
  text-align: center;
}
.audit-loading-bar {
  width: 180px;
  height: 3px;
  background: linear-gradient(90deg, var(--tech-blue), var(--accent), var(--jade));
}
.audit-loading-text {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-secondary);
}
.audit-modal-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.audit-card {
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.audit-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.audit-card-title-group {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.audit-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
}
.audit-balance-hero {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-left: 3px solid var(--tech-blue);
}
.audit-balance-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
}
.audit-balance-val {
  font-family: var(--font-display);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.audit-equation-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 1px;
  background-color: var(--border-default);
  border: 1px solid var(--border-default);
}
.audit-eq-item {
  background-color: var(--surface-card);
  padding: 9px 11px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.audit-eq-item.is-result {
  background-color: var(--tech-blue-soft);
}
.audit-eq-k {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.audit-eq-v {
  font-family: var(--font-mono);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.audit-equation-note {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-secondary);
}
.audit-error-box {
  padding: 10px 12px;
  border: 1px solid var(--brass-border);
  background-color: var(--brass-soft);
  color: var(--brass);
  font-size: 13px;
}
.audit-meta-cell {
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.audit-hash-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.hash-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  cursor: pointer;
}
.hash-copy-btn:hover {
  color: var(--accent);
}
.audit-meta-label {
  font-size: 12px;
  color: var(--ink-muted);
}
.audit-meta-val {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}
.audit-hash-pill {
  display: block;
  max-width: 100%;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--bg-subtle);
  padding: 3px 7px;
  border: 1px solid var(--border-default);
  word-break: break-all;
}
.audit-logs-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}
.audit-logs-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.audit-logs-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
}
.audit-logs-tools {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.audit-checked-time {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}
.audit-toggle-all-btn {
  padding: 2px 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.audit-toggle-all-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}
.audit-log-list {
  list-style: none;
  margin: 0;
  padding: 0;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  max-height: 248px;
  overflow-y: auto;
  overscroll-behavior: contain;
}
.audit-log-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-subtle);
  min-width: 0;
}
.audit-log-item:last-child {
  border-bottom: none;
}
.audit-log-main {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.audit-log-top {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}
.audit-log-seq {
  padding: 1px 5px;
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-secondary);
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  white-space: nowrap;
  flex-shrink: 0;
}
.audit-log-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  min-width: 0;
}
.audit-log-amt {
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}
.audit-log-sub {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 12px;
  color: var(--ink-muted);
}
.audit-log-actor {
  min-width: 0;
}
.audit-log-time {
  white-space: nowrap;
  flex-shrink: 0;
}
.audit-log-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
  min-width: 0;
}
.audit-log-hash {
  display: inline-block;
  max-width: 156px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
  word-break: break-all;
}
.audit-empty-note {
  margin: 0;
  padding: 12px;
  border: 1px dashed var(--border-default);
  background-color: var(--surface-card);
  font-size: 12.5px;
  color: var(--ink-muted);
}
@media (max-width: 560px) {
  .audit-log-item {
    flex-direction: column;
    align-items: flex-start;
  }
  .audit-log-right {
    flex-direction: row;
    align-items: center;
  }
}
@media (prefers-reduced-motion: reduce) {
  .audit-toggle-all-btn {
    transition: none;
  }
}
</style>
