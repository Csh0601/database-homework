<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import {
  AlertCircle,
  CalendarPlus,
  ClipboardCheck,
  Clock,
  Lock,
  Mail,
  MapPin,
  Sparkles,
  Star,
  UserCheck,
  XCircle,
} from 'lucide-vue-next'
import EditorialTabs from '../ui/EditorialTabs.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import {
  createMentorConsultation,
  rateMentorConsultation,
  cancelMentorConsultation,
  pushToast,
} from '../../api/client'
import {
  extractErrorMessage,
  formatDateRange,
  formatDateTime,
} from '../../utils/format'
import { getCappedStaggerMs, prefersReducedMotion } from '../../composables/useMotion'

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

const STUDENT_STATUS_FILTERS = [
  { key: 'ALL', label: '全部' },
  { key: 'REQUESTED', label: '待确认' },
  { key: 'CONFIRMED', label: '已确认' },
  { key: 'COMPLETED', label: '已完成' },
  { key: 'CANCELLED', label: '已取消' },
]

const STAR_LABELS = Object.freeze({
  1: '待改进',
  2: '较一般',
  3: '较满意',
  4: '很满意',
  5: '非常满意',
})

const props = defineProps({
  boundMentor: { type: Object, default: null },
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
  loading: { type: Boolean, default: false },
  initialTab: { type: String, default: '' },
  reload: { type: Function, default: null },
})

const emit = defineEmits(['updated'])

const activeTab = ref('book')
const studentStatusFilter = ref('ALL')

// Student booking form
const bookForm = reactive({
  topic_category: 'RESEARCH_LAB',
  topic_title: '',
  student_agenda: '',
  scheduled_start: '',
  scheduled_end: '',
  meeting_location: DEFAULT_LOCATION,
})
const bookSubmitting = ref(false)
const bookFormError = ref('')
const bookInitialSnapshot = ref('')

// Inline card actions
const cancelConfirmId = ref(null)
const cancelSubmittingId = ref(null)

const ratingDrafts = reactive({})
const ratingHoverMap = reactive({})
const ratingPulseMap = reactive({})
const ratingPulseTimers = new Map()
const ratingSubmittingId = ref(null)

function snapshotBookForm(f) {
  return JSON.stringify({
    topic_category: String(f.topic_category ?? ''),
    topic_title: String(f.topic_title ?? '').trim(),
    student_agenda: String(f.student_agenda ?? '').trim(),
    scheduled_start: String(f.scheduled_start ?? '').trim(),
    scheduled_end: String(f.scheduled_end ?? '').trim(),
    meeting_location: String(f.meeting_location ?? '').trim(),
  })
}

const isBookFormDirty = computed(() => {
  if (bookSubmitting.value || !bookInitialSnapshot.value) return false
  return snapshotBookForm(bookForm) !== bookInitialSnapshot.value
})

const isRatingDraftDirty = computed(() => {
  if (ratingSubmittingId.value !== null) return false
  return Object.values(ratingDrafts).some((d) => Boolean(d && String(d.student_feedback ?? '').trim()))
})

const isDirty = computed(() => isBookFormDirty.value || isRatingDraftDirty.value)

