// 班级群提醒文案生成工具（严格脱敏，绝不暴露同学个人手机号）
import { cleanBookTitle, copyToClipboard, formatDate, formatDateTime, formatMoney } from './format.js'

export { copyToClipboard as copyTextWithFallback }

const UNREGISTERED_DORM = '未登记宿舍'
const CANGHAI_DORM_ORDER = new Map([
  ['秋瑟', 0],
  ['冬筑', 1],
  ['春笛', 2],
  ['夏筝', 3],
])
const CANGHAI_DORM_RE =
  /^(?:沧海(?:社区|校区)?[\s\-·]*)?(秋瑟|冬筑|春笛|夏筝)(?:[楼栋斋]?)[\s\-·]*(.*)$/
const EMPTY_DORM_SET = new Set(['—', '-', '未填', '未填宿舍', '未登记', '未登记宿舍', '暂无', '无'])
const NATURAL_COLLATOR = new Intl.Collator('zh-Hans-CN', { numeric: true, sensitivity: 'base' })

function parseCanghaiDorm(label) {
  const match = String(label || '').match(CANGHAI_DORM_RE)
  if (!match) return { building: '', room: '' }
  return { building: match[1], room: String(match[2] || '').replace(/\s+/g, '') }
}

function normalizeDormLabel(raw) {
  if (raw === null || raw === undefined) return UNREGISTERED_DORM
  const cleaned = String(raw).replace(/\s+/g, ' ').trim()
  if (!cleaned || EMPTY_DORM_SET.has(cleaned)) return UNREGISTERED_DORM
  const { building, room } = parseCanghaiDorm(cleaned)
  return building ? (room ? `沧海社区${building} ${room}` : `沧海社区${building}`) : cleaned
}

function getStudentName(student) {
  return String(student?.real_name || student?.student_name || student?.name || '').trim() || '未知同学'
}

function getStudentNo(student) {
  return student?.student_no == null ? '' : String(student.student_no).trim()
}

function compareDormNames(a, b) {
  if (a === b) return 0
  if (a === UNREGISTERED_DORM) return 1
  if (b === UNREGISTERED_DORM) return -1

  const infoA = parseCanghaiDorm(a)
  const infoB = parseCanghaiDorm(b)
  const isCanghaiA = Boolean(infoA.building)
  const isCanghaiB = Boolean(infoB.building)

  if (isCanghaiA && isCanghaiB) {
    if (infoA.building !== infoB.building) {
      return CANGHAI_DORM_ORDER.get(infoA.building) - CANGHAI_DORM_ORDER.get(infoB.building)
    }
    return NATURAL_COLLATOR.compare(infoA.room || a, infoB.room || b)
  }
  if (isCanghaiA !== isCanghaiB) return isCanghaiA ? -1 : 1
  return NATURAL_COLLATOR.compare(a, b)
}

function compareStudentsInDorm(a, b) {
  const noA = getStudentNo(a)
  const noB = getStudentNo(b)
  if (noA && noB && noA !== noB) return NATURAL_COLLATOR.compare(noA, noB)
  if (noA !== noB) return noA ? -1 : 1
  return NATURAL_COLLATOR.compare(getStudentName(a), getStudentName(b))
}

export function groupStudentsByDorm(list) {
  if (!Array.isArray(list) || list.length === 0) return []

  const map = new Map()
  for (const item of list) {
    if (!item || typeof item !== 'object') continue
    const dorm = normalizeDormLabel(item.dorm_room)
    if (!map.has(dorm)) map.set(dorm, [])
    map.get(dorm).push(item)
  }

  return Array.from(map.entries())
    .sort(([dormA], [dormB]) => compareDormNames(dormA, dormB))
    .map(([dorm, rawStudents]) => {
      const students = [...rawStudents].sort(compareStudentsInDorm)
      const names = students.map(getStudentName)
      const { building, room } = parseCanghaiDorm(dorm)
      return { dorm, building, room, students, names }
    })
}

const formatDormLines = (groups) => groups.map((g) => `· ${g.dorm}：${g.names.join('、')}`)

