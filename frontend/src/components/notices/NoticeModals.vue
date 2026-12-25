<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { Check, CheckCircle2, Pencil, Trash2 } from 'lucide-vue-next'
import { formatDateTime, cleanBookTitle } from '../../utils/format'
import { renderEditorialMarkdown } from '../../utils/markdown'
import BaseModal from '../ui/BaseModal.vue'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  isTeacher: { type: Boolean, default: false },
  isCommittee: { type: Boolean, default: false },
  canPublishNotice: { type: Boolean, default: false },
  levelOptions: { type: Array, required: true },
  levelLabelMap: { type: Object, required: true },
  categoryOptions: { type: Array, required: true },
  levelBadgeTone: { type: Function, required: true },
  readerOpen: { type: Boolean, default: false },
  readerNotice: { type: Object, default: null },
  remarkValue: { type: String, default: '' },
  confirmingId: { type: [Number, String, null], default: null },
  publishOpen: { type: Boolean, default: false },
  editingNotice: { type: Object, default: null },
  submittingNotice: { type: Boolean, default: false },
  deleteOpen: { type: Boolean, default: false },
  deleteTarget: { type: Object, default: null },
  deletingNotice: { type: Boolean, default: false },
})

const emit = defineEmits([
  'update:readerOpen',
  'update:remarkValue',
  'confirm-receipt',
  'open-unread',
  'open-edit',
  'open-delete',
  'update:publishOpen',
  'submit-notice',
  'update:deleteOpen',
  'confirm-delete',
])

