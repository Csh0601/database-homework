const MONEY_FULL_FMT = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const MONEY_INT_FMT = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
})

const LOCAL_ISO_RE =
  /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s](\d{1,2}):(\d{1,2})(?::(\d{1,2})(?:\.\d+)?)?)?$/

function pad2(num) {
  return String(num).padStart(2, '0')
}

function dateToParts(dt) {
  if (Number.isNaN(dt.getTime())) return null
  return {
    y: dt.getFullYear(),
    m: dt.getMonth() + 1,
    d: dt.getDate(),
    hh: dt.getHours(),
    mm: dt.getMinutes(),
  }
}

function parseDateParts(raw) {
  if (raw === null || raw === undefined || raw === '') return null
  if (raw instanceof Date) return dateToParts(raw)
  if (typeof raw === 'number') return Number.isFinite(raw) ? dateToParts(new Date(raw)) : null

  const text = String(raw).trim()
  if (!text) return null

  // 优先解析无时区偏移的 ISO / MySQL 日期时间，避免 YYYY-MM-DD 按 UTC 解析导致跨日漂移
  const match = text.match(LOCAL_ISO_RE)
  if (match) {
    const y = Number(match[1])
    const m = Number(match[2])
    const d = Number(match[3])
    const hh = match[4] !== undefined ? Number(match[4]) : 0
    const mm = match[5] !== undefined ? Number(match[5]) : 0
    if (m >= 1 && m <= 12 && d >= 1 && d <= 31 && hh >= 0 && hh <= 23 && mm >= 0 && mm <= 59) {
      return { y, m, d, hh, mm }
    }
  }

  return dateToParts(new Date(text))
}

export function clampNumber(val, min, max, fallback = min) {
  const num = Number(val)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

export function formatMoney(val) {
  const num = Number(val ?? 0)
  if (!Number.isFinite(num)) return '¥0.00'
  const normalized = Object.is(num, -0) || Math.abs(num) < 0.0005 ? 0 : num
  return `${normalized < 0 ? '-' : ''}¥${MONEY_FULL_FMT.format(Math.abs(normalized))}`
}

export function formatMoneyCompact(val) {
  const num = Number(val ?? 0)
  if (!Number.isFinite(num)) return '¥0'
  const rounded = Math.round(num * 100) / 100
  const normalized = Object.is(rounded, -0) || rounded === 0 ? 0 : rounded
  const abs = Math.abs(normalized)
  const isWhole = Math.abs(abs - Math.trunc(abs)) < 1e-9
  return `${normalized < 0 ? '-' : ''}¥${isWhole ? MONEY_INT_FMT.format(abs) : MONEY_FULL_FMT.format(abs)}`
}

export function formatCurrency(amount, { showPlus = false, symbol = '¥' } = {}) {
  const num = Number(amount ?? 0)
  if (!Number.isFinite(num)) return `${symbol}0.00`
  const absFormatted = Math.abs(num).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  if (num < 0) return `-${symbol}${absFormatted}`
  if (num > 0 && showPlus) return `+${symbol}${absFormatted}`
  return `${symbol}${absFormatted}`
}

export function formatNumber(val, digits = 1, fallback) {
  const d = Math.max(0, Math.trunc(Number(digits) || 0))
  const empty = val === null || val === undefined || val === ''
  const num = empty ? Number.NaN : Number(val)
  if (!Number.isFinite(num)) return fallback !== undefined ? fallback : (0).toFixed(d)
  const fixed = Number(num.toFixed(d))
  return (Object.is(fixed, -0) ? 0 : fixed).toFixed(d)
}

export function formatPercent(val, digits = 1, fallback) {
  const d = Math.max(0, Math.trunc(Number(digits) || 0))
  const empty = val === null || val === undefined || val === ''
  const num = empty ? Number.NaN : Number(val)
  if (!Number.isFinite(num)) return fallback !== undefined ? fallback : `${(0).toFixed(d)}%`
  return `${formatNumber(num, d)}%`
}

export function formatDate(raw, fallback = '—') {
  const parts = parseDateParts(raw)
  return parts ? `${parts.y}-${pad2(parts.m)}-${pad2(parts.d)}` : fallback
}

export function formatDateTime(raw, fallback = '—') {
  const parts = parseDateParts(raw)
  return parts
    ? `${parts.y}-${pad2(parts.m)}-${pad2(parts.d)} ${pad2(parts.hh)}:${pad2(parts.mm)}`
    : fallback
}

export function formatShortDate(raw, fallback = '—') {
  const parts = parseDateParts(raw)
  return parts ? `${pad2(parts.m)}-${pad2(parts.d)}` : fallback
}

export function formatDateRange(start, end, { fallback = '—', short = false } = {}) {
  const s = parseDateParts(start)
  if (!s) return fallback
  const fmtPoint = (p) =>
    short
      ? `${pad2(p.m)}-${pad2(p.d)} ${pad2(p.hh)}:${pad2(p.mm)}`
      : `${p.y}-${pad2(p.m)}-${pad2(p.d)} ${pad2(p.hh)}:${pad2(p.mm)}`
  const e = parseDateParts(end)
  if (!e) return fmtPoint(s)
  const sameDay = s.y === e.y && s.m === e.m && s.d === e.d
  if (sameDay) return `${fmtPoint(s)}${short ? '–' : ' – '}${pad2(e.hh)}:${pad2(e.mm)}`
  return `${fmtPoint(s)} 至 ${fmtPoint(e)}`
}

export function formatCountdown(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0))
  return `${pad2(Math.floor(total / 60))}:${pad2(total % 60)}`
}

