import { reactive } from 'vue'
import { captureDbTrace, extractErrorMetadata, recordTriggerIntercept } from './telemetry.js'

export { toastQueue, pushToast, dismissToast, notifyApiError } from './toast.js'
export {
  dbTraceLogs,
  dbInspectorState,
  lastTriggerIntercept,
  openDbInspector,
  closeDbInspector,
  toggleDbInspector,
  clearDbTraceLogs,
  clearTriggerIntercept,
} from './telemetry.js'
export {
  formatMoney,
  formatMoneyCompact,
  formatCurrency,
  formatDate,
  formatDateTime,
  formatShortDate,
  cleanBookTitle,
  truncateText,
  extractErrorMessage,
} from '../utils/format.js'

const STORAGE_KEYS = {
  token: 'ieee202401_auth_token',
  user: 'ieee202401_auth_user',
  mode: 'ieee202401_auth_mode',
  sandbox: 'ieee202401_sandbox_actor',
  activeClass: 'ieee202401_active_class_id',
}

const ROLE_META = {
  committee: { roleName: '班委管理员', dbRole: 'db_role_committee', badgeClass: 'badge-role-committee' },
  student: { roleName: '荣誉班学生', dbRole: 'db_role_student', badgeClass: 'badge-role-student' },
  teacher: { roleName: '指导教师', dbRole: 'db_role_teacher', badgeClass: 'badge-role-teacher' },
}

const makePersona = (key, accountNo, name, title, role, description, aliases = []) => ({
  key,
  actor: key,
  accountNo,
  name,
  title,
  label: `${title} · ${name}`,
  role,
  aliases,
  ...ROLE_META[role],
  description,
})

export const DEMO_PERSONAS = reactive([
  makePersona(
    'committee_monitor',
    '2024401016',
    '顾景行',
    '班长',
    'committee',
    '统筹班级活动发布、签到结算、必读通知督办与规章公告',
    ['monitor', 'committee'],
  ),
  makePersona(
    'committee_finance',
    '2024012007',
    '沈嘉言',
    '生活委员',
    'committee',
    '负责班费管理收缴、专项预算编制与日常报销票据核验',
    ['life_committee', 'finance'],
  ),
  makePersona(
    'student_rep',
    '2024150065',
    '许明川',
    '学生',
    'student',
    '参与活动报名、现场签到、请假申请、通知回执与评优投票',
    ['student'],
  ),
  makePersona(
    'counselor',
    'T2024001',
    '陆承安',
    '辅导员',
    'teacher',
    '审批专项预算与报销单、批复学生请假、管理评优资格与跨年级班务',
    ['teacher'],
  ),
  makePersona(
    'head_teacher',
    'T2016001',
    '方致远',
    '总班主任',
    'teacher',
    '指导班级发展规划、终审经费预算与报销、批复请假与评优资格审查',
  ),
])

function createStore(getBackend) {
  const safeBackend = () => {
    try {
      return getBackend()
    } catch {
      return null
    }
  }
  return {
    get(key, fallback = '') {
      try {
        return safeBackend()?.getItem(key) || fallback
      } catch {
        return fallback
      }
    },
    getJson(key, fallback = null) {
      try {
        const raw = safeBackend()?.getItem(key)
        return raw ? JSON.parse(raw) : fallback
      } catch {
        return fallback
      }
    },
    set(key, value) {
      try {
        safeBackend()?.setItem(key, value)
      } catch {}
    },
    remove(key) {
      try {
        safeBackend()?.removeItem(key)
      } catch {}
    },
  }
}

const storage = createStore(() => (typeof localStorage !== 'undefined' ? localStorage : null))
const sessionStore = createStore(() => (typeof sessionStorage !== 'undefined' ? sessionStorage : null))

function normalizePositiveClassId(val, fallback = 1) {
  const num = Number(val)
  return Number.isFinite(num) && num > 0 ? Math.round(num) : fallback
}

const findDemoPersona = (q) =>
  DEMO_PERSONAS.find(
    (p) =>
      p.key === q ||
      p.actor === q ||
      p.accountNo === q ||
      (Array.isArray(p.aliases) && p.aliases.includes(q)),
  ) || null

