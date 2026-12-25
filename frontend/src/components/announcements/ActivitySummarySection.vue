<script setup>
import { ref, computed, watch } from 'vue'
import { Plus, ArrowRight, Pencil, Calendar, MapPin, Users, CheckCircle2, Coins, Star } from 'lucide-vue-next'
import {
  formatDate, formatDateTime, formatDateRange, formatMoneyCompact,
  formatNumber, formatPercent, truncateText,
} from '../../utils/format'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'

const props = defineProps({
  summaries: { type: Array, default: () => [] },
  pendingActivities: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  searchKeyword: { type: String, default: '' },
  canManageSummaries: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  activeGradeLabel: { type: String, default: '2024级' },
})

const emit = defineEmits(['open-reader', 'open-summary-modal', 'reset-filters'])

const categoryFilter = ref('ALL')
const sortBy = ref('RECENT')

const categoryOptions = computed(() => {
  const counts = new Map()
  for (const s of props.summaries) {
    const label = String(s.category_name || '班级活动').trim() || '班级活动'
    counts.set(label, (counts.get(label) || 0) + 1)
  }
  return Array.from(counts.entries()).map(([label, count]) => ({ label, count }))
})

watch(() => props.summaries, () => {
  if (categoryFilter.value !== 'ALL' && !categoryOptions.value.some((c) => c.label === categoryFilter.value)) {
    categoryFilter.value = 'ALL'
  }
})

const hasActiveFilter = computed(() => Boolean(String(props.searchKeyword || '').trim()) || categoryFilter.value !== 'ALL')

const filteredSummaries = computed(() => {
  const kw = String(props.searchKeyword || '').trim().toLowerCase()
  const list = props.summaries.filter((s) => {
    const cat = String(s.category_name || '班级活动').trim() || '班级活动'
    if (categoryFilter.value !== 'ALL' && cat !== categoryFilter.value) return false
    if (!kw) return true
    return `${s.activity_title || ''} ${s.title || ''} ${s.location || ''} ${s.highlights || ''} ${s.summary_content || ''} ${s.author_name || ''} ${cat}`
      .toLowerCase()
      .includes(kw)
  })
  if (sortBy.value === 'SATISFACTION') {
    return [...list].sort((a, b) => Number(b.satisfaction_score ?? 0) - Number(a.satisfaction_score ?? 0) || Number(b.attendance_rate ?? 0) - Number(a.attendance_rate ?? 0))
  }
  if (sortBy.value === 'PARTICIPANTS') {
    return [...list].sort((a, b) => Number(b.actual_participants ?? 0) - Number(a.actual_participants ?? 0) || Number(b.attendance_rate ?? 0) - Number(a.attendance_rate ?? 0))
  }
  return list
})

function handleResetAll() {
  categoryFilter.value = 'ALL'
  sortBy.value = 'RECENT'
  emit('reset-filters')
}

