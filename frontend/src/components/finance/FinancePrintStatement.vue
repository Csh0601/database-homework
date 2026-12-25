<script setup>
import { computed } from 'vue'
import { formatMoney, formatDateTime, formatPercent, toIsoDate } from '../../utils/format'
import { resolveLedgerSourceLabel, formatFinanceAccountName } from '../../utils/financeExport'
import { SZU_BRAND } from '../../utils/brandMeta'
import SzuJointBrand from '../ui/SzuJointBrand.vue'

const BUDGET_STATUS_LABEL = { APPROVED: '已立项', PENDING: '待审批', REJECTED: '已驳回' }

const props = defineProps({
  accountData: { type: Object, default: () => ({}) },
  classInfo: { type: Object, required: true },
  ledgerSummary: { type: Object, required: true },
  budgets: { type: Array, default: () => [] },
  batches: { type: Array, default: () => [] },
  transactions: { type: Array, default: () => [] },
  collectionRatePct: { type: Number, default: 0 },
  olapPeriodSummary: { type: Object, required: true },
  olapCategoryRows: { type: Array, default: () => [] },
  printStamp: { type: [Date, String, Number], default: () => new Date() },
  termName: { type: String, default: '2026-2027学年第一学期' },
})

function formatSignedMoney(val) {
  const num = Number(val ?? 0)
  if (!Number.isFinite(num) || Math.abs(num) < 0.005) return '¥0.00'
  return num > 0 ? `+${formatMoney(num)}` : formatMoney(num)
}

const printMeta = computed(() => {
  const acc = props.accountData || {}
  const cls = props.classInfo || {}
  const rawAccName = String(acc.account_name || '').trim()
  const classCode = cls.class_code || SZU_BRAND.classCode
  const className = cls.class_name || SZU_BRAND.classDisplay
  const gradeYear = cls.grade_year || 0
  const stampDate = props.printStamp instanceof Date ? props.printStamp : new Date(props.printStamp || Date.now())
  const compactDate = toIsoDate(stampDate).replace(/-/g, '')
  const managerName = String(acc.manager_name || '').trim()
  const managerPosition = String(acc.manager_position || '生活委员').trim()
  return {
    classCode,
    className,
    gradeYear,
    termName: props.budgets[0]?.term_name || props.batches[0]?.term_name || props.termName,
    accountName: formatFinanceAccountName(rawAccName, cls),
    channel: acc.bank_or_channel || '支付宝班级小荷包双签专户',
    managerLabel: managerName ? `${managerName}（${managerPosition}）` : managerPosition,
    statementNo: `FIN-${classCode}-${compactDate}`,
    printedAt: formatDateTime(stampDate, ''),
  }
})

const printBudgetSummary = computed(() => {
  const rows = props.budgets.map((b, idx) => ({
    index: idx + 1,
    budget_id: b.budget_id,
    title: b.budget_title,
    category: b.budget_category,
    statusLabel: BUDGET_STATUS_LABEL[b.approval_status] || b.approval_status,
    isApproved: b.approval_status === 'APPROVED',
    planned: Number(b.planned_amount || 0),
    used: Number(b.used_amount || 0),
    remaining: Number(b.remaining_budget || 0),
    ratePct: Number(b.execution_rate_pct || 0),
  }))
  const approved = rows.filter((r) => r.isApproved)
  const approvedPlanned = approved.reduce((s, r) => s + r.planned, 0)
  const approvedUsed = approved.reduce((s, r) => s + r.used, 0)
  const approvedRemaining = Number((approvedPlanned - approvedUsed).toFixed(2))
  const approvedRatePct = approvedPlanned > 0 ? Number(((approvedUsed * 100) / approvedPlanned).toFixed(1)) : 0
  return { rows, approvedCount: approved.length, approvedPlanned, approvedUsed, approvedRemaining, approvedRatePct }
})

