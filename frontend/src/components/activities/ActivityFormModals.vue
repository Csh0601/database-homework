<script setup>
import { computed, ref, watch } from 'vue'
import { Shuffle } from 'lucide-vue-next'
import BaseModal from '../ui/BaseModal.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import { formatMoney } from '../../utils/format'

const props = defineProps({
  showCreate: { type: Boolean, default: false },
  creating: { type: Boolean, default: false },
  createForm: { type: Object, default: null },
  publishForm: { type: Object, default: null },
  editingActivity: { type: Object, default: null },
  categories: { type: Array, default: () => [] },
  approvedBudgets: { type: Array, default: () => [] },
  showSession: { type: Boolean, default: false },
  creatingSession: { type: Boolean, default: false },
  sessionTarget: { type: Object, default: null },
  sessionForm: { type: Object, required: true },
  settleReport: { type: Object, default: null },
})

const emit = defineEmits(['close-create', 'submit-create', 'close-session', 'submit-session', 'close-settle'])

const createSubmitted = ref(false)
const touchedCreate = ref({})
const sessionSubmitted = ref(false)
const touchedSession = ref({})
const createInitialSnapshot = ref('')
const sessionInitialSnapshot = ref('')

const formModel = computed(() => props.createForm || props.publishForm || {})

function snapshotActivityForm(f) {
  if (!f) return ''
  return JSON.stringify({
    title: String(f.title ?? '').trim(),
    subtitle: String(f.subtitle ?? '').trim(),
    category_id: f.category_id ?? '',
    budget_id: f.budget_id ?? '',
    location: String(f.location ?? '').trim(),
    start_time: String(f.start_time ?? '').trim(),
    end_time: String(f.end_time ?? '').trim(),
    reg_deadline: String(f.reg_deadline ?? '').trim(),
    max_participants: f.max_participants ?? '',
    reward_points: f.reward_points ?? '',
    is_mandatory: Boolean(f.is_mandatory),
    description: String(f.description ?? '').trim(),
  })
}

function snapshotSessionForm(f) {
  if (!f) return ''
  return JSON.stringify({
    session_title: String(f.session_title ?? '').trim(),
    checkin_code: String(f.checkin_code ?? '').trim(),
    duration_minutes: f.duration_minutes ?? '',
    checkin_method: String(f.checkin_method ?? 'CODE'),
  })
}

watch(
  () => [props.showCreate, props.editingActivity?.activity_id],
  ([open]) => {
    createSubmitted.value = false
    touchedCreate.value = {}
    createInitialSnapshot.value = open ? snapshotActivityForm(formModel.value) : ''
  },
  { immediate: true },
)

watch(
  () => [props.showSession, props.sessionTarget?.activity_id],
  ([open]) => {
    sessionSubmitted.value = false
    touchedSession.value = {}
    sessionInitialSnapshot.value = open ? snapshotSessionForm(props.sessionForm) : ''
  },
  { immediate: true },
)

const isCreateDirty = computed(() => {
  if (!props.showCreate || props.creating || !createInitialSnapshot.value) return false
  return snapshotActivityForm(formModel.value) !== createInitialSnapshot.value
})

const isSessionDirty = computed(() => {
  if (!props.showSession || props.creatingSession || !sessionInitialSnapshot.value) return false
  return snapshotSessionForm(props.sessionForm) !== sessionInitialSnapshot.value
})

function touchCreate(field) {
  touchedCreate.value = { ...touchedCreate.value, [field]: true }
}

function touchSession(field) {
  touchedSession.value = { ...touchedSession.value, [field]: true }
}

const isEditMode = computed(() =>
  Boolean(
    props.editingActivity?.activity_id ||
      (props.editingActivity && Object.keys(props.editingActivity).length > 0) ||
      formModel.value?.activity_id,
  ),
)

