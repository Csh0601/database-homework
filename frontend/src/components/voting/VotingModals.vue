<script setup>
import { ref, reactive, computed, watch, nextTick } from 'vue'
import { Loader2 } from 'lucide-vue-next'
import { clampNumber, formatMentorLabel } from '../../utils/format'
import BaseModal from '../ui/BaseModal.vue'
import { pushToast } from '../../api/client'

const REJECT_REASON_PRESETS = [
  {
    label: '佐证材料不全',
    text: '申报佐证材料尚不完整，请补充竞赛获奖或科研成果证明后重新申报。',
  },
  {
    label: '实绩未达标准',
    text: '本学期代表性实绩暂未达到该奖项参评门槛，建议积累成果后参与后续评选。',
  },
  {
    label: '出勤表现不符',
    text: '本学期班级活动出勤或综合纪律表现暂不符合评优资格复核条件。',
  },
  {
    label: '类别定位不符',
    text: '申报事迹与本轮评优奖项类别定位不符，建议调整申报方向。',
  },
]

const props = defineProps({
  voteTarget: { type: Object, default: null },
  votingBusy: { type: Boolean, default: false },
  remainingVotes: { type: Number, default: 0 },
  maxVotes: { type: Number, default: 3 },
  showApply: { type: Boolean, default: false },
  applyingBusy: { type: Boolean, default: false },
  activePollTitle: { type: String, default: '' },
  applicantName: { type: String, default: '' },
  showCreatePoll: { type: Boolean, default: false },
  creatingPollBusy: { type: Boolean, default: false },
  rejectTarget: { type: Object, default: null },
  rejectingBusy: { type: Boolean, default: false },
  closePollTarget: { type: Object, default: null },
  closingPollBusy: { type: Boolean, default: false },
})

const emit = defineEmits([
  'close-vote',
  'submit-vote',
  'close-apply',
  'submit-apply',
  'close-create-poll',
  'submit-create-poll',
  'close-reject',
  'submit-reject',
  'close-close-poll',
  'confirm-close-poll',
])

const voterComment = ref('')
const rejectRemark = ref('')
const rejectError = ref('')
const rejectRemarkRef = ref(null)
const localBusy = reactive({
  vote: false,
  apply: false,
  createPoll: false,
  reject: false,
  closePoll: false,
})

const isVoteBusy = computed(() => props.votingBusy || localBusy.vote)
const isApplyBusy = computed(() => props.applyingBusy || localBusy.apply)
const isCreatePollBusy = computed(() => props.creatingPollBusy || localBusy.createPoll)
const isRejectBusy = computed(() => props.rejectingBusy || localBusy.reject)
const isClosePollBusy = computed(() => props.closingPollBusy || localBusy.closePoll)

const defaultApplyForm = () => ({ milestone_count: 3, honor_tags: '', achievement_statement: '' })
const defaultPollForm = () => ({
  poll_title: '',
  term_name: '2026-2027学年第一学期',
  poll_category: '校级优秀学生',
  award_quota: 3,
  max_votes_per_student: 3,
  is_anonymous: true,
  end_time: '2027-01-25T22:00',
  description: '',
})

const applyForm = reactive(defaultApplyForm())
const pollForm = reactive(defaultPollForm())
const applyInitialSnapshot = ref('')
const pollInitialSnapshot = ref('')

function snapshotApplyForm(f) {
  return JSON.stringify({
    milestone_count: Number(f.milestone_count ?? 3),
    honor_tags: String(f.honor_tags ?? '').trim(),
    achievement_statement: String(f.achievement_statement ?? '').trim(),
  })
}

function snapshotPollForm(f) {
  return JSON.stringify({
    poll_title: String(f.poll_title ?? '').trim(),
    term_name: String(f.term_name ?? '').trim(),
    poll_category: String(f.poll_category ?? '').trim(),
    award_quota: Number(f.award_quota ?? 3),
    max_votes_per_student: Number(f.max_votes_per_student ?? 3),
    is_anonymous: Boolean(f.is_anonymous),
    end_time: String(f.end_time ?? '').trim(),
    description: String(f.description ?? '').trim(),
  })
}

const isVoteDirty = computed(() =>
  Boolean(props.voteTarget && !isVoteBusy.value && voterComment.value.trim().length > 0),
)

const isApplyDirty = computed(() => {
  if (!props.showApply || isApplyBusy.value || !applyInitialSnapshot.value) return false
  return snapshotApplyForm(applyForm) !== applyInitialSnapshot.value
})

