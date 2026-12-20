<script setup>
import { computed } from 'vue'
import { Check, Sparkles, Award } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import { useValuePulse } from '../../composables/useMotion'
import { clampNumber, formatMentorLabel, formatMilestoneCount, formatPercent } from '../../utils/format'

const props = defineProps({
  candidate: { type: Object, required: true },
  sequenceIndex: { type: Number, default: 0 },
  showBackendTally: { type: Boolean, default: false },
  maxVotes: { type: Number, default: 1 },
  totalVotes: { type: Number, default: 0 },
  canVote: { type: Boolean, default: false },
  isVoting: { type: Boolean, default: false },
  remainingVotes: { type: Number, default: 0 },
  busy: { type: Boolean, default: false },
})

const emit = defineEmits(['vote'])

const rankNum = computed(() => Number(props.candidate.vote_rank || 99))
const rankLabel = computed(() => String(rankNum.value).padStart(2, '0'))
const sequenceLabel = computed(() => String(props.sequenceIndex + 1).padStart(2, '0'))
const rankToneClass = computed(() => {
  if (!props.showBackendTally) return 'is-neutral'
  return rankNum.value === 1
    ? 'is-rank-1'
    : rankNum.value === 2
      ? 'is-rank-2'
      : rankNum.value === 3
        ? 'is-rank-3'
        : 'is-rank-other'
})

const barWidth = computed(() => {
  const count = Number(props.candidate.vote_count || 0)
  if (count <= 0) return '0%'
  return `${clampNumber(Math.round((count / Math.max(1, props.maxVotes)) * 100), 6, 100)}%`
})

const voteShareText = computed(() => {
  const total = Number(props.totalVotes || 0)
  return total > 0 ? formatPercent((Number(props.candidate.vote_count || 0) / total) * 100, 0) : '0%'
})

const barFillClass = computed(() => {
  if (props.candidate.voted_by_me) return 'is-voted'
  if (rankNum.value === 1) return 'is-rank-1'
  if (rankNum.value === 2) return 'is-rank-2'
  if (rankNum.value === 3) return 'is-rank-3'
  return ''
})

const honorTagList = computed(() => {
  const raw = props.candidate.honor_tag_list
  if (Array.isArray(raw) && raw.length) return raw.slice(0, 3)
  return String(props.candidate.honor_tags || props.candidate.honorSummary || '')
    .replace(/[，、·]/g, ',')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 3)
})

const topComment = computed(() => (props.candidate.recentComments || [])[0] || '')
const mentorName = computed(() => formatMentorLabel(props.candidate.mentor_name, ''))
const milestoneCount = computed(() => formatMilestoneCount(props.candidate.milestone_count))
const voteCountPulsing = useValuePulse(() => Number(props.candidate.vote_count || 0), 380)
const votedStampPulsing = useValuePulse(() => Boolean(props.candidate.voted_by_me), 420)
</script>

