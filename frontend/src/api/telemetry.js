import { reactive, ref } from 'vue'

const MAX_TRACE_LOGS = 120
const DEFAULT_TRIGGER_LABEL = 'MySQL BEFORE/AFTER Trigger'

export const dbTraceLogs = reactive([])

export const dbInspectorState = reactive({
  isOpen: false,
  activeLogId: null,
  hasUnreadTriggerAlert: false,
  totalRequests: 0,
  totalSqlCount: 0,
  viewHitCount: 0,
  procHitCount: 0,
  triggerBlockCount: 0,
  lastDurationMs: 0,
})

export const lastTriggerIntercept = ref(null)

let traceSeq = 1

export function openDbInspector(focusLogId = null) {
  dbInspectorState.isOpen = true
  dbInspectorState.hasUnreadTriggerAlert = false
  if (focusLogId) dbInspectorState.activeLogId = focusLogId
}

export function closeDbInspector() {
  dbInspectorState.isOpen = false
}

export function toggleDbInspector() {
  dbInspectorState.isOpen = !dbInspectorState.isOpen
  if (dbInspectorState.isOpen) dbInspectorState.hasUnreadTriggerAlert = false
}

export function clearDbTraceLogs() {
  dbTraceLogs.splice(0, dbTraceLogs.length)
  Object.assign(dbInspectorState, {
    totalRequests: 0,
    totalSqlCount: 0,
    viewHitCount: 0,
    procHitCount: 0,
    triggerBlockCount: 0,
    lastDurationMs: 0,
    activeLogId: null,
    hasUnreadTriggerAlert: false,
  })
}

export function clearTriggerIntercept() {
  lastTriggerIntercept.value = null
}

export function recordTriggerIntercept({
  endpoint,
  method,
  message,
  sqlState = '45000',
  triggerName = DEFAULT_TRIGGER_LABEL,
  traceLogId = null,
}) {
  const entry = {
    id: traceLogId || `trig_${Date.now()}`,
    timestamp: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
    endpoint,
    method: String(method || '').toUpperCase(),
    message,
    sqlState: sqlState || '45000',
    triggerName: triggerName || DEFAULT_TRIGGER_LABEL,
    traceLogId,
  }
  lastTriggerIntercept.value = entry
  return entry
}

