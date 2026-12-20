<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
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
  Copy,
  Check,
  CheckCircle2,
} from 'lucide-vue-next'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import BaseDrawer from '../ui/BaseDrawer.vue'
import { fetchFollowupDigest, pushToast } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { prefersReducedMotion, useCountUp } from '../../composables/useMotion'
import { useDraftingSpotlight } from '../../composables/useDraftingSpotlight'
import {
  clampNumber,
  cleanBookTitle,
  extractErrorMessage,
  formatDateTime,
  formatMentorLabel,
  formatMoney,
  formatShortDate,
} from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'
import { buildNoticeReminderText, copyTextWithFallback } from '../../utils/reminderCopy'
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
useDraftingSpotlight(heroCardRef, heroSpotlightRef, { damping: 0.16, activeOpacity: 1 })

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

const budgetRows = computed(() => {
  const list = Array.isArray(ov.value.budget_execution) ? ov.value.budget_execution : []
  return list.map((b) => {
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
      approvalLabel,
      approvalTone,
      barTone: status === 'PENDING' ? 'brass' : execPct >= 85 ? 'wine' : 'navy',
      pendingClaims: Number(b.pending_claim_count ?? 0),
    }
  })
})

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
const followupLoading = ref(false)
const followupError = ref('')
const digestLoaded = ref(false)
const activeFollowupTab = ref('fees')
const digest = ref({ unpaid_fees: [], unread_notices: [] })

const copiedFee = ref(false)
const copiedNoticeIds = ref({})
let digestReqSeq = 0
let copiedFeeTimer = null
const copiedNoticeTimers = new Map()

const allFollowupCleared = computed(
  () =>
    digestLoaded.value &&
    digest.value.unpaid_fees.length === 0 &&
    digest.value.unread_notices.length === 0,
)

const totalUnreadNoticeStudents = computed(() =>
  digest.value.unread_notices.reduce(
    (sum, item) =>
      sum + (Array.isArray(item.unread_students) ? item.unread_students.length : Number(item.unread_count || 0)),
    0,
  ),
)

const followupBadgeCount = computed(() =>
  digestLoaded.value
    ? digest.value.unpaid_fees.length + totalUnreadNoticeStudents.value
    : opsStats.value.unconfirmedFees + opsStats.value.unreadSlots,
)

const followupDrawerSubtitle = computed(
  () => `${classNameLabel.value} · 未缴班费与未签必读通知实时汇总`,
)

const unpaidFeeTotalAmount = computed(() =>
  digest.value.unpaid_fees.reduce((sum, item) => sum + Number(item.amount_due || 0), 0),
)

const unpaidBatchTitle = computed(() => {
  const raw = digest.value.unpaid_fees[0]?.batch_title
  return raw ? cleanBookTitle(raw) : '当前进行中班费收缴批次'
})

async function loadFollowupDigest() {
  const seq = ++digestReqSeq
  followupLoading.value = true
  followupError.value = ''
  try {
    const res = await fetchFollowupDigest(currentClassId.value)
    if (seq !== digestReqSeq) return
    const unpaidFees = Array.isArray(res?.unpaid_fees) ? res.unpaid_fees : []
    const unreadNotices = Array.isArray(res?.unread_notices) ? res.unread_notices : []
    digest.value = {
      unpaid_fees: unpaidFees,
      unread_notices: unreadNotices,
    }
    digestLoaded.value = true
    if (activeFollowupTab.value === 'fees' && unpaidFees.length === 0 && unreadNotices.length > 0) {
      activeFollowupTab.value = 'notices'
    } else if (activeFollowupTab.value === 'notices' && unreadNotices.length === 0 && unpaidFees.length > 0) {
      activeFollowupTab.value = 'fees'
    }
  } catch (err) {
    if (seq !== digestReqSeq) return
    followupError.value = extractErrorMessage(err, '获取一键催办清单失败，请稍后重试') || ''
  } finally {
    if (seq === digestReqSeq) followupLoading.value = false
  }
}

function openFollowupDrawer() {
  followupDrawerOpen.value = true
  loadFollowupDigest()
}

function navigateAndClose(target) {
  followupDrawerOpen.value = false
  navigateTo(target)
}

