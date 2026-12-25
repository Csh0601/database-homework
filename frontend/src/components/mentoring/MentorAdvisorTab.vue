<script setup>
import { computed, reactive, ref, watch } from 'vue'
import {
  AlertCircle,
  CalendarClock,
  CalendarPlus,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  MapPin,
  Star,
  XCircle,
} from 'lucide-vue-next'
import EditorialTabs from '../ui/EditorialTabs.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import {
  inviteMentorConsultation,
  confirmMentorConsultation,
  completeMentorConsultation,
  cancelMentorConsultation,
  pushToast,
} from '../../api/client'
import {
  extractErrorMessage,
  formatDateRange,
  formatDateTime,
} from '../../utils/format'
import { getCappedStaggerMs } from '../../composables/useMotion'

const DEFAULT_LOCATION = '沧海校区致真楼10楼导师办公室 / 腾讯会议'

const TOPIC_OPTIONS = [
  { value: 'ACADEMIC_PLAN', label: '学业规划', desc: '培养方案与选课规划' },
  { value: 'RESEARCH_LAB', label: '科研入组', desc: '科研进组与实验研讨' },
  { value: 'COMPETITION', label: '学科竞赛', desc: '学科竞赛与大创指导' },
  { value: 'CAREER_GROWTH', label: '生涯发展', desc: '深造就业与成长规划' },
  { value: 'CARE_CHECKIN', label: '学业关怀', desc: '学业关怀与状态谈心' },
]

const TOPIC_LABEL_MAP = Object.fromEntries(TOPIC_OPTIONS.map((t) => [t.value, t.label]))

const STATUS_META = {
  REQUESTED: { label: '待确认排期', tone: 'brass' },
  CONFIRMED: { label: '已确认排期', tone: 'tech' },
  COMPLETED: { label: '已完成归档', tone: 'jade' },
  CANCELLED: { label: '已取消', tone: 'muted' },
  NO_SHOW: { label: '未到场', tone: 'accent' },
}

const MENTOR_STATUS_FILTERS = [
  { key: 'ALL', label: '全部状态' },
  { key: 'REQUESTED', label: '待确认' },
  { key: 'CONFIRMED', label: '已确认' },
  { key: 'COMPLETED', label: '已归档' },
  { key: 'CANCELLED', label: '已取消' },
  { key: 'NO_SHOW', label: '未到场' },
]

const props = defineProps({
  consultations: { type: Array, default: () => [] },
  summary: {
    type: Object,
    default: () => ({
      total: 0,
      requested: 0,
      confirmed: 0,
      completed: 0,
      cancelled: 0,
      no_show: 0,
    }),
  },
  mentees: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  initialTab: { type: String, default: '' },
  initialStudentId: { type: [Number, String], default: null },
  reload: { type: Function, default: null },
})

const emit = defineEmits(['updated'])

const activeTab = ref('schedule')
const mentorGradeFilter = ref('ALL')
const mentorStudentFilter = ref('ALL')
const mentorStatusFilter = ref('ALL')

// Mentor invite form
const inviteForm = reactive({
  student_id: '',
  topic_category: 'RESEARCH_LAB',
  topic_title: '',
  student_agenda: '',
  scheduled_start: '',
  scheduled_end: '',
  meeting_location: DEFAULT_LOCATION,
})
const inviteSubmitting = ref(false)
const inviteFormError = ref('')
const inviteInitialSnapshot = ref('')

// Inline card actions
const cancelConfirmId = ref(null)
const cancelSubmittingId = ref(null)

const confirmOpenId = ref(null)
const confirmDraft = reactive({
  scheduled_start: '',
  scheduled_end: '',
  meeting_location: '',
})
const confirmSubmitting = ref(false)
const confirmError = ref('')
const confirmInitialSnapshot = ref('')

const completeOpenId = ref(null)
const completeDraft = reactive({
  outcome: 'COMPLETED',
  mentor_minutes: '',
  follow_up_action: '',
})
const completeSubmitting = ref(false)
const completeError = ref('')
const completeInitialSnapshot = ref('')

function snapshotInviteForm(f) {
  return JSON.stringify({
    student_id: String(f.student_id ?? ''),
    topic_category: String(f.topic_category ?? ''),
    topic_title: String(f.topic_title ?? '').trim(),
    student_agenda: String(f.student_agenda ?? '').trim(),
    scheduled_start: String(f.scheduled_start ?? '').trim(),
    scheduled_end: String(f.scheduled_end ?? '').trim(),
    meeting_location: String(f.meeting_location ?? '').trim(),
  })
}

function snapshotConfirmDraft(f) {
  return JSON.stringify({
    scheduled_start: String(f.scheduled_start ?? '').trim(),
    scheduled_end: String(f.scheduled_end ?? '').trim(),
    meeting_location: String(f.meeting_location ?? '').trim(),
  })
}

function snapshotCompleteDraft(f) {
  return JSON.stringify({
    outcome: String(f.outcome ?? 'COMPLETED'),
    mentor_minutes: String(f.mentor_minutes ?? '').trim(),
    follow_up_action: String(f.follow_up_action ?? '').trim(),
  })
}

const isInviteFormDirty = computed(() => {
  if (inviteSubmitting.value || !inviteInitialSnapshot.value) return false
  return snapshotInviteForm(inviteForm) !== inviteInitialSnapshot.value
})

const isConfirmDraftDirty = computed(() => {
  if (confirmOpenId.value === null || confirmSubmitting.value || !confirmInitialSnapshot.value) {
    return false
  }
  return snapshotConfirmDraft(confirmDraft) !== confirmInitialSnapshot.value
})

const isCompleteDraftDirty = computed(() => {
  if (completeOpenId.value === null || completeSubmitting.value || !completeInitialSnapshot.value) {
    return false
  }
  return snapshotCompleteDraft(completeDraft) !== completeInitialSnapshot.value
})

