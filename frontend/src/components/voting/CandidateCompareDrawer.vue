<script setup>
import { computed } from 'vue'
import { Check, X, Sparkles, Award } from 'lucide-vue-next'
import { clampNumber, formatMentorLabel, formatMilestoneCount } from '../../utils/format'
import BaseDrawer from '../ui/BaseDrawer.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  candidates: { type: Array, default: () => [] },
  canVote: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  remainingVotes: { type: Number, default: null },
  busyId: { type: [Number, String], default: null },
})

const emit = defineEmits(['update:modelValue', 'vote', 'remove', 'clear'])

const normalizedCandidates = computed(() =>
  (props.candidates || []).slice(0, 3).map((c) => {
    const milestoneCount = formatMilestoneCount(c.milestone_count)
    const tags = Array.isArray(c.honor_tag_list)
      ? c.honor_tag_list
      : String(c.honor_tags || '')
          .replace(/[，、]/g, ',')
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean)
    return {
      ...c,
      candidate_id: Number(c.candidate_id),
      displayName: c.student_name || c.real_name || '未命名候选人',
      displayStudentNo: c.student_no || '—',
      displayRole: c.committee_role || c.position_name || '班级成员',
      displayMentor: formatMentorLabel(c.mentor_name, '待指派'),
      milestoneCount,
      displaySummary: c.manifesto || c.achievements || c.achievement_statement || '暂无个人实绩陈述',
      honorTags: tags.slice(0, 4),
      votedByMe: Boolean(c.voted_by_me || c.has_voted),
    }
  }),
)

const maxMilestoneInGroup = computed(() =>
  Math.max(1, ...normalizedCandidates.value.map((c) => c.milestoneCount)),
)

const showVoteRow = computed(() => Boolean(props.canVote && !props.isTeacher))
const votesExhausted = computed(
  () => props.remainingVotes !== null && Number(props.remainingVotes) <= 0,
)

function milestoneBarWidth(count) {
  if (count <= 0) return '0%'
  return `${clampNumber(Math.round((count / maxMilestoneInGroup.value) * 100), 10, 100)}%`
}

function isTopMilestone(count) {
  return count > 0 && count === maxMilestoneInGroup.value && normalizedCandidates.value.length > 1
}

