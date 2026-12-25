<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { formatDate, clampNumber } from '../../utils/format'
import { renderEditorialMarkdown } from '../../utils/markdown'
import BaseModal from '../ui/BaseModal.vue'

const props = defineProps({
  canPublishAnnouncement: { type: Boolean, default: false },
  canManageSummaries: { type: Boolean, default: false },
  myDisplayName: { type: String, default: '' },
  activeGradeLabel: { type: String, default: '2024级' },
  typeMetaMap: { type: Object, required: true },
  publishOpen: { type: Boolean, default: false },
  submittingPub: { type: Boolean, default: false },
  editingAnnouncement: { type: Object, default: null },
  deleteConfirmOpen: { type: Boolean, default: false },
  deletingAnnouncement: { type: Boolean, default: false },
  deleteTarget: { type: Object, default: null },
  summaryModalOpen: { type: Boolean, default: false },
  submittingSummary: { type: Boolean, default: false },
  summaryModalMode: { type: String, default: 'create' },
  summaryTarget: { type: Object, default: null },
})

const emit = defineEmits([
  'update:publishOpen',
  'submit-announcement',
  'update:deleteConfirmOpen',
  'confirm-delete',
  'update:summaryModalOpen',
  'submit-summary',
])

const editorMode = ref('write')
const pubSubmitted = ref(false)
const touchedPub = ref({})
const pubInitialSnapshot = ref('')
const pubForm = reactive({
  announcement_type: 'HONOR',
  title: '',
  summary_excerpt: '',
  content: '',
  is_featured: false,
})

const summaryEditorMode = ref('write')
const summarySubmitted = ref(false)
const touchedSummary = ref({})
const summaryInitialSnapshot = ref('')
const summaryForm = reactive({
  activity_id: null,
  actual_participants: '',
  attendance_rate: '',
  actual_expense: 0,
  satisfaction_score: 4.9,
  highlights: '',
  summary_content: '',
  attachment_name: '',
})

function snapshotPubForm(f) {
  return JSON.stringify({
    announcement_type: String(f.announcement_type ?? 'HONOR'),
    title: String(f.title ?? '').trim(),
    summary_excerpt: String(f.summary_excerpt ?? '').trim(),
    content: String(f.content ?? '').trim(),
    is_featured: Boolean(f.is_featured),
  })
}

function snapshotSummaryForm(f) {
  return JSON.stringify({
    actual_participants: String(f.actual_participants ?? '').trim(),
    attendance_rate: String(f.attendance_rate ?? '').trim(),
    actual_expense: String(f.actual_expense ?? '').trim(),
    satisfaction_score: String(f.satisfaction_score ?? '').trim(),
    highlights: String(f.highlights ?? '').trim(),
    summary_content: String(f.summary_content ?? '').trim(),
    attachment_name: String(f.attachment_name ?? '').trim(),
  })
}

const isPublishDirty = computed(() => {
  if (!props.publishOpen || props.submittingPub || !pubInitialSnapshot.value) return false
  return snapshotPubForm(pubForm) !== pubInitialSnapshot.value
})

const isSummaryDirty = computed(() => {
  if (!props.summaryModalOpen || props.submittingSummary || !summaryInitialSnapshot.value) return false
  return snapshotSummaryForm(summaryForm) !== summaryInitialSnapshot.value
})

const touchPub = (field) => { touchedPub.value = { ...touchedPub.value, [field]: true } }
const touchSummary = (field) => { touchedSummary.value = { ...touchedSummary.value, [field]: true } }

const isEditingAnnouncement = computed(() => Boolean(props.editingAnnouncement?.announcement_id))
const summaryTargetTitle = computed(
  () => props.summaryTarget?.activity_title || props.summaryTarget?.title || '班级活动',
)

const previewHtml = computed(() => renderEditorialMarkdown(pubForm.content))
const summaryPreviewHtml = computed(() => renderEditorialMarkdown(summaryForm.summary_content))

const resolveTypeMeta = (typeKey) => {
  const map = props.typeMetaMap || {}
  return map[String(typeKey || 'SUMMARY_BULLETIN').toUpperCase()] || map.SUMMARY_BULLETIN || { full: '班级公告' }
}