const isDirty = computed(
  () => isInviteFormDirty.value || isCompleteDraftDirty.value || isConfirmDraftDirty.value,
)

const discardMessage = computed(() => {
  if (isCompleteDraftDirty.value) return '导师指导纪要尚未归档，关闭抽屉后已写内容将丢失，确认放弃吗？'
  if (isInviteFormDirty.value) return '主动邀约表单尚未提交，关闭抽屉后已填内容将丢失，确认放弃吗？'
  if (isConfirmDraftDirty.value) return '约谈排期修改尚未确认，关闭抽屉后修改内容将丢失，确认放弃吗？'
  return '当前存在未保存的编辑内容，关闭抽屉后修改将丢失，确认放弃吗？'
})

function pad2(n) {
  return String(n).padStart(2, '0')
}

function toDatetimeLocalValue(raw) {
  if (!raw) return ''
  const str = String(raw).trim()
  const match = str.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[T\s](\d{1,2}):(\d{1,2})/)
  if (match) {
    return `${match[1]}-${pad2(match[2])}-${pad2(match[3])}T${pad2(match[4])}:${pad2(match[5])}`
  }
  const dt = new Date(str)
  if (Number.isNaN(dt.getTime())) return ''
  return `${dt.getFullYear()}-${pad2(dt.getMonth() + 1)}-${pad2(dt.getDate())}T${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`
}

function toApiDatetime(localVal) {
  const s = String(localVal || '').trim()
  if (!s) return ''
  const normalized = s.replace('T', ' ')
  return /^\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}$/.test(normalized) ? `${normalized}:00` : normalized
}

function getDefaultSlotRange() {
  const base = new Date()
  base.setDate(base.getDate() + 1)
  base.setHours(14, 30, 0, 0)
  const end = new Date(base.getTime() + 45 * 60 * 1000)
  return {
    start: toDatetimeLocalValue(base),
    end: toDatetimeLocalValue(end),
  }
}

function resetInviteForm(preferredStudentId = null) {
  const slot = getDefaultSlotRange()
  inviteForm.student_id = preferredStudentId
    ? String(preferredStudentId)
    : props.mentees[0]?.student_id
      ? String(props.mentees[0].student_id)
      : ''
  inviteForm.topic_category = 'RESEARCH_LAB'
  inviteForm.topic_title = ''
  inviteForm.student_agenda = ''
  inviteForm.scheduled_start = slot.start
  inviteForm.scheduled_end = slot.end
  inviteForm.meeting_location = DEFAULT_LOCATION
  inviteFormError.value = ''
  inviteInitialSnapshot.value = snapshotInviteForm(inviteForm)
}

function resetConfirmEditor() {
  confirmOpenId.value = null
  confirmDraft.scheduled_start = ''
  confirmDraft.scheduled_end = ''
  confirmDraft.meeting_location = ''
  confirmError.value = ''
  confirmInitialSnapshot.value = ''
}

function resetCompleteEditor() {
  completeOpenId.value = null
  completeDraft.outcome = 'COMPLETED'
  completeDraft.mentor_minutes = ''
  completeDraft.follow_up_action = ''
  completeError.value = ''
  completeInitialSnapshot.value = ''
}

function getCardStaggerStyle(index) {
  return {
    '--stagger-i': index,
    animationDelay: `${getCappedStaggerMs(index, 32, 280)}ms`,
  }
}

function statusClassOf(raw) {
  const key = String(raw || '').toLowerCase().replace(/_/g, '-')
  return key ? `is-status-${key}` : ''
}

function extractFriendlyError(err, fallback) {
  if (err?.status === 409) {
    const conflictText =
      (typeof err?.data?.detail === 'string' && err.data.detail.trim()) ||
      (typeof err?.message === 'string' && err.message.trim()) ||
      '该时间段与现有约谈安排冲突，请调整预约时段后重试'
    return conflictText
  }
  return extractErrorMessage(err, fallback) || fallback
}

function statusMetaOf(raw) {
  return STATUS_META[String(raw || '').toUpperCase()] || { label: String(raw || '未知'), tone: 'muted' }
}

function topicLabelOf(item) {
  const cat = String(item?.topic_category || '').toUpperCase()
  return TOPIC_LABEL_MAP[cat] || item?.topic_category_label || '科研指导'
}

const tabItems = computed(() => [
  { key: 'schedule', label: '约谈日程与纪要', count: props.summary.total },
  { key: 'invite', label: '主动邀约学生', count: props.mentees.length },
])

const mentorGradeOptions = computed(() => {
  const years = new Set([2024, 2025, 2026])
  props.mentees.forEach((m) => {
    if (m.grade_year) years.add(Number(m.grade_year))
  })
  props.consultations.forEach((c) => {
    if (c.grade_year) years.add(Number(c.grade_year))
  })
  return Array.from(years).sort((a, b) => a - b)
})

const mentorStudentOptions = computed(() => {
  if (mentorGradeFilter.value === 'ALL') return props.mentees
  const gy = Number(mentorGradeFilter.value)
  return props.mentees.filter((m) => Number(m.grade_year) === gy)
})

const filteredMentorConsultations = computed(() => {
  return props.consultations.filter((item) => {
    if (mentorGradeFilter.value !== 'ALL' && Number(item.grade_year) !== Number(mentorGradeFilter.value)) {
      return false
    }
    if (mentorStudentFilter.value !== 'ALL' && Number(item.student_id) !== Number(mentorStudentFilter.value)) {
      return false
    }
    if (
      mentorStatusFilter.value !== 'ALL' &&
      String(item.consultation_status || '').toUpperCase() !== mentorStatusFilter.value
    ) {
      return false
    }
    return true
  })
})