const discardMessage = computed(() => {
  if (isBookFormDirty.value) return '约谈预约草稿尚未提交，关闭抽屉后已填内容将丢失，确认放弃吗？'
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

function resetBookForm() {
  const slot = getDefaultSlotRange()
  bookForm.topic_category = 'RESEARCH_LAB'
  bookForm.topic_title = ''
  bookForm.student_agenda = ''
  bookForm.scheduled_start = slot.start
  bookForm.scheduled_end = slot.end
  bookForm.meeting_location = props.boundMentor?.office_room
    ? `${props.boundMentor.office_room} / 腾讯会议`
    : DEFAULT_LOCATION
  bookFormError.value = ''
  bookInitialSnapshot.value = snapshotBookForm(bookForm)
}

function clearRatingDrafts() {
  Object.keys(ratingDrafts).forEach((k) => {
    delete ratingDrafts[k]
  })
  Object.keys(ratingHoverMap).forEach((k) => {
    delete ratingHoverMap[k]
  })
  Object.keys(ratingPulseMap).forEach((k) => {
    delete ratingPulseMap[k]
  })
  ratingPulseTimers.forEach((timerId) => clearTimeout(timerId))
  ratingPulseTimers.clear()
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

function ensureRatingDraft(id) {
  if (!ratingDrafts[id]) {
    ratingDrafts[id] = { student_rating: 5, student_feedback: '', error: '' }
  }
  return ratingDrafts[id]
}

function getEffectiveRating(id) {
  const hovered = Number(ratingHoverMap[id] || 0)
  if (hovered >= 1 && hovered <= 5) return hovered
  return ensureRatingDraft(id).student_rating
}

function isStarPreviewing(id) {
  const hovered = Number(ratingHoverMap[id] || 0)
  return hovered >= 1 && hovered <= 5
}

function onStarHover(id, star) {
  ratingHoverMap[id] = star
}

function onStarLeave(id) {
  ratingHoverMap[id] = 0
}

function onSelectStar(id, star) {
  ensureRatingDraft(id).student_rating = star
  if (prefersReducedMotion()) return
  if (ratingPulseTimers.has(id)) {
    clearTimeout(ratingPulseTimers.get(id))
  }
  ratingPulseMap[id] = 0
  requestAnimationFrame(() => {
    ratingPulseMap[id] = star
    const timerId = setTimeout(() => {
      ratingPulseTimers.delete(id)
      if (ratingPulseMap[id] === star) {
        ratingPulseMap[id] = 0
      }
    }, 260)
    ratingPulseTimers.set(id, timerId)
  })
}

onBeforeUnmount(() => {
  ratingPulseTimers.forEach((timerId) => clearTimeout(timerId))
  ratingPulseTimers.clear()
})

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
  { key: 'book', label: '预约新约谈' },
  { key: 'records', label: '我的指导记录', count: props.summary.total },
])

const filteredStudentConsultations = computed(() => {
  const list = props.consultations
  if (studentStatusFilter.value === 'ALL') return list
  return list.filter(
    (item) => String(item.consultation_status || '').toUpperCase() === studentStatusFilter.value,
  )
})

watch(
  () => props.initialTab,
  (tab) => {
    cancelConfirmId.value = null
    clearRatingDrafts()
    activeTab.value = tab === 'records' ? 'records' : 'book'
    studentStatusFilter.value = 'ALL'
    resetBookForm()
  },
  { immediate: true },
)

watch(
  () => props.boundMentor?.office_room,
  (officeRoom) => {
    if (officeRoom && bookForm.meeting_location === DEFAULT_LOCATION) {
      const wasBookClean = !isBookFormDirty.value
      bookForm.meeting_location = `${officeRoom} / 腾讯会议`
      if (wasBookClean) {
        bookInitialSnapshot.value = snapshotBookForm(bookForm)
      }
    }
  },
)

async function handleSubmitBook() {
  if (bookSubmitting.value) return
  bookFormError.value = ''
  if (!props.boundMentor) {
    bookFormError.value = '您当前尚未绑定学业导师，请联系辅导员协助配对后再提交预约。'
    return
  }
  const title = bookForm.topic_title.trim()
  const agenda = bookForm.student_agenda.trim()
  const location = bookForm.meeting_location.trim()
  if (title.length < 2) {
    bookFormError.value = '约谈主题至少填写 2 个字。'
    return
  }
  if (agenda.length < 4) {
    bookFormError.value = '预约议程与待解问题至少填写 4 个字，便于导师提前准备。'
    return
  }
  if (!bookForm.scheduled_start || !bookForm.scheduled_end) {
    bookFormError.value = '请选择期望的约谈开始与结束时间。'
    return
  }
  if (bookForm.scheduled_end <= bookForm.scheduled_start) {
    bookFormError.value = '预约结束时间必须晚于开始时间。'
    return
  }
  if (location.length < 2) {
    bookFormError.value = '请填写拟约谈地点或线上会议方式。'
    return
  }

  bookSubmitting.value = true
  try {
    const res = await createMentorConsultation({
      topic_category: bookForm.topic_category,
      topic_title: title,
      student_agenda: agenda,
      scheduled_start: toApiDatetime(bookForm.scheduled_start),
      scheduled_end: toApiDatetime(bookForm.scheduled_end),
      meeting_location: location,
    })
    pushToast({
      type: 'success',
      title: '约谈预约已提交',
      message: res?.message || '已发送至学业导师，待确认排期。',
    })
    resetBookForm()
    activeTab.value = 'records'
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    bookFormError.value = extractFriendlyError(err, '预约提交失败，请检查时段并重试')
  } finally {
    bookSubmitting.value = false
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

async function handleSubmitRating(item) {
  if (ratingSubmittingId.value !== null) return
  const draft = ensureRatingDraft(item.consultation_id)
  draft.error = ''
  const score = Number(draft.student_rating)
  if (!Number.isFinite(score) || score < 1 || score > 5) {
    draft.error = '请选择 1 至 5 星满意度评分。'
    return
  }
  ratingSubmittingId.value = item.consultation_id
  try {
    const res = await rateMentorConsultation(item.consultation_id, {
      student_rating: score,
      student_feedback: draft.student_feedback.trim(),
    })
    pushToast({
      type: 'success',
      title: '评价已提交',
      message: res?.message || '感谢提交本次导师指导反馈。',
    })
    delete ratingDrafts[item.consultation_id]
    if (props.reload) await props.reload()
    emit('updated')
  } catch (err) {
    draft.error = extractFriendlyError(err, '提交评价失败，请稍后重试')
  } finally {
    ratingSubmittingId.value = null
  }
}

defineExpose({
  isDirty,
  discardMessage,
})
</script>

<template>
  <section class="mg-mentor-card" aria-label="本人绑定学业导师信息">
    <template v-if="boundMentor">
      <div class="mg-mentor-head">
        <div class="mg-mentor-ident">
          <span class="mg-role-pill">
            <UserCheck :size="13" aria-hidden="true" />
            <span>绑定学业导师</span>
          </span>
          <strong class="mg-mentor-name">{{ boundMentor.mentor_name }}</strong>
          <span v-if="boundMentor.mentor_title" class="ed-tag is-tech">
            {{ boundMentor.mentor_title }}
          </span>
          <span v-if="boundMentor.mentor_remark" class="ed-tag is-brass">
            {{ boundMentor.mentor_remark }}
          </span>
        </div>
        <div class="mg-summary-strip mono-meta tabular-nums">
          <span>待确认 {{ summary.requested }}</span>
          <span class="mg-dot-sep" aria-hidden="true">·</span>
          <span>已确认 {{ summary.confirmed }}</span>
          <span class="mg-dot-sep" aria-hidden="true">·</span>
          <span>已归档 {{ summary.completed }}</span>
        </div>
      </div>

      <div class="mg-mentor-meta">
        <span v-if="boundMentor.office_room" class="mg-meta-cell">
          <MapPin :size="13" aria-hidden="true" />
          <span>{{ boundMentor.office_room }}</span>
        </span>
        <span v-if="boundMentor.email" class="mg-meta-cell">
          <Mail :size="13" aria-hidden="true" />
          <span>{{ boundMentor.email }}</span>
        </span>
        <span v-if="boundMentor.research_area" class="mg-meta-cell mg-meta-research">
          <Sparkles :size="13" aria-hidden="true" />
          <span>研究方向：{{ boundMentor.research_area }}</span>
        </span>
      </div>
    </template>

    <div v-else class="mg-mentor-empty">
      <UserCheck :size="18" class="mg-empty-ico" aria-hidden="true" />
      <div class="mg-empty-copy">
        <strong>当前暂未分配学业导师</strong>
        <p>请联系本年级专职辅导员协助完成学业导师双选配对，配对完成后即可在此发起科研与学业约谈。</p>
      </div>
    </div>
  </section>

  <EditorialTabs v-model="activeTab" :items="tabItems" aria-label="导师约谈学生操作切换" />

  <!-- 学生 Tab 1：预约新约谈 -->
  <form
    v-if="activeTab === 'book'"
    class="mg-form"
    novalidate
    @submit.prevent="handleSubmitBook"
  >
    <div v-if="bookFormError" class="mg-alert is-danger" role="alert">
      <div class="mg-alert-copy">
        <AlertCircle :size="15" aria-hidden="true" />
        <span>{{ bookFormError }}</span>
      </div>
    </div>

    <div class="field">
      <label class="field-label" for="mg-stu-cat">约谈主题分类</label>
      <div id="mg-stu-cat" class="mg-topic-grid" role="radiogroup" aria-label="选择约谈主题分类">
        <button
          v-for="opt in TOPIC_OPTIONS"
          :key="opt.value"
          type="button"
          role="radio"
          class="mg-topic-pill"
          :class="{ 'is-active': bookForm.topic_category === opt.value }"
          :aria-checked="bookForm.topic_category === opt.value"
          :disabled="!boundMentor || bookSubmitting"
          @click="bookForm.topic_category = opt.value"
        >
          <span class="mg-topic-label">{{ opt.label }}</span>
          <span class="mg-topic-desc">{{ opt.desc }}</span>
        </button>
      </div>
    </div>

    <div class="field">
      <label class="field-label" for="mg-stu-title">
        <span>约谈主题</span>
        <span class="mg-field-hint mono-meta">{{ bookForm.topic_title.trim().length }}/120</span>
      </label>
      <input
        id="mg-stu-title"
        v-model="bookForm.topic_title"
        type="text"
        class="ed-input"
        maxlength="120"
        placeholder="例如：视觉大模型课题组入组方向与本学期实验计划请教"
        :disabled="!boundMentor || bookSubmitting"
        required
      />
    </div>

    <div class="field">
      <label class="field-label" for="mg-stu-agenda">
        <span>预约议程与待解问题</span>
        <span class="mg-field-hint">至少 4 个字，便于导师提前查阅</span>
      </label>
      <textarea
        id="mg-stu-agenda"
        v-model="bookForm.student_agenda"
        class="ed-textarea"
        maxlength="2000"
        rows="4"
        placeholder="请简述本次希望讨论的课程规划、实验进展、竞赛选题或论文阅读疑问…"
        :disabled="!boundMentor || bookSubmitting"
        required
        @keydown.ctrl.enter.prevent="handleSubmitBook"
        @keydown.meta.enter.prevent="handleSubmitBook"
      />
    </div>

    <div class="form-grid-2">
      <div class="field">
        <label class="field-label" for="mg-stu-start">期望开始时间</label>
        <input
          id="mg-stu-start"
          v-model="bookForm.scheduled_start"
          type="datetime-local"
          class="ed-input"
          :disabled="!boundMentor || bookSubmitting"
          required
        />
      </div>
      <div class="field">
        <label class="field-label" for="mg-stu-end">期望结束时间</label>
        <input
          id="mg-stu-end"
          v-model="bookForm.scheduled_end"
          type="datetime-local"
          class="ed-input"
          :disabled="!boundMentor || bookSubmitting"
          required
        />
      </div>
    </div>

    <div class="field">
      <label class="field-label" for="mg-stu-loc">拟约谈地点 / 线上会议方式</label>
      <input
        id="mg-stu-loc"
        v-model="bookForm.meeting_location"
        type="text"
        class="ed-input"
        maxlength="120"
        placeholder="沧海校区致真楼10楼导师办公室 / 腾讯会议"
        :disabled="!boundMentor || bookSubmitting"
        required
      />
    </div>

    <div class="mg-form-foot">
      <span class="mg-privacy-hint">
        <Lock :size="13" aria-hidden="true" />
        <span>约谈议程与导师纪要仅对您本人与绑定导师可见</span>
      </span>
      <button
        type="submit"
        class="ed-btn ed-btn--accent"
        :disabled="!boundMentor || bookSubmitting"
        :aria-busy="bookSubmitting"
      >
        <CalendarPlus :size="15" aria-hidden="true" />
        <span>{{ bookSubmitting ? '正在提交预约…' : '提交约谈预约' }}</span>
      </button>
    </div>
  </form>

  <!-- 学生 Tab 2：我的指导记录 -->
  <section v-else class="mg-list-section" aria-label="我的导师指导记录">
    <div class="mg-filter-bar" role="group" aria-label="按状态筛选约谈记录">
      <button
        v-for="f in STUDENT_STATUS_FILTERS"
        :key="f.key"
        type="button"
        class="mg-filter-chip"
        :class="{ 'is-active': studentStatusFilter === f.key }"
        :aria-pressed="studentStatusFilter === f.key"
        @click="studentStatusFilter = f.key"
      >
        <span>{{ f.label }}</span>
      </button>
    </div>

    <SkeletonLoader
      v-if="loading && consultations.length === 0"
      variant="list"
      :count="3"
      label="正在加载约谈记录"
    />

    <EmptyState
      v-else-if="filteredStudentConsultations.length === 0"
      variant="document"
      compact
      title="暂无符合当前筛选条件的约谈记录"
      description="可切换状态查看其他指导记录，或前往「预约新约谈」向学业导师发起一对一指导。"
    >
      <template v-if="studentStatusFilter !== 'ALL'" #action>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="studentStatusFilter = 'ALL'"
        >
          查看全部记录
        </button>
      </template>
    </EmptyState>

    <div v-else class="mg-card-list">
      <article
        v-for="(item, idx) in filteredStudentConsultations"
        :key="item.consultation_id"
        class="mg-record-card mg-stagger-item"
        :class="[
          statusClassOf(item.consultation_status),
          { 'is-editing': cancelConfirmId === item.consultation_id },
        ]"
        :style="getCardStaggerStyle(idx)"
      >
        <header class="mg-card-head">
          <div class="mg-card-title-group">
            <div class="mg-card-badges">
              <span class="mg-no mono-meta">{{ item.consultation_no }}</span>
              <span class="ed-tag is-tech">{{ topicLabelOf(item) }}</span>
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
          <span v-if="item.mentor_name" class="mg-meta-cell">
            <UserCheck :size="13" aria-hidden="true" />
            <span>{{ item.mentor_name }}</span>
          </span>
        </div>

        <div v-if="item.student_agenda" class="mg-text-block">
          <span class="mg-block-label">预约议程</span>
          <p class="mg-block-body">{{ item.student_agenda }}</p>
        </div>

        <!-- COMPLETED：指导纪要与行动项 + 满意度评价 -->
        <template v-if="item.consultation_status === 'COMPLETED'">
          <div v-if="item.mentor_minutes" class="mg-minutes-box">
            <div class="mg-minutes-head">
              <ClipboardCheck :size="14" aria-hidden="true" />
              <span>导师指导纪要</span>
              <span v-if="item.completed_at" class="mg-minutes-time mono-meta">
                归档于 {{ formatDateTime(item.completed_at) }}
              </span>
            </div>
            <p class="mg-block-body">{{ item.mentor_minutes }}</p>
            <div v-if="item.follow_up_action" class="mg-followup-row">
              <strong>下阶段行动项：</strong>
              <span>{{ item.follow_up_action }}</span>
            </div>
          </div>

          <div v-if="item.student_rating != null" class="mg-rating-done">
            <div class="mg-stars-row" :aria-label="`已评分 ${item.student_rating} 星`">
              <span class="mg-block-label">我的评价</span>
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
            </div>
            <p v-if="item.student_feedback" class="mg-feedback-text">
              {{ item.student_feedback }}
            </p>
          </div>

          <form
            v-else
            class="mg-rate-form"
            novalidate
            @submit.prevent="handleSubmitRating(item)"
          >
            <div class="mg-rate-head">
              <span class="mg-block-label">评价本次导师指导收获</span>
              <div
                class="mg-star-picker"
                :class="{ 'is-previewing': isStarPreviewing(item.consultation_id) }"
                role="radiogroup"
                aria-label="满意度星级评分"
                @mouseleave="onStarLeave(item.consultation_id)"
              >
                <button
                  v-for="s in 5"
                  :key="s"
                  type="button"
                  role="radio"
                  class="mg-star-btn"
                  :class="{
                    'is-lit': s <= getEffectiveRating(item.consultation_id),
                    'is-preview-hit':
                      isStarPreviewing(item.consultation_id) &&
                      s <= getEffectiveRating(item.consultation_id),
                    'is-hovered-target': ratingHoverMap[item.consultation_id] === s,
                    'is-selected-pop': ratingPulseMap[item.consultation_id] === s,
                  }"
                  :disabled="ratingSubmittingId === item.consultation_id"
                  :aria-label="`${s} 星（${STAR_LABELS[s]}）`"
                  :aria-checked="ensureRatingDraft(item.consultation_id).student_rating === s"
                  @mouseenter="onStarHover(item.consultation_id, s)"
                  @focus="onStarHover(item.consultation_id, s)"
                  @blur="onStarLeave(item.consultation_id)"
                  @click="onSelectStar(item.consultation_id, s)"
                >
                  <Star
                    :size="16"
                    :class="
                      s <= getEffectiveRating(item.consultation_id)
                        ? 'is-filled'
                        : 'is-empty'
                    "
                    aria-hidden="true"
                  />
                </button>
                <span
                  class="mg-star-score mono-meta tabular-nums"
                  :class="{ 'is-preview': isStarPreviewing(item.consultation_id) }"
                >
                  {{ getEffectiveRating(item.consultation_id) }} 星 ·
                  {{ STAR_LABELS[getEffectiveRating(item.consultation_id)] }}
                </span>
              </div>
            </div>
            <div class="mg-rate-row">
              <input
                v-model="ensureRatingDraft(item.consultation_id).student_feedback"
                type="text"
                class="ed-input mg-rate-input"
                maxlength="255"
                :disabled="ratingSubmittingId === item.consultation_id"
                :aria-label="`填写「${item.topic_title}」本次指导收获与反馈说明`"
                placeholder="选填：记录本次指导的核心收获或下阶段计划（255 字以内）"
              />
              <button
                type="submit"
                class="ed-btn ed-btn--tech ed-btn--sm"
                :disabled="ratingSubmittingId === item.consultation_id"
                :aria-busy="ratingSubmittingId === item.consultation_id"
              >
                {{ ratingSubmittingId === item.consultation_id ? '正在提交…' : '提交评价' }}
              </button>
            </div>
            <p
              v-if="ensureRatingDraft(item.consultation_id).error"
              class="mg-inline-err"
              role="alert"
            >
              {{ ensureRatingDraft(item.consultation_id).error }}
            </p>
          </form>
        </template>

        <!-- REQUESTED / CONFIRMED：二次确认取消 -->
        <footer
          v-if="['REQUESTED', 'CONFIRMED'].includes(item.consultation_status)"
          class="mg-card-foot"
        >
          <Transition name="mg-inline-reveal" mode="out-in">
            <div
              v-if="cancelConfirmId === item.consultation_id"
              key="stu-cancel-confirm"
              class="mg-cancel-confirm"
              role="alert"
            >
              <span>确认取消该次约谈预约？取消后将释放对应时段。</span>
              <div class="mg-inline-btns">
                <button
                  type="button"
                  class="ed-btn ed-btn--accent ed-btn--sm"
                  :disabled="cancelSubmittingId === item.consultation_id"
                  :aria-busy="cancelSubmittingId === item.consultation_id"
                  :aria-label="`确认取消约谈「${item.topic_title}」`"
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
                  保留预约
                </button>
              </div>
            </div>
            <div v-else key="stu-cancel-action" class="mg-card-actions">
              <button
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                :disabled="cancelSubmittingId !== null"
                :aria-label="`取消约谈预约「${item.topic_title}」`"
                @click="cancelConfirmId = item.consultation_id"
              >
                <XCircle :size="13" aria-hidden="true" />
                <span>取消预约</span>
              </button>
            </div>
          </Transition>
        </footer>
      </article>
    </div>
  </section>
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

.mg-mentor-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 15px 16px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
}