<template>
  <article class="cand-cell" :class="[rankToneClass, { 'is-voted': candidate.voted_by_me }]">
    <header class="cand-head">
      <div class="cand-rank-block">
        <span v-if="showBackendTally" class="cand-rank display-num" :class="rankToneClass">{{ rankLabel }}</span>
        <span v-else class="cand-seq-badge mono-meta">候选 #{{ sequenceLabel }}</span>
        <div class="cand-identity">
          <div class="cand-name-row">
            <h3 class="cand-name" :title="candidate.real_name">{{ candidate.real_name }}</h3>
            <span v-if="candidate.position_name" class="cand-position truncate" :title="candidate.position_name">{{ candidate.position_name }}</span>
          </div>
          <div class="cand-sub-row mono-meta">
            <span v-if="candidate.student_no" class="cand-student-no tabular-nums" :title="candidate.student_no">{{ candidate.student_no }}</span>
            <span v-if="mentorName" class="cand-mentor" :title="`指导导师：${mentorName}`">
              <span class="cand-mentor-label">指导导师：</span>
              <span class="cand-mentor-name">{{ mentorName }}</span>
            </span>
          </div>
        </div>
      </div>
      <StatusBadge v-if="showBackendTally && candidate.is_within_quota" class="cand-status-badge" tone="jade" label="拟入围" size="sm" />
      <StatusBadge
        v-else-if="candidate.voted_by_me"
        class="cand-status-badge cand-voted-seal"
        :class="{ 'is-stamp-settle': votedStampPulsing }"
        tone="jade"
        label="已支持"
        size="sm"
      />
    </header>

    <div class="cand-merit-strip">
      <span class="cand-milestone-chip mono-meta tabular-nums">
        <Sparkles :size="12" aria-hidden="true" />
        <span>代表性实绩</span>
        <strong class="cand-milestone-count">{{ milestoneCount }}</strong>
        <span>项</span>
      </span>
      <div v-if="honorTagList.length" class="cand-honor-tags" aria-label="代表荣誉与实绩标签">
        <span v-for="tag in honorTagList" :key="tag" class="cand-honor-pill" :title="tag">
          <Award :size="10" aria-hidden="true" />
          <span class="truncate" :title="tag">{{ tag }}</span>
        </span>
      </div>
    </div>

    <div class="cand-body">
      <p class="cand-statement" :title="candidate.achievement_statement || undefined">{{ candidate.achievement_statement }}</p>
      <p v-if="showBackendTally && topComment" class="cand-quote truncate" :title="`匿名评议：${topComment}`">“{{ topComment }}”</p>
    </div>

    <footer class="cand-foot">
      <div v-if="showBackendTally" class="cand-meter">
        <div class="cand-meter-meta mono-meta">
          <strong class="cand-votes tabular-nums" :class="{ 'num-pulse': voteCountPulsing }">{{ candidate.vote_count }} 票</strong>
          <span class="cand-share tabular-nums">{{ voteShareText }}</span>
        </div>
        <div class="ed-bar-track cand-bar-track">
          <div class="ed-bar-fill" :class="barFillClass" :style="{ width: barWidth }"></div>
        </div>
      </div>
      <div v-else class="cand-voter-note mono-meta">
        <span v-if="candidate.voted_by_me" class="voter-note-done">已投出本人选票</span>
        <span v-else-if="isVoting">无记名保密计票</span>
        <span v-else>投票已截止归档</span>
      </div>

      <div v-if="canVote && isVoting" class="cand-action">
        <button
          v-if="candidate.voted_by_me"
          type="button"
          class="ed-btn ed-btn--sm cand-btn-voted"
          :class="{ 'is-stamp-settle': votedStampPulsing }"
          :aria-label="`已投给 ${candidate.real_name}`"
          disabled
        >
          <Check :size="13" aria-hidden="true" />
          <span>已投票</span>
        </button>

        <button
          v-else-if="remainingVotes <= 0"
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm cand-btn-exhausted"
          :aria-label="`${candidate.real_name}，本轮选票已用完`"
          disabled
        >
          <span>选票已用完</span>
        </button>

        <button
          v-else
          type="button"
          class="ed-btn ed-btn--accent ed-btn--sm cand-vote-btn"
          :aria-label="`投一票给 ${candidate.real_name}`"
          :disabled="busy"
          @click="emit('vote', candidate)"
        >
          <span>投一票</span>
        </button>
      </div>
    </footer>
  </article>
</template>

<style scoped>
.cand-cell {
  position: relative;
  background-color: var(--bg-elevated);
  padding: 20px 22px 18px;
  display: flex;
  flex-direction: column;
  gap: 13px;
  min-width: 0;
  --cand-rail-color: var(--tech-blue);
  transition: background-color 180ms var(--ease-editorial), box-shadow 220ms var(--ease-editorial);
}

.cand-cell::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background-color: var(--cand-rail-color);
  transform: scaleX(0);
  transform-origin: left center;
  pointer-events: none;
  transition: transform 220ms var(--ease-editorial), background-color 180ms var(--ease-editorial), box-shadow 220ms var(--ease-editorial);
}

