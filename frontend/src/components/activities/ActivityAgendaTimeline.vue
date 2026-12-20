<script setup>
import { computed } from 'vue'
import { ArrowUpRight, Clock, MapPin, Timer, Users } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import { clampNumber, formatCountdown } from '../../utils/format'

const props = defineProps({
  activities: { type: Array, default: () => [] },
  nowTick: { type: Number, default: 0 },
  highlightedId: { type: [Number, String], default: null },
  canParticipate: { type: Boolean, default: false },
  isCommittee: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
})

const emit = defineEmits(['open-detail'])

const WEEKDAY_NAMES = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const CAT_LABELS = ['学术科创', '名企参访', '党团思政', '文体联谊', '志愿公益']

function parseLocalTime(raw) {
  if (!raw) return null
  const m = String(raw)
    .trim()
    .match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s](\d{1,2}):(\d{1,2}))?/)
  if (!m) return null
  const year = Number(m[1])
  const month = Number(m[2])
  const day = Number(m[3])
  const hour = m[4] !== undefined ? Number(m[4]) : 0
  const minute = m[5] !== undefined ? Number(m[5]) : 0
  const dt = new Date(year, month - 1, day, hour, minute)
  if (Number.isNaN(dt.getTime())) return null
  const pad = (n) => String(n).padStart(2, '0')
  const mm = pad(month)
  const dd = pad(day)
  return {
    year,
    month,
    day,
    mm,
    dd,
    hhmm: `${pad(hour)}:${pad(minute)}`,
    weekday: WEEKDAY_NAMES[dt.getDay()] || '',
    monthKey: `${year}年${mm}月`,
    timestamp: dt.getTime(),
  }
}

function getLiveRemainingSeconds(act) {
  const base = Number(act?.active_session_remaining_seconds ?? act?.active_session?.remaining_seconds)
  if (!Number.isFinite(base) || base <= 0) return 0
  const elapsed = Math.max(0, Math.floor(Number(props.nowTick) || 0))
  return Math.max(0, Math.floor(base) - elapsed)
}

function getStatusInfo(act) {
  if (act?.active_session) return { label: '签到中', tone: 'jade', dot: true }
  const st = String(act?.activity_status || '').toUpperCase()
  if (st === 'OPEN') return { label: '可报名', tone: 'jade', dot: true }
  if (st === 'FULL') return { label: '已满员', tone: 'accent', dot: false }
  if (st === 'CANCELLED') return { label: '已取消', tone: 'muted', dot: false }
  return { label: '已结束', tone: 'muted', dot: false }
}

function isClosed(act) {
  const st = String(act?.activity_status || '').toUpperCase()
  return st === 'ENDED' || st === 'CANCELLED'
}

function getToneClass(act) {
  if (act?.active_session) return 'is-live'
  const st = String(act?.activity_status || '').toUpperCase()
  if (st === 'FULL' || Number(act?.is_mandatory) === 1) return 'is-accent'
  if (st === 'OPEN') return 'is-tech'
  return 'is-muted'
}

function getFillPercent(act) {
  const raw =
    act?.fill_rate_pct != null
      ? Number(act.fill_rate_pct)
      : Number(act?.max_participants) > 0
        ? (Number(act?.current_participants || 0) * 100) / Number(act.max_participants)
        : 0
  return clampNumber(raw, 0, 100, 0)
}

function getShortCategory(act) {
  const name = String(act?.category_name || '')
  return CAT_LABELS.find((label) => name.includes(label)) || name || '班级活动'
}

function formatTimeSpan(start, end) {
  if (!start) return '时间待定'
  if (!end) return start.hhmm
  if (start.year === end.year && start.month === end.month && start.day === end.day) {
    return `${start.hhmm}–${end.hhmm}`
  }
  return `${start.mm}/${start.dd} ${start.hhmm} 至 ${end.mm}/${end.dd} ${end.hhmm}`
}

function isCheckedIn(act) {
  if (act?.my_checked_in) return true
  const reg = String(act?.my_reg_status || '').toUpperCase()
  const activeAtt = String(act?.active_session?.my_attendance_status || '').toUpperCase()
  const latestAtt = String(act?.latest_session?.my_attendance_status || '').toUpperCase()
  return (
    reg === 'CHECKED_IN' ||
    activeAtt === 'PRESENT' ||
    activeAtt === 'LATE' ||
    latestAtt === 'PRESENT' ||
    latestAtt === 'LATE'
  )
}