watch(
  () => [props.initialTab, props.initialStudentId],
  ([tab, studentId]) => {
    cancelConfirmId.value = null
    resetConfirmEditor()
    resetCompleteEditor()
    activeTab.value = tab === 'invite' ? 'invite' : 'schedule'
    mentorGradeFilter.value = 'ALL'
    mentorStatusFilter.value = 'ALL'
    mentorStudentFilter.value =
      studentId !== null && studentId !== undefined && studentId !== ''
        ? String(studentId)
        : 'ALL'
    resetInviteForm(studentId)
  },
  { immediate: true },
)

watch(mentorGradeFilter, () => {
  if (
    mentorStudentFilter.value !== 'ALL' &&
    !mentorStudentOptions.value.some((m) => String(m.student_id) === String(mentorStudentFilter.value))
  ) {
    mentorStudentFilter.value = 'ALL'
  }
})

watch(
  () => props.mentees,
  (list) => {
    if (!inviteForm.student_id && Array.isArray(list) && list.length > 0) {
      const wasInviteClean = !isInviteFormDirty.value
      inviteForm.student_id = props.initialStudentId
        ? String(props.initialStudentId)
        : String(list[0].student_id)
      if (wasInviteClean) {
        inviteInitialSnapshot.value = snapshotInviteForm(inviteForm)
      }
    }
  },
)

async function handleSubmitInvite() {
  if (inviteSubmitting.value) return
  inviteFormError.value = ''
  const sid = Number(inviteForm.student_id)
  const title = inviteForm.topic_title.trim()
  const agenda = inviteForm.student_agenda.trim()
  const location = inviteForm.meeting_location.trim()
  if (!Number.isFinite(sid) || sid <= 0) {
    inviteFormError.value = '请选择一位受邀指导学生。'
    return
  }
  if (title.length < 2) {
    inviteFormError.value = '约谈主题至少填写 2 个字。'
    return
  }
  if (agenda.length < 4) {
    inviteFormError.value = '邀约议题与准备提纲至少填写 4 个字。'
    return
  }
  if (!inviteForm.scheduled_start || !inviteForm.scheduled_end) {
    inviteFormError.value = '请选择约谈开始与结束时间。'
    return
  }
  if (inviteForm.scheduled_end <= inviteForm.scheduled_start) {
    inviteFormError.value = '约谈结束时间必须晚于开始时间。'
    return
  }
  if (location.length < 2) {
    inviteFormError.value = '请填写约谈地点或线上会议室。'
    return
  }

  inviteSubmitting.value = true
  try {
    const res = await inviteMentorConsultation({
      student_id: sid,
      topic_category: inviteForm.topic_category,
      topic_title: title,
      student_agenda: agenda,
      scheduled_start: toApiDatetime(inviteForm.scheduled_start),
      scheduled_end: toApiDatetime(inviteForm.scheduled_end),
      meeting_location: location,
    })
    pushToast({
      type: 'success',
      title: '已发起主动邀约',
      message: res?.message || '该约谈已直接生效并确认排期。',
    })
    resetInviteForm(sid)
    activeTab.value = 'schedule'
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    inviteFormError.value = extractFriendlyError(err, '发起约谈邀约失败，请检查时段并重试')
  } finally {
    inviteSubmitting.value = false
  }
}

function openConfirmEditor(item) {
  resetCompleteEditor()
  cancelConfirmId.value = null
  confirmError.value = ''
  if (confirmOpenId.value === item.consultation_id) {
    resetConfirmEditor()
    return
  }
  confirmOpenId.value = item.consultation_id
  confirmDraft.scheduled_start = toDatetimeLocalValue(item.scheduled_start)
  confirmDraft.scheduled_end = toDatetimeLocalValue(item.scheduled_end)
  confirmDraft.meeting_location = item.meeting_location || DEFAULT_LOCATION
  confirmInitialSnapshot.value = snapshotConfirmDraft(confirmDraft)
}

async function handleConfirmSchedule(item) {
  if (confirmSubmitting.value) return
  confirmError.value = ''
  if (!confirmDraft.scheduled_start || !confirmDraft.scheduled_end) {
    confirmError.value = '请填写完整的开始与结束时间。'
    return
  }
  if (confirmDraft.scheduled_end <= confirmDraft.scheduled_start) {
    confirmError.value = '结束时间必须晚于开始时间。'
    return
  }
  const location = confirmDraft.meeting_location.trim()
  if (location.length < 2) {
    confirmError.value = '请填写约谈地点或线上会议号。'
    return
  }

  confirmSubmitting.value = true
  try {
    const res = await confirmMentorConsultation(item.consultation_id, {
      scheduled_start: toApiDatetime(confirmDraft.scheduled_start),
      scheduled_end: toApiDatetime(confirmDraft.scheduled_end),
      meeting_location: location,
    })
    pushToast({
      type: 'success',
      title: '已确认约谈排期',
      message: res?.message || `约谈 ${item.consultation_no} 已确认生效。`,
    })
    resetConfirmEditor()
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    confirmError.value = extractFriendlyError(err, '确认排期失败，请稍后重试')
  } finally {
    confirmSubmitting.value = false
  }
}

function openCompleteEditor(item) {
  resetConfirmEditor()
  cancelConfirmId.value = null
  completeError.value = ''
  if (completeOpenId.value === item.consultation_id) {
    resetCompleteEditor()
    return
  }
  completeOpenId.value = item.consultation_id
  completeDraft.outcome = 'COMPLETED'
  completeDraft.mentor_minutes = item.mentor_minutes || ''
  completeDraft.follow_up_action = item.follow_up_action || ''
  completeInitialSnapshot.value = snapshotCompleteDraft(completeDraft)
}

