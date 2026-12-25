<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { ArrowUpRight, UserRound, Sparkles, Clock, ChevronDown, ChevronUp } from 'lucide-vue-next'
import { formatDateTime, formatMoneyCompact, formatNumber, formatPercent } from '../../utils/format'
import { prefersReducedMotion } from '../../composables/useMotion'
import VernierRule from '../ui/VernierRule.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'

const PAGE_STEP = 12

const props = defineProps({
  events: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  activeMonth: { type: String, default: '' },
  hasFilter: { type: Boolean, default: false },
  searchQuery: { type: String, default: '' },
  canInspectAnyStudent: { type: Boolean, default: false },
  isStudent: { type: Boolean, default: false },
  myStudentId: { type: [Number, String], default: null },
})
const emit = defineEmits(['select-student', 'navigate', 'reset-filters'])

const feedRef = ref(null)
const visibleLimit = ref(PAGE_STEP)

const isStudentViewer = computed(() => Boolean(props.isStudent) || !props.canInspectAnyStudent)
const trimmedSearchQuery = computed(() => String(props.searchQuery || '').trim())

const navLabels = computed(() => ({
  dashboard: '前往首页总览',
  activities: '前往班级活动',
  finance: isStudentViewer.value ? '前往班费申请' : '前往班费管理',
  notices: '前往班级通知',
  leaves: '前往请假模块',
  voting: '前往民主评优',
  announcements: '前往公告栏',
}))

const trackMap = computed(() => ({
  ACTIVITY: { tone: 'accent', bar: 'is-accent', nav: 'activities', label: '第二课堂活动' },
  ANNOUNCEMENT: { tone: 'ink', bar: 'is-tech', nav: 'announcements', label: '章程喜报' },
  POLL: { tone: 'brass', bar: 'is-brass', nav: 'voting', label: '民主评优' },
  FINANCE: { tone: 'jade', bar: 'is-jade', nav: 'finance', label: isStudentViewer.value ? '个人班费' : '班费管理' },
}))

function resolveChips(ev) {
  const m = ev?.metrics && typeof ev.metrics === 'object' && !Array.isArray(ev.metrics) ? ev.metrics : {}
  const trk = String(ev?.track || '').toUpperCase()
  const out = []
  if (trk === 'ACTIVITY') {
    if (m.actual_participants != null) out.push({ k: '实到', v: `${m.actual_participants} 人`, t: 'neutral' })
    else if (m.current_participants != null && m.max_participants != null) out.push({ k: '报名', v: `${m.current_participants}/${m.max_participants}`, t: 'neutral' })
    if (m.attendance_rate != null) out.push({ k: '出勤率', v: formatPercent(m.attendance_rate, 1), t: 'jade' })
    if (m.satisfaction_score != null) out.push({ k: '满意度', v: `${formatNumber(m.satisfaction_score, 1)}/5.0`, t: 'brass' })
    if (Number(m.reward_points) > 0) out.push({ k: '积分', v: `+${m.reward_points}`, t: 'accent' })
    if (m.location) out.push({ k: '地点', v: String(m.location), t: 'neutral' })
  } else if (trk === 'ANNOUNCEMENT') {
    if (m.view_count != null) out.push({ k: '浏览', v: `${m.view_count} 次`, t: 'neutral' })
    if (m.is_featured) out.push({ k: '级别', v: '精选特刊', t: 'brass' })
  } else if (trk === 'POLL') {
    if (m.votes_cast != null) out.push({ k: '总选票', v: `${m.votes_cast} 票`, t: 'accent' })
    if (m.voter_count != null) out.push({ k: '参与投票', v: `${m.voter_count} 人`, t: 'jade' })
    if (m.candidate_count != null) out.push({ k: '候选人', v: `${m.candidate_count} 位`, t: 'neutral' })
    if (m.award_quota != null) out.push({ k: '推荐名额', v: `${m.award_quota} 名`, t: 'brass' })
  } else if (trk === 'FINANCE') {
    if (ev?.subtype === 'FEE_BATCH') {
      if (m.paid_count != null && m.total_target_count != null) out.push({ k: '缴清人数', v: `${m.paid_count}/${m.total_target_count}`, t: 'jade' })
      if (m.collection_rate_pct != null) out.push({ k: '收缴率', v: formatPercent(m.collection_rate_pct, 1), t: 'jade' })
      if (m.collected_amount != null) out.push({ k: '实收', v: formatMoneyCompact(m.collected_amount), t: 'brass' })
    } else {
      if (m.amount != null) out.push({ k: m.trans_type === 'EXPENSE' ? '核销支出' : '入账金额', v: `${m.trans_type === 'EXPENSE' ? '-' : '+'}${formatMoneyCompact(m.amount)}`, t: m.trans_type === 'EXPENSE' ? 'accent' : 'jade' })
      if (m.balance_after != null) out.push({ k: '变动后结余', v: formatMoneyCompact(m.balance_after), t: 'brass' })
      if (m.budget_category) out.push({ k: '科目', v: String(m.budget_category), t: 'neutral' })
    }
  }
  return out.slice(0, 4)
}