function extractDormBuilding(rawDorm) {
  const cleaned = String(rawDorm || '').trim()
  if (!cleaned || cleaned === '—' || cleaned === '-' || cleaned === '未填' || cleaned === '未填宿舍') {
    return '未登记宿舍'
  }
  const dongMatch = cleaned.match(/^(.+?[栋幢座楼院])/u)
  if (dongMatch?.[1]) return dongMatch[1].trim()
  return cleaned.replace(/[-－—\s]*\d+[A-Za-z0-9\-]*$/u, '').trim() || cleaned
}

function buildFeeReminderByBuildingText(unpaidList) {
  const list = Array.isArray(unpaidList) ? unpaidList : []
  const batchTitle = cleanBookTitle(list[0]?.batch_title || '本学期班费')
  if (list.length === 0) {
    return `各位同学好，「${batchTitle}」目前已全员交齐，谢谢大家配合！`
  }

  const buildingMap = new Map()
  for (const item of list) {
    const building = extractDormBuilding(item?.dorm_room)
    if (!buildingMap.has(building)) buildingMap.set(building, [])
    buildingMap.get(building).push(item)
  }

  const collator = new Intl.Collator('zh-Hans-CN', { numeric: true, sensitivity: 'base' })
  const sortedBuildings = Array.from(buildingMap.entries()).sort(([a], [b]) => {
    if (a === '未登记宿舍') return 1
    if (b === '未登记宿舍') return -1
    return collator.compare(a, b)
  })

  const lines = [
    `各位同学好，「${batchTitle}」目前还有 ${list.length} 位同学待完成缴费，烦请同楼栋室友帮忙顺手提醒一下：`,
    '',
  ]

  for (const [building, members] of sortedBuildings) {
    const sortedMembers = [...members].sort((a, b) =>
      collator.compare(String(a.dorm_room || a.student_no || ''), String(b.dorm_room || b.student_no || '')),
    )
    const memberText = sortedMembers
      .map((m) => {
        const name = String(m.student_name || '同学').trim()
        const rawDorm = String(m.dorm_room || '').trim()
        const roomLabel = (rawDorm.startsWith(building) ? rawDorm.slice(building.length).trim() : rawDorm) || rawDorm
        const dueLabel = formatMoney(m.amount_due ?? 0)
        return roomLabel ? `${name}（${roomLabel}，${dueLabel}）` : `${name}（${dueLabel}）`
      })
      .join('、')
    lines.push(`· ${building}（${sortedMembers.length}人）：${memberText}`)
  }

  lines.push('', '大家完成缴费后可在班费管理页查看核销状态，有特殊情况随时联系生活委员或班长，谢谢大家配合！')
  return lines.join('\n')
}

async function copyFeeReminderByBuilding() {
  const unpaidCount = digest.value.unpaid_fees.length
  const ok = await copyTextWithFallback(buildFeeReminderByBuildingText(digest.value.unpaid_fees))
  if (ok) {
    copiedFee.value = true
    if (copiedFeeTimer) clearTimeout(copiedFeeTimer)
    copiedFeeTimer = setTimeout(() => {
      copiedFee.value = false
    }, 2400)
    pushToast({
      type: 'success',
      title: unpaidCount > 0 ? '已复制分楼栋催办话术' : '已复制全员交齐致谢文案',
      message:
        unpaidCount > 0
          ? `已整理 ${unpaidCount} 位待缴同学的分楼栋提醒名单`
          : '可直接粘贴至班级群感谢大家配合',
    })
  } else {
    pushToast({
      type: 'warning',
      title: '未能自动复制',
      message: '当前环境剪贴板受限，请前往班费管理页查看名单',
    })
  }
}

