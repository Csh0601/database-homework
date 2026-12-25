import { computed, ref, unref } from 'vue'

const PURE_NUMBER_RE = /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/
const ISO_DATE_RE =
  /^(\d{4})[-/](\d{1,2})(?:[-/](\d{1,2}))?(?:[T\s](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:?\d{2})?)?$/

function parseDateTimestamp(str) {
  const match = ISO_DATE_RE.exec(str)
  if (!match) return Number.NaN

  const year = Number(match[1])
  const month = Number(match[2])
  const day = match[3] ? Number(match[3]) : 1
  const hour = match[4] ? Number(match[4]) : 0
  const minute = match[5] ? Number(match[5]) : 0
  const second = match[6] ? Number(match[6]) : 0
  const tz = match[8] || ''

  if (
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > 31 ||
    hour > 23 ||
    minute > 59 ||
    second > 59
  ) {
    return Number.NaN
  }

  const pad2 = (n) => String(n).padStart(2, '0')
  const msRaw = match[7] ? match[7].slice(0, 3).padEnd(3, '0') : '000'
  const isoBase = `${String(year).padStart(4, '0')}-${pad2(month)}-${pad2(day)}T${pad2(hour)}:${pad2(minute)}:${pad2(second)}.${msRaw}`
  const normalizedTz =
    tz && tz !== 'Z' && !tz.includes(':') ? `${tz.slice(0, 3)}:${tz.slice(3)}` : tz
  const ts = Date.parse(normalizedTz ? `${isoBase}${normalizedTz}` : isoBase)
  return Number.isFinite(ts) ? ts : Number.NaN
}

function normalizeSortValue(raw) {
  if (raw === null || raw === undefined) {
    return { empty: true, kind: 'empty', num: 0, text: '' }
  }

  if (raw instanceof Date) {
    const ts = raw.getTime()
    if (!Number.isFinite(ts)) {
      return { empty: true, kind: 'empty', num: 0, text: '' }
    }
    return { empty: false, kind: 'date', num: ts, text: String(ts) }
  }

  if (typeof raw === 'number') {
    if (!Number.isFinite(raw)) {
      return { empty: true, kind: 'empty', num: 0, text: '' }
    }
    return { empty: false, kind: 'number', num: raw, text: String(raw) }
  }

  if (typeof raw === 'boolean') {
    return { empty: false, kind: 'number', num: raw ? 1 : 0, text: raw ? '1' : '0' }
  }

  const text = String(raw).trim()
  if (!text) {
    return { empty: true, kind: 'empty', num: 0, text: '' }
  }

  if (PURE_NUMBER_RE.test(text)) {
    const num = Number(text)
    if (Number.isFinite(num)) {
      return { empty: false, kind: 'number', num, text }
    }
  }

  const ts = parseDateTimestamp(text)
  if (Number.isFinite(ts)) {
    return { empty: false, kind: 'date', num: ts, text }
  }

  return { empty: false, kind: 'string', num: 0, text }
}

function compareNormalized(a, b) {
  const aNumeric = a.kind === 'number' || a.kind === 'date'
  const bNumeric = b.kind === 'number' || b.kind === 'date'
  if (aNumeric && bNumeric) {
    return a.num - b.num
  }
  return a.text.localeCompare(b.text, 'zh-CN', { numeric: true })
}

/**
 * 通用前端表格列排序组合式函数。
 * 空值始终置底；支持数字/数值串、ISO 及常见日期时间串、中文 zh-CN 稳定排序。
 *
 * @template T
 * @param {import('vue').Ref<T[]> | import('vue').ComputedRef<T[]> | (() => T[])} sourceRef
 * @param {object} [options]
 * @param {string} [options.defaultKey='']
 * @param {'asc' | 'desc'} [options.defaultDir='desc']
 * @param {Record<string, (row: T) => any>} [options.accessors={}]
 */
export function useTableSort(sourceRef, options = {}) {
  const { defaultKey = '', defaultDir = 'desc', accessors = {} } = options
  const normalizedDefaultDir = defaultDir === 'asc' ? 'asc' : 'desc'

  const sortKey = ref(defaultKey)
  const sortDir = ref(normalizedDefaultDir)

  const sortedRows = computed(() => {
    const raw = typeof sourceRef === 'function' ? sourceRef() : unref(sourceRef)
    const list = Array.isArray(raw) ? raw : []
    const key = sortKey.value
    if (!key) return [...list]

    const accessor =
      typeof accessors?.[key] === 'function' ? accessors[key] : (row) => row?.[key]
    const factor = sortDir.value === 'asc' ? 1 : -1

    const decorated = list.map((row, index) => ({
      row,
      index,
      norm: normalizeSortValue(accessor(row)),
    }))

    decorated.sort((a, b) => {
      if (a.norm.empty && b.norm.empty) return a.index - b.index
      if (a.norm.empty) return 1
      if (b.norm.empty) return -1

      const cmp = compareNormalized(a.norm, b.norm)
      if (cmp !== 0) return cmp * factor
      return a.index - b.index
    })

    return decorated.map((item) => item.row)
  })

  function toggleSort(key, initialDir = 'desc') {
    if (!key) return
    if (sortKey.value === key) {
      sortDir.value = sortDir.value === 'desc' ? 'asc' : 'desc'
    } else {
      sortKey.value = key
      sortDir.value = initialDir === 'asc' ? 'asc' : 'desc'
    }
  }

  function getAriaSort(key) {
    if (!key || sortKey.value !== key) return 'none'
    return sortDir.value === 'asc' ? 'ascending' : 'descending'
  }

  function resetSort() {
    sortKey.value = defaultKey
    sortDir.value = normalizedDefaultDir
  }

  return {
    sortKey,
    sortDir,
    sortedRows,
    toggleSort,
    getAriaSort,
    resetSort,
  }
}