const isCreatePollDirty = computed(() => {
  if (!props.showCreatePoll || isCreatePollBusy.value || !pollInitialSnapshot.value) return false
  return snapshotPollForm(pollForm) !== pollInitialSnapshot.value
})

const isRejectDirty = computed(() =>
  Boolean(props.rejectTarget && !isRejectBusy.value && rejectRemark.value.trim().length > 0),
)

function focusRejectTextarea() {
  nextTick(() => {
    nextTick(() => {
      const el = rejectRemarkRef.value
      if (!(el instanceof HTMLTextAreaElement) || el.disabled) return
      el.focus({ preventScroll: true })
      const len = el.value.length
      el.setSelectionRange(len, len)
    })
  })
}

watch(() => props.votingBusy, (v) => { if (!v) localBusy.vote = false })
watch(() => props.applyingBusy, (v) => { if (!v) localBusy.apply = false })
watch(() => props.creatingPollBusy, (v) => { if (!v) localBusy.createPoll = false })
watch(() => props.rejectingBusy, (v) => { if (!v) localBusy.reject = false })
watch(() => props.closingPollBusy, (v) => { if (!v) localBusy.closePoll = false })

watch(() => props.voteTarget, () => {
  localBusy.vote = false
  voterComment.value = ''
})
watch(() => props.rejectTarget, (v) => {
  localBusy.reject = false
  rejectError.value = ''
  rejectRemark.value = ''
  if (v) focusRejectTextarea()
})
watch(rejectRemark, () => {
  if (rejectError.value) rejectError.value = ''
})
watch(() => props.closePollTarget, () => {
  localBusy.closePoll = false
})
watch(() => props.showApply, (open) => {
  localBusy.apply = false
  Object.assign(applyForm, defaultApplyForm())
  applyInitialSnapshot.value = open ? snapshotApplyForm(applyForm) : ''
}, { immediate: true })
watch(() => props.showCreatePoll, (open) => {
  localBusy.createPoll = false
  Object.assign(pollForm, defaultPollForm())
  pollInitialSnapshot.value = open ? snapshotPollForm(pollForm) : ''
}, { immediate: true })

function buildCandidateAttr(c) {
  const mentor = formatMentorLabel(c?.mentor_name, '')
  if (mentor) return `指导导师：${mentor}`
  return c?.student_no ? `学号：${c.student_no}` : ''
}

const voteSubtitle = computed(() => {
  const c = props.voteTarget
  if (!c) return ''
  const attr = buildCandidateAttr(c)
  return `投给 ${c.real_name || ''}${attr ? `（${attr}）` : ''} · 投出后剩余 ${Math.max(0, props.remainingVotes - 1)} / ${props.maxVotes} 票`
})

const rejectSubtitle = computed(() => {
  const c = props.rejectTarget
  if (!c) return ''
  const attr = buildCandidateAttr(c)
  return `候选人：${c.real_name || ''}${attr ? ` · ${attr}` : ''}`
})

const rejectCandidateMeta = computed(() => {
  const c = props.rejectTarget
  if (!c) return ''
  const parts = []
  if (c.milestone_count !== undefined && c.milestone_count !== null) {
    parts.push(`代表性实绩 ${c.milestone_count} 项`)
  }
  const honors = String(c.honorSummary || c.honor_tags || '').trim()
  if (honors) parts.push(honors)
  return parts.join(' · ')
})

function handleMilestoneBlur() {
  applyForm.milestone_count = Math.round(clampNumber(applyForm.milestone_count, 0, 30, 0))
}

function applyRejectPreset(preset) {
  if (isRejectBusy.value || !preset?.text) return
  rejectRemark.value = preset.text
  rejectError.value = ''
  focusRejectTextarea()
}

function onSubmitVote() {
  if (isVoteBusy.value) return
  localBusy.vote = true
  emit('submit-vote', voterComment.value)
  nextTick(() => {
    if (!props.votingBusy) localBusy.vote = false
  })
}

function onSubmitApply() {
  if (isApplyBusy.value) return
  const milestoneVal = Math.round(clampNumber(applyForm.milestone_count, 0, 30, 0))
  applyForm.milestone_count = milestoneVal
  if (!applyForm.honor_tags.trim() || !applyForm.achievement_statement.trim()) {
    pushToast({ type: 'warning', title: '请完善申报信息', message: '请填写代表荣誉与个人参评事迹陈述' })
    return
  }
  localBusy.apply = true
  emit('submit-apply', {
    milestone_count: milestoneVal,
    honor_tags: applyForm.honor_tags.trim(),
    achievement_statement: applyForm.achievement_statement.trim(),
  })
  nextTick(() => {
    if (!props.applyingBusy) localBusy.apply = false
  })
}

