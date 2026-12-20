<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import {
  Plus, RefreshCw, MapPin, Phone, Paperclip, Check, X, Undo2, BookmarkCheck,
  Table2, LayoutGrid, Clock, CheckCircle2, UserCheck, GraduationCap, AlertTriangle, Search,
} from 'lucide-vue-next'
import { api, authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useRoleRefresh } from '../composables/useMotion'
import { cleanBookTitle, formatDateTime, formatDateRange, extractErrorMessage, debounce } from '../utils/format'
import { SZU_PALETTE } from '../utils/themePalette'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import LeaveAnalyticsBanner from '../components/leave/LeaveAnalyticsBanner.vue'
import LeaveFormModals from '../components/leave/LeaveFormModals.vue'

const props = defineProps({ currentUser: { type: Object, default: null } })
const emit = defineEmits(['refresh-user'])
const { isTeacher, myStudentId, myAccountNo, myDisplayName } = useCurrentUser(() => props.currentUser)

const LEAVE_TYPES = [['COMPETITION', '学科竞赛/公假'], ['SICK', '病假'], ['PERSONAL', '事假']]

const TYPE_META = {
  COMPETITION: { label: '学科竞赛/公假', shortLabel: '竞赛公假', tone: 'tech', color: SZU_PALETTE.aiBlue },
  SICK: { label: '病假', shortLabel: '病假', tone: 'accent', color: SZU_PALETTE.szuRed },
  PERSONAL: { label: '事假', shortLabel: '事假', tone: 'brass', color: SZU_PALETTE.szuGold },
}

const STATUS_META = {
  PENDING: { teacherLabel: '待我审批', studentLabel: '待教师批复', tone: 'brass', ruleClass: 'is-rule-pending' },
  APPROVED: { teacherLabel: '外出未销假', studentLabel: '已批准 · 待销假', tone: 'tech', ruleClass: 'is-rule-approved' },
  REPORTED_BACK: { teacherLabel: '已销假归档', studentLabel: '已销假归档', tone: 'jade', ruleClass: 'is-rule-reported' },
  REJECTED: { teacherLabel: '已驳回', studentLabel: '已驳回', tone: 'accent', ruleClass: 'is-rule-rejected' },
}

const typeMeta = (t) => TYPE_META[String(t || 'PERSONAL').toUpperCase()] || TYPE_META.PERSONAL
const statusMeta = (s) => STATUS_META[String(s || 'PENDING').toUpperCase()] || STATUS_META.PENDING
const statusDisplayLabel = (s) => (isTeacher.value ? statusMeta(s).teacherLabel : statusMeta(s).studentLabel)

const loading = ref(false)
const rawLeaves = ref([])
const openActivities = ref([])
const viewMode = ref('cards')
const statusFilter = ref('ALL')
const typeFilter = ref('ALL')
const onlyMyMentees = ref(false)
const onlyConflicts = ref(false)
const searchInput = ref('')
const searchQuery = ref('')
const userPickedStatus = ref(false)
const busyLeaveId = ref(null)
const showApplyModal = ref(false)
const submittingLeave = ref(false)
const reviewTarget = ref(null)
const reviewSubmitting = ref(false)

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

const leaves = computed(() => {
  let list = rawLeaves.value
  if (!isTeacher.value) {
    if (myStudentId.value) list = list.filter((l) => Number(l.student_id) === Number(myStudentId.value))
    else if (myAccountNo.value) list = list.filter((l) => !l.student_no || String(l.student_no) === String(myAccountNo.value))
  }
  return list
})

const pageTitle = computed(() => (isTeacher.value ? '请假审批与销假督导台' : '我的请假申请与销假'))
const pageRoleTag = computed(() => (isTeacher.value ? '班级请假审批与销假督导' : '个人请假申报与返校销假'))
const countByStatus = (s) => leaves.value.filter((l) => String(l.approval_status || '').toUpperCase() === s).length
const hasConflictingActivities = (item) => Array.isArray(item?.conflicting_activities) && item.conflicting_activities.length > 0

const pendingCount = computed(() => countByStatus('PENDING'))
const approvedOnlyCount = computed(() => countByStatus('APPROVED'))
const reportedBackCount = computed(() => countByStatus('REPORTED_BACK'))
const rejectedCount = computed(() => countByStatus('REJECTED'))
const myMenteeCount = computed(() => leaves.value.filter((l) => Boolean(l.is_my_mentee)).length)
const conflictCount = computed(() => leaves.value.filter(hasConflictingActivities).length)
const linkedExemptionCount = computed(() => leaves.value.filter((l) => Boolean(l.activity_id)).length)

const statusTabs = computed(() => {
  if (isTeacher.value) {
    return [
      { key: 'PENDING', label: '待我审批', count: pendingCount.value },
      { key: 'APPROVED', label: '外出未销假', count: approvedOnlyCount.value },
      { key: 'REPORTED_BACK', label: '已销假归档', count: reportedBackCount.value },
      { key: 'REJECTED', label: '已驳回', count: rejectedCount.value },
      { key: 'ALL', label: '全部记录', count: leaves.value.length },
    ]
  }
  return [
    { key: 'ALL', label: '全部记录', count: leaves.value.length },
    { key: 'PENDING', label: '待教师批复', count: pendingCount.value },
    { key: 'APPROVED', label: '已批准 · 待销假', count: approvedOnlyCount.value },
    { key: 'REPORTED_BACK', label: '已销假归档', count: reportedBackCount.value },
    { key: 'REJECTED', label: '已驳回', count: rejectedCount.value },
  ]
})

function handleStatusTabChange(nextKey) {
  userPickedStatus.value = true
  statusFilter.value = nextKey
}

function applyDefaultStatusFilter() {
  if (userPickedStatus.value) return
  if (isTeacher.value) {
    const effectivePending = onlyMyMentees.value
      ? leaves.value.filter((l) => Boolean(l.is_my_mentee) && String(l.approval_status || '').toUpperCase() === 'PENDING').length
      : pendingCount.value
    statusFilter.value = effectivePending > 0 ? 'PENDING' : 'ALL'
  } else {
    statusFilter.value = 'ALL'
  }
}

function clearSearch() {
  applyDebouncedSearch.cancel()
  searchInput.value = ''
  searchQuery.value = ''
}