.mg-mentor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.mg-mentor-ident {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.mg-role-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
}

.mg-mentor-name {
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 700;
  color: var(--ink-primary);
}

.mg-summary-strip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.mg-dot-sep {
  color: var(--ink-muted);
}

.mg-mentor-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  font-size: 12.5px;
  color: var(--ink-secondary);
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

.mg-meta-research {
  flex-basis: 100%;
  color: var(--ink-primary);
}

.mg-mentor-empty {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.mg-empty-ico {
  flex-shrink: 0;
  color: var(--brass);
  margin-top: 2px;
}

.mg-empty-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  color: var(--ink-secondary);
}

.mg-empty-copy strong {
  font-size: 14px;
  color: var(--ink-primary);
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

.mg-stars-display .is-filled,
.mg-star-btn .is-filled {
  color: var(--brass);
  fill: var(--brass);
}

.mg-stars-display .is-empty,
.mg-star-btn .is-empty {
  color: var(--border-strong);
}

.mg-feedback-text {
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.5;
}

.mg-rate-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 11px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
}

.mg-rate-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.mg-star-picker {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 6px 2px 4px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-subtle);
  transition:
    border-color 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial);
}

.mg-star-picker.is-previewing {
  border-color: var(--brass-border);
  background-color: var(--brass-soft);
}