const printLedgerData = computed(() => {
  const sorted = [...props.transactions].sort((a, b) => {
    const idA = Number(a?.trans_id ?? 0)
    const idB = Number(b?.trans_id ?? 0)
    if (Number.isFinite(idA) && Number.isFinite(idB) && idA !== idB) return idA - idB
    return String(a?.trans_time || '').localeCompare(String(b?.trans_time || ''))
  })

  let totalIncome = 0
  let totalExpense = 0
  const rows = sorted.map((tx, idx) => {
    const isIncome = String(tx?.trans_type || '').toUpperCase() === 'INCOME'
    const amt = Math.abs(Number(tx?.amount || 0))
    const safeAmt = Number.isFinite(amt) ? amt : 0
    if (isIncome) totalIncome += safeAmt
    else totalExpense += safeAmt
    return {
      index: idx + 1,
      key: tx?.trans_id || tx?.trans_no || idx,
      timeText: formatDateTime(tx?.trans_time),
      transNo: tx?.trans_no || '—',
      sourceLabel: resolveLedgerSourceLabel(tx),
      incomeText: isIncome ? formatMoney(safeAmt) : '—',
      expenseText: !isIncome ? formatMoney(safeAmt) : '—',
      balanceText: formatMoney(tx?.balance_after ?? 0),
      counterparty: tx?.counterparty || tx?.operator_name || '系统记账',
      summary: tx?.summary || '资金变动',
    }
  })

  return {
    rows,
    count: rows.length,
    totalIncome: Number(totalIncome.toFixed(2)),
    totalExpense: Number(totalExpense.toFixed(2)),
  }
})
</script>

