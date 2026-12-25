import { reactive } from 'vue'
import { extractErrorMessage } from '../utils/format.js'

export const toastQueue = reactive([])

let toastSeq = 1
const toastTimers = new Map()

export function pushToast({ type = 'info', title = '', message = '', duration = 3600 } = {}) {
  const id = `toast_${Date.now()}_${toastSeq++}`
  toastQueue.push({ id, type, title, message, duration })
  if (duration > 0 && typeof window !== 'undefined') {
    const timerId = window.setTimeout(() => {
      toastTimers.delete(id)
      dismissToast(id)
    }, duration)
    toastTimers.set(id, timerId)
  }
  return id
}

export function dismissToast(id) {
  const timerId = toastTimers.get(id)
  if (timerId !== undefined) {
    if (typeof window !== 'undefined') window.clearTimeout(timerId)
    toastTimers.delete(id)
  }
  const idx = toastQueue.findIndex((t) => t.id === id)
  if (idx !== -1) toastQueue.splice(idx, 1)
}

// SQLSTATE 45000 触发器拦截由全局弹窗接管，extractErrorMessage 返回 null 时静默跳过
export function notifyApiError(err, title = '操作失败', fallbackMsg = '操作失败，请稍后重试') {
  const message = extractErrorMessage(err, fallbackMsg)
  if (message === null) return null
  return pushToast({ type: 'error', title, message })
}