function toggleOnlyMyMentees() {
  onlyMyMentees.value = !onlyMyMentees.value
  if (isTeacher.value && onlyMyMentees.value && filteredLeaves.value.length === 0 && myMenteeCount.value > 0) {
    userPickedStatus.value = true
    statusFilter.value = 'ALL'
    typeFilter.value = 'ALL'
    onlyConflicts.value = false
    clearSearch()
  }
}

function toggleOnlyConflicts() {
  onlyConflicts.value = !onlyConflicts.value
  if (isTeacher.value && onlyConflicts.value && filteredLeaves.value.length === 0 && conflictCount.value > 0) {
    userPickedStatus.value = true
    statusFilter.value = 'ALL'
    typeFilter.value = 'ALL'
  }
}

watch(isTeacher, (teacher) => {
  userPickedStatus.value = false
  onlyMyMentees.value = false
  onlyConflicts.value = false
  if (!teacher) viewMode.value = 'cards'
  applyDefaultStatusFilter()
}, { immediate: true })

const filteredLeaves = computed(() => {
  const kw = searchQuery.value.toLowerCase()
  return leaves.value.filter((item) => {
    if (isTeacher.value && onlyMyMentees.value && !item.is_my_mentee) return false
    if (isTeacher.value && onlyConflicts.value && !hasConflictingActivities(item)) return false
    if (statusFilter.value !== 'ALL' && item.approval_status !== statusFilter.value) return false
    if (typeFilter.value !== 'ALL' && item.leave_type !== typeFilter.value) return false
    if (kw) {
      const conflictTitles = Array.isArray(item.conflicting_activities)
        ? item.conflicting_activities.map((a) => a?.title || '').join(' ')
        : ''
      const haystack = `${item.leave_no || ''} ${item.real_name || item.student_name || ''} ${item.student_no || ''} ${item.destination || ''} ${item.reason || ''} ${item.activity_title || ''} ${item.mentor_name || ''} ${conflictTitles}`.toLowerCase()
      if (!haystack.includes(kw)) return false
    }
    return true
  })
})

const hasActiveFilter = computed(() =>
  statusFilter.value !== 'ALL' ||
  typeFilter.value !== 'ALL' ||
  Boolean(searchQuery.value) ||
  (isTeacher.value && (onlyMyMentees.value || onlyConflicts.value)),
)

const emptyLeaveCopy = computed(() => {
  if (isTeacher.value && onlyMyMentees.value && myMenteeCount.value === 0) {
    return { title: '名下指导学生暂无请假记录', description: '当前班级下您指导的学生未提交过请假申请，可取消勾选查看全班记录' }
  }
  if (isTeacher.value && onlyConflicts.value && conflictCount.value === 0) {
    return { title: '当前没有活动日程冲突的请假单', description: '所有请假记录均未与班级活动时段发生重叠' }
  }
  if (searchQuery.value) {
    return { title: '没有找到匹配的请假记录', description: '试试更换姓名、单号或目的地关键词，或重置筛选查看全部记录' }
  }
  if (statusFilter.value === 'PENDING' && typeFilter.value === 'ALL' && !onlyMyMentees.value) {
    return {
      title: isTeacher.value ? '目前没有待审批的请假单' : '目前没有待批复的请假申请',
      description: isTeacher.value ? '当前班级待审批请假单均已处理完毕' : '您提交的请假申请均已批复',
    }
  }
  if (statusFilter.value === 'APPROVED' && typeFilter.value === 'ALL' && !onlyMyMentees.value) {
    return {
      title: isTeacher.value ? '当前没有外出未销假的学生' : '当前没有待返校销假的请假单',
      description: isTeacher.value ? '已获批外出的同学均已完成返校销假' : '所有已批准的请假均已完成返校销假',
    }
  }
  if (hasActiveFilter.value) {
    return { title: '没有符合条件的请假记录', description: '切换筛选条件或重置筛选，即可查看全部记录' }
  }
  return {
    title: isTeacher.value ? '目前班级暂无请假记录' : '您目前还没有请假申请记录',
    description: !isTeacher.value
      ? '需要外出参赛、就医或因事请假时，点击上方「提交请假申请」即可线上办理'
      : '同学提交请假申请后，将同步汇总至此处等待审批与销假督导',
  }
})

function resetLeaveFilters() {
  userPickedStatus.value = true
  statusFilter.value = 'ALL'
  typeFilter.value = 'ALL'
  onlyMyMentees.value = false
  onlyConflicts.value = false
  clearSearch()
}

function conflictBadgeLabel(item) {
  const count = Array.isArray(item?.conflicting_activities) ? item.conflicting_activities.length : 0
  return count > 1 ? `日程冲突 · ${count} 场` : '日程冲突'
}

function formatConflictSummary(item) {
  if (!hasConflictingActivities(item)) return ''
  const list = item.conflicting_activities
  const first = cleanBookTitle(list[0]?.title || `活动 #${list[0]?.activity_id || ''}`)
  return list.length === 1
    ? `与《${first}》时段重叠，准假后可联动考勤免签`
    : `与《${first}》等 ${list.length} 场活动时段重叠，准假后可联动免签`
}

