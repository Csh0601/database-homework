<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import {
  Plus, Pin, Copy, Check, Search, X, LayoutGrid, Table2, BookOpen,
  Clock, CheckCircle2, BellRing, Pencil, Trash2, PanelLeft, ChevronLeft, ChevronRight,
} from 'lucide-vue-next'
import { api, authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh, prefersReducedMotion } from '../composables/useMotion'
import {
  formatDateTime, formatShortDate, formatPercent, cleanBookTitle,
  extractErrorMessage, copyToClipboard, debounce,
} from '../utils/format'
import { renderEditorialMarkdown } from '../utils/markdown'
import { buildNoticeReminderText } from '../utils/reminderCopy'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import BaseDrawer from '../components/ui/BaseDrawer.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import NoticeConfirmCharts from '../components/notices/NoticeConfirmCharts.vue'
import NoticeModals from '../components/notices/NoticeModals.vue'

const props = defineProps({ currentUser: { type: Object, default: null } })
const emit = defineEmits(['refresh-user'])
const { isTeacher, isCommittee, isStudent } = useCurrentUser(() => props.currentUser)
const canPublishNotice = computed(() => isCommittee.value || isTeacher.value)
const canTrackUnread = computed(() => isCommittee.value || isTeacher.value)

const LEVEL_OPTIONS = [['URGENT', '紧急'], ['IMPORTANT', '重要'], ['NORMAL', '常规']]
const LEVEL_LABEL_MAP = { URGENT: '紧急必读', IMPORTANT: '重要通知', NORMAL: '常规通知' }
const CATEGORY_OPTIONS = ['教务学业', '奖助评优', '财务公示', '安全提醒', '班级事务']

const getDefaultViewMode = () => (typeof window !== 'undefined' && window.innerWidth >= 1024 ? 'split' : 'cards')

const loading = ref(false)
const notices = ref([])
const viewMode = ref(getDefaultViewMode())
const selectedNoticeId = ref(null)
const activeFilter = ref('ALL')
const searchInput = ref('')
const searchQuery = ref('')
const searchInputRef = ref(null)
const queueScrollRef = ref(null)
const docScrollRef = ref(null)
const readingProgress = ref(0)
const docScrollable = ref(false)
const remarkInputs = reactive({})
const confirmingId = ref(null)
const showPublishModal = ref(false)
const editingNotice = ref(null)
const submittingNotice = ref(false)
const deleteModal = reactive({ visible: false, notice: null, deleting: false })
const readerModal = reactive({ visible: false, noticeId: null, fallback: null })
const tracker = reactive({
  visible: false, loading: false, notice: null, unreadList: [], readList: [], activeTab: 'UNREAD', copied: false,
})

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

const trackerTabs = computed(() => [
  { key: 'UNREAD', label: '未读', count: tracker.unreadList.length },
  { key: 'READ', label: '已确认', count: tracker.readList.length },
])

const filteredNotices = computed(() => {
  const kw = searchQuery.value.toLowerCase()
  const pred = FILTER_MAP[activeFilter.value]
  return notices.value.filter((n) =>
    (!pred || pred(n)) &&
    (!kw || `${n.title} ${n.content} ${n.category_tag} ${n.publisherName}`.toLowerCase().includes(kw)),
  )
})

const queuePendingCount = computed(() =>
  filteredNotices.value.filter((n) => !isTeacher.value && n.require_confirm && !n.isConfirmed).length,
)

const selectedNotice = computed(() => {
  const list = filteredNotices.value
  if (!list.length) return null
  return list.find((n) => Number(n.notice_id) === Number(selectedNoticeId.value)) || list[0]
})

const selectedNoticeIndex = computed(() => {
  if (!selectedNotice.value) return -1
  return filteredNotices.value.findIndex((n) => Number(n.notice_id) === Number(selectedNotice.value.notice_id))
})

const hasPrevNotice = computed(() => selectedNoticeIndex.value > 0)
const hasNextNotice = computed(() => selectedNoticeIndex.value >= 0 && selectedNoticeIndex.value < filteredNotices.value.length - 1)
const selectedNoticeHtml = computed(() => renderEditorialMarkdown(selectedNotice.value?.content || ''))