.mg-star-btn {
  width: 26px;
  height: 26px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    transform 180ms var(--ease-out-expo),
    background-color 150ms var(--ease-editorial);
}

.mg-star-btn > svg {
  transition:
    transform 180ms var(--ease-out-expo),
    color 150ms var(--ease-editorial),
    fill 150ms var(--ease-editorial);
}

.mg-star-btn.is-preview-hit > svg {
  color: var(--brass);
  fill: var(--brass-bright);
  transform: scale(1.08);
}

.mg-star-btn.is-hovered-target {
  transform: translate3d(0, -1.5px, 0);
}

.mg-star-btn.is-hovered-target > svg {
  color: var(--accent);
  fill: var(--brass-bright);
  transform: scale(1.18);
}

.mg-star-btn:active:not(:disabled) {
  transform: translate3d(0, 0, 0) scale(0.88);
}

.mg-star-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.mg-star-btn:focus-visible {
  outline: 2px solid var(--brass);
  outline-offset: 1px;
}

@keyframes mgStarSettle {
  0% {
    transform: scale(0.84);
  }
  55% {
    transform: scale(1.16);
  }
  100% {
    transform: scale(1);
  }
}

.mg-star-btn.is-selected-pop > svg {
  animation: mgStarSettle 240ms var(--ease-out-expo) both;
}