const estimateReadMinutes = (text) => Math.max(1, Math.ceil(String(text || '').replace(/\s+/g, '').length / 360))
const plainSummaryText = (raw) => String(raw || '').replace(/[#*>`|_\[\]()-]/g, ' ').replace(/\s+/g, ' ').trim()
</script>

<template>
  <section class="summary-hub clip-reveal" style="--i: 3" aria-label="活动复盘总结中心">
    <div v-if="canManageSummaries && pendingActivities.length > 0" class="pending-summary-panel">
      <div class="pending-panel-head">
        <div class="pending-head-title">
          <span class="ed-tag is-brass">待归档</span>
          <h2 class="pending-heading">已结束活动待撰写活动总结（{{ pendingActivities.length }} 场）</h2>
        </div>
        <span class="mono-meta text-muted">每场活动对应专属复盘档案</span>
      </div>
      <div class="pending-activity-list">
        <div v-for="act in pendingActivities" :key="act.activity_id" class="pending-activity-item">
          <div class="pending-item-info">
            <div class="pending-item-title-row">
              <strong class="pending-item-title" :title="act.title">{{ act.title }}</strong>
              <span class="ed-tag is-muted pending-cat-tag" :title="act.category_name || '班级活动'">{{ act.category_name || '班级活动' }}</span>
            </div>
            <div class="pending-item-meta mono-meta">
              <span class="whitespace-nowrap"><Calendar :size="12" aria-hidden="true" /> {{ formatDateTime(act.start_time) }}</span>
              <span class="pending-loc-span" :title="act.location || '校内场地'"><MapPin :size="12" aria-hidden="true" /><span class="pending-loc-text" :title="act.location || '校内场地'">{{ act.location || '校内场地' }}</span></span>
              <span class="whitespace-nowrap"><Users :size="12" aria-hidden="true" /> 已报名 {{ act.current_participants ?? 0 }} 人</span>
            </div>
          </div>
          <button type="button" class="ed-btn ed-btn--accent ed-btn--sm pending-write-btn" @click="emit('open-summary-modal', act, 'create')">
            <Plus :size="14" aria-hidden="true" /><span>撰写总结</span>
          </button>
        </div>
      </div>
    </div>

    <div v-else-if="isTeacher && pendingActivities.length > 0" class="teacher-supervision-strip">
      <span class="ed-tag is-tech">督导提示</span>
      <span>{{ activeGradeLabel }}目前有 <strong>{{ pendingActivities.length }}</strong> 场已结束活动等待班委撰写活动总结。</span>
    </div>

    <div v-if="summaries.length > 0" class="summary-subbar" aria-label="活动复盘筛选与排序">
      <div class="summary-cat-pills" role="group" aria-label="按活动类别筛选">
        <button type="button" class="cat-pill" :class="{ 'is-active': categoryFilter === 'ALL' }" @click="categoryFilter = 'ALL'">
          <span>全部总结</span><span class="cat-pill-num mono-meta">{{ summaries.length }}</span>
        </button>
        <button
          v-for="cat in categoryOptions"
          :key="cat.label"
          type="button"
          class="cat-pill"
          :class="{ 'is-active': categoryFilter === cat.label }"
          :title="`${cat.label}（${cat.count} 篇）`"
          @click="categoryFilter = categoryFilter === cat.label ? 'ALL' : cat.label"
        >
          <span>{{ cat.label }}</span><span class="cat-pill-num mono-meta">{{ cat.count }}</span>
        </button>
      </div>

      <div class="summary-sort-wrap">
        <span class="mono-meta text-muted tabular-nums whitespace-nowrap">共 {{ filteredSummaries.length }} 篇</span>
        <label class="sr-only" for="summary-sort-select">活动总结排序方式</label>
        <select id="summary-sort-select" v-model="sortBy" name="summary_sort" class="ed-select summary-sort-select">
          <option value="RECENT">按归档时间</option>
          <option value="SATISFACTION">按满意度优先</option>
          <option value="PARTICIPANTS">按到场人数优先</option>
        </select>
      </div>
    </div>

    <SkeletonLoader v-if="loading && summaries.length === 0" variant="card-grid" :count="4" label="正在加载活动复盘总结" />

    <div v-else-if="!loading && filteredSummaries.length === 0" class="empty-frame">
      <EmptyState
        variant="document"
        :title="hasActiveFilter ? '没有找到匹配的活动总结' : '暂无已归档的活动复盘总结'"
        :description="hasActiveFilter ? '试试切换活动类别或清空搜索关键词查看全部活动总结' : `${activeGradeLabel}活动结束并由班委撰写复盘后，将在此集中归档展示`"
      >
        <template v-if="hasActiveFilter" #action>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="handleResetAll">查看全部总结</button>
        </template>
      </EmptyState>
    </div>

    <div v-else class="bento-magazine-grid">
      <article
        v-for="(item, idx) in filteredSummaries"
        :key="item.summary_id || item.activity_id"
        class="summary-arch-card stagger-item"
        :style="{ '--i': Math.min(idx, 10) }"
        tabindex="0"
        role="button"
        :aria-label="`查看活动复盘总结：${item.activity_title || item.title}`"
        @click="emit('open-reader', item)"
        @keydown.enter.self.prevent="emit('open-reader', item)"
        @keydown.space.self.prevent="emit('open-reader', item)"
      >
        <div class="mag-card-strip">
          <div class="mag-strip-left">
            <span class="ed-tag is-tech" :title="item.category_name || '班级活动'">{{ item.category_name || '班级活动' }}</span>
            <span class="ed-tag is-jade">活动总结归档</span>
          </div>
          <div class="mag-strip-right">
            <span class="read-time-meta mono-meta tabular-nums">约 {{ estimateReadMinutes(item.summary_content || item.highlights) }} 分钟</span>
            <span class="mag-date mono-meta">{{ formatDate(item.published_at) }}</span>
          </div>
        </div>

        <div class="summary-card-body">
          <h3 class="mag-card-title" :title="item.activity_title || item.title">{{ item.activity_title || item.title }}</h3>
          <div class="summary-loc-row">
            <span class="summary-meta-chip summary-time-chip" :title="formatDateRange(item.start_time, item.end_time)">
              <Calendar :size="13" aria-hidden="true" />
              <span>{{ formatDateRange(item.start_time, item.end_time, { short: true }) }}</span>
            </span>
            <span class="summary-meta-chip summary-loc-chip" :title="item.location || '校内场地'">
              <MapPin :size="13" aria-hidden="true" />
              <span class="summary-loc-text" :title="item.location || '校内场地'">{{ item.location || '校内场地' }}</span>
            </span>
          </div>

          <div class="summary-kpi-grid" aria-label="活动复盘核心指标">
            <div class="summary-kpi-cell"><span class="kpi-label"><Users :size="12" aria-hidden="true" /> 实际到场</span><strong class="kpi-val mono-meta tabular-nums">{{ item.actual_participants ?? 0 }} 人</strong></div>
            <div class="summary-kpi-cell"><span class="kpi-label"><CheckCircle2 :size="12" aria-hidden="true" /> 出勤率</span><strong class="kpi-val mono-meta tabular-nums">{{ formatPercent(item.attendance_rate) }}</strong></div>
            <div class="summary-kpi-cell"><span class="kpi-label"><Coins :size="12" aria-hidden="true" /> 实际支出</span><strong class="kpi-val mono-meta tabular-nums">{{ formatMoneyCompact(item.actual_expense) }}</strong></div>
            <div class="summary-kpi-cell"><span class="kpi-label"><Star :size="12" aria-hidden="true" /> 满意度</span><strong class="kpi-val mono-meta tabular-nums">{{ formatNumber(item.satisfaction_score, 1) }} / 5.0</strong></div>
          </div>

          <p v-if="item.highlights" class="summary-highlights-line" :title="item.highlights"><strong>亮点：</strong>{{ item.highlights }}</p>
          <p class="mag-card-excerpt" :title="truncateText(plainSummaryText(item.summary_content), 240)">{{ truncateText(plainSummaryText(item.summary_content), 120) }}</p>
        </div>

        <footer class="mag-card-foot">
          <span class="mag-author" :title="`撰稿：${item.author_position || '班委'} · ${item.author_name || '班委'}`">撰稿：{{ item.author_position || '班委' }} · {{ item.author_name || '班委' }}</span>
          <div class="card-foot-actions">
            <button v-if="canManageSummaries" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click.stop="emit('open-summary-modal', item, 'edit')">
              <Pencil :size="13" aria-hidden="true" /><span>编辑总结</span>
            </button>
            <span class="mag-read-cta"><span>阅读复盘</span><ArrowRight :size="15" class="mag-arrow" aria-hidden="true" /></span>
          </div>
        </footer>
      </article>
    </div>
  </section>
</template>

<style scoped>
.summary-hub { display: flex; flex-direction: column; gap: 20px; min-width: 0; }
.summary-subbar, .pending-panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; min-width: 0; }
.summary-cat-pills { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; flex: 1 1 auto; }
.pending-head-title { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.pending-item-title-row { display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: nowrap; }

.cat-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.cat-pill:hover:not(.is-active) { background-color: var(--surface-hover); border-color: var(--border-strong); color: var(--ink-primary); }
.cat-pill.is-active { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--ink-on-brand); }
.cat-pill-num { font-size: 11.5px; opacity: 0.82; }

.summary-sort-wrap { display: inline-flex; align-items: center; gap: 10px; margin-left: auto; flex-shrink: 0; white-space: nowrap; }
.summary-sort-select { width: 144px; height: 32px; font-size: 12.5px; }
.empty-frame { border: 1px solid var(--border-default); background-color: var(--surface-card); }

.bento-magazine-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; min-width: 0; }