function scrollSelectedQueueItemIntoView(noticeId) {
  nextTick(() => {
    const container = queueScrollRef.value
    if (!container || noticeId == null) return
    const target = container.querySelector(`[data-notice-id="${noticeId}"]`)
    if (!target) return
    target.scrollIntoView({ block: 'nearest', behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
  })
}

const selectNotice = (notice) => {
  if (notice?.notice_id) selectedNoticeId.value = notice.notice_id
}

function stepSelectedNotice(delta) {
  const nextIdx = selectedNoticeIndex.value + delta
  if (nextIdx < 0 || nextIdx >= filteredNotices.value.length) return
  const nextNotice = filteredNotices.value[nextIdx]
  selectedNoticeId.value = nextNotice.notice_id
  scrollSelectedQueueItemIntoView(nextNotice.notice_id)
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

let readProgressRaf = 0
let docResizeObserver = null

function computeReadingProgress() {
  const el = docScrollRef.value
  if (!el) {
    docScrollable.value = false
    readingProgress.value = 0
    return
  }
  const maxScroll = el.scrollHeight - el.clientHeight
  if (maxScroll <= 2) {
    docScrollable.value = false
    readingProgress.value = 1
    return
  }
  docScrollable.value = true
  readingProgress.value = Math.min(1, Math.max(0, el.scrollTop / maxScroll))
}

function handleDocScroll() {
  if (readProgressRaf || typeof window === 'undefined') return
  readProgressRaf = window.requestAnimationFrame(() => {
    readProgressRaf = 0
    computeReadingProgress()
  })
}

function disconnectDocObserver() {
  if (docResizeObserver) {
    docResizeObserver.disconnect()
    docResizeObserver = null
  }
}

function observeDocScrollArea() {
  disconnectDocObserver()
  const el = docScrollRef.value
  if (!el || typeof ResizeObserver === 'undefined') return
  docResizeObserver = new ResizeObserver(() => computeReadingProgress())
  docResizeObserver.observe(el)
  if (el.firstElementChild) docResizeObserver.observe(el.firstElementChild)
}

function handleDocSwapEntered() {
  observeDocScrollArea()
  if (docScrollRef.value) docScrollRef.value.scrollTop = 0
  computeReadingProgress()
}

watch(docScrollRef, (el) => {
  if (el) {
    observeDocScrollArea()
    computeReadingProgress()
  } else {
    disconnectDocObserver()
    docScrollable.value = false
    readingProgress.value = 0
  }
})

watch(
  () => [selectedNotice.value?.notice_id, selectedNotice.value?.isConfirmed, viewMode.value],
  ([nextId], [prevId]) => {
    if (viewMode.value !== 'split') return
    nextTick(() => {
      observeDocScrollArea()
      if (nextId !== prevId && docScrollRef.value) docScrollRef.value.scrollTop = 0
      computeReadingProgress()
    })
  },
  { flush: 'post' },
)

const hasActiveFilter = computed(() => activeFilter.value !== 'ALL' || Boolean(searchQuery.value))
const emptyNoticeCopy = computed(() => {
  if (searchQuery.value) return { title: '没有找到相关通知', description: '换个关键词试试，或查看全部班级通知' }
  if (activeFilter.value === 'UNCONFIRMED') return { title: '目前没有待确认的通知', description: '所有需要确认的通知都已经处理完毕' }
  if (activeFilter.value !== 'ALL') return { title: '当前分类下还没有通知', description: '切换到「全部」即可查看其他班级通知' }
  return { title: '目前还没有班级通知', description: '班委或班主任发布新通知后，会第一时间显示在这里' }
})

function clearSearch() {
  applyDebouncedSearch.cancel()
  searchInput.value = ''
  searchQuery.value = ''
}

function resetNoticeFilters() {
  activeFilter.value = 'ALL'
  clearSearch()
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
let trackerSeq = 0
let copyResetTimer = null
let isUnmounted = false

async function loadNotices() {
  const seq = ++noticeListSeq
  loading.value = true
  try {
    const res = await api.get('/governance/notices')
    if (seq !== noticeListSeq) return
    notices.value = (Array.isArray(res?.notices) ? res.notices : []).map(normalizeNotice)
  } catch (err) {
    if (seq === noticeListSeq) notifyError('加载通知失败', err, '网络似乎开小差了，请稍后重试')
  } finally {
    if (seq === noticeListSeq) loading.value = false
  }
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

async function openUnreadTracker(notice) {
  if (!canTrackUnread.value) return
  const seq = ++trackerSeq
  Object.assign(tracker, {
    notice, visible: true, loading: true, copied: false, unreadList: [], readList: [], activeTab: 'UNREAD',
  })
  try {
    const res = await api.get(`/governance/notices/${notice.notice_id}/unread`)
    if (seq !== trackerSeq) return
    tracker.unreadList = Array.isArray(res?.unread_students) ? res.unread_students : []
    tracker.readList = Array.isArray(res?.read_records) ? res.read_records : []
    if (!tracker.unreadList.length && tracker.readList.length) tracker.activeTab = 'READ'
  } catch (err) {
    if (seq === trackerSeq) notifyError('加载阅读情况失败', err, '请稍后重试')
  } finally {
    if (seq === trackerSeq) tracker.loading = false
  }
}

watch(() => tracker.visible, (visible) => {
  if (!visible) {
    trackerSeq += 1
    tracker.loading = false
  }
})

watch(() => isCommittee.value || isTeacher.value, (isAdmin) => {
  if (!isAdmin) {
    if (viewMode.value === 'table') viewMode.value = getDefaultViewMode()
    tracker.visible = false
    if (activeFilter.value !== 'ALL' && activeFilter.value !== 'UNCONFIRMED') activeFilter.value = 'ALL'
  }
}, { immediate: true })

async function copyUnreadNames() {
  if (!canTrackUnread.value || !tracker.unreadList.length || !tracker.notice) return
  const text = buildNoticeReminderText({ notice: tracker.notice, unreadList: tracker.unreadList })
  const copied = await copyToClipboard(text)
  if (isUnmounted) return
  if (copied) {
    tracker.copied = true
    pushToast({ type: 'success', title: '提醒文案已复制', message: '已按宿舍整理好，可直接粘贴到班级群' })
    if (copyResetTimer !== null) window.clearTimeout(copyResetTimer)
    copyResetTimer = window.setTimeout(() => {
      copyResetTimer = null
      if (!isUnmounted) tracker.copied = false
    }, 2200)
  } else {
    pushToast({ type: 'info', title: '请手动复制提醒文案', message: text })
  }
}

function handleGlobalKeydown(e) {
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return
  const target = e.target
  const tag = String(target?.tagName || '').toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || target?.isContentEditable) return
  if (target?.closest?.('[aria-modal="true"], [role="dialog"]')) return
  if (readerModal.visible || showPublishModal.value || deleteModal.visible || tracker.visible) return
  if (typeof document !== 'undefined' && document.querySelector('[aria-modal="true"]')) return
  const inputEl = searchInputRef.value
  if (!inputEl) return
  e.preventDefault()
  inputEl.focus()
}

onMounted(() => {
  if (typeof window !== 'undefined') window.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  isUnmounted = true
  noticeListSeq += 1
  trackerSeq += 1
  applyDebouncedSearch.cancel()
  disconnectDocObserver()
  if (readProgressRaf && typeof window !== 'undefined') {
    window.cancelAnimationFrame(readProgressRaf)
    readProgressRaf = 0
  }
  if (typeof window !== 'undefined') window.removeEventListener('keydown', handleGlobalKeydown)
  if (copyResetTimer !== null) {
    window.clearTimeout(copyResetTimer)
    copyResetTimer = null
  }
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
    if (tracker.visible && Number(tracker.notice?.notice_id) === Number(target.notice_id)) tracker.visible = false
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
      tracker.visible = false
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
    notices.value = []
    selectedNoticeId.value = null
    showPublishModal.value = false
    editingNotice.value = null
    deleteModal.visible = false
    deleteModal.notice = null
    readerModal.visible = false
    tracker.visible = false
    clearSearch()
    triggerNoticeReload()
  }
})
</script>

<template>
  <div class="page-stack notices-view">
    <header class="notice-head">
      <div class="head-title-wrap">
        <h1 class="display-title">班级通知</h1>
        <span class="ed-tag is-tech">深圳大学人工智能特色班</span>
      </div>
      <div class="head-right">
        <template v-if="isCommittee || isTeacher">
          <span class="admin-head-meta mono-meta">全班平均签收率 {{ formatPercent(avgReadRate) }}</span>
          <span v-if="isCommittee && personalUnconfirmedCount > 0" class="ed-tag is-accent head-status-pill">
            <BellRing :size="14" aria-hidden="true" /><span>本人待确认 {{ personalUnconfirmedCount }} 条</span>
          </span>
        </template>
        <span
          v-else
          class="ed-tag head-status-pill"
          :class="personalUnconfirmedCount > 0 ? 'is-accent' : 'is-jade'"
        >
          <BellRing v-if="personalUnconfirmedCount > 0" :size="14" aria-hidden="true" />
          <CheckCircle2 v-else :size="14" aria-hidden="true" />
          <span>待我确认 {{ personalUnconfirmedCount }} 条</span>
        </span>
        <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--accent" @click="openPublishModal">
          <Plus :size="15" aria-hidden="true" /><span>发布通知</span>
        </button>
      </div>
    </header>

    <section v-if="featuredNotice && viewMode !== 'split'" class="szu-red-spotlight" aria-label="重要必读通知焦点">
      <div class="spotlight-main">
        <div class="spotlight-badges">
          <span class="ed-tag is-accent-solid">{{ isPendingItem(featuredNotice) ? '必读待签' : '置顶必读' }}</span>
          <span v-if="featuredNotice.is_pinned" class="ed-tag is-brass">
            <Pin :size="12" aria-hidden="true" />置顶
          </span>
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
          <span v-if="isStudentOverdue(featuredNotice)" class="ed-tag is-accent">请尽快补签确认</span>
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
          <span v-if="!isTeacher && featuredNotice.isConfirmed" class="ed-tag is-jade confirmed-stamp">
            <CheckCircle2 :size="15" aria-hidden="true" /><span>本人已确认收到</span>
          </span>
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
      <EditorialTabs v-model="activeFilter" :items="filterTabs" class="filter-tabs" />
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
            class="ed-input search-input notice-search-input"
            placeholder="搜索标题、正文或发布人（/）…"
          />
          <button v-if="searchInput" type="button" class="search-clear-btn" aria-label="清空搜索" @click="clearSearch">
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

    <section aria-label="班级通知列表">
      <Transition name="notice-view-swap" mode="out-in">
        <SkeletonLoader
          v-if="loading && !notices.length"
          key="loading"
          :variant="viewMode === 'table' ? 'table' : viewMode === 'cards' ? 'card-grid' : 'split-pane'"
          :count="4"
          label="正在加载班级通知"
        />

        <div v-else-if="!filteredNotices.length" key="empty" class="empty-surface">
          <EmptyState variant="document" :title="emptyNoticeCopy.title" :description="emptyNoticeCopy.description" compact>
            <template v-if="hasActiveFilter" #action>
              <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetNoticeFilters">查看全部通知</button>
            </template>
          </EmptyState>
        </div>

        <div v-else-if="viewMode === 'split'" key="split" class="split-reader-shell">
          <aside class="split-queue-pane" aria-label="通知队列列表">
            <div class="split-queue-head">
              <div class="split-queue-head-left">
                <span class="split-queue-heading">通知目录</span>
                <Transition name="receipt-chip-swap" mode="out-in">
                  <span v-if="!isTeacher && queuePendingCount > 0" key="queue-pending" class="ed-tag is-accent queue-pending-tag mono-meta">
                    待签 {{ queuePendingCount }}
                  </span>
                </Transition>
              </div>
              <span class="split-queue-count mono-meta text-muted">{{ filteredNotices.length }} 条</span>
            </div>
            <div ref="queueScrollRef" class="split-queue-scroll">
              <button
                v-for="n in filteredNotices"
                :key="n.notice_id"
                :data-notice-id="n.notice_id"
                type="button"
                class="split-queue-item"
                :class="[
                  cardLevelClass(n),
                  {
                    'is-selected': selectedNotice && Number(selectedNotice.notice_id) === Number(n.notice_id),
                    'is-pending-unread': !isTeacher && n.require_confirm && !n.isConfirmed,
                  },
                ]"
                :aria-current="selectedNotice && Number(selectedNotice.notice_id) === Number(n.notice_id) ? 'true' : undefined"
                @click="selectNotice(n)"
              >
                <div class="split-queue-top">
                  <div class="split-queue-badges">
                    <Transition name="unread-dot-fade">
                      <span
                        v-if="!isTeacher && n.require_confirm && !n.isConfirmed"
                        class="split-unread-dot"
                        title="待确认收到"
                        aria-label="待确认"
                      />
                    </Transition>
                    <StatusBadge
                      :tone="levelBadgeTone(n.notice_level)"
                      :label="n.notice_level === 'URGENT' ? '紧急' : n.notice_level === 'IMPORTANT' ? '重要' : '常规'"
                      size="sm"
                    />
                    <StatusBadge v-if="n.is_pinned" tone="accent" size="sm"><Pin :size="10" aria-hidden="true" />置顶</StatusBadge>
                  </div>
                  <span class="split-queue-state mono-meta">
                    <Transition name="receipt-chip-swap" mode="out-in">
                      <template v-if="!isTeacher">
                        <span v-if="n.isConfirmed" key="confirmed" class="text-jade">已确认</span>
                        <span v-else-if="n.require_confirm" key="pending" :class="n.isOverdue ? 'text-danger' : 'text-accent'">
                          {{ n.isOverdue ? '已逾期' : '待确认' }}
                        </span>
                        <span v-else key="info" class="text-muted">传阅</span>
                      </template>
                      <span v-else key="teacher-ratio" :class="rateToneText(n)">{{ n.readCount }}/{{ n.totalTarget }}</span>
                    </Transition>
                  </span>
                </div>

                <div class="split-queue-title" :title="n.title">{{ n.title }}</div>

                <div class="split-queue-meta">
                  <span class="split-queue-issuer" :title="n.publisherName">{{ n.publisherName }}</span>
                  <span class="split-meta-sep" aria-hidden="true">·</span>
                  <span class="split-queue-date mono-meta" :title="`发布时间：${formatDateTime(n.published_at)}`">{{ formatShortDate(n.published_at) }}</span>
                  <template v-if="n.require_confirm && n.confirm_deadline">
                    <span class="split-meta-sep" aria-hidden="true">·</span>
                    <span
                      class="split-queue-deadline mono-meta"
                      :class="(isStudentOverdue(n) || isAdminOverdue(n)) ? 'is-overdue' : ''"
                      :title="`确认截止：${formatDateTime(n.confirm_deadline)}`"
                    >
                      截止 {{ formatShortDate(n.confirm_deadline) }}
                    </span>
                  </template>
                </div>
              </button>
            </div>
          </aside>

          <article v-if="selectedNotice" class="split-doc-pane" aria-label="通知正文阅读窗格">
            <div
              class="split-reading-progress"
              :class="{ 'is-complete': !docScrollable || readingProgress >= 0.995, 'is-static-full': !docScrollable }"
              aria-hidden="true"
            >
              <span
                class="split-reading-progress-fill"
                :style="{ '--read-progress': readingProgress.toFixed(4) }"
              />
            </div>

            <div ref="docScrollRef" class="split-doc-scroll" @scroll.passive="handleDocScroll">
              <Transition name="notice-doc-swap" mode="out-in" @after-enter="handleDocSwapEntered">
                <div :key="selectedNotice.notice_id" class="split-doc-sticky">
                  <div class="split-doc-toolbar">
                    <div class="split-doc-pos">
                      <span class="mono-meta text-muted whitespace-nowrap">第 {{ selectedNoticeIndex + 1 }} / {{ filteredNotices.length }} 条</span>
                      <span class="ed-tag is-muted split-doc-cat" :title="selectedNotice.category_tag">{{ selectedNotice.category_tag }}</span>
                    </div>
                    <div class="split-doc-stepper">
                      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="!hasPrevNotice" @click="stepSelectedNotice(-1)">
                        <ChevronLeft :size="14" aria-hidden="true" /><span>上一条</span>
                      </button>
                      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="!hasNextNotice" @click="stepSelectedNotice(1)">
                        <span>下一条</span><ChevronRight :size="14" aria-hidden="true" />
                      </button>
                    </div>
                  </div>

                  <header class="split-doc-header">
                    <div class="split-doc-badges">
                      <StatusBadge :tone="levelBadgeTone(selectedNotice.notice_level)" :label="LEVEL_LABEL_MAP[selectedNotice.notice_level] || '常规通知'" size="sm" />
                      <StatusBadge v-if="selectedNotice.is_pinned" tone="accent" size="sm"><Pin :size="11" aria-hidden="true" />置顶必读</StatusBadge>
                      <Transition name="receipt-chip-swap" mode="out-in">
                        <template v-if="!isTeacher">
                          <StatusBadge v-if="selectedNotice.isConfirmed" key="doc-confirmed" tone="jade" dot label="已确认收到" size="sm" />
                          <StatusBadge
                            v-else-if="selectedNotice.require_confirm"
                            key="doc-pending"
                            :tone="selectedNotice.isOverdue ? 'accent' : 'brass'"
                            dot
                            :label="selectedNotice.isOverdue ? '已逾期待签' : '待确认收到'"
                            size="sm"
                          />
                          <StatusBadge v-else key="doc-info" tone="muted" label="普通传阅" size="sm" />
                        </template>
                        <StatusBadge
                          v-else
                          key="doc-teacher"
                          :tone="selectedNotice.unreadCount === 0 ? 'jade' : 'accent'"
                          dot
                          :label="selectedNotice.unreadCount === 0 ? '全员已读' : `待签 ${selectedNotice.unreadCount} 人`"
                          size="sm"
                        />
                      </Transition>
                    </div>

                    <h2 class="split-doc-title">{{ selectedNotice.title }}</h2>

                    <div class="split-doc-byline">
                      <span>发布人：<strong class="byline-author">{{ selectedNotice.publisherName }}</strong></span>
                      <span class="text-muted" aria-hidden="true">·</span>
                      <span>发布时间：<span class="mono-meta">{{ formatDateTime(selectedNotice.published_at) }}</span></span>
                      <template v-if="selectedNotice.require_confirm && selectedNotice.confirm_deadline">
                        <span class="text-muted" aria-hidden="true">·</span>
                        <span class="byline-deadline" :class="(isStudentOverdue(selectedNotice) || isAdminOverdue(selectedNotice)) ? 'is-overdue' : ''">
                          确认截止：<span class="mono-meta">{{ formatDateTime(selectedNotice.confirm_deadline) }}</span>
                        </span>
                      </template>
                    </div>
                  </header>

                  <div class="split-doc-body md-prose" v-html="selectedNoticeHtml" />

                  <Transition name="receipt-state-swap" mode="out-in">
                    <div v-if="!isTeacher && !selectedNotice.isConfirmed" key="confirm-form" class="split-confirm-box">
                      <div class="split-confirm-fields">
                        <label :for="`split-remark-${selectedNotice.notice_id}`" class="sr-only">确认回执附言</label>
                        <input
                          :id="`split-remark-${selectedNotice.notice_id}`"
                          v-model="remarkInputs[selectedNotice.notice_id]"
                          name="split_confirm_remark"
                          type="text"
                          autocomplete="off"
                          class="ed-input split-remark-input"
                          placeholder="回执附言（选填，例如：收到，将按时提交材料…）"
                          :disabled="confirmingId === selectedNotice.notice_id"
                          @keyup.enter.prevent="handleConfirmReceipt(selectedNotice)"
                        />
                        <button
                          type="button"
                          class="ed-btn ed-btn--accent"
                          :disabled="confirmingId === selectedNotice.notice_id"
                          :aria-busy="confirmingId === selectedNotice.notice_id"
                          @click="handleConfirmReceipt(selectedNotice)"
                        >
                          <Check :size="15" aria-hidden="true" />
                          <span>{{ confirmingId === selectedNotice.notice_id ? '确认提交中…' : '确认收到通知' }}</span>
                        </button>
                      </div>
                    </div>

                    <div v-else-if="!isTeacher && selectedNotice.isConfirmed" key="confirm-done" class="reader-receipt-note">
                      <CheckCircle2 :size="15" aria-hidden="true" />
                      <span>已确认收到通知{{ selectedNotice.myReadTime ? `（确认时间：${formatDateTime(selectedNotice.myReadTime)}）` : '' }}</span>
                    </div>
                  </Transition>

                  <footer v-if="canTrackUnread || canPublishNotice" class="split-admin-bar">
                    <div class="split-admin-progress">
                      <div class="progress-meta mono-meta">
                        <span class="cell-strong">全班签收 {{ selectedNotice.readCount }} / {{ selectedNotice.totalTarget }} 人</span>
                        <span :class="rateToneText(selectedNotice)">{{ formatPercent(selectedNotice.readRatePct) }}</span>
                      </div>
                      <div class="ed-bar-track">
                        <div class="ed-bar-fill" :class="barTone(selectedNotice)" :style="{ width: `${Math.min(100, selectedNotice.readRatePct)}%` }" />
                      </div>
                    </div>

                    <div class="split-admin-actions">
                      <button v-if="canTrackUnread" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="openUnreadTracker(selectedNotice)">
                        {{ selectedNotice.unreadCount > 0 ? `查看未读名单 (${selectedNotice.unreadCount})` : '查看未读名单' }}
                      </button>
                      <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="openEditModal(selectedNotice)">
                        <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                      </button>
                      <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--ghost ed-btn--sm btn-danger-ghost" @click="openDeleteConfirm(selectedNotice)">
                        <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                      </button>
                    </div>
                  </footer>
                </div>
              </Transition>
            </div>
          </article>
        </div>

        <div v-else-if="viewMode === 'cards' || !(isCommittee || isTeacher)" key="cards" class="bento-notice-grid">
        <article
          v-for="(n, idx) in filteredNotices"
          :key="n.notice_id"
          class="notice-bento-card stagger-item"
          :class="cardLevelClass(n)"
          :style="{ '--i': Math.min(idx, 10) }"
        >
          <div class="bento-card-strip">
            <div class="strip-left">
              <StatusBadge :tone="levelBadgeTone(n.notice_level)" :label="LEVEL_LABEL_MAP[n.notice_level] || '常规通知'" size="sm" />
              <span class="strip-cat-text" :title="n.category_tag">{{ n.category_tag }}</span>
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
              <span class="text-muted" aria-hidden="true">·</span>
              <span class="whitespace-nowrap">{{ formatDateTime(n.published_at) }}</span>
              <template v-if="n.require_confirm && n.confirm_deadline">
                <span class="text-muted" aria-hidden="true">·</span>
                <span class="byline-deadline whitespace-nowrap" :class="(isStudentOverdue(n) || isAdminOverdue(n)) ? 'is-overdue' : ''">
                  截止 {{ formatDateTime(n.confirm_deadline) }}
                </span>
              </template>
            </div>

            <p class="bento-preview" :title="cleanPreviewText(n.content)" @click="openNoticeReader(n)">{{ cleanPreviewText(n.content) }}</p>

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
        <table class="ed-table notice-summary-table">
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
              <th scope="col">发布/截止时间</th>
              <th scope="col">全班已读进度</th>
              <th scope="col">{{ isTeacher ? '签收状态' : '我的状态' }}</th>
              <th scope="col" class="col-actions">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="n in filteredNotices"
              :key="n.notice_id"
              :class="{ 'is-row-priority': isPriorityNotice(n), 'is-row-unread': isPendingItem(n) && !isPriorityNotice(n) }"
            >
              <td class="col-title">
                <div class="table-title-line">
                  <StatusBadge v-if="n.is_pinned" tone="accent" size="sm" class="badge-noshrink"><Pin :size="11" aria-hidden="true" />置顶</StatusBadge>
                  <button type="button" class="cell-strong table-title-btn" :title="n.title" @click="openNoticeReader(n)">{{ n.title }}</button>
                </div>
                <div class="table-sub-line text-muted" :title="n.require_confirm ? `${n.category_tag} · 需确认` : n.category_tag">
                  <span>{{ n.category_tag }}</span>
                  <span v-if="n.require_confirm">· 需确认</span>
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
                  <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="openNoticeReader(n)">阅读详情</button>
                  <button
                    v-if="!isTeacher && !n.isConfirmed"
                    type="button"
                    class="ed-btn ed-btn--sm"
                    :class="n.notice_level === 'URGENT' || n.isOverdue ? 'ed-btn--accent' : 'ed-btn--ink'"
                    :disabled="confirmingId === n.notice_id"
                    :aria-busy="confirmingId === n.notice_id"
                    @click="handleConfirmReceipt(n)"
                  >
                    {{ confirmingId === n.notice_id ? '提交中…' : '确认收到' }}
                  </button>
                  <button v-if="canTrackUnread" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="openUnreadTracker(n)">
                    {{ n.unreadCount > 0 ? `未读名单 / 催办 (${n.unreadCount})` : '已读名单' }}
                  </button>
                  <template v-if="canPublishNotice">
                    <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="openEditModal(n)">
                      <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                    </button>
                    <button type="button" class="ed-btn ed-btn--ghost ed-btn--sm btn-danger-ghost" @click="openDeleteConfirm(n)">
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

    <BaseDrawer v-if="canTrackUnread" v-model="tracker.visible" title="未读同学名单与催办" :subtitle="tracker.notice?.title || ''" width="640px">
      <template #header-actions>
        <button v-if="tracker.unreadList.length" type="button" class="ed-btn ed-btn--outline ed-btn--sm" title="按宿舍分组生成礼貌群提醒文案" @click="copyUnreadNames">
          <Check v-if="tracker.copied" :size="13" aria-hidden="true" /><Copy v-else :size="13" aria-hidden="true" /><span>{{ tracker.copied ? '已复制' : '复制未读提醒' }}</span>
        </button>
      </template>
      <EditorialTabs v-model="tracker.activeTab" :items="trackerTabs" class="drawer-tabs" />
      <div v-if="tracker.loading" class="drawer-loading" aria-busy="true"><div v-for="i in 3" :key="i" class="skeleton row-skel" /></div>
      <template v-else-if="tracker.activeTab === 'UNREAD'">
        <EmptyState v-if="!tracker.unreadList.length" variant="ledger" title="全班同学都已确认阅读" compact />
        <div v-else class="ed-table-wrap">
          <table class="ed-table">
            <thead><tr><th>学号</th><th>姓名</th><th>宿舍</th><th>联系电话</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="s in tracker.unreadList" :key="s.student_id || s.student_no">
                <td class="mono-meta text-secondary whitespace-nowrap">{{ s.student_no }}</td>
                <td class="cell-strong whitespace-nowrap" :title="s.real_name || s.student_name">{{ s.real_name || s.student_name }}</td>
                <td class="text-secondary whitespace-nowrap" :title="s.dorm_room || '—'">{{ s.dorm_room || '—' }}</td>
                <td class="mono-meta text-secondary whitespace-nowrap">{{ s.phone || '—' }}</td>
                <td class="whitespace-nowrap"><StatusBadge :tone="isTrue(s.is_overdue) ? 'accent' : 'brass'" :label="isTrue(s.is_overdue) ? '已逾期' : '待确认'" dot size="sm" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
      <template v-else>
        <EmptyState v-if="!tracker.readList.length" variant="ledger" title="还没有同学确认阅读" compact />
        <div v-else class="ed-table-wrap">
          <table class="ed-table">
            <thead><tr><th>学号</th><th>姓名</th><th>确认时间</th><th>确认留言</th></tr></thead>
            <tbody>
              <tr v-for="r in tracker.readList" :key="r.student_id || r.student_no">
                <td class="mono-meta text-secondary whitespace-nowrap">{{ r.student_no }}</td>
                <td class="cell-strong whitespace-nowrap" :title="r.real_name || r.student_name">{{ r.real_name || r.student_name }}</td>
                <td class="mono-meta text-secondary whitespace-nowrap">{{ formatDateTime(r.read_time) }}</td>
                <td class="text-secondary drawer-remark-cell" :title="r.confirm_remark || '已确认阅读'">{{ r.confirm_remark || '已确认阅读' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </BaseDrawer>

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
.notice-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  border-bottom: 2px solid var(--hairline-strong);
}

.head-title-wrap,
.head-right {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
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

.head-status-pill {
  padding: 5px 12px;
  font-size: 13px;
}

.szu-red-spotlight {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px;
  padding: 22px 26px;
  background-color: #FAF6F7;
  color: var(--ink-primary);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-sm);
}

.spotlight-main {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.spotlight-badges,
.split-doc-badges,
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
  padding: 6px 12px;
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
  padding-right: 28px;
}

.search-clear-btn {
  position: absolute;
  right: 7px;
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-muted);
  cursor: pointer;
  transition: color 140ms var(--ease-snap);
}

.search-clear-btn:hover {
  color: var(--ink-primary);
}

.split-reader-shell {
  display: grid;
  grid-template-columns: minmax(320px, 37%) minmax(0, 63%);
  border: 1px solid var(--hairline-strong);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-xs);
  min-width: 0;
}

.split-queue-pane {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background-color: var(--bg-canvas);
  border-right: 1px solid var(--hairline-strong);
}

.split-queue-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 16px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
  min-width: 0;
}

