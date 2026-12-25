<script setup>
import { computed, ref, watch } from 'vue'
import {
  ArrowUpRight,
  Bell,
  Clock,
  Compass,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
} from 'lucide-vue-next'
import { getAuthInbox } from '../api/client'
import { extractErrorMessage, formatDateTime } from '../utils/format'
import { getCappedStaggerMs } from '../composables/useMotion'
import BaseDrawer from './ui/BaseDrawer.vue'
import StatusBadge from './ui/StatusBadge.vue'
import EmptyState from './ui/EmptyState.vue'
import SkeletonLoader from './ui/SkeletonLoader.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  currentUser: { type: Object, default: null },
  activeClassLabel: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'navigate', 'loaded'])

const loading = ref(false)
const refreshing = ref(false)
const errorMsg = ref('')
const inboxPayload = ref(null)
const lastLoadedAt = ref('')

let fetchSeq = 0

const CATEGORY_META = Object.freeze({
  ACTIVE_CHECKIN: { label: '活动签到', tone: 'accent' },
  OVERDUE_LEAVE_RETURN: { label: '逾期销假', tone: 'accent' },
  PENDING_LEAVE_RETURN: { label: '返校销假', tone: 'brass' },
  UNREAD_NOTICE: { label: '必读通知', tone: 'accent' },
  UNPAID_FEE: { label: '班费待缴', tone: 'brass' },
  MENTOR_CONSULTATION: { label: '导师约谈', tone: 'tech' },
  REJECTED_LEAVE: { label: '请假驳回', tone: 'muted' },
  REJECTED_CLAIM: { label: '报销驳回', tone: 'muted' },
  CLASS_ACTIVE_CHECKIN: { label: '考勤督办', tone: 'accent' },
  LOW_CONFIRM_NOTICE: { label: '通知催办', tone: 'brass' },
  FULL_ACTIVITY_WAITLIST: { label: '满员候补', tone: 'tech' },
  OVERDUE_LEAVE_ALERT: { label: '逾期告警', tone: 'accent' },
  PENDING_LEAVE_REVIEW: { label: '请假审批', tone: 'accent' },
  PENDING_CLAIM_AUDIT: { label: '报销审批', tone: 'brass' },
  PENDING_BUDGET_REVIEW: { label: '预算审批', tone: 'tech' },
  PENDING_AWARD_CANDIDATE: { label: '评优审查', tone: 'tech' },
  ACTIVITY_ATTENTION: { label: '活动关注', tone: 'jade' },
  MENTOR_CONSULT_REQUESTED: { label: '约谈待确认', tone: 'accent' },
  MENTOR_CONSULT_UPCOMING: { label: '近期约谈', tone: 'tech' },
  MENTEE_OVERDUE_LEAVE: { label: '导师逾期告警', tone: 'accent' },
  MENTEE_PENDING_LEAVE: { label: '导师请假审批', tone: 'accent' },
})

const MODULE_LABEL_MAP = Object.freeze({
  dashboard: '工作台',
  activities: '活动考勤',
  finance: '经费与班费',
  notices: '通知中心',
  leaves: '请假管理',
  voting: '评优投票',
  announcements: '公告总结',
  chronicle: '班级档案',
})

const URGENCY_GROUPS_DEF = Object.freeze([
  {
    key: 'HIGH',
    label: '紧急待办',
    hint: '需优先响应或已触发逾期提醒',
    tone: 'accent',
  },
  {
    key: 'MEDIUM',
    label: '近期关注',
    hint: '近期截止或等待推进的班务事项',
    tone: 'brass',
  },
  {
    key: 'NORMAL',
    label: '一般提醒',
    hint: '常规回溯与辅助关注事项',
    tone: 'tech',
  },
])

