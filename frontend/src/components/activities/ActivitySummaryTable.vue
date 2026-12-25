<script setup>
import { Pencil, FileText, Ticket, CalendarPlus, ArrowUpRight, Timer } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import { useTableSort } from '../../composables/useTableSort'
import { formatCountdown, formatDateRange } from '../../utils/format'
import {
  getActivityStatusInfo,
  getFillPercent,
  getLiveRemainingSeconds as calcLiveRemainingSeconds,
  getRemainingSlots,
  isActivityCheckedIn as isActCheckedIn,
  isActivityClosed,
  isActivityRegistered as isActRegistered,
} from '../../utils/activityHelpers'

const props = defineProps({
  activities: { type: Array, default: () => [] },
  nowTick: { type: Number, default: 0 },
  highlightedId: { type: [Number, String], default: null },
  canParticipate: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  busyMap: { type: Object, default: () => ({}) },
})

const emit = defineEmits([
  'open-detail',
  'open-summary',
  'open-pass',
  'add-calendar',
  'register',
  'cancel',
  'quick-checkin',
  'settle',
  'create-session',
  'edit',
  'cancel-activity',
  'delete',
])

const CAT_SHORT_MAP = {
  主题班会与团日: '班会团日',
  学业串讲与导师交流: '学业导师',
  企业校友与实验室参访: '企业参访',
  班级文体与宿舍联谊: '文体联谊',
  班级志愿与公共服务: '志愿服务',
}
const CAT_KEYWORD_RULES = [
  { keys: ['班会', '团日', '党团', '思政'], label: '班会团日' },
  { keys: ['学业', '串讲', '导师', '学术', '科创'], label: '学业导师' },
  { keys: ['参访', '企业', '校友', '实验室', '名企'], label: '企业参访' },
  { keys: ['文体', '联谊', '宿舍', '体育'], label: '文体联谊' },
  { keys: ['志愿', '公益', '公共服务'], label: '志愿服务' },
]
const CAT_MAX_CHARS = 4
const ATT_MAP = { PRESENT: '已核验入场', LATE: '已核验入场 · 迟到', LEAVE: '公假免签' }

function shortCategoryName(name) {
  const full = String(name || '').trim()
  if (!full) return ''
  if (CAT_SHORT_MAP[full]) return CAT_SHORT_MAP[full]
  const rule = CAT_KEYWORD_RULES.find((r) => r.keys.some((k) => full.includes(k)))
  if (rule) return rule.label
  return Array.from(full).slice(0, CAT_MAX_CHARS).join('')
}

const getLiveRemainingSeconds = (act) => calcLiveRemainingSeconds(act, props.nowTick)

function getTableBarTone(act) {
  if (act?.active_session) return 'is-live'
  if (isActivityClosed(act)) return 'is-ended'
  if (act?.activity_status === 'FULL' || getRemainingSlots(act) <= 0) return 'is-full'
  if (act?.activity_status === 'OPEN') return 'is-open'
  return 'is-ended'
}

function getTableSlotHint(act) {
  if (act?.activity_status === 'CANCELLED') return '已取消'
  if (act?.activity_status === 'ENDED') return '已结束'
  const rem = getRemainingSlots(act)
  if (act?.activity_status === 'FULL' || rem <= 0) return '已满'
  return `余 ${rem}`
}

const formatActivityTimeRange = (act) =>
  formatDateRange(act?.start_time, act?.end_time, { fallback: '待定', short: true })

const isActLiveLifecycle = (act) => !isActivityClosed(act)
const getAttendanceLabel = (act) =>
  ATT_MAP[String(act?.active_session?.my_attendance_status || '').toUpperCase()] || '已核验入场'

const { sortKey, sortDir, sortedRows: sortedActivities, toggleSort, getAriaSort } = useTableSort(
  () => props.activities,
  {
    defaultKey: '',
    defaultDir: 'desc',
    accessors: {
      start_time: (act) => act?.start_time ?? '',
      current_participants: (act) => Number(act?.current_participants ?? 0),
      points_reward: (act) => Number(act?.reward_points ?? act?.points_reward ?? 0),
    },
  },
)
</script>