function isRegistered(act) {
  return String(act?.my_reg_status || '').toUpperCase() === 'REGISTERED'
}

const monthGroups = computed(() => {
  const entries = (props.activities || []).map((act) => ({
    act,
    start: parseLocalTime(act?.start_time),
    end: parseLocalTime(act?.end_time),
  }))

  entries.sort((a, b) => {
    const tsA = a.start ? a.start.timestamp : Number.MAX_SAFE_INTEGER
    const tsB = b.start ? b.start.timestamp : Number.MAX_SAFE_INTEGER
    if (tsA !== tsB) return tsA - tsB
    return Number(a.act?.activity_id || 0) - Number(b.act?.activity_id || 0)
  })

  const groupMap = new Map()
  for (const entry of entries) {
    const key = entry.start ? entry.start.monthKey : '待定排期'
    if (!groupMap.has(key)) {
      groupMap.set(key, { key, label: key, items: [] })
    }
    groupMap.get(key).items.push(entry)
  }

  return Array.from(groupMap.values()).map((group) => ({
    ...group,
    count: group.items.length,
  }))
})
</script>

<template>
  <div class="agenda-timeline" role="region" aria-label="班级活动月度日程轴">
    <section
      v-for="group in monthGroups"
      :key="group.key"
      class="agenda-month-section"
      :aria-label="`${group.label} 活动日程`"
    >
      <header class="agenda-month-header">
        <div class="month-title-wrap">
          <h3 class="agenda-month-title tabular-nums">{{ group.label }}</h3>
          <span class="agenda-month-count mono-meta tabular-nums">{{ group.count }} 场</span>
        </div>
        <span class="agenda-month-rule" aria-hidden="true" />
      </header>

      <ol class="agenda-rail-list">
        <li
          v-for="entry in group.items"
          :key="entry.act.activity_id"
          :id="`activity-row-${entry.act.activity_id}`"
          class="agenda-rail-item"
          :class="[
            getToneClass(entry.act),
            {
              'is-highlighted': Number(entry.act.activity_id) === Number(highlightedId),
              'is-closed': isClosed(entry.act),
            },
          ]"
        >
          <div class="agenda-date-stamp tabular-nums">
            <span class="stamp-date">
              {{ entry.start ? `${entry.start.mm}/${entry.start.dd}` : '--/--' }}
            </span>
            <span class="stamp-weekday">
              {{ entry.start ? entry.start.weekday : '待定' }}
            </span>
          </div>

          <div class="agenda-spine" aria-hidden="true">
            <span class="agenda-spine-line" />
            <span class="agenda-spine-node" :class="getToneClass(entry.act)" />
          </div>

          <div class="agenda-row-card">
            <div class="agenda-row-main">
              <div class="agenda-row-top">
                <StatusBadge
                  class="agenda-status-badge"
                  :tone="getStatusInfo(entry.act).tone"
                  :label="getStatusInfo(entry.act).label"
                  :dot="getStatusInfo(entry.act).dot"
                  size="sm"
                />
                <span
                  class="agenda-cat-pill"
                  :title="entry.act.category_name || getShortCategory(entry.act)"
                >
                  {{ getShortCategory(entry.act) }}
                </span>
                <span v-if="Number(entry.act.is_mandatory) === 1" class="agenda-tag is-accent">
                  必修
                </span>
                <span
                  v-if="getLiveRemainingSeconds(entry.act) > 0"
                  class="agenda-countdown-badge mono-meta tabular-nums"
                  :title="`现场签到剩余 ${formatCountdown(getLiveRemainingSeconds(entry.act))}`"
                >
                  <span class="countdown-dot" aria-hidden="true" />
                  <Timer :size="11" aria-hidden="true" />
                  <span>{{ formatCountdown(getLiveRemainingSeconds(entry.act)) }}</span>
                </span>
                <span v-if="canParticipate && isCheckedIn(entry.act)" class="agenda-tag is-jade">
                  已核验入场
                </span>
                <span
                  v-else-if="canParticipate && isRegistered(entry.act)"
                  class="agenda-tag is-jade"
                >
                  已报名
                </span>
              </div>

              <h4 class="agenda-row-heading">
                <button
                  type="button"
                  class="agenda-row-title-btn truncate"
                  :title="entry.act.title"
                  @click="emit('open-detail', entry.act)"
                >
                  {{ entry.act.title }}
                </button>
              </h4>

              <div class="agenda-row-meta">
                <span
                  class="agenda-meta-item agenda-meta-time tabular-nums"
                  :title="formatTimeSpan(entry.start, entry.end)"
                >
                  <Clock :size="13" class="agenda-meta-icon" aria-hidden="true" />
                  <span>{{ formatTimeSpan(entry.start, entry.end) }}</span>
                </span>
                <span
                  class="agenda-meta-item agenda-meta-loc"
                  :title="entry.act.location || '深圳大学沧海校区'"
                >
                  <MapPin :size="13" class="agenda-meta-icon" aria-hidden="true" />
                  <span
                    class="agenda-loc-text truncate"
                    :title="entry.act.location || '深圳大学沧海校区'"
                  >
                    {{ entry.act.location || '深圳大学沧海校区' }}
                  </span>
                </span>
                <span
                  class="agenda-meta-item agenda-seat-inline tabular-nums"
                  :title="`已报名 ${entry.act.current_participants ?? 0}/${entry.act.max_participants ?? 0}（${Math.round(getFillPercent(entry.act))}%）`"
                >
                  <Users :size="13" class="agenda-meta-icon" aria-hidden="true" />
                  <span>{{ entry.act.current_participants ?? 0 }}/{{ entry.act.max_participants ?? 0 }}</span>
                  <span class="agenda-mini-track" aria-hidden="true">
                    <span
                      class="agenda-mini-fill"
                      :class="getToneClass(entry.act)"
                      :style="{ width: `${getFillPercent(entry.act)}%` }"
                    />
                  </span>
                </span>
                <span
                  v-if="entry.act.reward_points != null"
                  class="agenda-points-chip mono-meta tabular-nums"
                >
                  +{{ entry.act.reward_points }} 分
                </span>
              </div>
            </div>

            <div class="agenda-row-actions">
              <button
                type="button"
                class="agenda-detail-btn"
                @click="emit('open-detail', entry.act)"
              >
                <span>详情</span>
                <ArrowUpRight :size="14" class="agenda-detail-arrow" aria-hidden="true" />
              </button>
            </div>
          </div>
        </li>
      </ol>
    </section>
  </div>