const resolvedRole = computed(() => {
  const fromInbox = String(inboxPayload.value?.role || '').trim().toUpperCase()
  if (fromInbox) return fromInbox
  const u = props.currentUser || {}
  const raw = String(u.role || '').trim().toUpperCase()
  if (raw === 'TEACHER' || u.is_teacher || Number(u.teacher_id) > 0) return 'TEACHER'
  if (raw === 'COMMITTEE' || u.is_committee || Number(u.committee_id) > 0) return 'COMMITTEE'
  return 'STUDENT'
})

const resolvedTeacherRoleType = computed(() => {
  const fromInbox = String(inboxPayload.value?.teacher_role_type || '').trim().toUpperCase()
  if (fromInbox) return fromInbox
  const u = props.currentUser || {}
  return String(u.teacher_role_type || u.role_type || '').trim().toUpperCase()
})

const rolePerspectiveInfo = computed(() => {
  const role = resolvedRole.value
  const classLabel = String(props.activeClassLabel || '').trim() || '当前所选年级'

  if (role === 'TEACHER') {
    if (resolvedTeacherRoleType.value === 'ACADEMIC_ADVISOR') {
      return {
        badge: '学业导师视角',
        tone: 'tech',
        description: '已自动跨三届聚合您指导名下学生的约谈预约、请假审批与逾期未销假告警，不混入非名下学生记录。',
      }
    }
    const isHead = resolvedTeacherRoleType.value === 'HEAD_TEACHER'
    return {
      badge: isHead ? '班主任视角' : '辅导员视角',
      tone: 'accent',
      description: `当前聚焦「${classLabel}」的审批队列、逾期未销假风控与本人名下待确认约谈；切换顶栏年级将自动刷新对应班级待办。`,
    }
  }

  if (role === 'COMMITTEE') {
    return {
      badge: '班委视角',
      tone: 'brass',
      description: `已聚合您本人的个人待办与「${classLabel}」进行中签到场次、低确认率通知催办及满员候补队列。`,
    }
  }

  return {
    badge: '学生个人视角',
    tone: 'jade',
    description: '仅呈现与您本人直接相关的活动签到、必读通知、待缴班费、请假销假与导师约谈提醒。',
  }
})

const items = computed(() => {
  const list = inboxPayload.value?.items
  return Array.isArray(list) ? list : []
})

const totalCount = computed(() => {
  const raw = Number(inboxPayload.value?.total_count)
  return Number.isFinite(raw) ? raw : items.value.length
})

const urgentCount = computed(() => {
  const raw = Number(inboxPayload.value?.urgent_count)
  if (Number.isFinite(raw)) return raw
  return items.value.filter((it) => String(it?.urgency || '').toUpperCase() === 'HIGH').length
})

const groupedSections = computed(() => {
  const buckets = { HIGH: [], MEDIUM: [], NORMAL: [] }
  for (const item of items.value) {
    const urg = String(item?.urgency || 'NORMAL').toUpperCase()
    if (urg === 'HIGH') buckets.HIGH.push(item)
    else if (urg === 'MEDIUM') buckets.MEDIUM.push(item)
    else buckets.NORMAL.push(item)
  }
  let flatIdx = 0
  return URGENCY_GROUPS_DEF.map((def) => ({
    ...def,
    items: buckets[def.key].map((item) => ({
      ...item,
      _staggerIdx: flatIdx++,
    })),
  })).filter((sec) => sec.items.length > 0)
})