const modalTitle = computed(() => (isEditMode.value ? '修改班级活动信息' : '发布班级活动'))
const modalSubtitle = computed(() =>
  isEditMode.value
    ? '修改活动时间、地点或人数上限，保存后同步更新至活动列表。'
    : '填写活动时间、地点、人数上限与积分，发布后开放本班同学报名。',
)
const submitButtonText = computed(() => {
  if (props.creating) return isEditMode.value ? '保存中…' : '发布中…'
  return isEditMode.value ? '保存活动修改' : '确认发布活动'
})

function parseLocalDateTime(val) {
  const raw = String(val || '').trim()
  if (!raw) return null
  const ms = Date.parse(raw.replace(' ', 'T'))
  return Number.isNaN(ms) ? null : ms
}

const currentParticipants = computed(() => {
  const raw = props.editingActivity?.current_participants ?? formModel.value?.current_participants ?? 0
  const n = Number(raw)
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0
})

const minCapacity = computed(() => Math.max(1, currentParticipants.value))

const titleValidationError = computed(() => {
  const trimmed = String(formModel.value?.title ?? '').trim()
  const showEmpty = Boolean(touchedCreate.value.title || createSubmitted.value)
  if (!trimmed) return showEmpty ? '请填写活动标题' : ''
  if (trimmed.length < 2) return '活动标题至少需要 2 个字符'
  return ''
})

const locationValidationError = computed(() => {
  const trimmed = String(formModel.value?.location ?? '').trim()
  const showEmpty = Boolean(touchedCreate.value.location || createSubmitted.value)
  if (!trimmed) return showEmpty ? '请填写举办地点' : ''
  if (trimmed.length < 2) return '举办地点至少需要 2 个字符'
  return ''
})

const timeValidationError = computed(() => {
  const startMs = parseLocalDateTime(formModel.value?.start_time)
  const endMs = parseLocalDateTime(formModel.value?.end_time)
  const deadlineMs = parseLocalDateTime(formModel.value?.reg_deadline ?? formModel.value?.signup_deadline)
  const showMissing = Boolean(touchedCreate.value.start_time || touchedCreate.value.end_time || createSubmitted.value)
  if (showMissing && (startMs === null || endMs === null)) {
    return '请完整填写活动开始时间与结束时间'
  }
  if (startMs !== null && endMs !== null && endMs <= startMs) {
    return '活动结束时间须晚于开始时间'
  }
  if (deadlineMs !== null && endMs !== null && deadlineMs > endMs) {
    return '报名截止时间须不晚于活动结束时间'
  }
  return ''
})

const activityDurationLabel = computed(() => {
  const startMs = parseLocalDateTime(formModel.value?.start_time)
  const endMs = parseLocalDateTime(formModel.value?.end_time)
  if (startMs === null || endMs === null || endMs <= startMs) return ''
  const totalMins = Math.round((endMs - startMs) / 60000)
  const days = Math.floor(totalMins / 1440)
  const hours = Math.floor((totalMins % 1440) / 60)
  const mins = totalMins % 60
  const parts = []
  if (days > 0) parts.push(`${days} 天`)
  if (hours > 0) parts.push(`${hours} 小时`)
  if (mins > 0) parts.push(`${mins} 分钟`)
  return parts.length > 0 ? `预计时长 ${parts.join(' ')}` : ''
})

const capacityValidationError = computed(() => {
  const raw = formModel.value?.max_participants
  if (raw === '' || raw === null || raw === undefined) {
    return touchedCreate.value.max_participants || createSubmitted.value ? '请填写人数上限（1–500 人）' : ''
  }
  const maxVal = Number(raw)
  if (!Number.isFinite(maxVal) || maxVal < 1) {
    return '人数上限至少为 1 人'
  }
  if (!Number.isInteger(maxVal)) return '人数上限须为整数'
  if (maxVal > 500) return '人数上限不能超过 500 人'
  if (currentParticipants.value > 0 && maxVal < currentParticipants.value) {
    return `人数上限不能小于当前已报名人数（${currentParticipants.value} 人）`
  }
  return ''
})

