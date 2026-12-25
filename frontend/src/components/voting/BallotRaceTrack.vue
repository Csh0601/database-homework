<script setup>
import { computed } from 'vue'
import { useCountUp, getCappedStaggerMs } from '../../composables/useMotion'
import { clampNumber, formatMentorLabel, formatMilestoneCount, formatPercent } from '../../utils/format'

const props = defineProps({
  poll: { type: Object, required: true },
  candidates: { type: Array, default: () => [] },
  pendingCount: { type: Number, default: 0 },
})
const emit = defineEmits(['select-candidate'])

const quota = computed(() => Math.max(1, Number(props.poll?.award_quota || 1)))
const totalVotes = computed(() => Number(props.poll?.total_votes_cast ?? 0))

const ranked = computed(() => {
  const list = (props.candidates || []).map((c) => ({
    ...c,
    candidate_id: Number(c.candidate_id),
    displayName: c.real_name || c.student_name || '未命名候选人',
    vote_count: Number(c.vote_count ?? 0),
    vote_rank: Number(c.vote_rank ?? 99),
    voted_by_me: Boolean(c.voted_by_me || c.has_voted),
    raw_quota: c.is_within_quota,
  }))
  list.sort((a, b) => (b.vote_count - a.vote_count) || (a.candidate_id - b.candidate_id))
  return list.map((c, idx) => ({
    ...c,
    rankText: String(idx + 1).padStart(2, '0'),
    inQuota: c.raw_quota !== undefined && c.raw_quota !== null
      ? (c.raw_quota === true || Number(c.raw_quota) === 1)
      : idx < quota.value,
  }))
})

const scaleMax = computed(() => Math.max(1, ...ranked.value.map((c) => c.vote_count)))
const leader = computed(() => ranked.value[0] || null)
const runnerUp = computed(() => ranked.value[1] || null)
const leaderMargin = computed(() => (!leader.value ? 0 : runnerUp.value ? leader.value.vote_count - runnerUp.value.vote_count : leader.value.vote_count))
const isTopTie = computed(() => Boolean(leader.value && runnerUp.value && leaderMargin.value === 0))

const cutoffCand = computed(() => (ranked.value.length ? ranked.value[Math.min(quota.value, ranked.value.length) - 1] : null))
const cutoffVotes = computed(() => cutoffCand.value?.vote_count ?? 0)
const cutoffPct = computed(() => (!ranked.value.length || !leader.value?.vote_count ? 0 : clampNumber((cutoffVotes.value / scaleMax.value) * 100, 0, 100)))
const cutoffAlignClass = computed(() => (cutoffPct.value < 16 ? 'is-left' : cutoffPct.value > 84 ? 'is-right' : 'is-center'))

const animCutoffVotes = useCountUp(() => cutoffVotes.value, { duration: 460 })
const animLeaderMargin = useCountUp(() => leaderMargin.value, { duration: 460 })
const animTotalVotes = useCountUp(() => totalVotes.value, { duration: 500 })

const firstOutCand = computed(() => ranked.value.find((c) => !c.inQuota) || null)
const firstOutVotes = computed(() => firstOutCand.value?.vote_count ?? 0)
const lastInQuotaIndex = computed(() => ranked.value.reduce((acc, c, idx) => (c.inQuota ? idx : acc), -1))