async function copyNoticeUnreadReminder(notice) {
  if (!notice) return
  const key = String(notice.notice_id)
  const text = buildNoticeReminderText({
    notice,
    unreadList: Array.isArray(notice.unread_students) ? notice.unread_students : [],
  })
  const ok = await copyTextWithFallback(text)
  if (ok) {
    copiedNoticeIds.value = { ...copiedNoticeIds.value, [key]: true }
    const prevTimer = copiedNoticeTimers.get(key)
    if (prevTimer) clearTimeout(prevTimer)
    copiedNoticeTimers.set(
      key,
      setTimeout(() => {
        const next = { ...copiedNoticeIds.value }
        delete next[key]
        copiedNoticeIds.value = next
        copiedNoticeTimers.delete(key)
      }, 2400),
    )
    pushToast({
      type: 'success',
      title: '已复制未读提醒名单',
      message: `已复制《${cleanBookTitle(notice.title || '班级通知')}》未签收提醒文案`,
    })
  } else {
    pushToast({
      type: 'warning',
      title: '未能自动复制',
      message: '当前环境剪贴板受限，请前往通知中心操作',
    })
  }
}

onBeforeUnmount(() => {
  if (copiedFeeTimer) clearTimeout(copiedFeeTimer)
  for (const timer of copiedNoticeTimers.values()) {
    clearTimeout(timer)
  }
  copiedNoticeTimers.clear()
})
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
                全局检索班级活动、必读通知、专项预算或本班同学姓名…
              </span>
            </span>
            <kbd class="wb-kbd" translate="no">Ctrl+K</kbd>
          </button>

          <div class="cw-launch-strip" role="group" aria-label="班委常用入口">
            <button
              v-for="item in quickLaunchActions"
              :key="item.key"
              type="button"
              class="cw-launch-btn"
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
            v-for="tile in metricTiles"
            :key="tile.id"
            type="button"
            class="wb-kpi-tile"
            :class="`is-${tile.accentTheme}`"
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
        <article class="wb-panel">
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
              class="wb-list-row wb-list-row--stack is-clickable"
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
        </article>

        <article class="wb-panel">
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
              v-for="(b, idx) in budgetRows"
              :key="b.budget_id"
              class="wb-list-row wb-list-row--stack cw-budget-row"
            >
              <div class="wb-row-top">
                <div class="wb-row-title-wrap">
                  <span class="wb-row-title" :title="b.title">{{ b.title }}</span>
                  <span class="wb-badge is-muted">{{ b.category }}</span>
                </div>
                <span class="wb-badge" :class="`is-${b.approvalTone}`">{{ b.approvalLabel }}</span>
              </div>

              <div class="wb-progress-track cw-budget-track" aria-hidden="true">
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

    <BaseDrawer
      v-model="followupDrawerOpen"
      title="班委一键催办清单"
      :subtitle="followupDrawerSubtitle"
      width="580px"
    >
      <template #header-actions>
        <button
          type="button"
          class="ed-icon-btn"
          :disabled="followupLoading"
          aria-label="刷新催办清单"
          title="刷新催办清单"
          @click="loadFollowupDigest"
        >
          <RefreshCw :size="15" :class="{ 'is-spinning': followupLoading }" aria-hidden="true" />
        </button>
      </template>

      <div v-if="followupLoading" class="wb-skeleton-stack">
        <SkeletonLoader variant="list" :count="4" label="正在加载一键催办清单" />
      </div>

      <div v-else-if="followupError" class="cw-drawer-error" role="alert">
        <p class="cw-drawer-error-text">{{ followupError }}</p>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          @click="loadFollowupDigest"
        >
          重新加载
        </button>
      </div>

      <div v-else class="cw-drawer-content">
        <div v-if="allFollowupCleared" class="cw-all-clear-banner" role="status">
          <CheckCircle2 :size="16" class="cw-all-clear-icon" aria-hidden="true" />
          <span>全班班费与必读通知已全部清零，暂无待催办事项</span>
        </div>

        <div class="cw-drawer-tabs" role="tablist" aria-label="催办分类切换">
          <button
            type="button"
            role="tab"
            class="cw-drawer-tab"
            :class="{ 'is-active': activeFollowupTab === 'fees' }"
            :aria-selected="activeFollowupTab === 'fees'"
            :title="`未缴班费 (${digest.unpaid_fees.length})`"
            @click="activeFollowupTab = 'fees'"
          >
            <Wallet :size="14" class="cw-tab-icon" aria-hidden="true" />
            <span class="cw-tab-label tabular-nums">未缴班费 ({{ digest.unpaid_fees.length }})</span>
          </button>
          <button
            type="button"
            role="tab"
            class="cw-drawer-tab"
            :class="{ 'is-active': activeFollowupTab === 'notices' }"
            :aria-selected="activeFollowupTab === 'notices'"
            :title="`未签必读通知 (${digest.unread_notices.length})`"
            @click="activeFollowupTab = 'notices'"
          >
            <Bell :size="14" class="cw-tab-icon" aria-hidden="true" />
            <span class="cw-tab-label tabular-nums">未签必读通知 ({{ digest.unread_notices.length }})</span>
          </button>
        </div>

        <div
          v-if="activeFollowupTab === 'fees'"
          role="tabpanel"
          aria-label="未缴班费名单"
          class="cw-tab-panel"
        >
          <div v-if="digest.unpaid_fees.length === 0" class="cw-drawer-empty">
            <div class="cw-empty-seal" aria-hidden="true">
              <CheckCircle2 :size="22" :stroke-width="1.9" />
            </div>
            <p class="cw-drawer-empty-title">全员已缴齐</p>
            <p class="cw-drawer-empty-desc">
              当前进行中的班费批次暂无待缴同学，可前往班费管理核对账本或发起新批次。
            </p>
            <div class="cw-empty-actions">
              <button
                type="button"
                class="cw-copy-btn"
                :class="{ 'is-copied': copiedFee }"
                aria-live="polite"
                @click="copyFeeReminderByBuilding"
              >
                <Check v-if="copiedFee" :size="14" class="cw-copy-check" aria-hidden="true" />
                <Copy v-else :size="14" aria-hidden="true" />
                <span>{{ copiedFee ? '已复制致谢文案' : '复制收齐致谢文案' }}</span>
              </button>
              <button
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                @click="navigateAndClose('finance')"
              >
                前往班费管理 →
              </button>
            </div>
          </div>

          <template v-else>
            <div class="cw-digest-summary">
              <div class="wb-panel-heading">
                <span class="cw-digest-batch-title" :title="unpaidBatchTitle">
                  {{ unpaidBatchTitle }}
                </span>
                <span class="wb-row-meta tabular-nums">
                  待缴 {{ digest.unpaid_fees.length }} 人 · 合计应缴
                  {{ formatMoney(unpaidFeeTotalAmount) }}
                </span>
              </div>

              <div class="cw-digest-toolbar">
                <button
                  type="button"
                  class="cw-copy-btn"
                  :class="{ 'is-copied': copiedFee }"
                  aria-live="polite"
                  @click="copyFeeReminderByBuilding"
                >
                  <Check v-if="copiedFee" :size="14" class="cw-copy-check" aria-hidden="true" />
                  <Copy v-else :size="14" aria-hidden="true" />
                  <span>{{ copiedFee ? '已复制话术' : '复制分楼栋催办话术' }}</span>
                </button>
                <button
                  type="button"
                  class="wb-foot-action"
                  @click="navigateAndClose('finance')"
                >
                  前往班费管理确认 →
                </button>
              </div>
            </div>

            <ul class="cw-unpaid-list">
              <li
                v-for="item in digest.unpaid_fees"
                :key="`${item.batch_id}-${item.student_id}`"
                class="cw-unpaid-item"
              >
                <div class="cw-unpaid-info">
                  <div class="cw-unpaid-name-row">
                    <span class="cw-unpaid-name" :title="item.student_name">
                      {{ item.student_name }}
                    </span>
                    <span class="mono-meta wb-row-meta tabular-nums">{{ item.student_no }}</span>
                  </div>
                  <span class="cw-unpaid-dorm" :title="item.dorm_room || '未登记宿舍'">
                    {{ item.dorm_room || '未登记宿舍' }}
                  </span>
                </div>
                <strong class="cw-unpaid-amount tabular-nums">
                  {{ formatMoney(item.amount_due) }}
                </strong>
              </li>
            </ul>
          </template>
        </div>

        <div
          v-else
          role="tabpanel"
          aria-label="未签必读通知名单"
          class="cw-tab-panel"
        >
          <div v-if="digest.unread_notices.length === 0" class="cw-drawer-empty">
            <div class="cw-empty-seal" aria-hidden="true">
              <CheckCircle2 :size="22" :stroke-width="1.9" />
            </div>
            <p class="cw-drawer-empty-title">全员已签齐</p>
            <p class="cw-drawer-empty-desc">
              所有必读通知均已完成全员确认签收，无需额外督办。
            </p>
            <div class="cw-empty-actions">
              <button
                type="button"
                class="ed-btn ed-btn--outline ed-btn--sm"
                @click="navigateAndClose('notices')"
              >
                前往通知中心 →
              </button>
            </div>
          </div>

          <div v-else class="cw-notice-list">
            <article
              v-for="notice in digest.unread_notices"
              :key="notice.notice_id"
              class="cw-notice-card"
            >
              <header class="cw-notice-head">
                <div class="cw-notice-heading">
                  <h3 class="cw-notice-title" :title="cleanBookTitle(notice.title)">
                    {{ cleanBookTitle(notice.title) }}
                  </h3>
                  <p class="wb-row-meta tabular-nums">
                    <span>未读 {{ notice.unread_count ?? notice.unread_students?.length ?? 0 }} 人</span>
                    <template v-if="notice.confirm_deadline">
                      <span class="wb-sep" aria-hidden="true"> · </span>
                      <span>截止 {{ formatDateTime(notice.confirm_deadline, '') }}</span>
                    </template>
                  </p>
                </div>

                <button
                  type="button"
                  class="cw-copy-btn cw-copy-btn--sm"
                  :class="{ 'is-copied': Boolean(copiedNoticeIds[String(notice.notice_id)]) }"
                  aria-live="polite"
                  @click="copyNoticeUnreadReminder(notice)"
                >
                  <Check
                    v-if="copiedNoticeIds[String(notice.notice_id)]"
                    :size="13"
                    class="cw-copy-check"
                    aria-hidden="true"
                  />
                  <Copy v-else :size="13" aria-hidden="true" />
                  <span>{{ copiedNoticeIds[String(notice.notice_id)] ? '已复制名单' : '复制未读提醒名单' }}</span>
                </button>
              </header>

              <div class="cw-unread-chips">
                <span
                  v-for="stu in notice.unread_students || []"
                  :key="`${notice.notice_id}-${stu.student_id}`"
                  class="cw-unread-chip"
                  :title="`${stu.student_name} · ${stu.dorm_room || '未登记宿舍'}`"
                >
                  {{ stu.student_name }} · {{ stu.dorm_room || '未登记宿舍' }}
                </span>
              </div>

              <footer class="cw-notice-foot">
                <button
                  type="button"
                  class="wb-foot-action"
                  @click="navigateAndClose('notices')"
                >
                  前往通知督办 →
                </button>
              </footer>
            </article>
          </div>
        </div>
      </div>
    </BaseDrawer>
  </div>
