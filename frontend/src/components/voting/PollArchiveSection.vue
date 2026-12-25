<script setup>
import { computed } from 'vue'
import { Award } from 'lucide-vue-next'
import { formatMentorLabel, formatMilestoneCount } from '../../utils/format'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  poll: { type: Object, default: null },
  qualifiedCandidates: { type: Array, default: () => [] },
  isTeacher: { type: Boolean, default: false },
  quorumInfo: {
    type: Object,
    default: () => ({ pctText: '0.0', uniqueVoters: 0, totalStudents: 60 }),
  },
})

const emit = defineEmits(['select-candidate'])

const archivedWinners = computed(() => {
  const p = props.poll
  if (!p || String(p.poll_status || '').toUpperCase() !== 'ENDED') return []
  const quota = Math.max(1, Number(p.award_quota || 1))
  if (Array.isArray(p.elected_winners) && p.elected_winners.length > 0) {
    return p.elected_winners.slice(0, quota).map((w, idx) => {
      const rawVoteCount = w.vote_count !== null && w.vote_count !== undefined ? Number(w.vote_count) : null
      const rawVoteRank = w.vote_rank !== null && w.vote_rank !== undefined ? Number(w.vote_rank) : null
      const mentor = formatMentorLabel(w.mentor_name, '')
      return {
        ...w,
        candidate_id: Number(w.candidate_id),
        milestone_count: formatMilestoneCount(w.milestone_count),
        mentorLabel: mentor ? `指导导师：${mentor}` : (w.position_name || '荣誉班成员'),
        raw_vote_count: Number.isFinite(rawVoteCount) ? rawVoteCount : null,
        raw_vote_rank: Number.isFinite(rawVoteRank) ? rawVoteRank : null,
        rankText: String(idx + 1).padStart(2, '0'),
      }
    })
  }
  const sorted = [...(props.qualifiedCandidates || [])].sort((a, b) => {
    if (a.raw_vote_count != null && b.raw_vote_count != null && b.raw_vote_count !== a.raw_vote_count) {
      return b.raw_vote_count - a.raw_vote_count
    }
    if (a.raw_vote_rank != null && b.raw_vote_rank != null && a.raw_vote_rank !== b.raw_vote_rank) {
      return a.raw_vote_rank - b.raw_vote_rank
    }
    return a.candidate_id - b.candidate_id
  })
  const marked = sorted.filter((c) => c.is_within_quota)
  const list = marked.length > 0 ? marked : sorted.slice(0, quota)
  return list.slice(0, quota).map((c, idx) => {
    const mentor = formatMentorLabel(c.mentor_name, '')
    return {
      ...c,
      milestone_count: formatMilestoneCount(c.milestone_count),
      mentorLabel: mentor ? `指导导师：${mentor}` : (c.position_name || '荣誉班成员'),
      rankText: String(idx + 1).padStart(2, '0'),
    }
  })
})
</script>