.mg-star-score {
  margin-left: 5px;
  padding-left: 6px;
  border-left: 1px solid var(--border-subtle);
  font-size: 12px;
  font-weight: 700;
  color: var(--brass);
  white-space: nowrap;
  transition: color 160ms var(--ease-editorial);
}

.mg-star-score.is-preview {
  color: var(--accent);
}

.mg-rate-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mg-rate-row .ed-btn {
  flex-shrink: 0;
}

.mg-rate-input {
  height: 34px;
  font-size: 13px;
  flex: 1 1 auto;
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

  .mg-rate-row {
    flex-direction: column;
    align-items: stretch;
  }
}

@media (prefers-reduced-motion: reduce) {
  .mg-stagger-item,
  .mg-star-btn.is-selected-pop > svg {
    animation: none;
  }

  .mg-topic-pill,
  .mg-topic-pill::before,
  .mg-filter-chip,
  .mg-record-card,
  .mg-record-card::before,
  .mg-star-picker,
  .mg-star-btn,
  .mg-star-btn > svg,
  .mg-star-score,
  .mg-inline-reveal-enter-active,
  .mg-inline-reveal-leave-active {
    transition: none;
  }

  .mg-topic-pill:hover,
  .mg-topic-pill:active,
  .mg-record-card:hover,
  .mg-star-btn.is-preview-hit > svg,
  .mg-star-btn.is-hovered-target,
  .mg-star-btn.is-hovered-target > svg,
  .mg-star-btn:active,
  .mg-inline-reveal-enter-from,
  .mg-inline-reveal-leave-to {
    transform: none;
  }
}
</style>