.cand-cell.is-rank-1 { --cand-rail-color: var(--accent); }
.cand-cell.is-rank-2 { --cand-rail-color: var(--tech-blue); }
.cand-cell.is-rank-3 { --cand-rail-color: var(--brass); }
.cand-cell.is-rank-other,
.cand-cell.is-neutral { --cand-rail-color: var(--tech-blue); }
.cand-cell:hover,
.cand-cell:focus-within { background-color: var(--bg-canvas); }
.cand-cell:hover::before,
.cand-cell:focus-within::before { transform: scaleX(1); }
.cand-cell.is-voted {
  background-color: rgba(237, 245, 242, 0.42);
  background-image: linear-gradient(
    180deg,
    rgba(31, 106, 88, 0.085) 0%,
    rgba(237, 245, 242, 0.32) 38%,
    rgba(237, 245, 242, 0.12) 100%
  );
  box-shadow: inset 0 1px 0 rgba(107, 179, 160, 0.28);
}
.cand-cell.is-voted::before {
  background: linear-gradient(90deg, var(--jade) 0%, #2C8770 46%, var(--jade-bright) 74%, var(--jade) 100%);
  box-shadow: 0 1px 8px rgba(31, 106, 88, 0.28);
  transform: scaleX(1);
}
.cand-cell.is-voted:hover::before,
.cand-cell.is-voted:focus-within::before {
  box-shadow: 0 2px 10px rgba(31, 106, 88, 0.36);
}
.cand-cell.is-voted .cand-merit-strip {
  border-color: var(--jade-border);
  border-left-color: var(--jade);
  background-color: rgba(255, 255, 255, 0.78);
}

.cand-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.cand-rank-block { display: flex; align-items: flex-start; gap: 12px; min-width: 0; }
.cand-rank {
  font-size: 36px;
  line-height: 0.92;
  letter-spacing: -0.04em;
  flex-shrink: 0;
  transition: color 160ms var(--ease-snap), transform 160ms var(--ease-expo);
}
.cand-rank.is-rank-1 { color: var(--accent); }
.cand-rank.is-rank-2 { color: var(--tech-blue); }
.cand-rank.is-rank-3 { color: var(--brass); }
.cand-rank.is-rank-other { color: var(--ink-muted); }

.cand-seq-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 26px;
  padding: 0 8px;
  margin-top: 2px;
  border: 1px solid var(--border-brand-navy);
  background-color: var(--bg-canvas);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  white-space: nowrap;
  flex-shrink: 0;
}

