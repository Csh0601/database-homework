<script setup>
import { computed, ref } from 'vue'
import { Lock, Search, Users } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import { clampNumber, formatPercent } from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'
import { getCappedStaggerMs } from '../../composables/useMotion'

const props = defineProps({
  coverageData: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const coverageSearch = ref('')

const coverageClassLabel = computed(() =>
  formatJointClassName(props.coverageData?.class_info?.class_name),
)

const filteredUncoveredStudents = computed(() => {
  const list = Array.isArray(props.coverageData?.uncovered_students)
    ? props.coverageData.uncovered_students
    : []
  const kw = coverageSearch.value.trim().toLowerCase()
  if (!kw) return list
  return list.filter((s) =>
    [s.student_no, s.student_name, s.mentor_name]
      .filter(Boolean)
      .some((field) => String(field).toLowerCase().includes(kw)),
  )
})

function getCardStaggerStyle(index) {
  return {
    '--stagger-i': index,
    animationDelay: `${getCappedStaggerMs(index, 32, 280)}ms`,
  }
}
</script>

<template>
  <div class="mg-privacy-banner" role="note">
    <Lock :size="15" aria-hidden="true" />
    <span>
      督导视图仅统计「{{ coverageClassLabel || '当前年级' }}」学业导师配对与约谈覆盖进度，严格保护师生科研与学业指导纪要隐私，不展示任何谈话正文。
    </span>
  </div>

  <div v-if="loading && !coverageData" class="mg-sk-stack">
    <SkeletonLoader variant="kpi-row" :count="4" label="正在加载年级导师覆盖指标" />
    <SkeletonLoader variant="list" :count="3" label="正在加载导师覆盖明细" />
  </div>

  <template v-else-if="coverageData">
    <section class="mg-cov-kpis" aria-label="年级导师约谈覆盖率核心指标">
      <div class="mg-cov-kpi mg-stagger-item" :style="getCardStaggerStyle(0)">
        <span class="mg-cov-label">在籍总人数</span>
        <strong class="mg-cov-val tabular-nums">{{ coverageData.total_students }} 人</strong>
      </div>
      <div class="mg-cov-kpi mg-stagger-item" :style="getCardStaggerStyle(1)">
        <span class="mg-cov-label">已分配导师</span>
        <strong class="mg-cov-val tabular-nums">{{ coverageData.mentored_students }} 人</strong>
      </div>
      <div class="mg-cov-kpi is-jade mg-stagger-item" :style="getCardStaggerStyle(2)">
        <span class="mg-cov-label">已开展约谈</span>
        <strong class="mg-cov-val tabular-nums">{{ coverageData.covered_students }} 人</strong>
      </div>
      <div class="mg-cov-kpi is-navy mg-stagger-item" :style="getCardStaggerStyle(3)">
        <span class="mg-cov-label">约谈覆盖率</span>
        <strong class="mg-cov-val tabular-nums">
          {{ formatPercent(coverageData.coverage_rate, 1, '0.0%') }}
        </strong>
      </div>
    </section>

    <div class="mg-cov-progress-box">
      <div class="mg-cov-progress-head">
        <span>全班导师约谈有效覆盖进度（已确认或已完成）</span>
        <span class="mono-meta tabular-nums">
          {{ coverageData.covered_students }} / {{ coverageData.total_students }} 人（已配对口径
          {{ formatPercent(coverageData.mentored_coverage_rate, 1, '0.0%') }}）
        </span>
      </div>
      <div
        class="ed-bar-track"
        role="progressbar"
        :aria-valuenow="clampNumber(coverageData.coverage_rate, 0, 100, 0)"
        aria-valuemin="0"
        aria-valuemax="100"
        aria-label="全班导师约谈有效覆盖进度"
      >
        <div
          class="ed-bar-fill is-tech"
          :style="{ width: `${clampNumber(coverageData.coverage_rate, 0, 100, 0)}%` }"
        />
      </div>
    </div>

    <section class="mg-uncovered-panel" aria-label="待开展首次约谈学生清单">
      <header class="mg-uncovered-head">
        <div class="mg-uncovered-title-wrap">
          <Users :size="15" aria-hidden="true" />
          <h3 class="mg-uncovered-title">待开展首次约谈学生清单</h3>
          <span class="ed-tag is-accent tabular-nums">
            {{ coverageData.uncovered_count }} 人待跟进
          </span>
        </div>

        <div class="search-wrap mg-cov-search">
          <Search :size="13" class="search-icon" aria-hidden="true" />
          <input
            v-model="coverageSearch"
            type="search"
            class="ed-input search-input mg-cov-input"
            placeholder="按学号、姓名或导师检索…"
            aria-label="筛选待开展首次约谈学生"
          />
        </div>
      </header>

      <div v-if="filteredUncoveredStudents.length === 0" class="mg-cov-empty-wrap">
        <EmptyState
          variant="document"
          compact
          :title="
            coverageData.uncovered_count === 0
              ? '本年级所有同学均已完成或确认首次导师约谈'
              : '未检索到匹配的学生记录'
          "
          :description="
            coverageData.uncovered_count === 0
              ? '当前年级学业导师首次约谈已实现全员覆盖，感谢各位导师的细致指导。'
              : '请核对学号、姓名或导师关键字后重新检索。'
          "
        >
          <template v-if="coverageSearch.trim()" #action>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="coverageSearch = ''"
            >
              清空检索条件
            </button>
          </template>
        </EmptyState>
      </div>

      <div v-else class="ed-table-wrap mg-cov-table-wrap">
        <table class="ed-table mg-cov-table">
          <thead>
            <tr>
              <th scope="col">学号</th>
              <th scope="col">姓名</th>
              <th scope="col">指导导师</th>
              <th scope="col" class="num-col">当前约谈次数</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="stu in filteredUncoveredStudents" :key="stu.student_id">
              <td class="mono-meta tabular-nums">{{ stu.student_no }}</td>
              <td class="mg-cov-stu-name">{{ stu.student_name }}</td>
              <td>
                <span v-if="stu.mentor_name">
                  {{ stu.mentor_name }}
                  <span v-if="stu.mentor_title" class="mg-muted-inline">（{{ stu.mentor_title }}）</span>
                </span>
                <StatusBadge v-else tone="brass" label="待分配导师" size="sm" />
              </td>
              <td class="num-col">
                <span class="mono-meta tabular-nums">{{ stu.consultation_count }} 次</span>
                <span
                  v-if="Number(stu.requested_consultation_count) > 0"
                  class="mg-req-tag"
                >
                  含 {{ stu.requested_consultation_count }} 待确认
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </template>
</template>

<style scoped>
.mg-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

.mg-sk-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mg-muted-inline {
  font-size: 12px;
  color: var(--ink-muted);
}

.mg-privacy-banner {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 14px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
  color: var(--tech-blue);
  font-size: 13px;
  line-height: 1.5;
}

.mg-privacy-banner > svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.mg-cov-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.mg-cov-kpi {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 13px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--border-strong);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  transition:
    transform 180ms var(--ease-out-expo),
    border-color 180ms var(--ease-editorial),
    box-shadow 200ms var(--ease-out-expo);
}

.mg-cov-kpi:hover {
  transform: translateY(-1px);
  border-color: var(--border-hover-paper);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.mg-cov-kpi.is-jade {
  border-top-color: var(--jade);
}

.mg-cov-kpi.is-navy {
  border-top-color: var(--tech-blue);
}

.mg-cov-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.mg-cov-val {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink-primary);
}

.mg-cov-kpi.is-jade .mg-cov-val {
  color: var(--jade);
}

.mg-cov-kpi.is-navy .mg-cov-val {
  color: var(--tech-blue);
}

.mg-cov-progress-box {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 12px 14px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-subtle);
}