async function handleCompleteSubmit(item) {
  if (completeSubmitting.value) return
  completeError.value = ''
  const minutes = completeDraft.mentor_minutes.trim()
  const followUp = completeDraft.follow_up_action.trim()
  if (completeDraft.outcome === 'COMPLETED' && minutes.length < 5) {
    completeError.value = '归档已完成约谈时，导师指导纪要至少填写 5 个字。'
    return
  }

  completeSubmitting.value = true
  try {
    const res = await completeMentorConsultation(item.consultation_id, {
      outcome: completeDraft.outcome,
      mentor_minutes: minutes || null,
      follow_up_action: followUp || null,
    })
    pushToast({
      type: 'success',
      title: completeDraft.outcome === 'COMPLETED' ? '指导纪要已归档' : '已登记未到场',
      message: res?.message || `约谈 ${item.consultation_no} 已完成结项处理。`,
    })
    resetCompleteEditor()
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    completeError.value = extractFriendlyError(err, '结项归档失败，请稍后重试')
  } finally {
    completeSubmitting.value = false
  }
}

async function handleConfirmCancel(item) {
  if (cancelSubmittingId.value !== null) return
  cancelSubmittingId.value = item.consultation_id
  try {
    const res = await cancelMentorConsultation(item.consultation_id)
    pushToast({
      type: 'success',
      title: '约谈已取消',
      message: res?.message || `约谈 ${item.consultation_no} 已取消，对应时段已释放。`,
    })
    cancelConfirmId.value = null
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    pushToast({
      type: 'error',
      title: '取消预约失败',
      message: extractFriendlyError(err, '无法取消该约谈预约，请稍后重试'),
    })
  } finally {
    cancelSubmittingId.value = null
  }
}

defineExpose({
  isDirty,
  discardMessage,
})
</script>