function formatConflictTooltip(item) {
  if (!hasConflictingActivities(item)) return ''
  return item.conflicting_activities
    .map((act) => `《${cleanBookTitle(act?.title || `活动 #${act?.activity_id || ''}`)}》`)
    .join('、')
}

function formatScheduleParts(start, end) {
  const full = formatDateRange(start, end)
  const sep = ' 至 '
  const idx = full.indexOf(sep)
  if (idx === -1) return { single: full, startPart: '', endPart: '' }
  return { single: '', startPart: full.slice(0, idx), endPart: full.slice(idx + sep.length) }
}

function formatDateTimeParts(raw) {
  const full = formatDateTime(raw)
  const spaceIdx = full.indexOf(' ')
  if (spaceIdx === -1) return { date: full, time: '' }
  return { date: full.slice(0, spaceIdx), time: full.slice(spaceIdx + 1) }
}

function buildLeaveTimeline(lv) {
  const st = String(lv?.approval_status || 'PENDING').toUpperCase()
  const isApproved = st === 'APPROVED'
  const isReported = st === 'REPORTED_BACK'
  const isRejected = st === 'REJECTED'
  return [
    { key: 'submitted', label: '已提交', state: 'done', detail: lv.created_at ? formatDateTime(lv.created_at) : '已登记' },
    {
      key: 'reviewed',
      label: '教师批复',
      state: isRejected ? 'rejected' : isApproved || isReported ? 'done' : 'active',
      detail: isRejected ? '已驳回' : isApproved || isReported ? (lv.reviewed_at ? formatDateTime(lv.reviewed_at) : '已准假') : '审批中',
    },
    {
      key: 'away',
      label: '准假外出',
      state: isRejected ? 'muted' : isApproved ? 'active' : isReported ? 'done' : 'pending',
      detail: isRejected ? '未通过' : isApproved ? '外出中' : isReported ? '已结束' : '待准假',
    },
    {
      key: 'reported',
      label: '返校销假',
      state: isRejected ? 'muted' : isReported ? 'done' : isApproved ? 'active' : 'pending',
      detail: isRejected ? '已终止' : isReported ? (lv.report_back_time ? formatDateTime(lv.report_back_time) : '已销假') : isApproved ? '待销假' : '待完成',
    },
  ]
}

const canStudentReportBack = (item) =>
  !isTeacher.value && item.approval_status === 'APPROVED' && (myStudentId.value === null || Number(item.student_id) === Number(myStudentId.value))
const canTeacherAssistReportBack = (item) => isTeacher.value && item.approval_status === 'APPROVED'

const openCreateLeaveModal = () => {
  if (!isTeacher.value && !submittingLeave.value) showApplyModal.value = true
}

const openReviewDialog = (leave, decision) => {
  if (!isTeacher.value || reviewSubmitting.value || !leave?.leave_id || busyLeaveId.value === leave.leave_id) return
  reviewTarget.value = { leave, decision }
}

const notifyError = (err, title, fallback) => {
  const message = extractErrorMessage(err, fallback)
  if (message) pushToast({ type: 'danger', title, message })
}

let requestSeq = 0

async function loadLeaves() {
  const seq = ++requestSeq
  loading.value = true
  try {
    const res = await api.get('/governance/leaves')
    if (seq !== requestSeq) return
    const root = res?.data && !Array.isArray(res.data) ? res.data : res
    rawLeaves.value = Array.isArray(root) ? root : (Array.isArray(root?.leaves || root?.items) ? (root?.leaves || root?.items) : [])
    openActivities.value = Array.isArray(root?.open_activities || root?.activities) ? (root?.open_activities || root?.activities) : []
    applyDefaultStatusFilter()
  } catch (err) {
    if (seq === requestSeq) notifyError(err, '加载请假记录失败', '请稍后重试')
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

async function handleCreateLeave(payload) {
  if (isTeacher.value || submittingLeave.value) return
  submittingLeave.value = true
  try {
    const res = await api.post('/governance/leaves', payload)
    showApplyModal.value = false
    pushToast({ type: 'success', title: '请假申请已提交', message: res?.message || '已发送给指导教师审批' })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '提交请假失败', '请核对起止时间及填写内容')
  } finally {
    submittingLeave.value = false
  }
}

async function submitReviewDecision({ leave, decision, comment }) {
  if (!isTeacher.value || reviewSubmitting.value || !leave?.leave_id || busyLeaveId.value === leave.leave_id) return
  reviewSubmitting.value = true
  busyLeaveId.value = leave.leave_id
  try {
    const res = await api.post(`/governance/leaves/${leave.leave_id}/review`, {
      decision, approval_status: decision, status: decision, review_comment: comment, comment,
    })
    reviewTarget.value = null
    pushToast({
      type: 'success',
      title: decision === 'APPROVED' ? '已批准该请假单' : '已驳回该请假单',
      message: res?.message || '审批结果已保存',
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '审批操作失败', '请检查当前角色权限')
  } finally {
    reviewSubmitting.value = false
    busyLeaveId.value = null
  }
}

async function handleReportBack(item) {
  if (!item?.leave_id || busyLeaveId.value === item.leave_id) return
  busyLeaveId.value = item.leave_id
  try {
    const res = await api.post(`/governance/leaves/${item.leave_id}/report-back`, {})
    pushToast({
      type: 'success',
      title: isTeacher.value ? '已协助登记销假' : '返校销假成功',
      message: res?.message || `请假单 ${item.leave_no} 已完成销假登记`,
    })
    emit('refresh-user')
    await loadLeaves()
  } catch (err) {
    notifyError(err, '销假操作失败', '请稍后重试')
  } finally {
    busyLeaveId.value = null
  }
}

watch(() => authState.activeClassId, (nextCid, prevCid) => {
  if (nextCid !== prevCid) {
    showApplyModal.value = false
    reviewTarget.value = null
    userPickedStatus.value = false
    onlyConflicts.value = false
    clearSearch()
    rawLeaves.value = []
    openActivities.value = []
    loadLeaves()
  }
})

useRoleRefresh(() => props.currentUser, () => {
  userPickedStatus.value = false
  loadLeaves()
}, { delay: 80 })

onMounted(loadLeaves)
onBeforeUnmount(() => {
  requestSeq += 1
  applyDebouncedSearch.cancel()
})
</script>

<template>
  <div class="leave-page">
    <header class="leave-head clip-reveal" style="--i: 0">
      <div class="head-title-group">
        <h1 class="display-title leave-title">{{ pageTitle }}</h1>
        <StatusBadge :tone="isTeacher ? 'accent' : 'tech'" dot :label="pageRoleTag" />
      </div>

      <div class="head-right">
        <div v-if="isTeacher" class="teacher-head-stats tabular-nums" aria-label="请假单状态概览">
          <span class="head-stat-cell"><span class="head-stat-label">待审批</span><strong class="text-brass">{{ pendingCount }}</strong></span>
          <span class="text-muted" aria-hidden="true">/</span>
          <span class="head-stat-cell"><span class="head-stat-label">外出未销假</span><strong class="text-tech">{{ approvedOnlyCount }}</strong></span>
          <span class="text-muted" aria-hidden="true">/</span>
          <span class="head-stat-cell"><span class="head-stat-label">已销假</span><strong class="text-jade">{{ reportedBackCount }}</strong></span>
          <template v-if="conflictCount > 0">
            <span class="text-muted" aria-hidden="true">·</span>
            <span class="head-stat-cell"><span class="head-stat-label">日程冲突</span><strong class="text-accent">{{ conflictCount }}</strong></span>
          </template>
        </div>

        <button v-if="!isTeacher" type="button" class="ed-btn ed-btn--accent" @click="openCreateLeaveModal">
          <Plus :size="15" aria-hidden="true" /><span>提交请假申请</span>
        </button>

        <button type="button" class="ed-icon-btn" title="刷新列表" aria-label="刷新列表" :disabled="loading" @click="loadLeaves">
          <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <LeaveAnalyticsBanner
      :is-teacher="isTeacher"
      :my-display-name="myDisplayName"
      :leaves="leaves"
      :pending-count="pendingCount"
      :approved-only-count="approvedOnlyCount"
      :reported-back-count="reportedBackCount"
      :rejected-count="rejectedCount"
      :linked-exemption-count="linkedExemptionCount"
      @apply="openCreateLeaveModal"
    />

    <div class="filter-bar">
      <EditorialTabs :model-value="statusFilter" :items="statusTabs" class="filter-tabs" @update:model-value="handleStatusTabChange" />

      <div class="filter-tools">
        <div class="search-wrap">
          <label class="sr-only" for="leave-search-input">搜索请假记录</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="leave-search-input"
            v-model="searchInput"
            name="leave_search"
            type="search"
            autocomplete="off"
            class="ed-input search-input leave-search-input"
            :placeholder="isTeacher ? '搜索学生、单号、去向或冲突活动…' : '搜索请假单号、去向或事由…'"
          />
          <button v-if="searchInput" type="button" class="search-clear-btn" aria-label="清空搜索" @click="clearSearch">
            <X :size="13" aria-hidden="true" />
          </button>
        </div>

        <button
          v-if="isTeacher"
          type="button"
          class="filter-chip-btn"
          :class="{ 'is-active-brass': onlyMyMentees }"
          :aria-pressed="onlyMyMentees"
          @click="toggleOnlyMyMentees"
        >
          <UserCheck :size="14" aria-hidden="true" />
          <span>仅看我指导的学生</span>
          <span class="chip-count tabular-nums">{{ myMenteeCount }}</span>
        </button>

        <button
          v-if="isTeacher && conflictCount > 0"
          type="button"
          class="filter-chip-btn"
          :class="{ 'is-active-accent': onlyConflicts }"
          :aria-pressed="onlyConflicts"
          @click="toggleOnlyConflicts"
        >
          <AlertTriangle :size="13" aria-hidden="true" />
          <span>日程冲突</span>
          <span class="chip-count tabular-nums">{{ conflictCount }}</span>
        </button>

        <label class="sr-only" for="leave-type-filter">按请假类型筛选</label>
        <select id="leave-type-filter" v-model="typeFilter" name="leave_type_filter" class="ed-select type-select">
          <option value="ALL">全部请假类型</option>
          <option v-for="[val, text] in LEAVE_TYPES" :key="val" :value="val">{{ text }}</option>
        </select>

        <div v-if="isTeacher" class="view-switch" role="group" aria-label="请假列表视图切换">
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'cards' }" :aria-pressed="viewMode === 'cards'" @click="viewMode = 'cards'">
            <LayoutGrid :size="13" aria-hidden="true" /><span>审批卡片</span>
          </button>
          <button type="button" class="view-switch-btn" :class="{ 'is-active': viewMode === 'table' }" :aria-pressed="viewMode === 'table'" @click="viewMode = 'table'">
            <Table2 :size="13" aria-hidden="true" /><span>审批总表</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="leaves.length > 0 && hasActiveFilter" class="result-summary-bar">
      <span class="mono-meta text-secondary tabular-nums">
        当前筛选命中 <strong>{{ filteredLeaves.length }}</strong> / {{ leaves.length }} 条请假记录
      </span>
      <button type="button" class="reset-inline-btn" @click="resetLeaveFilters">重置筛选</button>
    </div>

    <section class="leave-content-zone" :aria-label="pageTitle">
      <Transition name="leave-view-swap" mode="out-in">
        <SkeletonLoader v-if="loading && leaves.length === 0" key="loading" variant="card-grid" :count="4" label="正在加载请假记录" />

        <div v-else-if="!loading && filteredLeaves.length === 0" key="empty" class="empty-box">
          <EmptyState variant="document" :title="emptyLeaveCopy.title" :description="emptyLeaveCopy.description">
            <template v-if="hasActiveFilter" #action>
              <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetLeaveFilters">查看全部记录</button>
            </template>
            <template v-else-if="!isTeacher" #action>
              <button type="button" class="ed-btn ed-btn--accent" @click="openCreateLeaveModal">
                <Plus :size="15" aria-hidden="true" /><span>提交请假申请</span>
              </button>
            </template>
          </EmptyState>
        </div>

        <div v-else-if="viewMode === 'cards' || !isTeacher" key="cards" class="leave-bento-grid">
        <article
          v-for="(lv, idx) in filteredLeaves"
          :key="lv.leave_id"
          class="leave-bento-card stagger-item"
          :class="[statusMeta(lv.approval_status).ruleClass, { 'has-conflict': hasConflictingActivities(lv) }]"
          :style="{ '--i': Math.min(idx, 8) }"
        >
          <header class="leave-card-header">
            <div class="header-meta">
              <StatusBadge :tone="typeMeta(lv.leave_type).tone" :label="typeMeta(lv.leave_type).label" size="sm" />
              <span class="strip-no mono-meta tabular-nums">{{ lv.leave_no || `LV-${lv.leave_id}` }}</span>
              <template v-if="isTeacher">
                <span class="strip-applicant">
                  <span class="applicant-name-inline">{{ lv.real_name || lv.student_name }}</span><span v-if="lv.dorm_room" class="applicant-dorm"> · {{ lv.dorm_room }}</span>
                </span>
                <span class="mentor-chip"><GraduationCap :size="13" class="chip-icon" aria-hidden="true" /><span>{{ lv.mentor_name || '暂未指定导师' }}</span></span>
                <StatusBadge v-if="lv.is_my_mentee" tone="brass" size="sm" label="我指导" />
              </template>
            </div>
            <StatusBadge class="card-status-badge" :tone="statusMeta(lv.approval_status).tone" :label="statusDisplayLabel(lv.approval_status)" dot />
          </header>

          <div class="leave-card-body">
            <h2 class="leave-bento-headline">{{ typeMeta(lv.leave_type).shortLabel }} · 前往 {{ lv.destination }}</h2>

            <div class="leave-date-band">
              <Clock :size="15" class="date-icon" aria-hidden="true" />
              <span class="date-range-text tabular-nums">{{ formatDateRange(lv.start_time, lv.end_time) }}</span>
            </div>

            <p class="leave-bento-reason">{{ lv.reason }}</p>

            <div v-if="lv.activity_id" class="exempt-banner">
              <BookmarkCheck :size="15" class="banner-icon" aria-hidden="true" />
              <span class="banner-text">关联活动免考勤：<strong>《{{ cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`) }}》</strong></span>
            </div>

            <div v-if="hasConflictingActivities(lv)" class="conflict-callout" role="status" :title="formatConflictTooltip(lv)">
              <span class="conflict-tag"><AlertTriangle :size="12" aria-hidden="true" /><span>{{ conflictBadgeLabel(lv) }}</span></span>
              <span class="conflict-text">{{ formatConflictSummary(lv) }}</span>
            </div>

            <ol v-if="!isTeacher" class="leave-timeline" aria-label="请假审批与销假进度">
              <li v-for="step in buildLeaveTimeline(lv)" :key="step.key" class="timeline-node" :class="`is-${step.state}`">
                <div class="timeline-head">
                  <span class="timeline-dot" aria-hidden="true"></span>
                  <strong class="timeline-label">{{ step.label }}</strong>
                </div>
                <div class="timeline-copy">
                  <span class="timeline-detail tabular-nums" :title="step.detail">{{ step.detail }}</span>
                </div>
              </li>
            </ol>

            <div v-if="lv.review_comment || lv.report_back_time" class="review-feedback-box">
              <p v-if="lv.review_comment" class="review-text">
                <strong>{{ lv.reviewer_teacher_name || lv.reviewer_name || '审批教师意见' }}：</strong>{{ lv.review_comment }}
              </p>
              <p v-if="lv.report_back_time" class="report-back-note tabular-nums">
                <CheckCircle2 :size="14" class="note-icon" aria-hidden="true" /><span>已于 <span class="nowrap-piece">{{ formatDateTime(lv.report_back_time) }}</span> 返校销假归队</span>
              </p>
            </div>
          </div>

          <footer class="leave-card-foot">
            <div class="foot-contact-chips">
              <span v-if="!isTeacher && lv.mentor_name" class="contact-chip is-mentor"><GraduationCap :size="13" class="chip-icon" aria-hidden="true" /><span>指导导师：{{ lv.mentor_name }}</span></span>
              <span v-if="lv.emergency_contact" class="contact-chip is-contact tabular-nums" :title="lv.emergency_contact"><Phone :size="13" class="chip-icon" aria-hidden="true" /><span class="contact-chip-text">{{ lv.emergency_contact }}</span></span>
              <span v-if="lv.proof_file_name" class="contact-chip is-proof" :title="lv.proof_file_name"><Paperclip :size="13" class="chip-icon" aria-hidden="true" /><span class="contact-chip-text">{{ lv.proof_file_name }}</span></span>
            </div>

            <div class="foot-actions">
              <template v-if="isTeacher && lv.approval_status === 'PENDING'">
                <button type="button" class="ed-btn ed-btn--tech ed-btn--sm" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'APPROVED')">
                  <Check :size="14" aria-hidden="true" /><span>批准请假</span>
                </button>
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'REJECTED')">
                  <X :size="14" aria-hidden="true" /><span>驳回</span>
                </button>
              </template>
              <button v-else-if="canTeacherAssistReportBack(lv)" type="button" class="ed-btn btn-sage ed-btn--sm" :disabled="busyLeaveId === lv.leave_id" :aria-busy="busyLeaveId === lv.leave_id" @click="handleReportBack(lv)">
                <Undo2 :size="14" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '登记中…' : '协助登记销假' }}</span>
              </button>
              <button v-else-if="canStudentReportBack(lv)" type="button" class="ed-btn ed-btn--accent ed-btn--sm" :disabled="busyLeaveId === lv.leave_id" :aria-busy="busyLeaveId === lv.leave_id" @click="handleReportBack(lv)">
                <Undo2 :size="14" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '提交销假中…' : '确认返校销假' }}</span>
              </button>
            </div>
          </footer>
        </article>
      </div>

        <div v-else-if="isTeacher" key="table" class="ed-table-wrap table-surface">
        <table class="ed-table leave-table">
          <colgroup>
            <col class="col-no-type" />
            <col class="col-applicant" />
            <col class="col-schedule" />
            <col class="col-exempt" />
            <col class="col-status" />
            <col class="col-actions" />
          </colgroup>
          <thead>
            <tr>
              <th>单号 / 类型</th>
              <th>申请人 / 指导导师</th>
              <th>请假时段、去向与材料</th>
              <th>关联活动 / 日程冲突</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="lv in filteredLeaves"
              :key="lv.leave_id"
              :class="[statusMeta(lv.approval_status).ruleClass, { 'has-conflict-row': hasConflictingActivities(lv) }]"
            >
              <td>
                <div class="no-type-cell">
                  <StatusBadge
                    :tone="typeMeta(lv.leave_type).tone"
                    :label="typeMeta(lv.leave_type).shortLabel"
                    :title="typeMeta(lv.leave_type).label"
                    size="sm"
                  />
                  <span class="mono-meta leave-no-sub tabular-nums">{{ lv.leave_no || `LV-${lv.leave_id}` }}</span>
                </div>
              </td>
              <td>
                <div class="applicant-cell">
                  <div class="applicant-name-row">
                    <strong class="applicant-name">{{ lv.real_name || lv.student_name }}</strong>
                    <StatusBadge v-if="lv.is_my_mentee" tone="brass" size="sm" label="我指导" />
                  </div>
                  <div v-if="lv.student_no || lv.dorm_room" class="applicant-sub-meta mono-meta text-muted">
                    <span v-if="lv.student_no" class="nowrap-piece tabular-nums">{{ lv.student_no }}</span>
                    <span v-if="lv.student_no && lv.dorm_room" aria-hidden="true">·</span>
                    <span v-if="lv.dorm_room" class="nowrap-piece">{{ lv.dorm_room }}</span>
                  </div>
                  <span class="mentor-row-meta">
                    <span class="nowrap-piece">导师：{{ lv.mentor_name || '暂未指定' }}</span>
                  </span>
                </div>
              </td>
              <td>
                <div class="schedule-cell">
                  <div class="mono-meta schedule-time tabular-nums" :title="formatDateRange(lv.start_time, lv.end_time)">
                    <template v-if="formatScheduleParts(lv.start_time, lv.end_time).single">
                      <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).single }}</span>
                    </template>
                    <template v-else>
                      <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).startPart }} 至</span>
                      <span class="nowrap-piece">{{ formatScheduleParts(lv.start_time, lv.end_time).endPart }}</span>
                    </template>
                  </div>
                  <div class="schedule-dest">
                    <span class="dest-tag" :title="lv.destination"><MapPin :size="12" class="chip-icon" aria-hidden="true" /><span class="dest-tag-text">{{ lv.destination }}</span></span>
                    <span class="text-muted dest-sep" aria-hidden="true">·</span>
                    <span class="dest-reason" :title="lv.reason">{{ lv.reason }}</span>
                  </div>
                  <div v-if="lv.emergency_contact || lv.proof_file_name" class="schedule-extra mono-meta">
                    <span v-if="lv.emergency_contact" class="extra-chip is-contact tabular-nums" :title="lv.emergency_contact"><Phone :size="11" class="chip-icon" aria-hidden="true" /><span class="extra-chip-text">{{ lv.emergency_contact }}</span></span>
                    <span v-if="lv.proof_file_name" class="extra-chip is-proof" :title="lv.proof_file_name"><Paperclip :size="11" class="chip-icon" aria-hidden="true" /><span class="extra-chip-text">{{ lv.proof_file_name }}</span></span>
                  </div>
                </div>
              </td>
              <td>
                <div v-if="lv.activity_id || hasConflictingActivities(lv)" class="exempt-cell">
                  <template v-if="lv.activity_id">
                    <span class="ed-tag is-tech">公假免签</span>
                    <span class="exempt-title" :title="cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`)">
                      {{ cleanBookTitle(lv.activity_title || `活动 #${lv.activity_id}`) }}
                    </span>
                  </template>
                  <div v-if="hasConflictingActivities(lv)" class="conflict-callout is-table" role="status" :title="formatConflictTooltip(lv)">
                    <span class="conflict-tag is-compact"><AlertTriangle :size="11" aria-hidden="true" /><span>{{ conflictBadgeLabel(lv) }}</span></span>
                    <span class="conflict-text">{{ formatConflictSummary(lv) }}</span>
                  </div>
                </div>
                <span v-else class="mono-meta text-muted">—</span>
              </td>
              <td>
                <div class="status-cell">
                  <StatusBadge :tone="statusMeta(lv.approval_status).tone" :label="statusDisplayLabel(lv.approval_status)" dot size="sm" />
                  <div v-if="lv.report_back_time" class="mono-meta status-sub text-jade tabular-nums" :title="`${formatDateTime(lv.report_back_time)} 归队`">
                    <span class="nowrap-piece">{{ formatDateTimeParts(lv.report_back_time).date }}</span>
                    <span v-if="formatDateTimeParts(lv.report_back_time).time" class="nowrap-piece">{{ formatDateTimeParts(lv.report_back_time).time }} 归队</span>
                  </div>
                </div>
              </td>
              <td>
                <div class="table-actions">
                  <template v-if="lv.approval_status === 'PENDING'">
                    <button type="button" class="ed-btn ed-btn--tech ed-btn--sm table-action-btn" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'APPROVED')">
                      <Check :size="13" aria-hidden="true" /><span>批准请假</span>
                    </button>
                    <button type="button" class="ed-btn ed-btn--outline ed-btn--sm table-action-btn" :disabled="busyLeaveId === lv.leave_id || reviewSubmitting" :aria-busy="busyLeaveId === lv.leave_id" @click="openReviewDialog(lv, 'REJECTED')">
                      <X :size="13" aria-hidden="true" /><span>驳回</span>
                    </button>
                  </template>
                  <button v-else-if="lv.approval_status === 'APPROVED'" type="button" class="ed-btn btn-sage ed-btn--sm table-action-btn" :disabled="busyLeaveId === lv.leave_id" :aria-busy="busyLeaveId === lv.leave_id" @click="handleReportBack(lv)">
                    <Undo2 :size="13" aria-hidden="true" /><span>{{ busyLeaveId === lv.leave_id ? '登记中…' : '协助登记销假' }}</span>
                  </button>
                  <span v-else class="mono-meta text-muted nowrap-piece">已归档</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        </div>
      </Transition>
    </section>

    <LeaveFormModals
      :is-teacher="isTeacher"
      :my-display-name="myDisplayName"
      :open-activities="openActivities"
      :leave-types="LEAVE_TYPES"
      :type-meta="typeMeta"
      :show-apply="showApplyModal"
      :submitting-leave="submittingLeave"
      :review-target="reviewTarget"
      :review-submitting="reviewSubmitting"
      @close-apply="showApplyModal = false"
      @submit-create="handleCreateLeave"
      @close-review="reviewTarget = null"
      @submit-review="submitReviewDecision"
    />
  </div>
</template>

<style scoped>
.leave-page { display: flex; flex-direction: column; gap: 20px; min-width: 0; }

.leave-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  border-bottom: 2px solid var(--tech-blue);
}

.head-title-group,
.head-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.leave-title { font-size: clamp(1.6rem, 2.3vw, 2.05rem); color: var(--ink-primary); }

.teacher-head-stats {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
  padding: 6px 14px;
  min-height: 36px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  font-size: 13px;
  box-shadow: var(--shadow-xs);
}

.head-stat-cell { display: inline-flex; align-items: baseline; gap: 5px; white-space: nowrap; flex-shrink: 0; }
.head-stat-label { color: var(--ink-secondary); font-size: 12.5px; white-space: nowrap; flex-shrink: 0; }
.head-right .ed-btn { flex-shrink: 0; }

.filter-tools {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.leave-search-input { width: 220px; padding-right: 26px; }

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

.search-clear-btn:hover { color: var(--ink-primary); }

.filter-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}

.filter-chip-btn:hover { background-color: var(--surface-hover); border-color: var(--border-strong); color: var(--ink-primary); }
.filter-chip-btn.is-active-brass { background-color: var(--brass-soft); border-color: var(--brass); color: var(--brass); }
.filter-chip-btn.is-active-accent { background-color: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.chip-count { padding: 0 5px; font-family: var(--font-mono); font-size: 11px; background-color: rgba(20, 28, 38, 0.06); white-space: nowrap; flex-shrink: 0; }
.filter-chip-btn.is-active-brass .chip-count { background-color: rgba(138, 106, 47, 0.16); }
.filter-chip-btn.is-active-accent .chip-count { background-color: rgba(122, 12, 53, 0.14); }

.type-select { width: 148px; height: 34px; font-size: 13px; flex-shrink: 0; }

.result-summary-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 8px 14px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  font-size: 12.5px;
}

.reset-inline-btn {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  text-decoration: underline;
  text-underline-offset: 3px;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}
.reset-inline-btn:hover { color: var(--accent); }

.leave-content-zone { min-width: 0; }
.empty-box, .table-surface { border: 1px solid var(--border-default); background-color: var(--surface-card); box-shadow: var(--shadow-inset-top), var(--shadow-xs); }

.leave-view-swap-enter-active {
  transition:
    opacity 210ms var(--ease-editorial),
    transform 230ms var(--ease-editorial);
}

.leave-view-swap-leave-active {
  transition:
    opacity 125ms var(--ease-in-fast),
    transform 125ms var(--ease-in-fast);
}

.leave-view-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.leave-view-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.is-rule-pending { --leave-tone: var(--brass); }
.is-rule-approved { --leave-tone: var(--tech-blue); }
.is-rule-reported { --leave-tone: var(--jade); }
.is-rule-rejected { --leave-tone: var(--accent); }

.leave-bento-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  min-width: 0;
}

