<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import {
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  ArrowUpRight,
  Lock,
  Printer,
  ShieldCheck,
  Copy,
  Check,
  RefreshCw,
  Share2,
  Award,
} from 'lucide-vue-next'
import api, { pushToast } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { prefersReducedMotion, useRoleRefresh } from '../../composables/useMotion'
import {
  clampNumber,
  copyToClipboard,
  formatDateTime,
  formatDate,
  formatMentorLabel,
  formatMilestoneCount,
  formatMoneyCompact,
  formatNumber,
  formatPercent,
  extractErrorMessage,
} from '../../utils/format'
import { SZU_BRAND, formatJointClassName } from '../../utils/brandMeta'
import { buildMatrixCells } from '../../utils/svgQrGenerator'
import BaseDrawer from '../ui/BaseDrawer.vue'
import SzuJointBrand from '../ui/SzuJointBrand.vue'
import EditorialTabs from '../ui/EditorialTabs.vue'
import EChartCanvas from '../ui/EChartCanvas.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import TranscriptVerifyModal from './TranscriptVerifyModal.vue'
import EditorialDossierCardModal from './EditorialDossierCardModal.vue'

const TAB_FOLD_LIMIT = 8

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  studentId: { type: [Number, String], default: null },
  seed: { type: Object, default: null },
  allowSwitchStudent: { type: Boolean, default: true },
})
const emit = defineEmits(['update:modelValue', 'select-student', 'navigate'])
const { isStudent, isTeacher, isCommittee, myStudentId } = useCurrentUser()

const canSwitchStudent = computed(() => props.allowSwitchStudent && !isStudent.value)
const dossierStudentId = computed(
  () => dossier.value?.profile?.student_id ?? props.studentId ?? props.seed?.student_id ?? null,
)
const isViewingSelf = computed(() => {
  if (isTeacher.value) return false
  const mine = Number(myStudentId.value)
  const target = Number(dossierStudentId.value)
  return Number.isFinite(mine) && mine > 0 && Number.isFinite(target) && target === mine
})

const loading = ref(false)
const errorMsg = ref('')
const dossier = ref(null)
const activeTab = ref('activities')
const expandedTabs = ref({ activities: false, finance: false, notices: false })

const certLoading = ref(false)
const certError = ref('')
const certData = ref(null)
const printing = ref(false)
const verifyModalOpen = ref(false)
const posterModalOpen = ref(false)
const copiedCode = ref(false)
const radarMeterReady = ref(false)

let requestSeq = 0
let certRequestSeq = 0
let copyResetTimer = null
let meterRafId1 = 0
let meterRafId2 = 0
let isUnmounted = false

function clearMeterRaf() {
  if (typeof window === 'undefined') return
  if (meterRafId1) {
    window.cancelAnimationFrame(meterRafId1)
    meterRafId1 = 0
  }
  if (meterRafId2) {
    window.cancelAnimationFrame(meterRafId2)
    meterRafId2 = 0
  }
}

function triggerRadarMeterReveal() {
  clearMeterRaf()
  if (!props.modelValue || !radarRows.value.length) {
    radarMeterReady.value = false
    return
  }
  if (prefersReducedMotion() || typeof window === 'undefined') {
    radarMeterReady.value = true
    return
  }
  radarMeterReady.value = false
  nextTick(() => {
    if (isUnmounted) return
    meterRafId1 = window.requestAnimationFrame(() => {
      meterRafId1 = 0
      if (isUnmounted) return
      meterRafId2 = window.requestAnimationFrame(() => {
        meterRafId2 = 0
        if (!isUnmounted) radarMeterReady.value = true
      })
    })
  })
}

const ATT_MAP = {
  PRESENT: ['正常出席', 'jade'],
  LATE: ['迟到', 'brass'],
  LEAVE: ['公假免签', 'brass'],
  ABSENT: ['缺勤', 'accent'],
  REGISTERED: ['已报名', 'ink'],
  CANCELLED: ['已退报', 'muted'],
}
const LEAVE_TYPES = { SICK: '病假', PERSONAL: '事假', COMPETITION: '竞赛公假' }
const LEAVE_MAP = {
  APPROVED: ['已批准', 'jade'],
  REPORTED_BACK: ['已销假', 'ink'],
  PENDING: ['待审批', 'brass'],
  REJECTED: ['已驳回', 'accent'],
}
const QUALIFY_MAP = {
  QUALIFIED: ['资格有效', 'jade'],
  PENDING: ['待审查', 'brass'],
  REJECTED: ['未通过', 'accent'],
}

const fmtNum = (v) => formatNumber(v, 1, '0').replace(/\.0$/, '')
const pickBadge = (map, raw, fb) => {
  const [label, tone] = map[String(raw || '').toUpperCase()] || fb
  return { label, tone }
}
const isNoticeRead = (n) => Boolean(n?.is_read || n?.is_confirmed || n?.read_time)
const isNoticeOverdue = (n) => !isNoticeRead(n) && (Number(n?.is_overdue) === 1 || n?.is_overdue === true)
const asList = (k) => (Array.isArray(dossier.value?.[k]) ? dossier.value[k] : [])

function parseHonorTags(raw) {
  return String(raw || '')
    .replace(/[，、·]/g, ',')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 4)
}

const canViewPrivate = computed(() => dossier.value?.can_view_private !== false)
const adjacent = computed(() => dossier.value?.adjacent_students || {})
const prevId = computed(() => adjacent.value.prev_student_id ?? null)
const nextId = computed(() => adjacent.value.next_student_id ?? null)