.split-queue-head-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.split-queue-heading {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
  letter-spacing: 0.03em;
  white-space: nowrap;
}

.queue-pending-tag,
.split-queue-count,
.split-doc-cat,
.badge-noshrink {
  flex-shrink: 0;
  white-space: nowrap;
}

.queue-pending-tag {
  padding: 1px 7px;
  font-size: 11.5px;
}

.split-queue-scroll {
  max-height: min(72vh, 720px);
  overflow-y: auto;
  overscroll-behavior: contain;
  scroll-behavior: smooth;
  display: flex;
  flex-direction: column;
}

.split-queue-item {
  width: 100%;
  min-width: 0;
  text-align: left;
  padding: 14px 16px 14px 18px;
  background-color: var(--surface-card);
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 7px;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial);
}

.split-queue-item:last-child { border-bottom: none; }
.split-queue-item.is-pending-unread { background-color: #FCF7F9; box-shadow: inset 2px 0 0 var(--accent); }
.split-queue-item:hover { background-color: var(--surface-hover); }
.split-queue-item.is-selected {
  background-color: var(--tech-blue-soft);
  box-shadow: inset 2px 0 0 var(--tech-blue);
  border-bottom-color: var(--tech-blue-border);
}
.split-queue-item.is-selected.is-pending-unread { box-shadow: inset 2px 0 0 var(--accent); }

.split-queue-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.split-queue-badges {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  min-width: 0;
  flex: 1;
}

.split-queue-badges :deep(.status-badge) {
  flex-shrink: 0;
  white-space: nowrap;
}

.split-unread-dot {
  width: 8px;
  height: 8px;
  background-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(122, 12, 53, 0.16);
  flex-shrink: 0;
  transform-origin: center;
}

.unread-dot-fade-enter-active,
.unread-dot-fade-leave-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.unread-dot-fade-enter-from,
.unread-dot-fade-leave-to {
  opacity: 0;
  transform: scale(0.25);
}

.receipt-chip-swap-enter-active {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.receipt-chip-swap-leave-active {
  transition:
    opacity 110ms var(--ease-in-fast),
    transform 110ms var(--ease-in-fast);
}

.receipt-chip-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 3px, 0);
}