</template>

<style scoped>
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
    380px circle at var(--mx, 50%) var(--my, 50%),
    var(--spotlight-navy) 0%,
    var(--spotlight-warm) 42%,
    transparent 72%
  );
}

.cw-header-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.cw-followup-btn {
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
    transform 180ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.cw-followup-btn.has-pending {
  border-color: var(--accent-border);
  background-color: var(--surface-card);
}

.cw-followup-btn:hover,
.cw-followup-btn:focus-visible {
  transform: translateY(-1px);
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  box-shadow: var(--shadow-xs);
}

.cw-followup-btn.has-pending:hover,
.cw-followup-btn.has-pending:focus-visible {
  background-color: var(--accent-soft);
  border-color: var(--accent);
}

.cw-followup-btn:active {
  transform: translateY(0);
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
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  background-color: var(--accent);
  color: var(--ink-on-brand);
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-followup-btn.has-pending .cw-followup-badge {
  animation: cw-badge-breathe 2.6s var(--ease-editorial) infinite;
}

.cw-launch-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.cw-launch-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
  min-height: 38px;
  padding: 0 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 200ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 200ms var(--ease-editorial);
}

.cw-launch-btn:hover {
  transform: translateY(-2px);
  background-color: var(--surface-hover);
  border-color: var(--tech-blue);
  color: var(--tech-blue);
  box-shadow: var(--shadow-sm);
}

.cw-launch-btn:active {
  transform: translateY(0);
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

@keyframes cw-badge-breathe {
  0% {
    box-shadow: 0 0 0 0 rgba(122, 12, 53, 0.42);
  }
  70% {
    box-shadow: 0 0 0 5px rgba(122, 12, 53, 0);
  }
  100% {
    box-shadow: 0 0 0 5px rgba(122, 12, 53, 0);
  }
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

.cw-drawer-error {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 18px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
}

.cw-drawer-error-text {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--accent);
}

.cw-drawer-content,
.cw-tab-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.cw-all-clear-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-left: 3px solid var(--jade);
  font-size: 13px;
  font-weight: 600;
  color: var(--jade);
  line-height: 1.45;
}

.cw-all-clear-icon {
  flex-shrink: 0;
}

.cw-drawer-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}