function emitRoleChanged(detail) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('ieee:role-changed', { detail }))
  }
}

function readCleanSavedToken() {
  const raw = String(storage.get(STORAGE_KEYS.token, '') || '').trim()
  return !raw || raw === 'null' || raw === 'undefined' ? '' : raw
}

function isJwtExpiredLocally(token) {
  const parts = String(token || '').split('.')
  if (parts.length !== 3 || !parts[1] || typeof atob !== 'function') return false
  try {
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4)
    const jsonStr = decodeURIComponent(
      Array.from(atob(padded), (ch) => `%${ch.charCodeAt(0).toString(16).padStart(2, '0')}`).join(''),
    )
    const payload = JSON.parse(jsonStr)
    if (payload && typeof payload.exp === 'number' && Number.isFinite(payload.exp)) {
      return Date.now() >= payload.exp * 1000
    }
  } catch {
    return false
  }
  return false
}

export const authState = reactive({
  mode: 'guest',
  token: '',
  sandboxActor: '',
  user: null,
  activeClassId: 1,
  initialized: false,
  loggedOut: true,
})

function resetAuthToGuest() {
  authState.mode = 'guest'
  authState.token = ''
  authState.sandboxActor = ''
  authState.user = null
  authState.activeClassId = 1
  authState.initialized = true
  authState.loggedOut = true
}

// 仅在本地存在未过期 JWT 时恢复登录态；否则静默进入 guest 态确保欢迎门户零 401
export function initAuthSession() {
  const savedToken = readCleanSavedToken()
  const savedMode = String(storage.get(STORAGE_KEYS.mode, '') || '').trim()
  const hasSavedJwt =
    Boolean(savedToken) && (savedMode === 'jwt' || !savedMode) && !isJwtExpiredLocally(savedToken)

  if (!hasSavedJwt) {
    resetAuthToGuest()
    if (savedToken || (savedMode && savedMode !== 'guest')) {
      storage.remove(STORAGE_KEYS.token)
      storage.remove(STORAGE_KEYS.user)
      storage.remove(STORAGE_KEYS.sandbox)
      storage.set(STORAGE_KEYS.mode, 'guest')
    }
    return { authenticated: false, mode: 'guest', loggedOut: true }
  }

  const savedUser = storage.getJson(STORAGE_KEYS.user, null)
  const savedActiveClassId = normalizePositiveClassId(
    sessionStore.get(STORAGE_KEYS.activeClass, '') ||
      storage.get(STORAGE_KEYS.activeClass, '') ||
      savedUser?.active_class_id ||
      savedUser?.class_id,
    1,
  )

  authState.mode = 'jwt'
  authState.token = savedToken
  authState.sandboxActor = ''
  authState.user = savedUser
  authState.activeClassId = savedActiveClassId
  authState.initialized = true
  authState.loggedOut = false

  return { authenticated: true, mode: 'jwt', loggedOut: false }
}

initAuthSession()

export function isAuthenticated() {
  return (
    (authState.mode === 'jwt' && Boolean(authState.token)) ||
    (authState.mode === 'sandbox' && Boolean(authState.sandboxActor))
  )
}

export function getActivePersona() {
  if (authState.mode === 'guest') return null
  if (authState.mode === 'jwt' && authState.user) {
    const u = authState.user
    const uRoleLower = String(u.role || '').toLowerCase()
    const uAcc = u.account || u.account_no || u.username || ''
    const matched =
      DEMO_PERSONAS.find((p) => p.accountNo === uAcc && String(p.role).toLowerCase() === uRoleLower) ||
      DEMO_PERSONAS.find((p) => String(p.role).toLowerCase() === uRoleLower)
    const fallbackDbRole = ROLE_META[uRoleLower]?.dbRole || 'db_role_student'
    return {
      ...(matched || DEMO_PERSONAS[0]),
      name: u.name || u.real_name || matched?.name || '已登录用户',
      role: u.role || matched?.role || 'student',
      dbRole: u.db_role || matched?.dbRole || fallbackDbRole,
      accountNo: uAcc,
      label: `${u.duty || u.position_name || u.title || '实名认证'} · ${u.name || u.real_name || ''}`,
    }
  }
  if (authState.mode === 'sandbox' && authState.sandboxActor) {
    return findDemoPersona(authState.sandboxActor) || DEMO_PERSONAS[0]
  }
  return null
}

