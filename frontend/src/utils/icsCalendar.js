// RFC 5545 (.ics) 活动日程生成与下载（UTF-8 + Asia/Shanghai）
import { SZU_BRAND } from './brandMeta.js'

const TIMEZONE = 'Asia/Shanghai'
const SHANGHAI_OFFSET_MS = 8 * 60 * 60 * 1000
const DEFAULT_DURATION_MS = 2 * 60 * 60 * 1000
const MAX_LINE_BYTES = 75
const BRAND_LABEL = `${SZU_BRAND.schoolFull} · ${SZU_BRAND.classDisplay}`

const LOCAL_DATETIME_RE =
  /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$/

const pad2 = (num) => String(num).padStart(2, '0')
const partsToUtcMs = (p) => Date.UTC(p.y, p.m - 1, p.d, p.hh, p.mm, p.ss || 0)

function utcMsToParts(ms) {
  const dt = new Date(ms)
  return {
    y: dt.getUTCFullYear(),
    m: dt.getUTCMonth() + 1,
    d: dt.getUTCDate(),
    hh: dt.getUTCHours(),
    mm: dt.getUTCMinutes(),
    ss: dt.getUTCSeconds(),
  }
}

function dateToShanghaiParts(dt) {
  return Number.isNaN(dt.getTime()) ? null : utcMsToParts(dt.getTime() + SHANGHAI_OFFSET_MS)
}

function parseShanghaiParts(raw) {
  if (raw === null || raw === undefined || raw === '') return null
  if (raw instanceof Date) return dateToShanghaiParts(raw)
  if (typeof raw === 'number') return Number.isFinite(raw) ? dateToShanghaiParts(new Date(raw)) : null

  const text = String(raw).trim()
  if (!text) return null

  const localMatch = text.match(LOCAL_DATETIME_RE)
  if (localMatch) {
    const y = Number(localMatch[1])
    const m = Number(localMatch[2])
    const d = Number(localMatch[3])
    const hh = localMatch[4] !== undefined ? Number(localMatch[4]) : 9
    const mm = localMatch[5] !== undefined ? Number(localMatch[5]) : 0
    const ss = localMatch[6] !== undefined ? Number(localMatch[6]) : 0
    if (m >= 1 && m <= 12 && d >= 1 && d <= 31 && hh >= 0 && hh <= 23 && mm >= 0 && mm <= 59 && ss >= 0 && ss <= 59) {
      return { y, m, d, hh, mm, ss }
    }
  }

  return dateToShanghaiParts(new Date(text))
}

function formatIcsLocal(p) {
  return `${p.y}${pad2(p.m)}${pad2(p.d)}T${pad2(p.hh)}${pad2(p.mm)}${pad2(p.ss || 0)}`
}

function formatIcsUtc(date = new Date()) {
  const dt = date instanceof Date && !Number.isNaN(date.getTime()) ? date : new Date()
  return (
    `${dt.getUTCFullYear()}${pad2(dt.getUTCMonth() + 1)}${pad2(dt.getUTCDate())}` +
    `T${pad2(dt.getUTCHours())}${pad2(dt.getUTCMinutes())}${pad2(dt.getUTCSeconds())}Z`
  )
}

function escapeIcsText(raw) {
  return String(raw ?? '')
    .replace(/\\/g, '\\\\')
    .replace(/\r\n|\r|\n/g, '\\n')
    .replace(/;/g, '\\;')
    .replace(/,/g, '\\,')
}

function utf8ByteLength(ch) {
  const code = ch.codePointAt(0)
  if (code <= 0x7f) return 1
  if (code <= 0x7ff) return 2
  if (code <= 0xffff) return 3
  return 4
}

// RFC 5545 75 字节折行，避免截断多字节 UTF-8 字符
function foldIcsLine(line) {
  const chunks = []
  let current = ''
  let currentBytes = 0

  for (const ch of Array.from(line)) {
    const chBytes = utf8ByteLength(ch)
    if (currentBytes + chBytes > MAX_LINE_BYTES && current) {
      chunks.push(current)
      current = ` ${ch}`
      currentBytes = 1 + chBytes
    } else {
      current += ch
      currentBytes += chBytes
    }
  }
  if (current) chunks.push(current)
  return chunks.join('\r\n')
}

