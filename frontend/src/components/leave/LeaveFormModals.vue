<script setup>
import { ref, reactive, computed, watch, nextTick } from 'vue'
import { BookmarkCheck, Check, X, AlertTriangle, Loader2 } from 'lucide-vue-next'
import { pushToast } from '../../api/client'
import { cleanBookTitle, formatDateRange } from '../../utils/format'
import BaseModal from '../ui/BaseModal.vue'

const APPROVE_PRESETS = [
  { label: '准假并按时销假', text: '同意请假，注意出行安全，返校后请及时销假。' },
  { label: '竞赛公假免签', text: '同意参赛请假，关联活动将自动记为公假免签，返校后请及时销假。' },
  { label: '注意就医休养', text: '同意病假，注意休息与就医安全，康复返校后请及时销假。' },
]

const REJECT_PRESETS = [
  { label: '证明材料不全', text: '请补充竞赛通知、医院证明等佐证材料后重新提交。' },
  { label: '起止时段有误', text: '请核对请假起止时间及返校安排后重新申报。' },
  { label: '与班级活动冲突', text: '请假时段与重要班级活动重叠，请协调行程或补充说明后重报。' },
  { label: '事由说明不充分', text: '请假事由尚不充分，请补充具体去向与紧急联络信息后重新提交。' },
]

const props = defineProps({
  isTeacher: { type: Boolean, default: false },
  myDisplayName: { type: String, default: '' },
  openActivities: { type: Array, default: () => [] },
  leaveTypes: { type: Array, default: () => [] },
  typeMeta: { type: Function, required: true },
  showApply: { type: Boolean, default: false },
  submittingLeave: { type: Boolean, default: false },
  reviewTarget: { type: Object, default: null },
  reviewSubmitting: { type: Boolean, default: false },
})

const emit = defineEmits(['close-apply', 'submit-create', 'close-review', 'submit-review'])

const defaultForm = () => ({
  leave_type: 'COMPETITION',
  activity_id: '',
  start_time: '2027-01-12T08:00',
  end_time: '2027-01-13T20:00',
  destination: '',
  emergency_contact: '',
  reason: '',
  proof_file_name: '',
})

const leaveFormError = ref('')
const leaveForm = reactive(defaultForm())
const localApplyLock = ref(false)
const isApplyBusy = computed(() => props.submittingLeave || localApplyLock.value)
const isLeaveTimeInvalid = computed(() =>
  Boolean(leaveForm.start_time && leaveForm.end_time && leaveForm.end_time <= leaveForm.start_time),
)

const reviewDecision = ref('APPROVED')
const reviewComment = ref('')
const reviewError = ref('')
const reviewCommentRef = ref(null)
const localReviewLock = ref(false)
const isReviewBusy = computed(() => props.reviewSubmitting || localReviewLock.value)

const reviewLeave = computed(() => props.reviewTarget?.leave || null)

const reviewConflicts = computed(() => {
  const list = reviewLeave.value?.conflicting_activities
  return Array.isArray(list) ? list : []
})

const linkedActivityId = computed(() => {
  const raw = reviewLeave.value?.activity_id
  const num = Number(raw)
  return Number.isFinite(num) && num > 0 ? num : null
})

const linkedActivityTitle = computed(() => {
  if (!linkedActivityId.value) return ''
  return cleanBookTitle(reviewLeave.value?.activity_title || `活动 #${linkedActivityId.value}`)
})

const conflictItems = computed(() =>
  reviewConflicts.value.map((act, idx) => {
    const actId = Number(act?.activity_id)
    const isLinked = Boolean(linkedActivityId.value && actId === linkedActivityId.value)
    const title = cleanBookTitle(act?.title || `活动 #${act?.activity_id || idx + 1}`)
    const timeText =
      act?.start_time && act?.end_time
        ? formatDateRange(act.start_time, act.end_time)
        : act?.start_time
          ? String(act.start_time).slice(0, 16)
          : ''
    return {
      key: act?.activity_id ?? idx,
      title,
      timeText,
      isLinked,
    }
  }),
)

const hasUnlinkedConflicts = computed(() => conflictItems.value.some((item) => !item.isLinked))

