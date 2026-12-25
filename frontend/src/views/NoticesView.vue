<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onBeforeUnmount, defineAsyncComponent, h } from 'vue'
import {
  Plus, Pin, Check, Search, X, LayoutGrid, Table2, BookOpen,
  Clock, CheckCircle2, BellRing, Pencil, Trash2, PanelLeft, RefreshCw,
  ArrowUpDown, ArrowUp, ArrowDown,
} from 'lucide-vue-next'
import { api, authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh, getCappedStaggerMs } from '../composables/useMotion'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { useTableSort } from '../composables/useTableSort'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  formatDateTime, formatPercent, cleanBookTitle,
  extractErrorMessage, debounce,
} from '../utils/format'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import NoticeModals from '../components/notices/NoticeModals.vue'
import NoticeSplitReader from '../components/notices/NoticeSplitReader.vue'
import NoticeUnreadDrawer from '../components/notices/NoticeUnreadDrawer.vue'

const AsyncConfirmChartsSkeleton = {
  render() {
    return h(SkeletonLoader, {
      variant: 'kpi-row',
      count: 2,
      label: '正在加载通知签收统计图表',
    })
  },
}

const NoticeConfirmCharts = defineAsyncComponent({
  loader: () => import('../components/notices/NoticeConfirmCharts.vue'),
  loadingComponent: AsyncConfirmChartsSkeleton,
  delay: 80,
})

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['refresh-user'])
const { isTeacher, isCommittee, isStudent } = useCurrentUser(() => props.currentUser)
const canPublishNotice = computed(() => isCommittee.value || isTeacher.value)
const canTrackUnread = computed(() => isCommittee.value || isTeacher.value)

const LEVEL_OPTIONS = [['URGENT', '紧急'], ['IMPORTANT', '重要'], ['NORMAL', '常规']]
const LEVEL_LABEL_MAP = { URGENT: '紧急必读', IMPORTANT: '重要通知', NORMAL: '常规通知' }
const CATEGORY_OPTIONS = ['教务学业', '奖助评优', '财务公示', '安全提醒', '班级事务']

const getDefaultViewMode = () => (typeof window !== 'undefined' && window.innerWidth > 1120 ? 'split' : 'cards')

const loading = ref(false)
const switchingGrade = ref(false)
const loadError = ref(null)
const notices = ref([])
const viewMode = ref(getDefaultViewMode())
const selectedNoticeId = ref(null)
const activeFilter = ref('ALL')
const contextLevelFilter = ref('')
const pendingNoticeTarget = ref(null)
const searchInput = ref('')
const searchQuery = ref('')
const searchInputRef = ref(null)
const splitReaderRef = ref(null)
const remarkInputs = reactive({})
const confirmingId = ref(null)
const showPublishModal = ref(false)
const editingNotice = ref(null)
const submittingNotice = ref(false)
const deleteModal = reactive({ visible: false, notice: null, deleting: false })
const readerModal = reactive({ visible: false, noticeId: null, fallback: null })
const unreadDrawer = reactive({ visible: false, notice: null })

const applyDebouncedSearch = debounce((val) => {
  searchQuery.value = String(val || '').trim()
}, 160)

watch(searchInput, (val) => {
  const trimmed = String(val || '').trim()
  if (!trimmed) {
    applyDebouncedSearch.cancel()
    searchQuery.value = ''
    return
  }
  applyDebouncedSearch(trimmed)
})

const isTrue = (v) => Number(v) === 1 || v === true
const cleanPreviewText = (raw) => String(raw ?? '').replace(/\s+/g, ' ').trim()

function normalizeNotice(item) {
  const totalTarget = item.total_target_count != null ? Number(item.total_target_count) : 0
  const readCount = Number(item.read_count ?? 0)
  const unreadCount = item.unread_count != null ? Number(item.unread_count) : Math.max(0, totalTarget - readCount)
  const readRatePct = item.read_rate_pct != null
    ? Number(item.read_rate_pct)
    : totalTarget > 0 ? Number(((readCount * 100) / totalTarget).toFixed(1)) : 0
  const deadline = item.confirm_deadline ? String(item.confirm_deadline) : ''
  return {
    ...item,
    notice_id: Number(item.notice_id ?? item.id),
    title: item.title || '班级通知',
    content: item.content || '',
    notice_level: String(item.notice_level || 'NORMAL').toUpperCase(),
    category_tag: item.category_tag || '班级事务',
    require_confirm: isTrue(item.require_confirm ?? 1),
    confirm_deadline: deadline,
    is_pinned: isTrue(item.is_pinned),
    published_at: item.published_at || '',
    publisherName: item.publisher_name || item.publisher_display_name || '班委',
    totalTarget, readCount, unreadCount, readRatePct,
    isConfirmed: Boolean(item.is_confirmed || item.my_read_time),
    myReadTime: item.my_read_time || '',
    isOverdue: isTrue(item.is_overdue) || Boolean(deadline && new Date(deadline.replace(' ', 'T')).getTime() < Date.now()),
  }
}

const isPendingItem = (n) => n.require_confirm && (!isTeacher.value ? !n.isConfirmed : n.unreadCount > 0)
const isPriorityNotice = (n) => n.is_pinned || (n.notice_level === 'URGENT' && isPendingItem(n))
const personalUnconfirmedCount = computed(() => notices.value.filter((n) => n.require_confirm && !n.isConfirmed).length)
const unconfirmedCount = computed(() => notices.value.filter(isPendingItem).length)

const levelBadgeTone = (level) => (level === 'URGENT' ? 'accent' : level === 'IMPORTANT' ? 'brass' : 'tech')
const cardLevelClass = (n) => (n.notice_level === 'URGENT' ? 'is-level-urgent' : n.notice_level === 'IMPORTANT' ? 'is-level-important' : 'is-level-normal')

const featuredNotice = computed(() => {
  const list = notices.value
  if (!list.length) return null
  return (
    list.find((n) => n.is_pinned && n.require_confirm && isPendingItem(n)) ||
    list.find((n) => n.notice_level === 'URGENT' && n.require_confirm && isPendingItem(n)) ||
    list.find((n) => n.require_confirm && isPendingItem(n)) ||
    list.find((n) => n.is_pinned) ||
    null
  )
})

const activeReaderNotice = computed(() => {
  if (readerModal.noticeId == null) return readerModal.fallback
  return notices.value.find((n) => Number(n.notice_id) === Number(readerModal.noticeId)) || readerModal.fallback
})

function openNoticeReader(notice) {
  if (!notice) return
  readerModal.noticeId = notice.notice_id
  readerModal.fallback = notice
  readerModal.visible = true
}

const receiptOverview = computed(() => {
  const all = notices.value
  const req = all.filter((n) => n.require_confirm)
  const pool = req.length ? req : all
  const confirmedCount = pool.reduce((s, n) => s + n.readCount, 0)
  const pendingCount = pool.reduce((s, n) => s + Math.max(0, n.unreadCount), 0)
  const totalTargetSum = pool.reduce((s, n) => s + n.totalTarget, 0)
  let urgentCount = 0
  let importantCount = 0
  let normalCount = 0
  for (const n of all) {
    if (n.notice_level === 'URGENT') urgentCount += 1
    else if (n.notice_level === 'IMPORTANT') importantCount += 1
    else normalCount += 1
  }
  return {
    confirmedCount,
    pendingCount,
    totalPersonTimes: confirmedCount + pendingCount,
    confirmRatePct: totalTargetSum > 0 ? Number(((confirmedCount * 100) / totalTargetSum).toFixed(1)) : 0,
    urgentCount,
    importantCount,
    normalCount,
    trackedNoticeCount: pool.length,
  }
})