function resolveAvatarColor(raw) {
  const c = String(raw || '').trim()
  if (!c || /^#b41f/i.test(c)) return '#7A0C35'
  if (/^#1113/i.test(c) || /^#1e40af/i.test(c)) return '#182F53'
  return c
}

const identity = computed(() => {
  const p = dossier.value?.profile || {}
  const s = dossier.value?.engagement_snapshot || {}
  const cls = dossier.value?.class_info || {}
  const sd = props.seed || {}
  const name = p.real_name || sd.real_name || sd.name || '—'
  const studentNo = p.student_no || sd.student_no || ''
  const rank = s.engagement_rank ?? sd.engagement_rank ?? sd.rank ?? null
  const scoreRaw = s.engagement_score ?? sd.engagement_score
  const mentorName = formatMentorLabel(p.mentor_name || sd.mentor_name || certData.value?.student?.mentor_name, '')
  const mentorOffice = String(
    p.mentor_office || p.office_room || sd.mentor_office || certData.value?.student?.mentor_office || '',
  ).trim()
  const mentorRemark = String(p.mentor_remark || sd.mentor_remark || '').trim()
  const counselorName = String(p.counselor_name || cls.counselor_name || sd.counselor_name || '陆承安').trim()
  const className = formatJointClassName(p.class_name || cls.class_name || sd.class_name)
  return {
    name,
    initial: Array.from(name)[0] || '学',
    studentNo,
    positionName: p.position_name || sd.position_name || '班级成员',
    dormRoom: p.dorm_room || sd.dorm_room || '',
    politicalStatus: p.political_status || sd.political_status || '',
    mentorName,
    mentorOffice,
    mentorRemark,
    counselorName,
    className,
    avatarColor: resolveAvatarColor(p.avatar_color || sd.avatar_color),
    metaLine: [studentNo, p.position_name || sd.position_name || '班级成员', p.dorm_room || sd.dorm_room, p.political_status || sd.political_status]
      .filter(Boolean)
      .join(' · '),
    rank: rank != null ? Number(rank) : null,
    total: Number(s.total_students ?? cls.student_count ?? 60) || 60,
    score: scoreRaw != null && Number.isFinite(Number(scoreRaw)) ? Number(scoreRaw) : null,
    points: Number(s.activity_points ?? p.activity_points ?? sd.activity_points ?? sd.points ?? 0) || 0,
  }
})

const drawerSubtitle = computed(() =>
  identity.value.studentNo ? `${identity.value.name} · ${identity.value.studentNo}` : identity.value.name,
)

const radarRows = computed(() => {
  const rc = dossier.value?.radar_comparison
  if (!rc) return []
  const dims = Array.isArray(rc.dimensions) ? rc.dimensions : []
  const sv = Array.isArray(rc.student_vector) ? rc.student_vector : []
  const av = Array.isArray(rc.class_avg_vector) ? rc.class_avg_vector : []
  return dims.map((d, i) => {
    const obj = d && typeof d === 'object'
    const max = obj && Number(d.max) > 0 ? Number(d.max) : 100
    const value = Number(sv[i] ?? (obj ? d.student_value : 0) ?? 0) || 0
    const avg = Number(av[i] ?? (obj ? d.class_avg : 0) ?? 0) || 0
    const delta = obj && d.delta != null ? Number(d.delta) : Number((value - avg).toFixed(1))
    return {
      key: (obj && d.key) || `d-${i}`,
      label: obj ? d.label || d.name || `维度${i + 1}` : String(d || `维度${i + 1}`),
      max,
      value,
      avg,
      valuePct: clampNumber((value / max) * 100, 0, 100, 0),
      avgPct: clampNumber((avg / max) * 100, 0, 100, 0),
      delta: Number.isFinite(delta) ? delta : 0,
      rawDisplay: String((obj && d.raw_display) || `${fmtNum(value)}/${max}`),
    }
  })
})

const radarOption = computed(() => {
  const rows = radarRows.value
  if (!rows.length) return {}
  return {
    animation: !prefersReducedMotion(),
    animationDuration: 240,
    tooltip: {
      trigger: 'item',
      backgroundColor: '#122138',
      borderColor: '#5B82B8',
      borderRadius: 0,
      textStyle: { color: '#F4F6FA', fontSize: 12 },
    },
    radar: {
      radius: '64%',
      center: ['50%', '52%'],
      splitNumber: 4,
      shape: 'polygon',
      axisNameGap: 7,
      axisName: { color: '#425063', fontSize: 11, fontFamily: "'PingFang SC', 'HarmonyOS Sans SC', 'Microsoft YaHei UI', system-ui, sans-serif" },
      splitLine: { lineStyle: { color: 'rgba(24, 47, 83, 0.14)' } },
      axisLine: { lineStyle: { color: 'rgba(24, 47, 83, 0.20)' } },
      splitArea: { show: false },
      indicator: rows.map((r) => ({ name: r.label, max: r.max })),
    },
    series: [
      {
        type: 'radar',
        data: [
          {
            name: '全班均值',
            value: rows.map((r) => r.avg),
            symbol: 'none',
            lineStyle: { color: '#8A6A2F', width: 1.5, type: 'dashed' },
            itemStyle: { color: '#8A6A2F' },
            areaStyle: { opacity: 0 },
          },
          {
            name: identity.value.name,
            value: rows.map((r) => r.value),
            symbol: 'rect',
            symbolSize: 5,
            lineStyle: { color: '#182F53', width: 2 },
            itemStyle: { color: '#182F53' },
            areaStyle: { color: 'rgba(24, 47, 83, 0.16)' },
          },
        ],
      },
    ],
  }
})

const activityRecords = computed(() => asList('activity_records'))
const feePayments = computed(() => asList('fee_payments'))
const noticeRecords = computed(() => asList('notice_records'))
const leaveRecords = computed(() => asList('leave_records'))
const awardCandidacies = computed(() => asList('award_candidacies'))
const pollList = computed(() => asList('poll_participation'))

const visibleActivities = computed(() =>
  expandedTabs.value.activities ? activityRecords.value : activityRecords.value.slice(0, TAB_FOLD_LIMIT),
)
const visibleFees = computed(() =>
  expandedTabs.value.finance ? feePayments.value : feePayments.value.slice(0, TAB_FOLD_LIMIT),
)
const visibleNotices = computed(() =>
  expandedTabs.value.notices ? noticeRecords.value : noticeRecords.value.slice(0, TAB_FOLD_LIMIT),
)

const attendanceStats = computed(() => {
  const p = dossier.value?.profile || {}
  const s = dossier.value?.engagement_snapshot || {}
  const sd = props.seed || {}
  const certMetrics = certData.value?.metrics || {}
  const certStu = certData.value?.student || {}

  const explicitCandidates = [
    p.personal_attendance_rate,
    s.personal_attendance_rate,
    dossier.value?.personal_attendance_rate,
    sd.personal_attendance_rate,
    certMetrics.personal_attendance_rate,
    certStu.personal_attendance_rate,
  ]
  for (const raw of explicitCandidates) {
    if (raw !== null && raw !== undefined && raw !== '') {
      const n = Number(raw)
      if (Number.isFinite(n)) {
        const rate = clampNumber(n, 0, 100, 0)
        return { rate, label: formatPercent(rate, 1) }
      }
    }
  }

  const settled = activityRecords.value.filter((a) =>
    ['PRESENT', 'LATE', 'LEAVE', 'ABSENT'].includes(String(a?.attendance_status || '').toUpperCase()),
  )
  if (settled.length > 0) {
    const attended = settled.filter((a) =>
      ['PRESENT', 'LATE', 'LEAVE'].includes(String(a?.attendance_status || '').toUpperCase()),
    ).length
    const rate = clampNumber((attended / settled.length) * 100, 0, 100, 0)
    return { rate, label: formatPercent(rate, 1) }
  }

  const regCnt = Number(s.registered_activity_count)
  const attCnt = Number(s.attended_session_count)
  if (Number.isFinite(regCnt) && regCnt > 0 && Number.isFinite(attCnt) && attCnt > 0) {
    const rate = clampNumber((Math.min(attCnt, regCnt) / regCnt) * 100, 0, 100, 0)
    return { rate, label: formatPercent(rate, 1) }
  }

  const attDim = radarRows.value.find((r) => r.key === 'attendance')
  if (attDim && Number.isFinite(attDim.value) && attDim.value > 0) {
    const rate = clampNumber(attDim.value, 0, 100, 0)
    return { rate, label: formatPercent(rate, 1) }
  }

  if (dossier.value && !loading.value) return { rate: 100, label: '100.0%' }
  return { rate: null, label: '—' }
})

const hasUnpaidFee = computed(() =>
  feePayments.value.some((f) => String(f.pay_status || '').toUpperCase() !== 'PAID'),
)
const hasUnreadNotice = computed(() =>
  noticeRecords.value.some((n) => n.require_confirm !== false && !isNoticeRead(n)),
)
const hasPendingLeave = computed(() =>
  leaveRecords.value.some((l) => ['PENDING', 'APPROVED'].includes(String(l.approval_status || '').toUpperCase())),
)
const hasUnfinishedPoll = computed(() =>
  pollList.value.some(
    (p) => !p.is_completed && Number(p.remaining_votes ?? 0) > 0 && String(p.poll_status || '').toUpperCase() !== 'ENDED',
  ),
)

const tabItems = computed(() => [
  { key: 'activities', label: '活动与考勤', count: activityRecords.value.length },
  { key: 'finance', label: '班费缴费', count: feePayments.value.length },
  { key: 'notices', label: '通知回执', count: noticeRecords.value.length },
  { key: 'governance', label: '治理与评优', count: leaveRecords.value.length + awardCandidacies.value.length },
])

const certCode = computed(() => {
  const raw =
    certData.value?.verification_code ||
    certData.value?.cert_code ||
    certData.value?.code ||
    certData.value?.certificate?.verification_code ||
    ''
  return String(raw).trim().toUpperCase()
})

const certIssuedDate = computed(() =>
  formatDate(certData.value?.issued_at || certData.value?.generated_at || certData.value?.created_at || new Date().toISOString()),
)

const certMatrixRects = computed(() => {
  if (!certCode.value) return []
  const cells = buildMatrixCells(certCode.value)
  const rects = []
  for (let r = 0; r < cells.length; r += 1) {
    for (let c = 0; c < cells[r].length; c += 1) {
      if (cells[r][c]) rects.push({ x: c + 1, y: r + 1, k: `${r}-${c}` })
    }
  }
  return rects
})

const printFeeStatus = computed(() => {
  const rawLabel = certData.value?.fee_status_label || certData.value?.summary?.fee_status_label
  if (rawLabel) return String(rawLabel)
  const certFeePaid = certData.value?.metrics?.fee_paid ?? certData.value?.fee_paid
  if (typeof certFeePaid === 'boolean') return certFeePaid ? '已全部缴清' : '存在待缴'
  if (!feePayments.value.length) return '无待缴记录'
  return hasUnpaidFee.value ? '存在待缴' : '已全部缴清'
})

const printActivities = computed(() => {
  const fromCert = certData.value?.activities || certData.value?.activity_records
  const list = Array.isArray(fromCert) && fromCert.length ? fromCert : activityRecords.value
  return list.slice(0, 10)
})

const printHonors = computed(() => {
  const fromCert = certData.value?.honors || certData.value?.award_candidacies
  return Array.isArray(fromCert) && fromCert.length ? fromCert : awardCandidacies.value
})

function syncPrintBodyClass(active) {
  if (typeof document === 'undefined' || !document.body) return
  document.body.classList.toggle('has-transcript-print-sheet', Boolean(active))
}

function goModule(tabKey) {
  emit('update:modelValue', false)
  emit('navigate', tabKey)
}

async function loadDossier(id) {
  if (id === null || id === undefined || id === '') return
  const seq = ++requestSeq
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await api.get(`/chronicle/students/${encodeURIComponent(String(id))}`)
    if (seq === requestSeq) dossier.value = res || null
  } catch (err) {
    if (seq === requestSeq) errorMsg.value = extractErrorMessage(err, '加载成长档案失败，请稍后重试') || ''
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

async function loadTranscriptCert(id) {
  if (id === null || id === undefined || id === '') return null
  const seq = ++certRequestSeq
  certLoading.value = true
  certError.value = ''
  try {
    const res = await api.get(`/chronicle/students/${encodeURIComponent(String(id))}/transcript-cert`, {
      silentTriggerBanner: true,
    })
    if (seq === certRequestSeq) certData.value = res ? { ...res, _studentId: String(id) } : null
    return res || null
  } catch (err) {
    if (seq === certRequestSeq) {
      certData.value = null
      certError.value = extractErrorMessage(err, '防伪凭证暂未获取成功，请点击重试') || '防伪凭证暂未获取成功，请点击重试'
    }
    return null
  } finally {
    if (seq === certRequestSeq) certLoading.value = false
  }
}

async function handlePrintTranscript() {
  if (printing.value || props.studentId === null || props.studentId === undefined || props.studentId === '') return
  printing.value = true
  try {
    const isCurrentCert =
      certData.value && String(certData.value._studentId) === String(props.studentId) && Boolean(certCode.value)
    if (!isCurrentCert) await loadTranscriptCert(props.studentId)
    if (!certCode.value) {
      pushToast({ type: 'error', title: '无法打印成绩单', message: certError.value || '未能生成防伪核验码，请稍后重试。' })
      return
    }
    syncPrintBodyClass(true)
    await nextTick()
    if (typeof window !== 'undefined' && typeof window.print === 'function') window.print()
  } finally {
    printing.value = false
  }
}

async function handleOpenVerifyModal() {
  if (props.studentId != null && props.studentId !== '' && !certCode.value && !certLoading.value) {
    await loadTranscriptCert(props.studentId)
  }
  verifyModalOpen.value = true
}

async function handleOpenPosterModal() {
  if (props.studentId != null && props.studentId !== '' && !certCode.value && !certLoading.value) {
    loadTranscriptCert(props.studentId)
  }
  posterModalOpen.value = true
}

async function handleCopyCertCode() {
  const code = certCode.value
  if (!code) return
  const ok = await copyToClipboard(code)
  if (ok) {
    copiedCode.value = true
    if (copyResetTimer) window.clearTimeout(copyResetTimer)
    copyResetTimer = window.setTimeout(() => {
      copiedCode.value = false
      copyResetTimer = null
    }, 2000)
  } else {
    pushToast({ type: 'error', title: '复制失败', message: '请手动选中防伪核验码进行复制。' })
  }
}

watch(
  () => [props.modelValue, props.studentId],
  ([open, id], [prevOpen, prevId] = []) => {
    syncPrintBodyClass(open)
    if (!open) {
      requestSeq += 1
      certRequestSeq += 1
      loading.value = false
      certLoading.value = false
      posterModalOpen.value = false
      return
    }
    if (id !== prevId) {
      dossier.value = null
      certData.value = null
      certError.value = ''
      copiedCode.value = false
      activeTab.value = 'activities'
      expandedTabs.value = { activities: false, finance: false, notices: false }
    }
    if (id !== null && id !== undefined && id !== '') {
      if (!prevOpen || id !== prevId || !dossier.value) loadDossier(id)
      if (!prevOpen || id !== prevId || !certData.value) loadTranscriptCert(id)
    }
  },
  { immediate: true },
)

useRoleRefresh(
  null,
  () => {
    if (props.modelValue && props.studentId != null && props.studentId !== '') {
      loadDossier(props.studentId)
      loadTranscriptCert(props.studentId)
    }
  },
  { delay: 80 },
)

watch(
  () => [props.modelValue, dossier.value?.profile?.student_id ?? null, radarRows.value.length],
  () => {
    triggerRadarMeterReveal()
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  isUnmounted = true
  requestSeq += 1
  certRequestSeq += 1
  clearMeterRaf()
  if (copyResetTimer) window.clearTimeout(copyResetTimer)
  syncPrintBodyClass(false)
})
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    width="680px"
    theme="light"
    title="学生第二课堂成长档案"
    :subtitle="drawerSubtitle"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header-actions>
      <div class="header-tool-bar" role="group" aria-label="成绩单打印与核验操作">
        <button
          type="button"
          class="hdr-act-btn is-primary"
          :disabled="printing || loading"
          title="打印官方实践成绩单（A4 排版）"
          @click="handlePrintTranscript"
        >
          <Printer :size="13" aria-hidden="true" />
          <span>{{ printing ? '准备中…' : '打印成绩单' }}</span>
        </button>
        <button
          type="button"
          class="hdr-act-btn"
          :disabled="loading"
          title="输入或自动带入防伪核验码，实时核验成绩单真伪"
          @click="handleOpenVerifyModal"
        >
          <ShieldCheck :size="13" aria-hidden="true" />
          <span>核验真伪</span>
        </button>
        <button
          type="button"
          class="hdr-act-btn is-poster"
          :disabled="loading"
          title="生成学期个人海报卡并保存高清图片"
          @click="handleOpenPosterModal"
        >
          <Share2 :size="13" aria-hidden="true" />
          <span>分享海报</span>
        </button>
      </div>
      <div v-if="canSwitchStudent" class="step-group" role="group" aria-label="切换相邻同学">
        <button
          type="button"
          class="step-btn"
          :disabled="!prevId"
          aria-label="上一位同学"
          :title="adjacent.prev_real_name ? `上一位：${adjacent.prev_real_name}` : '上一位同学'"
          @click="prevId && emit('select-student', prevId)"
        >
          <ChevronLeft :size="15" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="step-btn"
          :disabled="!nextId"
          aria-label="下一位同学"
          :title="adjacent.next_real_name ? `下一位：${adjacent.next_real_name}` : '下一位同学'"
          @click="nextId && emit('select-student', nextId)"
        >
          <ChevronRight :size="15" aria-hidden="true" />
        </button>
      </div>
    </template>

    <div class="dossier-stack">
      <section class="dark-stage nameplate" aria-label="学生身份与综合指标">
        <div class="np-left">
          <div class="np-avatar" :style="{ backgroundColor: identity.avatarColor }" aria-hidden="true">
            {{ identity.initial }}
          </div>
          <div class="np-id">
            <h3 class="np-name" :title="identity.name">{{ identity.name }}</h3>
            <p class="np-meta mono-meta" :title="identity.metaLine">
              {{ identity.metaLine || '正在读取学籍信息…' }}
            </p>
            <div class="np-mentor-row mono-meta">
              <span class="np-mentor-chip">
                学术导师：<strong>{{ identity.mentorName || '待分配' }}</strong>
                <span v-if="identity.mentorOffice" class="np-mentor-office">（{{ identity.mentorOffice }}）</span>
                <small v-if="identity.mentorRemark" class="np-mentor-remark"> · {{ identity.mentorRemark }}</small>
              </span>
              <span class="np-mentor-sep" aria-hidden="true">·</span>
              <span class="np-counselor-text">辅导员：{{ identity.counselorName }}</span>
            </div>
          </div>
        </div>
        <div class="np-kpis">
          <div class="np-kpi">
            <span class="np-label">全班排名</span>
            <strong class="np-val mono-meta tabular-nums is-crimson">
              {{ identity.rank != null ? `#${identity.rank}/${identity.total}` : '—' }}
            </strong>
          </div>
          <div class="np-kpi">
            <span class="np-label">出勤率</span>
            <strong class="np-val mono-meta tabular-nums is-jade">{{ attendanceStats.label }}</strong>
          </div>
          <div class="np-kpi">
            <span class="np-label">综合活跃分</span>
            <strong class="np-val mono-meta tabular-nums is-brass">
              {{ identity.score != null ? fmtNum(identity.score) : '—' }}
            </strong>
          </div>
          <div class="np-kpi">
            <span class="np-label">第二课堂积分</span>
            <strong class="np-val mono-meta tabular-nums">{{ identity.points }} 分</strong>
          </div>
        </div>
      </section>

      <div v-if="errorMsg" class="dossier-err" role="alert">
        <span>{{ errorMsg }}</span>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="loadDossier(studentId)">重试</button>
      </div>

      <section class="radar-stage" aria-label="五维雷达对比">
        <header class="stage-bar">
          <span class="stage-title">五维成长雷达对比</span>
          <span class="radar-legend mono-meta">
            <span><i class="lg-line lg-tech" />本人</span>
            <span><i class="lg-line lg-brass" />全班均值</span>
          </span>
        </header>
        <div v-if="loading && !radarRows.length" class="radar-grid">
          <div class="skeleton sk-radar" />
          <div class="skeleton sk-radar" />
        </div>
        <div v-else-if="radarRows.length" class="radar-grid">
          <div class="radar-canvas-box">
            <EChartCanvas :option="radarOption" theme="light" height="244px" aria-label="五维成长雷达图" />
          </div>
          <ul class="delta-list">
            <li v-for="(row, idx) in radarRows" :key="row.key" class="delta-row">
              <div class="delta-head">
                <span class="delta-name" :title="row.label">{{ row.label }}</span>
                <span class="delta-head-nums mono-meta">
                  <strong class="delta-val">{{ fmtNum(row.value) }}</strong>
                  <span class="delta-badge" :class="row.delta >= 0 ? 'is-pos' : 'is-neg'">
                    {{ row.delta >= 0 ? '+' : '' }}{{ fmtNum(row.delta) }}
                  </span>
                </span>
              </div>
              <div class="delta-meter" :title="`本人 ${fmtNum(row.value)} · 全班均值 ${fmtNum(row.avg)}`">
                <span
                  class="delta-meter-fill"
                  :class="row.delta >= 0 ? 'is-pos' : 'is-neg'"
                  :style="{
                    transform: `scaleX(${radarMeterReady ? (row.valuePct / 100).toFixed(4) : 0})`,
                    '--meter-delay': `${idx * 45}ms`,
                  }"
                />
                <span
                  class="delta-meter-avg"
                  :class="{ 'is-ready': radarMeterReady }"
                  :style="{ left: `${row.avgPct}%` }"
                  aria-hidden="true"
                />
              </div>
              <span class="delta-raw mono-meta truncate" :title="row.rawDisplay">{{ row.rawDisplay }}</span>
            </li>
          </ul>
        </div>
        <EmptyState v-else variant="grid" compact title="暂无雷达维度数据" />
      </section>

      <section aria-label="档案明细记录">
        <EditorialTabs v-model="activeTab" :items="tabItems" />
        <div v-if="loading && !dossier" class="sk-list" aria-busy="true">
          <div v-for="i in 3" :key="i" class="skeleton sk-item" />
        </div>

        <div v-else-if="activeTab === 'activities'" class="tab-body">
          <EmptyState v-if="!activityRecords.length" variant="document" compact title="暂无活动参与与考勤记录" />
          <template v-else>
            <div class="rec-list">
              <div v-for="(act, idx) in visibleActivities" :key="act.activity_id || idx" class="rec-row">
                <div class="rec-main">
                  <span class="rec-title">{{ act.title || '班级活动' }}</span>
                  <span class="mono-meta text-muted">
                    {{ [act.category_name, formatDateTime(act.checkin_time || act.start_time || act.registered_at)].filter(Boolean).join(' · ') }}
                  </span>
                </div>
                <div class="rec-side">
                  <span v-if="Number(act.points_awarded) > 0" class="mono-meta text-jade">+{{ act.points_awarded }} 分</span>
                  <StatusBadge
                    :tone="pickBadge(ATT_MAP, act.attendance_status || act.reg_status, ['已记录', 'muted']).tone"
                    :label="pickBadge(ATT_MAP, act.attendance_status || act.reg_status, ['已记录', 'muted']).label"
                    dot
                    size="sm"
                  />
                </div>
              </div>
            </div>
            <button
              v-if="activityRecords.length > TAB_FOLD_LIMIT"
              type="button"
              class="fold-toggle-btn mono-meta"
              @click="expandedTabs.activities = !expandedTabs.activities"
            >
              <ChevronUp v-if="expandedTabs.activities" :size="13" aria-hidden="true" />
              <ChevronDown v-else :size="13" aria-hidden="true" />
              <span>{{ expandedTabs.activities ? '收起活动列表' : `展开全部 ${activityRecords.length} 条活动记录` }}</span>
            </button>
          </template>
          <div class="tab-foot">
            <button type="button" class="jump-link" @click="goModule('activities')">
              前往活动与考勤中心 <ArrowUpRight :size="13" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div v-else-if="activeTab === 'finance'" class="tab-body">
          <div v-if="!canViewPrivate && !feePayments.length" class="privacy-note">
            <Lock :size="14" aria-hidden="true" />
            <span>班费缴费明细涉及个人财务隐私，仅本人、班委及班主任可见。</span>
          </div>
          <EmptyState v-else-if="!feePayments.length" variant="ledger" compact title="暂无班费收缴记录" />
          <template v-else>
            <div class="rec-list">
              <div v-for="(fee, idx) in visibleFees" :key="fee.batch_id || idx" class="rec-row">
                <div class="rec-main">
                  <span class="rec-title">{{ fee.batch_title || '班费收缴批次' }}</span>
                  <span class="mono-meta text-muted">
                    {{
                      [
                        fee.term_name,
                        fee.pay_channel,
                        fee.paid_at ? formatDateTime(fee.paid_at) : fee.due_date ? `截止 ${formatDate(fee.due_date)}` : '',
                      ]
                        .filter(Boolean)
                        .join(' · ')
                    }}
                  </span>
                </div>
                <div class="rec-side">
                  <span class="mono-meta rec-amt">
                    {{ formatMoneyCompact(Number(fee.paid_amount) > 0 ? fee.paid_amount : fee.amount_per_student) }}
                  </span>
                  <StatusBadge
                    :tone="String(fee.pay_status || '').toUpperCase() === 'PAID' ? 'jade' : 'accent'"
                    :label="String(fee.pay_status || '').toUpperCase() === 'PAID' ? '已缴清' : '待缴纳'"
                    dot
                    size="sm"
                  />
                </div>
              </div>
            </div>
            <button
              v-if="feePayments.length > TAB_FOLD_LIMIT"
              type="button"
              class="fold-toggle-btn mono-meta"
              @click="expandedTabs.finance = !expandedTabs.finance"
            >
              <ChevronUp v-if="expandedTabs.finance" :size="13" aria-hidden="true" />
              <ChevronDown v-else :size="13" aria-hidden="true" />
              <span>{{ expandedTabs.finance ? '收起缴费列表' : `展开全部 ${feePayments.length} 条缴费记录` }}</span>
            </button>
          </template>
          <div v-if="isViewingSelf && hasUnpaidFee" class="tab-foot">
            <button type="button" class="jump-link is-accent" @click="goModule('finance')">
              存在待缴班费，前往{{ isCommittee ? '班费管理' : '班费申请' }}缴纳 <ArrowUpRight :size="13" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div v-else-if="activeTab === 'notices'" class="tab-body">
          <EmptyState v-if="!noticeRecords.length" variant="document" compact title="暂无通知回执记录" />
          <template v-else>
            <div class="rec-list">
              <div v-for="(n, idx) in visibleNotices" :key="n.notice_id || idx" class="rec-row">
                <div class="rec-main">
                  <span class="rec-title">{{ n.title || '班级通知' }}</span>
                  <span class="mono-meta text-muted">
                    {{
                      isNoticeRead(n)
                        ? `签收于 ${formatDateTime(n.read_time)}`
                        : n.confirm_deadline
                          ? `截止 ${formatDateTime(n.confirm_deadline)}`
                          : '待确认阅读'
                    }}
                  </span>
                </div>
                <StatusBadge
                  class="rec-status-badge"
                  :tone="isNoticeRead(n) ? 'jade' : isNoticeOverdue(n) ? 'accent' : 'brass'"
                  :label="isNoticeRead(n) ? '已签收' : isNoticeOverdue(n) ? '逾期未读' : '待确认'"
                  dot
                  size="sm"
                />
              </div>
            </div>
            <button
              v-if="noticeRecords.length > TAB_FOLD_LIMIT"
              type="button"
              class="fold-toggle-btn mono-meta"
              @click="expandedTabs.notices = !expandedTabs.notices"
            >
              <ChevronUp v-if="expandedTabs.notices" :size="13" aria-hidden="true" />
              <ChevronDown v-else :size="13" aria-hidden="true" />
              <span>{{ expandedTabs.notices ? '收起回执列表' : `展开全部 ${noticeRecords.length} 条通知回执` }}</span>
            </button>
          </template>
          <div v-if="isViewingSelf && hasUnreadNotice" class="tab-foot">
            <button type="button" class="jump-link is-accent" @click="goModule('notices')">
              存在未读必读通知，前往通知中心确认 <ArrowUpRight :size="13" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div v-else class="tab-body">
          <div class="gov-block">
            <div class="gov-head">
              <span class="gov-label">匿名民主投票进度</span>
              <span class="mono-meta text-muted">{{ pollList.length }} 项评议</span>
            </div>
            <p v-if="!pollList.length" class="gov-empty">暂无评优民主投票项目</p>
            <div v-else class="poll-list">
              <div v-for="p in pollList" :key="p.poll_id" class="poll-item">
                <div class="gov-head">
                  <span class="rec-title">{{ p.poll_title }}</span>
                  <span class="gov-stat mono-meta text-secondary">
                    {{ p.votes_cast }}/{{ p.max_votes_per_student }} 票 ({{ fmtNum(p.participation_pct) }}%)
                  </span>
                </div>
                <div class="ed-bar-track">
                  <div
                    class="ed-bar-fill"
                    :class="p.is_completed ? 'is-jade' : 'is-brass'"
                    :style="{ width: `${clampNumber(p.participation_pct, 0, 100, 0)}%` }"
                  />
                </div>
              </div>
            </div>
            <div v-if="isViewingSelf && hasUnfinishedPoll" class="tab-foot">
              <button type="button" class="jump-link is-accent" @click="goModule('voting')">
                仍有剩余票额，前往评优投票 <ArrowUpRight :size="13" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div class="gov-block">
            <div class="gov-head">
              <span class="gov-label">评优参选与里程碑实绩</span>
              <span class="mono-meta text-muted">{{ awardCandidacies.length }} 项</span>
            </div>
            <p v-if="!awardCandidacies.length" class="gov-empty">暂无评优候选申报记录</p>
            <div v-else class="award-grid">
              <article v-for="(aw, idx) in awardCandidacies" :key="aw.candidate_id || idx" class="award-card">
                <div class="gov-head">
                  <strong class="rec-title">{{ aw.poll_title || '班级评优' }}</strong>
                  <div class="rec-side">
                    <StatusBadge
                      v-if="aw.is_within_quota"
                      tone="accent"
                      :label="aw.vote_rank ? `拟入围 #${aw.vote_rank}` : '已入围'"
                      size="sm"
                    />
                    <StatusBadge
                      :tone="pickBadge(QUALIFY_MAP, aw.qualify_status, ['参评中', 'muted']).tone"
                      :label="pickBadge(QUALIFY_MAP, aw.qualify_status, ['参评中', 'muted']).label"
                      size="sm"
                    />
                  </div>
                </div>
                <div class="award-meta mono-meta text-secondary">
                  <template v-if="aw.vote_count == null">匿名计票保护</template>
                  <template v-else>得票 {{ aw.vote_count }}</template>
                  <template v-if="aw.vote_rank"> · 排名 #{{ aw.vote_rank }}</template>
                  · <strong class="award-milestone">代表性实绩 {{ formatMilestoneCount(aw.milestone_count ?? 3) }} 项</strong>
                  <template v-if="identity.mentorName"> · 学术导师：{{ identity.mentorName }}</template>
                </div>
                <div v-if="parseHonorTags(aw.honor_tags).length" class="award-tag-row">
                  <span v-for="tag in parseHonorTags(aw.honor_tags)" :key="tag" class="ed-tag is-tech award-tag-pill">
                    <Award :size="10" aria-hidden="true" />
                    <span>{{ tag }}</span>
                  </span>
                </div>
              </article>
            </div>
          </div>

          <div class="gov-block">
            <div class="gov-head">
              <span class="gov-label">请假与销假记录</span>
              <span class="mono-meta text-muted">{{ leaveRecords.length }} 条</span>
            </div>
            <div v-if="!canViewPrivate && !leaveRecords.length" class="privacy-note">
              <Lock :size="14" aria-hidden="true" />
              <span>请假事由与去向涉及个人隐私，仅本人及指导教师 / 辅导员可见。</span>
            </div>
            <p v-else-if="!leaveRecords.length" class="gov-empty">暂无请假申请记录</p>
            <div v-else class="rec-list">
              <div v-for="(lv, idx) in leaveRecords" :key="lv.leave_id || idx" class="rec-row">
                <div class="rec-main">
                  <span class="rec-title">
                    {{ LEAVE_TYPES[String(lv.leave_type || '').toUpperCase()] || '请假' }} ·
                    {{ lv.activity_title || lv.destination || '外出/课程请假' }}
                  </span>
                  <span class="mono-meta text-muted">
                    {{ formatDateTime(lv.start_time) }} 至 {{ formatDateTime(lv.end_time) }}
                  </span>
                </div>
                <StatusBadge
                  class="rec-status-badge"
                  :tone="pickBadge(LEAVE_MAP, lv.approval_status, ['处理中', 'muted']).tone"
                  :label="pickBadge(LEAVE_MAP, lv.approval_status, ['处理中', 'muted']).label"
                  dot
                  size="sm"
                />
              </div>
            </div>
            <div v-if="isViewingSelf && hasPendingLeave" class="tab-foot">
              <button type="button" class="jump-link" @click="goModule('leaves')">
                前往请假申请 <ArrowUpRight :size="13" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </section>

      <section class="cert-card" aria-label="官方实践证明防伪凭证">
        <header class="cert-card-head">
          <span class="cert-card-title">官方实践证明防伪凭证</span>
          <StatusBadge v-if="certCode" tone="jade" label="与系统档案核对一致" dot size="sm" />
          <StatusBadge v-else-if="certLoading" tone="brass" label="凭证生成中" size="sm" />
          <StatusBadge v-else tone="muted" label="待刷新" size="sm" />
        </header>

        <div v-if="certLoading && !certCode" class="cert-card-body">
          <div class="skeleton cert-qr-sk" />
          <div class="cert-info-sk">
            <div class="skeleton cert-line-sk" />
            <div class="skeleton cert-line-sk is-short" />
          </div>
        </div>

        <div v-else-if="certCode" class="cert-card-body">
          <div class="cert-qr-box">
            <svg width="82" height="82" viewBox="0 0 23 23" shape-rendering="crispEdges" role="img" :aria-label="`防伪核验码图形 ${certCode}`">
              <rect width="23" height="23" fill="#FFFFFF" />
              <rect v-for="cell in certMatrixRects" :key="cell.k" :x="cell.x" :y="cell.y" width="1" height="1" fill="#141C26" />
              <rect x="10" y="10" width="3" height="3" fill="#7A0C35" />
              <rect x="11" y="11" width="1" height="1" fill="#FFFFFF" />
            </svg>
          </div>

          <div class="cert-card-info">
            <span class="cert-code-label">防伪核验码</span>
            <strong class="cert-code-value mono-meta">{{ certCode }}</strong>
            <p class="cert-card-hint">打印实践成绩单后，可凭此码随时核验成绩单真伪。</p>
            <div class="cert-card-actions">
              <button type="button" class="cert-btn" :class="{ 'is-copied': copiedCode }" @click="handleCopyCertCode">
                <Check v-if="copiedCode" :size="13" aria-hidden="true" />
                <Copy v-else :size="13" aria-hidden="true" />
                <span>{{ copiedCode ? '已复制' : '复制核验码' }}</span>
              </button>
              <button type="button" class="cert-btn is-verify" @click="handleOpenVerifyModal">
                <ShieldCheck :size="13" aria-hidden="true" />
                <span>去核验</span>
              </button>
            </div>
          </div>
        </div>

        <div v-else class="cert-error-row">
          <span class="cert-error-msg">{{ certError || '防伪凭证暂未加载' }}</span>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="loadTranscriptCert(studentId)">
            <RefreshCw :size="12" aria-hidden="true" />
            <span>重新获取</span>
          </button>
        </div>
      </section>
    </div>
  </BaseDrawer>

  <TranscriptVerifyModal v-model="verifyModalOpen" :initial-code="certCode" />
  <EditorialDossierCardModal v-model="posterModalOpen" :dossier="dossier" :transcript-cert="certData" :seed="seed" />

  <Teleport to="body">
    <article v-if="modelValue" class="transcript-print-sheet" aria-hidden="true">
      <header class="tp-header">
        <div class="tp-masthead-bar">
          <SzuJointBrand variant="print" size="md" :full-university-logo="true" />
          <span class="tp-doc-meta">出具日期：{{ certIssuedDate }}</span>
        </div>
        <div class="tp-brand-row">
          <span class="tp-org">深圳大学 · 人工智能学院 / 大数据系统计算技术国家工程实验室</span>
          <span class="tp-class-code tp-mono">{{ dossier?.class_info?.class_code || SZU_BRAND.classCode }} · {{ identity.className }}</span>
        </div>
        <h1 class="tp-title">{{ identity.className }} · 课外实践与班级履历证明</h1>
        <div class="tp-code-strip">
          <span>防伪核验码：<strong>{{ certCode || '—' }}</strong></span>
          <span>档案状态：与系统档案核对一致</span>
        </div>
      </header>

      <section class="tp-section">
        <h2 class="tp-sec-title">一、学生基本档案</h2>
        <table class="tp-info-table">
          <tbody>
            <tr>
              <th>姓名</th>
              <td>{{ identity.name }}</td>
              <th>学号</th>
              <td class="tp-mono">{{ identity.studentNo || '—' }}</td>
              <th>班级职务</th>
              <td>{{ identity.positionName }}</td>
            </tr>
            <tr>
              <th>学术导师</th>
              <td>{{ identity.mentorName || '待分配' }}{{ identity.mentorOffice ? `（${identity.mentorOffice}）` : '' }}</td>
              <th>辅导员</th>
              <td>{{ identity.counselorName }}</td>
              <th>所属班级</th>
              <td>{{ identity.className }}</td>
            </tr>
            <tr>
              <th>政治面貌</th>
              <td>{{ identity.politicalStatus || '—' }}</td>
              <th>宿舍房间</th>
              <td class="tp-mono">{{ identity.dormRoom || '—' }}</td>
              <th>班费状态</th>
              <td>{{ printFeeStatus }}</td>
            </tr>
            <tr>
              <th>第二课堂积分</th>
              <td class="tp-mono">{{ identity.points }} 分</td>
              <th>综合活跃分</th>
              <td class="tp-mono">{{ identity.score != null ? fmtNum(identity.score) : '—' }}</td>
              <th>全班活跃排名</th>
              <td class="tp-mono">{{ identity.rank != null ? `#${identity.rank} / ${identity.total}` : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="tp-section">
        <h2 class="tp-sec-title">二、五维成长综合得分</h2>
        <table class="tp-data-table">
          <thead>
            <tr>
              <th>评估维度</th>
              <th class="tp-num">本人得分</th>
              <th class="tp-num">全班均值</th>
              <th class="tp-num">相对均值</th>
              <th>原始记录说明</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in radarRows" :key="row.key">
              <td>{{ row.label }}</td>
              <td class="tp-num tp-mono">{{ fmtNum(row.value) }} / {{ row.max }}</td>
              <td class="tp-num tp-mono">{{ fmtNum(row.avg) }}</td>
              <td class="tp-num tp-mono">{{ row.delta >= 0 ? '+' : '' }}{{ fmtNum(row.delta) }}</td>
              <td>{{ row.rawDisplay }}</td>
            </tr>
            <tr v-if="!radarRows.length">
              <td colspan="5" class="tp-empty">暂无五维得分记录</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="tp-section">
        <h2 class="tp-sec-title">三、课外实践与活动出勤记录（近 {{ printActivities.length }} 场）</h2>
        <table class="tp-data-table">
          <thead>
            <tr>
              <th class="tp-idx">序号</th>
              <th>活动名称</th>
              <th>类别</th>
              <th>时间</th>
              <th>出勤状态</th>
              <th class="tp-num">实得积分</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(act, idx) in printActivities" :key="act.activity_id || idx">
              <td class="tp-idx tp-mono">{{ idx + 1 }}</td>
              <td>{{ act.title || '班级活动' }}</td>
              <td>{{ act.category_name || '班级实践' }}</td>
              <td class="tp-mono">{{ formatDate(act.checkin_time || act.start_time || act.registered_at) }}</td>
              <td>{{ pickBadge(ATT_MAP, act.attendance_status || act.reg_status, ['已记录', 'muted']).label }}</td>
              <td class="tp-num tp-mono">{{ Number(act.points_awarded) > 0 ? `+${act.points_awarded}` : '0' }}</td>
            </tr>
            <tr v-if="!printActivities.length">
              <td colspan="6" class="tp-empty">暂无活动出勤记录</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="tp-section">
        <h2 class="tp-sec-title">四、荣誉记录与班级职务</h2>
        <div class="tp-honor-box">
          <p class="tp-honor-line">
            <strong>现任班级职务：</strong>{{ identity.positionName }} ·
            <strong>学术导师：</strong>{{ identity.mentorName || '待分配' }} ·
            <strong>辅导员：</strong>{{ identity.counselorName }}
          </p>
          <ul v-if="printHonors.length" class="tp-honor-list">
            <li v-for="(aw, idx) in printHonors" :key="aw.candidate_id || idx">
              <span>{{ aw.poll_title || aw.title || '班级评优' }}</span>
              <span class="tp-mono">
                （{{
                  aw.is_within_quota
                    ? aw.vote_rank
                      ? `拟入围 #${aw.vote_rank}`
                      : '已入围'
                    : pickBadge(QUALIFY_MAP, aw.qualify_status, ['参评记录', 'muted']).label
                }}{{ aw.honor_tags ? ` · ${aw.honor_tags}` : '' }}）
              </span>
            </li>
          </ul>
          <p v-else class="tp-honor-empty">本学期暂未申报或产生专项荣誉记录。</p>
        </div>
      </section>

      <footer class="tp-footer">
        <div class="tp-signatures">
          <div class="tp-sign-col">
            <div class="tp-sign-label">学术导师签字：</div>
            <div class="tp-sign-line" />
            <div class="tp-sign-date">日期：____ 年 __ 月 __ 日</div>
          </div>
          <div class="tp-sign-col">
            <div class="tp-sign-label">辅导员签字（{{ identity.counselorName }}）：</div>
            <div class="tp-sign-line" />
            <div class="tp-sign-date">日期：____ 年 __ 月 __ 日</div>
          </div>
        </div>

        <div class="tp-verify-corner">
          <div class="tp-qr-box">
            <svg width="78" height="78" viewBox="0 0 23 23" shape-rendering="crispEdges">
              <rect width="23" height="23" fill="#FFFFFF" />
              <rect v-for="cell in certMatrixRects" :key="`p-${cell.k}`" :x="cell.x" :y="cell.y" width="1" height="1" fill="#141C26" />
              <rect x="10" y="10" width="3" height="3" fill="#7A0C35" />
              <rect x="11" y="11" width="1" height="1" fill="#FFFFFF" />
            </svg>
          </div>
          <div class="tp-verify-meta">
            <div class="tp-verify-title">防伪核验码</div>
            <div class="tp-verify-code tp-mono">{{ certCode || '—' }}</div>
            <div class="tp-verify-tip">深圳大学 AI 学院 × 大数据国家工程实验室核验</div>
          </div>
        </div>
      </footer>
    </article>
  </Teleport>
</template>

<style scoped>
.dossier-stack,
.tab-body,
.gov-block,
.poll-list,
.award-grid,
.poll-item,
.np-id,
.np-kpi,
.rec-main,
.award-card,
.sk-list,
.cert-card-info,
.cert-info-sk {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.dossier-stack { gap: 16px; }
.tab-body { gap: 12px; margin-top: 12px; }
.gov-block { gap: 9px; padding: 13px 14px; border: 1px solid var(--border-default); background-color: var(--bg-canvas); }
.poll-list, .award-grid, .sk-list { gap: 8px; }
.sk-list { margin-top: 12px; }
.poll-item { gap: 5px; }
.np-id, .np-kpi { gap: 4px; }

.header-tool-bar { display: inline-flex; align-items: center; gap: 6px; flex-wrap: nowrap; flex-shrink: 0; }
.hdr-act-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 30px;
  padding: 0 9px;
  border: 1px solid var(--border-strong);
  background-color: var(--surface-card);
  color: var(--ink-primary);
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap), border-color 140ms var(--ease-snap);
}
.hdr-act-btn:hover:not(:disabled) { background-color: var(--ink-primary); color: var(--ink-on-brand); }
.hdr-act-btn.is-primary { background-color: var(--ink-primary); color: var(--ink-on-brand); }
.hdr-act-btn.is-primary:hover:not(:disabled) { background-color: var(--accent); border-color: var(--accent); }
.hdr-act-btn.is-poster { border-color: var(--brass); color: var(--ink-primary); background-color: var(--brass-soft); }
.hdr-act-btn.is-poster:hover:not(:disabled) { background-color: var(--brass); color: var(--ink-on-brand); }
.hdr-act-btn:disabled { opacity: 0.42; cursor: not-allowed; }

.step-group { display: inline-flex; border: 1px solid var(--border-strong); flex-shrink: 0; }
.step-btn {
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  color: var(--ink-primary);
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.step-btn + .step-btn { border-left: 1px solid var(--border-strong); }
.step-btn:hover:not(:disabled) { background-color: var(--ink-primary); color: var(--ink-on-brand); }
.step-btn:disabled { opacity: 0.34; cursor: not-allowed; }

.nameplate {
  padding: 18px 20px;
  border: 1px solid var(--border-strong);
  border-top: 2px solid var(--accent);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.np-left { display: flex; align-items: center; gap: 13px; min-width: 0; flex: 1 1 240px; }
.np-avatar {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 600;
  color: var(--ink-on-brand);
  border: 1px solid rgba(255, 255, 255, 0.24);
}
.np-name { font-family: var(--font-display); font-size: 21px; font-weight: 600; line-height: 1.15; color: var(--stage-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.np-meta { font-size: 11.5px; color: var(--stage-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.np-mentor-row { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 2px; font-size: 11.5px; color: var(--brass-bright); min-width: 0; }
.np-mentor-chip { min-width: 0; overflow-wrap: anywhere; }
.np-mentor-chip strong { color: var(--ink-on-brand); font-weight: 700; white-space: nowrap; }
.np-mentor-office { font-size: 11px; color: var(--stage-ink); opacity: 0.9; }
.np-mentor-remark { font-size: 11px; color: var(--jade-bright); }
.np-mentor-sep { color: rgba(255, 255, 255, 0.36); }
.np-counselor-text { color: var(--stage-ink); white-space: nowrap; }

.np-kpis {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 14px;
  min-width: 224px;
  flex: 0 1 256px;
  padding-left: 16px;
  border-left: 1px solid var(--stage-hairline);
}
.np-label { font-size: 11px; color: var(--stage-muted); white-space: nowrap; }
.np-val { font-size: 16px; font-weight: 700; color: var(--stage-ink); line-height: 1.15; white-space: nowrap; }
.np-val.is-crimson { color: var(--accent-bright); }
.np-val.is-brass { color: var(--brass-bright); }
.np-val.is-jade { color: var(--jade-bright); }

.dossier-err { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 14px; border: 1px solid var(--accent); background-color: var(--accent-soft); color: var(--accent); font-size: 13px; }

.radar-stage { border: 1px solid var(--border-strong); border-top: 2px solid var(--tech-blue); background-color: var(--bg-elevated); box-shadow: var(--shadow-xs); }
.stage-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding: 10px 14px; border-bottom: 1px solid var(--border-default); background-color: var(--bg-canvas); }
.stage-title { font-family: var(--font-display); font-size: 15px; font-weight: 700; color: var(--ink-primary); white-space: nowrap; }
.radar-legend { display: inline-flex; align-items: center; gap: 12px; font-size: 11px; color: var(--ink-secondary); }
.radar-legend > span { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.lg-line { display: inline-block; width: 14px; height: 0; }
.lg-tech { border-top: 2px solid var(--tech-blue); }
.lg-brass { border-top: 1.5px dashed var(--brass); }

.radar-grid { display: grid; grid-template-columns: minmax(0, 6.8fr) minmax(0, 5.2fr); gap: 1px; background-color: var(--border-default); }
.radar-canvas-box { background-color: var(--bg-elevated); padding: 6px; min-width: 0; }
.sk-radar { height: 244px; }
.sk-item { height: 48px; }

.delta-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; background-color: var(--bg-canvas); min-width: 0; }
.delta-row {
  flex: 1 1 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 5px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border-default);
  min-width: 0;
  transition: background-color 180ms var(--ease-editorial);
}
.delta-row:hover { background-color: var(--bg-elevated); }
.delta-row:last-child { border-bottom: none; }
.delta-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; }
.delta-head-nums { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }
.delta-name { font-size: 12.5px; color: var(--ink-primary); font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.delta-val { font-size: 12.5px; color: var(--tech-blue); font-weight: 700; white-space: nowrap; }
.delta-badge { padding: 0 5px; font-size: 10.5px; font-weight: 600; line-height: 1.48; flex-shrink: 0; }
.delta-badge.is-pos { background-color: var(--jade-soft); color: var(--jade); border: 1px solid var(--jade-border); }
.delta-badge.is-neg { background-color: var(--accent-soft); color: var(--accent); border: 1px solid var(--accent-border); }

.delta-meter {
  position: relative;
  height: 6px;
  width: 100%;
  background-color: var(--bg-muted);
  box-shadow: inset 0 1px 1px rgba(20, 28, 38, 0.08);
  overflow: visible;
}
.delta-meter-fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  will-change: transform;
  background-color: var(--tech-blue);
  transition:
    transform 520ms var(--ease-editorial) var(--meter-delay, 0ms),
    background-color 200ms var(--ease-editorial);
}
.delta-meter-fill.is-pos { background: linear-gradient(90deg, var(--tech-blue) 0%, var(--tech-blue-mid) 100%); }
.delta-meter-fill.is-neg { background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 100%); }
.delta-meter-avg {
  position: absolute;
  top: -3px;
  bottom: -3px;
  width: 2px;
  z-index: 2;
  background-color: var(--brass);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.85), 0 0 6px rgba(207, 175, 112, 0.52);
  transform: translateX(-1px);
  opacity: 0;
  pointer-events: none;
  transition:
    opacity 320ms var(--ease-editorial),
    left 320ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 200ms var(--ease-editorial);
}
.delta-meter-avg.is-ready { opacity: 1; }
.delta-meter-avg::before {
  content: '';
  position: absolute;
  top: -1px;
  left: 50%;
  width: 4px;
  height: 2px;
  background-color: var(--brass-bright);
  transform: translateX(-50%);
}
.delta-row:hover .delta-meter-avg {
  background-color: #7A5C24;
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.95), 0 0 8px rgba(207, 175, 112, 0.78);
}
.delta-raw { font-size: 11px; color: var(--ink-muted); min-width: 0; }

.rec-list { display: flex; flex-direction: column; border: 1px solid var(--border-default); background-color: var(--bg-elevated); }
.rec-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; border-bottom: 1px solid var(--border-subtle); min-width: 0; transition: background-color 140ms var(--ease-snap); }
.rec-row:last-child { border-bottom: none; }
.rec-row:hover { background-color: var(--surface-hover); }
.rec-main { gap: 2px; flex: 1 1 auto; }
.rec-main > .mono-meta { overflow-wrap: anywhere; }
.rec-title { font-size: 13px; font-weight: 600; color: var(--ink-primary); overflow-wrap: anywhere; }
.rec-side { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; flex-wrap: wrap; justify-content: flex-end; }
.rec-side > span, .rec-status-badge { white-space: nowrap; flex-shrink: 0; }
.rec-amt, .gov-label { font-weight: 600; color: var(--ink-primary); }

.fold-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  height: 32px;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  color: var(--tech-blue);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.fold-toggle-btn:hover { background-color: var(--tech-blue-soft); border-color: var(--tech-blue-border); color: var(--accent); }

.gov-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; min-width: 0; }
.gov-head > .rec-title { flex: 1 1 auto; min-width: 0; }
.gov-stat { white-space: nowrap; flex-shrink: 0; }
.gov-label, .gov-empty { font-size: 12.5px; }
.gov-empty { color: var(--ink-muted); }

.award-card { gap: 6px; padding: 11px 13px; border: 1px solid var(--border-default); border-left: 3px solid var(--tech-blue); background-color: var(--bg-elevated); }
.award-meta { font-size: 12px; overflow-wrap: anywhere; }
.award-milestone { color: var(--tech-blue); font-weight: 700; }
.award-tag-row { display: flex; flex-wrap: wrap; gap: 5px; }
.award-tag-pill { max-width: 100%; padding: 2px 7px; font-size: 11.5px; gap: 4px; }

.privacy-note { display: flex; align-items: center; gap: 8px; padding: 12px; border: 1px dashed var(--border-strong); background-color: var(--bg-canvas); color: var(--ink-secondary); font-size: 12.5px; }
.tab-foot { display: flex; justify-content: flex-end; }
.jump-link { display: inline-flex; align-items: center; gap: 4px; font-size: 12.5px; font-weight: 600; color: var(--ink-primary); cursor: pointer; padding: 2px 0; border-bottom: 1px solid var(--border-strong); transition: color 140ms var(--ease-snap), border-color 140ms var(--ease-snap); }
.jump-link.is-accent, .jump-link:hover { color: var(--accent); border-color: var(--accent); }

.cert-card { border: 1px solid var(--border-strong); border-top: 2px solid var(--accent); background-color: var(--bg-elevated); box-shadow: var(--shadow-xs); }
.cert-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 9px 14px; background-color: var(--bg-canvas); border-bottom: 1px solid var(--border-default); }
.cert-card-title { font-family: var(--font-display); font-size: 14px; font-weight: 700; color: var(--ink-primary); min-width: 0; }
.cert-card-body { display: flex; align-items: center; gap: 16px; padding: 14px; }
.cert-qr-box { flex-shrink: 0; padding: 4px; border: 1px solid var(--border-strong); background-color: var(--surface-card); line-height: 0; }
.cert-qr-sk { width: 90px; height: 90px; flex-shrink: 0; }
.cert-info-sk { flex: 1 1 auto; gap: 8px; }
.cert-line-sk { height: 18px; width: 72%; }
.cert-line-sk.is-short { width: 48%; }
.cert-card-info { flex: 1 1 auto; gap: 4px; }
.cert-code-label { font-size: 11px; color: var(--ink-muted); }
.cert-code-value { font-size: 15px; font-weight: 700; letter-spacing: 0.04em; color: var(--tech-blue); word-break: break-all; }
.cert-card-hint { font-size: 12px; color: var(--ink-secondary); line-height: 1.45; }
.cert-card-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 6px; }