const activeReviewPresets = computed(() =>
  reviewDecision.value === 'REJECTED' ? REJECT_PRESETS : APPROVE_PRESETS,
)

function defaultReviewNote(leave, decision) {
  if (decision === 'APPROVED') {
    const hasConflict = Array.isArray(leave?.conflicting_activities) && leave.conflicting_activities.length > 0
    return leave?.activity_id || hasConflict
      ? '同意请假。关联活动将自动记为公假免签，返校后请及时销假。'
      : '同意请假，注意出行安全，返校后请及时销假。'
  }
  return ''
}

function focusReviewTextarea(selectAll = false) {
  nextTick(() => {
    nextTick(() => {
      const el = reviewCommentRef.value
      if (!(el instanceof HTMLTextAreaElement) || el.disabled) return
      el.focus({ preventScroll: true })
      if (selectAll && el.value) {
        el.select()
      } else {
        const len = el.value.length
        el.setSelectionRange(len, len)
      }
    })
  })
}

watch(() => props.showApply, (open) => {
  localApplyLock.value = false
  if (open) {
    leaveFormError.value = ''
    Object.assign(leaveForm, defaultForm())
  }
})

watch(() => props.submittingLeave, (busy) => {
  if (!busy) localApplyLock.value = false
})

watch(() => props.reviewSubmitting, (busy) => {
  if (!busy) localReviewLock.value = false
})

watch(
  () => [leaveForm.start_time, leaveForm.end_time, leaveForm.destination, leaveForm.emergency_contact, leaveForm.reason],
  () => { leaveFormError.value = '' },
)

watch(reviewComment, () => {
  if (reviewError.value) reviewError.value = ''
})

watch(() => props.reviewTarget, (target) => {
  localReviewLock.value = false
  reviewError.value = ''
  if (!target?.leave) return
  const decision = target.decision === 'REJECTED' ? 'REJECTED' : 'APPROVED'
  reviewDecision.value = decision
  reviewComment.value = defaultReviewNote(target.leave, decision)
  if (decision === 'REJECTED') focusReviewTextarea(false)
}, { immediate: true })

function handleCreateLeave() {
  if (props.isTeacher || isApplyBusy.value) return
  if (!leaveForm.start_time || !leaveForm.end_time || leaveForm.end_time <= leaveForm.start_time) {
    leaveFormError.value = '结束时间必须晚于开始时间，请核对请假起止时段。'
    pushToast({ type: 'warning', title: '时间范围有误', message: '结束时间需晚于开始时间' })
    return
  }
  if (!leaveForm.reason.trim()) {
    leaveFormError.value = '请填写请假事由，不能为空。'
    pushToast({ type: 'warning', title: '请完善必填项', message: '请填写请假事由' })
    return
  }
  if (!leaveForm.destination.trim() || !leaveForm.emergency_contact.trim()) {
    leaveFormError.value = '请填写前往地点及紧急联系人电话。'
    pushToast({ type: 'warning', title: '请完善必填项', message: '请填写前往地点与紧急联系人及电话' })
    return
  }
  leaveFormError.value = ''
  localApplyLock.value = true
  emit('submit-create', {
    leave_type: leaveForm.leave_type,
    activity_id: leaveForm.activity_id ? Number(leaveForm.activity_id) : null,
    start_time: `${leaveForm.start_time.replace('T', ' ').slice(0, 16)}:00`,
    end_time: `${leaveForm.end_time.replace('T', ' ').slice(0, 16)}:00`,
    destination: leaveForm.destination.trim(),
    emergency_contact: leaveForm.emergency_contact.trim(),
    reason: leaveForm.reason.trim(),
    proof_file_name: leaveForm.proof_file_name.trim() || null,
  })
  nextTick(() => {
    if (!props.submittingLeave) localApplyLock.value = false
  })
}