const trackRows = computed(() => ranked.value.map((c, idx) => {
  const pct = leader.value?.vote_count ? clampNumber((c.vote_count / scaleMax.value) * 100, 0, 100) : 0
  const sharePct = totalVotes.value > 0 ? clampNumber((c.vote_count / totalVotes.value) * 100, 0, 100) : 0
  const shareLabel = formatPercent(sharePct, 1)
  const tier = idx === 0 ? 'rank-1' : idx === 1 ? 'rank-2' : idx === 2 ? 'rank-3' : c.inQuota ? 'quota' : 'chase'
  let deltaLabel = ''
  let deltaTone = 'muted'
  if (idx === 0) {
    deltaTone = 'accent'
    deltaLabel = isTopTie.value ? '当前并列第一' : (runnerUp.value ? `领先 +${leaderMargin.value} 票` : `${c.vote_count} 票领先`)
  } else if (c.inQuota) {
    const margin = firstOutCand.value ? c.vote_count - firstOutVotes.value : null
    deltaLabel = margin !== null ? `领先线外 +${margin} 票` : '当前入围'
    deltaTone = idx === 1 ? 'tech' : (margin !== null && margin <= 1 ? 'brass' : 'jade')
  } else {
    const gap = Math.max(0, cutoffVotes.value - c.vote_count)
    deltaLabel = `差 ${gap} 票入围`
    deltaTone = gap <= 1 ? 'ink' : 'muted'
  }
  const mentor = formatMentorLabel(c.mentor_name, '')
  return {
    ...c,
    pct,
    sharePct,
    shareLabel,
    tier,
    deltaLabel,
    deltaTone,
    isLeader: idx === 0 && c.vote_count > 0,
    mentorLabel: mentor ? `指导导师：${mentor}` : (c.position_name || '班级成员'),
    milestoneLabel: `代表性实绩：${formatMilestoneCount(c.milestone_count)} 项`,
    valueInside: pct >= 34,
    isQuotaBoundary: idx === lastInQuotaIndex.value && idx < ranked.value.length - 1,
  }
}))
</script>

<template>
  <section v-if="trackRows.length > 0" class="race-panel clip-reveal" style="--i: 2" aria-label="候选人得票实时对比">
    <header class="race-telemetry mono-meta">
      <div class="race-telemetry-group">
        <span class="race-quota-chip">候选人得票实时对比</span>
        <span class="race-stat">前 <strong class="tabular-nums">{{ quota }}</strong> 名入围</span>
        <span class="race-sep" aria-hidden="true">·</span>
        <span class="race-stat">当前入围线 <strong class="is-brass tabular-nums">{{ animCutoffVotes }} 票</strong></span>
        <span class="race-sep" aria-hidden="true">·</span>
        <span class="race-stat is-accent">
          <template v-if="isTopTie">当前并列第一</template>
          <template v-else>第一名领先 <strong class="tabular-nums">+{{ animLeaderMargin }} 票</strong></template>
        </span>
      </div>
      <div class="race-telemetry-group">
        <span class="race-stat">已投 <strong class="tabular-nums">{{ animTotalVotes }}</strong> 票</span>
        <template v-if="pendingCount > 0">
          <span class="race-sep" aria-hidden="true">·</span>
          <span class="race-stat is-brass tabular-nums">{{ pendingCount }} 人待审核</span>
        </template>
      </div>
    </header>

    <div class="race-ruler-row mono-meta" aria-hidden="true">
      <span class="race-col-head">排名 / 候选人</span>
      <div class="race-ruler-lane">
        <span class="race-ruler-tick is-start">0</span>
        <span class="race-ruler-tick is-end tabular-nums">{{ scaleMax }}票</span>
        <div class="race-cutoff-cursor" :class="cutoffAlignClass" :style="{ left: `${cutoffPct}%` }">
          <span class="race-cutoff-tag tabular-nums">入围线 · {{ cutoffVotes }}票</span>
        </div>
      </div>
      <span class="race-col-head is-right">占比 / 距入围线</span>
    </div>

    <div class="race-body">
      <div class="race-guide-overlay" aria-hidden="true">
        <div></div>
        <div class="race-guide-lane"><span class="race-cutoff-line" :style="{ left: `${cutoffPct}%` }"></span></div>
        <div></div>
      </div>

      <button
        v-for="(row, idx) in trackRows"
        :key="row.candidate_id"
        type="button"
        class="race-row"
        :class="[`is-${row.tier}`, { 'is-boundary': row.isQuotaBoundary, 'is-leader': row.isLeader }]"
        :style="{
          '--row-delay': `${getCappedStaggerMs(idx, 36, 260)}ms`,
          '--bar-delay': `${60 + getCappedStaggerMs(idx, 46, 320)}ms`,
          '--val-delay': `${180 + getCappedStaggerMs(idx, 46, 320)}ms`,
        }"
        :aria-label="`第 ${row.rankText} 名 ${row.displayName}，${row.vote_count} 票，占比 ${row.shareLabel}，${row.mentorLabel}，${row.milestoneLabel}，${row.deltaLabel}，点击定位候选人卡片`"
        @click="emit('select-candidate', row.candidate_id)"
      >
        <span class="race-id">
          <span class="race-rank tabular-nums" :class="`is-${row.tier}`">{{ row.rankText }}</span>
          <span class="race-person">
            <span class="race-name-line">
              <span class="race-name truncate" :title="row.displayName">{{ row.displayName }}</span>
              <span
                v-if="row.isLeader"
                class="race-leader-chip"
                :title="isTopTie ? '当前并列第一领跑' : '当前第一名领跑'"
              >
                {{ isTopTie ? '并列领跑' : '领跑' }}
              </span>
              <span v-if="row.voted_by_me" class="race-voted-stamp">已投</span>
            </span>
            <span class="race-mentor mono-meta">
              <span class="race-mentor-text truncate" :title="row.mentorLabel">{{ row.mentorLabel }}</span>
              <span class="race-meta-sep" aria-hidden="true">·</span>
              <span class="race-milestone tabular-nums" :title="row.milestoneLabel">{{ row.milestoneLabel }}</span>
            </span>
          </span>
        </span>

        <span class="race-lane">
          <span class="race-bar-track">
            <span class="race-bar-fill" :class="`is-${row.tier}`" :style="{ width: `${row.pct}%` }">
              <span class="race-bar-surface" :class="`is-${row.tier}`" aria-hidden="true" />
              <span v-if="row.valueInside" class="race-bar-val is-inside tabular-nums">{{ row.vote_count }} 票</span>
            </span>
            <span v-if="!row.valueInside" class="race-bar-val is-outside tabular-nums" :style="{ left: `calc(${row.pct}% + 6px)` }">{{ row.vote_count }} 票</span>
          </span>
        </span>

        <span class="race-delta">
          <span class="race-share-pill tabular-nums" :class="`is-${row.deltaTone}`" :title="`占当前总票数 ${row.shareLabel}`">{{ row.shareLabel }}</span>
          <span class="race-delta-badge tabular-nums" :class="`is-${row.deltaTone}`" :title="row.deltaLabel">{{ row.deltaLabel }}</span>
        </span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.race-panel {
  --race-cols: 276px minmax(0, 1fr) 224px;
  --race-gap: 16px;
  --race-pad-x: 20px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-strong);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
}

