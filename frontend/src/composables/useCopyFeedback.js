import { computed, onBeforeUnmount, ref } from 'vue'
import { pushToast } from '../api/client'
import { copyToClipboard } from '../utils/format'

/**
 * 统一剪贴板复制反馈组合式函数
 * 支持单键（copied）与多键（copiedKey / isCopied）状态管理，
 * 自动维护复位定时器、无障碍播报文案（announcement）及组件卸载清理。
 */
export function useCopyFeedback(defaultOptions = {}) {
  const defaultDuration = Number(defaultOptions.duration) > 0 ? Number(defaultOptions.duration) : 1800
  const copiedKey = ref('')
  const announcement = ref('')
  const copied = computed(() => Boolean(copiedKey.value))

  let resetTimer = null
  let isUnmounted = false

  function reset() {
    if (resetTimer) {
      clearTimeout(resetTimer)
      resetTimer = null
    }
    copiedKey.value = ''
    announcement.value = ''
  }

  function isCopied(key = 'default') {
    return copiedKey.value === String(key)
  }

  async function copy(text, opts = {}) {
    const val = String(text ?? '').trim()
    if (!val) return false

    const ok = await copyToClipboard(val)
    if (isUnmounted) return false
    if (typeof opts.shouldCommit === 'function' && !opts.shouldCommit()) return false

    const key = opts.key != null && opts.key !== '' ? String(opts.key) : 'default'
    const duration = Number(opts.duration) > 0 ? Number(opts.duration) : defaultDuration

    if (ok) {
      if (resetTimer) clearTimeout(resetTimer)
      copiedKey.value = key
      announcement.value = opts.announcementText || ''
      resetTimer = setTimeout(() => {
        resetTimer = null
        copiedKey.value = ''
        announcement.value = ''
      }, duration)

      const toastOpt = opts.successToast !== undefined ? opts.successToast : defaultOptions.successToast
      if (toastOpt && typeof toastOpt === 'object') {
        pushToast({
          type: toastOpt.type || 'success',
          title: toastOpt.title || '已复制到剪贴板',
          message: toastOpt.message ?? val,
        })
      }
      return true
    }

    const errToastOpt = opts.errorToast !== undefined ? opts.errorToast : defaultOptions.errorToast
    if (errToastOpt !== false) {
      const cfg = typeof errToastOpt === 'object' ? errToastOpt : {}
      pushToast({
        type: cfg.type || 'warning',
        title: cfg.title || '复制失败',
        message: cfg.message || '未能自动复制，请手动选中复制',
      })
    }
    return false
  }

  onBeforeUnmount(() => {
    isUnmounted = true
    reset()
  })

  return {
    copied,
    copiedKey,
    announcement,
    isCopied,
    copy,
    reset,
  }
}