export function switchSandboxRole(actorOrKey) {
  const target = findDemoPersona(actorOrKey)
  const resolvedActor = target ? target.actor : String(actorOrKey || 'committee_monitor')
  authState.mode = 'sandbox'
  authState.sandboxActor = resolvedActor
  authState.initialized = true
  authState.loggedOut = false
  storage.set(STORAGE_KEYS.mode, 'sandbox')
  storage.set(STORAGE_KEYS.sandbox, resolvedActor)

  const persona = target || getActivePersona()
  emitRoleChanged({ mode: 'sandbox', actor: resolvedActor, persona })
  return persona
}

export function setAuthSession({ token, user }) {
  const initialClassId = normalizePositiveClassId(user?.active_class_id || user?.class_id, 1)
  authState.mode = 'jwt'
  authState.token = token || ''
  authState.user = user || null
  authState.sandboxActor = ''
  authState.activeClassId = initialClassId
  authState.initialized = true
  authState.loggedOut = !token

  storage.set(STORAGE_KEYS.mode, 'jwt')
  storage.remove(STORAGE_KEYS.sandbox)
  sessionStore.set(STORAGE_KEYS.activeClass, String(initialClassId))
  storage.set(STORAGE_KEYS.activeClass, String(initialClassId))
  if (token) storage.set(STORAGE_KEYS.token, token)
  else storage.remove(STORAGE_KEYS.token)
  if (user) storage.set(STORAGE_KEYS.user, JSON.stringify(user))
  else storage.remove(STORAGE_KEYS.user)

  emitRoleChanged({
    mode: 'jwt',
    classId: initialClassId,
    user,
    persona: getActivePersona(),
  })
}

export function setActiveClassContext(classId) {
  const cid = normalizePositiveClassId(classId, authState.activeClassId || 1)
  authState.activeClassId = cid
  sessionStore.set(STORAGE_KEYS.activeClass, String(cid))
  storage.set(STORAGE_KEYS.activeClass, String(cid))

  if (authState.user && typeof authState.user === 'object') {
    authState.user = { ...authState.user, active_class_id: cid, class_id: cid }
    storage.set(STORAGE_KEYS.user, JSON.stringify(authState.user))
  }

  emitRoleChanged({
    mode: authState.mode,
    classId: cid,
    user: authState.user,
    persona: getActivePersona(),
  })
  return cid
}

export function logoutSession() {
  resetAuthToGuest()
  storage.remove(STORAGE_KEYS.token)
  storage.remove(STORAGE_KEYS.user)
  storage.remove(STORAGE_KEYS.sandbox)
  storage.remove(STORAGE_KEYS.activeClass)
  sessionStore.remove(STORAGE_KEYS.activeClass)
  storage.set(STORAGE_KEYS.mode, 'guest')
  emitRoleChanged({ mode: 'guest', user: null, persona: null })
}

export function clearAuthSession(fallbackSandboxKey = 'committee_monitor') {
  authState.token = ''
  authState.user = null
  storage.remove(STORAGE_KEYS.token)
  storage.remove(STORAGE_KEYS.user)
  return switchSandboxRole(fallbackSandboxKey)
}

export function syncSandboxPersonas(serverPersonas = []) {
  if (!Array.isArray(serverPersonas)) return
  for (const item of serverPersonas) {
    const acc = item.account || item.account_no
    const keyOrRoleKey = item.role_key || item.key
    const target = DEMO_PERSONAS.find(
      (p) =>
        p.key === keyOrRoleKey ||
        (Array.isArray(p.aliases) && p.aliases.includes(keyOrRoleKey)) ||
        p.name === item.name ||
        (acc && p.accountNo === acc),
    )
    if (target) {
      if (item.actor) target.actor = item.actor
      if (acc) target.accountNo = acc
      if (item.name) target.name = item.name
      if (item.db_role) target.dbRole = item.db_role
      if (item.title || item.duty) target.title = item.title || item.duty
      target.label = `${target.title} · ${target.name}`
    }
  }
}