<template>
  <EditorialTabs v-model="activeTab" :items="tabItems" aria-label="导师约谈管理切换" />

  <!-- 导师 Tab 1：约谈日程与纪要 -->
  <section v-if="activeTab === 'schedule'" class="mg-list-section" aria-label="名下学生约谈日程与纪要">
    <div class="mg-mentor-toolbar">
      <div class="mg-filter-row">
        <div class="mg-filter-bar" role="group" aria-label="按年级筛选">
          <button
            type="button"
            class="mg-filter-chip"
            :class="{ 'is-active': mentorGradeFilter === 'ALL' }"
            :aria-pressed="mentorGradeFilter === 'ALL'"
            @click="mentorGradeFilter = 'ALL'"
          >
            全部三届
          </button>
          <button
            v-for="gy in mentorGradeOptions"
            :key="gy"
            type="button"
            class="mg-filter-chip tabular-nums"
            :class="{ 'is-active': Number(mentorGradeFilter) === gy }"
            :aria-pressed="Number(mentorGradeFilter) === gy"
            @click="mentorGradeFilter = gy"
          >
            {{ gy }}级
          </button>
        </div>

        <select
          v-model="mentorStudentFilter"
          class="ed-select mg-compact-select"
          aria-label="按名下指导学生筛选"
        >
          <option value="ALL">全部名下学生 ({{ mentorStudentOptions.length }})</option>
          <option
            v-for="stu in mentorStudentOptions"
            :key="stu.student_id"
            :value="String(stu.student_id)"
          >
            {{ stu.grade_year }}级 · {{ stu.real_name }} ({{ stu.student_no }})
          </option>
        </select>
      </div>

      <div class="mg-filter-bar" role="group" aria-label="按约谈状态筛选">
        <button
          v-for="st in MENTOR_STATUS_FILTERS"
          :key="st.key"
          type="button"
          class="mg-filter-chip"
          :class="{ 'is-active': mentorStatusFilter === st.key }"
          :aria-pressed="mentorStatusFilter === st.key"
          @click="mentorStatusFilter = st.key"
        >
          <span>{{ st.label }}</span>
        </button>
      </div>
    </div>

    <SkeletonLoader
      v-if="loading && consultations.length === 0"
      variant="list"
      :count="3"
      label="正在加载约谈记录"
    />

    <EmptyState
      v-else-if="filteredMentorConsultations.length === 0"
      variant="document"
      compact
      title="当前筛选条件下暂无约谈记录"
      description="可调整年级、学生或状态筛选，或前往「主动邀约学生」发起一对一面谈。"
    >
      <template
        v-if="mentorGradeFilter !== 'ALL' || mentorStudentFilter !== 'ALL' || mentorStatusFilter !== 'ALL'"
        #action
      >
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="
            mentorGradeFilter = 'ALL';
            mentorStudentFilter = 'ALL';
            mentorStatusFilter = 'ALL'
          "
        >
          重置筛选条件
        </button>
      </template>
    </EmptyState>

    <div v-else class="mg-card-list">
      <article
        v-for="(item, idx) in filteredMentorConsultations"
        :key="item.consultation_id"
        class="mg-record-card mg-stagger-item"
        :class="[
          statusClassOf(item.consultation_status),
          {
            'is-editing':
              confirmOpenId === item.consultation_id ||
              completeOpenId === item.consultation_id ||
              cancelConfirmId === item.consultation_id,
          },
        ]"
        :style="getCardStaggerStyle(idx)"
      >
        <header class="mg-card-head">
          <div class="mg-card-title-group">
            <div class="mg-card-badges">
              <span class="ed-tag is-ink tabular-nums">
                {{ item.grade_year }}级 · {{ item.student_name }} ({{ item.student_no }})
              </span>
              <span class="ed-tag is-tech">{{ topicLabelOf(item) }}</span>
              <span class="mg-no mono-meta">{{ item.consultation_no }}</span>
            </div>
            <h3 class="mg-card-title">{{ item.topic_title }}</h3>
          </div>
          <StatusBadge
            :tone="statusMetaOf(item.consultation_status).tone"
            :label="statusMetaOf(item.consultation_status).label"
            dot
            size="sm"
          />
        </header>

        <div class="mg-card-meta mono-meta">
          <span class="mg-meta-cell">
            <Clock :size="13" aria-hidden="true" />
            <span>{{ formatDateRange(item.scheduled_start, item.scheduled_end) }}</span>
          </span>
          <span class="mg-meta-cell">
            <MapPin :size="13" aria-hidden="true" />
            <span>{{ item.meeting_location }}</span>
          </span>
        </div>

        <div v-if="item.student_agenda" class="mg-text-block">
          <span class="mg-block-label">议程与准备提纲</span>
          <p class="mg-block-body">{{ item.student_agenda }}</p>
        </div>

        <!-- REQUESTED：确认排期内联表单 / 取消 -->
        <template v-if="item.consultation_status === 'REQUESTED'">
          <Transition name="mg-inline-reveal">
            <form
              v-if="confirmOpenId === item.consultation_id"
              class="mg-inline-editor"
              novalidate
              @submit.prevent="handleConfirmSchedule(item)"
            >
              <div class="mg-editor-title">确认约谈排期（可按需微调时段与地点）</div>
              <p v-if="confirmError" class="mg-inline-err" role="alert">{{ confirmError }}</p>
              <div class="form-grid-2">
                <div class="field">
                  <label class="field-label" :for="`mg-conf-start-${item.consultation_id}`">开始时间</label>
                  <input
                    :id="`mg-conf-start-${item.consultation_id}`"
                    v-model="confirmDraft.scheduled_start"
                    type="datetime-local"
                    class="ed-input"
                    :disabled="confirmSubmitting"
                    required
                  />
                </div>
                <div class="field">
                  <label class="field-label" :for="`mg-conf-end-${item.consultation_id}`">结束时间</label>
                  <input
                    :id="`mg-conf-end-${item.consultation_id}`"
                    v-model="confirmDraft.scheduled_end"
                    type="datetime-local"
                    class="ed-input"
                    :disabled="confirmSubmitting"
                    required
                  />
                </div>
              </div>
              <div class="field">
                <label class="field-label" :for="`mg-conf-loc-${item.consultation_id}`">约谈地点 / 线上会议号</label>
                <input
                  :id="`mg-conf-loc-${item.consultation_id}`"
                  v-model="confirmDraft.meeting_location"
                  type="text"
                  class="ed-input"
                  maxlength="120"
                  :disabled="confirmSubmitting"
                  required
                />
              </div>
              <div class="mg-inline-btns">
                <button
                  type="submit"
                  class="ed-btn ed-btn--tech ed-btn--sm"
                  :disabled="confirmSubmitting"
                  :aria-busy="confirmSubmitting"
                >
                  <CheckCircle2 :size="14" aria-hidden="true" />
                  <span>{{ confirmSubmitting ? '正在确认排期…' : '确认并通知学生' }}</span>
                </button>
                <button
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="confirmSubmitting"
                  @click="resetConfirmEditor"
                >
                  收起
                </button>
              </div>
            </form>
          </Transition>

          <footer class="mg-card-foot">
            <Transition name="mg-inline-reveal" mode="out-in">
              <div
                v-if="cancelConfirmId === item.consultation_id"
                key="mentor-req-cancel"
                class="mg-cancel-confirm"
                role="alert"
              >
                <span>确认取消本次学生约谈预约？取消后将释放对应时段。</span>
                <div class="mg-inline-btns">
                  <button
                    type="button"
                    class="ed-btn ed-btn--accent ed-btn--sm"
                    :disabled="cancelSubmittingId === item.consultation_id"
                    :aria-busy="cancelSubmittingId === item.consultation_id"
                    :aria-label="`确认取消学生 ${item.student_name} 的约谈预约`"
                    @click="handleConfirmCancel(item)"
                  >
                    {{ cancelSubmittingId === item.consultation_id ? '正在取消…' : '确认取消' }}
                  </button>
                  <button
                    type="button"
                    class="ed-btn ed-btn--outline ed-btn--sm"
                    :disabled="cancelSubmittingId === item.consultation_id"
                    @click="cancelConfirmId = null"
                  >
                    返回
                  </button>
                </div>
              </div>
              <div v-else key="mentor-req-actions" class="mg-card-actions">
                <button
                  type="button"
                  class="ed-btn ed-btn--tech ed-btn--sm"
                  :disabled="confirmSubmitting || cancelSubmittingId !== null"
                  :aria-expanded="confirmOpenId === item.consultation_id"
                  @click="openConfirmEditor(item)"
                >
                  <CalendarClock :size="14" aria-hidden="true" />
                  <span>{{ confirmOpenId === item.consultation_id ? '收起排期表单' : '确认排期' }}</span>
                </button>
                <button
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="confirmSubmitting || cancelSubmittingId !== null"
                  :aria-label="`取消学生 ${item.student_name} 的约谈预约`"
                  @click="cancelConfirmId = item.consultation_id"
                >
                  <XCircle :size="13" aria-hidden="true" />
                  <span>取消</span>
                </button>
              </div>
            </Transition>
          </footer>
        </template>

        <!-- CONFIRMED：完成并归档纪要 / 标记未到场 / 取消 -->
        <template v-else-if="item.consultation_status === 'CONFIRMED'">
          <Transition name="mg-inline-reveal">
            <form
              v-if="completeOpenId === item.consultation_id"
              class="mg-inline-editor is-complete"
              novalidate
              @submit.prevent="handleCompleteSubmit(item)"
            >
              <div class="mg-editor-title">约谈结项与指导纪要归档</div>
              <p v-if="completeError" class="mg-inline-err" role="alert">{{ completeError }}</p>

              <div class="mg-outcome-row" role="radiogroup" aria-label="选择结项状态">
                <button
                  type="button"
                  role="radio"
                  class="mg-filter-chip"
                  :class="{ 'is-active': completeDraft.outcome === 'COMPLETED' }"
                  :aria-checked="completeDraft.outcome === 'COMPLETED'"
                  :disabled="completeSubmitting"
                  @click="completeDraft.outcome = 'COMPLETED'"
                >
                  正常完成并归档纪要
                </button>
                <button
                  type="button"
                  role="radio"
                  class="mg-filter-chip"
                  :class="{ 'is-active': completeDraft.outcome === 'NO_SHOW' }"
                  :aria-checked="completeDraft.outcome === 'NO_SHOW'"
                  :disabled="completeSubmitting"
                  @click="completeDraft.outcome = 'NO_SHOW'"
                >
                  学生未按约到场
                </button>
              </div>

              <div class="field">
                <label class="field-label" :for="`mg-comp-minutes-${item.consultation_id}`">
                  <span>
                    导师指导纪要
                    <template v-if="completeDraft.outcome === 'COMPLETED'">（必填，至少 5 字）</template>
                    <template v-else>（选填备注）</template>
                  </span>
                  <span class="mg-field-hint mono-meta">
                    {{ completeDraft.mentor_minutes.trim().length }} 字
                  </span>
                </label>
                <textarea
                  :id="`mg-comp-minutes-${item.consultation_id}`"
                  v-model="completeDraft.mentor_minutes"
                  class="ed-textarea"
                  rows="3"
                  maxlength="4000"
                  :disabled="completeSubmitting"
                  placeholder="记录本次指导核心结论、文献阅读要求、实验排期建议或心理状态关怀要点…"
                  @keydown.ctrl.enter.prevent="handleCompleteSubmit(item)"
                  @keydown.meta.enter.prevent="handleCompleteSubmit(item)"
                />
              </div>

              <div class="field">
                <label class="field-label" :for="`mg-comp-followup-${item.consultation_id}`">下阶段行动项（选填）</label>
                <input
                  :id="`mg-comp-followup-${item.consultation_id}`"
                  v-model="completeDraft.follow_up_action"
                  type="text"
                  class="ed-input"
                  maxlength="255"
                  :disabled="completeSubmitting"
                  placeholder="例如：两周内复现基线实验并提交 1 页实验对比报告"
                />
              </div>

              <div class="mg-inline-btns">
                <button
                  type="submit"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="completeSubmitting"
                  :aria-busy="completeSubmitting"
                >
                  <ClipboardCheck :size="14" aria-hidden="true" />
                  <span>
                    {{
                      completeSubmitting
                        ? completeDraft.outcome === 'COMPLETED'
                          ? '正在归档纪要…'
                          : '正在登记状态…'
                        : completeDraft.outcome === 'COMPLETED'
                          ? '提交并归档纪要'
                          : '登记未到场'
                    }}
                  </span>
                </button>
                <button
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="completeSubmitting"
                  @click="resetCompleteEditor"
                >
                  收起
                </button>
              </div>
            </form>
          </Transition>

          <footer class="mg-card-foot">
            <Transition name="mg-inline-reveal" mode="out-in">
              <div
                v-if="cancelConfirmId === item.consultation_id"
                key="mentor-conf-cancel"
                class="mg-cancel-confirm"
                role="alert"
              >
                <span>确认取消本次已确认的约谈安排？取消后将同步告知学生。</span>
                <div class="mg-inline-btns">
                  <button
                    type="button"
                    class="ed-btn ed-btn--accent ed-btn--sm"
                    :disabled="cancelSubmittingId === item.consultation_id"
                    :aria-busy="cancelSubmittingId === item.consultation_id"
                    :aria-label="`确认取消与 ${item.student_name} 的已确认约谈`"
                    @click="handleConfirmCancel(item)"
                  >
                    {{ cancelSubmittingId === item.consultation_id ? '正在取消…' : '确认取消' }}
                  </button>
                  <button
                    type="button"
                    class="ed-btn ed-btn--outline ed-btn--sm"
                    :disabled="cancelSubmittingId === item.consultation_id"
                    @click="cancelConfirmId = null"
                  >
                    返回
                  </button>
                </div>
              </div>
              <div v-else key="mentor-conf-actions" class="mg-card-actions">
                <button
                  type="button"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="completeSubmitting || cancelSubmittingId !== null"
                  :aria-expanded="completeOpenId === item.consultation_id"
                  @click="openCompleteEditor(item)"
                >
                  <ClipboardCheck :size="14" aria-hidden="true" />
                  <span>{{ completeOpenId === item.consultation_id ? '收起归档表单' : '完成并归档纪要' }}</span>
                </button>
                <button
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  :disabled="completeSubmitting || cancelSubmittingId !== null"
                  :aria-label="`取消与 ${item.student_name} 的已确认约谈`"
                  @click="cancelConfirmId = item.consultation_id"
                >
                  <XCircle :size="13" aria-hidden="true" />
                  <span>取消</span>
                </button>
              </div>
            </Transition>
          </footer>
        </template>

        <!-- COMPLETED：展示归档纪要与学生评价星级 -->
        <template v-else-if="item.consultation_status === 'COMPLETED'">
          <div v-if="item.mentor_minutes" class="mg-minutes-box">
            <div class="mg-minutes-head">
              <ClipboardCheck :size="14" aria-hidden="true" />
              <span>归档指导纪要</span>
              <span v-if="item.completed_at" class="mg-minutes-time mono-meta">
                {{ formatDateTime(item.completed_at) }}
              </span>
            </div>
            <p class="mg-block-body">{{ item.mentor_minutes }}</p>
            <div v-if="item.follow_up_action" class="mg-followup-row">
              <strong>下阶段行动项：</strong>
              <span>{{ item.follow_up_action }}</span>
            </div>
          </div>

          <div class="mg-rating-done">
            <div class="mg-stars-row">
              <span class="mg-block-label">学生满意度反馈</span>
              <template v-if="item.student_rating != null">
                <span class="mg-stars-display">
                  <Star
                    v-for="s in 5"
                    :key="s"
                    :size="14"
                    :class="s <= Number(item.student_rating) ? 'is-filled' : 'is-empty'"
                    aria-hidden="true"
                  />
                </span>
                <strong class="mono-meta">{{ item.student_rating }}.0 / 5</strong>
              </template>
              <span v-else class="mg-muted-inline">学生暂未提交评价</span>
            </div>
            <p v-if="item.student_feedback" class="mg-feedback-text">
              {{ item.student_feedback }}
            </p>
          </div>
        </template>
      </article>
    </div>
  </section>

  <!-- 导师 Tab 2：主动邀约学生 -->
  <form
    v-else
    class="mg-form"
    novalidate
    @submit.prevent="handleSubmitInvite"
  >
    <div v-if="inviteFormError" class="mg-alert is-danger" role="alert">
      <div class="mg-alert-copy">
        <AlertCircle :size="15" aria-hidden="true" />
        <span>{{ inviteFormError }}</span>
      </div>
    </div>

    <EmptyState
      v-if="mentees.length === 0 && !loading"
      variant="grid"
      compact
      title="当前名下暂无可邀约的在籍指导学生"
      description="完成学业导师配对后，名下各年级指导学生将自动同步至此名单。"
    />

    <template v-else>
      <div class="field">
        <label class="field-label" for="mg-inv-student">选择名下指导学生（跨 2024–2026 级）</label>
        <select
          id="mg-inv-student"
          v-model="inviteForm.student_id"
          class="ed-select"
          :disabled="inviteSubmitting"
          required
        >
          <option value="" disabled>请选择受邀学生</option>
          <option
            v-for="stu in mentees"
            :key="stu.student_id"
            :value="String(stu.student_id)"
          >
            [{{ stu.grade_year }}级] {{ stu.real_name }}（{{ stu.student_no }}）
          </option>
        </select>
      </div>

      <div class="field">
        <label class="field-label" for="mg-inv-cat">约谈主题分类</label>
        <div id="mg-inv-cat" class="mg-topic-grid" role="radiogroup" aria-label="选择邀约主题分类">
          <button
            v-for="opt in TOPIC_OPTIONS"
            :key="opt.value"
            type="button"
            role="radio"
            class="mg-topic-pill"
            :class="{ 'is-active': inviteForm.topic_category === opt.value }"
            :aria-checked="inviteForm.topic_category === opt.value"
            :disabled="inviteSubmitting"
            @click="inviteForm.topic_category = opt.value"
          >
            <span class="mg-topic-label">{{ opt.label }}</span>
            <span class="mg-topic-desc">{{ opt.desc }}</span>
          </button>
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="mg-inv-title">约谈主题</label>
        <input
          id="mg-inv-title"
          v-model="inviteForm.topic_title"
          type="text"
          class="ed-input"
          maxlength="120"
          placeholder="例如：本学期科研进度阶段复盘与论文选题面谈"
          :disabled="inviteSubmitting"
          required
        />
      </div>

      <div class="field">
        <label class="field-label" for="mg-inv-agenda">邀约议题与准备提纲（至少 4 字）</label>
        <textarea
          id="mg-inv-agenda"
          v-model="inviteForm.student_agenda"
          class="ed-textarea"
          rows="3"
          maxlength="2000"
          placeholder="请说明本次面谈重点与学生需提前准备的材料…"
          :disabled="inviteSubmitting"
          required
          @keydown.ctrl.enter.prevent="handleSubmitInvite"
          @keydown.meta.enter.prevent="handleSubmitInvite"
        />
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="mg-inv-start">开始时间</label>
          <input
            id="mg-inv-start"
            v-model="inviteForm.scheduled_start"
            type="datetime-local"
            class="ed-input"
            :disabled="inviteSubmitting"
            required
          />
        </div>
        <div class="field">
          <label class="field-label" for="mg-inv-end">结束时间</label>
          <input
            id="mg-inv-end"
            v-model="inviteForm.scheduled_end"
            type="datetime-local"
            class="ed-input"
            :disabled="inviteSubmitting"
            required
          />
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="mg-inv-loc">约谈地点 / 线上会议室</label>
        <input
          id="mg-inv-loc"
          v-model="inviteForm.meeting_location"
          type="text"
          class="ed-input"
          maxlength="120"
          :disabled="inviteSubmitting"
          required
        />
      </div>

      <div class="mg-form-foot">
        <span class="mg-privacy-hint">
          <CheckCircle2 :size="13" aria-hidden="true" />
          <span>导师主动发起的邀约提交后直接生效为「已确认排期」</span>
        </span>
        <button
          type="submit"
          class="ed-btn ed-btn--tech"
          :disabled="inviteSubmitting"
          :aria-busy="inviteSubmitting"
        >
          <CalendarPlus :size="15" aria-hidden="true" />
          <span>{{ inviteSubmitting ? '正在发起邀约…' : '发起主动邀约' }}</span>
        </button>
      </div>
    </template>
  </form>
