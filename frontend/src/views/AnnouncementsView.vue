<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, defineAsyncComponent, h } from 'vue'
import {
  Search, X, Plus, RefreshCw, Eye, ArrowRight, LayoutGrid, Table2, Pencil, Trash2, FileText,
  ArrowUpDown, ArrowUp, ArrowDown,
} from 'lucide-vue-next'
import api, { authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh, getCappedStaggerMs } from '../composables/useMotion'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { useTableSort } from '../composables/useTableSort'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  formatDate, formatDateTime, formatDateRange, formatMoneyCompact,
  formatNumber, formatPercent, truncateText, extractErrorMessage, debounce,
} from '../utils/format'
import { renderEditorialMarkdown } from '../utils/markdown'
import { SZU_PALETTE, PAPER_TOOLTIP_BASE, escapeTooltipHtml } from '../utils/themePalette'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import BaseDrawer from '../components/ui/BaseDrawer.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import ActivitySummarySection from '../components/announcements/ActivitySummarySection.vue'
import AnnouncementFormModals from '../components/announcements/AnnouncementFormModals.vue'

const AsyncChartSkeleton = {
  render() {
    return h(SkeletonLoader, {
      variant: 'list',
      count: 3,
      label: '正在加载公告统计图表',
    })
  },
}

const EChartCanvas = defineAsyncComponent({
  loader: () => import('../components/ui/EChartCanvas.vue'),
  loadingComponent: AsyncChartSkeleton,
  delay: 80,
})

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['refresh-user'])

const { resolvedUser, isCommittee, isTeacher, myDisplayName } = useCurrentUser(() => props.currentUser)

const canPublishAnnouncement = computed(() => isCommittee.value)
const canManageSummaries = computed(() => isCommittee.value)

const GRADE_LABEL_MAP = { 1: '2024级', 2: '2025级', 3: '2026级' }

const activeClassId = computed(() => {
  const cid = Number(authState.activeClassId || resolvedUser.value?.active_class_id || resolvedUser.value?.class_id || 1)
  return Number.isFinite(cid) && cid > 0 ? cid : 1
})

const activeGradeLabel = computed(() => {
  if (GRADE_LABEL_MAP[activeClassId.value]) return GRADE_LABEL_MAP[activeClassId.value]
  const match = String(resolvedUser.value?.class_name || '').match(/(20\d{2})\s*级/)
  return match ? `${match[1]}级` : '2024级'
})

const activeClassDisplay = computed(() => `${activeGradeLabel.value}人工智能（IEEE荣誉班）`)

const TYPE_META = {
  RULE: { short: '班规公约', full: '班规公约', tone: 'tech', stripTheme: 'is-ai-navy', color: SZU_PALETTE.aiBlue },
  HONOR: { short: '同学喜讯', full: '同学喜讯', tone: 'accent', stripTheme: 'is-szu-wine', color: SZU_PALETTE.szuRed },
  PUBLICITY: { short: '班务公示', full: '班务公示', tone: 'brass', stripTheme: 'is-szu-wine', color: SZU_PALETTE.szuGoldMetal },
  SUMMARY_BULLETIN: { short: '月度小结', full: '月度小结', tone: 'jade', stripTheme: 'is-ai-navy', color: SZU_PALETTE.aiCyan },
}