export class ApiClientError extends Error {
  constructor(opts = {}) {
    const {
      message,
      status = 500,
      code = 'API_ERROR',
      triggerBlocked = false,
      sqlState = null,
      triggerName = null,
      rawSqlError = null,
      data = null,
      traceLogId = null,
      requestId = null,
      retryAfter = null,
    } = opts
    super(message || '请求处理失败')
    this.name = 'ApiClientError'
    this.status = status
    this.code = code
    this.triggerBlocked = Boolean(triggerBlocked)
    this.trigger_blocked = this.triggerBlocked
    this.sqlState = sqlState || (triggerBlocked ? '45000' : null)
    this.sqlstate = this.sqlState
    this.triggerName = triggerName || null
    this.trigger_name = this.triggerName
    this.rawSqlError = rawSqlError || null
    this.data = data
    this.traceLogId = traceLogId
    this.requestId = requestId || null
    if (Number.isFinite(Number(retryAfter)) && Number(retryAfter) > 0) {
      this.retryAfter = Math.ceil(Number(retryAfter))
    }
  }
}

const DEFAULT_REQUEST_TIMEOUT_MS = 20000
const GET_RETRY_DELAY_MS = 350
const GET_MAX_RETRIES = 1
const RETRYABLE_GATEWAY_STATUSES = new Set([502, 503, 504])
const API_NETWORK_ISSUE_EVENT = 'szu:api-network-issue'
const API_RECOVERED_EVENT = 'szu:api-recovered'

function emitApiNetworkIssue(detail) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(API_NETWORK_ISSUE_EVENT, { detail }))
  }
}

function emitApiRecovered(detail = {}) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(API_RECOVERED_EVENT, { detail }))
  }
}

function resolveTimeoutMs(raw) {
  if (raw === 0) return 0
  if (raw === undefined || raw === null) return DEFAULT_REQUEST_TIMEOUT_MS
  const parsed = Number(raw)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : DEFAULT_REQUEST_TIMEOUT_MS
}

function extractRequestId(headers) {
  if (!headers || typeof headers.get !== 'function') return null
  const val = headers.get('X-Request-Id') || headers.get('x-request-id') || ''
  const trimmed = String(val).trim()
  return trimmed || null
}

function parseRetryAfterSeconds(headerVal) {
  if (headerVal === null || headerVal === undefined) return null
  const raw = String(headerVal).trim()
  if (!raw) return null
  const numeric = Number(raw)
  if (Number.isFinite(numeric) && numeric > 0) return Math.ceil(numeric)
  const parsedDate = Date.parse(raw)
  if (Number.isFinite(parsedDate)) {
    const diffSec = Math.ceil((parsedDate - Date.now()) / 1000)
    return diffSec > 0 ? diffSec : null
  }
  return null
}

function createAbortError(originalError) {
  const err = new ApiClientError({
    message: '请求已取消',
    status: 0,
    code: 'REQUEST_ABORTED',
    data: {
      originalError: String(originalError || 'AbortError'),
      aborted: true,
    },
  })
  err.name = 'AbortError'
  return err
}

function waitWithAbort(delayMs, externalSignal) {
  return new Promise((resolve, reject) => {
    if (externalSignal?.aborted) {
      reject(createAbortError(externalSignal.reason || 'AbortError'))
      return
    }
    let timerId = null
    const onAbort = () => {
      if (timerId !== null) clearTimeout(timerId)
      reject(createAbortError(externalSignal?.reason || 'AbortError'))
    }
    if (externalSignal && typeof externalSignal.addEventListener === 'function') {
      externalSignal.addEventListener('abort', onAbort, { once: true })
    }
    timerId = setTimeout(() => {
      if (externalSignal && typeof externalSignal.removeEventListener === 'function') {
        externalSignal.removeEventListener('abort', onAbort)
      }
      resolve()
    }, delayMs)
  })
}