const sanitizedEvents = computed(() => {
  const rawList = Array.isArray(props.events) ? props.events : []
  return isStudentViewer.value
    ? rawList.filter((ev) => String(ev?.track || '').toUpperCase() !== 'FINANCE')
    : rawList
})

const effectiveLimit = computed(() => {
  if (trimmedSearchQuery.value) return sanitizedEvents.value.length
  return Math.min(sanitizedEvents.value.length, visibleLimit.value)
})

const hasMoreEvents = computed(() => effectiveLimit.value < sanitizedEvents.value.length)
const remainingCount = computed(() => Math.max(0, sanitizedEvents.value.length - effectiveLimit.value))
const canCollapse = computed(() => !trimmedSearchQuery.value && sanitizedEvents.value.length > PAGE_STEP && visibleLimit.value > PAGE_STEP)

const chapters = computed(() => {
  const map = new Map()
  const list = sanitizedEvents.value.slice(0, effectiveLimit.value)
  const labels = navLabels.value
  const tracks = trackMap.value
  for (let i = 0; i < list.length; i += 1) {
    const ev = list[i]
    const mk = String(ev?.month_key || '').match(/^\d{4}-\d{2}/)?.[0] || String(ev?.event_time || '').slice(0, 7) || 'ARCHIVE'
    const trkKey = String(ev?.track || '').toUpperCase()
    const base = tracks[trkKey] || { tone: 'muted', bar: 'is-muted', nav: 'dashboard', label: '班级纪事' }
    const navKey = ev?.target_module in labels ? ev.target_module : base.nav
    const sid = Number(ev?.actor_student_id || 0)
    const phase = String(ev?.phase || '').toUpperCase()
    const card = {
      id: ev?.event_key || `${mk}-${i}`,
      globalIndex: i,
      title: String(ev?.title || '班级纪事').trim(),
      subtitle: String(ev?.subtitle || '').trim(),
      excerpt: String(ev?.excerpt || '').trim(),
      timeLabel: formatDateTime(ev?.event_time, '—'),
      isMilestone: Boolean(ev?.is_milestone),
      phaseTag: phase === 'UPCOMING' ? '预告' : phase === 'ACTIVE' ? '进行中' : '',
      phaseCls: phase === 'ACTIVE' ? 'is-live' : 'is-upcoming',
      track: { ...base, label: ev?.subtype_label || base.label },
      nav: { key: navKey, label: labels[navKey] || '前往业务页' },
      actor: {
        studentId: Number.isFinite(sid) && sid > 0 ? sid : null,
        name: String(ev?.actor_name || '').trim() || '班级工作组',
        role: String(ev?.actor_role || '').trim(),
      },
      chips: resolveChips(ev),
    }
    if (!map.has(mk)) map.set(mk, [])
    map.get(mk).push(card)
  }
  return Array.from(map.entries()).map(([monthKey, items], idx) => {
    const [y, m] = monthKey.split('-')
    const milestoneCnt = items.filter((item) => item.isMilestone).length
    return {
      monthKey,
      domId: `chronicle-month-${monthKey}`,
      index: `CH.${String(idx + 1).padStart(2, '0')}`,
      heading: y && m ? `${y} · ${m}` : '归档纪事',
      meta: milestoneCnt > 0 ? `${items.length} 项纪事 · ${milestoneCnt} 项里程碑` : `${items.length} 项纪事`,
      items,
    }
  })
})

watch(
  () => props.activeMonth,
  (mk) => {
    if (!mk) return
    const list = sanitizedEvents.value
    let lastMatchIdx = -1
    for (let i = 0; i < list.length; i += 1) {
      const evMk = String(list[i]?.month_key || '').match(/^\d{4}-\d{2}/)?.[0] || String(list[i]?.event_time || '').slice(0, 7)
      if (evMk === mk) lastMatchIdx = i
    }
    if (lastMatchIdx >= visibleLimit.value) {
      visibleLimit.value = lastMatchIdx + 1
    }
  },
  { immediate: true },
)

