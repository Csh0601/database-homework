<script setup>
import { computed, ref } from 'vue'
import {
  Search,
  RefreshCw,
  Calendar,
  Bell,
  BellRing,
  Wallet,
  Megaphone,
  Users,
  ArrowRight,
  ArrowUpRight,
  ClipboardCheck,
  MapPin,
  ChevronDown,
} from 'lucide-vue-next'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import CommitteeReminderDrawer from './CommitteeReminderDrawer.vue'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { getCappedStaggerMs, prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { useDraftingSpotlight } from '../../composables/useDraftingSpotlight'
import {
  clampNumber,
  formatMentorLabel,
  formatMoney,
  formatShortDate,
} from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'
import './workbench-shared.css'

const props = defineProps({
  overview: { type: Object, default: () => ({}) },
  workspace: { type: Object, default: () => ({}) },
  meContext: { type: Object, default: null },
  currentUser: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['navigate', 'open-search', 'refresh'])

const ov = computed(() => props.overview || {})
const ws = computed(() =>
  props.workspace && Object.keys(props.workspace).length > 0
    ? props.workspace
    : props.meContext || {},
)

const {
  resolvedUser,
  myAccountNo,
  myStudentId,
  myDisplayName,
  myPositionName,
} = useCurrentUser(() => props.currentUser || ov.value.viewer || ws.value.user)

const workbenchTitle = computed(() => {
  const hour = new Date().getHours()
  const period = hour < 6 ? '夜深了' : hour < 12 ? '上午好' : hour < 18 ? '下午好' : '晚上好'
  const clean = String(myDisplayName.value || '').trim().replace(/同学$/u, '').trim() || '班委'
  return `${period}，${clean} · 班务工作台`
})

const classNameLabel = computed(() => {
  const raw = ov.value.class_info?.class_name || ws.value.class_info?.class_name || ''
  return raw ? formatJointClassName(raw) : '2024级人工智能（IEEE荣誉班）'
})

const dutyBadgeLabel = computed(() =>
  String(
    myPositionName.value || ws.value.position_name || ov.value.viewer?.position_name || '班长',
  ).trim() || '班长',
)

const cohortList = computed(
  () => ov.value.cohort_engagement_matrix || ov.value.engagement_leaderboard || [],
)

const myOwnRecord = computed(() => {
  if (ov.value.my_affairs_record) return ov.value.my_affairs_record
  const idStr = myStudentId.value != null && myStudentId.value !== '' ? String(myStudentId.value).trim() : ''
  const noStr = String(myAccountNo.value || '').trim().toLowerCase()
  if (!idStr && !noStr) return null
  return (
    cohortList.value.find((row) => {
      const rowId = String(row.student_id ?? row.id ?? '').trim()
      const rowNo = String(row.student_no || '').trim().toLowerCase()
      return (idStr && rowId === idStr) || (noStr && rowNo === noStr)
    }) || null
  )
})

const mentorLabel = computed(() => {
  const u = resolvedUser.value || {}
  const wsUser = ws.value.user || {}
  const own = myOwnRecord.value || {}
  return formatMentorLabel(u.mentor_name || ws.value.mentor_name || wsUser.mentor_name || own.mentor_name)
})

const counselorName = computed(() => {
  const info = ov.value.class_info || {}
  const wsClass = ws.value.class_info || {}
  const u = resolvedUser.value || {}
  return String(
    info.counselor_name || wsClass.counselor_name || u.counselor_name || '陆承安',
  ).trim()
})

const opsStats = computed(() => {
  const act = ov.value.activity_stats || {}
  const gov = ov.value.governance_summary || {}
  const fund = ov.value.fund_account || {}
  const bd = ws.value.pending_breakdown || {}
  const classInfo = ov.value.class_info || ws.value.class_info || {}

  const openActivities = Number(act.open_activities ?? 0)
  const activeCheckins = Number(bd.active_checkin_sessions ?? 0)
  const personalUnreadNotices = Number(ws.value.unread_mandatory_notice_count ?? 0)
  const unreadSlots = Number(gov.unread_receipt_slots ?? bd.class_unread_receipts ?? 0)
  const balance = Number(fund.current_balance ?? 0)
  const warningThreshold = Number(fund.warning_threshold ?? 300)
  const unconfirmedFees = Number(bd.unconfirmed_fee_payments ?? 0)

  return {
    openActivities,
    activeCheckins,
    personalUnreadNotices,
    unreadSlots,
    balance,
    unconfirmedFees,
    isBalanceLow: Boolean(fund.account_id) && balance < warningThreshold,
    studentCount: Number(classInfo.student_count || cohortList.value.length || 60),
    activeCommitteeCount: Number(classInfo.active_committee_count ?? 0),
  }
})

const quickLaunchActions = [
  { key: 'activities', label: '活动组织与签到', icon: Calendar },
  { key: 'notices', label: '通知发布与催办', icon: Bell },
  { key: 'finance', label: '班费收缴与预算', icon: Wallet },
  { key: 'announcements', label: '公告与活动总结', icon: Megaphone },
]

const heroCardRef = ref(null)
const heroSpotlightRef = ref(null)
useDraftingSpotlight(heroCardRef, heroSpotlightRef, { damping: 0.16, activeOpacity: 0.65 })

const animActivityCount = useCountUp(
  () => (opsStats.value.activeCheckins > 0 ? opsStats.value.activeCheckins : opsStats.value.openActivities),
  { duration: 460 },
)
const animNoticeCount = useCountUp(
  () => (opsStats.value.unreadSlots > 0 ? opsStats.value.unreadSlots : opsStats.value.personalUnreadNotices),
  { duration: 460 },
)
const animBalance = useCountUp(() => opsStats.value.balance, { duration: 520, decimals: 2 })
const animStudentCount = useCountUp(() => opsStats.value.studentCount, { duration: 460 })

const metricTiles = computed(() => {
  const s = opsStats.value
  const noticePrimary =
    s.unreadSlots > 0
      ? `${animNoticeCount.value} 人次`
      : s.personalUnreadNotices > 0
        ? `${animNoticeCount.value} 条待签`
        : '已签齐'

  return [
    {
      id: 'tile-activities',
      accentTheme: 'navy',
      title: '开放活动与现场签到',
      value: s.activeCheckins > 0 ? `${animActivityCount.value} 场签到` : `${animActivityCount.value} 场`,
      meta: `开放 ${s.openActivities} 场 · 签到中 ${s.activeCheckins} 场`,
      icon: ClipboardCheck,
      onClick: () => navigateTo('activities'),
    },
    {
      id: 'tile-notices',
      accentTheme: 'wine',
      title: '必读通知签收督办',
      value: noticePrimary,
      meta: `本人待签 ${s.personalUnreadNotices} 条 · 未签 ${s.unreadSlots} 人次`,
      icon: Bell,
      onClick: () => navigateTo('notices'),
    },
    {
      id: 'tile-finance',
      accentTheme: 'jade',
      title: '班费专户实时结余',
      value: formatMoney(animBalance.value),
      meta: s.isBalanceLow
        ? `低于警戒线 · 待确认缴费 ${s.unconfirmedFees} 人次`
        : `待确认缴费 ${s.unconfirmedFees} 人次`,
      icon: Wallet,
      onClick: () => navigateTo('finance'),
    },
    {
      id: 'tile-roster',
      accentTheme: 'brass',
      title: '本班在籍同学',
      value: `${animStudentCount.value} 人`,
      meta:
        s.activeCommitteeCount > 0
          ? `在任班委 ${s.activeCommitteeCount} 人 · 查看班务台账`
          : '定位至本班学生事务台账',
      icon: Users,
      onClick: () => scrollToRoster(),
    },
  ]
})

const topActivities = computed(() => {
  const list = Array.isArray(ov.value.activity_stats?.spotlight_activities)
    ? ov.value.activity_stats.spotlight_activities
    : []

  return list.slice(0, 4).map((item) => {
    const current = Math.max(0, Number(item.current_participants ?? 0))
    const max = Math.max(1, Number(item.max_participants ?? 1))
    const rawPct = item.fill_rate_pct != null ? Number(item.fill_rate_pct) : (current * 100) / max
    const fillPct = Math.round(clampNumber(rawPct, 0, 100, 0))

    const isCheckinActive = Boolean(
      item.is_checkin_active ||
        item.checkin_active ||
        Number(item.active_checkin_count ?? 0) > 0 ||
        String(item.checkin_status || '').toUpperCase() === 'ACTIVE',
    )
    const rawStatus = String(item.activity_status || 'OPEN').toUpperCase()

    let statusLabel = '报名中'
    let statusTone = 'navy'
    if (isCheckinActive) {
      statusLabel = '签到中'
      statusTone = 'wine'
    } else if (rawStatus === 'FULL' || current >= max) {
      statusLabel = '已满员'
      statusTone = 'wine'
    } else if (rawStatus === 'ENDED') {
      statusLabel = '已结项'
      statusTone = 'muted'
    }

    return {
      activity_id: item.activity_id,
      title: item.title || '班级第二课堂活动',
      categoryName: item.category_name || '班级活动',
      location: item.location || '深大校区',
      dateLabel: formatShortDate(item.start_time, '待定'),
      current,
      max,
      fillPct,
      statusLabel,
      statusTone,
      barTone: statusTone === 'wine' || fillPct >= 90 ? 'wine' : 'navy',
      isMandatory: Boolean(item.is_mandatory),
    }
  })
})

const DEFAULT_BUDGET_LIMIT = 4
const showAllBudgets = ref(false)

const budgetRows = computed(() => {
  const list = Array.isArray(ov.value.budget_execution) ? ov.value.budget_execution : []
  return list
    .map((b) => {
      const planned = Math.max(0, Number(b.planned_amount ?? 0))
      const used = Math.max(0, Number(b.used_amount ?? 0))
      const remaining = b.remaining_budget != null ? Number(b.remaining_budget) : Math.max(0, planned - used)
      const rawPct =
        b.execution_rate_pct != null
          ? Number(b.execution_rate_pct)
          : planned > 0
            ? (used * 100) / planned
            : 0
      const execPct = Math.round(clampNumber(rawPct, 0, 100, 0))
      const status = String(b.approval_status || 'APPROVED').toUpperCase()

      const approvalLabel = status === 'PENDING' ? '待教师审批' : status === 'REJECTED' ? '未通过' : '已批复'
      const approvalTone = status === 'PENDING' ? 'brass' : status === 'REJECTED' ? 'wine' : 'jade'

      return {
        budget_id: b.budget_id,
        title: b.budget_title || '专项活动预算',
        category: b.budget_category || '班费预算',
        planned,
        used,
        remaining,
        execPct,
        status,
        approvalLabel,
        approvalTone,
        barTone: status === 'PENDING' ? 'brass' : execPct >= 85 ? 'wine' : 'navy',
        pendingClaims: Number(b.pending_claim_count ?? 0),
      }
    })
    .sort((a, b) => {
      const aPriority = (a.status === 'PENDING' ? 2 : 0) + (a.pendingClaims > 0 ? 1 : 0)
      const bPriority = (b.status === 'PENDING' ? 2 : 0) + (b.pendingClaims > 0 ? 1 : 0)
      if (aPriority !== bPriority) return bPriority - aPriority
      if (b.execPct !== a.execPct) return b.execPct - a.execPct
      if (b.used !== a.used) return b.used - a.used
      return b.planned - a.planned
    })
})

const hasMoreBudgets = computed(() => budgetRows.value.length > DEFAULT_BUDGET_LIMIT)

const displayedBudgetRows = computed(() =>
  showAllBudgets.value ? budgetRows.value : budgetRows.value.slice(0, DEFAULT_BUDGET_LIMIT),
)

const budgetTotals = computed(() =>
  budgetRows.value.reduce(
    (acc, row) => {
      acc.planned += row.planned
      acc.used += row.used
      acc.remaining += row.remaining
      acc.pendingClaims += row.pendingClaims
      return acc
    },
    { planned: 0, used: 0, remaining: 0, pendingClaims: 0 },
  ),
)

function getStaggerStyle(index, offsetMs = 0) {
  const delayMs = getCappedStaggerMs(index, 32, 280)
  const totalMs = prefersReducedMotion() ? 0 : offsetMs + delayMs
  return {
    '--stagger-i': index,
    animationDelay: `${totalMs}ms`,
  }
}

function navigateTo(target) {
  if (target) emit('navigate', target)
}

function scrollToRoster() {
  if (typeof document === 'undefined') return
  const target =
    document.getElementById('committee-roster-anchor') ||
    document.getElementById('student-records-panel')
  target?.scrollIntoView({
    behavior: prefersReducedMotion() ? 'auto' : 'smooth',
    block: 'start',
  })
}

const showSkeleton = computed(
  () => props.loading && !(props.overview && Object.keys(props.overview).length > 0),
)

const currentClassId = computed(() => {
  const raw =
    ov.value.class_info?.class_id ||
    ws.value.class_info?.class_id ||
    resolvedUser.value?.class_id ||
    null
  const num = Number(raw)
  return Number.isFinite(num) && num > 0 ? num : null
})

const followupDrawerOpen = ref(false)
const loadedFollowupCount = ref(null)

const followupBadgeCount = computed(() =>
  loadedFollowupCount.value !== null
    ? loadedFollowupCount.value
    : opsStats.value.unconfirmedFees + opsStats.value.unreadSlots,
)

function openFollowupDrawer() {
  followupDrawerOpen.value = true
}

function handleFollowupDigestLoaded(payload) {
  if (typeof payload?.totalPending === 'number') {
    loadedFollowupCount.value = payload.totalPending
  }
}
</script>

<template>
  <div class="wb-root">
    <div v-if="showSkeleton" class="wb-skeleton-stack" aria-label="正在加载班委工作台数据">
      <SkeletonLoader variant="kpi-row" :count="4" label="正在加载班务核心指标" />
      <SkeletonLoader variant="card-grid" :count="2" label="正在加载活动与预算概览" />
    </div>

    <template v-else>
      <section class="wb-hero-grid" aria-label="班委工作台">
        <div ref="heroCardRef" class="wb-hero-card cw-hero-card">
          <div ref="heroSpotlightRef" class="cw-hero-spotlight" aria-hidden="true" />
          <div class="wb-card-top">
            <div class="wb-chip-group">
              <span class="wb-chip is-navy" :title="classNameLabel">{{ classNameLabel }}</span>
              <span class="wb-chip is-wine" :title="dutyBadgeLabel">{{ dutyBadgeLabel }}</span>
              <span
                class="wb-chip"
                :title="`指导导师：${mentorLabel} · 辅导员：${counselorName}`"
              >
                指导导师：{{ mentorLabel }} · 辅导员：{{ counselorName }}
              </span>
            </div>

            <div class="cw-header-actions">
              <button
                type="button"
                class="cw-followup-btn"
                :class="{ 'has-pending': followupBadgeCount > 0 }"
                aria-label="打开班委一键催办清单"
                @click="openFollowupDrawer"
              >
                <BellRing :size="14" class="cw-followup-icon" aria-hidden="true" />
                <span>一键催办清单</span>
                <span v-if="followupBadgeCount > 0" class="cw-followup-badge tabular-nums">
                  {{ followupBadgeCount }}
                </span>
              </button>

              <button
                type="button"
                class="ed-icon-btn"
                :disabled="loading"
                aria-label="刷新工作台数据"
                title="刷新工作台数据"
                @click="emit('refresh')"
              >
                <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div class="wb-title-block">
            <h1 class="wb-hero-title">{{ workbenchTitle }}</h1>
            <p class="wb-hero-sub tabular-nums">
              <span>开放活动 {{ opsStats.openActivities }} 场</span>
              <span class="wb-sep" aria-hidden="true">·</span>
              <span>现场签到 {{ opsStats.activeCheckins }} 场</span>
              <span class="wb-sep" aria-hidden="true">·</span>
              <span>未签必读 {{ opsStats.unreadSlots }} 人次</span>
              <span class="wb-sep" aria-hidden="true">·</span>
              <span>待核班费 {{ opsStats.unconfirmedFees }} 人次</span>
            </p>
          </div>

          <button
            type="button"
            class="wb-search-trigger"
            aria-label="打开全局检索面板 (Ctrl+K)"
            @click="emit('open-search')"
          >
            <span class="wb-search-left">
              <Search :size="15" class="wb-search-icon" aria-hidden="true" />
              <span
                class="wb-search-placeholder"
                title="全局检索班级活动、必读通知、专项预算或本班同学姓名…"
              >
                <span class="cw-search-text-full">全局检索班级活动、必读通知、专项预算或本班同学姓名…</span>
                <span class="cw-search-text-compact">检索活动、通知、预算或同学…</span>
              </span>
            </span>
            <kbd class="wb-kbd" translate="no">Ctrl+K</kbd>
          </button>

          <div class="cw-launch-strip" role="group" aria-label="班委常用入口">
            <button
              v-for="(item, idx) in quickLaunchActions"
              :key="item.key"
              type="button"
              class="cw-launch-btn cw-stagger-item"
              :style="getStaggerStyle(idx, 16)"
              @click="navigateTo(item.key)"
            >
              <span class="cw-launch-main" :title="item.label">
                <component :is="item.icon" :size="15" class="cw-launch-icon" aria-hidden="true" />
                <span class="cw-launch-text" :title="item.label">{{ item.label }}</span>
              </span>
              <ArrowRight :size="14" class="cw-launch-arrow" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div class="wb-kpi-quad" role="group" aria-label="班务核心运行指标">
          <button
            v-for="(tile, idx) in metricTiles"
            :key="tile.id"
            type="button"
            class="wb-kpi-tile cw-kpi-tile cw-stagger-item"
            :class="`is-${tile.accentTheme}`"
            :style="getStaggerStyle(idx, 24)"
            @click="tile.onClick()"
          >
            <div class="wb-kpi-top">
              <span class="wb-kpi-label">{{ tile.title }}</span>
              <component :is="tile.icon" :size="15" class="wb-kpi-icon" aria-hidden="true" />
            </div>

            <strong class="wb-kpi-value tabular-nums">{{ tile.value }}</strong>

            <div class="wb-kpi-foot">
              <span class="wb-kpi-meta tabular-nums" :title="tile.meta">{{ tile.meta }}</span>
              <ArrowUpRight :size="14" class="wb-kpi-arrow" aria-hidden="true" />
            </div>
          </button>
        </div>
      </section>

      <section class="wb-split-grid" aria-label="近期活动与专项预算概览">
        <article class="wb-panel cw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-heading">
              <h2 class="wb-panel-title">近期活动与签到进度</h2>
              <span class="wb-panel-sub tabular-nums">
                近期 {{ topActivities.length || 4 }} 场活动 · 报名与考勤进度
              </span>
            </div>
            <button type="button" class="wb-panel-link" @click="navigateTo('activities')">
              <span>活动与签到</span>
              <ArrowRight :size="14" aria-hidden="true" />
            </button>
          </header>

          <div v-if="topActivities.length > 0" class="wb-list">
            <button
              v-for="(act, idx) in topActivities"
              :key="act.activity_id"
              type="button"
              class="wb-list-row wb-list-row--stack is-clickable cw-stagger-item"
              :style="getStaggerStyle(idx, 72)"
              @click="navigateTo('activities')"
            >
              <div class="wb-row-top">
                <div class="wb-row-title-wrap">
                  <span class="wb-row-title" :title="act.title">{{ act.title }}</span>
                  <span v-if="act.isMandatory" class="wb-badge is-wine">必修</span>
                </div>
                <span class="wb-badge" :class="`is-${act.statusTone}`">{{ act.statusLabel }}</span>
              </div>

              <div class="wb-row-meta wb-meta-inline">
                <span
                  class="wb-meta-item"
                  :title="`${act.categoryName} · ${act.location} · ${act.dateLabel}`"
                >
                  <MapPin :size="12" class="cw-meta-icon" aria-hidden="true" />
                  <span
                    class="cw-meta-text"
                    :title="`${act.categoryName} · ${act.location} · ${act.dateLabel}`"
                  >
                    {{ act.categoryName }} · {{ act.location }} · {{ act.dateLabel }}
                  </span>
                </span>
                <span class="cw-row-ratio tabular-nums">
                  {{ act.current }}/{{ act.max }} 人 ({{ act.fillPct }}%)
                </span>
              </div>

              <div class="wb-progress-track" aria-hidden="true">
                <div
                  class="wb-progress-fill cw-progress-fill"
                  :class="`is-${act.barTone}`"
                  :style="{ width: `${act.fillPct}%`, '--bar-delay': `${idx * 65}ms` }"
                />
              </div>
            </button>
          </div>

          <div v-else class="wb-empty-box">
            <p>暂无进行中的班级活动记录</p>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="navigateTo('activities')"
            >
              前往活动中心发布或查看
            </button>
          </div>

          <footer class="wb-panel-foot tabular-nums">
            <span>
              开放活动 {{ opsStats.openActivities }} 场 · 现场签到
              {{ opsStats.activeCheckins }} 场
            </span>
            <button type="button" class="wb-foot-action" @click="navigateTo('activities')">
              进入活动管理 →
            </button>
          </footer>
        </article>

        <article class="wb-panel cw-panel">
          <header class="wb-panel-head">
            <div class="wb-panel-heading">
              <h2 class="wb-panel-title">专项预算执行概览</h2>
              <span class="wb-panel-sub tabular-nums">
                共 {{ budgetRows.length }} 项专项预算 · 核定总额 {{ formatMoney(budgetTotals.planned) }}
              </span>
            </div>
            <button type="button" class="wb-panel-link" @click="navigateTo('finance')">
              <span>班费管理</span>
              <ArrowRight :size="14" aria-hidden="true" />
            </button>
          </header>

          <div v-if="budgetRows.length > 0" class="wb-list">
            <div
              v-for="(b, idx) in displayedBudgetRows"
              :key="b.budget_id"
              class="wb-list-row wb-list-row--stack cw-budget-row cw-stagger-item"
              :style="getStaggerStyle(idx, 96)"
            >
              <div class="wb-row-top">
                <div class="wb-row-title-wrap">
                  <span class="wb-row-title" :title="b.title">{{ b.title }}</span>
                  <span class="wb-badge is-muted">{{ b.category }}</span>
                </div>
                <span class="wb-badge" :class="`is-${b.approvalTone}`">{{ b.approvalLabel }}</span>
              </div>

              <div class="wb-progress-track" aria-hidden="true">
                <div
                  class="wb-progress-fill cw-progress-fill"
                  :class="`is-${b.barTone}`"
                  :style="{ width: `${b.execPct}%`, '--bar-delay': `${idx * 75}ms` }"
                />
              </div>

              <div class="wb-row-meta wb-meta-inline tabular-nums">
                <span>已用 {{ formatMoney(b.used) }} / 核定 {{ formatMoney(b.planned) }}</span>
                <span class="cw-budget-right">
                  <span v-if="b.pendingClaims > 0" class="cw-claim-pending">
                    待审报销 {{ b.pendingClaims }} 笔 ·
                  </span>
                  <strong class="cw-budget-rem">剩余 {{ formatMoney(b.remaining) }}</strong>
                </span>
              </div>
            </div>
          </div>

          <div v-if="hasMoreBudgets" class="cw-budget-toggle-bar">
            <button
              type="button"
              class="cw-budget-toggle-btn tabular-nums"
              :aria-expanded="showAllBudgets"
              @click="showAllBudgets = !showAllBudgets"
            >
              <span>{{ showAllBudgets ? `收起至重点 ${DEFAULT_BUDGET_LIMIT} 项` : `展开全部 ${budgetRows.length} 项预算` }}</span>
              <ChevronDown
                :size="14"
                class="cw-budget-toggle-icon"
                :class="{ 'is-expanded': showAllBudgets }"
                aria-hidden="true"
              />
            </button>
          </div>

          <div v-else class="wb-empty-box">
            <p>暂未编制班级专项预算条目</p>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="navigateTo('finance')"
            >
              前往班费管理编制预算
            </button>
          </div>

          <footer class="wb-panel-foot tabular-nums">
            <span>
              累计已执行 {{ formatMoney(budgetTotals.used) }} · 可用余额
              {{ formatMoney(budgetTotals.remaining) }}
            </span>
            <button type="button" class="wb-foot-action" @click="navigateTo('finance')">
              编制预算 / 提交报销 →
            </button>
          </footer>
        </article>
      </section>
    </template>

    <slot name="calendar" />

    <div id="committee-roster-anchor" class="wb-slot-anchor">
      <slot name="roster" />
    </div>

    <CommitteeReminderDrawer
      v-model="followupDrawerOpen"
      :class-id="currentClassId"
      :class-name="classNameLabel"
      @navigate="navigateTo"
      @digest-loaded="handleFollowupDigestLoaded"
    />
  </div>
</template>

<style scoped>
.cw-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

.cw-kpi-tile {
  position: relative;
}

.cw-kpi-tile::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--tech-blue) 0%,
    var(--tech-blue-bright) 58%,
    var(--brass-bright) 100%
  );
  transition:
    transform 300ms var(--ease-out-expo),
    opacity 200ms var(--ease-out-expo);
}