async function fetchWithTimeout(url, fetchInit, timeoutMs, externalSignal) {
  if (externalSignal?.aborted) {
    throw { kind: 'external-abort', error: externalSignal.reason || new DOMException('Aborted', 'AbortError') }
  }

  const canAbort = typeof AbortController !== 'undefined'
  const controller = canAbort ? new AbortController() : null
  let timedOut = false
  let timeoutId = null

  const onExternalAbort = () => {
    controller?.abort(externalSignal?.reason)
  }

  if (controller && externalSignal && typeof externalSignal.addEventListener === 'function') {
    externalSignal.addEventListener('abort', onExternalAbort, { once: true })
  }

  if (controller && timeoutMs > 0) {
    timeoutId = setTimeout(() => {
      timedOut = true
      controller.abort()
    }, timeoutMs)
  }

  try {
    return await fetch(url, {
      ...fetchInit,
      ...(controller ? { signal: controller.signal } : externalSignal ? { signal: externalSignal } : {}),
    })
  } catch (err) {
    if (timedOut) {
      throw { kind: 'timeout', error: err }
    }
    if (externalSignal?.aborted || err?.name === 'AbortError') {
      throw { kind: 'external-abort', error: err }
    }
    throw { kind: 'network', error: err }
  } finally {
    if (timeoutId !== null) clearTimeout(timeoutId)
    if (controller && externalSignal && typeof externalSignal.removeEventListener === 'function') {
      externalSignal.removeEventListener('abort', onExternalAbort)
    }
  }
}

function translateServerErrorMessage(status, rawMessage) {
  const clean = String(rawMessage || '').trim()
  const looksGenericOrHtml =
    !clean ||
    /<[a-z][\s\S]*>/i.test(clean) ||
    /^请求失败\s*\(HTTP\s*\d+\)$/i.test(clean) ||
    /^(Bad Gateway|Service Unavailable|Gateway Timeout|Internal Server Error)$/i.test(clean)

  if (!looksGenericOrHtml) return clean
  if (status === 502) return '服务网关暂时不可达，请稍后重试'
  if (status === 503) return '服务正在维护或访问量较高，请稍后重试'
  if (status === 504) return '服务响应超时，请稍后重试'
  return '服务暂时出现异常，请稍后重试'
}

function buildRequestUrl(endpoint, params) {
  let cleanPath = String(endpoint || '').trim()
  if (!/^https?:\/\//i.test(cleanPath)) {
    if (!cleanPath.startsWith('/')) cleanPath = `/${cleanPath}`
    if (!cleanPath.startsWith('/api/') && cleanPath !== '/api') cleanPath = `/api${cleanPath}`
  }

  if (params && typeof params === 'object') {
    const searchParams = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') searchParams.append(k, String(v))
    })
    const qs = searchParams.toString()
    if (qs) cleanPath += (cleanPath.includes('?') ? '&' : '?') + qs
  }
  return cleanPath
}

function buildRequestHeaders(customHeaders, activePersona) {
  const headers = new Headers({ Accept: 'application/json', ...customHeaders })
  if (authState.mode === 'guest') return headers

  if (authState.activeClassId && !headers.has('X-Class-Id')) {
    headers.set('X-Class-Id', String(authState.activeClassId))
  }
  if (authState.mode === 'jwt' && authState.token) {
    headers.set('Authorization', `Bearer ${authState.token}`)
  } else if (authState.mode === 'sandbox' && authState.sandboxActor) {
    headers.set('X-Demo-Actor', authState.sandboxActor)
    if (activePersona?.accountNo) headers.set('X-Demo-Account', activePersona.accountNo)
    if (activePersona?.role) headers.set('X-Demo-Role', activePersona.role)
  } else if (authState.token) {
    headers.set('Authorization', `Bearer ${authState.token}`)
  }
  return headers
}

async function parseResponsePayload(response) {
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    try {
      return await response.json()
    } catch {
      return null
    }
  }
  const text = await response.text()
  try {
    return text ? JSON.parse(text) : null
  } catch {
    return text ? { message: text } : null
  }
}

const PUBLIC_GUEST_PATH_PREFIXES = [
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/demo-accounts',
  '/api/health',
  '/api/chronicle/verify',
]

function isPublicGuestEndpoint(url) {
  let path = String(url || '').trim()
  if (/^https?:\/\//i.test(path)) {
    try {
      path = new URL(path).pathname
    } catch {
      return false
    }
  }
  const cleanPath = path.split('?')[0].split('#')[0]
  return PUBLIC_GUEST_PATH_PREFIXES.some(
    (prefix) => cleanPath === prefix || cleanPath.startsWith(`${prefix}/`),
  )
}