</template>

<style scoped>
.mg-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

.mg-alert {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  background-color: var(--danger-soft);
  color: var(--danger);
  font-size: 13px;
  line-height: 1.5;
}

.mg-alert-copy {
  display: inline-flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
}

.mg-alert-copy > svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.mg-meta-cell {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.mg-meta-cell > svg {
  flex-shrink: 0;
  color: var(--ink-muted);
}

.mg-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.mg-field-hint {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
}

.mg-topic-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.mg-topic-pill:last-child:nth-child(odd) {
  grid-column: 1 / -1;
}

.mg-topic-pill {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 9px 11px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  text-align: left;
  cursor: pointer;
  transition:
    transform 180ms var(--ease-out-expo),
    border-color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-out-expo),
    color 160ms var(--ease-editorial);
}

.mg-topic-pill::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(90deg, var(--accent) 0%, var(--brass-bright) 100%);
  transition:
    transform 260ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.mg-topic-pill:hover {
  transform: translateY(-1px);
  border-color: var(--tech-blue-border);
  background-color: var(--bg-canvas);
  box-shadow: var(--shadow-xs);
}

.mg-topic-pill:hover::before {
  opacity: 0.65;
  transform: scaleX(1);
}

.mg-topic-pill:active:not(:disabled) {
  transform: translateY(0) scale(0.985);
}