.cert-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 29px;
  padding: 0 10px;
  border: 1px solid var(--border-strong);
  background-color: var(--surface-card);
  color: var(--ink-primary);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 150ms var(--ease-snap), color 150ms var(--ease-snap), border-color 150ms var(--ease-snap), transform 120ms var(--ease-snap);
}
.cert-btn:hover { background-color: var(--ink-primary); color: var(--ink-on-brand); }
.cert-btn:active { transform: translateY(1px); }
.cert-btn.is-copied { background-color: var(--jade); border-color: var(--jade); color: var(--ink-on-brand); }
.cert-btn.is-verify { background-color: var(--bg-canvas); border-color: var(--accent); color: var(--accent); }
.cert-btn.is-verify:hover { background-color: var(--accent); color: var(--ink-on-brand); }
.cert-error-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 14px; }
.cert-error-msg { font-size: 12.5px; color: var(--ink-secondary); }

@media (max-width: 600px) {
  .header-tool-bar { gap: 4px; }
  .hdr-act-btn { padding: 0 7px; font-size: 11.5px; }
  .np-kpis { padding-left: 0; border-left: none; padding-top: 12px; border-top: 1px solid var(--stage-hairline); width: 100%; }
  .radar-grid { grid-template-columns: minmax(0, 1fr); }
  .cert-card-body { flex-direction: column; align-items: flex-start; }
}
@media (prefers-reduced-motion: reduce) {
  .hdr-act-btn, .step-btn, .rec-row, .jump-link, .cert-btn, .delta-row, .delta-meter-fill, .delta-meter-avg, .fold-toggle-btn { transition: none; }
  .cert-btn:active { transform: none; }
}
</style>