.receipt-chip-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -3px, 0);
}

.receipt-state-swap-enter-active {
  transition:
    opacity 220ms var(--ease-editorial),
    transform 240ms var(--ease-editorial);
}

.receipt-state-swap-leave-active {
  transition:
    opacity 130ms var(--ease-in-fast),
    transform 130ms var(--ease-in-fast);
}

.receipt-state-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 6px, 0);
}

.receipt-state-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.notice-doc-swap-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.notice-doc-swap-leave-active {
  transition:
    opacity 115ms var(--ease-in-fast),
    transform 115ms var(--ease-in-fast);
}

.notice-doc-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.notice-doc-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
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

.split-queue-state {
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.split-queue-title {
  min-width: 0;
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.44;
  color: var(--ink-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: break-word;
  transition: color 180ms var(--ease-editorial);
}

.split-queue-item.is-pending-unread .split-queue-title { font-weight: 700; }
.split-queue-item.is-selected .split-queue-title { font-weight: 700; color: var(--tech-blue); }

.split-queue-meta {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
  min-width: 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.split-queue-issuer {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 600;
  color: var(--ink-secondary);
}

.split-meta-sep,
.split-queue-date,
.split-queue-deadline {
  flex-shrink: 0;
  white-space: nowrap;
}

.split-queue-deadline,
.byline-deadline { font-weight: 600; color: var(--brass); }
.split-queue-deadline.is-overdue,
.byline-deadline.is-overdue { color: var(--accent); }

.split-doc-pane {
  position: relative;
  display: flex;
  flex-direction: column;
  max-height: min(calc(72vh + 45px), 765px);
  background-color: var(--surface-card);
  min-width: 0;
}

.split-reading-progress {
  position: relative;
  z-index: 4;
  flex-shrink: 0;
  width: 100%;
  height: 2px;
  background-color: var(--border-subtle);
  overflow: hidden;
}

.split-reading-progress-fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  transform: scaleX(var(--read-progress, 0));
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 52%, var(--brass-bright) 100%);
  will-change: transform;
  transition:
    transform 80ms linear,
    opacity 200ms var(--ease-editorial);
}

.split-reading-progress.is-static-full .split-reading-progress-fill {
  opacity: 0.56;
}

.split-doc-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 22px 26px 26px;
}