watch(
  () => [props.events?.length, props.events?.[0]?.event_key],
  () => {
    if (!props.activeMonth) {
      visibleLimit.value = PAGE_STEP
    }
  },
)

async function scrollToRevealedCard(firstNewIndex) {
  await nextTick()
  if (typeof window === 'undefined') return
  const card = feedRef.value?.querySelector(`[data-event-index="${firstNewIndex}"]`)
  if (!card || typeof card.scrollIntoView !== 'function') return
  const rect = card.getBoundingClientRect()
  if (rect.top > window.innerHeight * 0.72 || rect.bottom > window.innerHeight) {
    card.scrollIntoView({
      behavior: prefersReducedMotion() ? 'instant' : 'smooth',
      block: 'center',
    })
  }
}

function loadMore() {
  const prevCount = effectiveLimit.value
  visibleLimit.value = Math.min(sanitizedEvents.value.length, visibleLimit.value + PAGE_STEP)
  if (effectiveLimit.value > prevCount) scrollToRevealedCard(prevCount)
}

function expandAll() {
  const prevCount = effectiveLimit.value
  visibleLimit.value = sanitizedEvents.value.length
  if (effectiveLimit.value > prevCount) scrollToRevealedCard(prevCount)
}

async function collapseToInitial() {
  visibleLimit.value = PAGE_STEP
  await nextTick()
  if (typeof window === 'undefined') return
  const el = feedRef.value
  if (!el || typeof el.scrollIntoView !== 'function') return
  const rect = el.getBoundingClientRect()
  if (rect.top < 84 || rect.top > window.innerHeight * 0.5) {
    el.scrollIntoView({
      behavior: prefersReducedMotion() ? 'instant' : 'smooth',
      block: 'start',
    })
  }
}

function canClickActor(actor) {
  if (!actor?.studentId) return false
  if (props.canInspectAnyStudent) return true
  return props.myStudentId != null && props.myStudentId !== '' && Number(actor.studentId) === Number(props.myStudentId)
}

function handleActorClick(actor) {
  if (canClickActor(actor)) emit('select-student', { student_id: actor.studentId, real_name: actor.name })
}
</script>