.race-telemetry {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
  flex-wrap: wrap;
  padding: 10px var(--race-pad-x);
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  color: var(--ink-secondary);
}

.race-telemetry-group { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.race-quota-chip { padding: 2px 8px; background-color: var(--tech-blue); color: var(--stage-ink); font-size: 11.5px; font-weight: 700; letter-spacing: 0.02em; }
.race-stat strong { font-weight: 700; color: var(--ink-primary); }
.race-stat.is-accent, .race-stat strong.is-accent { color: var(--accent); }
.race-stat.is-brass, .race-stat strong.is-brass { color: var(--brass); }
.race-sep { color: var(--ink-muted); }

.race-ruler-row {
  display: grid;
  grid-template-columns: var(--race-cols);
  column-gap: var(--race-gap);
  align-items: end;
  padding: 10px var(--race-pad-x) 6px;
  border-bottom: 1px solid var(--border-default);
  font-size: 11.5px;
  color: var(--ink-muted);
}

.race-col-head.is-right { text-align: right; }
.race-ruler-lane { position: relative; height: 36px; border-bottom: 1px solid var(--border-default); }
.race-ruler-tick { position: absolute; bottom: 1px; font-size: 11.5px; line-height: 1.2; color: var(--ink-muted); z-index: 1; }
.race-ruler-tick.is-start { left: 0; }
.race-ruler-tick.is-end { right: 0; }
.race-cutoff-cursor { position: absolute; top: 0; bottom: -7px; z-index: 3; pointer-events: none; }
.race-cutoff-cursor::after { content: ''; position: absolute; left: 0; top: 20px; bottom: 0; width: 0; border-left: 1.5px solid var(--brass); transform: translateX(-0.75px); }
.race-cutoff-tag { position: relative; z-index: 1; display: inline-block; padding: 2px 7px; background-color: var(--brass); color: var(--ink-on-brand); font-size: 11.5px; font-weight: 600; line-height: 1.25; white-space: nowrap; }
.race-cutoff-cursor.is-center .race-cutoff-tag { transform: translateX(-50%); }
.race-cutoff-cursor.is-left .race-cutoff-tag { transform: translateX(0); }
.race-cutoff-cursor.is-right .race-cutoff-tag { transform: translateX(-100%); }

.race-body { position: relative; display: flex; flex-direction: column; }
.race-guide-overlay { position: absolute; inset: 0; display: grid; grid-template-columns: var(--race-cols); column-gap: var(--race-gap); padding: 0 var(--race-pad-x); pointer-events: none; z-index: 2; }
.race-guide-lane { position: relative; height: 100%; }
.race-cutoff-line { position: absolute; top: 0; bottom: 0; width: 0; border-left: 1.5px dashed rgba(138, 106, 47, 0.72); transform: translateX(-0.75px); }

@keyframes raceRowReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 6px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.race-row {
  position: relative;
  display: grid;
  grid-template-columns: var(--race-cols);
  column-gap: var(--race-gap);
  align-items: center;
  width: 100%;
  padding: 11px var(--race-pad-x);
  text-align: left;
  cursor: pointer;
  border-bottom: 1px solid var(--border-subtle);
  background-color: transparent;
  --row-edge-color: rgba(122, 12, 53, 0.34);
  --row-rail-color: var(--accent);
  animation: raceRowReveal 280ms var(--ease-out-expo) var(--row-delay, 0ms) both;
  transition:
    transform 190ms var(--ease-out-expo),
    background-color 160ms var(--ease-editorial),
    box-shadow 200ms var(--ease-out-expo);
}

.race-row::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--row-rail-color) 0%, rgba(255, 255, 255, 0) 86%);
  opacity: 0;
  transform: scaleX(0.28);
  transform-origin: left center;
  pointer-events: none;
  transition: opacity 180ms var(--ease-editorial), transform 240ms var(--ease-out-expo);
}

