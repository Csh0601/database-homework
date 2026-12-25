import { onBeforeUnmount, onMounted } from 'vue'

export const DEFAULT_ALLOWED_MODULES = Object.freeze([
  'dashboard',
  'activities',
  'finance',
  'notices',
  'leaves',
  'voting',
  'announcements',
  'chronicle',
])

export const FILTER_PARAM_KEYS = Object.freeze(['status', 'q', 'overdue', 'tab', 'track'])

const MAX_URL_PARAM_LENGTH = 80
const UNSAFE_URL_PARAM_RE = /[\u0000-\u001F\u007F-\u009F<>"']/g

function resolveOption(val, fallback) {
  if (typeof val === 'function') return val()
  if (val && typeof val === 'object' && 'value' in val) return val.value
  return val === undefined ? fallback : val
}

function sanitizeTextParam(raw, maxLen = MAX_URL_PARAM_LENGTH) {
  if (raw === null || raw === undefined) return ''
  const limit = Math.min(Math.max(1, Number(maxLen) || MAX_URL_PARAM_LENGTH), MAX_URL_PARAM_LENGTH)
  const text = String(raw).replace(UNSAFE_URL_PARAM_RE, '').trim()
  if (!text) return ''
  return text.length > limit ? text.slice(0, limit) : text
}

function buildAllowedModuleSet(allowedModules) {
  const resolved = resolveOption(allowedModules, DEFAULT_ALLOWED_MODULES)
  if (resolved instanceof Set && resolved.size > 0) return resolved
  if (Array.isArray(resolved) && resolved.length > 0) {
    return new Set(resolved.map((item) => sanitizeTextParam(item, 32).toLowerCase()).filter(Boolean))
  }
  return new Set(DEFAULT_ALLOWED_MODULES)
}

function sanitizeModule(rawModule, allowedModules) {
  const allowed = buildAllowedModuleSet(allowedModules)
  const key = sanitizeTextParam(rawModule, 32).toLowerCase()
  if (key && allowed.has(key)) return key
  return allowed.has('dashboard') ? 'dashboard' : Array.from(allowed)[0] || 'dashboard'
}

function parsePositiveInt(raw, allowedIds = null) {
  const cleaned = sanitizeTextParam(raw, 16)
  if (!cleaned || !/^\d+$/.test(cleaned)) return null
  const num = Number(cleaned)
  if (!Number.isInteger(num) || num <= 0 || num > 999999) return null
  if (allowedIds) {
    const resolved = resolveOption(allowedIds, null)
    if (Array.isArray(resolved) && resolved.length > 0) {
      const validSet = new Set(resolved.map((v) => Number(v)).filter((n) => Number.isInteger(n) && n > 0))
      if (validSet.size > 0 && !validSet.has(num)) return null
    }
  }
  return num
}

function parseOverdueFlag(raw) {
  const norm = sanitizeTextParam(raw, 16).toLowerCase()
  if (!norm) return false
  return norm === '1' || norm === 'true' || norm === 'yes'
}

function commitSearchParams(params) {
  if (typeof window === 'undefined' || !window.history || typeof window.history.replaceState !== 'function') {
    return
  }
  const qs = params.toString()
  const nextUrl = `${window.location.pathname}${qs ? `?${qs}` : ''}${window.location.hash || ''}`
  const currentUrl = `${window.location.pathname}${window.location.search || ''}${window.location.hash || ''}`
  if (nextUrl !== currentUrl) {
    try {
      window.history.replaceState(window.history.state, '', nextUrl)
    } catch {
      // 忽略受限宿主环境下的 History 写入异常
    }
  }
}

/**
 * 读取当前 URL 查询参数，并按角色权限白名单做安全校验。
 */
export function readUrlParams(options = {}) {
  const isTeacher = Boolean(resolveOption(options.isTeacher, false))
  const allowedModules = options.allowedModules
  const allowedClassIds = options.allowedClassIds

  const emptyState = {
    module: sanitizeModule('dashboard', allowedModules),
    hasExplicitModule: false,
    class_id: null,
    status: '',
    q: '',
    overdue: false,
    tab: '',
    track: '',
    filters: {},
  }

  if (typeof window === 'undefined') return emptyState

  const params = new URLSearchParams(window.location.search || '')
  const rawModule = sanitizeTextParam(params.get('module'), 32)
  const moduleKey = sanitizeModule(rawModule, allowedModules)
  const hasExplicitModule = Boolean(rawModule)

  // 仅当 isTeacher === true 时才允许读取 class_id，非教师角色自动忽略防越权/混淆
  const classId = isTeacher ? parsePositiveInt(params.get('class_id'), allowedClassIds) : null

  const statusVal = sanitizeTextParam(params.get('status'), 32).toUpperCase()
  const qVal = sanitizeTextParam(params.get('q'), MAX_URL_PARAM_LENGTH)
  const overdueVal = parseOverdueFlag(params.get('overdue'))
  const tabVal = sanitizeTextParam(params.get('tab'), 32)
  const trackVal = sanitizeTextParam(params.get('track'), 32).toUpperCase()

  const filters = {}
  if (statusVal) filters.status = statusVal
  if (qVal) {
    filters.q = qVal
    filters.search = qVal
  }
  if (overdueVal) {
    filters.overdue = true
    filters.overdueOnly = true
    filters.overdue_only = true
  }
  if (tabVal) filters.tab = tabVal
  if (trackVal) filters.track = trackVal

  return {
    module: moduleKey,
    hasExplicitModule,
    class_id: classId,
    status: statusVal,
    q: qVal,
    overdue: overdueVal,
    tab: tabVal,
    track: trackVal,
    filters,
  }
}

/**
 * 以 replaceState 无刷新方式增量同步 URL 参数。
 * 支持 module / class_id（仅教师）/ status / q / overdue / tab / track。
 */
export function syncUrlParams(patch = {}, options = {}) {
  if (typeof window === 'undefined') return

  const hasExplicitTeacherOpt = options && typeof options === 'object' && 'isTeacher' in options && options.isTeacher !== undefined
  const isTeacher = Boolean(resolveOption(options.isTeacher, false))
  const allowedModules = options.allowedModules
  const allowedClassIds = options.allowedClassIds
  const params = new URLSearchParams(window.location.search || '')
  const prevModule = sanitizeModule(params.get('module'), allowedModules)

  // 非教师角色自动清理 URL 中可能残留的 class_id，杜绝越权/混淆
  // 若子视图仅同步筛选参数且未传入 isTeacher 选项，保留既有教师 class_id
  if (!isTeacher && (hasExplicitTeacherOpt || (patch && typeof patch === 'object' && 'class_id' in patch))) {
    params.delete('class_id')
  }

  if (patch && typeof patch === 'object') {
    if ('module' in patch) {
      if (patch.module === null || patch.module === undefined || patch.module === '') {
        params.delete('module')
        if (!('track' in patch)) params.delete('track')
      } else {
        const safeMod = sanitizeModule(patch.module, allowedModules)
        if (safeMod === 'dashboard') {
          params.delete('module')
        } else {
          params.set('module', safeMod)
        }
        if (!('track' in patch) && (safeMod !== prevModule || safeMod === 'dashboard')) {
          params.delete('track')
        }
      }
    }

    if (isTeacher && 'class_id' in patch) {
      const parsedCid = parsePositiveInt(patch.class_id, allowedClassIds)
      if (parsedCid) {
        params.set('class_id', String(parsedCid))
      } else {
        params.delete('class_id')
      }
    }

    if ('status' in patch) {
      const val = sanitizeTextParam(patch.status, 32).toUpperCase()
      if (!val || val === 'ALL') params.delete('status')
      else params.set('status', val)
    }

    if ('q' in patch) {
      const val = sanitizeTextParam(patch.q, MAX_URL_PARAM_LENGTH)
      if (!val) params.delete('q')
      else params.set('q', val)
    }

    if ('overdue' in patch) {
      const flag = typeof patch.overdue === 'boolean' ? patch.overdue : parseOverdueFlag(patch.overdue)
      if (flag) params.set('overdue', '1')
      else params.delete('overdue')
    }

    if ('tab' in patch) {
      const val = sanitizeTextParam(patch.tab, 32)
      if (!val) params.delete('tab')
      else params.set('tab', val)
    }

    if ('track' in patch) {
      const val = sanitizeTextParam(patch.track, 32).toUpperCase()
      if (!val || val === 'ALL') params.delete('track')
      else params.set('track', val)
    }
  }

  commitSearchParams(params)
}

/**
 * 清理当前模块级筛选参数（status / q / overdue / tab / track），
 * 可选在退出登录时一并清理 module 与 class_id。
 */
export function clearModuleUrlParams(options = {}) {
  if (typeof window === 'undefined') return
  const params = new URLSearchParams(window.location.search || '')
  for (const key of FILTER_PARAM_KEYS) {
    params.delete(key)
  }
  if (options.includeModule) {
    params.delete('module')
  }
  if (options.includeClassId) {
    params.delete('class_id')
  }
  commitSearchParams(params)
}

/**
 * 组合式 URL 状态同步钩子，封装 readUrlParams / syncUrlParams / clearModuleUrlParams 及 popstate 监听。
 */
export function useUrlState(options = {}) {
  const read = (overrideOpts = {}) => readUrlParams({ ...options, ...overrideOpts })
  const sync = (patch = {}, overrideOpts = {}) => syncUrlParams(patch, { ...options, ...overrideOpts })
  const clear = (overrideOpts = {}) => clearModuleUrlParams({ ...options, ...overrideOpts })

  let listening = false
  const handlePopState = () => {
    if (typeof options.onPopState === 'function') {
      options.onPopState(read())
    }
  }

  onMounted(() => {
    if (typeof window !== 'undefined' && typeof options.onPopState === 'function') {
      window.addEventListener('popstate', handlePopState)
      listening = true
    }
  })

  onBeforeUnmount(() => {
    if (listening && typeof window !== 'undefined') {
      window.removeEventListener('popstate', handlePopState)
      listening = false
    }
  })

  return {
    readUrlParams: read,
    syncUrlParams: sync,
    clearModuleUrlParams: clear,
  }
}

export default useUrlState