export function buildNoticeReminderText({ notice = {}, unreadList = [] } = {}) {
  const safeList = Array.isArray(unreadList) ? unreadList : []
  const title = cleanBookTitle(notice?.title || '班级通知')
  const unreadCount = safeList.length

  const totalRaw = Number(notice?.totalTarget ?? notice?.total_target_count ?? 0)
  const readRaw = notice?.readCount ?? notice?.read_count
  let readCount =
    readRaw !== undefined && readRaw !== null ? Number(readRaw) : Math.max(0, totalRaw - unreadCount)
  let totalTarget = Math.max(unreadCount, totalRaw > 0 ? totalRaw : readCount + unreadCount)
  if (!Number.isFinite(readCount) || readCount < 0 || (totalTarget > 0 && readCount + unreadCount > totalTarget)) {
    readCount = Math.max(0, totalTarget - unreadCount)
  }

  const ratePct = totalTarget > 0 ? ((readCount * 100) / totalTarget).toFixed(1) : '100.0'

  if (unreadCount === 0) {
    return `各位同学好，《${title}》目前全班 ${readCount}/${totalTarget || readCount} 位同学都确认已读啦（100.0%），谢谢大家配合！`
  }

  const deadlineText = notice?.confirm_deadline ? formatDateTime(notice.confirm_deadline, '') : ''
  const deadlineMs = notice?.confirm_deadline
    ? new Date(String(notice.confirm_deadline).replace(' ', 'T')).getTime()
    : Number.NaN
  const isOverdue = Boolean(
    notice?.isOverdue ||
      Number(notice?.is_overdue) === 1 ||
      (!Number.isNaN(deadlineMs) && deadlineMs < Date.now()),
  )

  const lines = [
    `各位同学好，关于《${title}》还有以下 ${unreadCount} 位同学暂未点确认回执，麻烦看到后顺手进班级平台确认一下哈：`,
  ]
  if (deadlineText) {
    lines.push(
      isOverdue
        ? `截止时间：${deadlineText}（已经过截止时间啦，麻烦尽快补点一下）`
        : `截止时间：${deadlineText}`,
    )
  }
  lines.push(
    totalTarget > 0
      ? `目前进度：已确认 ${readCount}/${totalTarget} 人（${ratePct}%），还差 ${unreadCount} 位`
      : `目前还有 ${unreadCount} 位同学待确认`,
  )
  lines.push('', '按宿舍整理的名单（麻烦室友顺手提醒一下）：', ...formatDormLines(groupStudentsByDorm(safeList)), '', '谢谢大家配合！')

  return lines.join('\n')
}

export function buildFeeReminderText({ batch = {}, unpaidList = [], payChannel = '' } = {}) {
  const safeList = Array.isArray(unpaidList) ? unpaidList : []
  const batchTitle = cleanBookTitle(batch?.batch_title || '本学期班费')
  const unpaidCount = safeList.length
  const amountText = formatMoney(batch?.amount_per_student ?? 0)
  const channelText = String(payChannel || '').trim() || '支付宝班级小荷包'
  const dueDateText = batch?.due_date ? formatDate(batch.due_date, '') : ''

  const totalRaw = Number(batch?.total_target_count ?? batch?.total_students ?? 0)
  const paidRaw = batch?.paid_count
  const totalTarget = totalRaw > 0 ? totalRaw : Number(paidRaw || 0) + unpaidCount
  const paidCount = totalTarget > 0 ? Math.max(0, totalTarget - unpaidCount) : Number(paidRaw || 0)
  const ratePct = totalTarget > 0 ? ((paidCount * 100) / totalTarget).toFixed(1) : '100.0'

  if (unpaidCount === 0) {
    return `各位同学好，「${batchTitle}」全班 ${paidCount}/${totalTarget || paidCount} 位同学都已经交齐啦（100.0%），明细已记入班级账本，谢谢大家！`
  }

  const lines = [
    `各位同学好，「${batchTitle}」班费还有以下 ${unpaidCount} 位同学暂未缴费，麻烦看到后抽空转一下哈：`,
    `缴费标准：每人 ${amountText}`,
    `缴费方式：${channelText}`,
  ]
  if (dueDateText) lines.push(`截止日期：${dueDateText}`)
  lines.push(
    totalTarget > 0
      ? `目前进度：已缴 ${paidCount}/${totalTarget} 人（${ratePct}%），待缴 ${unpaidCount} 人`
      : `目前还有 ${unpaidCount} 位同学待缴`,
  )
  lines.push(
    '',
    '按宿舍整理的名单（麻烦室友顺手提醒一下）：',
    ...formatDormLines(groupStudentsByDorm(safeList)),
    '',
    '转完之后生活委员这边会核对并记入班级账本，有特殊情况随时私信我说一声，谢谢大家！',
  )

  return lines.join('\n')
}
