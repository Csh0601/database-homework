// UTF-8 BOM + CRLF CSV 导出（防御 CSV Formula Injection，金额列保留纯两位小数）
import { SZU_BRAND } from './brandMeta.js'
import { formatDateTime } from './format.js'

const FORMULA_INJECTION_RE = /^[ \t\r\n]*[=+\-@]|^[\t\r]/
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

export function formatFinanceAccountName(raw) {
  const s = String(raw || '').trim()
  if (
    !s ||
    /阳光/.test(s) ||
    /IEEE\s*202401/i.test(s) ||
    (!s.includes(SZU_BRAND.university) && !s.includes(SZU_BRAND.classDisplay))
  ) {
    return `${SZU_BRAND.schoolFull} · ${SZU_BRAND.classDisplay}班费专户`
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

export function escapeCsvCell(value, { isNumeric = false } = {}) {
  if (value === null || value === undefined) return ''
  let text = String(value)
  if (!(isNumeric && STRICT_NUMERIC_RE.test(text.trim())) && FORMULA_INJECTION_RE.test(text)) {
    text = `'${text}`
  }
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

function resolveClassCode(classCode, account) {
  const direct = String(classCode || '').trim()
  if (direct) return direct.replace(/[\\/:*?"<>|\s]+/g, '_')
  const match = String(account?.account_name || '').trim().match(/[A-Za-z]{2,}[0-9]{4,}/)
  return match ? match[0].toUpperCase() : SZU_BRAND.classCode || 'IEEE202401'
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

export function buildLedgerCsv(transactions) {
  const sorted = sortTransactionsAsc(transactions)
  const lines = [LEDGER_CSV_HEADERS.map((h) => escapeCsvCell(h)).join(',')]
  let totalIncome = 0
  let totalExpense = 0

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
    lines.push(row.join(','))
  })

  return {
    csvContent: `\uFEFF${lines.join('\r\n')}\r\n`,
    rowCount: sorted.length,
    totalIncome: Number(totalIncome.toFixed(2)),
    totalExpense: Number(totalExpense.toFixed(2)),
  }
}

export function exportLedgerCsv({ transactions = [], account = null, classCode = '' } = {}) {
  const { csvContent, rowCount, totalIncome, totalExpense } = buildLedgerCsv(transactions)
  const filename = `${resolveClassCode(classCode, account)}_班费流水对账单_${getTodayCompactDate()}.csv`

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

  return { filename, rowCount, totalIncome, totalExpense }
}