</template>

<style scoped>
.agenda-timeline {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.agenda-month-section {
  display: flex;
  flex-direction: column;
  background-color: var(--bg-elevated);
  border: 1px solid var(--hairline-strong);
  min-width: 0;
}

.agenda-month-header {
  position: sticky;
  top: 0;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 10px 18px;
  background-color: var(--bg-subtle);
  border-left: 3px solid var(--tech-blue);
  border-bottom: 1px solid var(--hairline-strong);
}

.month-title-wrap {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  flex-shrink: 0;
}

.agenda-month-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.01em;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-month-count {
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  background-color: var(--bg-elevated);
  border: 1px solid var(--hairline);
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-month-rule {
  flex: 1;
  height: 1px;
  background-color: var(--hairline);
}

.agenda-rail-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.agenda-rail-item {
  display: grid;
  grid-template-columns: 74px 18px minmax(0, 1fr);
  align-items: stretch;
  padding: 0 18px 0 15px;
  border-left: 3px solid transparent;
  border-bottom: 1px solid var(--hairline);
  background-color: var(--bg-elevated);
  transition: background-color 140ms var(--ease-snap);
}

.agenda-rail-item:last-child {
  border-bottom: none;
}

.agenda-rail-item:hover {
  background-color: var(--bg-canvas);
}

.agenda-rail-item.is-live {
  border-left-color: var(--jade);
  background-color: var(--jade-soft);
}

.agenda-rail-item.is-tech {
  border-left-color: var(--tech-blue);
}

.agenda-rail-item.is-accent {
  border-left-color: var(--accent);
}

.agenda-rail-item.is-closed {
  border-left-color: var(--border-strong);
  background-color: var(--bg-canvas);
}

.agenda-rail-item.is-highlighted {
  background-color: var(--accent-soft);
  outline: 1px solid var(--accent);
  outline-offset: -1px;
}

.agenda-date-stamp {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: flex-start;
  gap: 2px;
  padding: 13px 12px 13px 0;
  text-align: right;
}

.stamp-date {
  font-family: var(--font-mono);
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink-primary);
  white-space: nowrap;
}

.agenda-rail-item.is-closed .stamp-date {
  color: var(--ink-muted);
}

.stamp-weekday {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.agenda-spine {
  position: relative;
  display: flex;
  justify-content: center;
  align-items: stretch;
}

.agenda-spine-line {
  width: 1px;
  background-color: var(--hairline-strong);
}

.agenda-spine-node {
  position: absolute;
  top: 17px;
  width: 8px;
  height: 8px;
  background-color: var(--tech-blue);
  border: 1px solid var(--bg-elevated);
}

.agenda-spine-node.is-live {
  background-color: var(--jade);
}

.agenda-spine-node.is-accent {
  background-color: var(--accent);
}

.agenda-spine-node.is-tech {
  background-color: var(--tech-blue);
}

.agenda-spine-node.is-muted {
  background-color: var(--ink-muted);
}

.agenda-row-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 0 12px 14px;
  min-width: 0;
}

.agenda-row-main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  flex: 1;
}

