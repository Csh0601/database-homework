// UTF-8 BOM + CRLF CSV 导出（纵深防御 CSV/Excel 公式注入，金额列保留纯净两位小数）
import { SZU_BRAND } from './brandMeta.js'
import { formatDateTime } from './format.js'

// 去除 NUL 及非制表/换行的 C0/DEL 控制字符，防止通过控制字符绕过公式前缀检测
const UNSAFE_CONTROL_CHAR_RE = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g
const LEADING_DANGEROUS_WHITESPACE_RE = /^[\t\r]/
const LEADING_FORMULA_TRIGGER_RE = /^[\s\uFEFF\u200B-\u200D]*[=+\-@]/
const STRICT_NUMERIC_RE = /^-?\d+(?:\.\d+)?$/

const SOURCE_LABEL_MAP = {
  OPENING: '期初结转',
  FEE_PAYMENT: '班费收缴',
  EXPENSE_CLAIM: '报销核销',
}

export const LEDGER_CSV_HEADERS = [
  '序号',
  '记账时间',
  '流水单号',
  '业务来源',
  '收支方向',
  '收入(元)',
  '支出(元)',
  '交易后结余(元)',
  '交易对手方',
  '流水摘要',
]

export function resolveLedgerSourceLabel(tx) {
  const raw = String(tx?.ref_type ?? tx?.biz_source ?? '').trim()
  return raw ? SOURCE_LABEL_MAP[raw.toUpperCase()] || raw : '其他业务'
}

export function formatFinanceAccountName(raw, classInfo = null) {
  const s = String(raw || '').trim()
  const infoName = String(classInfo?.class_name || '').trim()
  const gradeYear = Number(classInfo?.grade_year || 0)
  const resolvedClass =
    infoName || (gradeYear > 0 ? `${gradeYear}级${SZU_BRAND.classDisplay}` : SZU_BRAND.classDisplay)

  if (!s || /阳光/.test(s)) {
    return `${SZU_BRAND.schoolFull} · ${resolvedClass}班费专户`
  }
  if (infoName && !s.includes(infoName)) {
    return `${SZU_BRAND.schoolFull} · ${resolvedClass}班费专户`
  }
  if (
    /IEEE\s*202401/i.test(s) ||
    (!s.includes(SZU_BRAND.university) && !s.includes(SZU_BRAND.classDisplay))
  ) {
    return `${SZU_BRAND.schoolFull} · ${resolvedClass}班费专户`
  }
  return s
}

export function formatCsvAmount(value) {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0.00'
  const normalized = Object.is(num, -0) || Math.abs(num) < 0.0005 ? 0 : num
  return normalized.toFixed(2)
}

function formatCsvTimestamp(raw) {
  if (!raw) return ''
  const match = String(raw)
    .trim()
    .match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[T\s](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?/)
  if (match) {
    const [, y, m, d, hh, mm, ss] = match
    const pad = (v) => String(v).padStart(2, '0')
    return ss !== undefined
      ? `${y}-${pad(m)}-${pad(d)} ${pad(hh)}:${pad(mm)}:${pad(ss)}`
      : `${y}-${pad(m)}-${pad(d)} ${pad(hh)}:${pad(mm)}`
  }
  return formatDateTime(raw, '')
}

export function isFormulaInjectionRisk(text) {
  if (!text) return false
  return LEADING_DANGEROUS_WHITESPACE_RE.test(text) || LEADING_FORMULA_TRIGGER_RE.test(text)
}