.mg-topic-pill:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.mg-topic-pill:hover:disabled {
  transform: none;
  border-color: var(--border-default);
  background-color: var(--surface-card);
  box-shadow: none;
}

.mg-topic-pill:hover:disabled::before {
  opacity: 0;
}

.mg-topic-pill.is-active {
  border-color: var(--accent);
  background-color: var(--accent-soft);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.mg-topic-pill.is-active::before {
  opacity: 1;
  transform: scaleX(1);
}

.mg-topic-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
}

.mg-topic-pill.is-active .mg-topic-label {
  color: var(--accent);
}

.mg-topic-desc {
  font-size: 12px;
  color: var(--ink-muted);
}

.mg-form-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.mg-privacy-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.mg-list-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.mg-mentor-toolbar {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 14px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
}

.mg-filter-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.mg-filter-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.mg-filter-chip {
  height: 28px;
  padding: 0 10px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 150ms var(--ease-editorial),
    border-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial);
}

.mg-filter-chip:hover {
  border-color: var(--tech-blue-border);
  color: var(--tech-blue);
}

.mg-filter-chip.is-active {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.mg-filter-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.mg-compact-select {
  height: 32px;
  width: auto;
  min-width: 210px;
  max-width: 100%;
  font-size: 13px;
}

.mg-card-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mg-record-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
  transition:
    transform 200ms var(--ease-out-expo),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo);
}