function buildDefaultConfirmDeadline(daysAhead = 3) {
  const dt = new Date(Date.now() + daysAhead * 86400000)
  const y = dt.getFullYear()
  const m = String(dt.getMonth() + 1).padStart(2, '0')
  const d = String(dt.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}T22:00`
}

const DEFAULT_FORM = {
  title: '',
  notice_level: 'IMPORTANT',
  category_tag: '教务学业',
  content: '',
  require_confirm: true,
  confirm_deadline: '',
  is_pinned: false,
}

const toDatetimeLocal = (raw) => {
  const txt = String(raw ?? '').trim()
  return txt ? txt.replace(' ', 'T').slice(0, 16) : ''
}

const publishForm = reactive({ ...DEFAULT_FORM, confirm_deadline: buildDefaultConfirmDeadline() })
const publishSubmitted = ref(false)
const touchedPublish = ref({})
const publishInitialSnapshot = ref('')
const isEditingNotice = computed(() => Boolean(props.editingNotice?.notice_id))
const activeReaderHtml = computed(() => renderEditorialMarkdown(props.readerNotice?.content || ''))
const isConfirmingReader = computed(
  () => Boolean(props.readerNotice?.notice_id) && props.confirmingId === props.readerNotice.notice_id,
)

function snapshotPublishForm(f) {
  return JSON.stringify({
    title: String(f.title ?? '').trim(),
    notice_level: String(f.notice_level ?? ''),
    category_tag: String(f.category_tag ?? ''),
    content: String(f.content ?? '').trim(),
    require_confirm: Boolean(f.require_confirm),
    confirm_deadline: String(f.confirm_deadline ?? '').trim(),
    is_pinned: Boolean(f.is_pinned),
  })
}

const isPublishDirty = computed(() => {
  if (!props.publishOpen || props.submittingNotice || !publishInitialSnapshot.value) return false
  return snapshotPublishForm(publishForm) !== publishInitialSnapshot.value
})

function touchPublish(field) {
  touchedPublish.value = { ...touchedPublish.value, [field]: true }
}

const noticeTitleError = computed(() => {
  const trimmed = String(publishForm.title ?? '').trim()
  if (!trimmed) return touchedPublish.value.title || publishSubmitted.value ? '请填写通知标题' : ''
  if (trimmed.length < 2) return '通知标题至少需要 2 个字符'
  return ''
})

const noticeDeadlineError = computed(() => {
  if (!publishForm.require_confirm) return ''
  const raw = String(publishForm.confirm_deadline ?? '').trim()
  if (!raw) return ''
  const ms = Date.parse(raw.replace(' ', 'T'))
  if (Number.isNaN(ms)) return '确认截止时间格式无效'
  if (!isEditingNotice.value && ms <= Date.now()) {
    return '确认截止时间须晚于当前时间'
  }
  return ''
})

const noticeContentError = computed(() => {
  const trimmed = String(publishForm.content ?? '').trim()
  if (!trimmed) return touchedPublish.value.content || publishSubmitted.value ? '请填写通知正文内容' : ''
  if (trimmed.length < 2) return '通知正文至少需要 2 个字符'
  return ''
})

const hasPublishValidationError = computed(() =>
  Boolean(noticeTitleError.value || noticeDeadlineError.value || noticeContentError.value),
)

watch(
  () => [props.publishOpen, props.editingNotice],
  ([open, target]) => {
    publishSubmitted.value = false
    touchedPublish.value = {}
    if (!open) {
      publishInitialSnapshot.value = ''
      Object.assign(publishForm, DEFAULT_FORM, {
        notice_level: props.isTeacher ? 'URGENT' : 'IMPORTANT',
        confirm_deadline: buildDefaultConfirmDeadline(3),
      })
      return
    }
    if (target?.notice_id) {
      Object.assign(publishForm, {
        title: target.title || '',
        notice_level: target.notice_level || 'NORMAL',
        category_tag: props.categoryOptions.includes(target.category_tag) ? target.category_tag : '班级事务',
        content: target.content || '',
        require_confirm: Boolean(target.require_confirm),
        confirm_deadline: toDatetimeLocal(target.confirm_deadline),
        is_pinned: Boolean(target.is_pinned),
      })
    } else {
      Object.assign(publishForm, DEFAULT_FORM, {
        notice_level: props.isTeacher ? 'URGENT' : 'IMPORTANT',
        confirm_deadline: buildDefaultConfirmDeadline(3),
      })
    }
    publishInitialSnapshot.value = snapshotPublishForm(publishForm)
  },
  { immediate: true },
)

watch(
  () => publishForm.require_confirm,
  (required) => {
    if (required && !publishForm.confirm_deadline && !isEditingNotice.value) {
      publishForm.confirm_deadline = buildDefaultConfirmDeadline(3)
    }
  },
)

function closeReaderModal() {
  if (isConfirmingReader.value) return
  emit('update:readerOpen', false)
}

function closePublishModal() {
  if (props.submittingNotice) return
  emit('update:publishOpen', false)
}

function handlePublishSubmit() {
  if (!props.canPublishNotice || props.submittingNotice) return
  publishSubmitted.value = true
  if (hasPublishValidationError.value) return
  const title = publishForm.title.trim()
  const content = publishForm.content.trim()
  const deadline = publishForm.require_confirm && publishForm.confirm_deadline
    ? `${publishForm.confirm_deadline.replace('T', ' ').slice(0, 16)}:00`
    : null
  emit('submit-notice', {
    noticeId: props.editingNotice?.notice_id ?? null,
    title,
    payload: {
      title,
      notice_level: publishForm.notice_level,
      category_tag: publishForm.category_tag,
      content,
      require_confirm: publishForm.require_confirm ? 1 : 0,
      confirm_deadline: deadline,
      is_pinned: publishForm.is_pinned ? 1 : 0,
    },
  })
}

function handleConfirmFromReader() {
  if (props.isTeacher || !props.readerNotice?.notice_id || props.confirmingId === props.readerNotice.notice_id) {
    return
  }
  emit('confirm-receipt', props.readerNotice)
}

function closeDeleteModal() {
  if (props.deletingNotice) return
  emit('update:deleteOpen', false)
}

function handleDeleteConfirm() {
  if (!props.canPublishNotice || !props.deleteTarget?.notice_id || props.deletingNotice) return
  emit('confirm-delete', props.deleteTarget)
}
</script>

<template>
  <BaseModal
    :model-value="readerOpen"
    :title="readerNotice?.title || '通知详情'"
    :subtitle="readerNotice ? `${readerNotice.publisherName} · 发布于 ${formatDateTime(readerNotice.published_at)}` : ''"
    max-width="640px"
    :close-on-overlay="!isConfirmingReader"
    @update:model-value="(v) => { if (!isConfirmingReader) emit('update:readerOpen', v) }"
    @close="closeReaderModal"
  >
    <div v-if="readerNotice" class="reader-modal-stack ntc-modal-scope">
      <div class="reader-meta-banner">
        <div class="reader-banner-tags">
          <StatusBadge
            :tone="levelBadgeTone(readerNotice.notice_level)"
            :label="levelLabelMap[readerNotice.notice_level] || '常规通知'"
            size="sm"
          />
          <span class="ed-tag is-muted">{{ readerNotice.category_tag }}</span>
          <span v-if="readerNotice.require_confirm && readerNotice.confirm_deadline" class="reader-deadline-tag">
            截止时间：{{ formatDateTime(readerNotice.confirm_deadline) }}
          </span>
        </div>
        <StatusBadge
          v-if="!isTeacher && readerNotice.isConfirmed"
          tone="jade"
          dot
          label="已确认收到"
          size="sm"
        />
      </div>

      <div class="reader-full-body md-prose" v-html="activeReaderHtml" />

      <div v-if="!isTeacher && !readerNotice.isConfirmed" class="reader-remark-box">
        <label :for="`modal-remark-${readerNotice.notice_id}`" class="field-label">
          确认留言（选填，按 Enter 快捷确认）
        </label>
        <input
          :id="`modal-remark-${readerNotice.notice_id}`"
          :value="remarkValue"
          name="confirm_remark"
          type="text"
          autocomplete="off"
          class="ed-input"
          placeholder="例如：收到，将按时提交材料…"
          :disabled="confirmingId === readerNotice.notice_id"
          @input="emit('update:remarkValue', $event.target.value)"
          @keyup.enter.prevent="handleConfirmFromReader"
        />
      </div>

      <div v-else-if="!isTeacher && readerNotice.isConfirmed && readerNotice.myReadTime" class="reader-receipt-note">
        <CheckCircle2 :size="15" aria-hidden="true" />
        <span>您已于 {{ formatDateTime(readerNotice.myReadTime) }} 确认阅读本条通知</span>
      </div>
    </div>

    <template #footer>
      <div v-if="(isCommittee || isTeacher) && readerNotice" class="reader-left-group">
        <button
          type="button"
          class="ed-btn ed-btn--outline"
          @click="emit('update:readerOpen', false); emit('open-unread', readerNotice)"
        >
          {{ readerNotice.unreadCount > 0 ? `未读名单 / 催办 (${readerNotice.unreadCount})` : '查看已读名单' }}
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--ghost"
          @click="emit('update:readerOpen', false); emit('open-edit', readerNotice)"
        >
          <Pencil :size="14" aria-hidden="true" /><span>编辑</span>
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--ghost btn-danger-ghost"
          @click="emit('open-delete', readerNotice)"
        >
          <Trash2 :size="14" aria-hidden="true" /><span>删除</span>
        </button>
      </div>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="isConfirmingReader" @click="closeReaderModal">关闭</button>
      <button
        v-if="!isTeacher && readerNotice && !readerNotice.isConfirmed"
        type="button"
        class="ed-btn ed-btn--accent"
        :disabled="isConfirmingReader"
        :aria-busy="isConfirmingReader"
        @click="handleConfirmFromReader"
      >
        <Check :size="15" aria-hidden="true" />
        <span>{{ isConfirmingReader ? '提交中…' : '确认已读' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal
    v-if="canPublishNotice"
    :model-value="publishOpen"
    :title="isEditingNotice ? '编辑班级通知' : '发布班级通知'"
    :subtitle="isEditingNotice ? '修改后将立即同步更新至全班同学' : '发布后全班同学可立即看到'"
    max-width="560px"
    :close-on-overlay="!submittingNotice"
    :dirty="isPublishDirty"
    :discard-message="isEditingNotice ? '班级通知修改尚未保存，关闭后修改内容将丢失，确认放弃吗？' : '班级通知草稿尚未发布，关闭后编写内容将丢失，确认放弃吗？'"
    @update:model-value="(v) => { if (!submittingNotice) emit('update:publishOpen', v) }"
    @close="closePublishModal"
  >
    <form id="publish-notice-form" class="publish-form ntc-modal-scope" novalidate @submit.prevent="handlePublishSubmit">
      <div class="field">
        <label for="ntc-title" class="field-label">通知标题 *</label>
        <input
          id="ntc-title"
          v-model="publishForm.title"
          name="title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="publishForm.title || undefined"
          placeholder="输入清晰明确的标题（至少 2 个字）…"
          :aria-invalid="Boolean(noticeTitleError)"
          :aria-describedby="noticeTitleError ? 'ntc-title-err' : undefined"
          required
          @blur="touchPublish('title')"
        />
        <p v-if="noticeTitleError" id="ntc-title-err" class="field-error" role="alert">
          {{ noticeTitleError }}
        </p>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label for="ntc-level" class="field-label">重要等级</label>
          <select
            id="ntc-level"
            v-model="publishForm.notice_level"
            name="notice_level"
            class="ed-select"
            :title="levelLabelMap[publishForm.notice_level] || publishForm.notice_level"
          >
            <option v-for="[val, text] in levelOptions" :key="val" :value="val">{{ text }}</option>
          </select>
        </div>
        <div class="field">
          <label for="ntc-cat" class="field-label">分类</label>
          <select
            id="ntc-cat"
            v-model="publishForm.category_tag"
            name="category_tag"
            class="ed-select"
            :title="publishForm.category_tag"
          >
            <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
          </select>
        </div>
      </div>
      <div class="field">
        <label for="ntc-deadline" class="field-label">确认截止时间</label>
        <input
          id="ntc-deadline"
          v-model="publishForm.confirm_deadline"
          name="confirm_deadline"
          type="datetime-local"
          autocomplete="off"
          class="ed-input tabular-nums"
          :title="publishForm.confirm_deadline || undefined"
          :disabled="!publishForm.require_confirm"
          :aria-invalid="Boolean(noticeDeadlineError)"
          :aria-describedby="noticeDeadlineError ? 'ntc-deadline-err' : undefined"
          @blur="touchPublish('confirm_deadline')"
        />
        <p v-if="noticeDeadlineError" id="ntc-deadline-err" class="field-error" role="alert">
          {{ noticeDeadlineError }}
        </p>
      </div>
      <div class="check-row">
        <label for="ntc-req" class="check-item">
          <input id="ntc-req" v-model="publishForm.require_confirm" name="require_confirm" type="checkbox" />
          <span>需要全员确认已读</span>
        </label>
        <label for="ntc-pin" class="check-item">
          <input id="ntc-pin" v-model="publishForm.is_pinned" name="is_pinned" type="checkbox" />
          <span>置顶显示</span>
        </label>
      </div>
      <div class="field">
        <label for="ntc-content" class="field-label">通知正文 *</label>
        <textarea
          id="ntc-content"
          v-model="publishForm.content"
          name="content"
          autocomplete="off"
          class="ed-textarea ntc-textarea"
          placeholder="写清时间、地点和需要大家做的事（至少 2 个字）…"
          :aria-invalid="Boolean(noticeContentError)"
          :aria-describedby="noticeContentError ? 'ntc-content-err' : undefined"
          required
          @blur="touchPublish('content')"
        />
        <p v-if="noticeContentError" id="ntc-content-err" class="field-error" role="alert">
          {{ noticeContentError }}
        </p>
      </div>
    </form>
    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline"
        :disabled="submittingNotice"
        @click="closePublishModal"
      >
        取消
      </button>
      <button
        type="submit"
        form="publish-notice-form"
        class="ed-btn ed-btn--accent"
        :disabled="submittingNotice || hasPublishValidationError"
        :aria-busy="submittingNotice"
      >
        {{ isEditingNotice ? (submittingNotice ? '保存中…' : '保存修改') : (submittingNotice ? '发布中…' : '确认发布') }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    v-if="canPublishNotice"
    :model-value="deleteOpen"
    title="确认删除班级通知"
    subtitle="此操作不可恢复，请核对影响范围"
    max-width="440px"
    :close-on-overlay="!deletingNotice"
    @update:model-value="(v) => { if (!deletingNotice) emit('update:deleteOpen', v) }"
    @close="closeDeleteModal"
  >
    <div class="delete-confirm-body ntc-modal-scope">
      <p>确定要永久删除以下班级通知吗？</p>
      <div class="delete-target-box">
        <strong class="cell-strong" :title="cleanBookTitle(deleteTarget?.title || '')">
          《{{ cleanBookTitle(deleteTarget?.title || '') }}》
        </strong>
        <span class="mono-meta text-muted delete-target-meta tabular-nums">
          {{ levelLabelMap[deleteTarget?.notice_level] || '班级通知' }}
          <template v-if="deleteTarget?.readCount != null">
            · 已有 {{ deleteTarget.readCount }} 人确认签收
          </template>
        </span>
      </div>
      <p class="text-muted delete-confirm-hint">
        删除后，该通知及全班已产生的阅读回执记录将被一并永久清除。
      </p>
    </div>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="deletingNotice" @click="closeDeleteModal">
        取消
      </button>
      <button
        type="button"
        class="ed-btn ed-btn--accent"
        :disabled="deletingNotice"
        :aria-busy="deletingNotice"
        @click="handleDeleteConfirm"
      >
        <Trash2 :size="14" aria-hidden="true" />
        <span>{{ deletingNotice ? '删除中…' : '确认删除' }}</span>
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.reader-modal-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.reader-meta-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  color: var(--ink-primary);
}

.reader-meta-banner :deep(.status-badge) {
  flex-shrink: 0;
}

.reader-banner-tags {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.reader-deadline-tag {
  font-size: 13px;
  color: var(--brass);
  font-weight: 600;
}

.reader-full-body {
  padding: 4px 2px;
  overflow-wrap: break-word;
}

.reader-full-body :deep(.md-p:last-child) {
  margin-bottom: 0;
}

.reader-remark-box {
  padding: 14px 16px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.reader-receipt-note {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
  color: var(--jade);
  font-size: 14px;
  font-weight: 600;
}

.reader-receipt-note :deep(svg) {
  flex-shrink: 0;
}

.reader-left-group {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-right: auto;
}

.btn-danger-ghost:hover:not(:disabled) {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}

.delete-confirm-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 14.5px;
  line-height: 1.6;
  color: var(--ink-primary);
  overflow-wrap: break-word;
  min-width: 0;
}

.delete-target-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 11px 14px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--accent);
  min-width: 0;
}

.delete-target-meta {
  font-size: 12px;
}

.delete-confirm-hint {
  font-size: 13px;
}

.cell-strong {
  font-weight: 600;
  color: var(--ink-primary);
  overflow-wrap: anywhere;
}

.publish-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}

.publish-form .field {
  min-width: 0;
  max-width: 100%;
}

.publish-form .ed-input,
.publish-form .ed-select,
.publish-form .ed-textarea {
  min-width: 0;
  max-width: 100%;
}

.publish-form .ed-select {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ntc-textarea {
  min-height: 140px;
  max-height: clamp(180px, 38vh, 360px);
  max-height: clamp(180px, 38dvh, 360px);
  resize: vertical;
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

.check-row {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.check-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  cursor: pointer;
}

.check-item input {
  accent-color: var(--accent);
  width: 15px;
  height: 15px;
  cursor: pointer;
}
</style>

<style>
.ed-modal-panel:has(.ntc-modal-scope) {
  max-height: calc(100vh - 48px);
  max-height: calc(100dvh - 48px);
  overflow: hidden;
}
</style>