.cw-kpi-tile.is-wine::before {
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 58%,
    var(--brass-bright) 100%
  );
}

.cw-kpi-tile.is-jade::before {
  background: linear-gradient(
    90deg,
    var(--jade) 0%,
    var(--jade-bright) 62%,
    var(--brass-bright) 100%
  );
}

.cw-kpi-tile.is-brass::before {
  background: linear-gradient(
    90deg,
    var(--brass) 0%,
    var(--brass-bright) 68%,
    var(--accent-bright) 100%
  );
}

.cw-kpi-tile:hover::before,
.cw-kpi-tile:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.cw-kpi-tile:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.cw-panel {
  position: relative;
  transition:
    transform 220ms var(--ease-out-expo),
    border-color 200ms var(--ease-editorial),
    box-shadow 240ms var(--ease-editorial);
}

.cw-panel::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--tech-blue) 0%,
    var(--tech-blue-bright) 55%,
    var(--brass-bright) 100%
  );
  transition:
    transform 340ms var(--ease-out-expo),
    opacity 220ms var(--ease-out-expo);
}

.cw-panel:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.cw-panel:hover::before {
  opacity: 0.92;
  transform: scaleX(1);
}

.wb-chip {
  white-space: nowrap;
  flex-shrink: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.wb-row-top,
.wb-meta-inline,
.wb-panel-heading {
  min-width: 0;
}

.wb-row-title-wrap {
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.wb-row-title,
.wb-kpi-meta {
  min-width: 0;
  max-width: 100%;
}

.wb-meta-item {
  flex: 1 1 0%;
  min-width: 0;
  max-width: 100%;
}

.cw-meta-icon {
  flex-shrink: 0;
}

.cw-meta-text {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.wb-foot-action {
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-hero-card {
  position: relative;
  overflow: hidden;
  isolation: isolate;
}

.cw-hero-card::after {
  display: none;
}

.cw-hero-card > :not(.cw-hero-spotlight) {
  position: relative;
  z-index: 1;
}

.cw-hero-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    340px circle at var(--mx, 50%) var(--my, 50%),
    var(--spotlight-navy) 0%,
    var(--spotlight-warm) 36%,
    transparent 68%
  );
}

.cw-header-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.cw-followup-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 34px;
  padding: 0 11px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    transform 180ms var(--ease-out-expo),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 200ms var(--ease-out-expo);
}

.cw-followup-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1.5px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(90deg, var(--tech-blue) 0%, var(--brass-bright) 100%);
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.cw-followup-btn.has-pending {
  border-color: var(--accent-border);
  background-color: var(--surface-card);
}

.cw-followup-btn.has-pending::before {
  background: linear-gradient(90deg, var(--accent) 0%, var(--brass-bright) 100%);
}

.cw-followup-btn:hover,
.cw-followup-btn:focus-visible {
  transform: translateY(-1.5px);
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  box-shadow: var(--shadow-sm);
}

.cw-followup-btn:hover::before,
.cw-followup-btn:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.cw-followup-btn.has-pending:hover,
.cw-followup-btn.has-pending:focus-visible {
  background-color: var(--accent-soft);
  border-color: var(--accent);
}

.cw-followup-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press);
}