export async function apiClient(endpoint, options = {}) {
  const {
    method = 'GET',
    params = null,
    body = undefined,
    headers: customHeaders = {},
    silentTriggerBanner = false,
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
    noRetry = false,
    signal: externalSignal = undefined,
    ...restOptions
  } = options

  const normalizedMethod = String(method || 'GET').toUpperCase()
  const url = buildRequestUrl(endpoint, params)
  const activePersona = getActivePersona()
  const headers = buildRequestHeaders(customHeaders, activePersona)

  // 未登录访客态不向受保护接口发网络请求，保证零 401 噪音
  const hasAuthHeader = headers.has('Authorization') || headers.has('X-Demo-Actor')
  if (!isAuthenticated() && !hasAuthHeader && !isPublicGuestEndpoint(url)) {
    throw new ApiClientError({
      message: '未登录访客态，请先完成身份认证',
      status: 401,
      code: 'UNAUTHENTICATED',
      data: { detail: '未登录访客态，请先完成身份认证' },
    })
  }

  let fetchBody = body
  if (
    body !== undefined &&
    body !== null &&
    !(body instanceof FormData) &&
    !(body instanceof URLSearchParams) &&
    typeof body !== 'string'
  ) {
    if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
    fetchBody = JSON.stringify(body)
  }

  const effectiveTimeoutMs = resolveTimeoutMs(timeoutMs)
  const canRetryGet = normalizedMethod === 'GET' && noRetry !== true
  const maxRetries = canRetryGet ? GET_MAX_RETRIES : 0
  const fetchInit = {
    method: normalizedMethod,
    headers,
    body: fetchBody,
    ...restOptions,
  }

  const now = () => (typeof performance !== 'undefined' ? performance.now() : Date.now())
  const startMark = now()
  let response = null

  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    try {
      response = await fetchWithTimeout(url, fetchInit, effectiveTimeoutMs, externalSignal)
    } catch (failure) {
      if (failure?.kind === 'external-abort') {
        throw createAbortError(failure.error)
      }

      if (failure?.kind === 'timeout') {
        const timeoutMessage = '请求响应超时，请检查网络或稍后重试'
        emitApiNetworkIssue({
          message: timeoutMessage,
          requestId: null,
          status: 408,
          code: 'REQUEST_TIMEOUT',
          endpoint: url,
          method: normalizedMethod,
          timestamp: Date.now(),
        })
        throw new ApiClientError({
          message: timeoutMessage,
          status: 408,
          code: 'REQUEST_TIMEOUT',
          data: {
            originalError: String(failure.error || 'AbortError'),
            timeoutMs: effectiveTimeoutMs,
          },
        })
      }

      const rawErr = failure?.error ?? failure
      const isNetworkTypeError = rawErr instanceof TypeError || rawErr?.name === 'TypeError'
      if (canRetryGet && isNetworkTypeError && attempt < maxRetries) {
        await waitWithAbort(GET_RETRY_DELAY_MS, externalSignal)
        continue
      }

      const isOffline = typeof navigator !== 'undefined' && navigator.onLine === false
      const networkMessage = isOffline
        ? '当前网络已断开，请检查网络连接后重试'
        : '网络连接异常，请确认后端 FastAPI 服务 (127.0.0.1:8000) 已启动'
      emitApiNetworkIssue({
        message: networkMessage,
        requestId: null,
        status: 0,
        code: 'NETWORK_ERROR',
        endpoint: url,
        method: normalizedMethod,
        timestamp: Date.now(),
      })
      throw new ApiClientError({
        message: networkMessage,
        status: 0,
        code: 'NETWORK_ERROR',
        data: { originalError: String(rawErr) },
      })
    }

    // 仅幂等 GET 在临时网关故障（502/503/504）时退避重试 1 次
    if (canRetryGet && RETRYABLE_GATEWAY_STATUSES.has(response.status) && attempt < maxRetries) {
      try {
        response.body?.cancel?.().catch?.(() => {})
      } catch {}
      await waitWithAbort(GET_RETRY_DELAY_MS, externalSignal)
      continue
    }

    break
  }

  const clientDurationMs = Math.max(0.1, now() - startMark)
  const requestId = extractRequestId(response.headers)
  const payload = await parseResponsePayload(response)
  const traceContext = {
    method: normalizedMethod,
    url,
    status: response.status,
    clientDurationMs,
    payload,
    headers: response.headers,
    persona: activePersona,
  }

  if (!response.ok) {
    const errMeta = extractErrorMetadata(response.status, payload, url, normalizedMethod)
    const traceLogId = captureDbTrace({ ...traceContext, triggerMeta: errMeta })

    // HTTP 429 限流解析 Retry-After 生成友好中文提示，绝不触发自动登出
    if (response.status === 429) {
      const rawServerMessage =
        (typeof payload?.detail === 'string' && payload.detail.trim()) ||
        (typeof payload?.message === 'string' && payload.message.trim()) ||
        ''
      const retryAfterSec = parseRetryAfterSeconds(response.headers?.get?.('Retry-After'))
      const hasChineseText = /[\u4e00-\u9fa5]/.test(rawServerMessage)
      let rateLimitMessage
      if (rawServerMessage && hasChineseText) {
        rateLimitMessage =
          retryAfterSec && !/\d+\s*秒/.test(rawServerMessage)
            ? `${rawServerMessage}，请于 ${retryAfterSec} 秒后重试`
            : rawServerMessage
      } else {
        rateLimitMessage = retryAfterSec
          ? `操作过于频繁，请于 ${retryAfterSec} 秒后重试`
          : '操作过于频繁，请稍后重试'
      }

      throw new ApiClientError({
        message: rateLimitMessage,
        status: 429,
        code: payload?.code || 'RATE_LIMITED',
        triggerBlocked: false,
        sqlState: null,
        triggerName: null,
        data: payload,
        traceLogId,
        requestId,
        retryAfter: retryAfterSec,
      })
    }

    if (errMeta.triggerBlocked && !silentTriggerBanner) {
      recordTriggerIntercept({
        endpoint: url,
        method: normalizedMethod,
        message: errMeta.message,
        sqlState: errMeta.sqlState,
        triggerName: errMeta.triggerName,
        traceLogId,
      })
    }

    if (response.status >= 500) {
      const serverMessage = translateServerErrorMessage(response.status, errMeta.message)
      emitApiNetworkIssue({
        message: serverMessage,
        requestId,
        status: response.status,
        code: errMeta.code,
        endpoint: url,
        method: normalizedMethod,
        timestamp: Date.now(),
      })
      throw new ApiClientError({
        ...errMeta,
        message: serverMessage,
        status: response.status,
        data: payload,
        traceLogId,
        requestId,
      })
    }

    throw new ApiClientError({
      ...errMeta,
      status: response.status,
      data: payload,
      traceLogId,
      requestId,
    })
  }

  emitApiRecovered({
    endpoint: url,
    method: normalizedMethod,
    requestId,
    timestamp: Date.now(),
  })
  captureDbTrace(traceContext)
  return payload
}