function isBusy(candidateId) {
  return props.busyId !== null && Number(props.busyId) === Number(candidateId)
}
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    title="候选人实绩横向对比"
    subtitle="脱敏学业表现概览 · 聚焦指导导师、代表性科研/开源/班务实绩与竞选陈述"
    width="700px"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="normalizedCandidates.length === 0" class="compare-empty">
      <EmptyState
        variant="frame"
        bordered
        compact
        code="COMPARE QUEUE"
        title="暂未选择对比候选人"
        description="请在正式候选人名册中勾选 2 至 3 位候选人，即可在此进行横向实绩对比。"
      />
    </div>

    <div v-else class="compare-sheet">
      <div class="compare-notice mono-meta">
        <div class="compare-notice-left">
          <span class="compare-pill">已选 {{ normalizedCandidates.length }} / 3 位</span>
          <span v-if="normalizedCandidates.length === 1" class="compare-notice-hint">
            还可再选 1–2 位候选人加入对比
          </span>
          <span v-else class="compare-notice-meta">已按代表性实绩自动高亮本组领先项</span>
        </div>
        <span v-if="showVoteRow && remainingVotes !== null" class="compare-quota-chip" :class="{ 'is-empty': votesExhausted }">
          本轮剩余 {{ remainingVotes }} 票
        </span>
      </div>

      <div class="compare-scroll">
        <div
          class="compare-matrix"
          :class="{ 'is-three-cols': normalizedCandidates.length >= 3 }"
          :style="{ '--col-count': normalizedCandidates.length }"
          role="table"
          aria-label="候选人实绩横向对比矩阵"
        >
          <div class="matrix-label" role="rowheader">
            <span class="matrix-label-title">候选人身份</span>
            <span class="matrix-label-sub mono-meta">姓名 / 学号 / 职务</span>
          </div>
          <div
            v-for="(cand, cIdx) in normalizedCandidates"
            :key="`id-${cand.candidate_id}`"
            class="matrix-cell matrix-identity-cell"
            :class="[`is-slot-${cIdx + 1}`, { 'is-voted-col': cand.votedByMe }]"
            role="cell"
          >
            <div class="identity-head">
              <div class="identity-title-wrap">
                <div class="identity-name-line">
                  <h3 class="identity-name" :title="cand.displayName">{{ cand.displayName }}</h3>
                  <StatusBadge v-if="cand.votedByMe" tone="jade" label="已投" size="sm" />
                </div>
                <span class="identity-no mono-meta tabular-nums" :title="cand.displayStudentNo">{{ cand.displayStudentNo }}</span>
              </div>
              <button
                v-if="!showVoteRow"
                type="button"
                class="matrix-icon-remove"
                :aria-label="`将 ${cand.displayName} 移出对比`"
                title="移出对比"
                @click="emit('remove', cand)"
              >
                <X :size="13" aria-hidden="true" />
              </button>
            </div>
            <span class="identity-role" :title="cand.displayRole">{{ cand.displayRole }}</span>
          </div>

          <div class="matrix-label" role="rowheader">
            <span class="matrix-label-title">学业指导</span>
            <span class="matrix-label-sub mono-meta">指导导师</span>
          </div>
          <div
            v-for="cand in normalizedCandidates"
            :key="`mentor-${cand.candidate_id}`"
            class="matrix-cell"
            role="cell"
          >
            <span class="mentor-line" :title="cand.displayMentor">{{ cand.displayMentor }}</span>
            <span class="mentor-sub mono-meta">人工智能学院学术指导</span>
          </div>

          <div class="matrix-label" role="rowheader">
            <span class="matrix-label-title">代表性实绩</span>
            <span class="matrix-label-sub mono-meta">科研 / 开源 / 班务</span>
          </div>
          <div
            v-for="cand in normalizedCandidates"
            :key="`mile-${cand.candidate_id}`"
            class="matrix-cell matrix-milestone-cell"
            :class="{ 'is-lead': isTopMilestone(cand.milestoneCount) }"
            role="cell"
          >
            <div class="milestone-readout">
              <span class="milestone-text tabular-nums">
                <strong class="milestone-big display-num">{{ cand.milestoneCount }}</strong>
                <span class="milestone-unit">项实绩</span>
              </span>
              <span v-if="isTopMilestone(cand.milestoneCount)" class="milestone-lead-tag mono-meta">
                <Sparkles :size="11" aria-hidden="true" />
                <span>本组领先</span>
              </span>
            </div>
            <div class="ed-bar-track compare-bar-track" aria-hidden="true">
              <div
                class="ed-bar-fill compare-bar-fill"
                :class="{ 'is-top': isTopMilestone(cand.milestoneCount) }"
                :style="{ width: milestoneBarWidth(cand.milestoneCount) }"
              />
            </div>
          </div>

          <div class="matrix-label" role="rowheader">
            <span class="matrix-label-title">代表荣誉</span>
            <span class="matrix-label-sub mono-meta">竞赛与专项标签</span>
          </div>
          <div
            v-for="cand in normalizedCandidates"
            :key="`tags-${cand.candidate_id}`"
            class="matrix-cell"
            role="cell"
          >
            <div v-if="cand.honorTags.length > 0" class="summary-tags">
              <span v-for="tag in cand.honorTags" :key="tag" class="compare-tag" :title="tag">
                <Award :size="11" aria-hidden="true" />
                <span>{{ tag }}</span>
              </span>
            </div>
            <span v-else class="summary-empty mono-meta">暂未填写专项标签</span>
          </div>

          <div class="matrix-label" role="rowheader">
            <span class="matrix-label-title">事迹陈述</span>
            <span class="matrix-label-sub mono-meta">科研竞赛与公共服务</span>
          </div>
          <div
            v-for="cand in normalizedCandidates"
            :key="`summary-${cand.candidate_id}`"
            class="matrix-cell matrix-summary-cell"
            role="cell"
          >
            <p class="summary-prose">{{ cand.displaySummary }}</p>
          </div>

          <template v-if="showVoteRow">
            <div class="matrix-label" role="rowheader">
              <span class="matrix-label-title">表决操作</span>
              <span class="matrix-label-sub mono-meta">直接投票</span>
            </div>
            <div
              v-for="cand in normalizedCandidates"
              :key="`act-${cand.candidate_id}`"
              class="matrix-cell matrix-action-cell"
              role="cell"
            >
              <StatusBadge v-if="cand.votedByMe" tone="jade" label="已投票" dot size="sm" />
              <button
                v-else
                type="button"
                class="ed-btn ed-btn--accent ed-btn--sm"
                :disabled="isBusy(cand.candidate_id) || votesExhausted"
                :title="votesExhausted ? '本轮选票已用完' : `投票支持 ${cand.displayName}`"
                @click="emit('vote', cand)"
              >
                <Check :size="13" aria-hidden="true" />
                <span>投票支持</span>
              </button>
              <button
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                @click="emit('remove', cand)"
              >
                <span>移出对比</span>
              </button>
            </div>
          </template>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="compare-footer">
        <button
          v-if="normalizedCandidates.length > 0"
          type="button"
          class="ed-btn ed-btn--ghost ed-btn--sm"
          @click="emit('clear')"
        >
          清空对比栏
        </button>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="emit('update:modelValue', false)"
        >
          关闭抽屉
        </button>
      </div>
    </template>
  </BaseDrawer>
</template>

<style scoped>
.compare-empty { padding-top: 8px; }
.compare-sheet { display: flex; flex-direction: column; gap: 14px; }

.compare-notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 14px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  color: var(--ink-secondary);
  font-size: 12px;
}