.cw-followup-icon {
  color: var(--accent);
  flex-shrink: 0;
  transition: transform 200ms var(--ease-editorial);
}

.cw-followup-btn:hover .cw-followup-icon {
  transform: rotate(-10deg) scale(1.06);
}

.cw-followup-badge {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  background-color: var(--accent);
  border: 1px solid var(--accent-hover);
  color: var(--ink-on-brand);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-launch-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.cw-launch-btn {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
  min-height: 38px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 200ms var(--ease-out-expo),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo);
}

.cw-launch-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  pointer-events: none;
  opacity: 0;
  transform: scaleX(0.3);
  transform-origin: left center;
  background: linear-gradient(
    90deg,
    var(--tech-blue) 0%,
    var(--tech-blue-bright) 58%,
    var(--brass-bright) 100%
  );
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 180ms var(--ease-out-expo);
}

.cw-launch-btn:hover,
.cw-launch-btn:focus-visible {
  transform: translateY(-2px);
  background-color: var(--surface-elevated);
  border-color: var(--tech-blue);
  color: var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-lift);
}

.cw-launch-btn:hover::before,
.cw-launch-btn:focus-visible::before {
  opacity: 1;
  transform: scaleX(1);
}

.cw-launch-btn:active {
  transform: translateY(0) scale(0.985);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.cw-launch-main {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-launch-text {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-launch-icon {
  color: var(--tech-blue);
  flex-shrink: 0;
  transition:
    transform 200ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.cw-launch-btn:hover .cw-launch-icon {
  transform: translateX(2px) rotate(-6deg);
}

.cw-launch-arrow {
  color: var(--ink-muted);
  flex-shrink: 0;
  transition:
    transform 200ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.cw-launch-btn:hover .cw-launch-arrow {
  color: var(--tech-blue);
  transform: translateX(3px);
}

.cw-progress-fill {
  transform-origin: left center;
  animation: cw-bar-stretch 620ms var(--ease-out-expo) var(--bar-delay, 0ms) both;
  transition:
    width 560ms var(--ease-out-expo),
    background-color 220ms var(--ease-editorial);
}

.cw-budget-row {
  transition: background-color 180ms var(--ease-editorial);
}

@keyframes cw-bar-stretch {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

.cw-row-ratio {
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-budget-right {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-claim-pending {
  color: var(--brass);
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-budget-rem {
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-budget-toggle-bar {
  display: flex;
  justify-content: center;
  padding: 10px 22px;
  border-top: 1px solid var(--border-subtle);
  background-color: var(--surface-card);
}

.cw-budget-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 30px;
  padding: 0 14px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.cw-budget-toggle-btn:hover,
.cw-budget-toggle-btn:focus-visible {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
}

.cw-budget-toggle-btn:focus-visible {
  outline: 2px solid var(--tech-blue);
  outline-offset: 2px;
}

.cw-budget-toggle-icon {
  flex-shrink: 0;
  transition: transform 200ms var(--ease-out-expo);
}

.cw-budget-toggle-icon.is-expanded {
  transform: rotate(180deg);
}

.wb-hero-sub {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
}

.wb-hero-sub > span {
  white-space: nowrap;
}

@media (max-width: 1380px) {
  .cw-launch-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.cw-search-text-compact {
  display: none;
}

@media (max-width: 600px) {
  .cw-launch-strip {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .wb-hero-sub .wb-sep {
    display: none;
  }
}

@media (max-width: 520px) {
  .cw-search-text-full {
    display: none;
  }

  .cw-search-text-compact {
    display: inline;
  }
}

@media (prefers-reduced-motion: reduce) {
  .cw-hero-spotlight {
    display: none;
  }

  .cw-stagger-item {
    animation: none;
  }

  .cw-kpi-tile::before,
  .cw-panel,
  .cw-panel::before,
  .cw-followup-btn,
  .cw-followup-btn::before,
  .cw-followup-icon,
  .cw-launch-btn,
  .cw-launch-btn::before,
  .cw-launch-icon,
  .cw-launch-arrow,
  .cw-progress-fill,
  .cw-budget-row,
  .cw-budget-toggle-btn,
  .cw-budget-toggle-icon {
    transition: none;
    animation: none;
  }

  .cw-kpi-tile:active,
  .cw-panel:hover,
  .cw-followup-btn:hover,
  .cw-followup-btn:focus-visible,
  .cw-followup-btn:active,
  .cw-followup-btn:hover .cw-followup-icon,
  .cw-launch-btn:hover,
  .cw-launch-btn:focus-visible,
  .cw-launch-btn:active,
  .cw-launch-btn:hover .cw-launch-icon,
  .cw-launch-btn:hover .cw-launch-arrow {
    transform: none;
  }
}
</style>