.split-doc-sticky {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.split-doc-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-subtle);
  min-width: 0;
}

.split-doc-pos {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.split-doc-stepper,
.split-admin-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.split-doc-header {
  display: flex;
  flex-direction: column;
  gap: 11px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-default);
}

.split-doc-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 23px;
  font-weight: 700;
  line-height: 1.34;
  color: var(--ink-primary);
  overflow-wrap: break-word;
}

.split-doc-byline,
.bento-byline {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.split-doc-body {
  min-height: 160px;
  max-width: 72ch;
  overflow-wrap: break-word;
}

.split-doc-body :deep(.md-p:last-child) { margin-bottom: 0; }

.split-confirm-box {
  padding: 15px 18px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
}

.split-confirm-fields {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.split-remark-input {
  flex: 1 1 240px;
  min-width: 0;
  background-color: var(--surface-card);
}

.split-admin-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px 18px;
  flex-wrap: wrap;
  padding: 14px 18px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
}

.split-admin-progress {
  flex: 1 1 220px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bento-notice-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  min-width: 0;
}

.empty-surface,
.notice-table-wrap {
  border: 1px solid var(--hairline-strong);
  background-color: var(--bg-elevated);
}

.notice-bento-card {
  --notice-top: var(--border-default);
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--notice-top);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  transition:
    border-color 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.notice-bento-card.is-level-urgent { --notice-top: var(--accent); }
.notice-bento-card.is-level-important { --notice-top: var(--brass); }

.notice-bento-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-strong);
  border-top-color: var(--notice-top);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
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
.strip-cat-text { font-size: 12.5px; font-weight: 500; color: var(--ink-secondary); white-space: nowrap; flex-shrink: 0; }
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
  cursor: pointer;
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