<template>
  <section class="ledger-frame table-ledger-frame" aria-label="班级活动汇总表">
    <div class="ed-table-wrap summary-table-scroll">
      <table class="ed-table act-summary-table">
        <colgroup>
          <col class="col-w-name" />
          <col class="col-w-cat" />
          <col class="col-w-time" />
          <col class="col-w-cap" />
          <col class="col-w-pts" />
          <col class="col-w-status" />
          <col class="col-w-ops" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col" class="col-name">活动名称与地点</th>
            <th scope="col" class="col-cat">类别</th>
            <th scope="col" class="col-time" :aria-sort="getAriaSort('start_time')">
              <button
                type="button"
                class="ed-sort-th-btn"
                :class="{ 'is-active': sortKey === 'start_time' }"
                title="按活动开始时间排序"
                @click="toggleSort('start_time', 'desc')"
              >
                <span class="ed-sort-th-label">活动时间</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'start_time' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'start_time' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col" class="col-cap" :aria-sort="getAriaSort('current_participants')">
              <button
                type="button"
                class="ed-sort-th-btn"
                :class="{ 'is-active': sortKey === 'current_participants' }"
                title="按报名人数排序"
                @click="toggleSort('current_participants', 'desc')"
              >
                <span class="ed-sort-th-label">名额进度</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'current_participants' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'current_participants' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col" class="num-col col-pts" :aria-sort="getAriaSort('points_reward')">
              <button
                type="button"
                class="ed-sort-th-btn is-num"
                :class="{ 'is-active': sortKey === 'points_reward' }"
                title="按活动积分排序"
                @click="toggleSort('points_reward', 'desc')"
              >
                <span class="ed-sort-th-label">积分</span>
                <span class="ed-sort-th-icons" aria-hidden="true">
                  <svg class="ed-sort-svg" width="9" height="12" viewBox="0 0 10 12" fill="none">
                    <path
                      d="M5 1.2L8.4 4.8H1.6L5 1.2Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'points_reward' && sortDir === 'asc' }"
                    />
                    <path
                      d="M5 10.8L1.6 7.2H8.4L5 10.8Z"
                      class="ed-sort-arrow"
                      :class="{ 'is-lit': sortKey === 'points_reward' && sortDir === 'desc' }"
                    />
                  </svg>
                </span>
              </button>
            </th>
            <th scope="col" class="col-status">状态</th>
            <th scope="col" class="col-ops">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(act, idx) in sortedActivities"
            :key="act.activity_id"
            :id="`activity-row-${act.activity_id}`"
            class="summary-row"
            :class="[
              getTableBarTone(act),
              {
                'is-highlighted': Number(act.activity_id) === Number(highlightedId),
                'has-live': Boolean(act.active_session),
              },
            ]"
          >
            <td class="col-name">
              <div class="tbl-title-line">
                <div class="tbl-title-main">
                  <span class="tbl-idx mono-meta tabular-nums">{{ String(idx + 1).padStart(2, '0') }}</span>
                  <button
                    type="button"
                    class="tbl-title-btn"
                    :title="act.title"
                    @click="emit('open-detail', act)"
                  >
                    {{ act.title }}
                  </button>
                </div>
                <span v-if="Number(act.is_mandatory) === 1" class="ed-tag is-accent tbl-tag">必修</span>
                <span v-if="canParticipate && isActCheckedIn(act)" class="ed-tag is-jade tbl-tag">
                  已核验
                </span>
                <span v-else-if="canParticipate && isActRegistered(act)" class="ed-tag is-tech tbl-tag">
                  已报名
                </span>
                <span
                  v-if="getLiveRemainingSeconds(act) > 0"
                  class="tbl-live-badge mono-meta tabular-nums"
                  :title="`现场签到剩余 ${formatCountdown(getLiveRemainingSeconds(act))}`"
                >
                  <Timer :size="11" aria-hidden="true" />
                  <span>{{ formatCountdown(getLiveRemainingSeconds(act)) }}</span>
                </span>
              </div>
              <div class="tbl-sub-line">
                <span class="tbl-loc truncate" :title="act.location || '待定地点'">
                  {{ act.location || '待定地点' }}
                </span>
                <span
                  v-if="(canManage || isTeacher) && act.budget_title"
                  class="tbl-budget mono-meta truncate"
                  :title="act.budget_title"
                >
                  · {{ act.budget_title }}
                </span>
              </div>

              <div v-if="act.active_session" class="tbl-checkin-bar">
                <template v-if="canManage">
                  <span class="tbl-chk-count mono-meta">
                    <template v-if="act.active_session.checkin_code">
                      口令 <strong class="tbl-live-code">{{ act.active_session.checkin_code }}</strong> ·
                    </template>
                    已签 {{ act.active_session.checked_in_count ?? 0 }} 人
                  </span>
                  <span
                    v-if="
                      canParticipate &&
                      (act.active_session.my_attendance_status || isActCheckedIn(act))
                    "
                    class="tbl-checked-ok mono-meta"
                  >
                    本人{{ getAttendanceLabel(act) }}
                  </span>
                  <button
                    v-else-if="canParticipate && isActRegistered(act)"
                    type="button"
                    class="ed-btn ed-btn--outline tbl-xs-btn"
                    :disabled="Boolean(busyMap[`chk_${act.active_session.session_id}`])"
                    @click="emit('quick-checkin', act)"
                  >
                    {{ busyMap[`chk_${act.active_session.session_id}`] ? '签到中…' : '本人快签' }}
                  </button>
                  <button
                    type="button"
                    class="ed-btn ed-btn--accent tbl-xs-btn"
                    :disabled="Boolean(busyMap[`settle_${act.active_session.session_id}`])"
                    @click="emit('settle', act)"
                  >
                    {{ busyMap[`settle_${act.active_session.session_id}`] ? '结算中…' : '结算考勤' }}
                  </button>
                </template>

                <template v-else-if="isTeacher">
                  <span class="tbl-chk-count mono-meta">
                    <template v-if="act.active_session.checkin_code">
                      口令 <strong class="tbl-live-code">{{ act.active_session.checkin_code }}</strong> ·
                    </template>
                    已签 {{ act.active_session.checked_in_count ?? 0 }} 人 · 督导只读
                  </span>
                </template>
              </div>
            </td>

            <td class="col-cat">
              <span
                class="ed-tag is-muted tbl-tag"
                :title="act.category_name || '班级活动'"
              >
                {{ shortCategoryName(act.category_name) || '班级活动' }}
              </span>
            </td>

            <td class="col-time mono-meta tabular-nums">
              <span
                class="tbl-time-text truncate"
                :title="formatDateRange(act.start_time, act.end_time, { fallback: '待定' })"
              >
                {{ formatActivityTimeRange(act) }}
              </span>
            </td>

            <td class="col-cap">
              <div
                class="tbl-cap-cell"
                :title="`已报名 ${act.current_participants ?? 0}/${act.max_participants ?? 0}（${getTableSlotHint(act)} · ${Math.round(getFillPercent(act))}%）`"
              >
                <div class="tbl-cap-meta mono-meta tabular-nums">
                  <span class="tbl-cap-ratio" :class="getTableBarTone(act)">
                    {{ act.current_participants }}/{{ act.max_participants }}
                  </span>
                  <span class="tbl-cap-hint" :class="getTableBarTone(act)">{{ getTableSlotHint(act) }}</span>
                </div>
                <div class="tbl-cap-track" aria-hidden="true">
                  <div
                    class="tbl-cap-fill"
                    :class="getTableBarTone(act)"
                    :style="{ width: `${getFillPercent(act)}%` }"
                  />
                </div>
              </div>
            </td>

            <td class="num-col col-pts">
              <span class="tbl-pts mono-meta tabular-nums">+{{ act.reward_points }}</span>
            </td>

            <td class="col-status">
              <StatusBadge
                class="tbl-status-badge"
                :tone="getActivityStatusInfo(act).tone"
                :label="getActivityStatusInfo(act).label"
                dot
                size="sm"
              />
            </td>

            <td class="col-ops">
              <div class="tbl-ops-group">
                <button
                  v-if="canParticipate && act.activity_status === 'OPEN' && getRemainingSlots(act) > 0 && !isActRegistered(act) && !isActCheckedIn(act)"
                  type="button"
                  class="ed-btn ed-btn--ink tbl-xs-btn"
                  :disabled="Boolean(busyMap[`reg_${act.activity_id}`])"
                  @click="emit('register', act)"
                >
                  {{ busyMap[`reg_${act.activity_id}`] ? '报名中…' : '报名' }}
                </button>
                <button
                  v-else-if="canParticipate && isActRegistered(act) && !isActCheckedIn(act) && isActLiveLifecycle(act)"
                  type="button"
                  class="ed-btn ed-btn--outline tbl-xs-btn"
                  :disabled="Boolean(busyMap[`cancel_${act.activity_id}`])"
                  @click="emit('cancel', act)"
                >
                  {{ busyMap[`cancel_${act.activity_id}`] ? '处理中…' : '退报' }}
                </button>
                <button
                  v-else-if="canParticipate && (act.activity_status === 'FULL' || (isActLiveLifecycle(act) && getRemainingSlots(act) <= 0)) && !isActRegistered(act) && !isActCheckedIn(act)"
                  type="button"
                  class="ed-btn ed-btn--outline tbl-btn-full-disabled tbl-xs-btn"
                  disabled
                >
                  已满
                </button>

                <button
                  v-if="canManage && !act.active_session && isActLiveLifecycle(act)"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn"
                  @click="emit('create-session', act)"
                >
                  开启签到
                </button>

                <button
                  v-if="canManage"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn"
                  title="编辑活动信息"
                  @click="emit('edit', act)"
                >
                  <Pencil :size="12" aria-hidden="true" /><span>编辑</span>
                </button>

                <button
                  v-if="canManage || act.summary_detail"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn"
                  title="撰写或查看活动总结"
                  @click="emit('open-summary', act)"
                >
                  <FileText :size="12" aria-hidden="true" /><span>{{ canManage ? (act.summary_detail ? '总结' : '写总结') : '总结' }}</span>
                </button>

                <button
                  v-if="canManage && isActLiveLifecycle(act)"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn is-warn"
                  title="取消活动"
                  @click="emit('cancel-activity', act)"
                >
                  <span>取消</span>
                </button>

                <button
                  v-if="canManage"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn is-danger"
                  title="删除活动"
                  @click="emit('delete', act)"
                >
                  <span>删除</span>
                </button>

                <button
                  v-if="canParticipate"
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn"
                  title="查看电子入场券"
                  @click="emit('open-pass', act)"
                >
                  <Ticket :size="12" aria-hidden="true" /><span>入场券</span>
                </button>

                <button
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-util-btn"
                  title="导出日程到日历 (.ics)"
                  @click="emit('add-calendar', act)"
                >
                  <CalendarPlus :size="12" aria-hidden="true" /><span>日历</span>
                </button>

                <button
                  type="button"
                  class="ed-btn ed-btn--ghost tbl-xs-btn tbl-detail-btn"
                  @click="emit('open-detail', act)"
                >
                  <span>详情</span><ArrowUpRight :size="12" aria-hidden="true" />
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.ledger-frame {
  border: 1px solid var(--hairline-strong);
  background-color: var(--bg-elevated);
  min-width: 0;
  max-width: 100%;
}