function switchReviewDecision(nextDecision) {
  if (isReviewBusy.value || reviewDecision.value === nextDecision) return
  const leave = reviewLeave.value
  const prevDefault = defaultReviewNote(leave, reviewDecision.value)
  const prevPresets = reviewDecision.value === 'REJECTED' ? REJECT_PRESETS : APPROVE_PRESETS
  const trimmed = reviewComment.value.trim()
  const isPresetText = prevPresets.some((p) => p.text === trimmed)
  const shouldReplace = !trimmed || trimmed === prevDefault || isPresetText
  reviewDecision.value = nextDecision
  reviewError.value = ''
  if (shouldReplace) reviewComment.value = defaultReviewNote(leave, nextDecision)
  if (nextDecision === 'REJECTED') focusReviewTextarea(false)
}

function applyReviewPreset(preset) {
  if (isReviewBusy.value || !preset?.text) return
  reviewComment.value = preset.text
  reviewError.value = ''
  focusReviewTextarea(false)
}

function submitReviewDecision() {
  if (!props.isTeacher || isReviewBusy.value) return
  const leave = reviewLeave.value
  if (!leave?.leave_id) return
  const trimmed = reviewComment.value.trim()
  if (reviewDecision.value === 'REJECTED' && !trimmed) {
    reviewError.value = '驳回请假申请时请填写具体理由，或点击上方常见规范理由快捷填入。'
    focusReviewTextarea(false)
    return
  }
  reviewError.value = ''
  localReviewLock.value = true
  emit('submit-review', { leave, decision: reviewDecision.value, comment: trimmed })
  nextTick(() => {
    if (!props.reviewSubmitting) localReviewLock.value = false
  })
}
</script>