const rewardPointsValidationError = computed(() => {
  const raw = formModel.value?.reward_points
  if (raw === '' || raw === null || raw === undefined) return ''
  const pts = Number(raw)
  if (!Number.isFinite(pts) || pts < 0 || pts > 50) {
    return '奖励积分需在 0 至 50 分之间'
  }
  if (!Number.isInteger(pts)) return '奖励积分须为整数'
  return ''
})

const hasFormValidationError = computed(() =>
  Boolean(
    titleValidationError.value ||
      locationValidationError.value ||
      timeValidationError.value ||
      capacityValidationError.value ||
      rewardPointsValidationError.value,
  ),
)

const sessionTitleValidationError = computed(() => {
  const trimmed = String(props.sessionForm?.session_title ?? '').trim()
  if (!trimmed && (touchedSession.value.session_title || sessionSubmitted.value)) {
    return '请填写签到场次标题'
  }
  return ''
})

const sessionCodeValidationError = computed(() => {
  const code = String(props.sessionForm?.checkin_code ?? '').trim()
  if (code.length > 0 && code.length !== 6) return '签到口令码须为恰好 6 位字符'
  if (!code && (touchedSession.value.checkin_code || sessionSubmitted.value)) {
    return '请填写 6 位签到口令码'
  }
  return ''
})

const sessionDurationValidationError = computed(() => {
  const raw = props.sessionForm?.duration_minutes
  if (raw === '' || raw === null || raw === undefined) {
    return touchedSession.value.duration_minutes || sessionSubmitted.value ? '请填写有效时长（5–1440 分钟）' : ''
  }
  const mins = Number(raw)
  if (!Number.isFinite(mins) || mins < 5 || mins > 1440) {
    return '有效时长需在 5 至 1440 分钟之间'
  }
  if (!Number.isInteger(mins)) return '有效时长须为整数分钟'
  return ''
})

const hasSessionValidationError = computed(() =>
  Boolean(
    sessionTitleValidationError.value ||
      sessionCodeValidationError.value ||
      sessionDurationValidationError.value,
  ),
)

const settleStats = computed(() => {
  const r = props.settleReport || {}
  const present = Number(r.present_count ?? r.presentCount ?? 0)
  const late = Number(r.late_count ?? r.lateCount ?? 0)
  const leave = Number(r.leave_count ?? r.leaveCount ?? 0)
  const absent = Number(r.absent_count ?? r.absentCount ?? 0)
  return {
    title: r.activityTitle || r.activity_title || r.title || '',
    rewardPoints: r.rewardPoints ?? r.reward_points ?? null,
    present,
    late,
    leave,
    absent,
    total: present + late + leave + absent,
    message: r.message || r.note || '',
  }
})

const CHECKIN_METHOD_LABELS = {
  CODE: '口令签到（CODE）',
  QR: '现场扫码（QR）',
  MANUAL: '班委点名（MANUAL）',
}

function formatBudgetOptionLabel(b) {
  if (!b) return ''
  return `${b.budget_title || ''}（余 ${formatMoney(b.remaining_budget)}）`
}

const selectedCategoryLabel = computed(() => {
  const matched = props.categories.find((c) => Number(c.category_id) === Number(formModel.value?.category_id))
  return matched?.category_name || ''
})

const selectedBudgetLabel = computed(() => {
  const bid = formModel.value?.budget_id
  if (bid === '' || bid === null || bid === undefined) return '零经费活动（不关联预算）'
  const matched = props.approvedBudgets.find((b) => String(b.budget_id) === String(bid))
  return matched ? formatBudgetOptionLabel(matched) : '零经费活动（不关联预算）'
})

const selectedCheckinMethodLabel = computed(
  () => CHECKIN_METHOD_LABELS[props.sessionForm?.checkin_method] || CHECKIN_METHOD_LABELS.CODE,
)

function onCategoryChange() {
  const matched = props.categories.find((c) => Number(c.category_id) === Number(formModel.value.category_id))
  if (matched && matched.default_points != null) {
    formModel.value.reward_points = matched.default_points
  }
}