.summary-table-scroll {
  max-height: min(72vh, 760px);
  overflow: auto;
}

.act-summary-table {
  width: 100%;
  table-layout: fixed;
}

.col-w-name {
  width: auto;
}

.col-w-cat {
  width: 84px;
}

.col-w-time {
  width: 148px;
}

.col-w-cap {
  width: 132px;
}

.col-w-pts {
  width: 64px;
}

.col-w-status {
  width: 86px;
}

.col-w-ops {
  width: 236px;
}

.act-summary-table thead th {
  position: sticky;
  top: 0;
  z-index: 3;
  border-top: none;
  background-color: var(--bg-subtle);
  padding: 9px 10px;
  overflow: hidden;
  box-shadow: 0 1px 0 var(--border-brand-navy);
}

.act-summary-table thead th.col-pts {
  padding-left: 6px;
  padding-right: 8px;
}

.ed-sort-th-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  min-height: 22px;
  padding: 1px 2px;
  margin: -1px -2px;
  color: inherit;
  font: inherit;
  letter-spacing: inherit;
  cursor: pointer;
  white-space: nowrap;
  transition: color 150ms var(--ease-snap);
}

.ed-sort-th-btn.is-num {
  justify-content: flex-end;
  margin-left: auto;
}

.ed-sort-th-label {
  line-height: 1.25;
}