.leave-bento-card {
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  transition:
    transform 220ms var(--ease-editorial),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.leave-bento-card.has-conflict {
  border-color: var(--accent-border);
  border-top-color: var(--accent);
}

.leave-bento-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-strong);
  border-top-color: var(--leave-tone, var(--tech-blue));
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.leave-bento-card.has-conflict:hover {
  border-color: var(--border-shimmer-wine);
  border-top-color: var(--accent);
}

.leave-card-header,
.leave-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  flex-wrap: wrap;
  padding: 12px 18px;
  background-color: var(--bg-canvas);
}

.leave-card-header { border-bottom: 1px solid var(--border-default); }
.leave-card-foot { border-top: 1px solid var(--border-default); }

.header-meta, .foot-contact-chips { display: flex; align-items: center; gap: 8px 12px; flex-wrap: wrap; min-width: 0; flex: 1 1 auto; }
.card-status-badge { flex-shrink: 0; }
.strip-no { font-size: 12px; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.strip-applicant { display: inline-flex; align-items: baseline; flex-wrap: wrap; font-size: 14px; font-weight: 700; color: var(--ink-primary); min-width: 0; }
.applicant-name-inline { white-space: nowrap; flex-shrink: 0; }
.applicant-dorm { font-weight: 500; color: var(--ink-secondary); white-space: nowrap; flex-shrink: 0; }

.mentor-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.chip-icon,
.banner-icon,
.note-icon { flex-shrink: 0; }

.leave-card-body {
  flex: 1;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.leave-bento-headline {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--ink-primary);
  overflow-wrap: break-word;
  transition: color 180ms var(--ease-editorial);
}

.leave-bento-card:hover .leave-bento-headline { color: var(--tech-blue); }
.leave-bento-card.has-conflict:hover .leave-bento-headline,
.leave-bento-card.is-rule-rejected:hover .leave-bento-headline { color: var(--accent-ink); }

.leave-date-band {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  min-width: 0;
  transition: border-color 180ms var(--ease-editorial), background-color 180ms var(--ease-editorial);
}

.leave-bento-card:hover .leave-date-band {
  background-color: var(--bg-subtle);
  border-color: var(--border-default);
  border-top-color: var(--leave-tone, var(--tech-blue));
}

.date-icon { color: var(--leave-tone, var(--tech-blue)); flex-shrink: 0; }
.date-range-text { white-space: nowrap; }
.leave-bento-reason { font-size: 14.5px; line-height: 1.62; color: var(--ink-secondary); overflow-wrap: break-word; }

.exempt-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 11px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  color: var(--tech-blue);
  font-size: 13px;
  line-height: 1.48;
  min-width: 0;
}