const isItemFeatured = (item) => Number(item?.is_featured) === 1 || item?.is_featured === true
const isEmptyVal = (raw) => raw === '' || raw === null || raw === undefined || String(raw).trim() === ''
const hasExcessDecimals = (raw) => {
  const s = String(raw ?? '').trim()
  return s.includes('.') && !/^-?\d+(\.\d{1,2})?$/.test(s)
}

const pubTitleError = computed(() => {
  const trimmed = String(pubForm.title ?? '').trim()
  if (!trimmed) return touchedPub.value.title || pubSubmitted.value ? '请填写公告标题' : ''
  if (trimmed.length < 2) return '公告标题至少需要 2 个字符'
  return ''
})

const pubContentError = computed(() => {
  const trimmed = String(pubForm.content ?? '').trim()
  if (!trimmed) return touchedPub.value.content || pubSubmitted.value ? '请填写公告正文内容' : ''
  if (trimmed.length < 5) return '公告正文至少需要 5 个字符'
  return ''
})

const hasPubValidationError = computed(() => Boolean(pubTitleError.value || pubContentError.value))

const summaryParticipantsError = computed(() => {
  const raw = summaryForm.actual_participants
  if (isEmptyVal(raw)) return ''
  const num = Number(raw)
  if (!Number.isFinite(num) || num < 0) return '到场人数不能为负数'
  if (!Number.isInteger(num)) return '到场人数须为整数'
  if (num > 5000) return '到场人数不能超过 5000 人'
  return ''
})

const summaryRateError = computed(() => {
  const raw = summaryForm.attendance_rate
  if (isEmptyVal(raw)) return ''
  const num = Number(raw)
  if (!Number.isFinite(num) || num < 0 || num > 100) return '出勤率需在 0 至 100% 之间'
  return ''
})

const summaryExpenseError = computed(() => {
  const raw = summaryForm.actual_expense
  if (isEmptyVal(raw)) return touchedSummary.value.actual_expense || summarySubmitted.value ? '请填写实际支出（零经费填 0）' : ''
  const num = Number(raw)
  if (!Number.isFinite(num) || num < 0) return '实际支出不能为负数'
  if (hasExcessDecimals(raw)) return '支出金额最多保留 2 位小数'
  if (num > 100000) return '实际支出不能超过 100,000 元'
  return ''
})

const summaryScoreError = computed(() => {
  const raw = summaryForm.satisfaction_score
  if (isEmptyVal(raw)) return touchedSummary.value.satisfaction_score || summarySubmitted.value ? '请填写满意度评分（1.0–5.0）' : ''
  const num = Number(raw)
  if (!Number.isFinite(num) || num < 1 || num > 5) return '满意度评分需在 1.0 至 5.0 之间'
  return ''
})

const summaryHighlightsError = computed(() => {
  const trimmed = String(summaryForm.highlights ?? '').trim()
  if (!trimmed) return touchedSummary.value.highlights || summarySubmitted.value ? '请填写活动亮点摘要' : ''
  if (trimmed.length < 2) return '活动亮点摘要至少需要 2 个字符'
  return ''
})

const summaryContentError = computed(() => {
  const trimmed = String(summaryForm.summary_content ?? '').trim()
  if (!trimmed) return touchedSummary.value.summary_content || summarySubmitted.value ? '请填写复盘纪要正文' : ''
  if (trimmed.length < 2) return '复盘纪要正文至少需要 2 个字符'
  return ''
})

const hasSummaryValidationError = computed(() =>
  Boolean(
    summaryParticipantsError.value ||
      summaryRateError.value ||
      summaryExpenseError.value ||
      summaryScoreError.value ||
      summaryHighlightsError.value ||
      summaryContentError.value,
  ),
)

function clampOptionalRate(raw) {
  if (isEmptyVal(raw) || !Number.isFinite(Number(raw))) return null
  return Number(clampNumber(raw, 0, 100, 0).toFixed(1))
}

function clampExpense(raw) {
  return Number(clampNumber(raw, 0, 100000, 0).toFixed(2))
}