const avgReadRate = computed(() => receiptOverview.value.confirmRatePct)
const toggleLevelFilter = (levelKey) => {
  activeFilter.value = activeFilter.value === levelKey ? 'ALL' : levelKey
}

const FILTER_MAP = {
  REQUIRED: (n) => n.require_confirm,
  UNCONFIRMED: isPendingItem,
  URGENT: (n) => n.notice_level === 'URGENT',
  IMPORTANT: (n) => n.notice_level === 'IMPORTANT',
  NORMAL: (n) => n.notice_level !== 'URGENT' && n.notice_level !== 'IMPORTANT',
}

const filterTabs = computed(() => {
  if (isStudent.value) {
    return [
      { key: 'UNCONFIRMED', label: '待我确认', count: personalUnconfirmedCount.value },
      { key: 'ALL', label: '全部通知', count: notices.value.length },
    ]
  }
  return [
    { key: 'ALL', label: '全部', count: notices.value.length },
    { key: 'REQUIRED', label: '必读需确认', count: notices.value.filter(FILTER_MAP.REQUIRED).length },
    { key: 'UNCONFIRMED', label: '待确认', count: unconfirmedCount.value },
    { key: 'URGENT', label: '紧急', count: notices.value.filter(FILTER_MAP.URGENT).length },
    { key: 'IMPORTANT', label: '重要', count: notices.value.filter(FILTER_MAP.IMPORTANT).length },
    { key: 'NORMAL', label: '常规', count: notices.value.filter(FILTER_MAP.NORMAL).length },
  ]
})

const filteredNotices = computed(() => {
  const kw = searchQuery.value.toLowerCase()
  const pred = FILTER_MAP[activeFilter.value]
  const levelPred = !canTrackUnread.value && contextLevelFilter.value ? FILTER_MAP[contextLevelFilter.value] : null
  return notices.value.filter((n) =>
    (!pred || pred(n)) &&
    (!levelPred || levelPred(n)) &&
    (!kw || `${n.title} ${n.content} ${n.category_tag} ${n.publisherName}`.toLowerCase().includes(kw)),
  )
})

function parseNoticeTimeMs(raw) {
  if (!raw) return 0
  const ms = new Date(String(raw).replace(' ', 'T')).getTime()
  return Number.isFinite(ms) ? ms : 0
}

const {
  sortKey: tableSortKey,
  sortDir: tableSortDir,
  sortedRows: sortedTableNotices,
  toggleSort: toggleTableSort,
  getAriaSort: getTableAriaSort,
  resetSort: resetTableSort,
} = useTableSort(filteredNotices, {
  defaultKey: '',
  defaultDir: 'desc',
  accessors: {
    publishedAt: (n) => parseNoticeTimeMs(n?.published_at) || Number(n?.notice_id || 0),
    readRate: (n) => Number(n?.readRatePct ?? 0),
  },
})

const selectedNotice = computed(() => {
  const list = filteredNotices.value
  if (!list.length) return null
  return list.find((n) => Number(n.notice_id) === Number(selectedNoticeId.value)) || list[0]
})

const selectNotice = (notice) => {
  if (notice?.notice_id) selectedNoticeId.value = notice.notice_id
}

watch(filteredNotices, (list) => {
  if (!list.length) {
    selectedNoticeId.value = null
    return
  }
  if (!list.some((n) => Number(n.notice_id) === Number(selectedNoticeId.value))) {
    selectedNoticeId.value = list[0].notice_id
  }
}, { immediate: true })