<template>
  <div ref="feedRef" class="chronicle-feed" aria-label="班级编年史时间轴">
    <SkeletonLoader
      v-if="loading && !chapters.length"
      variant="card-grid"
      :count="3"
      label="正在加载大事记"
    />

    <EmptyState
      v-else-if="!chapters.length"
      variant="document"
      bordered
      code="CHRONICLE // 00"
      :title="trimmedSearchQuery ? `未找到与「${trimmedSearchQuery}」相关的记录` : '当前筛选下暂无记录'"
      :description="trimmedSearchQuery ? '请更换关键词、清空搜索或切换全部分类重试。' : '请切换全部分类或清空关键词重新查看。'"
    >
      <template v-if="hasFilter" #action>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="emit('reset-filters')">重置筛选</button>
      </template>
    </EmptyState>

    <template v-else>
      <div v-if="trimmedSearchQuery" class="feed-search-banner mono-meta" role="status">
        <span>「<strong>{{ trimmedSearchQuery }}</strong>」共 {{ sanitizedEvents.length }} 条记录</span>
        <button type="button" class="feed-banner-reset" @click="emit('reset-filters')">清空筛选</button>
      </div>

      <section
        v-for="(chapter, cIdx) in chapters"
        :id="chapter.domId"
        :key="chapter.monthKey"
        :data-month="chapter.monthKey"
        class="month-chapter"
        :class="{ 'is-highlighted': activeMonth && activeMonth === chapter.monthKey }"
      >
        <header class="chapter-head">
          <VernierRule :index="chapter.index" :label="chapter.heading" :meta="chapter.meta" :accent="cIdx === 0 || activeMonth === chapter.monthKey" />
        </header>
        <ol class="event-stack">
          <li
            v-for="(ev, eIdx) in chapter.items"
            :key="ev.id"
            :data-event-index="ev.globalIndex"
            class="event-card stagger-item"
            :class="[ev.track.bar, { 'is-milestone': ev.isMilestone }]"
            :style="{ '--i': Math.min(eIdx, 6) }"
          >
            <div class="ev-top">
              <div class="ev-badges">
                <StatusBadge :tone="ev.track.tone" :label="ev.track.label" dot size="sm" />
                <span v-if="ev.isMilestone" class="milestone-stamp mono-meta"><Sparkles :size="11" aria-hidden="true" />里程碑</span>
                <span v-if="ev.phaseTag" class="phase-stamp mono-meta" :class="ev.phaseCls">{{ ev.phaseTag }}</span>
              </div>
              <time class="ev-time mono-meta"><Clock :size="11" aria-hidden="true" />{{ ev.timeLabel }}</time>
            </div>
            <h3 class="ev-title">{{ ev.title }}</h3>
            <p v-if="ev.excerpt || ev.subtitle" class="ev-summary" :title="ev.excerpt || ev.subtitle">{{ ev.excerpt || ev.subtitle }}</p>
            <div v-if="ev.chips.length" class="chip-rail" aria-label="量化指标">
              <span
                v-for="(chip, ci) in ev.chips"
                :key="ci"
                class="quant-chip mono-meta"
                :class="`is-${chip.t}`"
                :title="`${chip.k}：${chip.v}`"
              >
                <span class="chip-k">{{ chip.k }}</span><strong class="chip-v">{{ chip.v }}</strong>
              </span>
            </div>
            <footer class="ev-foot">
              <button v-if="canClickActor(ev.actor)" type="button" class="actor-link" :title="`查看 ${ev.actor.name} 的成长档案`" @click="handleActorClick(ev.actor)">
                <UserRound :size="13" class="actor-ico" aria-hidden="true" /><span class="actor-name">{{ ev.actor.name }}</span><span v-if="ev.actor.role" class="actor-role mono-meta" :title="ev.actor.role">{{ ev.actor.role }}</span>
              </button>
              <span v-else class="actor-static" :title="ev.actor.role ? `${ev.actor.name} · ${ev.actor.role}` : ev.actor.name">
                <UserRound :size="13" class="actor-ico" aria-hidden="true" /><span class="actor-name-static">{{ ev.actor.name }}</span><span v-if="ev.actor.role" class="actor-role mono-meta" :title="ev.actor.role">{{ ev.actor.role }}</span>
              </span>
              <button type="button" class="nav-jump" @click="emit('navigate', ev.nav.key)">
                <span>{{ ev.nav.label }}</span><ArrowUpRight :size="13" aria-hidden="true" />
              </button>
            </footer>
          </li>
        </ol>
      </section>

      <footer v-if="hasMoreEvents || canCollapse" class="feed-pager-bar">
        <span class="feed-pager-meta mono-meta tabular-nums">
          已显示 <strong>{{ effectiveLimit }}</strong> / {{ sanitizedEvents.length }} 条
        </span>
        <div class="feed-pager-actions">
          <button v-if="hasMoreEvents" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="loadMore">
            <ChevronDown :size="14" aria-hidden="true" />
            <span>加载更多 (+{{ Math.min(PAGE_STEP, remainingCount) }})</span>
          </button>
          <button v-if="hasMoreEvents && remainingCount > PAGE_STEP" type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="expandAll">
            展开全部 ({{ sanitizedEvents.length }})
          </button>
          <button v-if="canCollapse" type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="collapseToInitial">
            <ChevronUp :size="14" aria-hidden="true" />
            <span>收起至前 {{ PAGE_STEP }} 条</span>
          </button>
        </div>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.chronicle-feed, .month-chapter, .event-stack { display: flex; flex-direction: column; min-width: 0; }
.chronicle-feed { gap: 22px; scroll-margin-top: 96px; }
.month-chapter { gap: 12px; scroll-margin-top: 96px; }
.month-chapter.is-highlighted .chapter-head {
  padding: 6px 10px;
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  background-color: var(--accent-soft);
}
.chapter-head {
  transition: border-color 180ms var(--ease-snap), background-color 180ms var(--ease-snap), padding 180ms var(--ease-expo);
}

.feed-search-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 9px 14px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  font-size: 12px;
  color: var(--ink-secondary);
}
.feed-search-banner > span { min-width: 0; overflow-wrap: anywhere; }
.feed-search-banner strong { color: var(--tech-blue); }
.feed-banner-reset { font-size: 12px; font-weight: 600; color: var(--accent); cursor: pointer; text-decoration: underline; text-underline-offset: 2px; white-space: nowrap; flex-shrink: 0; }