function clampSatisfactionScore(raw) {
  if (isEmptyVal(raw)) return 4.9
  return Number(clampNumber(raw, 1, 5, 4.9).toFixed(1))
}

function clampParticipants(raw) {
  if (isEmptyVal(raw) || !Number.isFinite(Number(raw))) return null
  return Math.round(clampNumber(raw, 0, 5000, 0))
}

watch(
  () => [props.publishOpen, props.editingAnnouncement],
  ([open, item]) => {
    pubSubmitted.value = false
    touchedPub.value = {}
    if (!open) {
      pubInitialSnapshot.value = ''
      Object.assign(pubForm, {
        announcement_type: 'HONOR',
        title: '',
        summary_excerpt: '',
        content: '',
        is_featured: false,
      })
      return
    }
    editorMode.value = 'write'
    if (item) {
      Object.assign(pubForm, {
        announcement_type: String(item.announcement_type || 'HONOR').toUpperCase(),
        title: item.title || '',
        summary_excerpt: item.summary_excerpt || '',
        content: item.content || '',
        is_featured: isItemFeatured(item),
      })
    } else {
      Object.assign(pubForm, {
        announcement_type: 'HONOR',
        title: '',
        summary_excerpt: '',
        content: '',
        is_featured: false,
      })
    }
    pubInitialSnapshot.value = snapshotPubForm(pubForm)
  },
  { immediate: true },
)

watch(
  () => [props.summaryModalOpen, props.summaryTarget, props.summaryModalMode],
  ([open, item, mode]) => {
    summarySubmitted.value = false
    touchedSummary.value = {}
    if (!open || !item) {
      summaryInitialSnapshot.value = ''
      Object.assign(summaryForm, {
        activity_id: null,
        actual_participants: '',
        attendance_rate: '',
        actual_expense: 0,
        satisfaction_score: 4.9,
        highlights: '',
        summary_content: '',
        attachment_name: '',
      })
      return
    }
    summaryEditorMode.value = 'write'
    const title = item.activity_title || item.title || '班级活动'
    if (mode === 'edit') {
      Object.assign(summaryForm, {
        activity_id: item.activity_id,
        actual_participants: item.actual_participants ?? '',
        attendance_rate: item.attendance_rate ?? '',
        actual_expense: clampExpense(item.actual_expense ?? 0),
        satisfaction_score: clampSatisfactionScore(item.satisfaction_score ?? 4.9),
        highlights: item.highlights || '',
        summary_content: item.summary_content || '',
        attachment_name: item.attachment_name || '',
      })
    } else {
      Object.assign(summaryForm, {
        activity_id: item.activity_id,
        actual_participants: item.current_participants ?? '',
        attendance_rate: '',
        actual_expense: 0,
        satisfaction_score: 4.9,
        highlights: `《${title}》顺利开展，同学参与反馈良好`,
        summary_content: '',
        attachment_name: '',
      })
    }
    summaryInitialSnapshot.value = snapshotSummaryForm(summaryForm)
  },
  { immediate: true },
)

function closePublishModal() {
  if (props.submittingPub) return
  emit('update:publishOpen', false)
}

function closeDeleteModal() {
  if (props.deletingAnnouncement) return
  emit('update:deleteConfirmOpen', false)
}

function closeSummaryModal() {
  if (props.submittingSummary) return
  emit('update:summaryModalOpen', false)
}

function onSubmitAnnouncement() {
  if (!props.canPublishAnnouncement || props.submittingPub) return
  pubSubmitted.value = true
  if (hasPubValidationError.value) {
    if (pubContentError.value && editorMode.value === 'preview') {
      editorMode.value = 'write'
    }
    return
  }
  emit('submit-announcement', {
    announcement_type: pubForm.announcement_type,
    title: pubForm.title.trim(),
    summary_excerpt: pubForm.summary_excerpt.trim() || undefined,
    content: pubForm.content.trim(),
    is_featured: pubForm.is_featured ? 1 : 0,
  })
}

