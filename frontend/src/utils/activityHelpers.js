import { clampNumber } from './format'

/**
 * 计算活动当前活跃签到场次的实时剩余秒数。
 * @param {object | null | undefined} act 活动对象
 * @param {number} [nowTick=0] 已流逝秒数（来自页面倒计时 tick）
 * @returns {number} 剩余秒数（非负整数）
 */
export function getLiveRemainingSeconds(act, nowTick = 0) {
  const base = Number(act?.active_session_remaining_seconds ?? act?.active_session?.remaining_seconds)
  if (!Number.isFinite(base) || base <= 0) return 0
  const elapsed = Math.max(0, Math.floor(Number(nowTick) || 0))
  return Math.max(0, Math.floor(base) - elapsed)
}

/**
 * 计算活动报名名额填充率（0–100）。
 * @param {object | null | undefined} act 活动对象
 * @returns {number}
 */
export function getFillPercent(act) {
  const raw =
    act?.fill_rate_pct != null
      ? Number(act.fill_rate_pct)
      : Number(act?.max_participants) > 0
        ? (Number(act?.current_participants || 0) * 100) / Number(act.max_participants)
        : 0
  return clampNumber(raw, 0, 100, 0)
}

/**
 * 计算活动剩余可报名名额数（非负）。
 * @param {object | null | undefined} act 活动对象
 * @returns {number}
 */
export function getRemainingSlots(act) {
  const raw =
    act?.remaining_slots != null
      ? Number(act.remaining_slots)
      : Number(act?.max_participants || 0) - Number(act?.current_participants || 0)
  return clampNumber(raw, 0, Number.MAX_SAFE_INTEGER, 0)
}

/**
 * 统一解析活动状态徽章展示元信息。
 * @param {object | null | undefined} act 活动对象
 * @returns {{ label: string, tone: string, dot: boolean }}
 */
export function getActivityStatusInfo(act) {
  if (act?.active_session) return { label: '签到中', tone: 'jade', dot: true }
  const st = String(act?.activity_status || '').toUpperCase()
  if (st === 'OPEN') return { label: '可报名', tone: 'jade', dot: true }
  if (st === 'FULL') return { label: '已满员', tone: 'accent', dot: false }
  if (st === 'CANCELLED') return { label: '已取消', tone: 'muted', dot: false }
  return { label: '已结束', tone: 'muted', dot: false }
}

/**
 * 判断活动是否已结束或已取消。
 * @param {object | null | undefined} act 活动对象
 * @returns {boolean}
 */
export function isActivityClosed(act) {
  const st = String(act?.activity_status || '').toUpperCase()
  return st === 'ENDED' || st === 'CANCELLED'
}

/**
 * 判断当前用户是否已完成该活动签到核验。
 * @param {object | null | undefined} act 活动对象
 * @returns {boolean}
 */
export function isActivityCheckedIn(act) {
  if (act?.my_checked_in) return true
  const reg = String(act?.my_reg_status || '').toUpperCase()
  const activeAtt = String(act?.active_session?.my_attendance_status || '').toUpperCase()
  const latestAtt = String(act?.latest_session?.my_attendance_status || '').toUpperCase()
  return (
    reg === 'CHECKED_IN' ||
    activeAtt === 'PRESENT' ||
    activeAtt === 'LATE' ||
    latestAtt === 'PRESENT' ||
    latestAtt === 'LATE'
  )
}

/**
 * 判断当前用户是否已报名该活动。
 * @param {object | null | undefined} act 活动对象
 * @returns {boolean}
 */
export function isActivityRegistered(act) {
  return String(act?.my_reg_status || '').toUpperCase() === 'REGISTERED'
}