function closeCreateModal() {
  if (props.creating) return
  emit('close-create')
}

function closeSessionModal() {
  if (props.creatingSession) return
  emit('close-session')
}

function regenerateCheckinCode() {
  if (props.creatingSession) return
  const code = String(Math.floor(100000 + Math.random() * 900000))
  props.sessionForm.checkin_code = code
  touchSession('checkin_code')
}

function normalizeCheckinCode() {
  props.sessionForm.checkin_code = String(props.sessionForm.checkin_code || '').replace(/\s+/g, '').slice(0, 6)
}

function handleSubmitActivity() {
  if (props.creating) return
  createSubmitted.value = true
  if (hasFormValidationError.value) return
  emit('submit-create', formModel.value)
}

function handleSubmitSession() {
  if (props.creatingSession) return
  normalizeCheckinCode()
  sessionSubmitted.value = true
  if (hasSessionValidationError.value) return
  emit('submit-session')
}
</script>

<template>
  <BaseModal
    :model-value="showCreate"
    :title="modalTitle"
    :subtitle="modalSubtitle"
    max-width="640px"
    :close-on-overlay="!creating"
    :dirty="isCreateDirty"
    :discard-message="isEditMode ? '活动修改尚未保存，关闭后修改内容将丢失，确认放弃吗？' : '当前活动草稿尚未发布，关闭后填写内容将丢失，确认放弃吗？'"
    @close="closeCreateModal"
  >
    <form id="act-create-form" class="modal-form act-modal-scope" novalidate @submit.prevent="handleSubmitActivity">
      <div class="form-grid-2">
        <div class="field">
          <label for="act-c-title" class="field-label">活动标题 *</label>
          <input
            id="act-c-title"
            v-model="formModel.title"
            name="title"
            type="text"
            autocomplete="off"
            class="ed-input"
            placeholder="例如：分布式共识算法研讨沙龙…"
            :title="formModel.title || undefined"
            :aria-invalid="Boolean(titleValidationError)"
            :aria-describedby="titleValidationError ? 'act-c-title-err' : undefined"
            required
            @blur="touchCreate('title')"
          />
          <p v-if="titleValidationError" id="act-c-title-err" class="field-error" role="alert">
            {{ titleValidationError }}
          </p>
        </div>
        <div class="field">
          <label for="act-c-subtitle" class="field-label">副标题</label>
          <input
            id="act-c-subtitle"
            v-model="formModel.subtitle"
            name="subtitle"
            type="text"
            autocomplete="off"
            class="ed-input"
            placeholder="可选亮点摘要…"
            :title="formModel.subtitle || undefined"
          />
        </div>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <label for="act-c-category" class="field-label">活动分类</label>
          <select
            id="act-c-category"
            v-model="formModel.category_id"
            name="category_id"
            class="ed-select"
            :title="selectedCategoryLabel || undefined"
            @change="onCategoryChange"
          >
            <option
              v-for="c in categories"
              :key="c.category_id"
              :value="c.category_id"
              :title="c.category_name"
            >
              {{ c.category_name }}
            </option>
          </select>
        </div>
        <div class="field">
          <label for="act-c-budget" class="field-label">关联已批预算</label>
          <select
            id="act-c-budget"
            v-model="formModel.budget_id"
            name="budget_id"
            class="ed-select"
            :title="selectedBudgetLabel"
          >
            <option value="" title="零经费活动（不关联预算）">零经费活动（不关联预算）</option>
            <option
              v-for="b in approvedBudgets"
              :key="b.budget_id"
              :value="b.budget_id"
              :title="formatBudgetOptionLabel(b)"
            >
              {{ formatBudgetOptionLabel(b) }}
            </option>
          </select>
        </div>
      </div>

      <div class="field">
        <label for="act-c-location" class="field-label">举办地点 *</label>
        <input
          id="act-c-location"
          v-model="formModel.location"
          name="location"
          type="text"
          autocomplete="off"
          class="ed-input"
          placeholder="例如：沧海校区致信楼 N306 研讨室…"
          :title="formModel.location || undefined"
          :aria-invalid="Boolean(locationValidationError)"
          :aria-describedby="locationValidationError ? 'act-c-location-err' : undefined"
          required
          @blur="touchCreate('location')"
        />
        <p v-if="locationValidationError" id="act-c-location-err" class="field-error" role="alert">
          {{ locationValidationError }}
        </p>
      </div>

      <div class="field-group">
        <div class="form-grid-3">
          <div class="field">
            <label for="act-c-start" class="field-label">开始时间 *</label>
            <input
              id="act-c-start"
              v-model="formModel.start_time"
              name="start_time"
              type="datetime-local"
              autocomplete="off"
              class="ed-input tabular-nums"
              :title="formModel.start_time || undefined"
              :aria-invalid="Boolean(timeValidationError)"
              aria-describedby="act-c-time-clue"
              required
              @blur="touchCreate('start_time')"
            />
          </div>
          <div class="field">
            <label for="act-c-end" class="field-label">结束时间 *</label>
            <input
              id="act-c-end"
              v-model="formModel.end_time"
              name="end_time"
              type="datetime-local"
              autocomplete="off"
              class="ed-input tabular-nums"
              :title="formModel.end_time || undefined"
              :aria-invalid="Boolean(timeValidationError)"
              aria-describedby="act-c-time-clue"
              required
              @blur="touchCreate('end_time')"
            />
          </div>
          <div class="field">
            <label for="act-c-deadline" class="field-label">报名截止</label>
            <input
              id="act-c-deadline"
              v-model="formModel.reg_deadline"
              name="reg_deadline"
              type="datetime-local"
              autocomplete="off"
              class="ed-input tabular-nums"
              :title="formModel.reg_deadline || undefined"
              :aria-invalid="Boolean(timeValidationError)"
              aria-describedby="act-c-time-clue"
              @blur="touchCreate('reg_deadline')"
            />
          </div>
        </div>
        <p id="act-c-time-clue" class="field-clue" :class="{ 'is-error': Boolean(timeValidationError) }" :role="timeValidationError ? 'alert' : undefined">
          {{
            timeValidationError ||
            (activityDurationLabel
              ? `${activityDurationLabel} · 结束时间须晚于开始时间，报名截止须不晚于活动结束`
              : '活动结束时间须晚于开始时间，报名截止时间须不晚于活动结束时间')
          }}
        </p>
      </div>

      <div class="field-group">
        <div class="form-grid-3">
          <div class="field">
            <label for="act-c-max" class="field-label">上限人数 *</label>
            <input
              id="act-c-max"
              v-model.number="formModel.max_participants"
              name="max_participants"
              type="number"
              inputmode="numeric"
              autocomplete="off"
              :min="minCapacity"
              max="500"
              class="ed-input tabular-nums"
              :aria-invalid="Boolean(capacityValidationError)"
              aria-describedby="act-c-cap-clue"
              @blur="touchCreate('max_participants')"
            />
          </div>
          <div class="field">
            <label for="act-c-points" class="field-label">奖励积分</label>
            <input
              id="act-c-points"
              v-model.number="formModel.reward_points"
              name="reward_points"
              type="number"
              inputmode="numeric"
              autocomplete="off"
              min="0"
              max="50"
              class="ed-input tabular-nums"
              :aria-invalid="Boolean(rewardPointsValidationError)"
              :aria-describedby="rewardPointsValidationError ? 'act-c-pts-err' : undefined"
            />
          </div>
          <div class="field mandatory-field">
            <span class="field-label">参与性质</span>
            <label for="act-c-mandatory" class="check-box-line">
              <input id="act-c-mandatory" v-model="formModel.is_mandatory" name="is_mandatory" type="checkbox" />
              <span>全班必修活动</span>
            </label>
          </div>
        </div>
        <p v-if="rewardPointsValidationError" id="act-c-pts-err" class="field-error" role="alert">
          {{ rewardPointsValidationError }}
        </p>
        <p id="act-c-cap-clue" class="field-clue" :class="{ 'is-error': Boolean(capacityValidationError) }" :role="capacityValidationError ? 'alert' : undefined">
          {{
            capacityValidationError ||
            (currentParticipants > 0
              ? `当前已报名 ${currentParticipants} 人，人数上限不能小于当前已报名人数`
              : '人数上限不能小于当前已报名人数（可设 1–500 人）')
          }}
        </p>
      </div>

      <div class="field">
        <label for="act-c-desc" class="field-label">活动描述与议程</label>
        <textarea id="act-c-desc" v-model="formModel.description" name="description" class="ed-textarea" rows="3" placeholder="填写议程安排、主讲嘉宾或参与要求…" />
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline modal-btn" :disabled="creating" @click="closeCreateModal">取消</button>
      <button
        type="submit"
        form="act-create-form"
        class="ed-btn ed-btn--ink modal-btn"
        :disabled="creating || hasFormValidationError"
        :aria-busy="creating"
      >
        {{ submitButtonText }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="showSession"
    title="开启签到场次"
    subtitle="开启限时现场口令自助签到通道"
    max-width="480px"
    :close-on-overlay="!creatingSession"
    :dirty="isSessionDirty"
    discard-message="签到场次配置尚未开启，关闭后修改内容将丢失，确认放弃吗？"
    @close="closeSessionModal"
  >
    <form id="act-session-form" class="modal-form act-modal-scope" novalidate @submit.prevent="handleSubmitSession">
      <div v-if="sessionTarget?.title" class="modal-target-bar">
        <span class="modal-target-tag">目标活动</span>
        <span class="modal-target-text" :title="sessionTarget.title">{{ sessionTarget.title }}</span>
      </div>

      <div class="field">
        <label for="act-s-title" class="field-label">场次标题 *</label>
        <input
          id="act-s-title"
          v-model="sessionForm.session_title"
          name="session_title"
          type="text"
          autocomplete="off"
          class="ed-input"
          :title="sessionForm.session_title || undefined"
          :aria-invalid="Boolean(sessionTitleValidationError)"
          :aria-describedby="sessionTitleValidationError ? 'act-s-title-err' : undefined"
          required
          @blur="touchSession('session_title')"
        />
        <p v-if="sessionTitleValidationError" id="act-s-title-err" class="field-error" role="alert">
          {{ sessionTitleValidationError }}
        </p>
      </div>

      <div class="form-grid-2">
        <div class="field">
          <div class="field-label-row">
            <label for="act-s-code" class="field-label">6 位口令码 *</label>
            <button
              type="button"
              class="code-gen-btn"
              :disabled="creatingSession"
              title="随机生成 6 位数字签到口令"
              @click="regenerateCheckinCode"
            >
              <Shuffle :size="12" aria-hidden="true" />
              <span>随机生成</span>
            </button>
          </div>
          <input
            id="act-s-code"
            v-model="sessionForm.checkin_code"
            name="checkin_code"
            type="text"
            inputmode="numeric"
            autocomplete="off"
            spellcheck="false"
            maxlength="6"
            class="ed-input code-input mono-meta tabular-nums"
            placeholder="6位口令…"
            :aria-invalid="Boolean(sessionCodeValidationError)"
            :aria-describedby="sessionCodeValidationError ? 'act-s-code-err' : undefined"
            required
            @input="normalizeCheckinCode"
            @blur="touchSession('checkin_code')"
          />
          <p v-if="sessionCodeValidationError" id="act-s-code-err" class="field-error" role="alert">
            {{ sessionCodeValidationError }}
          </p>
        </div>
        <div class="field">
          <label for="act-s-duration" class="field-label">有效时长（分钟）*</label>
          <input
            id="act-s-duration"
            v-model.number="sessionForm.duration_minutes"
            name="duration_minutes"
            type="number"
            inputmode="numeric"
            autocomplete="off"
            min="5"
            max="1440"
            class="ed-input tabular-nums"
            :aria-invalid="Boolean(sessionDurationValidationError)"
            :aria-describedby="sessionDurationValidationError ? 'act-s-dur-err' : undefined"
            @blur="touchSession('duration_minutes')"
          />
          <p v-if="sessionDurationValidationError" id="act-s-dur-err" class="field-error" role="alert">
            {{ sessionDurationValidationError }}
          </p>
        </div>
      </div>

      <div class="field">
        <label for="act-s-method" class="field-label">签到方式</label>
        <select
          id="act-s-method"
          v-model="sessionForm.checkin_method"
          name="checkin_method"
          class="ed-select"
          :title="selectedCheckinMethodLabel"
        >
          <option value="CODE" title="口令签到（CODE）">口令签到（CODE）</option>
          <option value="QR" title="现场扫码（QR）">现场扫码（QR）</option>
          <option value="MANUAL" title="班委点名（MANUAL）">班委点名（MANUAL）</option>
        </select>
      </div>
    </form>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline modal-btn" :disabled="creatingSession" @click="closeSessionModal">取消</button>
      <button
        type="submit"
        form="act-session-form"
        class="ed-btn ed-btn--accent modal-btn"
        :disabled="creatingSession || hasSessionValidationError"
        :aria-busy="creatingSession"
      >
        {{ creatingSession ? '开启中…' : '开启签到' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="Boolean(settleReport)"
    title="考勤结算结果"
    subtitle="考勤状态与第二课堂积分已完成结算，不可重复结算"
    max-width="520px"
    @close="emit('close-settle')"
  >
    <div v-if="settleReport" class="settle-stack act-modal-scope">
      <div v-if="settleStats.title" class="modal-target-bar">
        <span class="modal-target-tag">结算活动</span>
        <span class="modal-target-text" :title="settleStats.title">{{ settleStats.title }}</span>
        <span class="modal-target-meta mono-meta tabular-nums">共核验 {{ settleStats.total }} 人</span>
      </div>

      <div class="dark-stage settle-banner">
        <span class="mono-meta settle-proc" title="PROC // sp_settle_activity_attendance" translate="no">PROC // sp_settle_activity_attendance</span>
        <StatusBadge class="settle-badge" tone="jade" label="结算完成" dot size="sm" />
      </div>

      <div class="hairline-grid settle-grid">
        <div class="settle-cell">
          <span class="mono-meta text-muted settle-label">正常出席</span>
          <strong class="display-num settle-num tabular-nums text-jade">{{ settleStats.present }}</strong>
          <span class="settle-sub">{{ settleStats.rewardPoints != null ? `+${settleStats.rewardPoints} 积分` : '已发放积分' }}</span>
        </div>
        <div class="settle-cell">
          <span class="mono-meta text-muted settle-label">迟到</span>
          <strong class="display-num settle-num tabular-nums">{{ settleStats.late }}</strong>
          <span class="settle-sub">已记入考勤</span>
        </div>
        <div class="settle-cell is-brass-cell">
          <span class="mono-meta text-brass settle-label">公假免罚</span>
          <strong class="display-num settle-num tabular-nums text-brass">{{ settleStats.leave }}</strong>
          <span class="settle-sub text-brass">跨表核验请假单</span>
        </div>
        <div class="settle-cell">
          <span class="mono-meta text-muted settle-label">缺勤</span>
          <strong class="display-num settle-num tabular-nums text-accent">{{ settleStats.absent }}</strong>
          <span class="settle-sub">未签且无请假</span>
        </div>
      </div>

      <p class="settle-note">
        {{
          settleStats.message ||
          '已完成跨表考勤结算：出席者已自动发放第二课堂积分，持有有效请假单者已标为公假免罚，未签到且无请假者记为缺勤。'
        }}
      </p>
    </div>

    <template #footer>
      <button type="button" class="ed-btn ed-btn--ink modal-btn" @click="emit('close-settle')">完成并关闭</button>
    </template>
  </BaseModal>
</template>

<style scoped>
.modal-form,
.settle-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  max-width: 100%;
}

.modal-target-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  max-width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
}

.modal-target-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}