function onSubmitSummary() {
  if (!props.canManageSummaries || !summaryForm.activity_id || props.submittingSummary) return
  summarySubmitted.value = true
  if (hasSummaryValidationError.value) {
    if (summaryContentError.value && summaryEditorMode.value === 'preview') {
      summaryEditorMode.value = 'write'
    }
    return
  }
  const highlights = summaryForm.highlights.trim()
  const content = summaryForm.summary_content.trim()

  const parsedParticipants = clampParticipants(summaryForm.actual_participants)
  const parsedRate = clampOptionalRate(summaryForm.attendance_rate)
  const parsedExpense = clampExpense(summaryForm.actual_expense)
  const parsedScore = clampSatisfactionScore(summaryForm.satisfaction_score)

  summaryForm.actual_participants = parsedParticipants === null ? '' : parsedParticipants
  summaryForm.attendance_rate = parsedRate === null ? '' : parsedRate
  summaryForm.actual_expense = parsedExpense
  summaryForm.satisfaction_score = parsedScore

  emit('submit-summary', {
    activity_id: summaryForm.activity_id,
    payload: {
      actual_participants: parsedParticipants,
      attendance_rate: parsedRate,
      actual_expense: parsedExpense,
      satisfaction_score: parsedScore,
      highlights,
      summary_content: content,
      attachment_name: summaryForm.attachment_name.trim() || null,
    },
  })
}
</script>