<template>
  <section
    v-if="poll?.poll_status === 'ENDED' && archivedWinners.length > 0"
    class="archive-card clip-reveal"
    style="--i: 1"
    :aria-label="isTeacher ? '正式评选结果已归档' : '正式评选结果公示'"
  >
    <div class="archive-head">
      <div class="archive-title-group">
        <Award :size="17" class="text-brass" aria-hidden="true" />
        <h3 class="archive-title display-title">
          {{ isTeacher ? '正式评选结果已归档' : '正式评选结果公示' }}
        </h3>
        <StatusBadge tone="brass" :label="isTeacher ? '决议归档' : '结果公示'" size="sm" />
      </div>
      <div class="archive-summary mono-meta">
        <span>当选 {{ archivedWinners.length }} 人</span>
        <template v-if="isTeacher">
          <span class="archive-sep" aria-hidden="true">·</span>
          <span>参与率 {{ quorumInfo.pctText }}%</span>
          <span class="archive-sep" aria-hidden="true">·</span>
          <span>已投票 {{ quorumInfo.uniqueVoters }} / {{ quorumInfo.totalStudents }} 人</span>
        </template>
        <template v-else>
          <span class="archive-sep" aria-hidden="true">·</span>
          <span>经指导教师复核审定公示</span>
        </template>
      </div>
    </div>

    <div class="archive-winners-grid">
      <button
        v-for="winner in archivedWinners"
        :key="winner.candidate_id"
        type="button"
        class="archive-winner-cell"
        :aria-label="
          isTeacher && winner.raw_vote_count != null
            ? `第 ${winner.rankText} 名 ${winner.real_name}，得票 ${winner.raw_vote_count} 票，${winner.mentorLabel}，代表性实绩：${winner.milestone_count} 项，点击查看详情`
            : `入选名单 ${winner.rankText} ${winner.real_name}，${winner.mentorLabel}，代表性实绩：${winner.milestone_count} 项，点击查看详情`
        "
        @click="emit('select-candidate', winner.candidate_id)"
      >
        <span
          class="archive-rank display-num"
          :class="isTeacher && winner.rankText === '01' ? 'is-first' : isTeacher && winner.rankText === '02' ? 'is-second' : ''"
        >
          {{ winner.rankText }}
        </span>
        <div class="archive-person">
          <div class="archive-name-line">
            <strong class="archive-name" :title="winner.real_name">{{ winner.real_name }}</strong>
            <span v-if="winner.position_name" class="archive-role truncate" :title="winner.position_name">{{ winner.position_name }}</span>
          </div>
          <span class="archive-meta mono-meta truncate" :title="`${winner.mentorLabel} · 代表性实绩 ${winner.milestone_count} 项`">
            {{ winner.mentorLabel }} · 代表性实绩 {{ winner.milestone_count }} 项
          </span>
        </div>
        <div v-if="isTeacher && winner.raw_vote_count != null" class="archive-votes-box mono-meta tabular-nums">
          <strong class="archive-votes-num">{{ winner.raw_vote_count }}</strong>
          <span class="archive-votes-unit">票</span>
        </div>
      </button>
    </div>
  </section>
</template>

<style scoped>
.archive-card {
  background-color: var(--surface-card);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.archive-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 22px;
  border-bottom: 1px solid var(--border-default);
  background-color: var(--brass-soft);
  min-width: 0;
}

.archive-title-group { display: inline-flex; align-items: center; gap: 9px; min-width: 0; }
.archive-title { font-size: 16.5px; color: var(--ink-primary); }
.archive-summary { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; color: var(--ink-secondary); }
.archive-sep { color: var(--ink-muted); }

.archive-winners-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 1px;
  background-color: var(--border-default);
  min-width: 0;
}

.archive-winner-cell {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 22px;
  background-color: var(--surface-card);
  text-align: left;
  cursor: pointer;
  min-width: 0;
  transition: background-color 180ms var(--ease-editorial), color 180ms var(--ease-editorial);
}

.archive-winner-cell:hover,
.archive-winner-cell:focus-visible { background-color: var(--surface-hover); }
.archive-winner-cell:active { background-color: var(--bg-subtle); }
.archive-winner-cell:hover .archive-name,
.archive-winner-cell:focus-visible .archive-name { color: var(--accent); }

.archive-rank { font-size: 28px; line-height: 1; color: var(--brass); flex-shrink: 0; white-space: nowrap; }
.archive-rank.is-first { color: var(--accent); }
.archive-rank.is-second { color: var(--tech-blue); }

.archive-person { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.archive-name-line { display: flex; align-items: baseline; gap: 7px; flex-wrap: wrap; min-width: 0; }
.archive-name { font-family: var(--font-display); font-size: 16px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; transition: color 160ms var(--ease-editorial); }
.archive-role { font-size: 11.5px; color: var(--ink-secondary); padding: 0 6px; background-color: var(--bg-subtle); border: 1px solid var(--border-subtle); max-width: 100%; min-width: 0; }
.archive-meta { font-size: 12px; color: var(--ink-secondary); max-width: 100%; min-width: 0; }

.archive-votes-box {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  flex-shrink: 0;
  white-space: nowrap;
  padding: 3px 9px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
}
.archive-votes-num { font-size: 15px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; }
.archive-votes-unit { font-size: 11.5px; color: var(--ink-muted); white-space: nowrap; }

@media (prefers-reduced-motion: reduce) {
  .archive-winner-cell, .archive-name { transition: none; }
}
@media (max-width: 768px) {
  .archive-head, .archive-winner-cell { padding-left: 18px; padding-right: 18px; }
}
</style>