export function escapeCsvCell(value, { isNumeric = false } = {}) {
  if (value === null || value === undefined) return ''
  let text = String(value).replace(UNSAFE_CONTROL_CHAR_RE, '')
  const trimmed = text.trim()

  if (isNumeric && STRICT_NUMERIC_RE.test(trimmed)) {
    return trimmed
  }

  if (isFormulaInjectionRisk(text)) {
    text = `'${text}`
  }

  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

function resolveClassCode(classCode, account, classInfo = null) {
  const direct = String(classCode || classInfo?.class_code || '').trim()
  if (direct) return direct.replace(/[\\/:*?"<>|\s]+/g, '_').toUpperCase()
  const match = String(account?.account_name || '').trim().match(/[A-Za-z]{2,}[0-9]{4,}/)
  return match ? match[0].toUpperCase() : SZU_BRAND.classCode || 'IEEE202401'
}

function resolveClassName(className, classInfo = null) {
  const direct = String(className || classInfo?.class_name || '').trim()
  if (direct) return direct
  const gradeYear = Number(classInfo?.grade_year || 0)
  return gradeYear > 0 ? `${gradeYear}级${SZU_BRAND.classDisplay}` : SZU_BRAND.classDisplay
}

function getTodayCompactDate(now = new Date()) {
  const pad = (v) => String(v).padStart(2, '0')
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`
}

function sortTransactionsAsc(transactions) {
  const list = Array.isArray(transactions) ? [...transactions] : []
  return list.sort((a, b) => {
    const idA = Number(a?.trans_id ?? 0)
    const idB = Number(b?.trans_id ?? 0)
    if (Number.isFinite(idA) && Number.isFinite(idB) && idA !== idB) return idA - idB
    return String(a?.trans_time || '').localeCompare(String(b?.trans_time || ''))
  })
}

export function buildLedgerCsv(transactions, options = {}) {
  const {
    account = null,
    classInfo = null,
    className = '',
    classCode = '',
    periodLabel = '全部月份',
    exportedAt = null,
    summary = null,
  } = options || {}

  const sorted = sortTransactionsAsc(transactions)
  const resolvedName = resolveClassName(className, classInfo)
  const resolvedCode = resolveClassCode(classCode, account, classInfo)
  const accountDisplay = formatFinanceAccountName(account?.account_name, {
    ...(classInfo || {}),
    class_name: resolvedName,
  })
  const exportTimeText = exportedAt
    ? formatCsvTimestamp(exportedAt)
    : formatDateTime(new Date(), '')

  let totalIncome = 0
  let totalExpense = 0

  const dataLines = []
  sorted.forEach((tx, index) => {
    const isIncome = String(tx?.trans_type || '').toUpperCase() === 'INCOME'
    const absAmt = Math.abs(Number(tx?.amount ?? 0))
    const safeAmt = Number.isFinite(absAmt) ? absAmt : 0
    if (isIncome) totalIncome += safeAmt
    else totalExpense += safeAmt

    const row = [
      escapeCsvCell(index + 1, { isNumeric: true }),
      escapeCsvCell(formatCsvTimestamp(tx?.trans_time)),
      escapeCsvCell(tx?.trans_no || ''),
      escapeCsvCell(resolveLedgerSourceLabel(tx)),
      escapeCsvCell(isIncome ? '收入' : '支出'),
      escapeCsvCell(isIncome ? formatCsvAmount(safeAmt) : '0.00', { isNumeric: true }),
      escapeCsvCell(!isIncome ? formatCsvAmount(safeAmt) : '0.00', { isNumeric: true }),
      escapeCsvCell(formatCsvAmount(tx?.balance_after ?? 0), { isNumeric: true }),
      escapeCsvCell(tx?.counterparty || tx?.operator_name || '系统记账'),
      escapeCsvCell(String(tx?.summary || '资金变动').replace(/阳光班费/g, '班级班费')),
    ]
    dataLines.push(row.join(','))
  })

  const calcIncome = Number(totalIncome.toFixed(2))
  const calcExpense = Number(totalExpense.toFixed(2))
  const finalIncome =
    summary?.totalIncome != null && Number.isFinite(Number(summary.totalIncome))
      ? Number(Number(summary.totalIncome).toFixed(2))
      : calcIncome
  const finalExpense =
    summary?.totalExpense != null && Number.isFinite(Number(summary.totalExpense))
      ? Number(Number(summary.totalExpense).toFixed(2))
      : calcExpense
  const finalNet =
    summary?.netChange != null && Number.isFinite(Number(summary.netChange))
      ? Number(Number(summary.netChange).toFixed(2))
      : Number((finalIncome - finalExpense).toFixed(2))
  const lastTxBalance =
    sorted.length > 0 && Number.isFinite(Number(sorted[sorted.length - 1]?.balance_after))
      ? Number(Number(sorted[sorted.length - 1].balance_after).toFixed(2))
      : 0
  const finalEndingBalance =
    summary?.endingBalance != null && Number.isFinite(Number(summary.endingBalance))
      ? Number(Number(summary.endingBalance).toFixed(2))
      : lastTxBalance

  const metaLines = [
    [
      escapeCsvCell('班级名称'),
      escapeCsvCell(resolvedName),
      escapeCsvCell('班级代码'),
      escapeCsvCell(resolvedCode),
      escapeCsvCell('共管专户'),
      escapeCsvCell(accountDisplay),
    ].join(','),
    [
      escapeCsvCell('统计周期'),
      escapeCsvCell(String(periodLabel || '全部月份').trim() || '全部月份'),
      escapeCsvCell('导出时间'),
      escapeCsvCell(exportTimeText),
      escapeCsvCell('明细笔数'),
      escapeCsvCell(sorted.length, { isNumeric: true }),
    ].join(','),
    '',
  ]

  const headerLine = LEDGER_CSV_HEADERS.map((h) => escapeCsvCell(h)).join(',')

  const summaryLines = [
    '',
    [
      escapeCsvCell('财务汇总'),
      escapeCsvCell('本期总收入'),
      '',
      '',
      '',
      escapeCsvCell(formatCsvAmount(finalIncome), { isNumeric: true }),
      '',
      '',
      '',
      escapeCsvCell('筛选范围内入账合计'),
    ].join(','),
    [
      escapeCsvCell('财务汇总'),
      escapeCsvCell('本期总支出'),
      '',
      '',
      '',
      '',
      escapeCsvCell(formatCsvAmount(finalExpense), { isNumeric: true }),
      '',
      '',
      escapeCsvCell('筛选范围内支出合计'),
    ].join(','),
    [
      escapeCsvCell('财务汇总'),
      escapeCsvCell('本期净变动'),
      '',
      '',
      '',
      '',
      '',
      escapeCsvCell(formatCsvAmount(finalNet), { isNumeric: true }),
      '',
      escapeCsvCell('本期总收入减本期总支出'),
    ].join(','),
    [
      escapeCsvCell('财务汇总'),
      escapeCsvCell('筛选末笔结余'),
      '',
      '',
      '',
      '',
      '',
      escapeCsvCell(formatCsvAmount(finalEndingBalance), { isNumeric: true }),
      '',
      escapeCsvCell('筛选范围按记账序末笔交易后结余'),
    ].join(','),
  ]

  const lines = [...metaLines, headerLine, ...dataLines, ...summaryLines]

  return {
    csvContent: `\uFEFF${lines.join('\r\n')}\r\n`,
    rowCount: sorted.length,
    totalIncome: finalIncome,
    totalExpense: finalExpense,
    netChange: finalNet,
    endingBalance: finalEndingBalance,
  }
}

export function exportLedgerCsv({
  transactions = [],
  account = null,
  classInfo = null,
  className = '',
  classCode = '',
  periodLabel = '全部月份',
  monthKey = '',
  summary = null,
} = {}) {
  const { csvContent, rowCount, totalIncome, totalExpense, netChange, endingBalance } = buildLedgerCsv(
    transactions,
    { account, classInfo, className, classCode, periodLabel, summary },
  )
  const cleanCode = resolveClassCode(classCode, account, classInfo)
  const safeMonthTag = String(monthKey || '')
    .trim()
    .replace(/[^0-9A-Za-z_-]+/g, '')
  const periodSuffix = safeMonthTag ? `${safeMonthTag}_` : ''
  const filename = `${cleanCode}_班费流水对账单_${periodSuffix}${getTodayCompactDate()}.csv`

  if (typeof document !== 'undefined' && typeof Blob !== 'undefined' && typeof URL !== 'undefined') {
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.style.display = 'none'
    document.body.appendChild(link)
    try {
      link.click()
    } finally {
      link.parentNode?.removeChild(link)
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    }
  }

  return { filename, rowCount, totalIncome, totalExpense, netChange, endingBalance }
}