.mg-cov-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.mg-uncovered-panel {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
}

.mg-cov-empty-wrap {
  padding: 12px 14px;
}

.mg-uncovered-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 12px;
  padding: 12px 14px;
  background-color: var(--bg-canvas);
  border-bottom: 1px solid var(--border-subtle);
}

.mg-uncovered-title-wrap {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--ink-primary);
}

.mg-uncovered-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.mg-cov-search {
  flex: 0 1 220px;
}

.mg-cov-input {
  width: 100%;
  height: 32px;
  font-size: 12.5px;
}

.mg-cov-table-wrap {
  max-height: 380px;
  overflow-x: auto;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}

.mg-cov-table {
  width: 100%;
  min-width: 520px;
  font-size: 13px;
}

.mg-cov-table thead th,
.mg-cov-table tbody td {
  padding: 10px 12px;
}

.mg-cov-table th {
  white-space: nowrap;
}

.mg-cov-table thead th {
  border-top: none;
  position: sticky;
  top: 0;
  z-index: 2;
  background-color: var(--bg-subtle);
}

.mg-cov-table tbody td:first-child,
.mg-cov-table .num-col {
  white-space: nowrap;
}

.mg-cov-stu-name {
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}

.mg-req-tag {
  margin-left: 6px;
  padding: 1px 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--brass);
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
}

@media (max-width: 600px) {
  .mg-cov-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 520px) {
  .mg-uncovered-head {
    padding: 10px 12px;
  }

  .mg-cov-search {
    flex: 1 1 100%;
  }

  .mg-cov-table {
    font-size: 12.5px;
  }

  .mg-cov-table thead th,
  .mg-cov-table tbody td {
    padding: 8px 10px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .mg-stagger-item {
    animation: none;
  }

  .mg-cov-kpi {
    transition: none;
  }

  .mg-cov-kpi:hover {
    transform: none;
  }
}
</style>