export function inferKernelTriggerName({
  rawName = '',
  sql = '',
  error = '',
  endpoint = '',
  method = '',
}) {
  const candidate = String(rawName || '').trim()
  if (/^(trg_|tr_|uk_)[a-z0-9_]+$/i.test(candidate)) return candidate.toLowerCase()

  const hay = `${sql} ${error} ${endpoint}`
  const explicitMatch = hay.match(/\b(trg_[a-zA-Z0-9_]+|tr_[a-zA-Z0-9_]+|uk_[a-zA-Z0-9_]+)\b/i)
  if (explicitMatch) return explicitMatch[1].toLowerCase()

  if (/唯一约束|重复投|1062/.test(error) && /award_vote|vote/i.test(hay)) return 'uk_cand_voter'
  if (/重复报名/.test(error)) return 'sp_register_activity_safe'
  if (/退报/.test(error) || (/UPDATE\s+`?activity_registration/i.test(sql) && /CANCELLED/i.test(sql))) {
    return 'trg_before_activity_reg_update'
  }
  if (/sp_register_activity_safe|activity_registration/i.test(sql) || /名额|报名|超时/.test(error)) {
    return 'trg_before_activity_reg_insert'
  }
  if (/fund_transaction/i.test(sql) || /只追加|篡改|历史流水/.test(error)) {
    return String(method).toUpperCase() === 'DELETE' || /^\s*DELETE/i.test(sql)
      ? 'trg_before_fund_trans_delete'
      : 'trg_before_fund_trans_update'
  }
  if (/expense_claim/i.test(sql) || /预算|报销|账户余额/.test(error)) {
    return 'trg_before_expense_claim_approve'
  }
  if (/award_vote/i.test(sql) || /防刷票|选票上限|资格未审|非投票期/.test(error)) {
    return 'trg_before_award_vote_insert'
  }
  if (/sp_settle_activity_attendance/i.test(sql) || /重复结算/.test(error)) {
    return 'sp_settle_activity_attendance'
  }
  if (/sp_confirm_fee_payment/i.test(sql) || /重复入账|批次已归档/.test(error)) {
    return 'sp_confirm_fee_payment'
  }
  return candidate && candidate !== DEFAULT_TRIGGER_LABEL ? candidate : null
}

export function analyzeSqlStatement(item, endpoint = '', method = '') {
  const rawSql = typeof item === 'string' ? item : item?.sql || item?.statement || item?.query || ''
  const sql = String(rawSql).trim()

  const viewMatches = [...sql.matchAll(/\b(v_[a-zA-Z0-9_]+)\b/gi)].map((m) => m[1].toLowerCase())
  const procMatches = [
    ...[...sql.matchAll(/\bCALL\s+`?([a-zA-Z0-9_]+)`?/gi)].map((m) => m[1].toLowerCase()),
    ...[...sql.matchAll(/\b(sp_[a-zA-Z0-9_]+)\b/gi)].map((m) => m[1].toLowerCase()),
  ]
  const triggerMatches = [...sql.matchAll(/\b(trg_[a-zA-Z0-9_]+|uk_[a-zA-Z0-9_]+)\b/gi)].map((m) =>
    m[1].toLowerCase(),
  )

  if (item?.view) viewMatches.push(String(item.view).toLowerCase())
  if (item?.procedure) procMatches.push(String(item.procedure).toLowerCase())

  const isBlocked = Boolean(
    item?.blocked ||
      item?.trigger_blocked ||
      item?.error ||
      /45000|SQLSTATE/i.test(String(item?.error || '')),
  )

  if (isBlocked || item?.trigger || item?.trigger_name) {
    const resolvedTrig = inferKernelTriggerName({
      rawName: item?.trigger || item?.trigger_name || '',
      sql,
      error: item?.error || '',
      endpoint,
      method,
    })
    if (resolvedTrig) triggerMatches.push(resolvedTrig)
  }

  const durationMs = Number(item?.duration_ms ?? item?.elapsed_ms ?? item?.time_ms ?? item?.ms ?? 0)

  return {
    sql,
    params: item?.params ?? item?.parameters ?? item?.args ?? null,
    durationMs: Number.isFinite(durationMs) ? Number(durationMs.toFixed(2)) : 0,
    rowCount: item?.row_count ?? item?.rows ?? null,
    views: [...new Set(viewMatches)],
    procedures: [...new Set(procMatches)],
    triggers: [...new Set(triggerMatches)],
    isTransaction: /\b(START\s+TRANSACTION|BEGIN|COMMIT|ROLLBACK)\b/i.test(sql),
    isBlocked,
    error: item?.error || null,
  }
}

export function extractErrorMetadata(status, payload, endpoint = '', method = '') {
  const detail = payload?.detail
  const source = detail && typeof detail === 'object' && !Array.isArray(detail) ? detail : payload || {}

  let message = `请求失败 (HTTP ${status})`
  if (typeof source.message === 'string' && source.message) message = source.message
  else if (typeof source.error === 'string' && source.error) message = source.error
  else if (typeof detail === 'string' && detail) message = detail
  else if (Array.isArray(detail) && detail.length > 0) {
    message = detail.map((d) => d.msg || JSON.stringify(d)).join('；')
  }

  const rawText = JSON.stringify(payload || '')
  const triggerBlocked = Boolean(
    source.trigger_blocked === true ||
      source.triggerBlocked === true ||
      payload?.trigger_blocked === true ||
      /SQLSTATE\s*\[?'?45000'?\]?|1644\s*\(45000\)|trg_[a-z0-9_]+/i.test(rawText),
  )

  const triggerMatch = rawText.match(/\b(trg_[a-zA-Z0-9_]+|uk_[a-zA-Z0-9_]+)\b/i)
  const rawTrigName = source.trigger_name || source.triggerName || payload?.trigger_name || ''
  const triggerName = triggerBlocked
    ? inferKernelTriggerName({
        rawName: rawTrigName || (triggerMatch ? triggerMatch[1] : ''),
        error: message,
        endpoint,
        method,
      })
    : rawTrigName || null

  const sqlState =
    source.sqlstate || source.sql_state || source.sqlState || (triggerBlocked ? '45000' : null)

  return {
    message,
    code: source.code || payload?.code || (triggerBlocked ? 'DB_TRIGGER_BLOCKED' : 'HTTP_ERROR'),
    triggerBlocked,
    sqlState,
    triggerName,
    rawSqlError: source.raw_error || source.db_error || null,
  }
}

export function captureDbTrace({
  method,
  url,
  status,
  clientDurationMs,
  payload,
  headers,
  triggerMeta = null,
  persona = null,
}) {
  const detailObj =
    payload && typeof payload.detail === 'object' && payload.detail !== null ? payload.detail : null

  let rawTraces =
    payload?._db_trace ?? payload?.db_trace ?? detailObj?._db_trace ?? detailObj?.db_trace ?? null

  if (!rawTraces && headers) {
    const headerTrace = headers.get('x-db-trace')
    if (headerTrace) {
      try {
        rawTraces = JSON.parse(headerTrace)
      } catch {
        rawTraces = null
      }
    }
  }

  const normalizedStatements = Array.isArray(rawTraces)
    ? rawTraces.map((t) => analyzeSqlStatement(t, url, method)).filter((s) => s.sql || s.error)
    : []

  if (normalizedStatements.length === 0 && !triggerMeta?.triggerBlocked) return null

  // 触发器拦截但后端未附带 SQL 数组时，合成一条拦截追踪记录供透视窗展示
  if (normalizedStatements.length === 0 && triggerMeta?.triggerBlocked) {
    normalizedStatements.push({
      sql: `-- MySQL 8.0 Kernel Trigger Intercepted (SIGNAL SQLSTATE '${triggerMeta.sqlState || '45000'}')`,
      params: null,
      durationMs: clientDurationMs,
      rowCount: 0,
      views: [],
      procedures: [],
      triggers: triggerMeta.triggerName ? [triggerMeta.triggerName] : [],
      isTransaction: true,
      isBlocked: true,
      error: triggerMeta.message,
    })
  }

  const allViews = [...new Set(normalizedStatements.flatMap((s) => s.views))]
  const allProcs = [...new Set(normalizedStatements.flatMap((s) => s.procedures))]
  const allTriggers = [
    ...new Set([
      ...normalizedStatements.flatMap((s) => s.triggers),
      ...(triggerMeta?.triggerName ? [triggerMeta.triggerName] : []),
    ]),
  ]

  const dbSumMs = normalizedStatements.reduce((acc, cur) => acc + (cur.durationMs || 0), 0)
  const effectiveDurationMs = Number((dbSumMs > 0 ? dbSumMs : clientDurationMs).toFixed(2))
  const entryId = `trace_${Date.now()}_${traceSeq++}`
  const isTriggerBlocked = Boolean(
    triggerMeta?.triggerBlocked || normalizedStatements.some((s) => s.isBlocked),
  )

  dbTraceLogs.unshift({
    id: entryId,
    timestamp: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
    method: method.toUpperCase(),
    endpoint: url,
    status,
    ok: status >= 200 && status < 300,
    triggerBlocked: isTriggerBlocked,
    sqlState: triggerMeta?.sqlState || (isTriggerBlocked ? '45000' : null),
    triggerName: triggerMeta?.triggerName || allTriggers[0] || null,
    errorMessage: triggerMeta?.message || null,
    actorLabel: persona?.label || '演示账号',
    dbRole: persona?.dbRole || 'db_role_student',
    durationMs: effectiveDurationMs,
    clientDurationMs: Number(clientDurationMs.toFixed(2)),
    sqlCount: normalizedStatements.length,
    views: allViews,
    procedures: allProcs,
    triggers: allTriggers,
    statements: normalizedStatements,
  })
  if (dbTraceLogs.length > MAX_TRACE_LOGS) dbTraceLogs.pop()

  dbInspectorState.totalRequests += 1
  dbInspectorState.totalSqlCount += normalizedStatements.length
  dbInspectorState.viewHitCount += allViews.length
  dbInspectorState.procHitCount += allProcs.length
  dbInspectorState.lastDurationMs = effectiveDurationMs

  if (isTriggerBlocked) {
    dbInspectorState.triggerBlockCount += 1
    dbInspectorState.activeLogId = entryId
    if (!dbInspectorState.isOpen) dbInspectorState.hasUnreadTriggerAlert = true
  }

  return entryId
}