.event-stack { list-style: none; margin: 0; padding: 0; gap: 10px; }
.event-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  scroll-margin-top: 96px;
  padding: 15px 18px 13px;
  background-color: var(--bg-elevated);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--card-accent, var(--border-strong));
  box-shadow: var(--shadow-xs);
  transition: border-color 150ms var(--ease-snap), background-color 150ms var(--ease-snap), transform 150ms var(--ease-expo), box-shadow 150ms var(--ease-snap);
}
.event-card.is-accent { --card-accent: var(--accent); }
.event-card.is-tech { --card-accent: var(--tech-blue); }
.event-card.is-brass { --card-accent: var(--brass); }
.event-card.is-jade { --card-accent: var(--jade); }
.event-card.is-ink { --card-accent: var(--ink-primary); }
.event-card.is-muted { --card-accent: var(--ink-muted); }
.event-card.is-milestone { background-image: linear-gradient(to bottom, rgba(122, 12, 53, 0.045), transparent 36%); }
.event-card:hover {
  border-right-color: var(--border-strong);
  border-bottom-color: var(--border-strong);
  border-left-color: var(--border-strong);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}

.ev-top, .ev-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; min-width: 0; }
.ev-badges { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; min-width: 0; }
.milestone-stamp, .phase-stamp { display: inline-flex; align-items: center; gap: 4px; padding: 1px 6px; font-size: 11.5px; line-height: 1.4; white-space: nowrap; flex-shrink: 0; }
.milestone-stamp { background-color: var(--stage-dark); color: var(--stage-ink); }
.phase-stamp.is-upcoming { border: 1px solid var(--brass); color: var(--brass); background-color: var(--brass-soft); }
.phase-stamp.is-live { border: 1px solid var(--jade); color: var(--jade); background-color: var(--jade-soft); }
.ev-time { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: var(--ink-muted); white-space: nowrap; flex-shrink: 0; }
.ev-title { font-family: var(--font-display); font-size: 16.5px; font-weight: 600; line-height: 1.34; color: var(--ink-primary); letter-spacing: -0.012em; overflow-wrap: anywhere; }
.ev-summary { font-size: 13px; line-height: 1.56; color: var(--ink-secondary); text-wrap: pretty; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }

.chip-rail { display: flex; flex-wrap: wrap; gap: 6px; padding-top: 2px; min-width: 0; }
.quant-chip { display: inline-flex; align-items: baseline; gap: 5px; max-width: 100%; min-width: 0; padding: 2px 8px; border: 1px solid var(--border-default); background-color: var(--bg-canvas); font-size: 12px; line-height: 1.45; color: var(--ink-primary); }
.quant-chip.is-accent { border-color: var(--accent-border); background-color: var(--accent-soft); color: var(--accent); }
.quant-chip.is-jade { border-color: var(--jade-border); background-color: var(--jade-soft); color: var(--jade); }
.quant-chip.is-brass { border-color: var(--brass-border); background-color: var(--brass-soft); color: var(--brass); }
.chip-k { color: var(--ink-muted); font-weight: 400; white-space: nowrap; flex-shrink: 0; }
.chip-v { font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.ev-foot { padding-top: 9px; border-top: 1px solid var(--border-subtle); }
.actor-link, .actor-static { display: inline-flex; align-items: center; gap: 6px; min-width: 0; max-width: 100%; font-size: 12.5px; color: var(--ink-secondary); }
.actor-ico { flex-shrink: 0; }
.actor-link { cursor: pointer; padding: 1px 0; border-bottom: 1px solid transparent; transition: color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.actor-link .actor-name { font-weight: 600; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; transition: color 140ms var(--ease-snap); }
.actor-name-static { white-space: nowrap; flex-shrink: 0; }
.actor-link:hover { color: var(--accent); border-bottom-color: var(--accent); }
.actor-link:hover .actor-name { color: var(--accent); }
.actor-role { font-size: 12px; color: var(--ink-muted); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.nav-jump { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: var(--ink-primary); cursor: pointer; padding: 2px 0; border-bottom: 1px solid var(--border-strong); white-space: nowrap; flex-shrink: 0; transition: color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.nav-jump:hover { color: var(--accent); border-bottom-color: var(--accent); }
.feed-banner-reset:focus-visible, .actor-link:focus-visible, .nav-jump:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.feed-pager-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}
.feed-pager-meta { font-size: 12px; color: var(--ink-secondary); white-space: nowrap; }
.feed-pager-meta strong { color: var(--tech-blue); }
.feed-pager-actions { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }

@media (max-width: 640px) { .event-card { padding: 13px 14px 11px; } }
@media (prefers-reduced-motion: reduce) {
  .chapter-head, .event-card, .actor-link, .actor-link .actor-name, .nav-jump { transition: none; }
  .event-card:hover { transform: none; }
}
</style>