.compare-notice-left { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; min-width: 0; }
.compare-pill { padding: 2px 7px; background-color: var(--tech-blue); color: var(--ink-on-brand); font-weight: 700; font-size: 11.5px; white-space: nowrap; flex-shrink: 0; }
.compare-notice-hint { color: var(--brass); font-weight: 600; }
.compare-notice-meta { color: var(--ink-muted); font-size: 11.5px; }
.compare-quota-chip { padding: 2px 8px; border: 1px solid var(--accent-border); background-color: var(--accent-soft); color: var(--accent); font-weight: 700; font-size: 11.5px; white-space: nowrap; flex-shrink: 0; }
.compare-quota-chip.is-empty { border-color: var(--border-default); background-color: var(--bg-canvas); color: var(--ink-muted); }

.compare-scroll { width: 100%; max-width: 100%; overflow-x: auto; }

.compare-matrix {
  display: grid;
  width: 100%;
  table-layout: fixed;
  grid-template-columns: 104px repeat(var(--col-count, 2), minmax(0, 1fr));
  gap: 1px;
  background-color: var(--border-default);
  border: 1px solid var(--border-strong);
  border-top: 2px solid var(--accent);
}

.matrix-label {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  gap: 3px;
  padding: 13px 11px;
  background-color: var(--bg-subtle);
  min-width: 0;
}

.matrix-label-title { font-size: 12.5px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; }
.matrix-label-sub { font-size: 11.5px; color: var(--ink-muted); overflow-wrap: anywhere; }

.matrix-cell {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 13px;
  background-color: var(--surface-card);
  min-width: 0;
}

.matrix-identity-cell {
  background-color: var(--bg-canvas);
  border-top: 2px solid var(--tech-blue);
}
.matrix-identity-cell.is-slot-1 { border-top-color: var(--accent); }
.matrix-identity-cell.is-slot-2 { border-top-color: var(--tech-blue); }
.matrix-identity-cell.is-slot-3 { border-top-color: var(--brass); }
.matrix-identity-cell.is-voted-col { background-color: var(--jade-soft); border-top-color: var(--jade); }

.identity-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; min-width: 0; }
.identity-title-wrap { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.identity-name-line { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; min-width: 0; }
.identity-name {
  font-family: var(--font-display);
  font-size: 16.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}
.identity-no { font-size: 11.5px; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }

.identity-role {
  display: inline-flex;
  align-self: flex-start;
  max-width: 100%;
  min-width: 0;
  padding: 2px 7px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.4;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.matrix-icon-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  flex-shrink: 0;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-muted);
  cursor: pointer;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}

.matrix-icon-remove:hover,
.matrix-icon-remove:focus-visible {
  background-color: var(--accent-soft);
  color: var(--accent);
  border-color: var(--accent-border);
}
.matrix-icon-remove:active {
  transform: scale(0.94);
}

.mentor-line {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}
.mentor-sub { font-size: 11.5px; color: var(--ink-muted); overflow-wrap: anywhere; }

.matrix-milestone-cell { justify-content: center; }
.matrix-milestone-cell.is-lead { background-color: var(--tech-blue-soft); }

.milestone-readout { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; flex-wrap: wrap; min-width: 0; }
.milestone-text { display: inline-flex; align-items: baseline; gap: 4px; color: var(--tech-blue); white-space: nowrap; flex-shrink: 0; }
.milestone-big { font-size: 24px; line-height: 1; color: var(--tech-blue); white-space: nowrap; flex-shrink: 0; }
.matrix-milestone-cell.is-lead .milestone-big { color: var(--accent); }
.milestone-unit { font-size: 12px; font-weight: 600; color: var(--ink-secondary); white-space: nowrap; flex-shrink: 0; }

.milestone-lead-tag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 6px;
  background-color: var(--accent);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.compare-bar-track { height: 7px; }
.compare-bar-fill { background-color: var(--tech-blue-mid); transition: width 260ms var(--ease-editorial); }
.compare-bar-fill.is-top { background-color: var(--accent); }

.summary-tags { display: flex; flex-wrap: wrap; gap: 6px; min-width: 0; }
.compare-tag {
  display: inline-flex;
  align-items: flex-start;
  gap: 4px;
  max-width: 100%;
  min-width: 0;
  padding: 3px 7px;
  border: 1px solid var(--tech-blue-border);
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.42;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.compare-tag svg { flex-shrink: 0; margin-top: 2px; }
.compare-tag span { min-width: 0; overflow-wrap: anywhere; word-break: break-word; }
.summary-empty { font-size: 11.5px; color: var(--ink-muted); }

.summary-prose {
  padding: 8px 10px;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-canvas);
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ink-secondary);
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
  word-break: break-word;
  white-space: pre-line;
}

.matrix-action-cell { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 8px; }
.matrix-action-cell .ed-btn { white-space: nowrap; flex-shrink: 0; }
.compare-footer { display: flex; align-items: center; justify-content: flex-end; gap: 8px; width: 100%; }

@media (max-width: 560px) {
  .compare-matrix { grid-template-columns: 88px repeat(var(--col-count, 2), minmax(0, 1fr)); }
  .compare-matrix.is-three-cols { min-width: 504px; }
  .matrix-label, .matrix-cell { padding: 11px 10px; }
}

@media (prefers-reduced-motion: reduce) {
  .matrix-icon-remove, .compare-bar-fill { transition: none; }
  .matrix-icon-remove:active { transform: none; }
}
</style>