function onSubmitPoll() {
  if (isCreatePollBusy.value) return
  if (!pollForm.poll_title.trim() || !pollForm.description.trim()) {
    pushToast({ type: 'warning', title: '请填写项目名称与评选说明', message: '项目名称和说明为必填项' })
    return
  }
  if (!pollForm.end_time) {
    pushToast({ type: 'warning', title: '请设置截止时间', message: '请选择投票截止时间' })
    return
  }
  const awardQuota = Math.round(clampNumber(pollForm.award_quota, 1, 100, 1))
  const maxVotes = Math.round(clampNumber(pollForm.max_votes_per_student, 1, 100, 1))
  pollForm.award_quota = awardQuota
  pollForm.max_votes_per_student = maxVotes
  localBusy.createPoll = true
  emit('submit-create-poll', {
    poll_title: pollForm.poll_title.trim(),
    term_name: pollForm.term_name.trim(),
    poll_category: pollForm.poll_category.trim(),
    award_quota: awardQuota,
    max_votes_per_student: maxVotes,
    is_anonymous: pollForm.is_anonymous ? 1 : 0,
    end_time: `${pollForm.end_time.replace('T', ' ').slice(0, 16)}:00`,
    description: pollForm.description.trim(),
  })
  nextTick(() => {
    if (!props.creatingPollBusy) localBusy.createPoll = false
  })
}

function onSubmitReject() {
  if (isRejectBusy.value) return
  const trimmed = rejectRemark.value.trim()
  if (!trimmed) {
    rejectError.value = '请填写具体驳回理由，或点击上方常见规范理由快捷填入。'
    focusRejectTextarea()
    return
  }
  rejectError.value = ''
  localBusy.reject = true
  emit('submit-reject', trimmed)
  nextTick(() => {
    if (!props.rejectingBusy) localBusy.reject = false
  })
}

function onConfirmClosePoll() {
  if (isClosePollBusy.value) return
  localBusy.closePoll = true
  emit('confirm-close-poll')
  nextTick(() => {
    if (!props.closingPollBusy) localBusy.closePoll = false
  })
}
</script>