.exempt-banner .banner-icon { margin-top: 2px; }
.banner-text { min-width: 0; overflow-wrap: break-word; }

.conflict-callout {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  flex-wrap: wrap;
  padding: 10px 12px;
  background: linear-gradient(180deg, rgba(122, 12, 53, 0.06) 0%, var(--danger-soft) 100%);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), 0 1px 3px rgba(122, 12, 53, 0.06);
  font-size: 13px;
  line-height: 1.48;
  min-width: 0;
  transition: border-color 180ms var(--ease-editorial), box-shadow 200ms var(--ease-editorial);
}

.leave-bento-card:hover .conflict-callout {
  border-color: var(--border-shimmer-wine);
  border-top-color: var(--accent);
  box-shadow: var(--shadow-inset-top), 0 2px 8px -2px rgba(122, 12, 53, 0.14);
}

.conflict-callout.is-table {
  width: 100%;
  padding: 6px 7px;
  gap: 4px 6px;
  font-size: 11.5px;
  line-height: 1.4;
  box-shadow: none;
}

.conflict-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background-color: var(--accent);
  border: 1px solid var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), 0 1px 2px rgba(122, 12, 53, 0.16);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
  flex-shrink: 0;
}

.conflict-tag.is-compact { padding: 1px 6px; font-size: 11px; }
.conflict-text { flex: 1 1 160px; min-width: 0; font-weight: 600; color: var(--accent-ink); overflow-wrap: break-word; }
.conflict-callout.is-table .conflict-text { flex: 1 1 100%; }