<template>
  <section class="print-statement" aria-hidden="true">
    <header class="ps-masthead">
      <div class="ps-brand-banner">
        <SzuJointBrand variant="print" size="md" :full-university-logo="true" />
        <div class="ps-brand-badge">{{ printMeta.className }}（{{ printMeta.classCode }}） · 深圳大学人工智能学院学工办备案</div>
      </div>
      <div class="ps-masthead-top">
        <div class="ps-brand-col">
          <div class="ps-org-header">{{ SZU_BRAND.jointTitle }}</div>
          <h1 class="ps-title">{{ printMeta.className }} · 班费学期收支与流水对账单</h1>
        </div>
        <div class="ps-doc-meta">
          <div><span class="ps-meta-label">对账单编号：</span><span class="ps-mono">{{ printMeta.statementNo }}</span></div>
          <div><span class="ps-meta-label">制表时间：</span><span class="ps-mono">{{ printMeta.printedAt }}</span></div>
        </div>
      </div>
      <div class="ps-meta-strip">
        <div class="ps-meta-item"><span class="ps-meta-label">所属班级</span><span>{{ printMeta.className }}（{{ printMeta.classCode }}）</span></div>
        <div class="ps-meta-item"><span class="ps-meta-label">所属学期</span><span>{{ printMeta.termName }}</span></div>
        <div class="ps-meta-item"><span class="ps-meta-label">共管专户</span><span>{{ printMeta.accountName }}</span></div>
        <div class="ps-meta-item"><span class="ps-meta-label">账本主管</span><span>{{ printMeta.managerLabel }}</span></div>
      </div>
    </header>

    <section class="ps-section">
      <h2 class="ps-section-title">表一、班费收支汇总与对账结果</h2>
      <table class="ps-table ps-summary-table">
        <thead>
          <tr>
            <th>期初结转余额</th>
            <th>本学期班费实收</th>
            <th>累计入账总收入</th>
            <th>本学期核销总支出</th>
            <th>当前专户实时结余</th>
            <th>对账结果</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="ps-num">{{ formatMoney(ledgerSummary.openingAmount) }}</td>
            <td class="ps-num">{{ formatMoney(ledgerSummary.feeIncome) }}</td>
            <td class="ps-num">{{ formatMoney(ledgerSummary.totalIncome) }}</td>
            <td class="ps-num">{{ formatMoney(ledgerSummary.totalExpense) }}</td>
            <td class="ps-num ps-strong">{{ formatMoney(ledgerSummary.currentBalance) }}</td>
            <td class="ps-center">
              <span class="ps-audit-stamp">{{ ledgerSummary.isBalanced ? '收支完全对齐' : '待核对差额' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="ps-equation-bar">
        <span>收支核对：期初 {{ formatMoney(ledgerSummary.openingAmount) }} + 班费收入 {{ formatMoney(ledgerSummary.feeIncome) }}（累计收入 {{ formatMoney(ledgerSummary.totalIncome) }}） - 核销支出 {{ formatMoney(ledgerSummary.totalExpense) }} = 实时结余 {{ formatMoney(ledgerSummary.currentBalance) }}</span>
        <span class="ps-mono">共 {{ printLedgerData.count }} 笔明细流水 · 收缴完成率 {{ formatPercent(collectionRatePct) }}</span>
      </div>
    </section>

    <section class="ps-section">
      <h2 class="ps-section-title">表二、月度与科目决算汇总（OLAP ROLLUP · {{ olapPeriodSummary.monthLabel }}）</h2>
      <table class="ps-table ps-summary-table">
        <thead>
          <tr>
            <th>统计周期</th>
            <th>期初结转</th>
            <th>本期收入</th>
            <th>本期支出</th>
            <th>本期净变动</th>
            <th>期末结余</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="ps-center ps-mono">{{ olapPeriodSummary.monthLabel }}</td>
            <td class="ps-num">{{ formatMoney(olapPeriodSummary.openingAmount) }}</td>
            <td class="ps-num">{{ formatMoney(olapPeriodSummary.incomeTotal) }}</td>
            <td class="ps-num">{{ formatMoney(olapPeriodSummary.expenseTotal) }}</td>
            <td class="ps-num">{{ formatSignedMoney(olapPeriodSummary.netCashflow) }}</td>
            <td class="ps-num ps-strong">{{ formatMoney(olapPeriodSummary.closingBalance) }}</td>
          </tr>
        </tbody>
      </table>
      <table v-if="olapCategoryRows.length > 0" class="ps-table ps-rollup-table">
        <thead>
          <tr>
            <th>预算科目</th>
            <th>状态 / 聚合层级</th>
            <th class="ps-num">申报笔数</th>
            <th class="ps-num">申报总额</th>
            <th class="ps-num">已核销金额</th>
            <th class="ps-num">笔均金额</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="r in olapCategoryRows"
            :key="r.key"
            :class="{ 'ps-total-row': r.isGrand, 'ps-subtotal-row': r.isSub }"
          >
            <td>{{ r.category }}</td>
            <td>{{ r.statusLabel }}</td>
            <td class="ps-num">{{ r.claimCount }}</td>
            <td class="ps-num">{{ formatMoney(r.totalAmount) }}</td>
            <td class="ps-num">{{ formatMoney(r.approvedAmount) }}</td>
            <td class="ps-num">{{ formatMoney(r.avgAmount) }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="ps-section">
      <h2 class="ps-section-title">表三、专项预算立项与执行情况表</h2>
      <table class="ps-table">
        <thead>
          <tr>
            <th class="ps-col-idx">序号</th>
            <th>预算项目名称</th>
            <th class="ps-col-cat">科目类别</th>
            <th class="ps-col-status">审批状态</th>
            <th class="ps-num">核定额度</th>
            <th class="ps-num">已执行金额</th>
            <th class="ps-num">剩余额度</th>
            <th class="ps-num">执行率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="printBudgetSummary.rows.length === 0">
            <td colspan="8" class="ps-empty">本学期暂未编制专项预算记录</td>
          </tr>
          <tr v-for="b in printBudgetSummary.rows" :key="b.budget_id">
            <td class="ps-col-idx ps-mono">{{ b.index }}</td>
            <td>{{ b.title }}</td>
            <td class="ps-col-cat">{{ b.category }}</td>
            <td class="ps-col-status">{{ b.statusLabel }}</td>
            <td class="ps-num">{{ formatMoney(b.planned) }}</td>
            <td class="ps-num">{{ formatMoney(b.used) }}</td>
            <td class="ps-num">{{ formatMoney(b.remaining) }}</td>
            <td class="ps-num">{{ formatPercent(b.ratePct) }}</td>
          </tr>
        </tbody>
        <tfoot v-if="printBudgetSummary.rows.length > 0">
          <tr class="ps-total-row">
            <td colspan="4">已批立项预算合计（共 {{ printBudgetSummary.approvedCount }} 项生效）</td>
            <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedPlanned) }}</td>
            <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedUsed) }}</td>
            <td class="ps-num">{{ formatMoney(printBudgetSummary.approvedRemaining) }}</td>
            <td class="ps-num">{{ formatPercent(printBudgetSummary.approvedRatePct) }}</td>
          </tr>
        </tfoot>
      </table>
    </section>

    <section class="ps-section">
      <h2 class="ps-section-title">表四、班费资金流水明细（按记账顺序）</h2>
      <table class="ps-table ps-ledger-table">
        <thead>
          <tr>
            <th class="ps-col-idx">序号</th>
            <th class="ps-col-time">记账时间</th>
            <th class="ps-col-no">流水单号</th>
            <th class="ps-col-src">业务来源</th>
            <th class="ps-num">收入</th>
            <th class="ps-num">支出</th>
            <th class="ps-num">交易后结余</th>
            <th>交易对手方与摘要</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="printLedgerData.rows.length === 0">
            <td colspan="8" class="ps-empty">当前账本尚无资金流水记录</td>
          </tr>
          <tr v-for="tx in printLedgerData.rows" :key="tx.key">
            <td class="ps-col-idx ps-mono">{{ tx.index }}</td>
            <td class="ps-col-time ps-mono">{{ tx.timeText }}</td>
            <td class="ps-col-no ps-mono">{{ tx.transNo }}</td>
            <td class="ps-col-src">{{ tx.sourceLabel }}</td>
            <td class="ps-num">{{ tx.incomeText }}</td>
            <td class="ps-num">{{ tx.expenseText }}</td>
            <td class="ps-num ps-strong">{{ tx.balanceText }}</td>
            <td class="ps-col-desc">
              <span class="ps-counterparty">{{ tx.counterparty }}</span>
              <span class="ps-sep">·</span>
              <span>{{ tx.summary }}</span>
            </td>
          </tr>
        </tbody>
        <tfoot v-if="printLedgerData.rows.length > 0">
          <tr class="ps-total-row">
            <td colspan="4">本期发生额合计（共 {{ printLedgerData.count }} 笔）</td>
            <td class="ps-num">{{ formatMoney(printLedgerData.totalIncome) }}</td>
            <td class="ps-num">{{ formatMoney(printLedgerData.totalExpense) }}</td>
            <td class="ps-num">{{ formatMoney(ledgerSummary.currentBalance) }}</td>
            <td>对账结果：{{ ledgerSummary.isBalanced ? '收支完全对齐' : '待复核' }}</td>
          </tr>
        </tfoot>
      </table>
    </section>

    <footer class="ps-sign-section">
      <div class="ps-sign-grid">
        <div class="ps-sign-box">
          <div class="ps-sign-role">生活委员</div>
          <div class="ps-sign-sub">制表 / 班费专户管理</div>
          <div class="ps-sign-line">签字：</div>
          <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
        </div>
        <div class="ps-sign-box">
          <div class="ps-sign-role">班长</div>
          <div class="ps-sign-sub">班委核对 / 班务公示复核</div>
          <div class="ps-sign-line">签字：</div>
          <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
        </div>
        <div class="ps-sign-box">
          <div class="ps-sign-role">指导教师</div>
          <div class="ps-sign-sub">财务终审 / 深圳大学人工智能学院学工办备案</div>
          <div class="ps-sign-line">签字：</div>
          <div class="ps-sign-date">日期：&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;年&nbsp;&nbsp;&nbsp;&nbsp;月&nbsp;&nbsp;&nbsp;&nbsp;日</div>
        </div>
      </div>
      <div class="ps-footnote">
        说明：本对账单由 {{ SZU_BRAND.jointTitle }}（{{ printMeta.className }} · {{ printMeta.classCode }}）班级事务与活动治理平台自动生成，流水记录受防篡改保护，供全班公示与深圳大学人工智能学院学工办备案存档使用。
      </div>
    </footer>
  </section>