export const api = {
  request: apiClient,
  get(endpoint, paramsOrOptions = {}) {
    const isOptions =
      paramsOrOptions &&
      typeof paramsOrOptions === 'object' &&
      ('params' in paramsOrOptions ||
        'headers' in paramsOrOptions ||
        'signal' in paramsOrOptions ||
        'timeoutMs' in paramsOrOptions ||
        'noRetry' in paramsOrOptions ||
        'silentTriggerBanner' in paramsOrOptions)
    return isOptions
      ? apiClient(endpoint, { ...paramsOrOptions, method: 'GET' })
      : apiClient(endpoint, { method: 'GET', params: paramsOrOptions })
  },
  post: (endpoint, body = {}, options = {}) => apiClient(endpoint, { ...options, method: 'POST', body }),
  put: (endpoint, body = {}, options = {}) => apiClient(endpoint, { ...options, method: 'PUT', body }),
  patch: (endpoint, body = {}, options = {}) => apiClient(endpoint, { ...options, method: 'PATCH', body }),
  delete: (endpoint, options = {}) => apiClient(endpoint, { ...options, method: 'DELETE' }),
}

export function fetchMyMentees(options = {}) {
  return api.get('/dashboard/mentees', options)
}

export function fetchGradesSummary(options = {}) {
  return api.get('/dashboard/grades-summary', options)
}