.leave-timeline {
  list-style: none;
  margin: 2px 0 0;
  padding: 8px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
}

.timeline-node {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 5px 6px;
  border: 1px solid transparent;
  min-width: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.timeline-node:hover {
  background-color: var(--surface-card);
  border-color: var(--border-default);
  transform: translateY(-1px);
}

.timeline-head { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
.timeline-dot {
  width: 8px;
  height: 8px;
  flex-shrink: 0;
  border: 1px solid var(--border-strong);
  background-color: var(--surface-card);
  transition: transform 180ms var(--ease-editorial), box-shadow 180ms var(--ease-editorial);
}
.timeline-node.is-done .timeline-dot { background-color: var(--jade); border-color: var(--jade); box-shadow: 0 0 0 2px rgba(31, 106, 88, 0.14); }
.timeline-node.is-active .timeline-dot { background-color: var(--brass); border-color: var(--brass); box-shadow: 0 0 0 2px rgba(138, 106, 47, 0.22); }
.timeline-node.is-rejected .timeline-dot { background-color: var(--accent); border-color: var(--accent); box-shadow: 0 0 0 2px rgba(122, 12, 53, 0.18); }
.timeline-node:hover .timeline-dot { transform: scale(1.18); }
.timeline-copy { display: flex; flex-direction: column; min-width: 0; }
.timeline-label { font-size: 12px; font-weight: 600; line-height: 1.3; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; transition: color 180ms var(--ease-editorial); }
.timeline-node.is-muted .timeline-label, .timeline-node.is-pending .timeline-label { color: var(--ink-muted); }
.timeline-node:hover .timeline-label { color: var(--ink-primary); }
.timeline-detail {
  display: block;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.35;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: color 180ms var(--ease-editorial);
}
.timeline-node:hover .timeline-detail { color: var(--ink-secondary); }

.review-feedback-box {
  margin-top: auto;
  padding: 9px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-top: 2px solid var(--leave-tone, var(--tech-blue));
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.leave-bento-card.is-rule-rejected .review-feedback-box { background-color: var(--accent-soft); }
.review-text { font-size: 13px; line-height: 1.55; color: var(--ink-secondary); overflow-wrap: break-word; }
.report-back-note { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; color: var(--jade); flex-wrap: wrap; }

.contact-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--ink-secondary); min-width: 0; max-width: 100%; }
.contact-chip.is-mentor { white-space: nowrap; flex-shrink: 0; }
.contact-chip.is-proof { color: var(--tech-blue); font-weight: 600; }
.contact-chip-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.foot-actions { display: inline-flex; align-items: center; gap: 8px; margin-left: auto; flex-shrink: 0; }
.foot-actions .ed-btn { flex-shrink: 0; }

.btn-sage { background-color: var(--jade-soft); color: var(--jade); border: 1px solid var(--jade-border); }
.btn-sage:hover:not(:disabled) { background-color: var(--jade); border-color: var(--jade); color: var(--ink-on-brand); }

.nowrap-piece { white-space: nowrap; flex-shrink: 0; }

.leave-table { table-layout: fixed; width: 100%; }
.leave-table .col-no-type { width: 12%; }
.leave-table .col-applicant { width: 17%; }
.leave-table .col-schedule { width: 27%; }
.leave-table .col-exempt { width: 18%; }
.leave-table .col-status { width: 12%; }
.leave-table .col-actions { width: 14%; }

.leave-table thead th { border-top: none; background-color: var(--bg-canvas); padding: 12px 10px; }
.leave-table tbody td { padding: 12px 10px; vertical-align: top; transition: background-color 160ms var(--ease-editorial); }
.leave-table tbody tr.is-rule-pending td { background-color: #FBF8F1; }
.leave-table tbody tr.has-conflict-row td { background-color: #FCF7F9; }
.leave-table tbody tr:hover td { background-color: var(--surface-hover); }

.no-type-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; min-width: 0; }
.leave-no-sub { font-size: 11.5px; line-height: 1.35; color: var(--ink-secondary); white-space: nowrap; }

.applicant-cell { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.applicant-name-row { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 6px; min-width: 0; }
.applicant-name { font-size: 13.5px; font-weight: 600; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.applicant-sub-meta { display: flex; align-items: center; flex-wrap: wrap; column-gap: 4px; font-size: 11.5px; line-height: 1.35; min-width: 0; }
.mentor-row-meta { font-size: 12px; color: var(--ink-secondary); line-height: 1.35; min-width: 0; }

.schedule-cell { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.schedule-time { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 5px; row-gap: 1px; font-size: 12px; line-height: 1.35; color: var(--ink-primary); }
.schedule-dest { display: flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--ink-secondary); min-width: 0; }
.dest-tag { display: inline-flex; align-items: center; gap: 3px; color: var(--ink-primary); font-weight: 600; max-width: 56%; min-width: 0; flex-shrink: 0; }
.dest-tag-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.dest-sep { flex-shrink: 0; }
.dest-reason { flex: 1 1 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.schedule-extra { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; font-size: 11.5px; color: var(--ink-muted); min-width: 0; }
.extra-chip { display: inline-flex; align-items: center; gap: 4px; max-width: 100%; min-width: 0; }
.extra-chip.is-proof { color: var(--tech-blue); }
.extra-chip-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }

.exempt-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; min-width: 0; }
.exempt-title { display: block; font-size: 12.5px; color: var(--ink-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }
.status-cell { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; }
.status-sub { display: flex; flex-wrap: wrap; column-gap: 4px; font-size: 11.5px; line-height: 1.35; }
.table-actions { display: flex; align-items: center; flex-wrap: nowrap; gap: 6px; }
.table-action-btn { flex-shrink: 0; }

@media (max-width: 1240px) {
  .leave-table thead th,
  .leave-table tbody td { padding: 10px 6px; }

  .leave-table .col-no-type { width: 13.5%; }
  .leave-table .col-applicant { width: 17.5%; }
  .leave-table .col-schedule { width: 26.5%; }
  .leave-table .col-exempt { width: 18.5%; }
  .leave-table .col-status { width: 11.5%; }
  .leave-table .col-actions { width: 12.5%; }

  .leave-no-sub { font-size: 11px; }
  .table-actions { flex-direction: column; align-items: stretch; gap: 5px; }
  .table-action-btn { width: 100%; padding: 0 7px; font-size: 12px; min-height: 28px; gap: 4px; }
}

@media (max-width: 1220px) {
  .leave-timeline { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 14px; }
}

@media (max-width: 960px) {
  .leave-table { min-width: 900px; }
}

@media (max-width: 860px) {
  .leave-bento-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 720px) {
  .filter-tools, .search-wrap, .leave-search-input { width: 100%; }
}

@media (max-width: 520px) {
  .leave-timeline { grid-template-columns: 1fr; }
  .date-range-text { white-space: normal; }
  .leave-card-header, .leave-card-body, .leave-card-foot { padding-left: 14px; padding-right: 14px; }
}

@media (prefers-reduced-motion: reduce) {
  .leave-bento-card,
  .leave-bento-headline,
  .leave-date-band,
  .conflict-callout,
  .timeline-node,
  .timeline-dot,
  .timeline-label,
  .timeline-detail,
  .filter-chip-btn,
  .search-clear-btn,
  .leave-table tbody td,
  .leave-view-swap-enter-active,
  .leave-view-swap-leave-active {
    transition-duration: 0.01ms !important;
  }
  .leave-bento-card:hover,
  .timeline-node:hover,
  .timeline-node:hover .timeline-dot {
    transform: none;
  }
  .leave-view-swap-enter-from,
  .leave-view-swap-leave-to {
    transform: none;
  }
}
</style>