</template>

<style>
.print-statement { display: none; }
@page finance-statement { size: A4 portrait; margin: 14mm 14mm 16mm 14mm; }
@media print {
  body.is-printing-finance-statement { background: #ffffff !important; color: #000000 !important; margin: 0 !important; padding: 0 !important; overflow: visible !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  body.is-printing-finance-statement .masthead,
  body.is-printing-finance-statement .skip-link,
  body.is-printing-finance-statement .mobile-backdrop,
  body.is-printing-finance-statement .editorial-footer,
  body.is-printing-finance-statement .toast-stack,
  body.is-printing-finance-statement .modal-overlay,
  body.is-printing-finance-statement .ed-modal-overlay,
  body.is-printing-finance-statement .ed-drawer-overlay,
  body.is-printing-finance-statement .intercept-overlay,
  body.is-printing-finance-statement .telemetry-backdrop,
  body.is-printing-finance-statement .telemetry-drawer,
  body.is-printing-finance-statement .cmd-overlay { display: none !important; }
  body.is-printing-finance-statement .editorial-shell { min-height: auto !important; background: #ffffff !important; color: #000000 !important; }
  body.is-printing-finance-statement .editorial-main { max-width: none !important; width: 100% !important; margin: 0 !important; padding: 0 !important; background: #ffffff !important; }
  body.is-printing-finance-statement .finance-page--admin { display: block !important; gap: 0 !important; background: #ffffff !important; color: #000000 !important; }
  body.is-printing-finance-statement .finance-page--admin > :not(.print-statement) { display: none !important; }
  body.is-printing-finance-statement .print-statement { page: finance-statement; display: block !important; width: 100%; background: #ffffff; color: #000000; font-family: 'Noto Serif SC', 'Songti SC', 'SimSun', Georgia, serif; font-size: 9pt; line-height: 1.45; }
  body.is-printing-finance-statement .print-statement .ps-masthead { border-top: 2.2pt solid #000000; border-bottom: 1.2pt solid #000000; padding: 4pt 0 8pt; margin-bottom: 12pt; }
  body.is-printing-finance-statement .print-statement .ps-brand-banner { display: flex; align-items: center; justify-content: space-between; gap: 10pt; padding-bottom: 6pt; border-bottom: 0.6pt solid #000000; }
  body.is-printing-finance-statement .print-statement .ps-brand-badge { font-family: var(--font-sans); font-size: 7.5pt; font-weight: 600; letter-spacing: 0.04em; color: #111111; padding: 2pt 6pt; border: 0.6pt solid #000000; white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-masthead-top { padding-top: 7pt; display: flex; align-items: flex-end; justify-content: space-between; gap: 12pt; }
  body.is-printing-finance-statement .print-statement .ps-org-header { font-family: var(--font-sans); font-size: 8pt; font-weight: 600; letter-spacing: 0.08em; color: #222222; margin-bottom: 3pt; }
  body.is-printing-finance-statement .print-statement .ps-title { margin: 0; font-size: 16.5pt; font-weight: 700; line-height: 1.2; letter-spacing: 0.04em; color: #000000; }
  body.is-printing-finance-statement .print-statement .ps-doc-meta { text-align: right; font-size: 8pt; line-height: 1.55; color: #222222; white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-meta-strip { margin-top: 8pt; padding-top: 6pt; border-top: 0.6pt solid #000000; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8pt; font-size: 8pt; }
  body.is-printing-finance-statement .print-statement .ps-meta-item { display: flex; flex-direction: column; gap: 1.5pt; }
  body.is-printing-finance-statement .print-statement .ps-meta-label { font-family: var(--font-sans); font-size: 7.5pt; font-weight: 600; color: #444444; }
  body.is-printing-finance-statement .print-statement .ps-section { margin-bottom: 13pt; }
  body.is-printing-finance-statement .print-statement .ps-section-title { margin: 0 0 5pt; padding-bottom: 2.5pt; border-bottom: 1pt solid #000000; font-size: 10.5pt; font-weight: 700; line-height: 1.3; break-after: avoid; page-break-after: avoid; }
  body.is-printing-finance-statement .print-statement .ps-table { width: 100%; border-collapse: collapse; border-top: 1.2pt solid #000000; border-bottom: 1.2pt solid #000000; font-size: 8.2pt; }
  body.is-printing-finance-statement .print-statement .ps-table thead { display: table-header-group; }
  body.is-printing-finance-statement .print-statement .ps-table tfoot { display: table-row-group; }
  body.is-printing-finance-statement .print-statement .ps-table tr { break-inside: avoid; page-break-inside: avoid; }
  body.is-printing-finance-statement .print-statement .ps-table th,
  body.is-printing-finance-statement .print-statement .ps-table td { padding: 4.5pt 5pt; border: 0.5pt solid #cccccc; border-bottom-color: #888888; color: #000000; vertical-align: top; text-align: left; }
  body.is-printing-finance-statement .print-statement .ps-table th:first-child,
  body.is-printing-finance-statement .print-statement .ps-table td:first-child { border-left: none; }
  body.is-printing-finance-statement .print-statement .ps-table th:last-child,
  body.is-printing-finance-statement .print-statement .ps-table td:last-child { border-right: none; }
  body.is-printing-finance-statement .print-statement .ps-table thead th { font-family: var(--font-sans); font-size: 7.8pt; font-weight: 700; background-color: #f4f4f4; border-bottom: 0.9pt solid #000000; white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-summary-table th,
  body.is-printing-finance-statement .print-statement .ps-summary-table td { text-align: center; padding: 6pt 5pt; }
  body.is-printing-finance-statement .print-statement .ps-summary-table td.ps-num { text-align: right; }
  body.is-printing-finance-statement .print-statement .ps-total-row td { font-weight: 700; background-color: #f4f4f4; border-top: 0.9pt solid #000000; border-bottom: none; }
  body.is-printing-finance-statement .print-statement .ps-subtotal-row td { font-weight: 600; background-color: #fafafa; }
  body.is-printing-finance-statement .print-statement .ps-rollup-table { margin-top: 6pt; }
  body.is-printing-finance-statement .print-statement .ps-num { text-align: right !important; font-family: var(--font-mono); font-variant-numeric: tabular-nums; white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
  body.is-printing-finance-statement .print-statement .ps-strong { font-weight: 700; }
  body.is-printing-finance-statement .print-statement .ps-center { text-align: center !important; }
  body.is-printing-finance-statement .print-statement .ps-audit-stamp { display: inline-block; padding: 1pt 5pt; border: 0.9pt solid #000000; font-family: var(--font-sans); font-size: 7.8pt; font-weight: 700; letter-spacing: 0.04em; }
  body.is-printing-finance-statement .print-statement .ps-equation-bar { margin-top: 4pt; padding: 4pt 6pt; border: 0.6pt solid #000000; display: flex; align-items: center; justify-content: space-between; gap: 8pt; flex-wrap: wrap; font-size: 7.6pt; color: #111111; }
  body.is-printing-finance-statement .print-statement .ps-col-idx { width: 24pt; text-align: center !important; }
  body.is-printing-finance-statement .print-statement .ps-col-cat,
  body.is-printing-finance-statement .print-statement .ps-col-status,
  body.is-printing-finance-statement .print-statement .ps-col-src { white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-col-time { width: 78pt; white-space: nowrap; }
  body.is-printing-finance-statement .print-statement .ps-col-no { width: 82pt; white-space: nowrap; font-size: 7.5pt; }
  body.is-printing-finance-statement .print-statement .ps-col-desc { word-break: break-word; }
  body.is-printing-finance-statement .print-statement .ps-counterparty { font-weight: 600; }
  body.is-printing-finance-statement .print-statement .ps-sep { margin: 0 3pt; color: #555555; }
  body.is-printing-finance-statement .print-statement .ps-empty { text-align: center !important; color: #444444; padding: 10pt 6pt !important; }
  body.is-printing-finance-statement .print-statement .ps-sign-section { margin-top: 16pt; break-inside: avoid; page-break-inside: avoid; }
  body.is-printing-finance-statement .print-statement .ps-sign-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10pt; }
  body.is-printing-finance-statement .print-statement .ps-sign-box { border: 0.8pt solid #000000; padding: 8pt 10pt; display: flex; flex-direction: column; gap: 4pt; }
  body.is-printing-finance-statement .print-statement .ps-sign-role { font-size: 10pt; font-weight: 700; color: #000000; }
  body.is-printing-finance-statement .print-statement .ps-sign-sub { font-family: var(--font-sans); font-size: 7.5pt; color: #444444; padding-bottom: 4pt; border-bottom: 0.5pt solid #888888; }
  body.is-printing-finance-statement .print-statement .ps-sign-line { padding-top: 4pt; min-height: 26pt; border-bottom: 0.6pt solid #000000; font-size: 8pt; color: #222222; }
  body.is-printing-finance-statement .print-statement .ps-sign-date { padding-top: 3pt; font-size: 7.8pt; color: #333333; text-align: right; }
  body.is-printing-finance-statement .print-statement .ps-footnote { margin-top: 8pt; padding-top: 5pt; border-top: 0.6pt solid #000000; font-size: 7.5pt; color: #333333; }
}
</style>