.race-row.is-rank-1 {
  --row-edge-color: rgba(122, 12, 53, 0.38);
  --row-rail-color: var(--accent);
}
.race-row.is-rank-2 {
  --row-edge-color: rgba(24, 47, 83, 0.32);
  --row-rail-color: var(--tech-blue);
}
.race-row.is-rank-3 {
  --row-edge-color: rgba(138, 106, 47, 0.42);
  --row-rail-color: var(--brass);
}
.race-row.is-quota {
  --row-edge-color: rgba(31, 106, 88, 0.34);
  --row-rail-color: var(--jade);
}
.race-row.is-chase {
  --row-edge-color: rgba(138, 106, 47, 0.32);
  --row-rail-color: var(--brass);
}

.race-row.is-leader {
  background: linear-gradient(90deg, rgba(138, 106, 47, 0.05) 0%, rgba(122, 12, 53, 0.02) 48%, transparent 100%);
}

.race-row:last-child { border-bottom: none; }
.race-row.is-boundary { border-bottom: 1.5px dashed rgba(138, 106, 47, 0.52); }
.race-row:hover, .race-row:focus-visible {
  z-index: 3;
  background: var(--surface-hover);
  transform: translate3d(0, -1px, 0);
  box-shadow:
    inset 0 0 0 1px var(--row-edge-color),
    0 6px 14px -6px rgba(18, 33, 56, 0.12);
}
.race-row:hover::before, .race-row:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}
.race-row:active {
  background: var(--bg-subtle);
  transform: translate3d(0, 0, 0);
}
.race-row.is-rank-1:hover, .race-row.is-rank-1:focus-visible { background: linear-gradient(90deg, rgba(138, 106, 47, 0.09) 0%, var(--accent-soft) 52%, rgba(246, 239, 242, 0.72) 100%); }
.race-row.is-rank-2:hover, .race-row.is-rank-2:focus-visible { background: var(--tech-blue-soft); }
.race-row.is-rank-3:hover, .race-row.is-rank-3:focus-visible { background: var(--brass-soft); }
.race-row.is-quota:hover, .race-row.is-quota:focus-visible { background: var(--jade-soft); }
.race-row:focus-visible { outline: 2px solid var(--row-rail-color); outline-offset: -2px; }