export function toIsoDate(baseDate = new Date(), offsetDays = 0) {
  const base = baseDate instanceof Date ? baseDate : new Date(baseDate)
  if (Number.isNaN(base.getTime())) return ''
  const shifted = offsetDays ? new Date(base.getTime() + Number(offsetDays) * 86400000) : base
  return `${shifted.getFullYear()}-${pad2(shifted.getMonth() + 1)}-${pad2(shifted.getDate())}`
}

// 仅剥除首尾成对包裹整段文本的外层《...》，保留内部书名号
export function cleanBookTitle(raw) {
  if (raw === null || raw === undefined) return ''
  let text = String(raw).trim()

  while (text.length >= 2 && text.startsWith('《') && text.endsWith('》')) {
    let depth = 0
    let closesAtEnd = false

    for (let i = 0; i < text.length; i += 1) {
      const ch = text[i]
      if (ch === '《') depth += 1
      else if (ch === '》') depth -= 1
      if (depth === 0) {
        closesAtEnd = i === text.length - 1
        break
      }
    }

    if (!closesAtEnd) break
    text = text.slice(1, -1).trim()
  }

  return text
}

export function truncateText(str, maxLen = 14) {
  if (str === null || str === undefined) return ''
  const text = String(str).trim()
  const limit = Math.max(0, Number(maxLen) || 0)
  if (!text || limit === 0) return ''
  const chars = Array.from(text)
  return chars.length <= limit ? text : `${chars.slice(0, limit).join('')}…`
}

// MySQL 触发器拦截（triggerBlocked / SQLSTATE 45000）返回 null，交由全局触发器弹窗静默接管
export function extractErrorMessage(err, fallback = '操作失败，请稍后重试') {
  if (!err) return fallback

  const sqlState = String(
    err?.sqlState ?? err?.sqlstate ?? err?.sql_state ?? err?.data?.sqlState ?? err?.data?.sqlstate ?? '',
  ).trim()

  const isTriggerBlocked = Boolean(
    err?.triggerBlocked === true ||
      err?.trigger_blocked === true ||
      err?.data?.triggerBlocked === true ||
      err?.data?.trigger_blocked === true ||
      err?.code === 'DB_TRIGGER_BLOCKED' ||
      sqlState === '45000',
  )
  if (isTriggerBlocked) return null

  if (typeof err === 'string') return err.trim() || fallback
  if (typeof err?.message === 'string' && err.message.trim()) return err.message.trim()

  const detail = err?.detail ?? err?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail.trim()
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const nested = detail.message || detail.error
    if (typeof nested === 'string' && nested.trim()) return nested.trim()
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const joined = detail
      .map((item) => (typeof item === 'string' ? item : item?.msg || item?.message || ''))
      .filter(Boolean)
      .join('；')
    if (joined) return joined
  }

  const dataMsg = err?.data?.message || err?.data?.error || err?.error
  if (typeof dataMsg === 'string' && dataMsg.trim()) return dataMsg.trim()

  return fallback
}

export function formatMentorLabel(name, fallback = '待分配') {
  if (name === null || name === undefined) return fallback
  return String(name).trim() || fallback
}

export function formatMilestoneCount(count) {
  const num = Number(count ?? 0)
  return Number.isFinite(num) && num >= 0 ? Math.trunc(num) : 0
}

export async function copyToClipboard(text) {
  if (text === null || text === undefined) return false
  const str = String(text)
  if (!str) return false

  if (typeof navigator !== 'undefined' && typeof navigator.clipboard?.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(str)
      return true
    } catch {}
  }

  if (typeof document === 'undefined' || !document.body || typeof document.createElement !== 'function') {
    return false
  }

  const textarea = document.createElement('textarea')
  textarea.value = str
  textarea.setAttribute('readonly', '')
  textarea.setAttribute('aria-hidden', 'true')
  textarea.style.cssText =
    'position:fixed;top:-9999px;left:-9999px;width:1px;height:1px;padding:0;border:0;opacity:0;pointer-events:none;'

  const prevFocus =
    typeof HTMLElement !== 'undefined' && document.activeElement instanceof HTMLElement
      ? document.activeElement
      : null
  document.body.appendChild(textarea)

  try {
    textarea.focus?.({ preventScroll: true })
    textarea.select?.()
    textarea.setSelectionRange?.(0, str.length)
    return typeof document.execCommand === 'function' ? Boolean(document.execCommand('copy')) : false
  } catch {
    return false
  } finally {
    textarea.parentNode?.removeChild(textarea)
    try {
      prevFocus?.focus?.({ preventScroll: true })
    } catch {}
  }
}

export function debounce(fn, delay = 200) {
  let timer = null
  const wrapped = function (...args) {
    if (timer !== null) clearTimeout(timer)
    timer = setTimeout(() => {
      timer = null
      fn.apply(this, args)
    }, delay)
  }
  wrapped.cancel = () => {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }
  return wrapped
}

export function throttle(fn, interval = 150) {
  let lastTime = 0
  let timer = null
  const wrapped = function (...args) {
    const now = Date.now()
    const remaining = interval - (now - lastTime)
    if (remaining <= 0) {
      if (timer !== null) {
        clearTimeout(timer)
        timer = null
      }
      lastTime = now
      fn.apply(this, args)
    } else if (timer === null) {
      timer = setTimeout(() => {
        timer = null
        lastTime = Date.now()
        fn.apply(this, args)
      }, remaining)
    }
  }
  wrapped.cancel = () => {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }
  return wrapped
}