function sanitizeFileName(rawTitle) {
  const cleaned = String(rawTitle || '班级活动')
    .replace(/[\\/:*?"<>|]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 64)
  return `${cleaned || '班级活动'}.ics`
}

function buildDescription(activity) {
  const pieces = []
  if (activity?.subtitle && String(activity.subtitle).trim()) pieces.push(String(activity.subtitle).trim())
  if (activity?.description && String(activity.description).trim()) pieces.push(String(activity.description).trim())
  if (activity?.reward_points != null && Number(activity.reward_points) > 0) {
    pieces.push(`参与积分：+${activity.reward_points} 分`)
  }
  return pieces.length ? pieces.join('\n') : `${BRAND_LABEL}活动日程提醒`
}

function isCancelledActivity(activity) {
  if (!activity || typeof activity !== 'object') return true
  if (activity.is_cancelled === true) return true
  const status = String(activity.status || '').trim().toUpperCase()
  return status === 'CANCELLED' || status === 'CANCELED'
}

function buildVEventLines(activity, dtStamp, index = 0) {
  const startParts =
    parseShanghaiParts(activity.start_time ?? activity.startTime) ||
    utcMsToParts(Date.now() + SHANGHAI_OFFSET_MS)

  const startMs = partsToUtcMs(startParts)
  const parsedEnd = parseShanghaiParts(activity.end_time ?? activity.endTime)
  const endParts =
    parsedEnd && partsToUtcMs(parsedEnd) > startMs
      ? parsedEnd
      : utcMsToParts(startMs + DEFAULT_DURATION_MS)

  const defaultLocation = SZU_BRAND.campusLocationDefault || BRAND_LABEL
  const title = String(activity.title || '班级活动').trim() || '班级活动'
  const location = String(activity.location || defaultLocation).trim() || defaultLocation
  const organizerName =
    String(activity.organizer_name || activity.organizer || BRAND_LABEL)
      .replace(/["\r\n]/g, '')
      .trim() || BRAND_LABEL
  const startStamp = formatIcsLocal(startParts)
  const rawId = activity.activity_id ?? activity.id
  const idPart = rawId !== undefined && rawId !== null && rawId !== '' ? rawId : `event-${index + 1}`

  return [
    'BEGIN:VEVENT',
    `UID:activity-${idPart}-${startStamp}@ai.szu.edu.cn`,
    `DTSTAMP:${dtStamp}`,
    `DTSTART;TZID=${TIMEZONE}:${startStamp}`,
    `DTEND;TZID=${TIMEZONE}:${formatIcsLocal(endParts)}`,
    `SUMMARY:${escapeIcsText(title)}`,
    `LOCATION:${escapeIcsText(location)}`,
    `ORGANIZER;CN="${organizerName}":mailto:ai-ieee@szu.edu.cn`,
    `DESCRIPTION:${escapeIcsText(buildDescription(activity))}`,
    'STATUS:CONFIRMED',
    'END:VEVENT',
  ]
}

function buildCalendarWrapper(calName, eventLines) {
  const rawLines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    `PRODID:-//${BRAND_LABEL}//班级活动日历//ZH`,
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    `X-WR-CALNAME:${escapeIcsText(calName)}`,
    `X-WR-TIMEZONE:${TIMEZONE}`,
    'BEGIN:VTIMEZONE',
    `TZID:${TIMEZONE}`,
    'BEGIN:STANDARD',
    'DTSTART:19700101T000000',
    'TZOFFSETFROM:+0800',
    'TZOFFSETTO:+0800',
    'TZNAME:CST',
    'END:STANDARD',
    'END:VTIMEZONE',
    ...eventLines,
    'END:VCALENDAR',
  ]
  return `${rawLines.map(foldIcsLine).join('\r\n')}\r\n`
}

function triggerIcsDownload(icsContent, filename) {
  const blob = new Blob([icsContent], { type: 'text/calendar;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.rel = 'noopener'
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function buildActivityIcs(activity) {
  if (!activity || typeof activity !== 'object') {
    throw new Error('缺少活动信息，无法生成日历文件')
  }
  const dtStamp = formatIcsUtc(new Date())
  return buildCalendarWrapper(`${BRAND_LABEL}活动`, buildVEventLines(activity, dtStamp, 0))
}

export function buildBatchActivitiesIcs(activities, className = 'IEEE荣誉班') {
  const list = Array.isArray(activities) ? activities.filter((act) => !isCancelledActivity(act)) : []
  if (list.length === 0) return ''
  const safeClassName = String(className || 'IEEE荣誉班').trim() || 'IEEE荣誉班'
  const dtStamp = formatIcsUtc(new Date())
  const eventLines = list.flatMap((act, idx) => buildVEventLines(act, dtStamp, idx))
  return buildCalendarWrapper(`${safeClassName} · 班级活动日程`, eventLines)
}

export function downloadActivityIcs(activity) {
  if (!activity || typeof activity !== 'object') {
    return { ok: false, filename: '', error: '缺少活动信息' }
  }
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return { ok: false, filename: '', error: '当前环境不支持文件下载' }
  }
  const filename = sanitizeFileName(activity.title)
  triggerIcsDownload(buildActivityIcs(activity), filename)
  return { ok: true, filename }
}

export function downloadBatchActivitiesIcs(activities, className = 'IEEE荣誉班') {
  const list = Array.isArray(activities) ? activities.filter((act) => !isCancelledActivity(act)) : []
  if (list.length === 0) {
    return { ok: false, count: 0, filename: '', error: '暂无可导出的有效活动日程' }
  }
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return { ok: false, count: list.length, filename: '', error: '当前环境不支持文件下载' }
  }
  const safeClassName = String(className || 'IEEE荣誉班').trim() || 'IEEE荣誉班'
  const filename = sanitizeFileName(`${safeClassName}-班级活动日程`)
  triggerIcsDownload(buildBatchActivitiesIcs(list, safeClassName), filename)
  return { ok: true, count: list.length, filename }
}

export default downloadActivityIcs