.reader-receipt-note {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 11px 15px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
  color: var(--jade);
  font-size: 14px;
  font-weight: 600;
}

.reader-receipt-note :deep(svg) { flex-shrink: 0; }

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
  background-color: var(--bg-canvas);
}

.notice-summary-table tbody td {
  padding: 11px 8px;
  font-size: 13.5px;
}

.notice-summary-table tbody tr:last-child td { border-bottom: none; }
.notice-summary-table tbody tr.is-row-priority td { background-color: var(--accent-soft); }
.notice-summary-table tbody tr.is-row-unread td { background-color: var(--brass-soft); }
.notice-summary-table tbody tr:hover td { background-color: var(--bg-surface); }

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
  display: block;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  margin-top: 3px;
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

.drawer-remark-cell { overflow-wrap: break-word; }
.drawer-loading { padding: 20px; display: flex; flex-direction: column; gap: 12px; }
.row-skel { height: 64px; }
.drawer-tabs { margin-bottom: 16px; }
.cell-strong { font-weight: 600; color: var(--ink-primary); }

@media (min-width: 1240px) {
  .split-doc-scroll { padding: 24px 32px 28px; }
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
  .notice-search-input { width: 204px; }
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

@media (max-width: 1023px) {
  .split-reader-shell { grid-template-columns: minmax(0, 1fr); }
  .split-queue-pane { border-right: none; border-bottom: 1px solid var(--hairline-strong); }
  .split-queue-scroll { max-height: 320px; }
  .split-doc-pane { max-height: none; }
  .split-reading-progress { display: none; }
  .split-doc-scroll { overflow-y: visible; }
}

@media (max-width: 860px) {
  .szu-red-spotlight { grid-template-columns: minmax(0, 1fr); padding: 20px; }
  .spotlight-cta-col { flex-direction: row; flex-wrap: wrap; min-width: 0; }
  .bento-notice-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 680px) {
  .search-wrap, .search-input { width: 100%; }
  .split-doc-scroll { padding: 18px 16px; }
  .bento-card-body, .bento-card-foot { padding-left: 16px; padding-right: 16px; }
}

@media (prefers-reduced-motion: reduce) {
  .notice-bento-card,
  .split-queue-item,
  .split-queue-title,
  .split-reading-progress-fill,
  .search-clear-btn,
  .table-title-btn,
  .spotlight-title-btn,
  .bento-title-btn,
  .unread-dot-fade-enter-active,
  .unread-dot-fade-leave-active,
  .receipt-chip-swap-enter-active,
  .receipt-chip-swap-leave-active,
  .receipt-state-swap-enter-active,
  .receipt-state-swap-leave-active,
  .notice-doc-swap-enter-active,
  .notice-doc-swap-leave-active,
  .notice-view-swap-enter-active,
  .notice-view-swap-leave-active {
    transition-duration: 0.01ms !important;
  }
  .notice-bento-card:hover { transform: none; }
  .notice-doc-swap-enter-from,
  .notice-doc-swap-leave-to,
  .notice-view-swap-enter-from,
  .notice-view-swap-leave-to,
  .receipt-chip-swap-enter-from,
  .receipt-chip-swap-leave-to,
  .receipt-state-swap-enter-from,
  .receipt-state-swap-leave-to,
  .unread-dot-fade-enter-from,
  .unread-dot-fade-leave-to {
    transform: none;
  }
  .split-queue-scroll { scroll-behavior: auto; }
}
</style>