.agenda-row-top {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.agenda-status-badge {
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-cat-pill {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-tag {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  border: 1px solid transparent;
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-tag.is-accent {
  color: var(--accent);
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
}

.agenda-tag.is-jade {
  color: var(--jade);
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
}

.agenda-countdown-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 1px 8px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--jade-bright);
  background-color: var(--stage-dark);
  border: 1px solid var(--jade);
  white-space: nowrap;
  flex-shrink: 0;
}

.countdown-dot {
  width: 5px;
  height: 5px;
  background-color: var(--jade-bright);
  flex-shrink: 0;
}

.agenda-row-heading {
  margin: 0;
  line-height: 1.35;
  min-width: 0;
}

.agenda-row-title-btn {
  display: block;
  max-width: 100%;
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  transition: color 140ms var(--ease-snap);
}

.agenda-row-title-btn:hover {
  color: var(--accent);
}

.agenda-rail-item.is-closed .agenda-row-title-btn {
  color: var(--ink-secondary);
}

.agenda-row-meta {
  display: flex;
  align-items: center;
  gap: 8px 14px;
  flex-wrap: wrap;
  min-width: 0;
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.agenda-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.agenda-meta-time {
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-meta-loc {
  min-width: 0;
  max-width: 100%;
}

.agenda-loc-text {
  min-width: 0;
}

.agenda-meta-icon {
  flex-shrink: 0;
  color: var(--ink-muted);
}

.agenda-seat-inline {
  gap: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-mini-track {
  display: inline-block;
  width: 44px;
  height: 4px;
  background-color: var(--bg-muted);
  border: 1px solid var(--hairline);
  overflow: hidden;
  flex-shrink: 0;
}

.agenda-mini-fill {
  display: block;
  height: 100%;
  background-color: var(--tech-blue);
}

.agenda-mini-fill.is-live {
  background-color: var(--jade);
}

.agenda-mini-fill.is-accent {
  background-color: var(--accent);
}

.agenda-mini-fill.is-muted {
  background-color: var(--ink-muted);
}

.agenda-points-chip {
  padding: 1px 7px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--brass);
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  white-space: nowrap;
  flex-shrink: 0;
}

.agenda-row-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.agenda-detail-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 30px;
  padding: 0 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--hairline-strong);
  color: var(--tech-blue);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.agenda-detail-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.agenda-detail-arrow {
  transition: transform 140ms var(--ease-snap);
}

.agenda-detail-btn:hover .agenda-detail-arrow {
  transform: translate(1.5px, -1.5px);
}

@media (max-width: 640px) {
  .agenda-month-header {
    padding: 9px 14px;
  }

  .agenda-rail-item {
    grid-template-columns: 58px 16px minmax(0, 1fr);
    padding: 0 14px 0 11px;
  }

  .agenda-date-stamp {
    padding: 12px 8px 12px 0;
  }

  .stamp-date {
    font-size: 13.5px;
  }

  .agenda-row-card {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    padding: 11px 0 11px 10px;
  }

  .agenda-row-actions {
    width: 100%;
  }

  .agenda-detail-btn {
    width: 100%;
    justify-content: center;
  }
}

@media (prefers-reduced-motion: reduce) {
  .agenda-rail-item,
  .agenda-row-title-btn,
  .agenda-detail-btn,
  .agenda-detail-arrow {
    transition: none;
  }

  .agenda-detail-btn:hover .agenda-detail-arrow {
    transform: none;
  }
}
</style>