<style>
.transcript-print-sheet { display: none; }

@media print {
  @page { size: A4 portrait; margin: 13mm 15mm; }
  body.has-transcript-print-sheet { background-color: #FFFFFF !important; color: #141C26 !important; }
  body.has-transcript-print-sheet > *:not(.transcript-print-sheet) { display: none !important; }
  body.has-transcript-print-sheet > .transcript-print-sheet {
    display: block !important;
    width: 100%;
    color: #141C26;
    background-color: #FFFFFF;
    font-family: 'PingFang SC', 'HarmonyOS Sans SC', 'Microsoft YaHei UI', system-ui, sans-serif;
    font-size: 11px;
    line-height: 1.5;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .transcript-print-sheet .tp-header { border-top: 3px solid #7A0C35; border-bottom: 1.5px solid #141C26; padding: 10px 0; margin-bottom: 14px; }
  .transcript-print-sheet .tp-masthead-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 8px; margin-bottom: 6px; border-bottom: 1px solid rgba(24, 47, 83, 0.18); }
  .transcript-print-sheet .tp-brand-row { display: flex; justify-content: space-between; align-items: center; font-size: 10px; font-weight: 600; color: #425063; margin-bottom: 6px; }
  .transcript-print-sheet .tp-doc-meta, .transcript-print-sheet .tp-class-code { font-size: 10px; color: #425063; white-space: nowrap; }
  .transcript-print-sheet .tp-title { margin: 0 0 8px; font-family: 'Noto Serif SC', 'Songti SC', Georgia, serif; font-size: 19px; font-weight: 700; letter-spacing: 0.03em; color: #141C26; text-align: center; }
  .transcript-print-sheet .tp-code-strip { display: flex; justify-content: space-between; align-items: center; padding: 5px 10px; border: 1px solid #141C26; border-left: 3px solid #7A0C35; background-color: #EFF1F4; font-size: 10.5px; }
  .transcript-print-sheet .tp-section { margin-bottom: 13px; break-inside: avoid; }
  .transcript-print-sheet .tp-sec-title { margin: 0 0 6px; padding-left: 8px; border-left: 3px solid #182F53; font-family: 'Noto Serif SC', 'Songti SC', Georgia, serif; font-size: 12.5px; font-weight: 700; color: #141C26; }
  .transcript-print-sheet .tp-info-table, .transcript-print-sheet .tp-data-table { width: 100%; border-collapse: collapse; table-layout: auto; }
  .transcript-print-sheet .tp-info-table th, .transcript-print-sheet .tp-info-table td, .transcript-print-sheet .tp-data-table th, .transcript-print-sheet .tp-data-table td { border: 1px solid #141C26; padding: 5px 7px; text-align: left; vertical-align: middle; }
  .transcript-print-sheet .tp-info-table th, .transcript-print-sheet .tp-data-table th { background-color: #EFF1F4; font-weight: 600; color: #141C26; white-space: nowrap; }
  .transcript-print-sheet .tp-mono { font-family: 'JetBrains Mono', Consolas, monospace; font-variant-numeric: tabular-nums; }
  .transcript-print-sheet .tp-num { text-align: right !important; white-space: nowrap; }
  .transcript-print-sheet .tp-idx { width: 36px; text-align: center !important; }
  .transcript-print-sheet .tp-empty { text-align: center !important; color: #68768A; padding: 8px !important; }
  .transcript-print-sheet .tp-honor-box { border: 1px solid #141C26; padding: 8px 10px; background-color: #FFFFFF; }
  .transcript-print-sheet .tp-honor-line { margin: 0 0 5px; }
  .transcript-print-sheet .tp-honor-list { margin: 0; padding-left: 16px; }
  .transcript-print-sheet .tp-honor-list li { margin-bottom: 3px; }
  .transcript-print-sheet .tp-honor-empty { margin: 0; color: #68768A; }
  .transcript-print-sheet .tp-footer { margin-top: 18px; padding-top: 12px; border-top: 1.5px solid #141C26; display: flex; align-items: flex-end; justify-content: space-between; gap: 18px; break-inside: avoid; }
  .transcript-print-sheet .tp-signatures { flex: 1 1 auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
  .transcript-print-sheet .tp-sign-col { display: flex; flex-direction: column; gap: 10px; }
  .transcript-print-sheet .tp-sign-label { font-weight: 600; color: #141C26; }
  .transcript-print-sheet .tp-sign-line { height: 26px; border-bottom: 1px solid #141C26; }
  .transcript-print-sheet .tp-sign-date { font-size: 10px; color: #425063; }
  .transcript-print-sheet .tp-verify-corner { flex-shrink: 0; display: flex; align-items: center; gap: 10px; padding: 6px 8px; border: 1px solid #141C26; background-color: #FFFFFF; }
  .transcript-print-sheet .tp-qr-box { line-height: 0; border: 1px solid #141C26; padding: 2px; background-color: #FFFFFF; }
  .transcript-print-sheet .tp-verify-meta { display: flex; flex-direction: column; gap: 3px; }
  .transcript-print-sheet .tp-verify-title { font-size: 10px; font-weight: 700; color: #7A0C35; }
  .transcript-print-sheet .tp-verify-code { font-size: 11px; font-weight: 700; color: #141C26; letter-spacing: 0.03em; }
  .transcript-print-sheet .tp-verify-tip { font-size: 9.5px; color: #425063; }
}
</style>