function getInboxStaggerStyle(index) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, 28, 260)}ms` }
}

function resolveCategoryMeta(item) {
  const code = String(item?.category || '').trim().toUpperCase()
  if (CATEGORY_META[code]) return CATEGORY_META[code]
  const mod = String(item?.target_module || '').trim().toLowerCase()
  return {
    label: MODULE_LABEL_MAP[mod] || '待办提醒',
    tone: 'muted',
  }
}

function resolveTargetModuleLabel(targetModule) {
  const key = String(targetModule || '').trim().toLowerCase()
  return MODULE_LABEL_MAP[key] || '对应页面'
}

function formatItemTime(raw) {
  if (!raw) return '刚刚'
  const text = String(raw).trim()
  const parsed = new Date(text.replace(' ', 'T'))
  if (Number.isNaN(parsed.getTime())) return text.slice(0, 16)

  const diffMs = Date.now() - parsed.getTime()
  const absMin = Math.round(Math.abs(diffMs) / 60000)

  if (absMin < 1) return '刚刚'
  if (diffMs >= 0 && absMin < 60) return `${absMin} 分钟前`
  if (diffMs >= 0 && absMin < 1440) return `${Math.floor(absMin / 60)} 小时前`
  if (diffMs < 0 && absMin < 60) return `${absMin} 分钟后`
  if (diffMs < 0 && absMin < 1440) return `${Math.ceil(absMin / 60)} 小时后`

  return formatDateTime(text).slice(5, 16)
}

function normalizeTargetQuery(rawQuery) {
  if (!rawQuery || typeof rawQuery !== 'object') return {}
  const next = { ...rawQuery }
  if ('overdue_only' in next && next.overdueOnly === undefined) {
    next.overdueOnly = Boolean(next.overdue_only)
  }
  if ('overdue' in next && next.overdueOnly === undefined) {
    next.overdueOnly = Boolean(next.overdue)
  }
  if (typeof next.q === 'string' && next.search === undefined) {
    next.search = next.q
  }
  return next
}

function handleSelectItem(item) {
  if (!item) return
  const targetModule = String(item.target_module || 'dashboard').trim().toLowerCase()
  const targetQuery = normalizeTargetQuery(item.target_query)
  emit('update:modelValue', false)
  emit('navigate', targetModule, targetQuery)
}

async function loadInbox({ manual = false } = {}) {
  const seq = ++fetchSeq
  if (manual && inboxPayload.value) {
    refreshing.value = true
  } else {
    loading.value = true
  }
  errorMsg.value = ''

  try {
    const res = await getAuthInbox()
    if (seq !== fetchSeq) return
    inboxPayload.value = res || { items: [], total_count: 0, urgent_count: 0 }
    const now = new Date()
    const hh = String(now.getHours()).padStart(2, '0')
    const mm = String(now.getMinutes()).padStart(2, '0')
    const ss = String(now.getSeconds()).padStart(2, '0')
    lastLoadedAt.value = `${hh}:${mm}:${ss}`
    emit('loaded', {
      totalCount: Number(res?.total_count ?? (Array.isArray(res?.items) ? res.items.length : 0)),
      urgentCount: Number(res?.urgent_count ?? 0),
    })
  } catch (err) {
    if (seq !== fetchSeq) return
    errorMsg.value = extractErrorMessage(err, '加载站内待办中心失败，请稍后重试')
  } finally {
    if (seq === fetchSeq) {
      loading.value = false
      refreshing.value = false
    }
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      loadInbox({ manual: Boolean(inboxPayload.value) })
    }
  },
  { immediate: true },
)

watch(
  () => props.activeClassLabel,
  () => {
    if (props.modelValue) {
      loadInbox({ manual: true })
    }
  },
)

defineExpose({
  refresh: () => loadInbox({ manual: true }),
})
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    title="站内待办中心"
    subtitle="按当前身份权限实时聚合待处理事项，点击条目直达目标页面"
    width="500px"
    aria-label="站内待办中心抽屉"
    @update:model-value="(val) => emit('update:modelValue', val)"
  >
    <template #header-actions>
      <button
        type="button"
        class="inbox-refresh-btn"
        :class="{ 'is-spinning': loading || refreshing }"
        :disabled="loading || refreshing"
        aria-label="刷新待办清单"
        title="手动刷新待办清单"
        @click="loadInbox({ manual: true })"
      >
        <RefreshCw :size="14" :stroke-width="2.1" class="inbox-refresh-icon" aria-hidden="true" />
        <span>刷新</span>
      </button>
    </template>

    <div class="inbox-drawer-content">
      <section class="inbox-perspective-card" aria-label="当前角色待办视角">
        <div class="inbox-perspective-head">
          <div class="inbox-perspective-title-row">
            <Compass :size="14" :stroke-width="2.1" class="inbox-perspective-icon" aria-hidden="true" />
            <StatusBadge :tone="rolePerspectiveInfo.tone" size="sm" :label="rolePerspectiveInfo.badge" />
          </div>
          <span v-if="lastLoadedAt" class="inbox-sync-time tabular-nums">
            同步于 {{ lastLoadedAt }}
          </span>
        </div>
        <p class="inbox-perspective-desc">
          {{ rolePerspectiveInfo.description }}
        </p>

        <div class="inbox-kpi-strip" aria-label="待办计数摘要">
          <div class="inbox-kpi-cell">
            <span class="inbox-kpi-label">全部待办</span>
            <strong class="inbox-kpi-value tabular-nums">{{ totalCount }}</strong>
          </div>
          <div class="inbox-kpi-cell" :class="{ 'is-alert': urgentCount > 0 }">
            <span class="inbox-kpi-label">紧急待办</span>
            <strong class="inbox-kpi-value tabular-nums">{{ urgentCount }}</strong>
          </div>
          <div class="inbox-kpi-cell">
            <span class="inbox-kpi-label">常规跟进</span>
            <strong class="inbox-kpi-value tabular-nums">{{ Math.max(totalCount - urgentCount, 0) }}</strong>
          </div>
        </div>
      </section>

      <div v-if="loading && !inboxPayload" class="inbox-state-block">
        <SkeletonLoader variant="list" :count="5" label="正在加载站内待办中心" />
      </div>

      <div v-else-if="errorMsg" class="inbox-error-box" role="alert">
        <div class="inbox-error-head">
          <AlertCircle :size="16" :stroke-width="2.1" aria-hidden="true" />
          <strong>待办数据拉取受阻</strong>
        </div>
        <p class="inbox-error-text">{{ errorMsg }}</p>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="loadInbox({ manual: true })"
        >
          重新拉取
        </button>
      </div>

      <div v-else-if="groupedSections.length === 0" class="inbox-state-block">
        <EmptyState
          variant="document"
          bordered
          compact
          code="ALL CLEAR"
          title="当前暂无待办与告警事项"
          description="您的待办队列已全部清空，有新的审批、签到、通知或约谈动态时将自动汇聚于此。"
        >
          <template #icon>
            <CheckCircle2 :size="26" :stroke-width="1.8" class="inbox-empty-ok-icon" aria-hidden="true" />
          </template>
        </EmptyState>
      </div>

      <div v-else class="inbox-groups" :class="{ 'is-refreshing': refreshing }">
        <section
          v-for="group in groupedSections"
          :key="group.key"
          class="inbox-group"
          :class="`is-urgency-${group.key.toLowerCase()}`"
          :aria-label="`${group.label}（${group.items.length} 条）`"
        >
          <header class="inbox-group-header">
            <div class="inbox-group-title-wrap">
              <span
                class="inbox-urgency-dot"
                :class="`is-${group.tone}`"
                aria-hidden="true"
              ></span>
              <h3 class="inbox-group-title">{{ group.label }}</h3>
              <span class="inbox-group-hint">{{ group.hint }}</span>
            </div>
            <span class="inbox-group-count tabular-nums">{{ group.items.length }}</span>
          </header>

          <ul class="inbox-item-list" role="list">
            <li
              v-for="item in group.items"
              :key="item.id"
              class="inbox-item-li inbox-card-stagger"
              :style="getInboxStaggerStyle(item._staggerIdx)"
            >
              <button
                type="button"
                class="inbox-item-btn"
                :class="{ 'is-urgent': group.key === 'HIGH' }"
                @click="handleSelectItem(item)"
              >
                <div class="inbox-item-main">
                  <div class="inbox-item-top">
                    <StatusBadge
                      :tone="resolveCategoryMeta(item).tone"
                      size="sm"
                      :label="resolveCategoryMeta(item).label"
                    />
                    <span
                      class="inbox-item-time tabular-nums"
                      :title="item.created_at ? formatDateTime(item.created_at) : ''"
                    >
                      <Clock :size="12" :stroke-width="2" aria-hidden="true" />
                      <span>{{ formatItemTime(item.created_at) }}</span>
                    </span>
                  </div>

                  <div class="inbox-item-title">{{ item.title }}</div>
                  <p v-if="item.subtitle" class="inbox-item-subtitle">{{ item.subtitle }}</p>

                  <div class="inbox-item-foot">
                    <span class="inbox-item-dest">
                      直达 {{ resolveTargetModuleLabel(item.target_module) }}
                    </span>
                  </div>
                </div>

                <span class="inbox-item-arrow" aria-hidden="true">
                  <ArrowUpRight :size="16" :stroke-width="2" />
                </span>
              </button>
            </li>
          </ul>
        </section>
      </div>
    </div>

    <template #footer>
      <div class="inbox-drawer-footer-bar">
        <span class="inbox-footer-note">
          <Bell :size="13" :stroke-width="2" aria-hidden="true" />
          <span>点击任一条目即可定位对应业务视图与筛选上下文</span>
        </span>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="emit('update:modelValue', false)"
        >
          关闭
        </button>
      </div>
    </template>
  </BaseDrawer>
</template>

<style scoped>
.inbox-refresh-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--border-default);
  background-color: rgba(255, 255, 255, 0.78);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), var(--shadow-xs);
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.inbox-refresh-btn:hover:not(:disabled) {
  background-color: #FFFFFF;
  border-color: var(--border-brand-wine);
  color: var(--accent);
}

.inbox-refresh-btn:disabled {
  opacity: 0.65;
  cursor: wait;
}

.inbox-refresh-icon {
  flex-shrink: 0;
}

.inbox-refresh-btn.is-spinning .inbox-refresh-icon {
  animation: inboxSpin 820ms linear infinite;
}

@keyframes inboxSpin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.inbox-drawer-content {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.inbox-perspective-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  background: linear-gradient(180deg, #FAFBFD 0%, var(--bg-subtle) 100%);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
}

.inbox-perspective-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.inbox-perspective-title-row {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.inbox-perspective-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
}

.inbox-sync-time {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}

.inbox-perspective-desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.inbox-kpi-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-top: 1px solid var(--border-default);
  border-left: 1px solid var(--border-default);
  margin-top: 2px;
}

.inbox-kpi-cell {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  padding: 8px 11px;
  background-color: var(--surface-card);
  border-right: 1px solid var(--border-default);
  border-bottom: 1px solid var(--border-default);
}

.inbox-kpi-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
}

.inbox-kpi-value {
  font-family: var(--font-mono);
  font-size: 16px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink-primary);
}

.inbox-kpi-cell.is-alert {
  background-color: var(--accent-soft);
}

.inbox-kpi-cell.is-alert .inbox-kpi-label,
.inbox-kpi-cell.is-alert .inbox-kpi-value {
  color: var(--accent);
}

.inbox-state-block {
  padding-top: 4px;
}

.inbox-empty-ok-icon {
  color: var(--jade);
}

.inbox-error-box {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  background-color: var(--danger-soft);
  color: var(--accent-ink);
}

.inbox-error-head {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-weight: 700;
}

.inbox-error-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-secondary);
}

.inbox-groups {
  display: flex;
  flex-direction: column;
  gap: 18px;
  transition: opacity 160ms var(--ease-editorial);
}

.inbox-groups.is-refreshing {
  opacity: 0.72;
}

.inbox-group {
  display: flex;
  flex-direction: column;
  gap: 0;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
}

.inbox-group.is-urgency-high {
  border-top: 2px solid var(--accent);
}

.inbox-group.is-urgency-medium {
  border-top: 2px solid var(--brass);
}

.inbox-group.is-urgency-normal {
  border-top: 2px solid var(--tech-blue);
}

.inbox-group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
}

.inbox-group-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex-wrap: wrap;
}

.inbox-urgency-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.inbox-urgency-dot.is-accent {
  background-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(122, 12, 53, 0.14);
}

.inbox-urgency-dot.is-brass {
  background-color: var(--brass);
  box-shadow: 0 0 0 3px rgba(138, 106, 47, 0.14);
}

.inbox-urgency-dot.is-tech {
  background-color: var(--tech-blue);
  box-shadow: 0 0 0 3px rgba(24, 47, 83, 0.14);
}

.inbox-group-title {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.2;
}

.inbox-group-hint {
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.3;
}

.inbox-group-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-primary);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  flex-shrink: 0;
}

@keyframes inboxCardReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 10px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.inbox-card-stagger {
  animation: inboxCardReveal 280ms var(--ease-out-expo) backwards;
  animation-delay: var(--stagger-delay, 0ms);
}

.inbox-item-list {
  list-style: none;
  margin: 0;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  background-color: var(--bg-canvas);
}

.inbox-item-li {
  min-width: 0;
}

.inbox-item-btn {
  position: relative;
  width: 100%;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 13px;
  text-align: left;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-xs);
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    box-shadow 240ms var(--ease-out-expo),
    transform 240ms var(--ease-out-expo);
}

.inbox-item-btn::before {
  content: '';
  position: absolute;
  top: -1px;
  left: -1px;
  right: -1px;
  height: 2px;
  background: linear-gradient(90deg, var(--tech-blue) 0%, var(--brass-bright) 100%);
  transform: scaleX(0);
  transform-origin: left center;
  opacity: 0;
  pointer-events: none;
  transition:
    transform 260ms var(--ease-out-expo),
    opacity 180ms var(--ease-editorial);
}

.inbox-item-btn.is-urgent {
  border-color: var(--accent-border);
  border-top: 2px solid var(--accent);
  background-color: rgba(246, 239, 242, 0.56);
}

.inbox-item-btn.is-urgent::before {
  top: -2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 60%, var(--brass-bright) 100%);
}

.inbox-item-btn:hover {
  background-color: var(--surface-elevated);
  border-color: var(--border-brand-navy);
  transform: translate3d(0, -2px, 0);
  box-shadow: var(--shadow-card-lift);
}

.inbox-item-btn:hover::before {
  transform: scaleX(1);
  opacity: 1;
}

.inbox-item-btn.is-urgent:hover {
  background-color: var(--accent-soft);
  border-color: var(--border-brand-wine);
  border-top-color: var(--accent);
}

.inbox-item-btn:active {
  transform: translate3d(0, 0, 0) scale(0.992);
  box-shadow: var(--shadow-xs);
}

.inbox-item-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.inbox-item-main {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.inbox-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.inbox-item-time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.inbox-item-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.42;
  color: var(--ink-primary);
  word-break: break-word;
}

.inbox-item-btn:hover .inbox-item-title {
  color: var(--accent);
}

.inbox-item-subtitle {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--ink-secondary);
  word-break: break-word;
}

.inbox-item-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.inbox-item-dest {
  font-size: 12px;
  font-weight: 600;
  color: var(--tech-blue);
  letter-spacing: 0.01em;
}

.inbox-item-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  margin-top: 2px;
  flex-shrink: 0;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-subtle);
  color: var(--ink-secondary);
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
}

.inbox-item-btn:hover .inbox-item-arrow {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
  transform: translateX(3px);
}

.inbox-drawer-footer-bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.inbox-footer-note {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-muted);
  min-width: 0;
}

@media (prefers-reduced-motion: reduce) {
  .inbox-refresh-btn.is-spinning .inbox-refresh-icon,
  .inbox-card-stagger {
    animation: none;
  }

  .inbox-refresh-btn,
  .inbox-groups,
  .inbox-item-btn,
  .inbox-item-btn::before,
  .inbox-item-arrow {
    transition-duration: 0.01ms !important;
  }

  .inbox-item-btn:hover,
  .inbox-item-btn:active,
  .inbox-item-btn:hover .inbox-item-arrow {
    transform: none;
  }
}
</style>