const typeMeta = (t) => TYPE_META[String(t || 'SUMMARY_BULLETIN').toUpperCase()] || TYPE_META.SUMMARY_BULLETIN
const isFeatured = (item) => Number(item?.is_featured) === 1 || item?.is_featured === true
const plainExcerpt = (item, maxLen = 135) => {
  const raw = String(item?.summary_excerpt || '').trim()
  return raw || truncateText(String(item?.content || '').replace(/[#*>`|_\[\]()-]/g, ' ').replace(/\s+/g, ' ').trim(), maxLen)
}
const estimateReadMinutes = (text) => Math.max(1, Math.ceil(String(text || '').replace(/\s+/g, '').length / 360))

const loading = ref(false)
const summariesLoading = ref(false)
const announcementsError = ref('')
const summariesError = ref('')
const announcements = ref([])
const activitySummaries = ref([])
const pendingSummaryActivities = ref([])
const viewMode = ref('editorial')
const typeFilter = ref('ALL')
const searchInput = ref('')
const searchKeyword = ref('')
const searchInputRef = ref(null)
const leadBannerRef = ref(null)
const leadSpotRef = ref(null)

useDraftingSpotlight(leadBannerRef, leadSpotRef, { damping: 0.16, activeOpacity: 1 })

const readerOpen = ref(false)
const readerLoading = ref(false)
const readerArticle = ref(null)
const publishOpen = ref(false)
const submittingPub = ref(false)
const editingAnnouncement = ref(null)
const deleteConfirmOpen = ref(false)
const deletingAnnouncement = ref(false)
const deleteTarget = ref(null)
const summaryReaderOpen = ref(false)
const summaryReaderItem = ref(null)
const summaryModalOpen = ref(false)
const submittingSummary = ref(false)
const summaryModalMode = ref('create')
const summaryTarget = ref(null)

const applyDebouncedSearch = debounce((val) => {
  searchKeyword.value = String(val || '').trim()
}, 160)

watch(searchInput, (val) => {
  const trimmed = String(val || '').trim()
  if (!trimmed) {
    applyDebouncedSearch.cancel()
    searchKeyword.value = ''
    return
  }
  applyDebouncedSearch(trimmed)
})

let announcementsFetchSeq = 0
let summariesFetchSeq = 0
let detailFetchSeq = 0
let isUnmounted = false

const isSummaryTab = computed(() => typeFilter.value === 'ACTIVITY_SUMMARIES')
const isHubLoading = computed(() => (isSummaryTab.value ? summariesLoading.value : loading.value))

watch(() => isCommittee.value || isTeacher.value, (isAdmin) => {
  if (!isAdmin) viewMode.value = 'editorial'
}, { immediate: true })

const categoryCounts = computed(() => {
  const counts = { RULE: 0, HONOR: 0, PUBLICITY: 0, SUMMARY_BULLETIN: 0 }
  for (const a of announcements.value) {
    const k = String(a.announcement_type || 'SUMMARY_BULLETIN').toUpperCase()
    if (k in counts) counts[k] += 1
  }
  return counts
})

const categoryTabs = computed(() => [
  { key: 'ALL', label: '全部公告', count: announcements.value.length },
  { key: 'RULE', label: '班规公约', count: categoryCounts.value.RULE },
  { key: 'HONOR', label: '同学喜讯', count: categoryCounts.value.HONOR },
  { key: 'PUBLICITY', label: '班务公示', count: categoryCounts.value.PUBLICITY },
  { key: 'SUMMARY_BULLETIN', label: '月度小结', count: categoryCounts.value.SUMMARY_BULLETIN },
  { key: 'ACTIVITY_SUMMARIES', label: '活动复盘总结', count: activitySummaries.value.length },
])

function buildDonutCenterLabel(total) {
  return {
    show: true,
    position: 'center',
    formatter: () => `{num|${total}}\n{cap|公告总数}`,
    rich: {
      num: { fontFamily: 'Newsreader, Georgia, serif', fontSize: 22, fontWeight: 600, color: SZU_PALETTE.inkPrimary, lineHeight: 24 },
      cap: { fontFamily: 'JetBrains Mono, Consolas, monospace', fontSize: 12, color: SZU_PALETTE.inkMuted, lineHeight: 16 },
    },
  }
}

const columnPieOption = computed(() => {
  const total = announcements.value.length
  const counts = categoryCounts.value
  const rawItems = [
    { name: '同学喜讯', value: counts.HONOR, color: SZU_PALETTE.szuRed },
    { name: '班规公约', value: counts.RULE, color: SZU_PALETTE.aiBlue },
    { name: '班务公示', value: counts.PUBLICITY, color: SZU_PALETTE.szuGoldMetal },
    { name: '月度小结', value: counts.SUMMARY_BULLETIN, color: SZU_PALETTE.aiCyan },
  ]
  const countMap = Object.fromEntries(rawItems.map((d) => [d.name, d.value]))
  const firstActiveIdx = rawItems.findIndex((d) => d.value > 0)
  const seriesData =
    total === 0
      ? [
          ...rawItems.map((d) => ({ name: d.name, value: 0, itemStyle: { color: d.color, borderRadius: 0 }, label: { show: false } })),
          { name: '__EMPTY__', value: 1, silent: true, tooltip: { show: false }, itemStyle: { color: SZU_PALETTE.mutedBg, borderRadius: 0 }, label: buildDonutCenterLabel(0) },
        ]
      : rawItems.map((d, idx) => ({
          name: d.name,
          value: d.value,
          itemStyle: { color: d.color, borderColor: SZU_PALETTE.elevatedBg, borderWidth: 2, borderRadius: 0 },
          label: idx === firstActiveIdx ? buildDonutCenterLabel(total) : { show: false },
        }))

  const colorMap = Object.fromEntries(rawItems.map((d) => [d.name, d.color]))

  return {
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'item',
      confine: true,
      formatter: (params) => {
        if (params.name === '__EMPTY__') return ''
        const val = Number(params.value ?? 0)
        const pct = total > 0 ? Math.round((val / total) * 100) : 0
        const swatchColor = colorMap[params.name] || SZU_PALETTE.aiBlue
        return (
          `<div style="display:flex;align-items:center;gap:7px;font-weight:600;color:${SZU_PALETTE.inkPrimary};margin-bottom:4px">` +
          `<span style="display:inline-block;width:8px;height:8px;background:${swatchColor};flex-shrink:0"></span>` +
          `<span>${escapeTooltipHtml(params.name)}</span></div>` +
          `<div style="color:${SZU_PALETTE.inkSecondary};font-family:'JetBrains Mono',Consolas,monospace;font-variant-numeric:tabular-nums">` +
          `归档 <strong style="color:${swatchColor};margin:0 2px">${val}</strong> 篇（${pct}%）</div>`
        )
      },
    },
    legend: {
      orient: 'vertical',
      left: '50%',
      top: 'middle',
      icon: 'rect',
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 10,
      selectedMode: false,
      data: rawItems.map((d) => d.name),
      formatter: (name) => {
        const val = countMap[name] ?? 0
        const pct = total > 0 ? Math.round((val / total) * 100) : 0
        return `{name|${name}}  {num|${val} 篇 (${pct}%)}`
      },
      textStyle: {
        rich: {
          name: { fontSize: 12, color: SZU_PALETTE.inkSecondary, width: 56 },
          num: { fontFamily: 'JetBrains Mono, Consolas, monospace', fontSize: 11.5, fontWeight: 600, color: SZU_PALETTE.inkPrimary },
        },
      },
    },
    series: [{
      name: '公告栏目构成',
      type: 'pie',
      radius: ['52%', '78%'],
      center: ['25%', '50%'],
      avoidLabelOverlap: false,
      emphasis: { scale: total > 0, scaleSize: 4, label: { show: false } },
      labelLine: { show: false },
      data: seriesData,
    }],
  }
})

const topHotAnnouncements = computed(() =>
  [...announcements.value]
    .sort((a, b) => Number(b.view_count ?? 0) - Number(a.view_count ?? 0) || Number(isFeatured(b)) - Number(isFeatured(a)) || Number(b.announcement_id ?? 0) - Number(a.announcement_id ?? 0))
    .slice(0, 5),
)

const totalViewCount = computed(() => announcements.value.reduce((sum, item) => sum + Number(item?.view_count ?? 0), 0))
const maxViewCount = computed(() => Math.max(1, announcements.value.reduce((acc, item) => Math.max(acc, Number(item?.view_count ?? 0)), 0)))
const topRankFirstId = computed(() => topHotAnnouncements.value[0]?.announcement_id ?? null)

const heatBarScale = (views) => {
  const count = Number(views ?? 0)
  if (count <= 0) return '0'
  return Math.min(1, Math.max(0.08, count / maxViewCount.value)).toFixed(4)
}

function getAnnouncementStaggerStyle(index, stepMs = 38, maxMs = 280) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, stepMs, maxMs)}ms` }
}

function isReadingArticle(item) {
  return Boolean(
    readerOpen.value &&
      readerArticle.value &&
      item &&
      Number(readerArticle.value.announcement_id) === Number(item.announcement_id),
  )
}

const shortBarTitle = (title, rank) => `0${rank} ${truncateText(title || '未命名公告', 12)}`

const hotRankBarOption = computed(() => {
  const topList = topHotAnnouncements.value
  if (topList.length === 0) {
    return {
      grid: { top: 12, right: 36, bottom: 14, left: 16, containLabel: true },
      xAxis: { type: 'value', minInterval: 1, axisLabel: { color: SZU_PALETTE.inkMuted, fontSize: 12 }, splitLine: { lineStyle: { color: SZU_PALETTE.gridLine, type: 'dashed' } } },
      yAxis: { type: 'category', data: ['暂无公告数据'], axisTick: { show: false }, axisLine: { lineStyle: { color: SZU_PALETTE.axisLine } }, axisLabel: { color: SZU_PALETTE.inkMuted, fontSize: 12 } },
      series: [{ type: 'bar', barMaxWidth: 16, data: [{ value: 0, itemStyle: { color: SZU_PALETTE.mutedBg, borderRadius: 0 } }] }],
    }
  }
  return {
    tooltip: {
      ...PAPER_TOOLTIP_BASE,
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24, 47, 83, 0.05)' } },
      formatter: (list) => {
        const d = (Array.isArray(list) ? list[0] : list)?.data
        if (!d) return ''
        const accentColor = d.rank === 1 ? SZU_PALETTE.szuRed : SZU_PALETTE.aiBlue
        return (
          `<div style="font-weight:600;color:${SZU_PALETTE.inkPrimary};padding-bottom:6px;margin-bottom:6px;border-bottom:1px solid rgba(13,37,76,0.1);max-width:280px;white-space:normal;line-height:1.45">` +
          `<span style="font-family:'JetBrains Mono',Consolas,monospace;color:${accentColor};margin-right:6px">NO.${d.rank}</span>${escapeTooltipHtml(d.fullTitle)}</div>` +
          `<div style="display:flex;align-items:baseline;justify-content:space-between;gap:16px;color:${SZU_PALETTE.inkSecondary};font-size:12px;font-variant-numeric:tabular-nums">` +
          `<span>${escapeTooltipHtml(d.categoryLabel)} · ${escapeTooltipHtml(d.authorName)}</span>` +
          `<span style="font-family:'JetBrains Mono',Consolas,monospace;white-space:nowrap">阅读 <strong style="color:${accentColor}">${d.value}</strong> 次</span></div>` +
          `<div style="color:${SZU_PALETTE.inkMuted};font-size:11px;margin-top:4px">点击柱条直接阅读全文</div>`
        )
      },
    },
    grid: { top: 8, right: 54, bottom: 8, left: 8, containLabel: true },
    xAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 3,
      axisLabel: { color: SZU_PALETTE.inkMuted, fontSize: 11.5, fontFamily: 'JetBrains Mono, Consolas, monospace' },
      splitLine: { lineStyle: { color: SZU_PALETTE.gridLine, type: 'dashed' } },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      triggerEvent: true,
      data: topList.map((item, idx) => shortBarTitle(item.title, idx + 1)),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: SZU_PALETTE.axisLine } },
      axisLabel: {
        fontSize: 12,
        color: (val, idx) => (idx === 0 ? SZU_PALETTE.szuRed : SZU_PALETTE.inkPrimary),
        fontWeight: (val, idx) => (idx === 0 ? 600 : 400),
      },
    },
    series: [{
      name: '阅读热度',
      type: 'bar',
      barMaxWidth: 16,
      cursor: 'pointer',
      data: topList.map((item, idx) => ({
        value: Number(item.view_count ?? 0),
        rank: idx + 1,
        announcementId: item.announcement_id,
        fullTitle: item.title || '班级公告',
        categoryLabel: typeMeta(item.announcement_type).full,
        authorName: item.author_name || '班委',
        itemStyle: { color: idx === 0 ? SZU_PALETTE.szuRed : SZU_PALETTE.aiBlue, borderRadius: 0 },
        label: {
          show: true,
          position: 'right',
          color: idx === 0 ? SZU_PALETTE.szuRed : SZU_PALETTE.inkSecondary,
          fontWeight: idx === 0 ? 700 : 500,
          fontSize: 11.5,
          fontFamily: 'JetBrains Mono, Consolas, monospace',
        },
      })),
    }],
  }
})

function handleHotChartClick(params) {
  if (!params) return
  let target = null
  const targetId = params?.data?.announcementId
  if (targetId !== undefined && targetId !== null) {
    target = announcements.value.find((a) => Number(a.announcement_id) === Number(targetId))
  } else if (typeof params?.dataIndex === 'number' && topHotAnnouncements.value[params.dataIndex]) {
    target = topHotAnnouncements.value[params.dataIndex]
  } else if (params?.componentType === 'yAxis' && typeof params?.value === 'string') {
    const rankMatch = /^0(\d)\s/.exec(params.value)
    if (rankMatch) target = topHotAnnouncements.value[Number(rankMatch[1]) - 1]
  }
  if (target) openArticleReader(target)
}

const filteredList = computed(() => {
  if (isSummaryTab.value) return []
  const kw = searchKeyword.value.toLowerCase()
  return announcements.value.filter((a) => {
    if (typeFilter.value !== 'ALL' && String(a.announcement_type || '').toUpperCase() !== typeFilter.value) return false
    return !kw || `${a.title || ''} ${a.summary_excerpt || ''} ${a.content || ''} ${a.author_name || ''}`.toLowerCase().includes(kw)
  })
})

const {
  sortKey: tableSortKey,
  sortDir: tableSortDir,
  sortedRows: sortedTableList,
  toggleSort: toggleTableSort,
  getAriaSort: getTableAriaSort,
  resetSort: resetTableSort,
} = useTableSort(filteredList, {
  defaultKey: '',
  defaultDir: 'desc',
  accessors: {
    published_at: (row) => {
      const raw = row?.published_at
      if (!raw) return 0
      if (typeof raw === 'number') return raw
      const ts = Date.parse(String(raw).trim().replace(' ', 'T'))
      return Number.isFinite(ts) ? ts : 0
    },
    view_count: (row) => Number(row?.view_count ?? 0),
  },
})

const leadFeatured = computed(() => filteredList.value.find(isFeatured) || filteredList.value[0] || null)
const bentoArticles = computed(() => {
  const lead = leadFeatured.value
  return lead ? filteredList.value.filter((a) => Number(a.announcement_id) !== Number(lead.announcement_id)) : []
})

const hasActiveFilter = computed(() => (isSummaryTab.value ? Boolean(searchKeyword.value) : typeFilter.value !== 'ALL' || Boolean(searchKeyword.value)))

const readerSubtitle = computed(() => {
  const art = readerArticle.value
  return art ? `${art.author_position || '班委'} · ${art.author_name || '班委'} · 发布于 ${formatDateTime(art.published_at)}` : ''
})
const readerHtml = computed(() => renderEditorialMarkdown(readerArticle.value?.content || ''))

const summaryReaderSubtitle = computed(() => {
  const item = summaryReaderItem.value
  return item ? `撰稿班委：${item.author_position || '班委'} · ${item.author_name || '班委'} · 归档于 ${formatDateTime(item.published_at)}` : ''
})
const summaryReaderHtml = computed(() => renderEditorialMarkdown(summaryReaderItem.value?.summary_content || ''))

function clearSearch(refocus = false) {
  applyDebouncedSearch.cancel()
  searchInput.value = ''
  searchKeyword.value = ''
  if (refocus) searchInputRef.value?.focus()
}

function resetFilters() {
  clearSearch()
  if (!isSummaryTab.value) typeFilter.value = 'ALL'
}

async function fetchAnnouncementsData(seq = ++announcementsFetchSeq) {
  loading.value = true
  announcementsError.value = ''
  try {
    const res = await api.get('/governance/announcements')
    if (isUnmounted || seq !== announcementsFetchSeq) return
    const raw = Array.isArray(res) ? res : res?.announcements || res?.items || []
    announcements.value = Array.isArray(raw) ? raw : []
  } catch (err) {
    if (isUnmounted || seq !== announcementsFetchSeq) return
    const msg = extractErrorMessage(err, '网络或服务异常，请稍后重试')
    announcementsError.value = msg || '加载班级公告失败，请检查网络后重试'
    if (msg) pushToast({ type: 'danger', title: '加载班级公告失败', message: msg })
  } finally {
    if (!isUnmounted && seq === announcementsFetchSeq) loading.value = false
  }
}

async function fetchSummariesData(seq = ++summariesFetchSeq) {
  summariesLoading.value = true
  summariesError.value = ''
  try {
    const res = await api.get('/activities/summaries/list')
    if (isUnmounted || seq !== summariesFetchSeq) return
    activitySummaries.value = Array.isArray(res?.summaries) ? res.summaries : []
    pendingSummaryActivities.value = Array.isArray(res?.pending_summary_activities) ? res.pending_summary_activities : []
  } catch (err) {
    if (isUnmounted || seq !== summariesFetchSeq) return
    const msg = extractErrorMessage(err, '网络或服务异常，请稍后重试')
    summariesError.value = msg || '加载活动复盘总结失败，请检查网络后重试'
    if (msg) pushToast({ type: 'danger', title: '加载活动复盘总结失败', message: msg })
  } finally {
    if (!isUnmounted && seq === summariesFetchSeq) summariesLoading.value = false
  }
}

async function loadHubData() {
  const annSeq = ++announcementsFetchSeq
  const sumSeq = ++summariesFetchSeq
  await Promise.all([fetchAnnouncementsData(annSeq), fetchSummariesData(sumSeq)])
}

function retryAnnouncements() {
  if (loading.value) return
  fetchAnnouncementsData()
}

function retrySummaries() {
  if (summariesLoading.value) return
  fetchSummariesData()
}

async function openArticleReader(item) {
  const seq = ++detailFetchSeq
  readerArticle.value = { ...item }
  readerOpen.value = true
  readerLoading.value = true
  try {
    const res = await api.get(`/governance/announcements/${item.announcement_id}`)
    if (isUnmounted || seq !== detailFetchSeq) return
    const detail = res?.announcement || res
    if (detail?.announcement_id) {
      readerArticle.value = detail
      const idx = announcements.value.findIndex((x) => Number(x.announcement_id) === Number(detail.announcement_id))
      if (idx !== -1) announcements.value[idx] = { ...announcements.value[idx], ...detail }
    }
  } catch {
  } finally {
    if (!isUnmounted && seq === detailFetchSeq) readerLoading.value = false
  }
}

function openCreateModal() {
  if (!canPublishAnnouncement.value || submittingPub.value) return
  editingAnnouncement.value = null
  publishOpen.value = true
}

function openEditModal(item) {
  if (!canPublishAnnouncement.value || !item || submittingPub.value) return
  editingAnnouncement.value = item
  publishOpen.value = true
}

async function handlePublishAnnouncement(payload) {
  if (!canPublishAnnouncement.value || submittingPub.value || !payload) return
  submittingPub.value = true
  const targetId = editingAnnouncement.value?.announcement_id
  const isEditing = Boolean(targetId)
  try {
    if (isEditing) {
      const res = await api.put(`/governance/announcements/${targetId}`, payload)
      publishOpen.value = false
      pushToast({ type: 'success', title: '公告已更新', message: res?.message || '班级公告内容已保存' })
      if (readerArticle.value && Number(readerArticle.value.announcement_id) === Number(targetId)) {
        readerArticle.value = res?.announcement || { ...readerArticle.value, ...payload }
      }
    } else {
      const res = await api.post('/governance/announcements', payload)
      publishOpen.value = false
      pushToast({ type: 'success', title: '公告已发布', message: res?.message || '已发布到班级公告栏' })
    }
    emit('refresh-user')
    await fetchAnnouncementsData()
  } catch (err) {
    const msg = extractErrorMessage(err, '请检查当前角色权限或内容长度')
    if (msg) pushToast({ type: 'danger', title: isEditing ? '更新公告失败' : '发布公告失败', message: msg })
  } finally {
    submittingPub.value = false
  }
}

function openDeleteConfirm(item) {
  if (!canPublishAnnouncement.value || !item || deletingAnnouncement.value) return
  deleteTarget.value = item
  deleteConfirmOpen.value = true
}

async function handleDeleteAnnouncement() {
  if (!canPublishAnnouncement.value || !deleteTarget.value || deletingAnnouncement.value) return
  const targetId = deleteTarget.value.announcement_id
  deletingAnnouncement.value = true
  try {
    const res = await api.delete(`/governance/announcements/${targetId}`)
    deleteConfirmOpen.value = false
    if (readerArticle.value && Number(readerArticle.value.announcement_id) === Number(targetId)) {
      readerOpen.value = false
      readerArticle.value = null
    }
    deleteTarget.value = null
    pushToast({ type: 'success', title: '公告已删除', message: res?.message || '已从班级公告栏移除' })
    emit('refresh-user')
    await fetchAnnouncementsData()
  } catch (err) {
    const msg = extractErrorMessage(err, '请稍后重试')
    if (msg) pushToast({ type: 'danger', title: '删除公告失败', message: msg })
  } finally {
    deletingAnnouncement.value = false
  }
}

function openSummaryReader(item) {
  if (!item) return
  summaryReaderItem.value = { ...item }
  summaryReaderOpen.value = true
}

function openSummaryModal(item, mode = 'create') {
  if (!canManageSummaries.value || !item || submittingSummary.value) return
  summaryModalMode.value = mode
  summaryTarget.value = item
  summaryModalOpen.value = true
}

async function handleSaveSummary({ activity_id, payload }) {
  if (!canManageSummaries.value || !activity_id || submittingSummary.value || !payload) return
  submittingSummary.value = true
  try {
    const res = await api.post(`/activities/${activity_id}/summary`, payload)
    summaryModalOpen.value = false
    pushToast({
      type: 'success',
      title: summaryModalMode.value === 'edit' ? '活动总结已更新' : '活动总结已归档',
      message: res?.message || '活动总结已保存',
    })
    emit('refresh-user')
    await fetchSummariesData()
    if (summaryReaderItem.value && Number(summaryReaderItem.value.activity_id) === Number(activity_id)) {
      const updated = activitySummaries.value.find((s) => Number(s.activity_id) === Number(activity_id))
      if (updated) summaryReaderItem.value = { ...updated }
    }
  } catch (err) {
    const msg = extractErrorMessage(err, '请检查输入字段或当前角色权限')
    if (msg) pushToast({ type: 'danger', title: '保存活动总结失败', message: msg })
  } finally {
    submittingSummary.value = false
  }
}

watch(() => authState.activeClassId, () => {
  publishOpen.value = false
  deleteConfirmOpen.value = false
  summaryModalOpen.value = false
  readerOpen.value = false
  summaryReaderOpen.value = false
  clearSearch()
  resetTableSort()
  announcementsError.value = ''
  summariesError.value = ''
  announcements.value = []
  activitySummaries.value = []
  pendingSummaryActivities.value = []
  loadHubData()
})

useRoleRefresh(() => props.currentUser, () => {
  if (!canPublishAnnouncement.value) {
    publishOpen.value = false
    deleteConfirmOpen.value = false
  }
  if (!canManageSummaries.value) summaryModalOpen.value = false
  if (!(isCommittee.value || isTeacher.value)) viewMode.value = 'editorial'
  loadHubData()
}, { delay: 80 })

const VALID_TYPE_FILTERS = new Set([
  'ALL',
  'RULE',
  'HONOR',
  'PUBLICITY',
  'SUMMARY_BULLETIN',
  'ACTIVITY_SUMMARIES',
])

function normalizeTabParam(raw) {
  const upper = String(raw || '').trim().toUpperCase()
  if (!upper) return ''
  const mapped =
    upper === 'SUMMARY' || upper === 'SUMMARIES' || upper === 'ACTIVITY_SUMMARY'
      ? 'ACTIVITY_SUMMARIES'
      : upper
  return VALID_TYPE_FILTERS.has(mapped) ? mapped : ''
}

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return

  const rawTab = ctx.tab ?? ctx.type ?? ctx.category ?? ctx.announcementType ?? ctx.announcement_type
  if (typeof rawTab === 'string' && rawTab.trim()) {
    const mapped = normalizeTabParam(rawTab)
    if (mapped) {
      typeFilter.value = mapped
    }
  }

  const rawQuery = ctx.q ?? ctx.search ?? ctx.keyword
  if (typeof rawQuery === 'string') {
    const trimmed = rawQuery.trim()
    applyDebouncedSearch.cancel()
    searchInput.value = trimmed
    searchKeyword.value = trimmed
  }
}

const initialUrlState = readUrlParams({ isTeacher: isTeacher.value })
const initialUrlTab = normalizeTabParam(initialUrlState.tab)
if (initialUrlTab) {
  typeFilter.value = initialUrlTab
}

watch(typeFilter, (val) => {
  const safe = VALID_TYPE_FILTERS.has(val) ? val : 'ALL'
  syncUrlParams(
    { tab: safe === 'ALL' ? null : safe },
    { isTeacher: isTeacher.value },
  )
})

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { immediate: true },
)

usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !publishOpen.value &&
    !deleteConfirmOpen.value &&
    !summaryModalOpen.value &&
    !readerOpen.value &&
    !summaryReaderOpen.value,
})

onMounted(() => {
  if (initialUrlState.tab && !initialUrlTab && !props.initialContext?.tab) {
    syncUrlParams({ tab: null }, { isTeacher: isTeacher.value })
  }
  loadHubData()
})

onBeforeUnmount(() => {
  isUnmounted = true
  announcementsFetchSeq += 1
  summariesFetchSeq += 1
  detailFetchSeq += 1
  applyDebouncedSearch.cancel()
})
</script>

<template>
  <div class="ann-page">
    <header class="ed-page-head ann-head clip-reveal" style="--i: 0">
      <div class="ed-page-head-main">
        <div class="ann-title-group">
          <h1 class="ed-page-title">班级公告与活动总结</h1>
          <span class="ed-tag is-accent">{{ activeClassDisplay }}</span>
        </div>
        <p class="ed-page-sub">班规公约 · 同学喜讯 · 班务公示 · 活动复盘</p>
      </div>
      <div class="ed-page-head-actions ann-head-actions">
        <span v-if="isCommittee || isTeacher" class="head-meta-pill mono-meta tabular-nums">
          {{ announcements.length }} 篇公告 · {{ activitySummaries.length }} 篇复盘 · 累计阅读 {{ totalViewCount }}
        </span>
        <span v-else class="head-meta-pill tabular-nums">
          {{ announcements.length }} 篇班级公告 · {{ activitySummaries.length }} 篇活动总结
        </span>
        <button v-if="canPublishAnnouncement" type="button" class="ed-btn ed-btn--accent" @click="openCreateModal">
          <Plus :size="15" aria-hidden="true" /><span>发布公告</span>
        </button>
        <button type="button" class="ed-icon-btn" title="刷新公告与活动总结" aria-label="刷新公告与活动总结" :disabled="isHubLoading" @click="loadHubData">
          <RefreshCw :size="15" :class="{ 'is-spinning': isHubLoading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <section v-if="isCommittee || isTeacher" class="hairline-grid ann-charts-grid clip-reveal" style="--i: 1" aria-label="班级公告栏目与阅读热度统计">
      <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--navy">
        <div class="chart-panel-head">
          <h2 class="chart-panel-title">公告栏目构成</h2>
          <span class="chart-panel-sub mono-meta tabular-nums">4 大专栏归档分布 · 活动总结 {{ activitySummaries.length }} 篇</span>
        </div>
        <EChartCanvas :option="columnPieOption" height="195px" aria-label="公告栏目构成环形图" />
      </div>

      <div class="hairline-cell hairline-cell--elevated chart-panel chart-panel--wine">
        <div class="chart-panel-head">
          <h2 class="chart-panel-title">公告阅读热度排行（Top 5）</h2>
          <span class="mono-meta text-tech">点击柱条直接阅读全文</span>
        </div>
        <EChartCanvas :option="hotRankBarOption" height="195px" aria-label="公告阅读热度排行前五条形图" @chart-click="handleHotChartClick" />
      </div>
    </section>

    <div class="filter-bar clip-reveal" style="--i: 2">
      <div class="filter-tabs"><EditorialTabs v-model="typeFilter" :items="categoryTabs" /></div>
      <div class="toolbar-right">
        <div class="search-wrap">
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <label class="sr-only" for="ann-search-input">{{ isSummaryTab ? '搜索活动复盘总结' : '搜索班级公告' }}</label>
          <input
            id="ann-search-input"
            ref="searchInputRef"
            v-model="searchInput"
            name="announcement_search"
            type="search"
            autocomplete="off"
            aria-keyshortcuts="/"
            class="ed-input search-input ann-search-input"
            :placeholder="isSummaryTab ? '搜索活动名称、亮点或撰稿人（/）…' : '搜索公告标题、正文或发布人（/）…'"
          />
          <button v-if="searchInput" type="button" class="ed-search-clear" aria-label="清空搜索" @click="clearSearch(true)">
            <X :size="13" aria-hidden="true" />
          </button>
        </div>
        <div v-if="!isSummaryTab && (isCommittee || isTeacher)" class="view-switch" role="group" aria-label="公告展示视图切换">
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'editorial' }" :aria-pressed="viewMode === 'editorial'" @click="viewMode = 'editorial'">
            <LayoutGrid :size="13" aria-hidden="true" /><span>专栏卡片</span>
          </button>
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'table' }" :aria-pressed="viewMode === 'table'" @click="viewMode = 'table'">
            <Table2 :size="13" aria-hidden="true" /><span>目录总表</span>
          </button>
        </div>
      </div>
    </div>

    <Transition name="ann-module-swap" mode="out-in">
      <div v-if="isSummaryTab" key="activity-summaries" class="ann-summaries-panel">
        <div v-if="summariesError && activitySummaries.length > 0" class="ann-error-banner" role="alert">
          <span>{{ summariesError }}</span>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="summariesLoading"
            @click="retrySummaries"
          >
            <RefreshCw :size="13" :class="{ 'is-spinning': summariesLoading }" aria-hidden="true" />
            <span>{{ summariesLoading ? '重新加载中…' : '重新加载' }}</span>
          </button>
        </div>

        <div v-if="!summariesLoading && summariesError && activitySummaries.length === 0" class="empty-frame">
          <EmptyState
            variant="document"
            code="LOAD FAILED"
            title="活动复盘总结加载失败"
            :description="summariesError"
          >
            <template #action>
              <button
                type="button"
                class="ed-btn ed-btn--ink ed-btn--sm"
                :disabled="summariesLoading"
                @click="retrySummaries"
              >
                <RefreshCw :size="14" :class="{ 'is-spinning': summariesLoading }" aria-hidden="true" />
                <span>{{ summariesLoading ? '重新加载中…' : '重新加载' }}</span>
              </button>
            </template>
          </EmptyState>
        </div>

        <ActivitySummarySection
          v-else
          :summaries="activitySummaries"
          :pending-activities="pendingSummaryActivities"
          :loading="summariesLoading"
          :search-keyword="searchKeyword"
          :can-manage-summaries="canManageSummaries"
          :is-teacher="isTeacher"
          :active-grade-label="activeGradeLabel"
          @open-reader="openSummaryReader"
          @open-summary-modal="openSummaryModal"
          @reset-filters="resetFilters"
        />
      </div>

      <div v-else key="class-announcements" class="ann-announcements-panel">
        <div v-if="announcementsError && announcements.length > 0" class="ann-error-banner" role="alert">
          <span>{{ announcementsError }}</span>
          <button
            type="button"
            class="ed-btn ed-btn--outline ed-btn--sm"
            :disabled="loading"
            @click="retryAnnouncements"
          >
            <RefreshCw :size="13" :class="{ 'is-spinning': loading }" aria-hidden="true" />
            <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
          </button>
        </div>

        <div v-if="announcements.length > 0 && hasActiveFilter" class="result-summary-bar">
          <span class="mono-meta text-secondary tabular-nums">
            当前命中 <strong>{{ filteredList.length }}</strong> / {{ announcements.length }} 篇公告
          </span>
          <button type="button" class="reset-inline-btn" @click="resetFilters">查看全部公告</button>
        </div>

        <Transition name="ann-view-swap" mode="out-in">
          <SkeletonLoader v-if="loading && announcements.length === 0" key="loading" variant="card-grid" :count="4" label="正在加载班级公告" />

          <div v-else-if="!loading && announcementsError && announcements.length === 0" key="error" class="empty-frame">
            <EmptyState
              variant="document"
              code="LOAD FAILED"
              title="班级公告加载失败"
              :description="announcementsError"
            >
              <template #action>
                <button
                  type="button"
                  class="ed-btn ed-btn--ink ed-btn--sm"
                  :disabled="loading"
                  @click="retryAnnouncements"
                >
                  <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
                  <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
                </button>
              </template>
            </EmptyState>
          </div>

          <div v-else-if="!loading && filteredList.length === 0" key="empty" class="empty-frame">
            <EmptyState
              variant="document"
              :title="hasActiveFilter ? '没有找到相关公告' : '目前还没有班级公告'"
              :description="hasActiveFilter ? '试试切换分类或清空搜索词，查看全部公告' : '有新班规公约、同学喜讯或班务公示发布时会显示在这里'"
            >
              <template v-if="hasActiveFilter" #action>
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetFilters">查看全部公告</button>
              </template>
            </EmptyState>
          </div>

          <div v-else-if="viewMode === 'editorial' || !(isCommittee || isTeacher)" key="editorial" class="ann-editorial-stack">
            <article
              v-if="leadFeatured"
              ref="leadBannerRef"
              class="szu-editorial-banner ann-card-stagger"
              :class="{ 'is-reading': isReadingArticle(leadFeatured) }"
              :style="getAnnouncementStaggerStyle(0, 38, 280)"
              tabindex="0"
              role="button"
              :aria-pressed="isReadingArticle(leadFeatured)"
              :aria-label="`阅读精选公告：${leadFeatured.title}`"
              @click="openArticleReader(leadFeatured)"
              @keydown.enter.self.prevent="openArticleReader(leadFeatured)"
              @keydown.space.self.prevent="openArticleReader(leadFeatured)"
            >
              <div ref="leadSpotRef" class="editorial-lead-spotlight" aria-hidden="true" />
              <div class="editorial-lead-main">
            <div class="editorial-meta-row">
              <StatusBadge tone="accent" size="sm" :label="isFeatured(leadFeatured) ? '精选置顶' : '本期头条'" />
              <span class="ed-tag" :class="`is-${typeMeta(leadFeatured.announcement_type).tone}`">{{ typeMeta(leadFeatured.announcement_type).full }}</span>
              <span v-if="isCommittee || isTeacher" class="mono-meta lead-views-badge">
                <Eye :size="13" aria-hidden="true" /> {{ leadFeatured.view_count ?? 0 }}
              </span>
            </div>

            <h2 class="editorial-headline" :title="leadFeatured.title">{{ leadFeatured.title }}</h2>
            <p class="editorial-lead-copy" :title="plainExcerpt(leadFeatured, 260)">{{ plainExcerpt(leadFeatured, 175) }}</p>

            <div class="editorial-byline">
              <span :title="`${leadFeatured.author_position || '班委'} · ${leadFeatured.author_name || '班委'}`">{{ leadFeatured.author_position || '班委' }} · {{ leadFeatured.author_name || '班委' }}</span>
              <span aria-hidden="true">·</span>
              <span class="mono-meta whitespace-nowrap">{{ formatDate(leadFeatured.published_at) }}</span>
              <span aria-hidden="true">·</span>
              <span class="read-time-meta mono-meta tabular-nums">
                约 {{ estimateReadMinutes(leadFeatured.content || leadFeatured.summary_excerpt) }} 分钟阅读
              </span>
            </div>
          </div>

          <div class="editorial-lead-wing">
            <div class="wing-top-meta">
              <span class="wing-college">深圳大学人工智能学院</span>
              <span class="wing-sub">{{ activeClassDisplay }}</span>
            </div>

            <div class="wing-actions">
              <div v-if="canPublishAnnouncement" class="wing-admin-row">
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click.stop="openEditModal(leadFeatured)">
                  <Pencil :size="13" aria-hidden="true" /><span>编辑公告</span>
                </button>
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm btn-danger-outline" @click.stop="openDeleteConfirm(leadFeatured)">
                  <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                </button>
              </div>
              <button type="button" class="ed-btn ed-btn--accent btn-editorial-read" @click.stop="openArticleReader(leadFeatured)">
                <span>阅读全文</span><ArrowRight :size="15" class="cta-arrow" aria-hidden="true" />
              </button>
            </div>
          </div>
        </article>

        <section v-if="bentoArticles.length > 0" class="bento-magazine-grid" aria-label="班级公告专栏卡片">
          <article
            v-for="(item, idx) in bentoArticles"
            :key="item.announcement_id"
            class="magazine-bento-card ann-card-stagger"
            :class="[typeMeta(item.announcement_type).stripTheme, { 'is-reading': isReadingArticle(item), 'is-featured-card': isFeatured(item) }]"
            :style="getAnnouncementStaggerStyle(idx + 1, 38, 280)"
            tabindex="0"
            role="button"
            :aria-pressed="isReadingArticle(item)"
            :aria-label="`阅读公告：${item.title}`"
            @click="openArticleReader(item)"
            @keydown.enter.self.prevent="openArticleReader(item)"
            @keydown.space.self.prevent="openArticleReader(item)"
          >
            <div class="mag-card-strip">
              <div class="mag-strip-left">
                <span class="ed-tag" :class="`is-${typeMeta(item.announcement_type).tone}`">{{ typeMeta(item.announcement_type).full }}</span>
                <StatusBadge v-if="isFeatured(item)" tone="brass" size="sm" label="精选" />
              </div>
              <div class="mag-strip-right">
                <span class="read-time-meta mono-meta tabular-nums">约 {{ estimateReadMinutes(item.content || item.summary_excerpt) }} 分钟</span>
                <span class="mag-date mono-meta">{{ formatDate(item.published_at) }}</span>
              </div>
            </div>

            <div class="mag-card-body">
              <h3 class="mag-card-title" :title="item.title">{{ item.title }}</h3>
              <p class="mag-card-excerpt" :title="plainExcerpt(item, 240)">{{ plainExcerpt(item, 130) }}</p>
            </div>

            <footer class="mag-card-foot">
              <span class="mag-author" :title="`${item.author_position || '班委'} · ${item.author_name || '班委'}`">{{ item.author_position || '班委' }} · {{ item.author_name || '班委' }}</span>
              <div class="card-foot-actions">
                <button v-if="canPublishAnnouncement" type="button" class="ed-icon-btn card-mini-btn" title="编辑公告" aria-label="编辑公告" @click.stop="openEditModal(item)">
                  <Pencil :size="13" aria-hidden="true" />
                </button>
                <button v-if="canPublishAnnouncement" type="button" class="ed-icon-btn card-mini-btn card-mini-btn--danger" title="删除公告" aria-label="删除公告" @click.stop="openDeleteConfirm(item)">
                  <Trash2 :size="13" aria-hidden="true" />
                </button>
                <span class="mag-read-cta"><span>阅读全文</span><ArrowRight :size="15" class="mag-arrow" aria-hidden="true" /></span>
              </div>
            </footer>
          </article>
        </section>
          </div>

          <section v-else-if="isCommittee || isTeacher" key="table" class="ann-table-section" aria-label="班级公告归档总表">
        <div class="ed-table-wrap ann-table-wrap">
          <table class="ed-table ed-table--clickable ann-table">
            <colgroup>
              <col class="ann-col-title" />
              <col class="ann-col-cat" />
              <col class="ann-col-author" />
              <col class="ann-col-date" />
              <col class="ann-col-heat" />
              <col :class="canPublishAnnouncement ? 'ann-col-ops' : 'ann-col-ops-ro'" />
            </colgroup>
            <thead>
              <tr>
                <th>公告标题</th>
                <th>所属栏目</th>
                <th>发布人</th>
                <th :aria-sort="getTableAriaSort('published_at')">
                  <button
                    type="button"
                    class="th-sort-btn"
                    :class="{ 'is-sorted': tableSortKey === 'published_at' }"
                    @click="toggleTableSort('published_at')"
                  >
                    <span>发布时间</span>
                    <ArrowUp v-if="tableSortKey === 'published_at' && tableSortDir === 'asc'" :size="12" class="th-sort-ico" aria-hidden="true" />
                    <ArrowDown v-else-if="tableSortKey === 'published_at' && tableSortDir === 'desc'" :size="12" class="th-sort-ico" aria-hidden="true" />
                    <ArrowUpDown v-else :size="12" class="th-sort-ico is-idle" aria-hidden="true" />
                  </button>
                </th>
                <th :aria-sort="getTableAriaSort('view_count')">
                  <button
                    type="button"
                    class="th-sort-btn"
                    :class="{ 'is-sorted': tableSortKey === 'view_count' }"
                    @click="toggleTableSort('view_count')"
                  >
                    <span>阅读量</span>
                    <ArrowUp v-if="tableSortKey === 'view_count' && tableSortDir === 'asc'" :size="12" class="th-sort-ico" aria-hidden="true" />
                    <ArrowDown v-else-if="tableSortKey === 'view_count' && tableSortDir === 'desc'" :size="12" class="th-sort-ico" aria-hidden="true" />
                    <ArrowUpDown v-else :size="12" class="th-sort-ico is-idle" aria-hidden="true" />
                  </button>
                </th>
                <th class="col-ops">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(art, idx) in sortedTableList"
                :key="art.announcement_id"
                class="ann-table-row ann-row-stagger"
                :class="{ 'is-featured-row': isFeatured(art), 'is-reading': isReadingArticle(art) }"
                :style="getAnnouncementStaggerStyle(idx, 24, 216)"
                tabindex="0"
                :aria-label="`阅读公告：${art.title}`"
                @click="openArticleReader(art)"
                @keydown.enter.self.prevent="openArticleReader(art)"
                @keydown.space.self.prevent="openArticleReader(art)"
              >
                <td>
                  <div class="table-title-cell">
                    <div class="table-title-line">
                      <StatusBadge v-if="isFeatured(art)" tone="accent" size="sm" label="精选" />
                      <strong class="table-art-title" :title="art.title">{{ art.title }}</strong>
                    </div>
                    <p class="table-art-excerpt" :title="plainExcerpt(art, 180)">{{ plainExcerpt(art, 84) }}</p>
                  </div>
                </td>
                <td class="whitespace-nowrap">
                  <span class="ed-tag" :class="`is-${typeMeta(art.announcement_type).tone}`">{{ typeMeta(art.announcement_type).full }}</span>
                </td>
                <td>
                  <div class="table-author-cell">
                    <span class="author-name cell-truncate" :title="art.author_name || '班委'">{{ art.author_name || '班委' }}</span>
                    <span v-if="art.author_position" class="author-pos mono-meta text-muted cell-truncate" :title="art.author_position">{{ art.author_position }}</span>
                  </div>
                </td>
                <td class="mono-meta whitespace-nowrap text-secondary">{{ formatDate(art.published_at) }}</td>
                <td>
                  <div class="heat-cell">
                    <span class="mono-meta heat-num"><Eye :size="12" aria-hidden="true" /><span>{{ art.view_count ?? 0 }}</span></span>
                    <div class="heat-track" aria-hidden="true">
                      <span class="heat-fill" :class="{ 'is-top': Number(art.announcement_id) === Number(topRankFirstId) }" :style="{ transform: `scaleX(${heatBarScale(art.view_count)})` }" />
                    </div>
                  </div>
                </td>
                <td class="col-ops">
                  <div class="table-action-row">
                    <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click.stop="openArticleReader(art)"><span>阅读</span></button>
                    <button v-if="canPublishAnnouncement" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click.stop="openEditModal(art)">
                      <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                    </button>
                    <button v-if="canPublishAnnouncement" type="button" class="ed-btn ed-btn--outline ed-btn--sm btn-danger-outline" @click.stop="openDeleteConfirm(art)">
                      <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
          </section>
        </Transition>
      </div>
    </Transition>

    <BaseDrawer v-model="readerOpen" width="740px" :title="readerArticle?.title || '公告详情'" :subtitle="readerSubtitle">
      <template #header-actions>
        <StatusBadge v-if="readerArticle && isFeatured(readerArticle)" tone="accent" size="sm" label="精选" />
        <span v-if="readerArticle" class="ed-tag" :class="`is-${typeMeta(readerArticle.announcement_type).tone}`">{{ typeMeta(readerArticle.announcement_type).full }}</span>
        <span v-if="readerArticle" class="ed-tag is-muted mono-meta tabular-nums">
          约 {{ estimateReadMinutes(readerArticle.content || readerArticle.summary_excerpt) }} 分钟阅读
        </span>
        <span v-if="readerArticle && (isCommittee || isTeacher)" class="meta-views mono-meta">
          <Eye :size="13" aria-hidden="true" />{{ readerArticle.view_count ?? 0 }}
        </span>
      </template>
      <article v-if="readerArticle" class="reader-prose">
        <p v-if="readerArticle.summary_excerpt" class="reader-lead">{{ readerArticle.summary_excerpt }}</p>
        <SkeletonLoader v-if="readerLoading && !readerArticle.content" variant="list" :count="4" label="正在加载公告正文" />
        <div v-else class="md-prose" v-html="readerHtml" />
      </article>
      <template #footer>
        <span class="drawer-archive-note mono-meta">深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室 · {{ activeGradeLabel }}特色班</span>
        <div class="drawer-footer-actions">
          <button v-if="canPublishAnnouncement && readerArticle" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="openEditModal(readerArticle)">
            <Pencil :size="13" aria-hidden="true" /><span>编辑公告</span>
          </button>
          <button v-if="canPublishAnnouncement && readerArticle" type="button" class="ed-btn ed-btn--outline ed-btn--sm btn-danger-outline" @click="openDeleteConfirm(readerArticle)">
            <Trash2 :size="13" aria-hidden="true" /><span>删除公告</span>
          </button>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="readerOpen = false">关闭</button>
        </div>
      </template>
    </BaseDrawer>

    <BaseDrawer
      v-model="summaryReaderOpen"
      width="760px"
      :title="summaryReaderItem?.activity_title || summaryReaderItem?.title || '活动复盘总结'"
      :subtitle="summaryReaderSubtitle"
    >
      <template #header-actions>
        <span v-if="summaryReaderItem" class="ed-tag is-tech">{{ summaryReaderItem.category_name || '班级活动' }}</span>
        <span v-if="summaryReaderItem" class="ed-tag is-jade tabular-nums">满意度 {{ formatNumber(summaryReaderItem.satisfaction_score, 1) }} / 5.0</span>
        <span v-if="summaryReaderItem" class="ed-tag is-muted mono-meta tabular-nums">
          约 {{ estimateReadMinutes(summaryReaderItem.summary_content || summaryReaderItem.highlights) }} 分钟阅读
        </span>
      </template>

      <article v-if="summaryReaderItem" class="reader-prose">
        <div class="summary-drawer-kpis">
          <div class="summary-kpi-cell ann-card-stagger" :style="getAnnouncementStaggerStyle(0, 40, 180)"><span class="kpi-label">实际到场人数</span><strong class="kpi-val mono-meta tabular-nums">{{ summaryReaderItem.actual_participants ?? 0 }} 人</strong></div>
          <div class="summary-kpi-cell ann-card-stagger" :style="getAnnouncementStaggerStyle(1, 40, 180)"><span class="kpi-label">活动出勤率</span><strong class="kpi-val mono-meta tabular-nums">{{ formatPercent(summaryReaderItem.attendance_rate) }}</strong></div>
          <div class="summary-kpi-cell ann-card-stagger" :style="getAnnouncementStaggerStyle(2, 40, 180)"><span class="kpi-label">实际决算支出</span><strong class="kpi-val mono-meta tabular-nums">{{ formatMoneyCompact(summaryReaderItem.actual_expense) }}</strong></div>
          <div class="summary-kpi-cell ann-card-stagger" :style="getAnnouncementStaggerStyle(3, 40, 180)"><span class="kpi-label">参与满意度</span><strong class="kpi-val mono-meta tabular-nums">{{ formatNumber(summaryReaderItem.satisfaction_score, 1) }} / 5.0</strong></div>
        </div>

        <div class="summary-drawer-meta">
          <span><strong>举办时间：</strong>{{ formatDateRange(summaryReaderItem.start_time, summaryReaderItem.end_time) }}</span>
          <span :title="summaryReaderItem.location || '校内场地'"><strong>活动地点：</strong>{{ summaryReaderItem.location || '校内场地' }}</span>
          <span v-if="summaryReaderItem.attachment_name" :title="summaryReaderItem.attachment_name"><FileText :size="13" aria-hidden="true" /> <strong>归档材料：</strong>{{ summaryReaderItem.attachment_name }}</span>
        </div>

        <p v-if="summaryReaderItem.highlights" class="reader-lead"><strong>活动亮点摘要：</strong>{{ summaryReaderItem.highlights }}</p>
        <div class="md-prose" v-html="summaryReaderHtml" />
      </article>

      <template #footer>
        <span class="drawer-archive-note mono-meta">深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室 · {{ activeGradeLabel }}特色班</span>
        <div class="drawer-footer-actions">
          <button v-if="canManageSummaries && summaryReaderItem" type="button" class="ed-btn ed-btn--accent ed-btn--sm" @click="openSummaryModal(summaryReaderItem, 'edit')">
            <Pencil :size="13" aria-hidden="true" /><span>编辑总结</span>
          </button>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="summaryReaderOpen = false">关闭</button>
        </div>
      </template>
    </BaseDrawer>

    <AnnouncementFormModals
      v-model:publish-open="publishOpen"
      v-model:delete-confirm-open="deleteConfirmOpen"
      v-model:summary-modal-open="summaryModalOpen"
      :can-publish-announcement="canPublishAnnouncement"
      :can-manage-summaries="canManageSummaries"
      :my-display-name="myDisplayName"
      :active-grade-label="activeGradeLabel"
      :type-meta-map="TYPE_META"
      :submitting-pub="submittingPub"
      :editing-announcement="editingAnnouncement"
      :deleting-announcement="deletingAnnouncement"
      :delete-target="deleteTarget"
      :submitting-summary="submittingSummary"
      :summary-modal-mode="summaryModalMode"
      :summary-target="summaryTarget"
      @submit-announcement="handlePublishAnnouncement"
      @confirm-delete="handleDeleteAnnouncement"
      @submit-summary="handleSaveSummary"
    />
  </div>
</template>

<style scoped>
.ann-page { display: flex; flex-direction: column; gap: 26px; min-width: 0; }

.ann-head { align-items: flex-end; }
.ann-title-group { display: inline-flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ann-head-actions { align-items: center; }

.head-meta-pill {
  padding: 6px 12px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 13px;
  font-weight: 600;
}

.ann-charts-grid { grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.15fr); }
.toolbar-right { display: inline-flex; align-items: center; gap: 10px; padding-bottom: 8px; flex-wrap: wrap; }
.ann-search-input { padding-right: 34px; }

.result-summary-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 14px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  font-size: 13px;
}

.reset-inline-btn { font-size: 12.5px; font-weight: 600; color: var(--tech-blue); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.reset-inline-btn:hover { color: var(--accent); }
.empty-frame, .ann-table-wrap { border: 1px solid var(--border-default); background-color: var(--surface-card); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }

.ann-announcements-panel,
.ann-summaries-panel,
.ann-editorial-stack {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}

.ann-error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 12px 16px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
}

.ann-module-swap-enter-active,
.ann-view-swap-enter-active {
  transition:
    opacity 210ms var(--ease-editorial),
    transform 230ms var(--ease-editorial);
}

.ann-module-swap-leave-active,
.ann-view-swap-leave-active {
  transition:
    opacity 125ms var(--ease-in-fast),
    transform 125ms var(--ease-in-fast);
}

.ann-module-swap-enter-from,
.ann-view-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.ann-module-swap-leave-to,
.ann-view-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.ann-card-stagger,
.ann-row-stagger {
  animation: annStaggerReveal 300ms var(--ease-out-expo) both;
  animation-delay: var(--stagger-delay, 0ms);
}

@keyframes annStaggerReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 9px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.szu-editorial-banner {
  position: relative;
  overflow: hidden;
  isolation: isolate;
  display: grid;
  grid-template-columns: minmax(0, 1.42fr) minmax(260px, 0.58fr);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent-border);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  cursor: pointer;
  min-width: 0;
  transition:
    transform 240ms var(--ease-out-expo),
    box-shadow 260ms var(--ease-editorial),
    border-color 200ms var(--ease-editorial);
}

.szu-editorial-banner::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -1px;
  right: -1px;
  height: 2px;
  z-index: 3;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 58%, var(--brass-bright) 100%);
  transform: scaleX(0.38);
  transform-origin: left center;
  pointer-events: none;
  transition: transform 300ms var(--ease-out-expo);
}

.editorial-lead-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 1;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    460px circle at var(--mx, 50%) var(--my, 50%),
    var(--spotlight-warm) 0%,
    var(--spotlight-wine) 40%,
    transparent 72%
  );
}

.szu-editorial-banner:hover,
.szu-editorial-banner:focus-visible {
  transform: translate3d(0, -2.5px, 0);
  border-color: var(--border-shimmer-wine);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.szu-editorial-banner:hover::before,
.szu-editorial-banner:focus-visible::before,
.szu-editorial-banner.is-reading::before {
  transform: scaleX(1);
}

.szu-editorial-banner.is-reading {
  border-color: var(--accent);
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--accent),
    var(--shadow-card-lift);
}

.szu-editorial-banner:active {
  transform: translate3d(0, -0.5px, 0) scale(0.996);
}

.editorial-lead-main {
  position: relative;
  z-index: 2;
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 13px;
  min-width: 0;
}

.editorial-meta-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.lead-views-badge { display: inline-flex; align-items: center; gap: 4px; margin-left: auto; color: var(--ink-muted); font-size: 12.5px; }
.editorial-headline {
  margin: 0;
  font-family: var(--font-display);
  font-size: 25px;
  font-weight: 700;
  line-height: 1.32;
  color: var(--ink-primary);
  overflow-wrap: break-word;
  transition: color 180ms var(--ease-editorial);
}
.szu-editorial-banner:hover .editorial-headline { color: var(--accent-ink); }
.editorial-lead-copy { font-size: 15px; line-height: 1.72; color: var(--ink-secondary); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; max-width: 68ch; }
.editorial-byline { margin-top: auto; padding-top: 8px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13.5px; font-weight: 600; color: var(--ink-muted); }

.editorial-lead-wing {
  position: relative;
  z-index: 2;
  padding: 28px 24px;
  background-color: var(--bg-canvas);
  border-left: 1px solid var(--border-default);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 18px;
  min-width: 0;
}

.wing-top-meta, .wing-actions { display: flex; flex-direction: column; gap: 6px; }
.wing-college { font-size: 14.5px; font-weight: 700; color: var(--ink-primary); letter-spacing: 0.01em; }
.wing-sub { font-size: 13px; color: var(--ink-secondary); }
.wing-admin-row { display: flex; align-items: center; gap: 8px; }
.wing-admin-row .ed-btn { flex: 1; }
.btn-editorial-read { width: 100%; min-height: 40px; justify-content: center; }

.cta-arrow, .mag-arrow { transition: transform 180ms var(--ease-out-expo); }
.szu-editorial-banner:hover .cta-arrow, .btn-editorial-read:hover .cta-arrow, .magazine-bento-card:hover .mag-arrow, .magazine-bento-card.is-reading .mag-arrow { transform: translate3d(3px, 0, 0); }

.bento-magazine-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; min-width: 0; }

.magazine-bento-card {
  --card-accent: var(--tech-blue);
  --card-accent-bright: var(--tech-blue-bright);
  --card-accent-rest: var(--tech-blue-border);
  --card-hover-border: var(--border-shimmer-navy);
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--card-accent-rest);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  cursor: pointer;
  min-width: 0;
  transition:
    transform 240ms var(--ease-out-expo),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.magazine-bento-card::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -1px;
  right: -1px;
  height: 2px;
  z-index: 2;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-accent-bright) 100%);
  transform: scaleX(0.24);
  transform-origin: left center;
  pointer-events: none;
  transition: transform 280ms var(--ease-out-expo);
}

.magazine-bento-card.is-featured-card::before {
  transform: scaleX(0.42);
}

.magazine-bento-card::after {
  content: '';
  position: absolute;
  top: 7px;
  right: 7px;
  width: 6px;
  height: 6px;
  background-color: var(--card-accent);
  opacity: 0;
  transform: scale(0.4);
  pointer-events: none;
  z-index: 2;
  transition:
    opacity 180ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.magazine-bento-card.is-szu-wine {
  --card-accent: var(--accent);
  --card-accent-bright: var(--accent-bright);
  --card-accent-rest: var(--accent-border);
  --card-hover-border: var(--border-shimmer-wine);
}

.magazine-bento-card:hover,
.magazine-bento-card:focus-visible {
  transform: translate3d(0, -2px, 0);
  border-color: var(--card-hover-border);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.magazine-bento-card:hover::before,
.magazine-bento-card:focus-visible::before,
.magazine-bento-card.is-reading::before {
  transform: scaleX(1);
}

.magazine-bento-card.is-reading {
  border-color: var(--card-accent);
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--card-accent),
    var(--shadow-card-lift);
}

.magazine-bento-card.is-reading::after {
  opacity: 1;
  transform: scale(1);
}

.magazine-bento-card:active {
  transform: translate3d(0, 0, 0) scale(0.993);
}

.mag-card-strip,
.mag-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  padding: 12px 22px;
  background-color: var(--bg-canvas);
  min-width: 0;
}

.mag-card-strip { border-bottom: 1px solid var(--border-subtle); flex-wrap: wrap; }
.mag-card-foot { border-top: 1px solid var(--border-subtle); flex-wrap: nowrap; }
.mag-strip-left { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; flex: 1; }
.mag-strip-right, .card-foot-actions { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; white-space: nowrap; }
.card-foot-actions { margin-left: auto; }
.drawer-footer-actions { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.read-time-meta, .mag-date { font-size: 12.5px; color: var(--ink-muted); white-space: nowrap; }

.mag-card-body { flex: 1; padding: 20px 22px 18px; display: flex; flex-direction: column; gap: 11px; min-width: 0; }
.mag-card-title {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 18.5px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--ink-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: break-word;
  transition: color 140ms var(--ease-snap);
}
.magazine-bento-card:hover .mag-card-title { color: var(--card-accent); }
.mag-card-excerpt { font-size: 14.5px; line-height: 1.68; color: var(--ink-secondary); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.mag-author {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}
.card-mini-btn { width: 28px; height: 28px; }
.card-mini-btn--danger:hover:not(:disabled) { background-color: var(--danger); border-color: var(--danger); color: var(--ink-on-brand); }
.btn-danger-outline { color: var(--danger); border-color: var(--danger-border); }
.btn-danger-outline:hover:not(:disabled) { background-color: var(--danger-soft); border-color: var(--danger); color: var(--danger); }
.mag-read-cta { display: inline-flex; align-items: center; gap: 5px; font-size: 13.5px; font-weight: 700; color: var(--card-accent); white-space: nowrap; }

.summary-drawer-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border: 1px solid var(--border-default); background-color: var(--bg-canvas); margin-bottom: 16px; }
.summary-kpi-cell { padding: 11px 12px; display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.summary-kpi-cell + .summary-kpi-cell { border-left: 1px solid var(--border-default); }

.summary-drawer-meta {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 13px 16px;
  margin-bottom: 18px;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-canvas);
  font-size: 14px;
  line-height: 1.55;
  color: var(--ink-secondary);
}
.summary-drawer-meta span { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; min-width: 0; overflow-wrap: break-word; }
.meta-views { display: inline-flex; align-items: center; gap: 5px; color: var(--ink-muted); white-space: nowrap; }

.ann-table-section { min-width: 0; }

.ann-table {
  table-layout: fixed;
  width: 100%;
  min-width: 840px;
}

.ann-table .ann-col-title { width: auto; }
.ann-table .ann-col-cat { width: 94px; }
.ann-table .ann-col-author { width: 106px; }
.ann-table .ann-col-date { width: 110px; }
.ann-table .ann-col-heat { width: 102px; }
.ann-table .ann-col-ops { width: 208px; }
.ann-table .ann-col-ops-ro { width: 84px; }

.ann-table thead th {
  padding: 11px 10px;
  border-top: none;
  background-color: var(--bg-subtle);
}

.th-sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 4px;
  margin: -2px -4px;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  letter-spacing: inherit;
  cursor: pointer;
  white-space: nowrap;
  transition: color 160ms var(--ease-editorial);
}

.th-sort-btn:hover {
  color: var(--tech-blue);
}

.th-sort-btn.is-sorted {
  color: var(--accent);
}

.th-sort-ico {
  flex-shrink: 0;
  color: currentColor;
}

.th-sort-ico.is-idle {
  opacity: 0.45;
}

.th-sort-btn:hover .th-sort-ico.is-idle {
  opacity: 0.85;
}

.ann-table tbody td {
  padding: 11px 10px;
  font-size: 13.5px;
  transition: background-color 160ms var(--ease-editorial);
}

.ann-table .col-ops { text-align: right; }
.ann-table-row { cursor: pointer; }
.ann-table-row.is-featured-row td { background-color: var(--accent-soft); }
.ann-table-row.is-reading td { background-color: var(--tech-blue-soft); }
.ann-table-row.is-reading .table-art-title { color: var(--tech-blue); }
.ann-table tbody tr:hover td { background-color: var(--surface-hover); }
.ann-table-row.is-featured-row:hover td { background-color: var(--accent-soft-hover); }
.ann-table tbody tr:hover .table-art-title { color: var(--accent); }

.cell-truncate {
  display: block;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-title-cell { display: flex; flex-direction: column; gap: 4px; min-width: 0; width: 100%; }
.table-title-line { display: flex; align-items: center; gap: 7px; min-width: 0; flex-wrap: nowrap; }
.table-art-title {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.4;
  transition: color 140ms var(--ease-snap);
}
.table-art-excerpt { min-width: 0; font-size: 12.5px; color: var(--ink-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.table-author-cell { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.author-name { font-weight: 500; color: var(--ink-primary); }
.author-pos { font-size: 11.5px; }

.heat-cell { display: flex; flex-direction: column; gap: 5px; min-width: 0; width: 100%; }
.heat-num { display: inline-flex; align-items: center; gap: 5px; color: var(--ink-primary); font-weight: 600; white-space: nowrap; }
.heat-num svg { color: var(--ink-muted); flex-shrink: 0; }
.heat-track { width: 100%; max-width: 88px; height: 4px; background-color: var(--bg-subtle); overflow: hidden; }
.heat-fill { display: block; width: 100%; height: 100%; background-color: var(--tech-blue); transform-origin: left center; transition: transform 320ms var(--ease-out-expo); }
.heat-fill.is-top { background-color: var(--accent); }

.table-action-row {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 5px;
  flex-wrap: nowrap;
}

.ann-table .table-action-row .ed-btn--sm {
  min-height: 28px;
  padding: 0 8px;
  font-size: 12px;
  gap: 4px;
}

.reader-prose { max-width: 68ch; margin: 0 auto; }
.reader-lead {
  margin-bottom: 22px;
  padding: 15px 18px;
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  background-color: var(--accent-soft);
  font-size: 15px;
  line-height: 1.74;
  color: var(--ink-primary);
}
.drawer-archive-note { margin-right: auto; min-width: 0; overflow-wrap: break-word; color: var(--ink-muted); }

@media (min-width: 1200px) {
  .ann-table .ann-col-cat { width: 106px; }
  .ann-table .ann-col-author { width: 124px; }
  .ann-table .ann-col-date { width: 124px; }
  .ann-table .ann-col-heat { width: 116px; }
  .ann-table .ann-col-ops { width: 228px; }
  .ann-table .ann-col-ops-ro { width: 96px; }
  .ann-table thead th,
  .ann-table tbody td { padding: 13px 14px; font-size: 14px; }
  .table-art-title { font-size: 14.5px; }
  .table-art-excerpt { font-size: 13px; }
}

@media (max-width: 1260px) and (min-width: 1161px) {
  .ann-search-input { width: 204px; }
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

  .toolbar-right {
    width: 100%;
    justify-content: space-between;
    padding-bottom: 0;
  }
}

@media (max-width: 980px) {
  .ann-charts-grid { grid-template-columns: 1fr; }
}

@media (max-width: 880px) {
  .szu-editorial-banner, .bento-magazine-grid { grid-template-columns: 1fr; }
  .editorial-lead-wing { border-left: none; border-top: 1px solid var(--border-default); flex-direction: row; align-items: center; padding: 18px 24px; }
  .wing-actions { flex-shrink: 0; }
  .btn-editorial-read { width: auto; }
}

@media (max-width: 680px) {
  .editorial-lead-main { padding: 20px 18px; }
  .editorial-lead-wing { flex-direction: column; align-items: stretch; padding: 16px 18px; }
  .btn-editorial-read { width: 100%; }
  .toolbar-right, .search-wrap, .search-wrap .search-input { width: 100%; }
  .summary-drawer-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .summary-kpi-cell:nth-child(3) { border-left: none; border-top: 1px solid var(--border-default); }
  .summary-kpi-cell:nth-child(4) { border-top: 1px solid var(--border-default); }
  .mag-card-strip, .mag-card-body, .mag-card-foot { padding-left: 16px; padding-right: 16px; }
  .mag-card-foot { flex-wrap: wrap; }
}

@media (max-width: 480px) {
  .ann-head-actions .head-meta-pill {
    max-width: 100%;
    white-space: normal;
    overflow-wrap: anywhere;
    line-height: 1.45;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ann-card-stagger,
  .ann-row-stagger {
    animation: none;
  }
  .cta-arrow,
  .mag-arrow,
  .magazine-bento-card,
  .magazine-bento-card::before,
  .magazine-bento-card::after,
  .szu-editorial-banner,
  .szu-editorial-banner::before,
  .editorial-headline,
  .editorial-lead-spotlight,
  .heat-fill,
  .mag-card-title,
  .table-art-title,
  .th-sort-btn,
  .ann-table tbody td,
  .ann-module-swap-enter-active,
  .ann-module-swap-leave-active,
  .ann-view-swap-enter-active,
  .ann-view-swap-leave-active {
    transition: none;
  }
  .editorial-lead-spotlight {
    display: none;
  }
  .szu-editorial-banner:hover,
  .szu-editorial-banner:focus-visible,
  .szu-editorial-banner:active,
  .magazine-bento-card:hover,
  .magazine-bento-card:focus-visible,
  .magazine-bento-card:active,
  .szu-editorial-banner:hover .cta-arrow,
  .btn-editorial-read:hover .cta-arrow,
  .magazine-bento-card:hover .mag-arrow,
  .magazine-bento-card.is-reading .mag-arrow,
  .ann-module-swap-enter-from,
  .ann-module-swap-leave-to,
  .ann-view-swap-enter-from,
  .ann-view-swap-leave-to {
    transform: none;
  }
}
</style>