function getNoticeStaggerStyle(index, stepMs = 34, maxMs = 272) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, stepMs, maxMs)}ms` }
}

const hasActiveFilter = computed(
  () => activeFilter.value !== 'ALL' || Boolean(contextLevelFilter.value) || Boolean(searchQuery.value),
)
const emptyNoticeCopy = computed(() => {
  if (searchQuery.value) return { title: '没有找到相关通知', description: '换个关键词试试，或查看全部班级通知' }
  if (activeFilter.value === 'UNCONFIRMED') return { title: '目前没有待确认的通知', description: '所有需要确认的通知都已经处理完毕' }
  if (activeFilter.value !== 'ALL') return { title: '当前分类下还没有通知', description: '切换到「全部」即可查看其他班级通知' }
  return { title: '目前还没有班级通知', description: '班委或班主任发布新通知后，会第一时间显示在这里' }
})

function clearSearch(refocus = false) {
  applyDebouncedSearch.cancel()
  searchInput.value = ''
  searchQuery.value = ''
  if (refocus) searchInputRef.value?.focus()
}

function resetNoticeFilters() {
  activeFilter.value = 'ALL'
  contextLevelFilter.value = ''
  clearSearch()
  resetTableSort()
}

const VALID_NOTICE_FILTERS = new Set(['ALL', 'REQUIRED', 'UNCONFIRMED', 'URGENT', 'IMPORTANT', 'NORMAL'])
const NOTICE_VIEW_MODES = new Set(['split', 'cards', 'table'])

function parseBoolFlag(val) {
  if (typeof val === 'boolean') return val
  if (typeof val === 'number') return val !== 0
  const norm = String(val ?? '').trim().toLowerCase()
  return norm === '1' || norm === 'true' || norm === 'yes'
}

async function resolvePendingNoticeTarget() {
  const target = pendingNoticeTarget.value
  if (!target || !notices.value.length) return
  pendingNoticeTarget.value = null

  const matched = notices.value.find((n) => Number(n.notice_id) === Number(target.noticeId))
  if (!matched) return

  if (!filteredNotices.value.some((n) => Number(n.notice_id) === Number(matched.notice_id))) {
    activeFilter.value = 'ALL'
    contextLevelFilter.value = ''
    if (searchQuery.value) clearSearch()
  }

  selectedNoticeId.value = matched.notice_id
  await nextTick()

  if (target.action === 'unread' && canTrackUnread.value) {
    openUnreadTracker(matched)
    return
  }

  if (viewMode.value === 'split') {
    splitReaderRef.value?.scrollSelectedQueueItemIntoView(matched.notice_id)
    if (target.openReader) openNoticeReader(matched)
  } else {
    openNoticeReader(matched)
  }
}

const STUDENT_SAFE_LEVELS = new Set(['URGENT', 'IMPORTANT', 'NORMAL'])

let urlSyncReady = false
let suppressUrlSyncDepth = 0

function runWithoutUrlSync(fn) {
  suppressUrlSyncDepth += 1
  try {
    return fn()
  } finally {
    nextTick(() => {
      suppressUrlSyncDepth = Math.max(0, suppressUrlSyncDepth - 1)
    })
  }
}

function buildLoadError(err, fallback) {
  const message = extractErrorMessage(err, fallback) || fallback
  const requestId = String(err?.requestId || err?.data?.request_id || err?.data?.requestId || '').trim()
  const status = Number(err?.status || 0) || 0
  const codeLabel = requestId
    ? `REQ ${requestId}`
    : status >= 400
      ? `HTTP ${status}`
      : err?.code === 'REQUEST_TIMEOUT'
        ? 'TIMEOUT'
        : 'NETWORK'
  return { message, requestId, status, codeLabel }
}

const showLoadErrorState = computed(
  () => Boolean(loadError.value) && notices.value.length === 0 && !switchingGrade.value,
)

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return

  runWithoutUrlSync(() => {
    const rawQuery = ctx.q ?? ctx.search ?? ctx.keyword
    if (typeof rawQuery === 'string') {
      applyDebouncedSearch.cancel()
      const trimmed = rawQuery.trim()
      searchInput.value = trimmed
      searchQuery.value = trimmed
    }

    const rawTab = String(ctx.tab || '').trim().toLowerCase()
    if (rawTab) {
      if (NOTICE_VIEW_MODES.has(rawTab)) {
        viewMode.value = rawTab === 'table' && !canTrackUnread.value ? getDefaultViewMode() : rawTab
      } else if (rawTab === 'unread' || rawTab === 'unconfirmed') {
        activeFilter.value = 'UNCONFIRMED'
        contextLevelFilter.value = ''
      }
    }

    const rawUnread = ctx.onlyUnread ?? ctx.unread ?? ctx.only_unread
    const wantOnlyUnread = rawUnread !== undefined ? parseBoolFlag(rawUnread) : false
    if (wantOnlyUnread) {
      activeFilter.value = 'UNCONFIRMED'
      contextLevelFilter.value = ''
    }

    const rawLevel = String(ctx.level ?? ctx.noticeLevel ?? ctx.notice_level ?? ctx.status ?? '')
      .trim()
      .toUpperCase()
    if (rawLevel) {
      if (rawLevel === 'UNREAD' || rawLevel === 'UNCONFIRMED') {
        activeFilter.value = 'UNCONFIRMED'
        contextLevelFilter.value = ''
      } else if (VALID_NOTICE_FILTERS.has(rawLevel)) {
        if (canTrackUnread.value) {
          activeFilter.value = rawLevel
          contextLevelFilter.value = ''
        } else if (rawLevel === 'ALL' || rawLevel === 'UNCONFIRMED') {
          activeFilter.value = rawLevel
          contextLevelFilter.value = ''
        } else {
          contextLevelFilter.value = rawLevel
        }
      }
    }

    const rawNoticeId = Number(ctx.noticeId ?? ctx.notice_id)
    const noticeId = Number.isInteger(rawNoticeId) && rawNoticeId > 0 ? rawNoticeId : null
    const rawAction = String(ctx.action || '').trim().toLowerCase()
    const openReader =
      ctx.openReader !== undefined
        ? parseBoolFlag(ctx.openReader)
        : ctx.openDetail !== undefined
          ? parseBoolFlag(ctx.openDetail)
          : false

    if (noticeId) {
      pendingNoticeTarget.value = { noticeId, action: rawAction, openReader }
      if (notices.value.length > 0) {
        resolvePendingNoticeTarget()
      }
    }
  })
}

function restoreNoticesFromUrl() {
  const snap = readUrlParams({ isTeacher: isTeacher.value })
  if (snap.hasExplicitModule && snap.module !== 'notices') return

  let strippedUnauthorizedParam = false

  runWithoutUrlSync(() => {
    if (snap.q) {
      applyDebouncedSearch.cancel()
      searchInput.value = snap.q
      searchQuery.value = snap.q
    }

    const rawTab = String(snap.tab || '').trim().toLowerCase()
    if (rawTab) {
      if (NOTICE_VIEW_MODES.has(rawTab)) {
        if (rawTab === 'table' && !canTrackUnread.value) {
          viewMode.value = getDefaultViewMode()
          strippedUnauthorizedParam = true
        } else {
          viewMode.value = rawTab
        }
      } else if (rawTab === 'unread' || rawTab === 'unconfirmed') {
        activeFilter.value = 'UNCONFIRMED'
        contextLevelFilter.value = ''
      }
    }

    const rawStatus = snap.status
    if (rawStatus) {
      if (rawStatus === 'UNREAD' || rawStatus === 'UNCONFIRMED') {
        activeFilter.value = 'UNCONFIRMED'
        contextLevelFilter.value = ''
      } else if (VALID_NOTICE_FILTERS.has(rawStatus)) {
        if (canTrackUnread.value) {
          activeFilter.value = rawStatus
          contextLevelFilter.value = ''
        } else if (rawStatus === 'ALL') {
          activeFilter.value = 'ALL'
          contextLevelFilter.value = ''
        } else if (STUDENT_SAFE_LEVELS.has(rawStatus)) {
          contextLevelFilter.value = rawStatus
        } else {
          strippedUnauthorizedParam = true
        }
      }
    }
  })

  if (strippedUnauthorizedParam) {
    syncNoticeUrl(true)
  }
}

function syncNoticeUrl(force = false) {
  if (!force && (!urlSyncReady || suppressUrlSyncDepth > 0)) return
  const currentSnap = readUrlParams({ isTeacher: isTeacher.value })
  if (currentSnap.hasExplicitModule && currentSnap.module !== 'notices') return

  const effectiveStatus = canTrackUnread.value
    ? activeFilter.value !== 'ALL'
      ? activeFilter.value
      : null
    : activeFilter.value === 'UNCONFIRMED'
      ? 'UNCONFIRMED'
      : contextLevelFilter.value || null
  const defaultMode = getDefaultViewMode()
  const safeTab =
    viewMode.value === 'table' && !canTrackUnread.value
      ? null
      : viewMode.value && viewMode.value !== defaultMode
        ? viewMode.value
        : null
  syncUrlParams(
    {
      status: effectiveStatus,
      tab: safeTab,
      q: searchQuery.value || null,
    },
    { isTeacher: isTeacher.value },
  )
}

const barTone = (n) => (n.readRatePct >= 100 ? 'is-jade' : n.readRatePct >= 80 ? 'is-tech' : 'is-accent')
const rateToneText = (n) => (n.readRatePct >= 100 ? 'text-jade' : n.readRatePct >= 80 ? 'text-tech' : 'text-accent')
const isStudentOverdue = (n) => !isTeacher.value && !n.isConfirmed && n.isOverdue
const isAdminOverdue = (n) => (isCommittee.value || isTeacher.value) && n.isOverdue && n.unreadCount > 0

const notifyError = (title, err, fallback) => {
  const message = extractErrorMessage(err, fallback)
  if (message) pushToast({ type: 'danger', title, message })
}

let noticeListSeq = 0

async function loadNotices() {
  const seq = ++noticeListSeq
  loading.value = true
  try {
    const res = await api.get('/governance/notices')
    if (seq !== noticeListSeq) return
    loadError.value = null
    notices.value = (Array.isArray(res?.notices) ? res.notices : []).map(normalizeNotice)
    if (pendingNoticeTarget.value) {
      await resolvePendingNoticeTarget()
    }
  } catch (err) {
    if (seq === noticeListSeq && err?.code !== 'REQUEST_ABORTED') {
      loadError.value = buildLoadError(err, '网络似乎开小差了，请稍后重试')
      notifyError('加载通知失败', err, '网络似乎开小差了，请稍后重试')
    }
  } finally {
    if (seq === noticeListSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
}

function retryLoadNotices() {
  if (loading.value) return
  loadNotices()
}

async function handleConfirmReceipt(notice) {
  if (isTeacher.value || !notice?.notice_id || confirmingId.value === notice.notice_id) return
  confirmingId.value = notice.notice_id
  try {
    await api.post(`/governance/notices/${notice.notice_id}/confirm`, {
      confirm_remark: (remarkInputs[notice.notice_id] || '').trim() || '已认真阅读并知悉通知要求',
      device_info: 'Web端-桌面浏览器',
    })
    remarkInputs[notice.notice_id] = ''
    pushToast({ type: 'success', title: '已确认收到', message: `已确认《${cleanBookTitle(notice.title)}》` })
    emit('refresh-user')
    await loadNotices()
  } catch (err) {
    notifyError('确认已读失败', err, '请稍后重试')
  } finally {
    confirmingId.value = null
  }
}

function openUnreadTracker(notice) {
  if (!canTrackUnread.value || !notice?.notice_id) return
  unreadDrawer.notice = notice
  unreadDrawer.visible = true
}

watch(() => isCommittee.value || isTeacher.value, (isAdmin) => {
  if (!isAdmin) {
    if (viewMode.value === 'table') viewMode.value = getDefaultViewMode()
    unreadDrawer.visible = false
    unreadDrawer.notice = null
    if (activeFilter.value !== 'ALL' && activeFilter.value !== 'UNCONFIRMED') activeFilter.value = 'ALL'
  }
}, { immediate: true })

watch([activeFilter, contextLevelFilter, viewMode, searchQuery], () => {
  syncNoticeUrl()
})

usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !readerModal.visible &&
    !showPublishModal.value &&
    !deleteModal.visible &&
    !unreadDrawer.visible,
})

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)

onMounted(() => {
  if (props.initialContext) applyInitialContext(props.initialContext)
  else restoreNoticesFromUrl()
  urlSyncReady = true
})

onBeforeUnmount(() => {
  urlSyncReady = false
  noticeListSeq += 1
  applyDebouncedSearch.cancel()
})

function openPublishModal() {
  if (!canPublishNotice.value || submittingNotice.value) return
  editingNotice.value = null
  showPublishModal.value = true
}

function openEditModal(notice) {
  if (!canPublishNotice.value || !notice?.notice_id || submittingNotice.value) return
  editingNotice.value = notice
  showPublishModal.value = true
}

async function handlePublishNotice({ noticeId, title, payload }) {
  if (!canPublishNotice.value || submittingNotice.value) return
  submittingNotice.value = true
  const isEditing = noticeId !== null && noticeId !== undefined
  try {
    if (isEditing) {
      await api.put(`/governance/notices/${noticeId}`, payload)
      pushToast({ type: 'success', title: '通知已更新', message: `《${cleanBookTitle(title)}》内容已更新` })
    } else {
      await api.post('/governance/notices', payload)
      pushToast({ type: 'success', title: '通知已发布', message: `《${cleanBookTitle(title)}》已推送至全班同学` })
    }
    showPublishModal.value = false
    editingNotice.value = null
    emit('refresh-user')
    await loadNotices()
  } catch (err) {
    notifyError(isEditing ? '更新通知失败' : '发布通知失败', err, '请检查权限与填写格式')
  } finally {
    submittingNotice.value = false
  }
}

function openDeleteConfirm(notice) {
  if (!canPublishNotice.value || !notice?.notice_id || deleteModal.deleting) return
  deleteModal.notice = notice
  deleteModal.visible = true
}

async function handleDeleteNotice(target = deleteModal.notice) {
  if (!canPublishNotice.value || !target?.notice_id || deleteModal.deleting) return
  deleteModal.deleting = true
  try {
    await api.delete(`/governance/notices/${target.notice_id}`)
    deleteModal.visible = false
    deleteModal.notice = null
    if (readerModal.visible && Number(readerModal.noticeId) === Number(target.notice_id)) readerModal.visible = false
    if (unreadDrawer.visible && Number(unreadDrawer.notice?.notice_id) === Number(target.notice_id)) {
      unreadDrawer.visible = false
      unreadDrawer.notice = null
    }
    pushToast({ type: 'success', title: '通知已删除', message: `已删除《${cleanBookTitle(target.title)}》` })
    emit('refresh-user')
    await loadNotices()
  } catch (err) {
    notifyError('删除通知失败', err, '请检查权限后重试')
  } finally {
    deleteModal.deleting = false
  }
}

const { trigger: triggerNoticeReload } = useRoleRefresh(
  () => props.currentUser,
  () => {
    if (!canTrackUnread.value) {
      unreadDrawer.visible = false
      unreadDrawer.notice = null
      if (viewMode.value === 'table') viewMode.value = getDefaultViewMode()
    }
    if (!canPublishNotice.value) {
      showPublishModal.value = false
      deleteModal.visible = false
    }
    loadNotices()
  },
  { immediate: true },
)

watch(() => authState.activeClassId, (nextId, prevId) => {
  if (nextId !== prevId) {
    switchingGrade.value = true
    loadError.value = null
    notices.value = []
    selectedNoticeId.value = null
    showPublishModal.value = false
    editingNotice.value = null
    deleteModal.visible = false
    deleteModal.notice = null
    readerModal.visible = false
    unreadDrawer.visible = false
    unreadDrawer.notice = null
    clearSearch()
    resetTableSort()
    triggerNoticeReload()
  }
})
</script>

<template>
  <div class="page-stack notices-view">
    <header class="ed-page-head notice-head">
      <div class="ed-page-head-main">
        <div class="head-title-wrap">
          <h1 class="ed-page-title">班级通知</h1>
          <span class="ed-tag is-tech">深圳大学人工智能特色班</span>
        </div>
        <p class="ed-page-sub">分级公告直达 · 必读回执确认 · 班级事务同步</p>
      </div>
      <div class="ed-page-head-actions head-right">
        <template v-if="isCommittee || isTeacher">
          <span class="admin-head-meta mono-meta">全班平均签收率 {{ formatPercent(avgReadRate) }}</span>
          <StatusBadge v-if="isCommittee && personalUnconfirmedCount > 0" tone="accent" dot>
            <BellRing :size="13" aria-hidden="true" /><span>本人待确认 {{ personalUnconfirmedCount }} 条</span>
          </StatusBadge>
        </template>
        <StatusBadge
          v-else
          :tone="personalUnconfirmedCount > 0 ? 'accent' : 'jade'"
          dot
        >
          <BellRing v-if="personalUnconfirmedCount > 0" :size="13" aria-hidden="true" />
          <CheckCircle2 v-else :size="13" aria-hidden="true" />
          <span>待我确认 {{ personalUnconfirmedCount }} 条</span>
        </StatusBadge>
        <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--accent" @click="openPublishModal">
          <Plus :size="15" aria-hidden="true" /><span>发布通知</span>
        </button>
      </div>
    </header>

    <section v-if="featuredNotice && viewMode !== 'split'" class="szu-red-spotlight" aria-label="重要必读通知焦点">
      <div class="spotlight-main">
        <div class="spotlight-badges">
          <StatusBadge
            tone="accent"
            :dot="isPendingItem(featuredNotice)"
            :label="isPendingItem(featuredNotice) ? '必读待签' : '置顶必读'"
            size="sm"
          />
          <StatusBadge v-if="featuredNotice.is_pinned" tone="brass" size="sm">
            <Pin :size="12" aria-hidden="true" />置顶
          </StatusBadge>
          <span class="ed-tag is-muted">{{ featuredNotice.category_tag }}</span>
          <span class="spotlight-pub">{{ featuredNotice.publisherName }} · {{ formatDateTime(featuredNotice.published_at) }}</span>
        </div>

        <h2 class="spotlight-title">
          <button type="button" class="spotlight-title-btn" :title="featuredNotice.title" @click="openNoticeReader(featuredNotice)">
            {{ featuredNotice.title }}
          </button>
        </h2>

        <p class="spotlight-summary" :title="cleanPreviewText(featuredNotice.content)">{{ cleanPreviewText(featuredNotice.content) }}</p>

        <div v-if="featuredNotice.require_confirm && featuredNotice.confirm_deadline" class="spotlight-deadline">
          <Clock :size="14" aria-hidden="true" />
          <span>确认截止：{{ formatDateTime(featuredNotice.confirm_deadline) }}</span>
          <StatusBadge v-if="isStudentOverdue(featuredNotice)" tone="accent" dot label="请尽快补签确认" size="sm" />
        </div>
      </div>

      <div class="spotlight-cta-col">
        <template v-if="!isTeacher && !featuredNotice.isConfirmed">
          <button
            type="button"
            class="ed-btn ed-btn--accent"
            :disabled="confirmingId === featuredNotice.notice_id"
            :aria-busy="confirmingId === featuredNotice.notice_id"
            @click="handleConfirmReceipt(featuredNotice)"
          >
            <Check :size="16" aria-hidden="true" />
            <span>{{ confirmingId === featuredNotice.notice_id ? '确认提交中…' : '确认收到通知' }}</span>
          </button>
          <button type="button" class="ed-btn ed-btn--outline" @click="openNoticeReader(featuredNotice)">
            <BookOpen :size="15" aria-hidden="true" /><span>阅读全文</span>
          </button>
        </template>

        <template v-else>
          <StatusBadge v-if="!isTeacher && featuredNotice.isConfirmed" tone="jade" dot class="confirmed-stamp">
            <CheckCircle2 :size="14" aria-hidden="true" /><span>本人已确认收到</span>
          </StatusBadge>
          <button type="button" class="ed-btn ed-btn--accent" @click="openNoticeReader(featuredNotice)">
            <BookOpen :size="16" aria-hidden="true" /><span>阅读全文</span>
          </button>
          <button
            v-if="isCommittee || isTeacher"
            type="button"
            class="ed-btn ed-btn--outline"
            @click="openUnreadTracker(featuredNotice)"
          >
            <span>{{ featuredNotice.unreadCount > 0 ? `未读催办 (${featuredNotice.unreadCount})` : '查看签收名单' }}</span>
          </button>
        </template>
      </div>
    </section>

    <NoticeConfirmCharts
      v-if="isCommittee || isTeacher"
      :notices="notices"
      :loading="loading"
      :active-filter="activeFilter"
      :can-track-unread="canTrackUnread"
      :receipt-overview="receiptOverview"
      :level-label-map="LEVEL_LABEL_MAP"
      @open-unread="openUnreadTracker"
      @toggle-level="toggleLevelFilter"
    />

    <div class="filter-bar">
      <div class="filter-tabs">
        <EditorialTabs v-model="activeFilter" :items="filterTabs" />
      </div>
      <div class="toolbar-controls">
        <div class="search-wrap">
          <label class="sr-only" for="notice-search">搜索班级通知</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="notice-search"
            ref="searchInputRef"
            v-model="searchInput"
            name="notice_search"
            type="search"
            autocomplete="off"
            aria-keyshortcuts="/"
            class="ed-input search-input notice-search-input"
            placeholder="搜标题、正文或发布人"
          />
          <button v-if="searchInput" type="button" class="ed-search-clear" aria-label="清空搜索" @click="clearSearch(true)">
            <X :size="13" aria-hidden="true" />
          </button>
        </div>

        <div class="view-switch" role="tablist" aria-label="通知展示视图切换">
          <button type="button" role="tab" class="view-switch-btn" :class="{ 'is-active': viewMode === 'split' }" :aria-selected="viewMode === 'split'" @click="viewMode = 'split'">
            <PanelLeft :size="14" aria-hidden="true" /><span>分栏阅读</span>
          </button>
          <button type="button" role="tab" class="view-switch-btn" :class="{ 'is-active': viewMode === 'cards' }" :aria-selected="viewMode === 'cards'" @click="viewMode = 'cards'">
            <LayoutGrid :size="14" aria-hidden="true" /><span>卡片网格</span>
          </button>
          <button
            v-if="isCommittee || isTeacher"
            type="button"
            role="tab"
            class="view-switch-btn"
            :class="{ 'is-active': viewMode === 'table' }"
            :aria-selected="viewMode === 'table'"
            @click="viewMode = 'table'"
          >
            <Table2 :size="14" aria-hidden="true" /><span>签收汇总表</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="isStudent && contextLevelFilter" class="notice-context-strip" role="status">
      <span class="mono-meta text-secondary">
        当前已筛选级别：<strong>{{ LEVEL_LABEL_MAP[contextLevelFilter] || contextLevelFilter }}</strong>
      </span>
      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="contextLevelFilter = ''">
        清除级别筛选
      </button>
    </div>

    <section aria-label="班级通知列表">
      <Transition name="notice-view-swap" mode="out-in">
        <SkeletonLoader
          v-if="switchingGrade || (loading && !notices.length && !loadError)"
          key="loading"
          :variant="viewMode === 'table' ? 'table' : viewMode === 'cards' ? 'card-grid' : 'split-pane'"
          :count="4"
          :label="switchingGrade ? '正在切换年级并加载班级通知…' : '正在加载班级通知'"
        />

        <div v-else-if="showLoadErrorState" key="error" class="empty-surface">
          <EmptyState
            variant="document"
            :code="loadError.codeLabel"
            title="班级通知加载失败"
            :description="loadError.message"
            compact
          >
            <template v-if="loadError.requestId">
              {{ loadError.message }}
              <span class="load-error-req mono-meta">请求追踪号：{{ loadError.requestId }}</span>
            </template>
            <template #action>
              <button
                type="button"
                class="ed-btn ed-btn--accent ed-btn--sm"
                :disabled="loading"
                :aria-busy="loading"
                @click="retryLoadNotices"
              >
                <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
                <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
              </button>
            </template>
          </EmptyState>
        </div>

        <div v-else-if="!filteredNotices.length" key="empty" class="empty-surface">
          <EmptyState variant="document" :title="emptyNoticeCopy.title" :description="emptyNoticeCopy.description" compact>
            <template v-if="hasActiveFilter" #action>
              <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetNoticeFilters">查看全部通知</button>
            </template>
          </EmptyState>
        </div>

        <NoticeSplitReader
          v-else-if="viewMode === 'split'"
          key="split"
          ref="splitReaderRef"
          :notices="filteredNotices"
          :selected-notice="selectedNotice"
          :is-teacher="isTeacher"
          :can-track-unread="canTrackUnread"
          :can-publish-notice="canPublishNotice"
          :level-label-map="LEVEL_LABEL_MAP"
          :confirming-id="confirmingId"
          :remark-value="selectedNotice ? (remarkInputs[selectedNotice.notice_id] || '') : ''"
          @select-notice="selectNotice"
          @update:remark-value="(val) => { if (selectedNotice) remarkInputs[selectedNotice.notice_id] = val }"
          @confirm-receipt="handleConfirmReceipt"
          @open-unread="openUnreadTracker"
          @open-edit="openEditModal"
          @open-delete="openDeleteConfirm"
        />

        <div v-else-if="viewMode === 'cards' || !(isCommittee || isTeacher)" key="cards" class="bento-notice-grid">
        <article
          v-for="(n, idx) in filteredNotices"
          :key="n.notice_id"
          class="notice-bento-card notice-card-stagger"
          :class="[cardLevelClass(n), { 'is-active-selected': selectedNotice && Number(selectedNotice.notice_id) === Number(n.notice_id) }]"
          :style="getNoticeStaggerStyle(idx, 36, 280)"
        >
          <div class="bento-card-strip">
            <div class="strip-left">
              <StatusBadge :tone="levelBadgeTone(n.notice_level)" :label="LEVEL_LABEL_MAP[n.notice_level] || '常规通知'" size="sm" />
              <span class="ed-tag is-muted strip-cat-tag" :title="n.category_tag">{{ n.category_tag }}</span>
              <StatusBadge v-if="n.is_pinned" tone="accent" size="sm"><Pin :size="11" aria-hidden="true" />置顶</StatusBadge>
            </div>
            <div class="strip-right">
              <template v-if="!isTeacher">
                <StatusBadge v-if="n.isConfirmed" tone="jade" dot label="已确认" size="sm" />
                <StatusBadge v-else-if="n.require_confirm" :tone="n.isOverdue ? 'accent' : 'brass'" dot :label="n.isOverdue ? '已逾期待签' : '待确认'" size="sm" />
                <StatusBadge v-else tone="muted" label="普通传阅" size="sm" />
              </template>
              <template v-else>
                <StatusBadge :tone="n.unreadCount === 0 ? 'jade' : 'accent'" dot :label="n.unreadCount === 0 ? '全员已读' : `待签 ${n.unreadCount} 人`" size="sm" />
              </template>
            </div>
          </div>

          <div class="bento-card-body">
            <h2 class="bento-notice-title">
              <button type="button" class="bento-title-btn" :title="n.title" @click="openNoticeReader(n)">{{ n.title }}</button>
            </h2>

            <div class="bento-byline">
              <span class="byline-author" :title="n.publisherName">{{ n.publisherName }}</span>
              <span class="bento-byline-item whitespace-nowrap">{{ formatDateTime(n.published_at) }}</span>
              <span
                v-if="n.require_confirm && n.confirm_deadline"
                class="bento-byline-item byline-deadline whitespace-nowrap"
                :class="(isStudentOverdue(n) || isAdminOverdue(n)) ? 'is-overdue' : ''"
              >
                截止 {{ formatDateTime(n.confirm_deadline) }}
              </span>
            </div>

            <p class="bento-preview" :title="cleanPreviewText(n.content)">{{ cleanPreviewText(n.content) }}</p>

            <div v-if="!isTeacher && !n.isConfirmed" class="card-quick-remark">
              <label :for="`card-remark-${n.notice_id}`" class="sr-only">确认回执附言</label>
              <input
                :id="`card-remark-${n.notice_id}`"
                v-model="remarkInputs[n.notice_id]"
                name="card_confirm_remark"
                type="text"
                autocomplete="off"
                class="ed-input card-remark-input"
                placeholder="回执附言（选填，按 Enter 确认收到）"
                :disabled="confirmingId === n.notice_id"
                @keyup.enter.prevent="handleConfirmReceipt(n)"
              />
            </div>
          </div>

          <footer class="bento-card-foot">
            <div v-if="isCommittee || isTeacher" class="admin-card-progress">
              <span class="mono-meta admin-ratio">全班已读 {{ n.readCount }}/{{ n.totalTarget }}</span>
              <button type="button" class="admin-track-link" @click="openUnreadTracker(n)">
                {{ n.unreadCount > 0 ? `未读催办 (${n.unreadCount})` : '签收名单' }}
              </button>
            </div>
            <div v-else class="student-card-hint">
              <span v-if="n.isConfirmed" class="student-done-text">
                <CheckCircle2 :size="15" aria-hidden="true" /><span>已确认知悉</span>
              </span>
              <span v-else-if="n.require_confirm" class="student-need-text">请阅读后确认收到</span>
              <span v-else class="student-normal-text">班级日常通知</span>
            </div>

            <div class="bento-actions">
              <template v-if="canPublishNotice">
                <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" title="编辑通知" @click="openEditModal(n)">
                  <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                </button>
                <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm btn-danger-ghost" title="删除通知" @click="openDeleteConfirm(n)">
                  <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                </button>
              </template>
              <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="openNoticeReader(n)">
                <BookOpen :size="14" aria-hidden="true" /><span>阅读详情</span>
              </button>
              <button
                v-if="!isTeacher && !n.isConfirmed"
                type="button"
                class="ed-btn ed-btn--sm"
                :class="n.notice_level === 'URGENT' ? 'ed-btn--accent' : 'ed-btn--tech'"
                :disabled="confirmingId === n.notice_id"
                :aria-busy="confirmingId === n.notice_id"
                @click="handleConfirmReceipt(n)"
              >
                <Check :size="14" aria-hidden="true" />
                <span>{{ confirmingId === n.notice_id ? '提交中…' : '确认已读' }}</span>
              </button>
            </div>
          </footer>
        </article>
      </div>

        <div v-else-if="isCommittee || isTeacher" key="table" class="ed-table-wrap notice-table-wrap">
        <table class="ed-table ed-table--clickable notice-summary-table">
          <colgroup>
            <col class="col-w-title" />
            <col class="col-w-level" />
            <col class="col-w-pub" />
            <col class="col-w-time" />
            <col class="col-w-prog" />
            <col class="col-w-state" />
            <col class="col-w-ops" />
          </colgroup>
          <thead>
            <tr>
              <th scope="col">通知标题</th>
              <th scope="col">重要级别</th>
              <th scope="col">发布人</th>
              <th scope="col" :aria-sort="getTableAriaSort('publishedAt')">
                <button
                  type="button"
                  class="th-sort-btn"
                  :class="{ 'is-sorted': tableSortKey === 'publishedAt' }"
                  title="按发布时间排序"
                  @click="toggleTableSort('publishedAt')"
                >
                  <span>发布/截止时间</span>
                  <ArrowUp v-if="tableSortKey === 'publishedAt' && tableSortDir === 'asc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                  <ArrowDown v-else-if="tableSortKey === 'publishedAt' && tableSortDir === 'desc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                  <ArrowUpDown v-else :size="12" class="th-sort-icon" aria-hidden="true" />
                </button>
              </th>
              <th scope="col" :aria-sort="getTableAriaSort('readRate')">
                <button
                  type="button"
                  class="th-sort-btn"
                  :class="{ 'is-sorted': tableSortKey === 'readRate' }"
                  title="按确认率排序"
                  @click="toggleTableSort('readRate')"
                >
                  <span>确认率</span>
                  <ArrowUp v-if="tableSortKey === 'readRate' && tableSortDir === 'asc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                  <ArrowDown v-else-if="tableSortKey === 'readRate' && tableSortDir === 'desc'" :size="12" class="th-sort-icon" aria-hidden="true" />
                  <ArrowUpDown v-else :size="12" class="th-sort-icon" aria-hidden="true" />
                </button>
              </th>
              <th scope="col">{{ isTeacher ? '签收状态' : '我的状态' }}</th>
              <th scope="col" class="col-actions">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(n, idx) in sortedTableNotices"
              :key="n.notice_id"
              class="notice-row-stagger"
              :class="{ 'is-row-priority': isPriorityNotice(n), 'is-row-unread': isPendingItem(n) && !isPriorityNotice(n) }"
              :style="getNoticeStaggerStyle(idx, 24, 216)"
              tabindex="0"
              :aria-label="`阅读通知：${n.title}`"
              @click="openNoticeReader(n)"
              @keydown.enter.self.prevent="openNoticeReader(n)"
              @keydown.space.self.prevent="openNoticeReader(n)"
            >
              <td class="col-title">
                <div class="table-title-line">
                  <StatusBadge v-if="n.is_pinned" tone="accent" size="sm" class="badge-noshrink"><Pin :size="11" aria-hidden="true" />置顶</StatusBadge>
                  <button type="button" class="cell-strong table-title-btn" :title="n.title" @click.stop="openNoticeReader(n)">{{ n.title }}</button>
                </div>
                <div class="table-sub-line text-muted" :title="n.require_confirm ? `${n.category_tag} · 需确认` : n.category_tag">
                  <span class="ed-tag is-muted table-cat-tag">{{ n.category_tag }}</span>
                  <span v-if="n.require_confirm">需确认回执</span>
                </div>
              </td>

              <td class="whitespace-nowrap">
                <StatusBadge :tone="levelBadgeTone(n.notice_level)" :label="n.notice_level === 'URGENT' ? '紧急' : n.notice_level === 'IMPORTANT' ? '重要' : '常规'" size="sm" />
              </td>

              <td class="text-secondary">
                <span class="cell-truncate" :title="n.publisherName">{{ n.publisherName }}</span>
              </td>

              <td class="mono-meta">
                <div class="time-stack">
                  <span class="cell-truncate text-secondary" :title="`发布 ${formatDateTime(n.published_at)}`">发布 {{ formatDateTime(n.published_at) }}</span>
                  <span
                    v-if="n.require_confirm && n.confirm_deadline"
                    class="cell-truncate"
                    :class="isAdminOverdue(n) ? 'text-danger' : 'text-muted'"
                    :title="`截止 ${formatDateTime(n.confirm_deadline)}${isAdminOverdue(n) ? '（已截止）' : ''}`"
                  >
                    截止 {{ formatDateTime(n.confirm_deadline) }}<template v-if="isAdminOverdue(n)">（已截止）</template>
                  </span>
                  <span v-else class="cell-truncate text-muted" title="无截止要求">无截止要求</span>
                </div>
              </td>

              <td class="col-progress">
                <div class="progress-cell">
                  <div class="progress-meta mono-meta">
                    <span class="cell-strong">{{ n.readCount }}/{{ n.totalTarget }}</span>
                    <span :class="rateToneText(n)">{{ formatPercent(n.readRatePct) }}</span>
                  </div>
                  <div class="ed-bar-track">
                    <div class="ed-bar-fill" :class="barTone(n)" :style="{ width: `${Math.min(100, n.readRatePct)}%` }" />
                  </div>
                </div>
              </td>

              <td class="whitespace-nowrap">
                <template v-if="!isTeacher">
                  <StatusBadge v-if="n.isConfirmed" tone="jade" dot label="已读" size="sm" />
                  <StatusBadge v-else-if="n.require_confirm" :tone="n.isOverdue ? 'accent' : 'brass'" dot label="待确认" size="sm" />
                  <StatusBadge v-else tone="muted" dot label="待阅" size="sm" />
                </template>
                <template v-else>
                  <StatusBadge v-if="n.unreadCount === 0" tone="jade" dot label="全员已读" size="sm" />
                  <StatusBadge v-else tone="accent" dot :label="`待确认 ${n.unreadCount} 人`" size="sm" />
                </template>
              </td>

              <td class="col-actions">
                <div class="table-action-group">
                  <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click.stop="openNoticeReader(n)">阅读详情</button>
                  <button
                    v-if="!isTeacher && !n.isConfirmed"
                    type="button"
                    class="ed-btn ed-btn--sm"
                    :class="n.notice_level === 'URGENT' || n.isOverdue ? 'ed-btn--accent' : 'ed-btn--ink'"
                    :disabled="confirmingId === n.notice_id"
                    :aria-busy="confirmingId === n.notice_id"
                    @click.stop="handleConfirmReceipt(n)"
                  >
                    {{ confirmingId === n.notice_id ? '提交中…' : '确认收到' }}
                  </button>
                  <button v-if="canTrackUnread" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click.stop="openUnreadTracker(n)">
                    {{ n.unreadCount > 0 ? `未读名单 / 催办 (${n.unreadCount})` : '已读名单' }}
                  </button>
                  <template v-if="canPublishNotice">
                    <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click.stop="openEditModal(n)">
                      <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                    </button>
                    <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm btn-danger-ghost" @click.stop="openDeleteConfirm(n)">
                      <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                    </button>
                  </template>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        </div>
      </Transition>
    </section>

    <NoticeUnreadDrawer
      v-if="canTrackUnread"
      v-model="unreadDrawer.visible"
      :notice="unreadDrawer.notice"
    />

    <NoticeModals
      :is-teacher="isTeacher"
      :is-committee="isCommittee"
      :can-publish-notice="canPublishNotice"
      :level-options="LEVEL_OPTIONS"
      :level-label-map="LEVEL_LABEL_MAP"
      :category-options="CATEGORY_OPTIONS"
      :level-badge-tone="levelBadgeTone"
      :reader-open="readerModal.visible"
      :reader-notice="activeReaderNotice"
      :remark-value="activeReaderNotice ? (remarkInputs[activeReaderNotice.notice_id] || '') : ''"
      :confirming-id="confirmingId"
      :publish-open="showPublishModal"
      :editing-notice="editingNotice"
      :submitting-notice="submittingNotice"
      :delete-open="deleteModal.visible"
      :delete-target="deleteModal.notice"
      :deleting-notice="deleteModal.deleting"
      @update:reader-open="readerModal.visible = $event"
      @update:remark-value="(val) => { if (activeReaderNotice) remarkInputs[activeReaderNotice.notice_id] = val }"
      @confirm-receipt="handleConfirmReceipt"
      @open-unread="openUnreadTracker"
      @open-edit="openEditModal"
      @open-delete="openDeleteConfirm"
      @update:publish-open="(v) => { showPublishModal = v; if (!v) editingNotice = null }"
      @submit-notice="handlePublishNotice"
      @update:delete-open="deleteModal.visible = $event"
      @confirm-delete="handleDeleteNotice"
    />
  </div>
</template>

<style scoped>
.notices-view {
  gap: 26px;
}

.notice-head {
  align-items: flex-end;
}

.head-title-wrap {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.head-right {
  align-items: center;
}

.admin-head-meta {
  padding: 6px 12px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-primary);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.szu-red-spotlight {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px;
  padding: 22px 26px;
  background-color: var(--accent-soft);
  color: var(--ink-primary);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.spotlight-main {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.spotlight-badges,
.strip-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.spotlight-pub {
  font-size: 13px;
  color: var(--ink-muted);
}

.spotlight-title,
.bento-notice-title {
  margin: 0;
  line-height: 1.35;
}

.spotlight-title-btn {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.32;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  transition: color 140ms var(--ease-snap);
}

.spotlight-title-btn:hover,
.bento-title-btn:hover,
.table-title-btn:hover {
  color: var(--accent);
}

.spotlight-summary {
  font-size: 14.5px;
  line-height: 1.58;
  color: var(--ink-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.spotlight-deadline {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 13px;
  font-weight: 600;
  color: var(--brass);
}

.spotlight-cta-col {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
  min-width: 172px;
  flex-shrink: 0;
}

.confirmed-stamp {
  justify-content: center;
  padding: 4px 12px;
  align-self: flex-start;
}

.toolbar-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-bottom: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.notice-search-input {
  padding-right: 34px;
}

.badge-noshrink {
  flex-shrink: 0;
  white-space: nowrap;
}

.notice-card-stagger,
.notice-row-stagger {
  animation: noticeStaggerReveal 280ms var(--ease-out-expo) both;
  animation-delay: var(--stagger-delay, 0ms);
}

@keyframes noticeStaggerReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.notice-view-swap-enter-active {
  transition:
    opacity 210ms var(--ease-editorial),
    transform 230ms var(--ease-editorial);
}

.notice-view-swap-leave-active {
  transition:
    opacity 120ms var(--ease-in-fast),
    transform 120ms var(--ease-in-fast);
}

.notice-view-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.notice-view-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.byline-deadline { font-weight: 600; color: var(--brass); }
.byline-deadline.is-overdue { color: var(--accent); }

.bento-byline {
  display: flex;
  align-items: center;
  gap: 4px 10px;
  flex-wrap: wrap;
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.bento-byline-item {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.bento-byline-item::before {
  content: '·';
  color: var(--ink-muted);
}

.bento-notice-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  min-width: 0;
}

.empty-surface,
.notice-table-wrap {
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.notice-bento-card {
  --notice-top: var(--tech-blue);
  --notice-top-bright: var(--tech-blue-bright);
  --notice-top-rest: var(--border-default);
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top-color: var(--notice-top-rest);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  transition:
    border-color 200ms var(--ease-editorial),
    transform 240ms var(--ease-out-expo),
    box-shadow 240ms var(--ease-editorial);
}

.notice-bento-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--notice-top) 0%, var(--notice-top-bright) 100%);
  transform: scaleX(0.24);
  transform-origin: left center;
  pointer-events: none;
  z-index: 2;
  transition: transform 280ms var(--ease-out-expo);
}

.notice-bento-card.is-level-urgent {
  --notice-top: var(--accent);
  --notice-top-bright: var(--accent-bright);
  --notice-top-rest: var(--accent-border);
}

.notice-bento-card.is-level-important {
  --notice-top: var(--brass);
  --notice-top-bright: var(--brass-bright);
  --notice-top-rest: var(--brass-border);
}

.notice-bento-card:hover,
.notice-bento-card:focus-within {
  transform: translate3d(0, -2px, 0);
  border-color: var(--border-strong);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.notice-bento-card:hover::before,
.notice-bento-card:focus-within::before,
.notice-bento-card.is-active-selected::before {
  transform: scaleX(1);
}

.notice-bento-card.is-active-selected {
  border-color: var(--border-brand-navy);
}

.bento-card-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 20px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-subtle);
  min-width: 0;
}

.strip-left { flex: 1; }
.strip-cat-tag { padding: 1.5px 7px; font-size: 12px; flex-shrink: 0; }
.strip-right { flex-shrink: 0; white-space: nowrap; }

.bento-card-body {
  flex: 1;
  padding: 18px 22px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.bento-title-btn {
  font-family: var(--font-sans);
  font-size: 18.5px;
  font-weight: 700;
  line-height: 1.38;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  overflow-wrap: break-word;
  transition: color 140ms var(--ease-snap);
}

.byline-author { font-weight: 600; color: var(--tech-blue); }
.notice-bento-card.is-level-urgent .byline-author { color: var(--accent); }

.bento-preview {
  margin-top: 2px;
  font-size: 14.5px;
  line-height: 1.64;
  color: var(--ink-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-quick-remark { margin-top: auto; padding-top: 4px; }
.card-remark-input { height: 34px; font-size: 13px; background-color: var(--bg-canvas); }

.bento-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  flex-wrap: wrap;
  padding: 12px 22px;
  background-color: var(--bg-canvas);
  border-top: 1px solid var(--border-subtle);
}

.admin-card-progress { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.admin-ratio { font-size: 12.5px; font-weight: 600; color: var(--ink-primary); }

.admin-track-link {
  font-size: 13px;
  font-weight: 600;
  color: var(--tech-blue);
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}

.admin-track-link:hover { color: var(--accent); }
.student-card-hint { display: inline-flex; align-items: center; }
.student-done-text { display: inline-flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 600; color: var(--jade); }
.student-need-text { font-size: 13.5px; font-weight: 600; color: var(--accent); }
.student-normal-text { font-size: 13.5px; color: var(--ink-muted); }

.bento-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-left: auto;
}

.btn-danger-ghost:hover:not(:disabled) {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}

.notice-summary-table {
  table-layout: fixed;
  width: 100%;
  min-width: 860px;
}

.notice-summary-table .col-w-title { width: auto; }
.notice-summary-table .col-w-level { width: 72px; }
.notice-summary-table .col-w-pub { width: 92px; }
.notice-summary-table .col-w-time { width: 162px; }
.notice-summary-table .col-w-prog { width: 108px; }
.notice-summary-table .col-w-state { width: 98px; }
.notice-summary-table .col-w-ops { width: 186px; }

.notice-summary-table thead th {
  padding: 11px 8px;
  border-top: none;
  background-color: var(--bg-subtle);
}

.th-sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  font-weight: inherit;
  letter-spacing: inherit;
  text-align: left;
  cursor: pointer;
  white-space: nowrap;
  transition: color 140ms var(--ease-editorial);
}

.th-sort-btn:hover,
.th-sort-btn.is-sorted {
  color: var(--tech-blue);
}

.th-sort-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.th-sort-icon {
  flex-shrink: 0;
  color: var(--ink-muted);
  opacity: 0.65;
  transition: color 140ms var(--ease-editorial), opacity 140ms var(--ease-editorial);
}

.th-sort-btn:hover .th-sort-icon,
.th-sort-btn.is-sorted .th-sort-icon {
  color: var(--tech-blue);
  opacity: 1;
}

.notice-summary-table tbody td {
  padding: 11px 8px;
  font-size: 13.5px;
}

.notice-summary-table tbody tr:last-child td { border-bottom: none; }
.notice-summary-table tbody tr.is-row-priority td { background-color: var(--accent-soft); }
.notice-summary-table tbody tr.is-row-unread td { background-color: var(--brass-soft); }
.notice-summary-table tbody tr:hover td { background-color: var(--surface-hover); }
.notice-summary-table tbody tr.is-row-priority:hover td { background-color: var(--accent-soft-hover); }
.notice-summary-table tbody tr:hover .table-title-btn { color: var(--accent); }

.col-title { min-width: 0; }

.cell-truncate {
  display: block;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-title-line {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  flex-wrap: nowrap;
}

.table-title-btn {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  line-height: 1.4;
  text-align: left;
  cursor: pointer;
  transition: color 140ms var(--ease-snap);
}

.table-sub-line {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  white-space: nowrap;
  font-size: 12px;
  margin-top: 4px;
}

.table-cat-tag {
  padding: 0 6px;
  font-size: 11.5px;
  line-height: 1.45;
  flex-shrink: 0;
}

.time-stack {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  font-size: 12px;
  line-height: 1.4;
}

.col-progress { min-width: 0; }
.progress-cell { display: flex; flex-direction: column; gap: 6px; min-width: 0; width: 100%; }
.progress-meta { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; font-size: 12px; white-space: nowrap; }
.col-actions { text-align: right; }

.table-action-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 4px 5px;
}

.notice-summary-table .table-action-group .ed-btn--sm {
  min-height: 28px;
  padding: 0 8px;
  font-size: 12px;
  gap: 4px;
}

.cell-strong { font-weight: 600; color: var(--ink-primary); }

@media (min-width: 1240px) {
  .notice-summary-table .col-w-level { width: 82px; }
  .notice-summary-table .col-w-pub { width: 108px; }
  .notice-summary-table .col-w-time { width: 186px; }
  .notice-summary-table .col-w-prog { width: 128px; }
  .notice-summary-table .col-w-state { width: 112px; }
  .notice-summary-table .col-w-ops { width: 248px; }
  .notice-summary-table thead th,
  .notice-summary-table tbody td { padding: 12px 12px; }
}

@media (max-width: 1260px) and (min-width: 1161px) {
  .search-wrap .notice-search-input { width: 204px; }
}

@media (max-width: 1160px) {
  .filter-bar {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    border-bottom: none;
  }

  .filter-tabs {
    flex: none;
    width: 100%;
    margin-bottom: 0;
  }

  .filter-tabs :deep(.ed-tabs-shell) {
    border-bottom: 1px solid var(--border-default);
  }

  .toolbar-controls {
    width: 100%;
    justify-content: space-between;
    padding-bottom: 0;
  }
}

.notice-context-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 10px 14px;
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  background-color: var(--accent-soft);
  font-size: 13px;
}

@media (max-width: 860px) {
  .szu-red-spotlight { grid-template-columns: minmax(0, 1fr); padding: 20px; }
  .spotlight-cta-col { flex-direction: row; flex-wrap: wrap; min-width: 0; }
  .bento-notice-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 680px) {
  .search-wrap, .search-wrap .search-input { width: 100%; }
  .bento-card-body, .bento-card-foot { padding-left: 16px; padding-right: 16px; }
  .bento-byline { gap: 4px 12px; }
  .bento-byline-item::before { display: none; }
}

@media (prefers-reduced-motion: reduce) {
  .notice-card-stagger,
  .notice-row-stagger {
    animation: none;
  }
  .notice-bento-card,
  .notice-bento-card::before,
  .table-title-btn,
  .th-sort-btn,
  .th-sort-icon,
  .spotlight-title-btn,
  .bento-title-btn,
  .notice-view-swap-enter-active,
  .notice-view-swap-leave-active {
    transition-duration: 0.01ms !important;
  }
  .notice-bento-card:hover,
  .notice-bento-card:focus-within { transform: none; }
  .notice-view-swap-enter-from,
  .notice-view-swap-leave-to {
    transform: none;
  }
}

.load-error-req {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-muted);
  word-break: break-all;
}
</style>