.race-id { display: flex; align-items: center; gap: 10px; min-width: 0; }
.race-rank {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 700;
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  transition:
    transform 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial);
}
.race-rank.is-rank-1 {
  color: var(--accent);
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--brass-soft) 100%);
  border: 1px solid rgba(138, 106, 47, 0.36);
  box-shadow: var(--shadow-inset-top);
}
.race-rank.is-rank-2 { color: var(--tech-blue); }
.race-rank.is-rank-3 { color: var(--brass); }
.race-rank.is-quota { color: var(--jade); }
.race-rank.is-chase { color: var(--ink-muted); }

.race-person { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.race-name-line { display: flex; align-items: center; gap: 6px; min-width: 0; }
.race-name { font-size: 13.5px; font-weight: 600; color: var(--ink-primary); transition: color 160ms var(--ease-editorial); }
.race-row:hover .race-name, .race-row:focus-visible .race-name { color: var(--accent); }
.race-row.is-rank-2:hover .race-name, .race-row.is-rank-2:focus-visible .race-name { color: var(--tech-blue); }
.race-row.is-rank-3:hover .race-name, .race-row.is-rank-3:focus-visible .race-name { color: var(--brass); }
.race-row.is-quota:hover .race-name, .race-row.is-quota:focus-visible .race-name { color: var(--jade); }

.race-leader-chip {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.45;
  letter-spacing: 0.02em;
  color: var(--brass);
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--brass-soft) 100%);
  border: 1px solid rgba(138, 106, 47, 0.36);
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.race-row.is-rank-1:hover .race-leader-chip,
.race-row.is-rank-1:focus-visible .race-leader-chip {
  background: var(--brass);
  border-color: var(--brass);
  color: var(--ink-on-brand);
}

.race-voted-stamp { flex-shrink: 0; white-space: nowrap; padding: 0 5px; font-size: 11.5px; font-weight: 600; line-height: 1.45; color: var(--jade); background-color: var(--jade-soft); border: 1px solid var(--jade-border); }
.race-mentor { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; min-width: 0; font-size: 11.5px; color: var(--ink-muted); line-height: 1.35; }
.race-mentor-text { min-width: 0; max-width: 100%; }
.race-meta-sep { color: var(--ink-muted); flex-shrink: 0; }
.race-milestone { color: var(--tech-blue); font-weight: 600; white-space: nowrap; flex-shrink: 0; }

.race-lane { display: block; min-width: 0; }
.race-bar-track {
  position: relative;
  display: block;
  width: 100%;
  height: 24px;
  background-color: var(--bg-subtle);
  box-shadow: inset 0 0 0 1px var(--tech-blue-border);
  overflow: hidden;
  transition: box-shadow 180ms var(--ease-editorial);
}

.race-row:hover .race-bar-track,
.race-row:focus-visible .race-bar-track {
  box-shadow: inset 0 0 0 1px rgba(24, 47, 83, 0.32);
}

.race-bar-fill {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  height: 100%;
  min-width: 0;
  transition: width 460ms var(--ease-editorial);
}