.mg-record-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--tech-blue) 0%,
    var(--tech-blue-bright) 58%,
    var(--brass-bright) 100%
  );
  transition:
    transform 300ms var(--ease-out-expo),
    opacity 200ms var(--ease-out-expo);
}

.mg-record-card.is-status-requested::before {
  background: linear-gradient(
    90deg,
    var(--brass) 0%,
    var(--brass-bright) 62%,
    var(--accent-bright) 100%
  );
}

.mg-record-card.is-status-completed::before {
  background: linear-gradient(
    90deg,
    var(--jade) 0%,
    var(--jade-bright) 64%,
    var(--brass-bright) 100%
  );
}

.mg-record-card.is-status-no-show::before {
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 100%);
}

.mg-record-card:hover {
  transform: translate3d(0, -1.5px, 0);
  background-color: var(--surface-elevated);
  border-color: var(--border-hover-paper);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.mg-record-card:hover::before {
  opacity: 0.95;
  transform: scaleX(1);
}

.mg-record-card.is-editing {
  background-color: var(--surface-elevated);
  border-color: var(--tech-blue-border);
  box-shadow: var(--shadow-inset-top), var(--shadow-md);
}

.mg-record-card.is-editing::before {
  opacity: 1;
  transform: scaleX(1);
}

.mg-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
}

.mg-card-title-group {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  flex: 1 1 auto;
}

.mg-card-badges {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.mg-no {
  font-size: 12px;
  color: var(--ink-muted);
}

.mg-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--ink-primary);
  overflow-wrap: anywhere;
}

.mg-card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.mg-text-block {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
}

.mg-block-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-secondary);
}

.mg-block-body {
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-primary);
  white-space: pre-wrap;
  word-break: break-word;
}

.mg-minutes-box {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 11px 13px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
}

.mg-minutes-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--jade);
}

.mg-minutes-time {
  margin-left: auto;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.mg-followup-row {
  padding-top: 7px;
  border-top: 1px dashed var(--jade-border);
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-primary);
}

.mg-rating-done {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 9px 12px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
}

.mg-stars-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12.5px;
}

.mg-stars-display {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.mg-stars-display .is-filled {
  color: var(--brass);
  fill: var(--brass);
}

.mg-stars-display .is-empty {
  color: var(--border-strong);
}

.mg-feedback-text {
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.5;
}

.mg-muted-inline {
  font-size: 12px;
  color: var(--ink-muted);
}

.mg-inline-reveal-enter-active {
  transition:
    opacity 240ms var(--ease-out-expo),
    transform 240ms var(--ease-out-expo);
}

.mg-inline-reveal-leave-active {
  transition:
    opacity 150ms var(--ease-in-fast),
    transform 150ms var(--ease-in-fast);
}

.mg-inline-reveal-enter-from {
  opacity: 0;
  transform: translate3d(0, -8px, 0);
}

.mg-inline-reveal-leave-to {
  opacity: 0;
  transform: translate3d(0, -6px, 0);
}

.mg-inline-editor {
  display: flex;
  flex-direction: column;
  gap: 11px;
  padding: 13px 14px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.mg-inline-editor.is-complete {
  border-color: var(--accent-border);
  border-top-color: var(--accent);
}

.mg-inline-editor.is-complete .mg-editor-title {
  color: var(--accent);
}

.mg-editor-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--tech-blue);
}

.mg-outcome-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.mg-inline-err {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--danger);
}

.mg-card-foot {
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.mg-card-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
}

.mg-cancel-confirm {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  padding: 9px 11px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--danger);
}

.mg-inline-btns {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

@media (max-width: 600px) {
  .mg-topic-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  .mg-stagger-item {
    animation: none;
  }

  .mg-topic-pill,
  .mg-topic-pill::before,
  .mg-filter-chip,
  .mg-record-card,
  .mg-record-card::before,
  .mg-inline-reveal-enter-active,
  .mg-inline-reveal-leave-active {
    transition: none;
  }

  .mg-topic-pill:hover,
  .mg-topic-pill:active,
  .mg-record-card:hover,
  .mg-inline-reveal-enter-from,
  .mg-inline-reveal-leave-to {
    transform: none;
  }
}
</style>