<template>
  <BaseModal
    v-if="canPublishAnnouncement"
    :model-value="publishOpen"
    :title="isEditingAnnouncement ? '编辑班级公告' : '发布班级公告'"
    :subtitle="`操作人：${myDisplayName} · ${activeGradeLabel}`"
    max-width="680px"
    :close-on-overlay="!submittingPub"
    :dirty="isPublishDirty"
    :discard-message="isEditingAnnouncement ? '班级公告修改尚未保存，关闭后修改内容将丢失，确认放弃吗？' : '班级公告草稿尚未发布，关闭后编写内容将丢失，确认放弃吗？'"
    @update:model-value="(v) => { if (!submittingPub) emit('update:publishOpen', v) }"
    @close="closePublishModal"
  >
    <form id="publish-ann-form" class="pub-form ann-modal-scope" novalidate @submit.prevent="onSubmitAnnouncement">
      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="pub-type-select">公告栏目</label>
          <select
            id="pub-type-select"
            v-model="pubForm.announcement_type"
            name="announcement_type"
            class="ed-select pub-type-select"
            :title="resolveTypeMeta(pubForm.announcement_type).full"
          >
            <option v-for="(meta, key) in typeMetaMap" :key="key" :value="key" :title="meta.full">{{ meta.full }}</option>
          </select>
        </div>
        <div class="field pub-check-field">
          <label class="pub-check" for="pub-featured-check">
            <input id="pub-featured-check" v-model="pubForm.is_featured" name="is_featured" type="checkbox" />
            <span>置顶到头条醒目位置</span>
          </label>
        </div>
      </div>
      <div class="field">
        <label class="field-label" for="pub-title-input">公告标题 *</label>
        <input
          id="pub-title-input"
          v-model="pubForm.title"
          name="title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="pubForm.title || undefined"
          placeholder="输入公告标题（至少 2 字）…"
          :aria-invalid="Boolean(pubTitleError)"
          :aria-describedby="pubTitleError ? 'pub-title-err' : undefined"
          required
          @blur="touchPub('title')"
        />
        <p v-if="pubTitleError" id="pub-title-err" class="field-error" role="alert">
          {{ pubTitleError }}
        </p>
      </div>
      <div class="field">
        <label class="field-label" for="pub-excerpt-input">一句话摘要（选填）</label>
        <input
          id="pub-excerpt-input"
          v-model="pubForm.summary_excerpt"
          name="summary_excerpt"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="pubForm.summary_excerpt || undefined"
          placeholder="不填会自动截取正文开头…"
        />
      </div>
      <div class="field">
        <div class="field-label">
          <label for="pub-content-input">正文内容 *（支持 Markdown 排版）</label>
          <div class="mode-switch" role="group" aria-label="正文编辑模式切换">
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-active': editorMode === 'write' }"
              :aria-pressed="editorMode === 'write'"
              @click="editorMode = 'write'"
            >
              编写
            </button>
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-active': editorMode === 'preview' }"
              :aria-pressed="editorMode === 'preview'"
              @click="editorMode = 'preview'"
            >
              预览
            </button>
          </div>
        </div>
        <textarea
          v-show="editorMode === 'write'"
          id="pub-content-input"
          v-model="pubForm.content"
          name="content"
          autocomplete="off"
          class="ed-textarea pub-textarea"
          placeholder="输入公告正文内容（至少 5 字）…"
          :aria-invalid="Boolean(pubContentError)"
          :aria-describedby="pubContentError ? 'pub-content-err' : undefined"
          required
          @blur="touchPub('content')"
        />
        <div v-if="editorMode === 'preview'" class="preview-pane md-prose">
          <div v-if="pubForm.content.trim()" v-html="previewHtml" />
          <p v-else class="text-muted">暂无正文内容可供预览</p>
        </div>
        <p v-if="pubContentError" id="pub-content-err" class="field-error" role="alert">
          {{ pubContentError }}
        </p>
      </div>
    </form>
    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="submittingPub"
        @click="closePublishModal"
      >
        取消
      </button>
      <button
        type="submit"
        form="publish-ann-form"
        class="ed-btn ed-btn--accent ed-btn--sm"
        :disabled="submittingPub || hasPubValidationError"
        :aria-busy="submittingPub"
      >
        {{ submittingPub ? (isEditingAnnouncement ? '保存中…' : '发布中…') : isEditingAnnouncement ? '保存修改' : '确认发布' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    v-if="canPublishAnnouncement"
    :model-value="deleteConfirmOpen"
    title="确认删除班级公告"
    subtitle="此操作不可恢复，请核对影响范围"
    max-width="460px"
    :close-on-overlay="!deletingAnnouncement"
    @update:model-value="(v) => { if (!deletingAnnouncement) emit('update:deleteConfirmOpen', v) }"
    @close="closeDeleteModal"
  >
    <div class="delete-confirm-body ann-modal-scope">
      <p>确定要永久删除以下班级公告吗？</p>
      <div class="delete-target-box">
        <strong class="delete-target-title" :title="deleteTarget?.title">《{{ deleteTarget?.title }}》</strong>
        <span class="mono-meta text-muted">
          {{ resolveTypeMeta(deleteTarget?.announcement_type).full }} · {{ formatDate(deleteTarget?.published_at) }}
        </span>
      </div>
      <p class="text-muted delete-confirm-hint">
        删除后，该公告将从全班专栏与头条永久移除，无法恢复。
      </p>
    </div>
    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="deletingAnnouncement"
        @click="closeDeleteModal"
      >
        取消
      </button>
      <button
        type="button"
        class="ed-btn ed-btn--accent ed-btn--sm"
        :disabled="deletingAnnouncement"
        :aria-busy="deletingAnnouncement"
        @click="emit('confirm-delete')"
      >
        {{ deletingAnnouncement ? '删除中…' : '确认删除' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    v-if="canManageSummaries"
    :model-value="summaryModalOpen"
    :title="summaryModalMode === 'edit' ? '编辑活动复盘总结' : '撰写活动总结'"
    :subtitle="`关联活动：${summaryTargetTitle} · 撰稿人：${myDisplayName}`"
    max-width="700px"
    :close-on-overlay="!submittingSummary"
    :dirty="isSummaryDirty"
    :discard-message="summaryModalMode === 'edit' ? '活动总结修改尚未保存，关闭后修改内容将丢失，确认放弃吗？' : '活动复盘总结尚未归档，关闭后撰写内容将丢失，确认放弃吗？'"
    @update:model-value="(v) => { if (!submittingSummary) emit('update:summaryModalOpen', v) }"
    @close="closeSummaryModal"
  >
    <form id="activity-summary-form" class="pub-form ann-modal-scope" novalidate @submit.prevent="onSubmitSummary">
      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="sum-participants-input">实际到场人数</label>
          <input
            id="sum-participants-input"
            v-model="summaryForm.actual_participants"
            type="number"
            inputmode="numeric"
            min="0"
            max="5000"
            step="1"
            class="ed-input tabular-nums"
            placeholder="留空按签到自动统计"
            :aria-invalid="Boolean(summaryParticipantsError)"
            :aria-describedby="summaryParticipantsError ? 'sum-participants-err' : undefined"
            @blur="touchSummary('actual_participants')"
          />
          <p v-if="summaryParticipantsError" id="sum-participants-err" class="field-error" role="alert">
            {{ summaryParticipantsError }}
          </p>
        </div>
        <div class="field">
          <label class="field-label" for="sum-rate-input">出勤率（0~100%）</label>
          <input
            id="sum-rate-input"
            v-model="summaryForm.attendance_rate"
            type="number"
            inputmode="decimal"
            min="0"
            max="100"
            step="0.1"
            class="ed-input tabular-nums"
            placeholder="留空自动计算"
            :aria-invalid="Boolean(summaryRateError)"
            :aria-describedby="summaryRateError ? 'sum-rate-err' : undefined"
            @blur="touchSummary('attendance_rate')"
          />
          <p v-if="summaryRateError" id="sum-rate-err" class="field-error" role="alert">
            {{ summaryRateError }}
          </p>
        </div>
        <div class="field">
          <label class="field-label" for="sum-expense-input">实际支出（元）*</label>
          <input
            id="sum-expense-input"
            v-model="summaryForm.actual_expense"
            type="number"
            inputmode="decimal"
            min="0"
            max="100000"
            step="0.01"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(summaryExpenseError)"
            :aria-describedby="summaryExpenseError ? 'sum-expense-err' : undefined"
            required
            @blur="touchSummary('actual_expense')"
          />
          <p v-if="summaryExpenseError" id="sum-expense-err" class="field-error" role="alert">
            {{ summaryExpenseError }}
          </p>
        </div>
        <div class="field">
          <label class="field-label" for="sum-score-input">满意度评分（1.0~5.0）*</label>
          <input
            id="sum-score-input"
            v-model="summaryForm.satisfaction_score"
            type="number"
            inputmode="decimal"
            min="1"
            max="5"
            step="0.1"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(summaryScoreError)"
            :aria-describedby="summaryScoreError ? 'sum-score-err' : undefined"
            required
            @blur="touchSummary('satisfaction_score')"
          />
          <p v-if="summaryScoreError" id="sum-score-err" class="field-error" role="alert">
            {{ summaryScoreError }}
          </p>
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="sum-highlights-input">活动亮点摘要 *</label>
        <input
          id="sum-highlights-input"
          v-model="summaryForm.highlights"
          type="text"
          maxlength="255"
          class="ed-input"
          :title="summaryForm.highlights || undefined"
          placeholder="简明概括本次活动的核心成果与亮点（至少 2 字）…"
          :aria-invalid="Boolean(summaryHighlightsError)"
          :aria-describedby="summaryHighlightsError ? 'sum-highlights-err' : undefined"
          required
          @blur="touchSummary('highlights')"
        />
        <p v-if="summaryHighlightsError" id="sum-highlights-err" class="field-error" role="alert">
          {{ summaryHighlightsError }}
        </p>
      </div>

      <div class="field">
        <label class="field-label" for="sum-attachment-input">归档材料包名称（选填）</label>
        <input
          id="sum-attachment-input"
          v-model="summaryForm.attachment_name"
          type="text"
          maxlength="150"
          class="ed-input"
          :title="summaryForm.attachment_name || undefined"
          placeholder="例如：活动现场照片与签到表归档.zip"
        />
      </div>

      <div class="field">
        <div class="field-label">
          <label for="sum-content-input">复盘纪要正文 *（支持 Markdown 排版）</label>
          <div class="mode-switch" role="group" aria-label="活动总结正文编辑模式切换">
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-active': summaryEditorMode === 'write' }"
              :aria-pressed="summaryEditorMode === 'write'"
              @click="summaryEditorMode = 'write'"
            >
              编写
            </button>
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-active': summaryEditorMode === 'preview' }"
              :aria-pressed="summaryEditorMode === 'preview'"
              @click="summaryEditorMode = 'preview'"
            >
              预览
            </button>
          </div>
        </div>
        <textarea
          v-show="summaryEditorMode === 'write'"
          id="sum-content-input"
          v-model="summaryForm.summary_content"
          class="ed-textarea pub-textarea"
          placeholder="记录活动执行情况、同学反馈、经费决算明细与改进建议（至少 2 字）…"
          :aria-invalid="Boolean(summaryContentError)"
          :aria-describedby="summaryContentError ? 'sum-content-err' : undefined"
          required
          @blur="touchSummary('summary_content')"
        />
        <div v-if="summaryEditorMode === 'preview'" class="preview-pane md-prose">
          <div v-if="summaryForm.summary_content.trim()" v-html="summaryPreviewHtml" />
          <p v-else class="text-muted">暂无复盘内容可供预览</p>
        </div>
        <p v-if="summaryContentError" id="sum-content-err" class="field-error" role="alert">
          {{ summaryContentError }}
        </p>
      </div>
    </form>
    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="submittingSummary"
        @click="closeSummaryModal"
      >
        取消
      </button>
      <button
        type="submit"
        form="activity-summary-form"
        class="ed-btn ed-btn--accent ed-btn--sm"
        :disabled="submittingSummary || hasSummaryValidationError"
        :aria-busy="submittingSummary"
      >
        {{ submittingSummary ? (summaryModalMode === 'edit' ? '保存中…' : '归档中…') : summaryModalMode === 'edit' ? '保存总结修改' : '发布并归档总结' }}
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.pub-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.pub-form .field {
  min-width: 0;
  max-width: 100%;
}

.pub-form .ed-input,
.pub-form .ed-textarea {
  min-width: 0;
  max-width: 100%;
}

.field-error {
  margin: 2px 0 0;
  padding: 5px 10px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.4;
}

.ed-input[aria-invalid='true'],
.ed-select[aria-invalid='true'],
.ed-textarea[aria-invalid='true'] {
  border-color: var(--accent);
}

.pub-type-select {
  width: 100%;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pub-check-field {
  justify-content: flex-end;
}

.pub-check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  font-size: 13.5px;
  color: var(--ink-primary);
  cursor: pointer;
}

.pub-check input {
  margin: 0;
  accent-color: var(--accent);
}

.mode-switch {
  display: inline-flex;
  flex-shrink: 0;
  border: 1px solid var(--border-strong);
}

.mode-btn {
  padding: 3px 10px;
  font-size: 12px;
  color: var(--ink-secondary);
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.mode-btn.is-active {
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.pub-textarea {
  min-height: 180px;
  max-height: clamp(200px, 42vh, 420px);
  max-height: clamp(200px, 42dvh, 420px);
  resize: vertical;
  font-family: var(--font-mono);
  font-size: 13px;
}

.preview-pane {
  min-height: 180px;
  max-height: clamp(200px, 42vh, 420px);
  max-height: clamp(200px, 42dvh, 420px);
  min-width: 0;
  padding: 14px 16px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  overflow-wrap: anywhere;
}

.preview-pane :deep(pre),
.preview-pane :deep(table) {
  display: block;
  max-width: 100%;
  overflow-x: auto;
}

.preview-pane :deep(img) {
  max-width: 100%;
  height: auto;
}

.preview-pane :deep(a),
.preview-pane :deep(code) {
  word-break: break-all;
}

.delete-confirm-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 14.5px;
  color: var(--ink-secondary);
}

.delete-target-box {
  padding: 12px 14px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--accent);
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  color: var(--ink-primary);
}

.delete-target-title {
  overflow-wrap: anywhere;
}

.delete-confirm-hint {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
}

@media (prefers-reduced-motion: reduce) {
  .mode-btn {
    transition: none;
  }
}
</style>

<style>
.ed-modal-panel:has(.ann-modal-scope) {
  max-height: calc(100vh - 48px);
  max-height: calc(100dvh - 48px);
  overflow: hidden;
}
</style>
