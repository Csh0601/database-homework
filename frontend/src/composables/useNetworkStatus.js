import { getCurrentInstance, getCurrentScope, onBeforeUnmount, onScopeDispose, ref } from 'vue'

export const API_NETWORK_ISSUE_EVENT = 'szu:api-network-issue'
export const API_RECOVERED_EVENT = 'szu:api-recovered'

const DEFAULT_OFFLINE_MESSAGE = '当前网络已断开，待连接恢复后将自动同步'
const DEFAULT_SERVER_ISSUE_MESSAGE = '服务连接出现临时异常，请稍后重试'

function readInitialOnlineState() {
  if (typeof navigator !== 'undefined' && typeof navigator.onLine === 'boolean') {
    return navigator.onLine
  }
  return true
}

/**
 * 全局网络连通性与服务端可用性监控组合式函数
 *
 * - 监听浏览器原生 `online` / `offline` 事件
 * - 监听 `api/client.js` 派发的 `szu:api-network-issue` / `szu:api-recovered` 自定义事件
 * - 组件卸载或作用域销毁时自动清理全部事件监听
 */
export function useNetworkStatus() {
  const isOnline = ref(readInitialOnlineState())
  const hasServerIssue = ref(false)
  const lastRequestId = ref('')
  const lastIssueMessage = ref('')
  const lastIssueStatus = ref(null)

  let disposed = false

  function dismissIssue() {
    hasServerIssue.value = false
    lastRequestId.value = ''
    lastIssueMessage.value = ''
    lastIssueStatus.value = null
  }

  function handleOnline() {
    isOnline.value = true
    // 若先前问题是本地断网/超时导致的，联网后立即复位，避免残留过时告警
    if (lastIssueStatus.value === 0 || lastIssueStatus.value === 408) {
      dismissIssue()
    } else if (!hasServerIssue.value) {
      lastIssueMessage.value = ''
    }
  }

  function handleOffline() {
    isOnline.value = false
    if (!hasServerIssue.value) {
      lastIssueMessage.value = DEFAULT_OFFLINE_MESSAGE
      lastIssueStatus.value = 0
    }
  }

  function handleApiNetworkIssue(event) {
    const detail = event?.detail && typeof event.detail === 'object' ? event.detail : {}
    const status = Number.isFinite(Number(detail.status)) ? Number(detail.status) : null

    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      isOnline.value = false
    }

    hasServerIssue.value = true
    lastIssueStatus.value = status
    lastRequestId.value = typeof detail.requestId === 'string' ? detail.requestId.trim() : ''
    lastIssueMessage.value =
      (typeof detail.message === 'string' && detail.message.trim()) ||
      (!isOnline.value ? DEFAULT_OFFLINE_MESSAGE : DEFAULT_SERVER_ISSUE_MESSAGE)
  }

  function handleApiRecovered() {
    isOnline.value = readInitialOnlineState()
    if (hasServerIssue.value || lastIssueMessage.value || lastRequestId.value) {
      dismissIssue()
    }
  }

  if (typeof window !== 'undefined') {
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    window.addEventListener(API_NETWORK_ISSUE_EVENT, handleApiNetworkIssue)
    window.addEventListener(API_RECOVERED_EVENT, handleApiRecovered)
  }

  function cleanup() {
    if (disposed) return
    disposed = true
    if (typeof window !== 'undefined') {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      window.removeEventListener(API_NETWORK_ISSUE_EVENT, handleApiNetworkIssue)
      window.removeEventListener(API_RECOVERED_EVENT, handleApiRecovered)
    }
  }

  if (getCurrentInstance()) {
    onBeforeUnmount(cleanup)
  } else if (getCurrentScope()) {
    onScopeDispose(cleanup)
  }

  return {
    isOnline,
    hasServerIssue,
    lastRequestId,
    lastIssueMessage,
    lastIssueStatus,
    dismissIssue,
  }
}

export default useNetworkStatus