export function fetchFollowupDigest(classId, options = {}) {
  const params = classId ? { ...(options?.params || {}), class_id: classId } : options?.params || {}
  const headers = classId
    ? { ...(options?.headers || {}), 'X-Class-Id': String(classId) }
    : options?.headers
  return api.get('/governance/followup-digest', {
    ...options,
    params,
    ...(headers ? { headers } : {}),
  })
}

// 活动候补队列、现场手动点名补录/纠偏、实时投屏大屏与延时
export function joinActivityWaitlist(activityId, queueNote = '') {
  const note = typeof queueNote === 'string' ? queueNote.trim() : ''
  return apiClient(`/api/activities/${activityId}/waitlist`, {
    method: 'POST',
    body: note ? { queue_note: note } : {},
  })
}

export function leaveActivityWaitlist(activityId) {
  return apiClient(`/api/activities/${activityId}/waitlist`, {
    method: 'DELETE',
  })
}

export function patchCheckinRecord(sessionId, studentId, payload = {}) {
  return apiClient(`/api/activities/sessions/${sessionId}/records/${studentId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export function getCheckinLiveBoard(sessionId) {
  return apiClient(`/api/activities/sessions/${sessionId}/live-board`, {
    method: 'GET',
  })
}

export function extendCheckinSession(sessionId, minutes = 15) {
  return apiClient(`/api/activities/sessions/${sessionId}/extend`, {
    method: 'PATCH',
    body: { minutes },
  })
}

// 请假待审撤回与返校销假（支持 return_note，默认 {} 向后兼容）
export function withdrawLeaveRequest(leaveId) {
  return apiClient(`/api/governance/leaves/${leaveId}`, {
    method: 'DELETE',
  })
}

export function reportBackLeave(leaveId, payload = {}) {
  return apiClient(`/api/governance/leaves/${leaveId}/report-back`, {
    method: 'POST',
    body: payload && typeof payload === 'object' ? payload : {},
  })
}

// 报销待审撤回与 OLAP 决算汇总
export function withdrawExpenseClaim(claimId) {
  return apiClient(`/api/finance/claims/${claimId}`, {
    method: 'DELETE',
  })
}

export function getFinanceOlapRollup(params = {}) {
  return apiClient('/api/finance/olap-rollup', {
    method: 'GET',
    params,
  })
}

// 学业导师约谈闭环
export function getMentorConsultations(params = {}) {
  return apiClient('/api/mentoring/consultations', {
    method: 'GET',
    params,
  })
}

export function getMentorCoverageSummary() {
  return apiClient('/api/mentoring/coverage-summary', {
    method: 'GET',
  })
}

export function createMentorConsultation(payload = {}) {
  return apiClient('/api/mentoring/consultations', {
    method: 'POST',
    body: payload,
  })
}

export function inviteMentorConsultation(payload = {}) {
  return apiClient('/api/mentoring/consultations/invite', {
    method: 'POST',
    body: payload,
  })
}

export function confirmMentorConsultation(id, payload = {}) {
  return apiClient(`/api/mentoring/consultations/${id}/confirm`, {
    method: 'PATCH',
    body: payload,
  })
}

export function completeMentorConsultation(id, payload = {}) {
  return apiClient(`/api/mentoring/consultations/${id}/complete`, {
    method: 'PATCH',
    body: payload,
  })
}

export function rateMentorConsultation(id, payload = {}) {
  return apiClient(`/api/mentoring/consultations/${id}/rate`, {
    method: 'PATCH',
    body: payload,
  })
}

export function cancelMentorConsultation(id, payload = {}) {
  return apiClient(`/api/mentoring/consultations/${id}/cancel`, {
    method: 'POST',
    body: payload,
  })
}

// 站内聚合待办中心
export function getAuthInbox() {
  return apiClient('/api/auth/inbox', {
    method: 'GET',
  })
}

export { apiClient as request, api as client }
export default api