.modal-target-text {
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.modal-target-meta {
  font-size: 11.5px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.code-gen-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border: 1px solid var(--tech-blue-border);
  background-color: var(--surface-card);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap);
}

.code-gen-btn:hover:not(:disabled),
.code-gen-btn:focus-visible:not(:disabled) {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
}

.code-gen-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.field-group,
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}

.field-label {
  display: block;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex-shrink: 0;
}

.modal-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.ed-input,
.ed-select,
.ed-textarea {
  min-width: 0;
  max-width: 100%;
}

.ed-input[type='text']:not(.code-input),
.ed-select {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ed-select {
  padding-right: 28px;
}

.field-clue {
  margin: 0;
  padding: 6px 10px;
  border-left: 2px solid var(--tech-blue);
  background-color: var(--bg-subtle);
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink-secondary);
}

.field-clue.is-error {
  border-left-color: var(--accent);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-weight: 500;
}

.field-error {
  margin: 2px 0 0;
  padding: 4px 8px;
  border-left: 2px solid var(--accent);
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

input[type='number'],
input[type='datetime-local'] {
  font-variant-numeric: tabular-nums;
}

.form-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  min-width: 0;
  max-width: 100%;
}

.form-grid-3 input[type='datetime-local'] {
  padding: 0 8px;
  font-size: 13px;
}