<template>
  <BaseModal :model-value="Boolean(voteTarget)" title="确认投出选票" :subtitle="voteSubtitle" max-width="460px" :close-on-overlay="!isVoteBusy" :dirty="isVoteDirty" discard-message="已编写匿名推荐语尚未投票，关闭后内容将丢失，确认放弃吗？" @close="!isVoteBusy && emit('close-vote')">
    <form id="voting-cast-form" class="v-modal-form" @submit.prevent="onSubmitVote">
      <div class="field">
        <label class="field-label" for="vote-comment-input">匿名推荐语（选填）</label>
        <textarea id="vote-comment-input" v-model="voterComment" name="voter_comment" autocomplete="off" class="ed-textarea" rows="3" :disabled="isVoteBusy" placeholder="可写下一句简短推荐语，系统严格无记名，不会公开投票人姓名…" />
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline v-modal-btn" :disabled="isVoteBusy" @click="emit('close-vote')">取消</button>
      <button type="submit" form="voting-cast-form" class="ed-btn ed-btn--accent v-modal-btn" :disabled="isVoteBusy" :aria-busy="isVoteBusy">
        <Loader2 v-if="isVoteBusy" :size="14" class="v-btn-spin" aria-hidden="true" />
        <span>{{ isVoteBusy ? '投票中…' : '确认投票' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal :model-value="showApply" title="自荐参选申报" subtitle="填写代表实绩与事迹陈述，提交后进入资格审查" max-width="580px" :close-on-overlay="!isApplyBusy" :dirty="isApplyDirty" discard-message="参选申报信息尚未提交，关闭后填写内容将丢失，确认放弃吗？" @close="!isApplyBusy && emit('close-apply')">
    <form id="voting-apply-form" class="v-modal-form" @submit.prevent="onSubmitApply">
      <div v-if="activePollTitle || applicantName" class="v-target-bar">
        <span class="v-target-tag">评优项目</span>
        <span class="v-target-text" :title="activePollTitle || undefined">{{ activePollTitle || '—' }}</span>
        <span v-if="applicantName" class="v-target-chip" :title="`申请人：${applicantName}`">申请人：{{ applicantName }}</span>
      </div>
      <div class="v-apply-meta">
        <div class="field">
          <label class="field-label" for="apply-milestone-input" title="代表性科研竞赛与班务实绩项数">代表性科研竞赛与班务实绩项数 *</label>
          <input
            id="apply-milestone-input"
            v-model.number="applyForm.milestone_count"
            name="milestone_count"
            type="number"
            inputmode="numeric"
            autocomplete="off"
            min="0"
            max="30"
            step="1"
            class="ed-input tabular-nums"
            :disabled="isApplyBusy"
            required
            @blur="handleMilestoneBlur"
          />
          <span class="v-field-hint mono-meta" title="填写 0–30 项（默认 3 项）">填写 0–30 项（默认 3 项）</span>
        </div>
        <div class="field">
          <label class="field-label" for="apply-honors-input" title="代表荣誉与竞赛成果（逗号分隔）">代表荣誉与竞赛成果（逗号分隔） *</label>
          <input id="apply-honors-input" v-model="applyForm.honor_tags" name="honor_tags" type="text" autocomplete="off" class="ed-input" :disabled="isApplyBusy" placeholder="例如：系统能力大赛一等奖,优秀团员,科研项目结题…" :title="applyForm.honor_tags || undefined" required />
        </div>
      </div>
      <div class="field">
        <label class="field-label" for="apply-statement-input">个人参评事迹陈述 *</label>
        <textarea id="apply-statement-input" v-model="applyForm.achievement_statement" name="achievement_statement" autocomplete="off" class="ed-textarea" rows="4" :disabled="isApplyBusy" placeholder="简述科研竞赛成果、开源项目实践与班级公共服务实绩…" required />
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline v-modal-btn" :disabled="isApplyBusy" @click="emit('close-apply')">取消</button>
      <button type="submit" form="voting-apply-form" class="ed-btn ed-btn--ink v-modal-btn" :disabled="isApplyBusy" :aria-busy="isApplyBusy">
        <Loader2 v-if="isApplyBusy" :size="14" class="v-btn-spin" aria-hidden="true" />
        <span>{{ isApplyBusy ? '提交中…' : '提交资格审查' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal :model-value="showCreatePoll" title="发起评优项目" subtitle="创建后将立即开放同学自荐申报与民主评议投票" max-width="600px" :close-on-overlay="!isCreatePollBusy" :dirty="isCreatePollDirty" discard-message="评优项目尚未创建，关闭后填写内容将丢失，确认放弃吗？" @close="!isCreatePollBusy && emit('close-create-poll')">
    <form id="voting-create-form" class="v-modal-form" @submit.prevent="onSubmitPoll">
      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="poll-title-input">项目名称 *</label>
          <input id="poll-title-input" v-model="pollForm.poll_title" name="poll_title" type="text" autocomplete="off" class="ed-input" :disabled="isCreatePollBusy" placeholder="例如：2026年度学术科创之星民主评议…" :title="pollForm.poll_title || undefined" required />
        </div>
        <div class="field">
          <label class="field-label" for="poll-term-input">评选学期</label>
          <input id="poll-term-input" v-model="pollForm.term_name" name="term_name" type="text" autocomplete="off" class="ed-input" :disabled="isCreatePollBusy" placeholder="例如：2026-2027学年第一学期…" :title="pollForm.term_name || undefined" />
        </div>
      </div>
      <div class="v-grid-3">
        <div class="field">
          <label class="field-label" for="poll-category-input">奖项类别</label>
          <input id="poll-category-input" v-model="pollForm.poll_category" name="poll_category" type="text" autocomplete="off" class="ed-input" :disabled="isCreatePollBusy" :title="pollForm.poll_category || undefined" />
        </div>
        <div class="field">
          <label class="field-label" for="poll-quota-input">推荐名额 *</label>
          <input id="poll-quota-input" v-model.number="pollForm.award_quota" name="award_quota" type="number" inputmode="numeric" autocomplete="off" min="1" max="100" class="ed-input tabular-nums" :disabled="isCreatePollBusy" required />
        </div>
        <div class="field">
          <label class="field-label" for="poll-max-votes-input">每人限投 *</label>
          <input id="poll-max-votes-input" v-model.number="pollForm.max_votes_per_student" name="max_votes_per_student" type="number" inputmode="numeric" autocomplete="off" min="1" max="100" class="ed-input tabular-nums" :disabled="isCreatePollBusy" required />
        </div>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label class="field-label" for="poll-end-input">投票截止时间 *</label>
          <input id="poll-end-input" v-model="pollForm.end_time" name="end_time" type="datetime-local" autocomplete="off" class="ed-input tabular-nums" :disabled="isCreatePollBusy" required />
        </div>
        <div class="field v-check-col">
          <span class="field-label">计票机制</span>
          <label class="v-check-box" for="poll-anon-check">
            <input id="poll-anon-check" v-model="pollForm.is_anonymous" name="is_anonymous" type="checkbox" :disabled="isCreatePollBusy" />
            <span title="启用无记名隐私计票">启用无记名隐私计票</span>
          </label>
        </div>
      </div>
      <div class="field">
        <label class="field-label" for="poll-desc-input">评选标准说明 *</label>
        <textarea id="poll-desc-input" v-model="pollForm.description" name="description" autocomplete="off" class="ed-textarea" rows="3" :disabled="isCreatePollBusy" placeholder="说明参评资格、推荐名额与投票规则…" required />
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline v-modal-btn" :disabled="isCreatePollBusy" @click="emit('close-create-poll')">取消</button>
      <button type="submit" form="voting-create-form" class="ed-btn ed-btn--ink v-modal-btn" :disabled="isCreatePollBusy" :aria-busy="isCreatePollBusy">
        <Loader2 v-if="isCreatePollBusy" :size="14" class="v-btn-spin" aria-hidden="true" />
        <span>{{ isCreatePollBusy ? '创建中…' : '创建评优项目' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal :model-value="Boolean(rejectTarget)" title="驳回参评资格" :subtitle="rejectSubtitle" max-width="490px" :close-on-overlay="!isRejectBusy" :dirty="isRejectDirty" discard-message="驳回理由尚未提交，关闭后填写内容将丢失，确认放弃吗？" @close="!isRejectBusy && emit('close-reject')">
    <form id="voting-reject-form" class="v-modal-form" novalidate @submit.prevent="onSubmitReject">
      <div v-if="rejectTarget" class="v-target-bar">
        <span class="v-target-tag">待审候选</span>
        <span class="v-target-text" :title="rejectCandidateMeta || rejectTarget.real_name || undefined">
          {{ rejectTarget.real_name || '—' }}<template v-if="rejectCandidateMeta"> · {{ rejectCandidateMeta }}</template>
        </span>
      </div>

      <div class="field">
        <div class="v-label-row">
          <label class="field-label" for="reject-remark-input">驳回理由说明 *</label>
          <span class="v-label-hint mono-meta">点击规范理由一键填入</span>
        </div>

        <div class="v-preset-row" role="group" aria-label="常见资格驳回理由快捷填入">
          <button
            v-for="preset in REJECT_REASON_PRESETS"
            :key="preset.label"
            type="button"
            class="v-preset-chip"
            :class="{ 'is-selected': rejectRemark.trim() === preset.text }"
            :disabled="isRejectBusy"
            :title="preset.text"
            @click="applyRejectPreset(preset)"
          >
            {{ preset.label }}
          </button>
        </div>

        <textarea
          id="reject-remark-input"
          ref="rejectRemarkRef"
          v-model="rejectRemark"
          name="review_remark"
          autocomplete="off"
          class="ed-textarea"
          rows="3"
          :disabled="isRejectBusy"
          :aria-invalid="Boolean(rejectError) ? 'true' : undefined"
          :aria-describedby="rejectError ? 'reject-remark-error' : undefined"
          placeholder="填写资格复核意见，说明材料补充要求或退回原因…"
        />

        <p v-if="rejectError" id="reject-remark-error" class="v-field-error" role="alert">
          {{ rejectError }}
        </p>
      </div>
    </form>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline v-modal-btn" :disabled="isRejectBusy" @click="emit('close-reject')">取消</button>
      <button type="submit" form="voting-reject-form" class="ed-btn ed-btn--accent v-modal-btn" :disabled="isRejectBusy" :aria-busy="isRejectBusy">
        <Loader2 v-if="isRejectBusy" :size="14" class="v-btn-spin" aria-hidden="true" />
        <span>{{ isRejectBusy ? '驳回中…' : '确认驳回' }}</span>
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="Boolean(closePollTarget)"
    title="结束投票并公示结果"
    subtitle="结项后停止接收新选票与参评申报"
    max-width="460px"
    :close-on-overlay="!isClosePollBusy"
    @close="!isClosePollBusy && emit('close-close-poll')"
  >
    <div class="v-close-confirm">
      <div v-if="closePollTarget" class="v-target-bar">
        <span class="v-target-tag">评优项目</span>
        <span class="v-target-text" :title="closePollTarget.poll_title || undefined">{{ closePollTarget.poll_title || '—' }}</span>
      </div>
      <p class="v-close-confirm-text">
        确认立即结束本轮民主投票并向全班公示当选结果吗？结项后将停止接收新选票与参评申报，系统将按拟推荐名额（<strong class="tabular-nums">{{ closePollTarget?.award_quota || 1 }}</strong> 名）封箱公示正式当选名单。
      </p>
    </div>
    <template #footer>
      <button type="button" class="ed-btn ed-btn--outline v-modal-btn" :disabled="isClosePollBusy" @click="emit('close-close-poll')">取消</button>
      <button type="button" class="ed-btn ed-btn--accent v-modal-btn" :disabled="isClosePollBusy" :aria-busy="isClosePollBusy" @click="onConfirmClosePoll">
        <Loader2 v-if="isClosePollBusy" :size="14" class="v-btn-spin" aria-hidden="true" />
        <span>{{ isClosePollBusy ? '结项公示中…' : '确认结束并公示' }}</span>
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.v-modal-form { display: flex; flex-direction: column; gap: 14px; min-width: 0; max-width: 100%; }
.field { min-width: 0; max-width: 100%; }
.field-label {
  display: block;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex-shrink: 0;
}
.v-label-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}
.v-label-hint {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.v-preset-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}
.v-preset-chip {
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
.v-preset-chip:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--accent-border);
  color: var(--accent);
}
.v-preset-chip.is-selected {
  background-color: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 600;
}
.v-preset-chip:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.v-field-error {
  margin: 0;
  padding: 8px 10px;
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  color: var(--danger);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.45;
}
.ed-input,
.ed-textarea { min-width: 0; max-width: 100%; }
.ed-input[type='text'] { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v-modal-btn { white-space: nowrap; flex-shrink: 0; }
.v-btn-spin {
  flex-shrink: 0;
  animation: v-modal-spin 760ms linear infinite;
}
@keyframes v-modal-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
.v-target-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  max-width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
}
.v-target-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}
.v-target-text {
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
.v-target-chip {
  max-width: 40%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex-shrink: 0;
  padding: 1px 6px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  font-size: 11.5px;
  color: var(--ink-secondary);
}
.v-apply-meta { display: grid; grid-template-columns: minmax(0, 230px) minmax(0, 1fr); gap: 12px; align-items: start; min-width: 0; }
.v-field-hint { min-width: 0; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; color: var(--ink-muted); }
.v-close-confirm { display: flex; flex-direction: column; gap: 12px; min-width: 0; padding: 4px 0; }
.v-close-confirm-text { margin: 0; font-size: 13.5px; line-height: 1.65; color: var(--ink-secondary); overflow-wrap: anywhere; }
.v-close-confirm-text strong { color: var(--ink-primary); font-weight: 700; }
.v-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; min-width: 0; }
.v-check-col { justify-content: space-between; }
.v-check-box {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  min-width: 0;
  max-width: 100%;
  padding: 0 12px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  font-size: 13px;
  color: var(--ink-primary);
  white-space: nowrap;
  cursor: pointer;
}
.v-check-box input { margin: 0; flex-shrink: 0; accent-color: var(--accent); }
.v-check-box span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-height: 800px) {
  .v-modal-form { gap: 10px; }
}
@media (max-width: 640px) {
  .v-apply-meta, .v-grid-3 { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  .v-preset-chip { transition-duration: 0.01ms !important; }
  .v-btn-spin { animation: none; }
}
</style>

<style>
.ed-modal-panel:has(.v-modal-form),
.ed-modal-panel:has(.v-close-confirm) {
  max-height: calc(100vh - 48px);
  max-height: calc(100dvh - 48px);
  overflow: hidden;
}

@media (max-height: 800px) {
  .ed-modal-overlay:has(.v-modal-form),
  .ed-modal-overlay:has(.v-close-confirm) {
    padding-top: 16px;
    padding-bottom: 16px;
  }

  .ed-modal-panel:has(.v-modal-form),
  .ed-modal-panel:has(.v-close-confirm) {
    max-height: calc(100vh - 32px);
    max-height: calc(100dvh - 32px);
  }
}
</style>