.cw-drawer-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-width: 0;
  min-height: 40px;
  padding: 8px 12px;
  border-bottom: 2px solid transparent;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.cw-tab-icon {
  flex-shrink: 0;
}

.cw-tab-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-drawer-tab:hover {
  background-color: var(--surface-hover);
  color: var(--ink-primary);
}

.cw-drawer-tab.is-active {
  background-color: var(--surface-card);
  border-bottom-color: var(--accent);
  color: var(--accent);
}

.cw-drawer-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 10px;
  padding: 40px 24px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
}

.cw-empty-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  color: var(--jade);
  margin-bottom: 2px;
}

.cw-drawer-empty-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
}

.cw-drawer-empty-desc {
  margin: 0;
  max-width: 340px;
  font-size: 13px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.cw-empty-actions {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}

.cw-digest-summary {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--jade);
}

.cw-digest-batch-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.35;
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}

.cw-digest-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.cw-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 0 12px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.cw-copy-btn:hover,
.cw-copy-btn:focus-visible {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
}

.cw-copy-btn.is-copied,
.cw-copy-btn.is-copied:hover,
.cw-copy-btn.is-copied:focus-visible {
  background-color: var(--jade-soft);
  border-color: var(--jade);
  color: var(--jade);
}

.cw-copy-check {
  flex-shrink: 0;
  animation: cw-check-in 180ms var(--ease-snap) both;
}