.mandatory-field {
  justify-content: space-between;
}

.check-box-line {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  min-width: 0;
  max-width: 100%;
  padding: 0 10px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  font-size: 13px;
  white-space: nowrap;
  cursor: pointer;
}

.check-box-line input {
  margin: 0;
  flex-shrink: 0;
}

.check-box-line span {
  white-space: nowrap;
  flex-shrink: 0;
}

.check-box-line:focus-within {
  border-color: var(--tech-blue);
  box-shadow: inset 0 -2px 0 var(--accent);
}

.code-input {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-align: center;
}

.settle-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
  max-width: 100%;
  padding: 10px 14px;
  border: 1px solid var(--border-strong);
}

.settle-proc {
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--stage-ink);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.settle-badge,
.settle-label {
  white-space: nowrap;
  flex-shrink: 0;
}

.settle-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  min-width: 0;
  max-width: 100%;
}

.settle-cell {
  background-color: var(--surface-card);
  padding: 14px 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.settle-cell.is-brass-cell {
  background-color: var(--brass-soft);
  box-shadow: inset 0 3px 0 var(--brass);
}

.settle-num {
  font-size: 28px;
  line-height: 1.05;
  color: var(--ink-primary);
}

.settle-sub {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.settle-note {
  padding: 10px 12px;
  border-left: 2px solid var(--tech-blue);
  background-color: var(--bg-subtle);
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

@media (max-height: 800px) {
  .modal-form,
  .settle-stack {
    gap: 10px;
  }

  .ed-textarea {
    min-height: 72px;
  }
}

@media (max-width: 640px) {
  .form-grid-3 {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 560px) {
  .settle-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (prefers-reduced-motion: reduce) {
  .code-gen-btn {
    transition: none;
  }
}
</style>

<style>
.ed-modal-panel:has(.act-modal-scope) {
  max-height: calc(100vh - 48px);
  max-height: calc(100dvh - 48px);
  overflow: hidden;
}

@media (max-height: 800px) {
  .ed-modal-overlay:has(.act-modal-scope) {
    padding-top: 16px;
    padding-bottom: 16px;
  }

  .ed-modal-panel:has(.act-modal-scope) {
    max-height: calc(100vh - 32px);
    max-height: calc(100dvh - 32px);
  }
}
</style>