.cand-cell:hover .cand-rank,
.cand-cell:focus-within .cand-rank { transform: translateY(-1px); }
.cand-cell:hover .cand-rank.is-rank-1,
.cand-cell:focus-within .cand-rank.is-rank-1 { color: var(--accent-hover); }
.cand-cell:hover .cand-rank.is-rank-2,
.cand-cell:focus-within .cand-rank.is-rank-2 { color: var(--tech-blue-hover); }
.cand-cell:hover .cand-rank.is-rank-3,
.cand-cell:focus-within .cand-rank.is-rank-3 { color: #6E5322; }
.cand-cell:hover .cand-rank.is-rank-other,
.cand-cell:focus-within .cand-rank.is-rank-other { color: var(--ink-primary); }

.cand-status-badge { flex-shrink: 0; white-space: nowrap; }
.cand-identity { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.cand-name-row { display: flex; align-items: baseline; gap: 7px; flex-wrap: wrap; min-width: 0; }
.cand-name { font-family: var(--font-display); font-size: 17px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.cand-position { font-size: 11.5px; font-weight: 600; color: var(--ink-secondary); padding: 1px 6px; background-color: var(--bg-subtle); border: 1px solid var(--border-subtle); max-width: 100%; min-width: 0; }
.cand-sub-row { display: flex; align-items: center; gap: 5px 8px; flex-wrap: wrap; color: var(--ink-secondary); min-width: 0; }
.cand-student-no { font-size: 11.5px; color: var(--ink-muted); letter-spacing: 0.02em; white-space: nowrap; flex-shrink: 0; }
.cand-mentor { display: inline-flex; align-items: baseline; font-size: 11.5px; line-height: 1.4; white-space: nowrap; flex-shrink: 0; }
.cand-mentor-label { color: var(--ink-muted); font-weight: 500; white-space: nowrap; flex-shrink: 0; }
.cand-mentor-name { color: var(--ink-primary); font-weight: 600; white-space: nowrap; flex-shrink: 0; }

.cand-merit-strip {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 9px 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  border-left: 2px solid var(--tech-blue);
  min-width: 0;
}

.cand-milestone-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  align-self: flex-start;
  color: var(--tech-blue);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  flex-shrink: 0;
}
.cand-milestone-chip svg { flex-shrink: 0; }

.cand-milestone-count { font-size: 14px; font-weight: 700; color: var(--accent); white-space: nowrap; flex-shrink: 0; }

.cand-honor-tags { display: flex; flex-wrap: wrap; gap: 5px; min-width: 0; }
.cand-honor-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
  padding: 2px 7px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 500;
  line-height: 1.35;
}
.cand-honor-pill svg { color: var(--brass); flex-shrink: 0; }

.cand-body { flex: 1; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.cand-statement {
  font-size: 13px;
  line-height: 1.62;
  color: var(--ink-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: break-word;
}
.cand-quote { padding: 4px 10px; border-left: 2px solid var(--accent); background-color: var(--accent-soft); font-size: 12px; color: var(--ink-secondary); }

.cand-foot {
  padding-top: 13px;
  border-top: 1px solid var(--border-default);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.cand-meter { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.cand-meter-meta { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.cand-votes { font-size: 13px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.cand-share { font-size: 12px; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.cand-bar-track { height: 7px; }
.cand-bar-track .ed-bar-fill.is-rank-1 { background-color: var(--accent); }
.cand-bar-track .ed-bar-fill.is-rank-2 { background-color: var(--tech-blue); }
.cand-bar-track .ed-bar-fill.is-rank-3 { background-color: var(--brass); }
.cand-bar-track .ed-bar-fill.is-voted { background-color: var(--jade); }

.cand-voter-note { font-size: 12px; color: var(--ink-muted); min-width: 0; white-space: nowrap; flex-shrink: 0; }
.voter-note-done { color: var(--jade); font-weight: 600; white-space: nowrap; }
.cand-action { flex-shrink: 0; white-space: nowrap; }
.cand-action .ed-btn,
.cand-vote-btn,
.cand-btn-voted,
.cand-btn-exhausted {
  white-space: nowrap;
  flex-shrink: 0;
}

.cand-vote-btn {
  transition: background-color 120ms var(--ease-snap), color 120ms var(--ease-snap), border-color 120ms var(--ease-snap), transform 90ms var(--ease-snap);
}
.cand-vote-btn.ed-btn--accent:hover:not(:disabled) { transform: translateY(-1px); }
.cand-vote-btn:active:not(:disabled) { transform: translateY(1px) scale(0.97); transition-duration: 60ms; }
.cand-cell :focus-visible,
.cand-vote-btn.ed-btn--accent:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.cand-btn-voted {
  background-color: var(--jade-soft);
  color: var(--jade);
  border: 1px solid var(--jade);
  box-shadow: inset 0 0 0 1px rgba(31, 106, 88, 0.16), 0 1px 3px rgba(31, 106, 88, 0.1);
  font-weight: 700;
  letter-spacing: 0.04em;
  opacity: 0.98;
}
.cand-voted-seal {
  box-shadow: inset 0 0 0 1px rgba(31, 106, 88, 0.14);
}
.cand-btn-exhausted { color: var(--ink-muted); border-color: var(--border-default); background-color: var(--bg-canvas); cursor: not-allowed; }

@keyframes stampSettle {
  0% {
    opacity: 0.72;
    transform: scale(1.06);
  }
  100% {
    opacity: 1;
    transform: scale(1);
  }
}

.is-stamp-settle {
  animation: stampSettle 320ms var(--ease-editorial) both;
}

@media (max-width: 640px) {
  .cand-cell { padding: 16px; }
  .cand-rank { font-size: 30px; }
}
@media (prefers-reduced-motion: reduce) {
  .cand-cell, .cand-cell::before, .cand-rank, .cand-vote-btn { transition: none; }
  .cand-cell:hover .cand-rank, .cand-cell:focus-within .cand-rank, .cand-vote-btn.ed-btn--accent:hover:not(:disabled), .cand-vote-btn:active:not(:disabled) { transform: none; }
  .is-stamp-settle { animation: none; }
}
</style>