@keyframes raceBarLaunch {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

@keyframes raceValFade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.race-bar-surface {
  position: absolute;
  inset: 0;
  border-radius: 0 2px 2px 0;
  transform-origin: left center;
  overflow: hidden;
  animation: raceBarLaunch 560ms var(--ease-out-expo) var(--bar-delay, 60ms) both;
  transition:
    filter 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.race-bar-surface.is-rank-1 {
  background: linear-gradient(90deg, #5C0827 0%, var(--accent) 56%, #9B284E 100%);
  box-shadow: inset 0 1px 0 rgba(207, 175, 112, 0.48);
}

.race-bar-surface.is-rank-2 {
  background: linear-gradient(90deg, #11223B 0%, var(--tech-blue) 58%, #315688 100%);
}

.race-bar-surface.is-rank-3 {
  background: linear-gradient(90deg, #6E5322 0%, var(--brass) 58%, #B08D4B 100%);
}

.race-bar-surface.is-quota {
  background: linear-gradient(90deg, #165143 0%, var(--jade) 58%, #2D836E 100%);
}

.race-bar-surface.is-chase {
  background: linear-gradient(90deg, #526072 0%, #6D7C90 100%);
}

.race-row:hover .race-bar-surface,
.race-row:focus-visible .race-bar-surface {
  filter: brightness(1.06);
}

.race-row:hover .race-bar-surface.is-rank-1,
.race-row:focus-visible .race-bar-surface.is-rank-1 {
  box-shadow:
    inset 0 1px 0 rgba(207, 175, 112, 0.62),
    0 2px 8px -2px rgba(122, 12, 53, 0.24);
}

.race-bar-val {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  z-index: 3;
  animation: raceValFade 280ms var(--ease-out-expo) var(--val-delay, 180ms) both;
  transition:
    color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.race-bar-val.is-inside {
  position: relative;
  padding: 0 7px;
  margin-right: 2px;
  color: var(--ink-on-brand);
  text-shadow: 0 1px 2px rgba(18, 28, 45, 0.28);
  transform-origin: right center;
}

.race-bar-val.is-outside {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  transform-origin: left center;
  padding: 0 5px;
  color: var(--ink-primary);
  background-color: var(--bg-subtle);
}

.race-row:hover .race-bar-val.is-inside,
.race-row:focus-visible .race-bar-val.is-inside {
  transform: scale(1.04);
}

.race-row:hover .race-bar-val.is-outside,
.race-row:focus-visible .race-bar-val.is-outside {
  color: var(--accent);
  background-color: var(--surface-card);
  transform: translateY(-50%) scale(1.04);
}

.race-row.is-rank-2:hover .race-bar-val.is-outside,
.race-row.is-rank-2:focus-visible .race-bar-val.is-outside {
  color: var(--tech-blue);
}

.race-row.is-rank-3:hover .race-bar-val.is-outside,
.race-row.is-rank-3:focus-visible .race-bar-val.is-outside {
  color: var(--brass);
}

.race-row.is-quota:hover .race-bar-val.is-outside,
.race-row.is-quota:focus-visible .race-bar-val.is-outside {
  color: var(--jade);
}

.race-delta {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-wrap: wrap;
  min-width: 0;
}

.race-share-pill {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  padding: 2px 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.35;
  white-space: nowrap;
  color: var(--ink-secondary);
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
  transition:
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.race-row:hover .race-share-pill.is-accent,
.race-row:focus-visible .race-share-pill.is-accent {
  color: var(--accent);
  background-color: var(--surface-card);
  border-color: var(--accent-border);
  transform: translateY(-0.5px);
}

.race-row:hover .race-share-pill.is-tech,
.race-row:focus-visible .race-share-pill.is-tech {
  color: var(--tech-blue);
  background-color: var(--surface-card);
  border-color: var(--tech-blue-border);
  transform: translateY(-0.5px);
}

.race-row:hover .race-share-pill.is-brass,
.race-row:focus-visible .race-share-pill.is-brass {
  color: var(--brass);
  background-color: var(--surface-card);
  border-color: var(--brass-border);
  transform: translateY(-0.5px);
}

.race-row:hover .race-share-pill.is-jade,
.race-row:focus-visible .race-share-pill.is-jade {
  color: var(--jade);
  background-color: var(--surface-card);
  border-color: var(--jade-border);
  transform: translateY(-0.5px);
}

.race-row:hover .race-share-pill.is-ink,
.race-row:focus-visible .race-share-pill.is-ink,
.race-row:hover .race-share-pill.is-muted,
.race-row:focus-visible .race-share-pill.is-muted {
  color: var(--ink-primary);
  background-color: var(--surface-card);
  border-color: var(--border-strong);
  transform: translateY(-0.5px);
}

.race-delta-badge {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  padding: 2px 8px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.35;
  white-space: nowrap;
  border: 1px solid transparent;
  transition:
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    transform 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.race-delta-badge.is-accent { color: var(--accent); background-color: var(--accent-soft); border-color: var(--accent-border); }
.race-delta-badge.is-tech { color: var(--tech-blue); background-color: var(--tech-blue-soft); border-color: var(--tech-blue-border); }
.race-delta-badge.is-brass { color: var(--brass); background-color: var(--brass-soft); border-color: var(--brass-border); }
.race-delta-badge.is-jade { color: var(--jade); background-color: var(--jade-soft); border-color: var(--jade-border); }
.race-delta-badge.is-ink { color: var(--ink-primary); background-color: var(--bg-subtle); border-color: var(--border-default); }
.race-delta-badge.is-muted { color: var(--ink-muted); background-color: var(--bg-canvas); border-color: var(--border-default); }

.race-row:hover .race-delta-badge,
.race-row:focus-visible .race-delta-badge {
  transform: translateY(-0.5px);
  box-shadow: var(--shadow-xs);
}

.race-row:hover .race-delta-badge.is-accent, .race-row:focus-visible .race-delta-badge.is-accent { background-color: var(--accent); color: var(--ink-on-brand); border-color: var(--accent); }
.race-row:hover .race-delta-badge.is-tech, .race-row:focus-visible .race-delta-badge.is-tech { background-color: var(--tech-blue); color: var(--ink-on-brand); border-color: var(--tech-blue); }
.race-row:hover .race-delta-badge.is-brass, .race-row:focus-visible .race-delta-badge.is-brass { background-color: var(--brass); color: var(--ink-on-brand); border-color: var(--brass); }
.race-row:hover .race-delta-badge.is-jade, .race-row:focus-visible .race-delta-badge.is-jade { background-color: var(--jade); color: var(--ink-on-brand); border-color: var(--jade); }
.race-row:hover .race-delta-badge.is-ink, .race-row:focus-visible .race-delta-badge.is-ink { background-color: var(--ink-primary); color: var(--stage-ink); border-color: var(--ink-primary); }
.race-row:hover .race-delta-badge.is-muted, .race-row:focus-visible .race-delta-badge.is-muted { color: var(--ink-primary); background-color: var(--bg-subtle); border-color: var(--border-strong); }

@media (max-width: 900px) {
  .race-panel { --race-cols: 212px minmax(0, 1fr) 182px; --race-gap: 12px; --race-pad-x: 16px; }
}
@media (max-width: 640px) {
  .race-panel { --race-cols: 136px minmax(0, 1fr) 108px; --race-gap: 8px; --race-pad-x: 10px; }
  .race-telemetry { padding: 8px 10px; font-size: 11.5px; }
  .race-col-head { font-size: 11.5px; }
  .race-row { padding: 9px 10px; }
  .race-id { gap: 5px; }
  .race-rank { font-size: 12px; width: 20px; height: 20px; }
  .race-name { font-size: 12.5px; }
  .race-leader-chip { padding: 0 4px; font-size: 11.5px; }
  .race-mentor { font-size: 11.5px; }
  .race-meta-sep { display: none; }
  .race-voted-stamp { padding: 0 4px; font-size: 11.5px; }
  .race-bar-track { height: 20px; }
  .race-bar-fill { justify-content: flex-start; }
  .race-bar-val { font-size: 11.5px; }
  .race-bar-val.is-inside { padding: 0 4px 0 5px; margin-right: 0; transform-origin: left center; }
  .race-delta { flex-direction: column; align-items: flex-end; gap: 3px; }
  .race-share-pill { padding: 1px 5px; font-size: 11.5px; }
  .race-delta-badge { padding: 1px 6px; font-size: 11.5px; }
}
@media (prefers-reduced-motion: reduce) {
  .race-bar-fill,
  .race-bar-surface,
  .race-bar-track,
  .race-row,
  .race-row::before,
  .race-rank,
  .race-bar-val,
  .race-share-pill,
  .race-delta-badge,
  .race-leader-chip,
  .race-name {
    transition-duration: 0.01ms !important;
  }

  .race-row,
  .race-bar-surface,
  .race-bar-val {
    animation: none !important;
    opacity: 1 !important;
    transform: none !important;
  }

  .race-row:hover,
  .race-row:focus-visible,
  .race-row:active,
  .race-row:hover .race-bar-val.is-inside,
  .race-row:focus-visible .race-bar-val.is-inside,
  .race-row:hover .race-share-pill,
  .race-row:focus-visible .race-share-pill,
  .race-row:hover .race-delta-badge,
  .race-row:focus-visible .race-delta-badge {
    transform: none;
  }

  .race-row:hover .race-bar-val.is-outside,
  .race-row:focus-visible .race-bar-val.is-outside {
    transform: translateY(-50%);
  }
}
</style>