<template>
  <BaseModal
    v-if="!isTeacher"
    :model-value="showApply"
    title="提交请假申请"
    :subtitle="`申请人：${myDisplayName}`"
    max-width="580px"
    :close-on-overlay="!isApplyBusy"
    @update:model-value="(v) => { if (!isApplyBusy && !v) emit('close-apply') }"
  >
    <form id="create-leave-form" class="modal-form" novalidate @submit.prevent="handleCreateLeave">
      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="leave-form-type">请假类型</label>
          <select id="leave-form-type" v-model="leaveForm.leave_type" name="leave_type" class="ed-select" :disabled="isApplyBusy">
            <option v-for="[val, text] in leaveTypes" :key="val" :value="val">{{ text }}</option>
          </select>
        </div>
        <div class="field">
          <label class="field-label" for="leave-form-activity">关联需请假的班级活动（选填）</label>
          <select id="leave-form-activity" v-model="leaveForm.activity_id" name="activity_id" class="ed-select" :disabled="isApplyBusy">
            <option value="">不关联班级活动</option>
            <option v-for="act in openActivities" :key="act.activity_id" :value="String(act.activity_id)">
              {{ cleanBookTitle(act.title) }}（{{ String(act.start_time || '').slice(0, 10) }}）
            </option>
          </select>
        </div>
      </div>

      <div v-if="leaveForm.activity_id" class="activity-exempt-note" role="status">
        <BookmarkCheck :size="15" class="note-icon" aria-hidden="true" />
        <span class="note-text">获批后，该场活动考勤结算将自动记为公假免签。</span>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="leave-form-start">开始时间</label>
          <input id="leave-form-start" v-model="leaveForm.start_time" name="start_time" type="datetime-local" autocomplete="off" class="ed-input tabular-nums" :disabled="isApplyBusy" required />
        </div>
        <div class="field">
          <label class="field-label" for="leave-form-end">结束时间</label>
          <input id="leave-form-end" v-model="leaveForm.end_time" name="end_time" type="datetime-local" autocomplete="off" class="ed-input tabular-nums" :disabled="isApplyBusy" :aria-invalid="isLeaveTimeInvalid ? 'true' : undefined" required />
        </div>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="leave-form-dest">前往地点</label>
          <input id="leave-form-dest" v-model="leaveForm.destination" name="destination" type="text" autocomplete="off" class="ed-input" :disabled="isApplyBusy" placeholder="例如：校医院 / 竞赛赛区…" required />
        </div>
        <div class="field">
          <label class="field-label" for="leave-form-contact">紧急联系人及电话</label>
          <input id="leave-form-contact" v-model="leaveForm.emergency_contact" name="emergency_contact" type="text" autocomplete="off" class="ed-input" :disabled="isApplyBusy" placeholder="家长或导师姓名及手机号…" required />
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="leave-form-proof">证明材料名称（选填）</label>
        <input id="leave-form-proof" v-model="leaveForm.proof_file_name" name="proof_file_name" type="text" autocomplete="off" class="ed-input" :disabled="isApplyBusy" placeholder="例如：竞赛邀请函.pdf / 医院诊断证明.jpg…" />
      </div>

      <div class="field">
        <label class="field-label" for="leave-form-reason">请假事由</label>
        <textarea id="leave-form-reason" v-model="leaveForm.reason" name="reason" autocomplete="off" class="ed-textarea" :disabled="isApplyBusy" :aria-invalid="leaveFormError && !leaveForm.reason.trim() ? 'true' : undefined" placeholder="简明说明请假原因与行程安排…" required></textarea>
      </div>

      <div v-if="leaveFormError || isLeaveTimeInvalid" class="leave-form-error" role="alert">
        {{ leaveFormError || '结束时间必须晚于开始时间，请核对请假起止时段。' }}
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="isApplyBusy" @click="emit('close-apply')">取消</button>
      <button type="submit" form="create-leave-form" class="ed-btn ed-btn--accent" :disabled="isApplyBusy" :aria-busy="isApplyBusy">
        <Loader2 v-if="isApplyBusy" :size="14" class="btn-spin" aria-hidden="true" />
        <span>{{ isApplyBusy ? '提交中…' : '提交请假申请' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal
    v-else
    :model-value="Boolean(reviewLeave)"
    :title="reviewDecision === 'APPROVED' ? '批准请假申请' : '驳回请假申请'"
    :subtitle="reviewLeave ? `${reviewLeave.real_name || reviewLeave.student_name} · ${typeMeta(reviewLeave.leave_type).label}` : ''"
    max-width="520px"
    :close-on-overlay="!isReviewBusy"
    @update:model-value="(v) => { if (!isReviewBusy && !v) emit('close-review') }"
  >
    <form id="review-leave-form" class="modal-form" novalidate @submit.prevent="submitReviewDecision">
      <div v-if="reviewLeave" class="review-context-summary">
        <div class="review-summary-row">
          <span class="summary-label">指导导师</span>
          <span class="summary-val" :title="reviewLeave.mentor_name || '暂未指定'">{{ reviewLeave.mentor_name || '暂未指定' }}</span>
        </div>
        <div class="review-summary-row">
          <span class="summary-label">请假时段</span>
          <span class="summary-val tabular-nums" :title="formatDateRange(reviewLeave.start_time, reviewLeave.end_time)">{{ formatDateRange(reviewLeave.start_time, reviewLeave.end_time) }}</span>
        </div>
        <div class="review-summary-row">
          <span class="summary-label">前往地点</span>
          <span class="summary-val" :title="reviewLeave.destination || '—'">{{ reviewLeave.destination || '—' }}</span>
        </div>
        <div v-if="reviewLeave.reason" class="review-summary-row">
          <span class="summary-label">请假事由</span>
          <span class="summary-val summary-val--clamp" :title="reviewLeave.reason">{{ reviewLeave.reason }}</span>
        </div>
        <div v-if="reviewLeave.proof_file_name" class="review-summary-row">
          <span class="summary-label">证明材料</span>
          <span class="summary-val" :title="reviewLeave.proof_file_name">{{ reviewLeave.proof_file_name }}</span>
        </div>
      </div>

      <div v-if="conflictItems.length" class="review-conflict-box" :class="{ 'is-reject-mode': reviewDecision === 'REJECTED' }" role="status">
        <div class="conflict-box-head">
          <span class="conflict-head-title">
            <AlertTriangle :size="15" class="conflict-icon" aria-hidden="true" />
            <span>活动时段重叠提醒（共 {{ conflictItems.length }} 场）</span>
          </span>
          <span class="conflict-linkage-tag" :class="reviewDecision === 'APPROVED' ? 'is-exempt' : 'is-no-exempt'">
            {{ reviewDecision === 'APPROVED' ? '准假联动免签' : '驳回不触发免签' }}
          </span>
        </div>
        <ul class="conflict-activity-list">
          <li v-for="item in conflictItems" :key="item.key" class="conflict-activity-item">
            <span class="conflict-act-name" :title="`《${item.title}》`">《{{ item.title }}》</span>
            <span v-if="item.isLinked" class="conflict-linked-pill">已关联免签</span>
            <span v-if="item.timeText" class="conflict-act-time mono-meta tabular-nums" :title="item.timeText">{{ item.timeText }}</span>
          </li>
        </ul>
        <p class="conflict-linkage-desc">
          <template v-if="reviewDecision === 'APPROVED'">
            {{
              hasUnlinkedConflicts
                ? '批准后：已关联活动将自动记为「公假免签」，其余重叠场次可同步联动考勤免签并提醒班委核对。'
                : '批准后：上述重叠活动将自动联动考勤记为「公假免签」，不计缺勤。'
            }}
          </template>
          <template v-else>
            驳回后：不会触发考勤免签，学生需按期参加上述班级活动或完善说明后重新申报。
          </template>
        </p>
      </div>

      <div v-else-if="linkedActivityTitle" class="activity-exempt-note" role="status">
        <BookmarkCheck :size="15" class="note-icon" aria-hidden="true" />
        <span class="note-text">
          已关联活动 <strong>《{{ linkedActivityTitle }}》</strong>：{{
            reviewDecision === 'APPROVED'
              ? '批准通过后，该场活动考勤将自动记为「公假免签」。'
              : '驳回申请后，该场活动不触发公假免签。'
          }}
        </span>
      </div>

      <div class="field">
        <span class="field-label">审批结论</span>
        <div class="decision-switch" role="group" aria-label="选择审批结论">
          <button type="button" class="decision-btn" :class="{ 'is-approved': reviewDecision === 'APPROVED' }" :aria-pressed="reviewDecision === 'APPROVED'" :disabled="isReviewBusy" @click="switchReviewDecision('APPROVED')">
            <Check :size="14" aria-hidden="true" /><span>批准通过</span>
          </button>
          <button type="button" class="decision-btn" :class="{ 'is-rejected': reviewDecision === 'REJECTED' }" :aria-pressed="reviewDecision === 'REJECTED'" :disabled="isReviewBusy" @click="switchReviewDecision('REJECTED')">
            <X :size="14" aria-hidden="true" /><span>驳回申请</span>
          </button>
        </div>
      </div>

      <div class="field">
        <div class="comment-label-row">
          <label class="field-label" for="review-comment-input">
            {{ reviewDecision === 'REJECTED' ? '驳回理由说明 *' : '审批意见（选填）' }}
          </label>
          <span class="comment-hint mono-meta">
            {{ reviewDecision === 'REJECTED' ? '点击下方规范理由可一键填入' : '可快捷选用或自定义' }}
          </span>
        </div>

        <div class="reason-preset-row" role="group" :aria-label="reviewDecision === 'REJECTED' ? '常见驳回理由快捷填入' : '常见准假批注快捷填入'">
          <button
            v-for="preset in activeReviewPresets"
            :key="preset.label"
            type="button"
            class="preset-chip"
            :class="{ 'is-selected': reviewComment.trim() === preset.text, 'is-reject': reviewDecision === 'REJECTED' }"
            :disabled="isReviewBusy"
            :title="preset.text"
            @click="applyReviewPreset(preset)"
          >
            {{ preset.label }}
          </button>
        </div>

        <textarea
          id="review-comment-input"
          ref="reviewCommentRef"
          v-model="reviewComment"
          name="review_comment"
          autocomplete="off"
          class="ed-textarea"
          :disabled="isReviewBusy"
          :aria-invalid="Boolean(reviewError) ? 'true' : undefined"
          :aria-describedby="reviewError ? 'review-comment-error' : undefined"
          :placeholder="reviewDecision === 'REJECTED' ? '请说明具体驳回原因或补充材料要求，便于学生修改重报…' : '填写审批说明（选填）…'"
        ></textarea>

        <div v-if="reviewError" id="review-comment-error" class="leave-form-error" role="alert">
          {{ reviewError }}
        </div>
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline" :disabled="isReviewBusy" @click="emit('close-review')">取消</button>
      <button type="submit" form="review-leave-form" class="ed-btn" :class="reviewDecision === 'APPROVED' ? 'ed-btn--tech' : 'ed-btn--accent'" :disabled="isReviewBusy" :aria-busy="isReviewBusy">
        <Loader2 v-if="isReviewBusy" :size="14" class="btn-spin" aria-hidden="true" />
        <span>
          {{
            isReviewBusy
              ? reviewDecision === 'APPROVED'
                ? '批准中…'
                : '驳回中…'
              : reviewDecision === 'APPROVED'
                ? '确认批准'
                : '确认驳回'
          }}
        </span>
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.modal-form { display: flex; flex-direction: column; gap: 14px; min-width: 0; }

.activity-exempt-note {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 12px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-left: 3px solid var(--tech-blue);
  color: var(--tech-blue);
  font-size: 13px;
  font-weight: 500;
  line-height: 1.48;
  min-width: 0;
}

.leave-form-error {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 12px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-left: 3px solid var(--danger);
  color: var(--danger);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.48;
  min-width: 0;
}

.review-conflict-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-left: 3px solid var(--accent);
  min-width: 0;
}

.review-conflict-box.is-reject-mode {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  border-left-color: var(--danger);
}

.conflict-box-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.conflict-head-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 700;
  color: var(--accent);
  min-width: 0;
}