.summary-arch-card {
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  min-width: 0;
  transition: transform 150ms var(--ease-expo), border-color 150ms var(--ease-snap), box-shadow 150ms var(--ease-expo);
}
.summary-arch-card:hover, .summary-arch-card:focus-visible { transform: translateY(-2px); border-color: var(--border-brand-navy); box-shadow: var(--shadow-md); }

.mag-card-strip, .mag-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 12px;
  padding: 12px 22px;
  min-width: 0;
}
.mag-card-strip { background-color: var(--bg-canvas); border-bottom: 1px solid var(--border-subtle); flex-wrap: wrap; }
.mag-card-foot { background-color: #FAF7F8; border-top: 1px solid var(--border-subtle); flex-wrap: nowrap; }
.mag-strip-left { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; flex: 1; }
.mag-strip-right, .card-foot-actions { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; white-space: nowrap; }
.card-foot-actions { margin-left: auto; }
.read-time-meta, .mag-date { font-size: 12.5px; color: var(--ink-muted); white-space: nowrap; }

.summary-card-body { flex: 1; padding: 20px 22px 18px; display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.mag-card-title {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 18.5px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--ink-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: break-word;
  transition: color 140ms var(--ease-snap);
}
.summary-arch-card:hover .mag-card-title { color: var(--tech-blue); }
.mag-card-excerpt { font-size: 14.5px; line-height: 1.68; color: var(--ink-secondary); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.mag-author {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}
.mag-read-cta { display: inline-flex; align-items: center; gap: 5px; font-size: 13.5px; font-weight: 700; color: var(--tech-blue); white-space: nowrap; }
.mag-arrow { transition: transform 150ms var(--ease-expo); }
.summary-arch-card:hover .mag-arrow { transform: translateX(3px); }

.pending-summary-panel { background-color: var(--brass-soft); border: 1px solid var(--brass-border); padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.pending-heading { margin: 0; font-family: var(--font-sans); font-size: 15px; font-weight: 700; color: var(--ink-primary); }
.pending-activity-list { display: flex; flex-direction: column; gap: 8px; max-height: 280px; overflow-y: auto; overscroll-behavior: contain; }
.pending-activity-item { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 14px; background-color: var(--surface-card); border: 1px solid var(--border-default); flex-wrap: wrap; flex-shrink: 0; min-width: 0; }
.pending-item-info { display: flex; flex-direction: column; gap: 5px; flex: 1 1 260px; min-width: 0; }
.pending-item-title { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14.5px; color: var(--ink-primary); }
.pending-cat-tag, .pending-write-btn { flex-shrink: 0; white-space: nowrap; }
.pending-item-meta { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; min-width: 0; font-size: 12.5px; color: var(--ink-muted); }
.pending-item-meta span { display: inline-flex; align-items: center; gap: 4px; }
.pending-item-meta :deep(svg) { flex-shrink: 0; }
.pending-loc-span { min-width: 0; max-width: 280px; }
.pending-loc-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.teacher-supervision-strip { display: flex; align-items: center; gap: 10px; padding: 12px 16px; background-color: var(--tech-blue-soft); border: 1px solid var(--tech-blue-border); font-size: 13.5px; color: var(--ink-secondary); flex-wrap: wrap; }
.summary-loc-row { display: flex; align-items: center; gap: 10px 14px; flex-wrap: wrap; min-width: 0; }
.summary-meta-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; color: var(--ink-secondary); min-width: 0; }
.summary-meta-chip :deep(svg) { flex-shrink: 0; }
.summary-time-chip { flex-shrink: 0; white-space: nowrap; }
.summary-loc-chip { min-width: 0; max-width: 100%; }
.summary-loc-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.summary-kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border: 1px solid var(--border-default); background-color: var(--bg-canvas); min-width: 0; }
.summary-kpi-cell { padding: 9px 10px; display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.summary-kpi-cell + .summary-kpi-cell { border-left: 1px solid var(--border-default); }
.summary-kpi-cell .kpi-label,
.summary-kpi-cell .kpi-val { white-space: nowrap; }
.summary-kpi-cell :deep(svg) { flex-shrink: 0; }

.summary-highlights-line {
  font-size: 14px;
  line-height: 1.6;
  color: var(--ink-primary);
  padding: 10px 12px;
  background-color: #FAF7F8;
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

@media (max-width: 1120px) and (min-width: 881px) {
  .summary-kpi-cell { padding: 8px 8px; }
  .mag-card-strip, .summary-card-body, .mag-card-foot { padding-left: 18px; padding-right: 18px; }
}

@media (max-width: 880px) {
  .bento-magazine-grid { grid-template-columns: 1fr; }
}

@media (max-width: 680px) {
  .summary-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .summary-kpi-cell:nth-child(3) { border-left: none; border-top: 1px solid var(--border-default); }
  .summary-kpi-cell:nth-child(4) { border-top: 1px solid var(--border-default); }
  .mag-card-strip, .summary-card-body, .mag-card-foot { padding-left: 16px; padding-right: 16px; }
  .mag-card-foot { flex-wrap: wrap; }
}

@media (prefers-reduced-motion: reduce) {
  .mag-arrow, .summary-arch-card, .cat-pill, .mag-card-title { transition: none; }
  .summary-arch-card:hover, .summary-arch-card:hover .mag-arrow { transform: none; }
}
</style>