.ed-sort-th-icons {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ed-sort-svg {
  display: block;
}

.ed-sort-arrow {
  fill: var(--ink-faint);
  opacity: 0.48;
  transition: fill 150ms var(--ease-snap), opacity 150ms var(--ease-snap);
}

.ed-sort-th-btn:hover {
  color: var(--tech-blue);
}

.ed-sort-th-btn:hover .ed-sort-arrow:not(.is-lit) {
  fill: var(--tech-blue);
  opacity: 0.72;
}

.ed-sort-th-btn.is-active {
  color: var(--accent);
}

.ed-sort-th-btn.is-active .ed-sort-arrow {
  fill: var(--ink-faint);
  opacity: 0.28;
}

.ed-sort-th-btn.is-active .ed-sort-arrow.is-lit {
  fill: var(--accent);
  opacity: 1;
}

.ed-sort-th-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.act-summary-table tbody td {
  padding: 9px 10px;
  vertical-align: middle;
  font-size: 13.5px;
  overflow: hidden;
}

.act-summary-table thead th:first-child,
.act-summary-table tbody td:first-child {
  padding-left: 12px;
}

.act-summary-table thead th:last-child,
.act-summary-table tbody td:last-child {
  padding-right: 12px;
}

.act-summary-table tbody tr:last-child td {
  border-bottom: none;
}

.summary-row.has-live td {
  background-color: var(--jade-soft);
}

.summary-row.is-highlighted td {
  background-color: var(--accent-soft);
}

.col-name {
  min-width: 0;
}

.col-cat,
.col-status,
.col-pts {
  white-space: nowrap;
}

.col-ops {
  min-width: 0;
}

.col-time {
  white-space: nowrap;
  font-size: 12px;
  letter-spacing: 0;
  color: var(--ink-secondary);
}

.tbl-time-text {
  display: block;
  max-width: 100%;
  letter-spacing: 0;
}

.col-cap {
  min-width: 0;
}

.tbl-title-line {
  display: flex;
  align-items: center;
  gap: 4px 6px;
  flex-wrap: wrap;
  min-width: 0;
}

.tbl-title-main {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}

.tbl-idx {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-title-btn {
  min-width: 0;
  flex: 1 1 auto;
  font-family: var(--font-display);
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  line-height: 1.32;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  white-space: normal;
  word-break: break-word;
  overflow-wrap: anywhere;
  transition: color 140ms var(--ease-snap);
}

.tbl-title-btn:hover {
  color: var(--accent);
}

.tbl-tag {
  padding: 1px 6px;
  font-size: 11.5px;
  white-space: nowrap;
  flex-shrink: 0;
}

.col-cat .tbl-tag {
  letter-spacing: 0;
}

.tbl-status-badge {
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-live-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 6px;
  background-color: var(--stage-dark);
  color: var(--jade-bright);
  border: 1px solid var(--jade);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-sub-line {
  margin-top: 2px;
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  min-width: 0;
  font-size: 12px;
  color: var(--ink-secondary);
}

.tbl-loc {
  min-width: 0;
  max-width: 100%;
}

.tbl-budget {
  min-width: 0;
  max-width: 100%;
  font-size: 11.5px;
  color: var(--brass);
}

.tbl-checkin-bar {
  margin-top: 6px;
  padding: 5px 8px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  max-width: 100%;
  min-width: 0;
  background-color: var(--bg-canvas);
  border: 1px solid var(--hairline);
  border-left: 2px solid var(--jade);
}

.tbl-live-code {
  color: var(--accent);
  letter-spacing: 0.06em;
}

.tbl-checked-ok {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-chk-count {
  font-size: 11.5px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-cap-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.tbl-cap-meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px;
  min-width: 0;
  font-size: 11.5px;
}

.tbl-cap-ratio {
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-cap-hint {
  font-size: 11.5px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-cap-ratio.is-live,
.tbl-cap-hint.is-live {
  color: var(--jade);
}

.tbl-cap-ratio.is-open,
.tbl-cap-hint.is-open {
  color: var(--tech-blue);
}

.tbl-cap-ratio.is-full,
.tbl-cap-hint.is-full {
  color: var(--accent);
  font-weight: 600;
}

.tbl-cap-ratio.is-ended,
.tbl-cap-hint.is-ended {
  color: var(--ink-muted);
}

.tbl-cap-track {
  width: 100%;
  height: 5px;
  background-color: var(--bg-surface);
  border: 1px solid var(--hairline);
  overflow: hidden;
}

.tbl-cap-fill {
  height: 100%;
  background-color: var(--tech-blue);
  transition:
    width 360ms var(--ease-expo),
    background-color 160ms var(--ease-snap);
}

.tbl-cap-fill.is-live {
  background-color: var(--jade);
}

.tbl-cap-fill.is-open {
  background-color: var(--tech-blue);
}

.tbl-cap-fill.is-full {
  background-color: var(--accent);
}

.tbl-cap-fill.is-ended {
  background-color: var(--ink-muted);
}

.tbl-pts {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-ops-group {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  min-width: 0;
}

.tbl-xs-btn {
  min-height: 25px;
  padding: 0 8px;
  font-size: 11.5px;
  gap: 4px;
  white-space: nowrap;
  flex-shrink: 0;
}

.tbl-btn-full-disabled {
  background-color: var(--bg-canvas);
  color: var(--ink-muted);
  border-color: var(--hairline);
  cursor: not-allowed;
}

.tbl-util-btn {
  border-color: var(--hairline);
  background-color: var(--bg-elevated);
  color: var(--ink-secondary);
}

.tbl-util-btn:hover:not(:disabled) {
  border-color: var(--hairline-strong);
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
}

.tbl-util-btn.is-warn:hover:not(:disabled) {
  border-color: var(--brass);
  background-color: var(--brass-soft);
  color: var(--brass);
}

.tbl-util-btn.is-danger:hover:not(:disabled) {
  border-color: var(--accent);
  background-color: var(--accent-soft);
  color: var(--accent);
}

.tbl-detail-btn {
  color: var(--tech-blue);
}

@media (max-width: 1280px) {
  .act-summary-table thead th,
  .act-summary-table tbody td {
    padding: 8px 8px;
  }

  .act-summary-table thead th:first-child,
  .act-summary-table tbody td:first-child {
    padding-left: 11px;
  }

  .act-summary-table thead th:last-child,
  .act-summary-table tbody td:last-child {
    padding-right: 10px;
  }

  .col-w-cat {
    width: 78px;
  }

  .col-w-time {
    width: 140px;
  }

  .col-w-cap {
    width: 116px;
  }

  .col-w-pts {
    width: 58px;
  }

  .col-w-status {
    width: 80px;
  }

  .col-w-ops {
    width: 214px;
  }
}

@media (max-width: 1120px) {
  .act-summary-table thead th,
  .act-summary-table tbody td {
    padding: 8px 6px;
  }

  .act-summary-table thead th:first-child,
  .act-summary-table tbody td:first-child {
    padding-left: 10px;
  }

  .act-summary-table thead th:last-child,
  .act-summary-table tbody td:last-child {
    padding-right: 8px;
  }

  .col-w-cat {
    width: 76px;
  }

  .col-w-time {
    width: 132px;
  }

  .col-w-cap {
    width: 102px;
  }

  .col-w-pts {
    width: 54px;
  }

  .col-w-status {
    width: 76px;
  }

  .col-w-ops {
    width: 188px;
  }

  .col-time {
    font-size: 11.5px;
  }

  .tbl-title-btn {
    font-size: 14px;
  }

  .tbl-xs-btn {
    min-height: 24px;
    padding: 0 6px;
    font-size: 11.5px;
    gap: 3px;
  }
}

@media (max-width: 859px) {
  .act-summary-table {
    min-width: 820px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tbl-title-btn,
  .tbl-cap-fill,
  .ed-sort-th-btn,
  .ed-sort-arrow {
    transition: none;
  }
}
</style>