.review-conflict-box.is-reject-mode .conflict-head-title {
  color: var(--danger);
}

.conflict-linkage-tag {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.conflict-linkage-tag.is-exempt {
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
}

.conflict-linkage-tag.is-no-exempt {
  background-color: var(--surface-card);
  border: 1px solid var(--danger-border);
  color: var(--danger);
}

.conflict-activity-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.conflict-activity-item {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding: 5px 8px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-subtle);
  font-size: 12.5px;
  min-width: 0;
}

.conflict-act-name {
  font-weight: 600;
  color: var(--ink-primary);
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conflict-linked-pill {
  padding: 0 5px;
  font-size: 11px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  white-space: nowrap;
  flex-shrink: 0;
}

.conflict-act-time {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.conflict-linkage-desc {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--ink-secondary);
  overflow-wrap: break-word;
}

.note-icon,
.conflict-icon { flex-shrink: 0; }
.note-icon { margin-top: 2px; }
.note-text { min-width: 0; overflow-wrap: break-word; }

.review-context-summary {
  padding: 10px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.review-summary-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; font-size: 13px; min-width: 0; }
.summary-label { color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.summary-val { color: var(--ink-primary); font-weight: 500; text-align: right; min-width: 0; overflow-wrap: break-word; }
.summary-val--clamp {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.decision-switch { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border: 1px solid var(--border-default); }

.decision-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 36px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  background-color: var(--surface-card);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}

.decision-btn + .decision-btn { border-left: 1px solid var(--border-default); }
.decision-btn.is-approved { background-color: var(--tech-blue); color: var(--ink-on-brand); }
.decision-btn.is-rejected { background-color: var(--accent); color: var(--ink-on-brand); }
.decision-btn:disabled { opacity: 0.65; cursor: not-allowed; }

.comment-label-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.comment-hint {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.reason-preset-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.preset-chip {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 2px 9px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-secondary);
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.preset-chip:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--tech-blue-border);
  color: var(--tech-blue);
}

.preset-chip.is-reject:hover:not(:disabled) {
  border-color: var(--accent-border);
  color: var(--accent);
}

.preset-chip.is-selected {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  color: var(--tech-blue);
  font-weight: 600;
}

.preset-chip.is-reject.is-selected {
  background-color: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
}

.preset-chip:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-spin {
  flex-shrink: 0;
  animation: leave-modal-spin 760ms linear infinite;
}

@keyframes leave-modal-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .decision-btn,
  .preset-chip { transition-duration: 0.01ms !important; }
  .btn-spin { animation: none; }
}
</style>