@keyframes cw-check-in {
  from {
    opacity: 0;
    transform: scale(0.75);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

.cw-copy-btn--sm {
  min-height: 28px;
  padding: 0 10px;
  font-size: 12px;
  flex-shrink: 0;
}

.cw-unpaid-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 54vh;
  max-height: 54dvh;
  overflow-y: auto;
  overscroll-behavior: contain;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
}

.cw-unpaid-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
}

.cw-unpaid-item + .cw-unpaid-item {
  border-top: 1px solid var(--border-subtle);
}

.cw-unpaid-info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.cw-unpaid-name-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.cw-unpaid-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-unpaid-dorm {
  font-size: 12px;
  color: var(--ink-secondary);
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-unpaid-amount {
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 700;
  color: var(--accent);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-notice-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cw-notice-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 15px 16px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
}

.cw-notice-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 12px;
}

.cw-notice-heading {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
  flex: 1 1 220px;
}

.cw-notice-title {
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--ink-primary);
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}

.cw-unread-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 180px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.cw-unread-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-notice-foot {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

@media (max-width: 1180px) {
  .cw-launch-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .cw-launch-strip {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  .cw-hero-spotlight {
    display: none;
  }

  .cw-followup-btn,
  .cw-followup-icon,
  .cw-launch-btn,
  .cw-launch-icon,
  .cw-launch-arrow,
  .cw-progress-fill,
  .cw-budget-row,
  .cw-drawer-tab,
  .cw-copy-btn,
  .cw-copy-check {
    transition: none;
    animation: none;
  }

  .cw-followup-btn.has-pending .cw-followup-badge {
    animation: none;
  }

  .cw-followup-btn:hover,
  .cw-followup-btn:focus-visible,
  .cw-followup-btn:hover .cw-followup-icon,
  .cw-launch-btn:hover,
  .cw-launch-btn:hover .cw-launch-icon,
  .cw-launch-btn:hover .cw-launch-arrow {
    transform: none;
  }
}
</style>
