<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import {
  Plus,
  RefreshCw,
  Check,
  X,
  UserPlus,
  ShieldCheck,
  KeyRound,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Columns3,
  Search,
} from 'lucide-vue-next'
import { api, authState, pushToast } from '../api/client'
import { useCurrentUser } from '../composables/useCurrentUser'
import { useCountUp, useRoleRefresh, useValuePulse, prefersReducedMotion } from '../composables/useMotion'
import { useDraftingSpotlight } from '../composables/useDraftingSpotlight'
import { usePageSearchShortcut } from '../composables/usePageSearchShortcut'
import { readUrlParams, syncUrlParams } from '../composables/useUrlState'
import {
  clampNumber,
  formatDateTime,
  formatMentorLabel,
  formatMilestoneCount,
  formatNumber,
  truncateText,
  extractErrorMessage,
} from '../utils/format'
import EditorialTabs from '../components/ui/EditorialTabs.vue'
import StatusBadge from '../components/ui/StatusBadge.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'
import BallotRaceTrack from '../components/voting/BallotRaceTrack.vue'
import CandidateGalleryCard from '../components/voting/CandidateGalleryCard.vue'
import CandidateCompareDrawer from '../components/voting/CandidateCompareDrawer.vue'
import PollIntegrityVerifyPanel from '../components/voting/PollIntegrityVerifyPanel.vue'
import PollArchiveSection from '../components/voting/PollArchiveSection.vue'
import VotingModals from '../components/voting/VotingModals.vue'

const props = defineProps({
  currentUser: { type: Object, default: null },
  initialContext: { type: Object, default: null },
})
const emit = defineEmits(['refresh-user'])
const { isTeacher, isCommittee, isStudentOrCommittee, myDisplayName } = useCurrentUser(() => props.currentUser)

const STATUS_META = {
  VOTING: { label: '投票进行中', tone: 'jade' },
  UPCOMING: { label: '即将开始', tone: 'brass' },
  ENDED: { label: '已结束公示', tone: 'muted' },
}

const VALID_POLL_PHASES = new Set(['ALL', 'ACTIVE', 'ENDED'])

function normalizePhaseParam(raw) {
  const token = String(raw || '').trim().toUpperCase()
  if (token === 'ACTIVE' || token === 'VOTING' || token === 'UPCOMING') return 'ACTIVE'
  if (token === 'ENDED' || token === 'ARCHIVED') return 'ENDED'
  if (token === 'ALL') return 'ALL'
  return ''
}

const loading = ref(false)
const loadError = ref('')
const polls = ref([])
const pollPhaseFilter = ref('ALL')
const activePollId = ref(null)
const candidateQuery = ref('')
const unvotedOnly = ref(false)
const busyCandId = ref(null)
const highlightedCandId = ref(null)
const pendingVotingTarget = ref(null)
const pendingReviewFocused = ref(false)
const highlightedPendingCandId = ref(null)
const quorumReady = ref(false)
const verifyOpen = ref(false)
const voteBlockNotice = ref(null)
const latestReceiptByPoll = reactive({})
const compareIds = ref([])
const showCompareDrawer = ref(false)

const ui = reactive({
  voteTarget: null,
  rejectTarget: null,
  closePollTarget: null,
  showApply: false,
  showCreatePoll: false,
  voting: false,
  rejecting: false,
  closingPoll: false,
  applying: false,
  creatingPoll: false,
})

let highlightTimer = null
let pendingFocusTimer = null
let highlightRafId = 0
let quorumRafId = 0
let fetchSeq = 0
let isApplyingContext = false
let isUnmounted = false
let pollTabsResizeObserver = null
let pollTabsObservedShell = null

const stageHostRef = ref(null)
const spotOverlayRef = ref(null)
const pollTabsHostRef = ref(null)
const pollTabsCanScrollRight = ref(false)
const searchInputRef = ref(null)
useDraftingSpotlight(stageHostRef, spotOverlayRef)
usePageSearchShortcut(searchInputRef, {
  enabled: () =>
    !ui.voteTarget &&
    !ui.rejectTarget &&
    !ui.closePollTarget &&
    !ui.showApply &&
    !ui.showCreatePoll &&
    !showCompareDrawer.value,
})

function formatPollTabTitle(poll) {
  const raw = String(poll?.poll_title || '').trim() || '评优场次'
  const term = String(poll?.term_name || '').trim()
  const statusUpper = String(poll?.poll_status || '').toUpperCase()
  const statusText =
    statusUpper === 'VOTING' ? '投票进行中' : statusUpper === 'UPCOMING' ? '即将开始' : '已结束归档'
  return term && !raw.includes(term) ? `[${statusText}] ${raw}（${term}）` : `[${statusText}] ${raw}`
}

function formatPollTabLabel(poll) {
  const raw = String(poll?.poll_title || '').trim()
  if (!raw) return '评优场次'
  const term = String(poll?.term_name || '').trim()
  let text = raw
  if (term && text.startsWith(term)) {
    text = text.slice(term.length).trim()
  }
  text = text
    .replace(/^20\d{2}\s*级\s*(?:人工智能\s*)?(?:[（(]?IEEE\s*荣誉班[)）]?)?[\s·：:-]*/i, '')
    .replace(/^\d{4}\s*[-–—]\s*\d{4}\s*学年(?:第[一二三四1-4]学期)?[\s·：:-]*/, '')
    .replace(/^[\s·：:-]+/, '')
    .trim()
  if (Array.from(text).length < 4) text = raw
  const concise = text
    .replace(/(?:班级)?(?:无记名)?(?:民主)?(?:推选|推荐|评议|评选|投票)+$/, '')
    .replace(/[\s·：:-]+$/, '')
    .trim()
  if (Array.from(concise).length >= 4) text = concise
  const statusUpper = String(poll?.poll_status || '').toUpperCase()
  const statusTag =
    pollPhaseFilter.value === 'ALL'
      ? statusUpper === 'VOTING'
        ? '[进行中] '
        : statusUpper === 'ENDED'
          ? '[归档] '
          : ''
      : ''
  return `${statusTag}${truncateText(text, pollPhaseFilter.value === 'ALL' ? 14 : 16)}`
}

const activePhasePolls = computed(() =>
  polls.value.filter((p) => String(p.poll_status || '').toUpperCase() !== 'ENDED'),
)
const archivedPhasePolls = computed(() =>
  polls.value.filter((p) => String(p.poll_status || '').toUpperCase() === 'ENDED'),
)
const hasMixedPhases = computed(
  () => activePhasePolls.value.length > 0 && archivedPhasePolls.value.length > 0,
)

const visiblePolls = computed(() => {
  if (pollPhaseFilter.value === 'ACTIVE') return activePhasePolls.value
  if (pollPhaseFilter.value === 'ENDED') return archivedPhasePolls.value
  return [...activePhasePolls.value, ...archivedPhasePolls.value]
})

const activePoll = computed(
  () =>
    visiblePolls.value.find((p) => Number(p.poll_id) === Number(activePollId.value)) ||
    visiblePolls.value[0] ||
    polls.value[0] ||
    null,
)

const activeStatus = computed(
  () => STATUS_META[String(activePoll.value?.poll_status || '').toUpperCase()] || STATUS_META.ENDED,
)

const pollTabItems = computed(() =>
  visiblePolls.value.map((p) => ({
    key: Number(p.poll_id),
    label: formatPollTabLabel(p),
    title: formatPollTabTitle(p),
    count: p.qualified_candidate_count ?? (p.candidates || []).filter((c) => c.qualify_status === 'QUALIFIED').length,
  })),
)

function syncPollTabOverflow() {
  const shell = pollTabsHostRef.value?.querySelector('.ed-tabs-shell')
  if (!shell) {
    pollTabsCanScrollRight.value = false
    return
  }
  pollTabsCanScrollRight.value = shell.scrollWidth - shell.clientWidth - shell.scrollLeft > 4
}

function unbindPollTabsScrollObserver() {
  if (pollTabsObservedShell) {
    pollTabsObservedShell.removeEventListener('scroll', syncPollTabOverflow)
    pollTabsObservedShell = null
  }
  if (pollTabsResizeObserver) {
    pollTabsResizeObserver.disconnect()
    pollTabsResizeObserver = null
  }
}

function bindPollTabsScrollObserver() {
  const shell = pollTabsHostRef.value?.querySelector('.ed-tabs-shell') || null
  if (shell === pollTabsObservedShell) {
    syncPollTabOverflow()
    return
  }
  unbindPollTabsScrollObserver()
  if (!shell) {
    pollTabsCanScrollRight.value = false
    return
  }
  pollTabsObservedShell = shell
  shell.addEventListener('scroll', syncPollTabOverflow, { passive: true })
  if (typeof ResizeObserver !== 'undefined') {
    pollTabsResizeObserver = new ResizeObserver(() => syncPollTabOverflow())
    pollTabsResizeObserver.observe(shell)
    if (shell.firstElementChild) pollTabsResizeObserver.observe(shell.firstElementChild)
  }
  syncPollTabOverflow()
}

function syncPollTabTitles() {
  const host = pollTabsHostRef.value
  if (!host) {
    unbindPollTabsScrollObserver()
    pollTabsCanScrollRight.value = false
    return
  }
  const items = pollTabItems.value
  const tabBtns = host.querySelectorAll('[role="tab"]')
  tabBtns.forEach((btn, idx) => {
    const fullTitle = items[idx]?.title || items[idx]?.label || ''
    if (fullTitle) {
      btn.setAttribute('title', fullTitle)
    }
  })
  bindPollTabsScrollObserver()
}

function handlePollTabsWheel(event) {
  const shell = pollTabsHostRef.value?.querySelector('.ed-tabs-shell')
  if (!shell || shell.scrollWidth <= shell.clientWidth + 1) return
  if (Math.abs(event.deltaY) > Math.abs(event.deltaX) && event.deltaY !== 0) {
    const prev = shell.scrollLeft
    shell.scrollLeft += event.deltaY
    syncPollTabOverflow()
    if (shell.scrollLeft !== prev && event.cancelable) {
      event.preventDefault()
    }
  }
}

const allCandidates = computed(() =>
  (activePoll.value?.candidates || []).map((c) => {
    const tags = Array.isArray(c.honor_tag_list)
      ? c.honor_tag_list
      : String(c.honor_tags || '')
          .replace(/[，、]/g, ',')
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean)
    const rawVoteCount = c.vote_count !== null && c.vote_count !== undefined ? Number(c.vote_count) : null
    const rawVoteRank = c.vote_rank !== null && c.vote_rank !== undefined ? Number(c.vote_rank) : null
    return {
      ...c,
      candidate_id: Number(c.candidate_id),
      milestone_count: formatMilestoneCount(c.milestone_count),
      raw_vote_count: Number.isFinite(rawVoteCount) ? rawVoteCount : null,
      raw_vote_rank: Number.isFinite(rawVoteRank) ? rawVoteRank : null,
      vote_count: Number(c.vote_count ?? 0),
      vote_rank: Number(c.vote_rank ?? 99),
      is_within_quota: Number(c.is_within_quota ?? 0) === 1 || c.is_within_quota === true,
      qualify_status: String(c.qualify_status || 'PENDING').toUpperCase(),
      voted_by_me: Boolean(c.voted_by_me || c.has_voted),
      honorSummary: tags.slice(0, 3).join(' · '),
      recentComments: Array.isArray(c.recent_comments) ? c.recent_comments : [],
    }
  }),
)

const qualifiedCandidates = computed(() => allCandidates.value.filter((c) => c.qualify_status === 'QUALIFIED'))

const displayCandidates = computed(() => {
  const list = [...qualifiedCandidates.value]
  if (isTeacher.value) {
    return list.sort(
      (a, b) =>
        a.vote_rank - b.vote_rank ||
        b.vote_count - a.vote_count ||
        a.candidate_id - b.candidate_id,
    )
  }
  return list.sort((a, b) => a.candidate_id - b.candidate_id)
})

const filteredDisplayCandidates = computed(() => {
  const kw = candidateQuery.value.trim().toLowerCase()
  return displayCandidates.value.filter((c) => {
    if (unvotedOnly.value && !isTeacher.value && c.voted_by_me) return false
    if (!kw) return true
    const haystack = [
      c.real_name,
      c.student_no,
      c.position_name,
      c.mentor_name,
      c.honorSummary,
      c.achievement_statement,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return haystack.includes(kw)
  })
})

const pendingCandidates = computed(() => allCandidates.value.filter((c) => c.qualify_status === 'PENDING'))
const maxVotesInPoll = computed(() => Math.max(1, ...qualifiedCandidates.value.map((c) => c.vote_count)))
const compareCandidates = computed(() =>
  compareIds.value
    .map((id) => qualifiedCandidates.value.find((c) => c.candidate_id === Number(id)))
    .filter(Boolean),
)

const myVoteStats = computed(() => {
  const p = activePoll.value
  if (!p) return { used: 0, max: 3, remaining: 3 }
  const max = Number(p.max_votes_per_student || 3)
  const used = Number(p.my_vote_count ?? allCandidates.value.filter((c) => c.voted_by_me).length)
  return {
    used,
    max,
    remaining: p.my_remaining_votes != null ? Number(p.my_remaining_votes) : Math.max(0, max - used),
  }
})

const quorumInfo = computed(() => {
  const p = activePoll.value
  if (!p) {
    return {
      uniqueVoters: 0,
      totalStudents: 60,
      pct: 0,
      pctText: '0.0',
      thresholdPct: 66.7,
      thresholdPctText: '66.7',
      scale: 0,
      met: false,
      requiredVoters: 40,
      missingVoters: 40,
    }
  }
  const totalRaw = Number(p.total_class_students)
  const totalStudents = Number.isFinite(totalRaw) && totalRaw > 0 ? Math.round(totalRaw) : 60

  const thresholdRaw = Number(p.quorum_threshold_pct)
  const thresholdPct = Number.isFinite(thresholdRaw) && thresholdRaw > 0 && thresholdRaw <= 100 ? thresholdRaw : 66.7

  let uniqueVoters = 0
  if (p.unique_voters_count != null && Number.isFinite(Number(p.unique_voters_count))) {
    uniqueVoters = Math.max(0, Math.round(Number(p.unique_voters_count)))
  } else {
    const totalCast = Math.max(0, Number(p.total_votes_cast || 0))
    const maxPer = Math.max(1, Number(p.max_votes_per_student || 3))
    uniqueVoters = totalCast > 0 ? Math.min(totalStudents, Math.ceil(totalCast / maxPer)) : 0
  }

  let pct = 0
  if (p.quorum_pct != null && Number.isFinite(Number(p.quorum_pct))) {
    pct = clampNumber(p.quorum_pct, 0, 100, 0)
  } else {
    pct = totalStudents > 0 ? clampNumber((uniqueVoters / totalStudents) * 100, 0, 100, 0) : 0
  }

  const requiredVoters = Math.min(totalStudents, Math.ceil((totalStudents * thresholdPct) / 100))
  let met = pct >= thresholdPct
  if (typeof p.quorum_met === 'boolean') {
    met = p.quorum_met
  } else if (p.quorum_met != null) {
    met = Number(p.quorum_met) === 1
  }
  const missingVoters = met ? 0 : Math.max(1, requiredVoters - uniqueVoters)

  return {
    uniqueVoters,
    totalStudents,
    pct,
    pctText: formatNumber(pct, 1),
    thresholdPct,
    thresholdPctText: Number.isInteger(thresholdPct) ? String(thresholdPct) : formatNumber(thresholdPct, 1),
    scale: clampNumber(pct / 100, 0, 1, 0),
    met,
    requiredVoters,
    missingVoters,
  }
})

const canClosePoll = computed(
  () => (isTeacher.value || isCommittee.value) && String(activePoll.value?.poll_status || '').toUpperCase() === 'VOTING',
)

const activeReceipt = computed(() => {
  const pid = Number(activePoll.value?.poll_id || 0)
  return pid ? latestReceiptByPoll[pid] || null : null
})

const animatedQuota = useCountUp(() => Number(activePoll.value?.award_quota || 0))
const animatedTotalVotes = useCountUp(() => Number(activePoll.value?.total_votes_cast || 0))
const animatedQualified = useCountUp(() => qualifiedCandidates.value.length)
const animatedUsedVotes = useCountUp(() => myVoteStats.value.used)
const animatedUniqueVoters = useCountUp(() => quorumInfo.value.uniqueVoters)
const usedVotesPulsing = useValuePulse(() => myVoteStats.value.used, 380)
const totalVotesPulsing = useValuePulse(() => Number(activePoll.value?.total_votes_cast || 0), 380)

function clearAllReceipts() {
  Object.keys(latestReceiptByPoll).forEach((k) => {
    delete latestReceiptByPoll[k]
  })
}

function resetSessionFeedback() {
  voteBlockNotice.value = null
  verifyOpen.value = false
  ui.closePollTarget = null
  clearAllReceipts()
}

function setPollPhaseFilter(next) {
  const normalized = normalizePhaseParam(next) || 'ALL'
  pollPhaseFilter.value = VALID_POLL_PHASES.has(normalized) ? normalized : 'ALL'
  const list = visiblePolls.value
  if (list.length && !list.some((p) => Number(p.poll_id) === Number(activePollId.value))) {
    activePollId.value = Number(list[0].poll_id)
  }
}

function buildFriendlyInterceptNotice(err, cand) {
  const rawMsg = String(err?.message || err?.data?.detail || err?.data?.message || '').trim()
  const maxVotes = myVoteStats.value.max
  if (
    rawMsg.includes('上限') ||
    rawMsg.includes('限投') ||
    rawMsg.includes('配额') ||
    rawMsg.includes('max_votes') ||
    myVoteStats.value.remaining <= 0
  ) {
    return {
      title: '已达本轮投票上限',
      detail: `您在本轮的 ${maxVotes} 票额度已全部用完，系统已拦截本次超额投票，无法继续投给 ${cand.real_name}。`,
    }
  }
  if (rawMsg.includes('重复') || rawMsg.includes('uk_cand_voter') || rawMsg.includes('唯一约束') || cand.voted_by_me) {
    return {
      title: '请勿重复投票',
      detail: `您已向「${cand.real_name}」投过选票，每位同学对同一候选人限投 1 票。`,
    }
  }
  if (rawMsg.includes('未审') || rawMsg.includes('资格') || rawMsg.includes('PENDING')) {
    return {
      title: '候选人暂未开放投票',
      detail: `「${cand.real_name}」尚未完成指导教师资格审查，暂不可接受投票。`,
    }
  }
  const cleaned = rawMsg
    .replace(/【[^】]*】/g, '')
    .replace(/（[^）]*(?:uk_|trg_|SQLSTATE)[^）]*）/gi, '')
    .replace(/\([^)]*(?:uk_|trg_|SQLSTATE)[^)]*\)/gi, '')
    .trim()
  return {
    title: '本次投票未通过校验',
    detail: cleaned || '当前操作未满足投票规则，请确认您的剩余票数与候选人状态。',
  }
}

async function loadPolls() {
  const seq = ++fetchSeq
  loading.value = true
  loadError.value = ''
  try {
    const res = await api.get('/governance/polls')
    if (isUnmounted || seq !== fetchSeq) return
    const list = Array.isArray(res) ? res : res?.polls || res?.items || []
    polls.value = Array.isArray(list) ? list : []
    if (!hasMixedPhases.value) pollPhaseFilter.value = 'ALL'
    const pool = visiblePolls.value.length ? visiblePolls.value : polls.value
    if (pool.length && !pool.some((p) => Number(p.poll_id) === Number(activePollId.value))) {
      activePollId.value = Number((pool.find((p) => p.poll_status === 'VOTING') || pool[0]).poll_id)
    }
    const validIds = new Set(qualifiedCandidates.value.map((c) => c.candidate_id))
    compareIds.value = compareIds.value.filter((id) => validIds.has(Number(id)))
    if (compareIds.value.length === 0) showCompareDrawer.value = false
    if (pendingVotingTarget.value) {
      await resolvePendingVotingTarget()
    }
  } catch (err) {
    if (isUnmounted || seq !== fetchSeq) return
    const msg = extractErrorMessage(err, '网络或服务异常，请稍后重试')
    loadError.value = msg || '加载评优投票数据失败，请检查网络后重试'
    if (msg) pushToast({ type: 'danger', title: '加载评优项目失败', message: msg })
  } finally {
    if (!isUnmounted && seq === fetchSeq) loading.value = false
  }
}

function handleRetryLoad() {
  if (loading.value) return
  loadPolls()
}

async function runAction(busyKey, fn, okTitle, okFallback, errTitle, errFallback, onSuccess) {
  if (busyKey) ui[busyKey] = true
  try {
    const res = await fn()
    if (onSuccess) onSuccess(res)
    pushToast({ type: 'success', title: okTitle, message: res?.message || okFallback })
    emit('refresh-user')
    await loadPolls()
  } catch (err) {
    const msg = extractErrorMessage(err, errFallback)
    if (msg) pushToast({ type: 'danger', title: errTitle, message: msg })
  } finally {
    if (busyKey) ui[busyKey] = false
  }
}

function handleCandidateVoteClick(cand) {
  if (
    isTeacher.value ||
    cand.voted_by_me ||
    myVoteStats.value.remaining <= 0 ||
    cand.qualify_status !== 'QUALIFIED' ||
    activePoll.value?.poll_status !== 'VOTING'
  ) {
    return
  }
  ui.voteTarget = cand
}

async function castVoteDirect(cand, commentText, busyKey = '') {
  if (isTeacher.value || busyCandId.value || (busyKey && ui[busyKey])) return
  busyCandId.value = cand.candidate_id
  if (busyKey) ui[busyKey] = true
  const trimmed = String(commentText || '').trim()
  const pollId = Number(activePoll.value?.poll_id || cand.poll_id || 0)

  try {
    const res = await api.post(`/governance/candidates/${cand.candidate_id}/vote`, {
      voter_comment: trimmed,
      comment: trimmed,
    })
    voteBlockNotice.value = null

    const rawCode = String(res?.vote_receipt_code || res?.receipt_code || res?.receipt?.code || '').trim()
    const displayCode = rawCode || (res?.vote_id ? `VOTE-${String(res.vote_id).padStart(6, '0')}` : '已计入')
    if (pollId) {
      latestReceiptByPoll[pollId] = {
        code: displayCode,
        verifiable: Boolean(rawCode),
        candidateName: res?.candidate?.real_name || cand.real_name,
        votedAt: res?.voted_at || res?.created_at || new Date().toISOString(),
      }
    }

    pushToast({
      type: 'success',
      title: '投票成功',
      message: rawCode
        ? '选票已安全投入保密票箱，已为您生成匿名投票凭证'
        : `已为「${cand.real_name}」投出一票，选票已安全计入保密票箱`,
    })
    emit('refresh-user')
    await loadPolls()
  } catch (err) {
    const isBlocked = Boolean(
      err?.triggerBlocked === true ||
        err?.trigger_blocked === true ||
        err?.sqlState === '45000' ||
        err?.sqlstate === '45000',
    )
    if (isBlocked) {
      voteBlockNotice.value = buildFriendlyInterceptNotice(err, cand)
    } else {
      const msg = extractErrorMessage(err, '请稍后重试')
      if (msg) pushToast({ type: 'danger', title: '投票未通过', message: msg })
    }
  } finally {
    if (busyKey) ui[busyKey] = false
    busyCandId.value = null
  }
}

async function submitModalVote(commentText) {
  if (!ui.voteTarget || ui.voting || busyCandId.value) return
  await castVoteDirect(ui.voteTarget, commentText, 'voting')
  ui.voteTarget = null
}

function dismissActiveReceipt() {
  const pid = Number(activePoll.value?.poll_id || 0)
  if (pid && latestReceiptByPoll[pid]) {
    delete latestReceiptByPoll[pid]
  }
}

async function handleReviewCandidate(cand, targetStatus, remarkText = '', busyKey = '') {
  if (!isTeacher.value || busyCandId.value) return
  busyCandId.value = cand.candidate_id
  const remark = String(remarkText || '').trim()
  try {
    await runAction(
      busyKey,
      () =>
        api.post(`/governance/candidates/${cand.candidate_id}/review`, {
          qualify_status: targetStatus,
          decision: targetStatus,
          status: targetStatus,
          review_remark: remark,
          comment: remark,
        }),
      targetStatus === 'QUALIFIED' ? '已通过参评资格' : '已驳回参评申请',
      `${cand.real_name} 的资格审查已完成`,
      '资格审查失败',
      '请检查当前角色权限',
    )
  } finally {
    busyCandId.value = null
  }
}

async function submitRejectCandidate(remarkText) {
  if (!ui.rejectTarget || ui.rejecting || busyCandId.value) return
  await handleReviewCandidate(ui.rejectTarget, 'REJECTED', remarkText, 'rejecting')
  ui.rejectTarget = null
}

const handleApplyCandidate = (payload) =>
  !isTeacher.value &&
  activePoll.value &&
  runAction(
    'applying',
    () => api.post(`/governance/polls/${activePoll.value.poll_id}/apply`, payload),
    '申报已提交',
    '等待指导教师完成资格审查',
    '申报未通过',
    '请核对申报信息',
    () => {
      ui.showApply = false
    },
  )

const handleCreatePoll = (payload) =>
  isCommittee.value &&
  runAction(
    'creatingPoll',
    () => api.post('/governance/polls', payload),
    '评优项目已创建',
    '已开启民主评议投票',
    '创建评优项目失败',
    '请核对填写内容',
    (res) => {
      ui.showCreatePoll = false
      pollPhaseFilter.value = 'ALL'
      if (res?.poll_id) activePollId.value = Number(res.poll_id)
    },
  )

async function confirmClosePoll() {
  const target = ui.closePollTarget || activePoll.value
  if (!target || (!isTeacher.value && !isCommittee.value)) return
  const targetPollId = Number(target.poll_id)
  await runAction(
    'closingPoll',
    () => api.patch(`/governance/polls/${targetPollId}/close`),
    '已结束投票并公示结果',
    '本轮评优已封箱归档，正式当选名单已面向全班公示',
    '结束投票失败',
    '请核对当前角色权限与项目状态',
    () => {
      ui.closePollTarget = null
      pollPhaseFilter.value = 'ALL'
      activePollId.value = targetPollId
    },
  )
}

function clearHighlightHandles() {
  if (highlightRafId && typeof window !== 'undefined') {
    window.cancelAnimationFrame(highlightRafId)
    highlightRafId = 0
  }
  if (highlightTimer !== null) {
    clearTimeout(highlightTimer)
    highlightTimer = null
  }
  if (pendingFocusTimer !== null) {
    clearTimeout(pendingFocusTimer)
    pendingFocusTimer = null
  }
}

function parseBoolFlag(val) {
  if (typeof val === 'boolean') return val
  if (typeof val === 'number') return val !== 0
  const norm = String(val ?? '').trim().toLowerCase()
  return norm === '1' || norm === 'true' || norm === 'yes'
}

async function scrollToPendingReviewSection(candidateId = null) {
  if (isUnmounted || !isTeacher.value) return
  await nextTick()
  const section = document.getElementById('voting-pending-review-section')
  if (!section) return
  section.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' })
  if (pendingFocusTimer !== null) {
    clearTimeout(pendingFocusTimer)
    pendingFocusTimer = null
  }
  pendingReviewFocused.value = true
  highlightedPendingCandId.value = candidateId ? Number(candidateId) : null
  pendingFocusTimer = setTimeout(() => {
    pendingFocusTimer = null
    if (!isUnmounted) {
      pendingReviewFocused.value = false
      highlightedPendingCandId.value = null
    }
  }, 1600)
}

async function resolvePendingVotingTarget() {
  const target = pendingVotingTarget.value
  if (!target || !polls.value.length) return
  pendingVotingTarget.value = null

  let matchedPoll = null
  if (target.pollId) {
    matchedPoll = polls.value.find((p) => Number(p.poll_id) === Number(target.pollId)) || null
  }
  if (!matchedPoll && target.candidateId) {
    matchedPoll =
      polls.value.find((p) =>
        (p.candidates || []).some((c) => Number(c.candidate_id) === Number(target.candidateId)),
      ) || null
  }
  if (!matchedPoll && target.focusPendingReview) {
    matchedPoll =
      polls.value.find((p) =>
        (p.candidates || []).some((c) => String(c.qualify_status || '').toUpperCase() === 'PENDING'),
      ) || null
  }

  isApplyingContext = true
  try {
    if (target.phaseFilter) {
      if (target.phaseFilter === 'ALL') {
        pollPhaseFilter.value = 'ALL'
      } else if (hasMixedPhases.value) {
        pollPhaseFilter.value = target.phaseFilter
      }
    }

    if (matchedPoll) {
      if (!visiblePolls.value.some((p) => Number(p.poll_id) === Number(matchedPoll.poll_id))) {
        pollPhaseFilter.value = 'ALL'
      }
      activePollId.value = Number(matchedPoll.poll_id)
    }

    if (typeof target.query === 'string') {
      candidateQuery.value = target.query
    }
    if (target.unvotedOnly !== null && !isTeacher.value) {
      unvotedOnly.value = Boolean(target.unvotedOnly)
    }

    await nextTick()
  } finally {
    isApplyingContext = false
  }

  if (target.candidateId) {
    const isPendingCand = pendingCandidates.value.some(
      (c) => Number(c.candidate_id) === Number(target.candidateId),
    )
    if (isPendingCand && isTeacher.value) {
      await scrollToPendingReviewSection(target.candidateId)
      return
    }
    if (qualifiedCandidates.value.some((c) => Number(c.candidate_id) === Number(target.candidateId))) {
      await nextTick()
      focusCandidateCard(target.candidateId)
      return
    }
  }

  if (target.focusPendingReview && isTeacher.value && pendingCandidates.value.length > 0) {
    await scrollToPendingReviewSection()
  }
}

function applyInitialContext(ctx) {
  if (!ctx || typeof ctx !== 'object') return

  const rawPollId = Number(ctx.pollId ?? ctx.poll_id)
  const pollId = Number.isInteger(rawPollId) && rawPollId > 0 ? rawPollId : null
  const rawCandId = Number(ctx.candidateId ?? ctx.candidate_id)
  const candidateId = Number.isInteger(rawCandId) && rawCandId > 0 ? rawCandId : null

  const rawStatus = String(ctx.status || '').trim().toUpperCase()
  const rawTab = String(ctx.tab || '').trim().toUpperCase()

  let phaseFilter = ''
  let focusPendingReview = false

  for (const token of [rawStatus, rawTab]) {
    if (!token) continue
    if (token === 'ACTIVE' || token === 'VOTING' || token === 'UPCOMING') {
      phaseFilter = 'ACTIVE'
    } else if (token === 'ENDED' || token === 'ARCHIVED') {
      phaseFilter = 'ENDED'
    } else if (token === 'ALL') {
      phaseFilter = 'ALL'
    } else if (
      token === 'PENDING' ||
      token === 'REVIEW' ||
      token === 'PENDING_CANDIDATES' ||
      token === 'CANDIDATES_PENDING'
    ) {
      focusPendingReview = true
    }
  }

  const rawQuery = ctx.q ?? ctx.search ?? ctx.keyword
  const query = typeof rawQuery === 'string' ? rawQuery.trim() : null
  const rawUnvoted = ctx.unvotedOnly ?? ctx.unvoted
  const unvotedFlag = rawUnvoted !== undefined ? parseBoolFlag(rawUnvoted) : null

  if (query !== null) candidateQuery.value = query
  if (unvotedFlag !== null && !isTeacher.value) unvotedOnly.value = unvotedFlag

  if (pollId || candidateId || phaseFilter || focusPendingReview || query !== null || unvotedFlag !== null) {
    pendingVotingTarget.value = {
      pollId,
      candidateId,
      phaseFilter,
      focusPendingReview,
      query,
      unvotedOnly: unvotedFlag,
    }
    if (polls.value.length > 0) {
      resolvePendingVotingTarget()
    }
  }
}

function focusCandidateCard(candidateId) {
  if (isUnmounted) return
  const id = Number(candidateId)
  if (candidateQuery.value || unvotedOnly.value) {
    candidateQuery.value = ''
    unvotedOnly.value = false
  }
  const el = document.getElementById(`cand-card-${id}`)
  if (el) {
    el.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' })
  }
  highlightedCandId.value = null
  clearHighlightHandles()
  if (typeof window === 'undefined') return
  highlightRafId = window.requestAnimationFrame(() => {
    highlightRafId = 0
    if (isUnmounted) return
    highlightedCandId.value = id
    highlightTimer = setTimeout(() => {
      highlightTimer = null
      if (!isUnmounted) highlightedCandId.value = null
    }, 1050)
  })
}

function isInCompare(candidateId) {
  return compareIds.value.includes(Number(candidateId))
}

function toggleCompareCandidate(candidateId) {
  const id = Number(candidateId)
  if (compareIds.value.includes(id)) {
    compareIds.value = compareIds.value.filter((item) => item !== id)
    if (compareIds.value.length === 0) showCompareDrawer.value = false
    return
  }
  if (compareIds.value.length >= 3) {
    pushToast({
      type: 'warning',
      title: '最多对比 3 位候选人',
      message: '请先移出一位候选人后再添加新的对比对象',
    })
    return
  }
  compareIds.value = [...compareIds.value, id]
}

function removeFromCompare(candOrId) {
  const id = Number(typeof candOrId === 'object' ? candOrId?.candidate_id : candOrId)
  compareIds.value = compareIds.value.filter((item) => item !== id)
  if (compareIds.value.length === 0) showCompareDrawer.value = false
}

function clearCompare() {
  compareIds.value = []
  showCompareDrawer.value = false
}

function openCompareDrawer() {
  if (compareIds.value.length < 2) {
    pushToast({
      type: 'info',
      title: '请先勾选候选人',
      message: '请在正式候选人卡片底部选择 2–3 位候选人后开启横向对比',
    })
    return
  }
  showCompareDrawer.value = true
}

watch(
  pollTabItems,
  () => {
    nextTick(syncPollTabTitles)
  },
  { immediate: true, flush: 'post' },
)

watch(activePollId, () => {
  voteBlockNotice.value = null
  compareIds.value = []
  showCompareDrawer.value = false
  if (isApplyingContext) return
  candidateQuery.value = ''
  unvotedOnly.value = false
})

watch(pollPhaseFilter, (val) => {
  const safe = VALID_POLL_PHASES.has(val) ? val : 'ALL'
  syncUrlParams(
    { status: safe === 'ALL' ? null : safe },
    { isTeacher: isTeacher.value },
  )
})

watch(
  () => props.initialContext,
  (ctx) => {
    if (ctx) applyInitialContext(ctx)
  },
  { deep: true },
)

watch(
  () => authState.activeClassId,
  (nextId, prevId) => {
    if (nextId !== prevId) {
      polls.value = []
      loadError.value = ''
      pollPhaseFilter.value = 'ALL'
      activePollId.value = null
      candidateQuery.value = ''
      unvotedOnly.value = false
      compareIds.value = []
      showCompareDrawer.value = false
      resetSessionFeedback()
      loadPolls()
    }
  },
)

useRoleRefresh(
  () => props.currentUser,
  () => {
    resetSessionFeedback()
    loadPolls()
  },
  { delay: 80 },
)

onMounted(() => {
  const urlState = readUrlParams({ isTeacher: isTeacher.value })
  const urlPhase = normalizePhaseParam(urlState.status)
  if (urlPhase && VALID_POLL_PHASES.has(urlPhase)) {
    pollPhaseFilter.value = urlPhase
  }
  if (props.initialContext) applyInitialContext(props.initialContext)
  loadPolls()
  nextTick(syncPollTabTitles)
  if (prefersReducedMotion() || typeof window === 'undefined') {
    quorumReady.value = true
  } else {
    quorumRafId = window.requestAnimationFrame(() => {
      quorumRafId = 0
      if (!isUnmounted) quorumReady.value = true
    })
  }
})

onBeforeUnmount(() => {
  isUnmounted = true
  fetchSeq += 1
  clearHighlightHandles()
  unbindPollTabsScrollObserver()
  if (quorumRafId && typeof window !== 'undefined') {
    window.cancelAnimationFrame(quorumRafId)
    quorumRafId = 0
  }
})
</script>

<template>
  <div class="voting-page">
    <header class="voting-header ed-page-head clip-reveal" style="--i: 0">
      <div class="voting-heading ed-page-head-main">
        <h1 class="voting-title ed-page-title">
          {{ isTeacher ? '评优投票后台监控与资格审查' : '民主评优投票' }}
        </h1>
        <p class="voting-sub ed-page-sub mono-meta">
          {{
            isTeacher
              ? '指导教师专属后台 · 实时参投率、得票排行与候选人资格审查'
              : '无记名民主评议 · 每人按限额实名参与投票'
          }}
        </p>
      </div>
      <div class="voting-actions ed-page-head-actions">
        <button
          v-if="!isTeacher && activePoll?.poll_status === 'VOTING'"
          type="button"
          class="ed-btn ed-btn--outline"
          @click="ui.showApply = true"
        >
          <UserPlus :size="15" aria-hidden="true" />
          <span>自荐参选</span>
        </button>
        <button
          v-if="isCommittee"
          type="button"
          class="ed-btn ed-btn--ink"
          @click="ui.showCreatePoll = true"
        >
          <Plus :size="15" aria-hidden="true" />
          <span>发起评优</span>
        </button>
        <button
          type="button"
          class="ed-icon-btn"
          :title="isTeacher ? '刷新计票与参投数据' : '刷新评优场次'"
          :aria-label="isTeacher ? '刷新计票与参投数据' : '刷新评优场次'"
          :disabled="loading"
          @click="loadPolls"
        >
          <RefreshCw :size="15" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        </button>
      </div>
    </header>

    <div v-if="polls.length > 1 && activePollId !== null" class="filter-bar poll-switcher-bar">
      <div
        ref="pollTabsHostRef"
        class="filter-tabs"
        :class="{ 'has-right-fade': pollTabsCanScrollRight }"
        @wheel="handlePollTabsWheel"
      >
        <EditorialTabs
          v-model="activePollId"
          :items="pollTabItems"
          size="md"
          aria-label="评优场次切换"
        />
      </div>
      <div v-if="hasMixedPhases" class="view-switch poll-phase-switch" role="group" aria-label="按评优状态筛选">
        <button
          type="button"
          class="view-switch-btn mono-meta"
          :class="{ 'is-active': pollPhaseFilter === 'ALL' }"
          :aria-pressed="pollPhaseFilter === 'ALL'"
          :title="`查看全部评优场次（共 ${polls.length} 期）`"
          @click="setPollPhaseFilter('ALL')"
        >
          全部 ({{ polls.length }})
        </button>
        <button
          type="button"
          class="view-switch-btn mono-meta"
          :class="{ 'is-active': pollPhaseFilter === 'ACTIVE' }"
          :aria-pressed="pollPhaseFilter === 'ACTIVE'"
          :title="`仅看进行中评优场次（共 ${activePhasePolls.length} 期）`"
          @click="setPollPhaseFilter('ACTIVE')"
        >
          进行中 ({{ activePhasePolls.length }})
        </button>
        <button
          type="button"
          class="view-switch-btn mono-meta"
          :class="{ 'is-active': pollPhaseFilter === 'ENDED' }"
          :aria-pressed="pollPhaseFilter === 'ENDED'"
          :title="`仅看已归档评优场次（共 ${archivedPhasePolls.length} 期）`"
          @click="setPollPhaseFilter('ENDED')"
        >
          已归档 ({{ archivedPhasePolls.length }})
        </button>
      </div>
    </div>

    <div v-if="loadError && activePoll" class="voting-error-banner" role="alert">
      <span>{{ loadError }}</span>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="loading"
        @click="handleRetryLoad"
      >
        <RefreshCw :size="13" :class="{ 'is-spinning': loading }" aria-hidden="true" />
        <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
      </button>
    </div>

    <div v-if="loading && !activePoll" class="voting-skeleton" aria-busy="true">
      <SkeletonLoader variant="card-grid" :count="3" label="正在加载班级评优投票数据" />
    </div>

    <EmptyState
      v-else-if="loadError && !activePoll"
      variant="grid"
      bordered
      code="LOAD FAILED"
      title="评优投票数据加载失败"
      :description="loadError"
    >
      <template #action>
        <button
          type="button"
          class="ed-btn ed-btn--ink ed-btn--sm"
          :disabled="loading"
          @click="handleRetryLoad"
        >
          <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
          <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
        </button>
      </template>
    </EmptyState>

    <EmptyState
      v-else-if="!activePoll"
      variant="grid"
      bordered
      code="NO ACTIVE POLL"
      title="暂无进行中的评优项目"
      description="班委发起评优项目后，同学可在此自荐参选并参与无记名民主投票。"
    />

    <Transition v-else name="poll-switch" mode="out-in">
      <div :key="activePoll.poll_id" class="poll-content-shell">
        <section ref="stageHostRef" class="dark-stage stage-curtain poll-stage" aria-label="当前评优项目概览">
        <div ref="spotOverlayRef" class="stage-spotlight-layer" aria-hidden="true" />

        <div class="poll-stage-main">
          <div class="poll-stage-left">
            <div class="voting-actions">
              <StatusBadge :tone="activeStatus.tone" :label="activeStatus.label" dot size="sm" />
              <span class="ed-tag is-on-dark mono-meta">{{ activePoll.term_name || '本学期' }}</span>
              <span class="ed-tag is-on-dark">{{ activePoll.poll_category }}</span>
              <span class="ed-tag is-on-dark">{{ activePoll.is_anonymous ? '无记名计票' : '实名评议' }}</span>
            </div>
            <h2 class="poll-stage-title display-title">{{ activePoll.poll_title }}</h2>
            <p class="poll-stage-desc">{{ activePoll.description }}</p>
            <div class="poll-stage-meta mono-meta">
              <span>截止 {{ formatDateTime(activePoll.end_time) }}</span>
              <span>监督教师 {{ activePoll.supervisor_teacher_name || '指导教师' }}</span>
            </div>
          </div>

          <div class="poll-stage-metrics" :class="{ 'is-voter-only': !isTeacher }">
            <div v-if="!isTeacher" class="stage-kpi">
              <span class="stage-kpi-sub mono-meta">我的投票进度</span>
              <strong class="stage-kpi-val display-num" :class="myVoteStats.remaining === 0 ? 'is-brass' : 'is-crimson'">
                已投 <span class="tabular-nums" :class="{ 'num-pulse': usedVotesPulsing }">{{ animatedUsedVotes }}</span> / {{ myVoteStats.max }} 票
              </strong>
              <span class="stage-kpi-sub">
                <template v-if="activePoll.poll_status === 'ENDED'">
                  本轮投票已截止（剩余 {{ myVoteStats.remaining }} 票） · 拟评选 {{ activePoll.award_quota }} 名
                </template>
                <template v-else>
                  剩余 {{ myVoteStats.remaining }} 票可投 · 差额当选 {{ activePoll.award_quota ?? activePoll.quota }} 名
                </template>
              </span>
            </div>
            <template v-else>
              <div class="stage-kpi">
                <span class="stage-kpi-sub mono-meta">拟推荐名额</span>
                <strong class="stage-kpi-val display-num is-brass">{{ animatedQuota }} 名</strong>
                <span class="stage-kpi-sub">每人限投 {{ activePoll.max_votes_per_student }} 票 · 正式候选 {{ animatedQualified }} 人</span>
              </div>

              <div class="stage-kpi">
                <span class="stage-kpi-sub mono-meta">累计总选票</span>
                <strong class="stage-kpi-val display-num tabular-nums" :class="{ 'num-pulse': totalVotesPulsing }">{{ animatedTotalVotes }}</strong>
                <span class="stage-kpi-sub">指导教师后台实时汇总 · 待资格审查 {{ pendingCandidates.length }} 人</span>
              </div>
            </template>
          </div>
        </div>

        <div v-if="isTeacher" class="poll-quorum-band" aria-label="参与人数进度与法定人数状态">
          <div class="quorum-head">
            <div class="quorum-title-group">
              <span class="quorum-label">参与进度 · 法定有效人数监控仪</span>
              <span class="quorum-threshold-note mono-meta">达标线 {{ quorumInfo.thresholdPctText }}%</span>
            </div>
            <span class="quorum-pill" :class="quorumInfo.met ? 'is-met' : 'is-pending'">
              <Check v-if="quorumInfo.met" :size="12" aria-hidden="true" />
              <span>{{ quorumInfo.met ? '已达法定人数' : `还差 ${quorumInfo.missingVoters} 人达标` }}</span>
            </span>
          </div>

          <div
            class="quorum-meter-wrap"
            role="progressbar"
            :aria-valuenow="Math.round(quorumInfo.pct)"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="`已投票 ${quorumInfo.uniqueVoters} / ${quorumInfo.totalStudents} 人，参与率 ${quorumInfo.pctText}%`"
          >
            <div class="quorum-track">
              <div
                class="quorum-fill"
                :class="quorumInfo.met ? 'is-met' : 'is-pending'"
                :style="{ transform: `scaleX(${quorumReady ? quorumInfo.scale : 0})` }"
              />
            </div>
            <span
              class="quorum-benchmark"
              :style="{ left: `${quorumInfo.thresholdPct}%` }"
              :title="`法定有效人数基准线：${quorumInfo.thresholdPctText}%（${quorumInfo.requiredVoters}人）`"
              aria-hidden="true"
            />
          </div>

          <div class="quorum-foot mono-meta">
            <span class="quorum-voters-text">
              已投票 <strong class="quorum-voters-num">{{ animatedUniqueVoters }} / {{ quorumInfo.totalStudents }}</strong> 人
            </span>
            <span class="quorum-rate-text">当前参与率 {{ quorumInfo.pctText }}%</span>
          </div>
        </div>

        <div v-else class="poll-confidential-band" role="note">
          <ShieldCheck :size="15" class="confidential-icon" aria-hidden="true" />
          <span>无记名保密计票进行中：为保障公平公正，实时得票数与参投监控仅对监督指导教师开放。</span>
        </div>

        <div class="poll-stage-bar">
          <span class="mono-meta stage-kpi-sub stage-guard-note">
            <template v-if="isTeacher && activePoll.poll_status === 'VOTING'">
              监督教师监票视角 · 投票进行中，可随时审定候选人资格或结束投票并公示结果
            </template>
            <template v-else-if="isTeacher && activePoll.poll_status === 'ENDED'">
              本轮计票已封箱归档 · 正式当选名单已面向全班公示
            </template>
            <template v-else-if="isTeacher">
              全程无记名计票 · 监督教师后台核验
            </template>
            <template v-else-if="activePoll.poll_status === 'VOTING'">
              实名限额防重 · 无记名票箱隔离 · 每人限投 {{ activePoll.max_votes_per_student }} 票
            </template>
            <template v-else-if="activePoll.poll_status === 'ENDED'">
              本轮计票已封箱归档 · 可随时输入凭证码核验历史选票
            </template>
            <template v-else>
              全程无记名计票 · 投票凭证核验通道已开启
            </template>
          </span>

          <div class="stage-bar-controls">
            <button
              v-if="canClosePoll"
              type="button"
              class="stage-close-poll-btn"
              :disabled="ui.closingPoll"
              @click="ui.closePollTarget = activePoll"
            >
              <CheckCircle2 :size="13" aria-hidden="true" />
              <span>{{ ui.closingPoll ? '结项中…' : '结束投票并公示结果' }}</span>
            </button>
            <button
              v-if="!isTeacher"
              type="button"
              class="stage-verify-toggle"
              :class="{ 'is-open': verifyOpen }"
              :aria-expanded="verifyOpen"
              aria-controls="receipt-verify-panel"
              @click="verifyOpen = !verifyOpen"
            >
              <KeyRound :size="13" aria-hidden="true" />
              <span>查验我的选票</span>
              <ChevronUp v-if="verifyOpen" :size="13" aria-hidden="true" />
              <ChevronDown v-else :size="13" aria-hidden="true" />
            </button>
          </div>
        </div>
      </section>

      <PollIntegrityVerifyPanel
        v-model:verify-open="verifyOpen"
        :is-teacher="isTeacher"
        :poll-id="activePoll.poll_id"
        :receipt="activeReceipt"
        @dismiss-receipt="dismissActiveReceipt"
      />

      <Transition name="panel-slide">
        <div v-if="voteBlockNotice" class="intercept-inline-notice" role="alert">
          <div class="intercept-inline-left">
            <AlertTriangle :size="16" class="text-accent intercept-inline-icon" aria-hidden="true" />
            <div class="intercept-inline-text">
              <strong>{{ voteBlockNotice.title }}</strong>
              <span>{{ voteBlockNotice.detail }}</span>
            </div>
          </div>
          <button
            type="button"
            class="strip-close-btn"
            aria-label="关闭提示"
            @click="voteBlockNotice = null"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </div>
      </Transition>

      <PollArchiveSection
        :poll="activePoll"
        :qualified-candidates="qualifiedCandidates"
        :is-teacher="isTeacher"
        :quorum-info="quorumInfo"
        @select-candidate="focusCandidateCard"
      />

      <BallotRaceTrack
        v-if="isTeacher && qualifiedCandidates.length > 0"
        :poll="activePoll"
        :candidates="qualifiedCandidates"
        :pending-count="pendingCandidates.length"
        @select-candidate="focusCandidateCard"
      />

      <section
        v-if="isTeacher && pendingCandidates.length > 0"
        id="voting-pending-review-section"
        class="section-rule section-block"
        :class="{ 'is-context-focus': pendingReviewFocused }"
      >
        <div class="block-head">
          <div class="voting-actions">
            <ShieldCheck :size="16" class="text-brass" aria-hidden="true" />
            <h2 class="section-title">待资格审查候选人</h2>
            <StatusBadge tone="brass" :label="`${pendingCandidates.length} 人待审`" size="sm" mono />
          </div>
          <span class="block-hint">通过后进入正式候选榜单开放全班投票</span>
        </div>
        <div class="ed-table-wrap">
          <table class="ed-table">
            <thead>
              <tr>
                <th>候选人 / 学号</th>
                <th>指导导师</th>
                <th>代表性实绩</th>
                <th>代表荣誉与申报事迹</th>
                <th class="num-col">资格审查</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="pc in pendingCandidates"
                :key="pc.candidate_id"
                :class="{ 'is-pending-focus': Number(pc.candidate_id) === Number(highlightedPendingCandId) }"
              >
                <td>
                  <div class="pend-name" :title="pc.real_name">{{ pc.real_name }}</div>
                  <div v-if="pc.student_no" class="mono-meta text-muted tabular-nums whitespace-nowrap">{{ pc.student_no }}</div>
                </td>
                <td>
                  <span class="pend-mentor" :title="`指导导师：${formatMentorLabel(pc.mentor_name, '待指派')}`">指导导师：{{ formatMentorLabel(pc.mentor_name, '待指派') }}</span>
                </td>
                <td>
                  <span class="pend-milestone mono-meta tabular-nums">代表性实绩：{{ pc.milestone_count }} 项</span>
                </td>
                <td class="pend-desc-cell">
                  <div v-if="pc.honorSummary" class="pend-honors" :title="pc.honor_tags || pc.honorSummary">{{ pc.honorSummary }}</div>
                  <p class="pend-statement" :title="pc.achievement_statement || undefined">{{ pc.achievement_statement }}</p>
                </td>
                <td class="num-col">
                  <div class="pend-actions">
                    <button
                      type="button"
                      class="ed-btn ed-btn--ink ed-btn--sm"
                      :disabled="busyCandId === pc.candidate_id"
                      @click="handleReviewCandidate(pc, 'QUALIFIED')"
                    >
                      <Check :size="13" aria-hidden="true" />
                      <span>通过资格</span>
                    </button>
                    <button
                      type="button"
                      class="ed-btn ed-btn--outline ed-btn--sm"
                      :disabled="busyCandId === pc.candidate_id"
                      @click="ui.rejectTarget = pc"
                    >
                      <X :size="13" aria-hidden="true" />
                      <span>驳回</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="section-rule section-block">
        <div class="block-head">
          <div class="voting-actions">
            <h2 class="section-title">
              {{ isTeacher ? '正式候选人实时得票明细' : '正式候选人名册' }}
            </h2>
            <StatusBadge tone="ink" :label="`${displayCandidates.length} 人参评`" size="sm" mono />
            <span class="block-hint mono-meta">
              {{
                isTeacher
                  ? `按得票数实时排序 · 拟推荐前 ${activePoll.award_quota} 名`
                  : `中性候选顺序 · 拟评选 ${activePoll.award_quota} 名 · 每人限投 ${activePoll.max_votes_per_student} 票`
              }}
            </span>
          </div>

          <div class="block-head-tools">
            <div v-if="displayCandidates.length >= 4" class="ed-search-wrap cand-search-wrap">
              <label for="voting-cand-search" class="sr-only">搜索候选人姓名、导师或事迹</label>
              <Search :size="14" class="ed-search-icon" aria-hidden="true" />
              <input
                id="voting-cand-search"
                ref="searchInputRef"
                v-model="candidateQuery"
                type="search"
                autocomplete="off"
                aria-keyshortcuts="/"
                class="ed-search-input cand-search-input"
                placeholder="搜候选人、导师或荣誉（/）…"
              />
              <button
                v-if="candidateQuery"
                type="button"
                class="ed-search-clear cand-search-clear"
                aria-label="清空搜索关键词"
                title="清空搜索"
                @click="candidateQuery = ''; searchInputRef?.focus()"
              >
                <X :size="13" aria-hidden="true" />
              </button>
            </div>

            <button
              v-if="!isTeacher && activePoll.poll_status === 'VOTING' && displayCandidates.length >= 4"
              type="button"
              class="ed-btn ed-btn--sm"
              :class="unvotedOnly ? 'ed-btn--ink' : 'ed-btn--outline'"
              :aria-pressed="unvotedOnly"
              @click="unvotedOnly = !unvotedOnly"
            >
              仅看未投
            </button>

            <div v-if="displayCandidates.length >= 2" class="compare-trigger-bar">
              <button
                type="button"
                class="ed-btn ed-btn--sm"
                :class="compareIds.length >= 2 ? 'ed-btn--tech' : 'ed-btn--outline'"
                :title="compareIds.length < 2 ? '勾选 2–3 位候选人后开启横向对比' : '打开候选人实绩横向对比'"
                @click="openCompareDrawer"
              >
                <Columns3 :size="13" aria-hidden="true" />
                <span class="tabular-nums">对比 ({{ compareIds.length }}/3)</span>
              </button>
              <button
                v-if="compareIds.length > 0"
                type="button"
                class="ed-btn ed-btn--ghost ed-btn--sm"
                @click="clearCompare"
              >
                清空
              </button>
            </div>
          </div>
        </div>

        <div v-if="compareCandidates.length > 0" class="compare-dock" role="region" aria-label="已选对比候选人">
          <span class="compare-dock-label mono-meta">对比队列</span>
          <div class="compare-dock-chips">
            <span v-for="(c, ci) in compareCandidates" :key="c.candidate_id" class="compare-dock-chip">
              <span class="compare-dock-idx mono-meta">#{{ ci + 1 }}</span>
              <span class="compare-dock-name" :title="c.real_name">{{ c.real_name }}</span>
              <button
                type="button"
                class="compare-dock-x"
                :aria-label="`移出 ${c.real_name}`"
                @click="removeFromCompare(c.candidate_id)"
              >
                <X :size="12" aria-hidden="true" />
              </button>
            </span>
          </div>
          <button
            v-if="compareCandidates.length >= 2"
            type="button"
            class="ed-btn ed-btn--tech ed-btn--sm compare-dock-go"
            @click="openCompareDrawer"
          >
            立即横向对比
          </button>
        </div>

        <div v-if="filteredDisplayCandidates.length > 0" class="hairline-grid candidate-gallery">
          <div
            v-for="(cand, idx) in filteredDisplayCandidates"
            :key="`${activePoll.poll_id}-${cand.candidate_id}`"
            :id="`cand-card-${cand.candidate_id}`"
            class="cand-compare-cell ed-stagger-in"
            :style="{ '--stagger-i': Math.min(idx, 8) }"
          >
            <div
              class="cand-card-target"
              :class="{
                'is-voted': cand.voted_by_me,
                'is-compare-selected': isInCompare(cand.candidate_id),
                'is-race-pulse': highlightedCandId === cand.candidate_id,
              }"
            >
              <CandidateGalleryCard
                class="cand-compare-card"
                :candidate="cand"
                :sequence-index="idx"
                :show-backend-tally="isTeacher"
                :max-votes="maxVotesInPoll"
                :total-votes="Number(activePoll.total_votes_cast || 0)"
                :can-vote="!isTeacher && isStudentOrCommittee"
                :is-voting="activePoll.poll_status === 'VOTING'"
                :remaining-votes="myVoteStats.remaining"
                :busy="busyCandId === cand.candidate_id"
                @vote="handleCandidateVoteClick"
              />
              <div v-if="displayCandidates.length >= 2" class="cand-compare-strip">
                <button
                  type="button"
                  class="cand-compare-toggle mono-meta"
                  :class="{ 'is-active': isInCompare(cand.candidate_id) }"
                  :disabled="!isInCompare(cand.candidate_id) && compareIds.length >= 3"
                  :aria-pressed="isInCompare(cand.candidate_id)"
                  @click="toggleCompareCandidate(cand.candidate_id)"
                >
                  <Check v-if="isInCompare(cand.candidate_id)" :size="12" aria-hidden="true" />
                  <Plus v-else :size="12" aria-hidden="true" />
                  <span>{{ isInCompare(cand.candidate_id) ? '已加入对比' : '加入对比' }}</span>
                </button>
                <span v-if="isInCompare(cand.candidate_id)" class="cand-compare-slot mono-meta tabular-nums">
                  对比席位 #{{ compareIds.indexOf(cand.candidate_id) + 1 }}
                </span>
              </div>
            </div>
          </div>
        </div>
        <EmptyState
          v-else-if="displayCandidates.length > 0"
          variant="frame"
          bordered
          compact
          title="未找到匹配的候选人"
          description="请调整搜索关键词或取消「仅看未投」筛选以查看全部候选人。"
        >
          <template #action>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="candidateQuery = ''; unvotedOnly = false"
            >
              重置筛选
            </button>
          </template>
        </EmptyState>
        <EmptyState
          v-else
          variant="frame"
          bordered
          compact
          title="暂无正式候选人"
          description="同学自荐参选并经指导教师通过资格审查后，将展示在此榜单中。"
        />
      </section>
      </div>
    </Transition>

    <CandidateCompareDrawer
      v-model="showCompareDrawer"
      :candidates="compareCandidates"
      :can-vote="!isTeacher && isStudentOrCommittee && activePoll?.poll_status === 'VOTING'"
      :is-teacher="isTeacher"
      :remaining-votes="myVoteStats.remaining"
      :busy-id="busyCandId"
      @vote="handleCandidateVoteClick"
      @remove="removeFromCompare"
      @clear="clearCompare"
    />

    <VotingModals
      :vote-target="ui.voteTarget"
      :voting-busy="ui.voting"
      :remaining-votes="myVoteStats.remaining"
      :max-votes="myVoteStats.max"
      :show-apply="ui.showApply"
      :applying-busy="ui.applying"
      :active-poll-title="activePoll?.poll_title || ''"
      :applicant-name="myDisplayName"
      :show-create-poll="ui.showCreatePoll"
      :creating-poll-busy="ui.creatingPoll"
      :reject-target="ui.rejectTarget"
      :rejecting-busy="ui.rejecting"
      :close-poll-target="ui.closePollTarget"
      :closing-poll-busy="ui.closingPoll"
      @close-vote="ui.voteTarget = null"
      @submit-vote="submitModalVote"
      @close-apply="ui.showApply = false"
      @submit-apply="handleApplyCandidate"
      @close-create-poll="ui.showCreatePoll = false"
      @submit-create-poll="handleCreatePoll"
      @close-reject="ui.rejectTarget = null"
      @submit-reject="submitRejectCandidate"
      @close-close-poll="ui.closePollTarget = null"
      @confirm-close-poll="confirmClosePoll"
    />
  </div>
</template>

<style scoped>
.voting-page,
.voting-skeleton,
.poll-content-shell {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}

.block-head,
.poll-stage-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.section-block {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.voting-sub {
  font-size: 13px;
  color: var(--ink-secondary);
}
.voting-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; min-width: 0; }

.voting-error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 12px 16px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
}

.poll-switcher-bar {
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: nowrap;
  padding-bottom: 0;
  max-width: 100%;
  min-width: 0;
}
.poll-switcher-bar .filter-tabs {
  position: relative;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  margin-bottom: -1px;
}
.poll-switcher-bar .filter-tabs.has-right-fade::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 1px;
  width: 36px;
  pointer-events: none;
  background: linear-gradient(90deg, transparent 0%, var(--bg-canvas) 88%);
}
.poll-switcher-bar :deep(.ed-tabs-shell) {
  scroll-behavior: smooth;
  scrollbar-width: thin;
}
.poll-switcher-bar :deep(.ed-tabs-list) {
  gap: 18px;
}
.poll-switcher-bar :deep(.ed-tab-item) {
  flex-shrink: 0;
  white-space: nowrap;
}
.poll-switcher-bar :deep(.ed-tab-count) {
  flex-shrink: 0;
  white-space: nowrap;
}
.poll-phase-switch {
  flex: 0 0 auto;
  flex-shrink: 0;
  margin-bottom: 6px;
  white-space: nowrap;
}
.poll-phase-switch .view-switch-btn {
  flex-shrink: 0;
  white-space: nowrap;
}

.candidate-gallery {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.poll-stage {
  position: relative;
  overflow: hidden;
  background-color: var(--tech-blue);
  border: 1px solid var(--border-strong);
  border-top: 2px solid var(--accent);
  min-width: 0;
}

.stage-spotlight-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  contain: strict;
  opacity: var(--spot-opacity, 0);
  background: radial-gradient(
    340px circle at var(--mx, -999px) var(--my, -999px),
    rgba(207, 175, 112, 0.045),
    transparent 62%
  );
  transition: opacity 200ms var(--ease-editorial);
}

.poll-stage-main {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
}

.poll-stage-left {
  padding: 26px 30px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  border-right: 1px solid var(--stage-hairline);
  min-width: 0;
}

.poll-stage-title { font-size: clamp(1.35rem, 2vw, 1.75rem); color: var(--stage-ink); overflow-wrap: break-word; text-wrap: balance; }
.poll-stage-desc { font-size: 13.5px; line-height: 1.6; color: var(--stage-muted); overflow-wrap: break-word; }
.poll-stage-meta { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; color: var(--stage-muted); padding-top: 4px; }

.poll-stage-metrics { display: grid; grid-template-rows: repeat(2, 1fr); min-width: 0; }
.poll-stage-metrics.is-voter-only { grid-template-rows: 1fr; }

.stage-kpi {
  padding: 20px 26px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 6px;
  border-bottom: 1px solid var(--stage-hairline);
  min-width: 0;
}
.stage-kpi:last-child { border-bottom: none; }
.stage-kpi-val { font-size: clamp(1.5rem, 2.2vw, 2rem); color: var(--stage-ink); }
.stage-kpi-val.is-crimson { color: #FFFFFF; }
.stage-kpi-val.is-brass { color: #F8E5B8; }
.stage-kpi-sub { font-size: 12.5px; color: var(--stage-muted); }

.poll-quorum-band {
  position: relative;
  z-index: 1;
  padding: 16px 30px 18px;
  border-top: 1px solid var(--stage-hairline);
  background-color: rgba(255, 255, 255, 0.02);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.quorum-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.quorum-title-group { display: inline-flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.quorum-label { font-size: 13px; font-weight: 600; color: var(--stage-ink); letter-spacing: 0.01em; }
.quorum-threshold-note { font-size: 12px; color: var(--brass-bright); }

.quorum-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.45;
  border: 1px solid transparent;
  font-variant-numeric: tabular-nums;
}
.quorum-pill.is-met { background-color: var(--jade); border-color: var(--jade-bright); color: var(--stage-ink); }
.quorum-pill.is-pending { background-color: rgba(207, 175, 112, 0.14); border-color: rgba(207, 175, 112, 0.52); color: var(--brass-bright); }

.quorum-meter-wrap { position: relative; width: 100%; padding: 3px 0; }
.quorum-track { position: relative; width: 100%; height: 8px; background-color: rgba(196, 210, 230, 0.14); border: 1px solid rgba(196, 210, 230, 0.22); overflow: hidden; }
.quorum-fill {
  position: absolute;
  inset: 0;
  transform-origin: left center;
  transition: transform 540ms var(--ease-editorial), background-color 220ms var(--ease-editorial);
}
.quorum-fill.is-met { background-color: var(--jade); }
.quorum-fill.is-pending { background-color: var(--brass-bright); }
.quorum-benchmark { position: absolute; top: 0; bottom: 0; width: 2px; background-color: var(--brass-bright); pointer-events: none; z-index: 2; }

.quorum-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; color: var(--stage-muted); }
.quorum-voters-num { color: var(--stage-ink); font-weight: 700; }

.poll-stage-bar {
  position: relative;
  z-index: 1;
  padding: 11px 30px;
  border-top: 1px solid var(--stage-hairline);
  background-color: var(--stage-dark);
  min-width: 0;
}

.stage-guard-note { min-width: 0; overflow-wrap: anywhere; }

.poll-confidential-band {
  position: relative;
  z-index: 1;
  padding: 13px 30px;
  border-top: 1px solid var(--stage-hairline);
  background-color: rgba(31, 106, 88, 0.14);
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--stage-ink);
}
.confidential-icon { color: var(--brass-bright); flex-shrink: 0; }

.stage-bar-controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

.stage-close-poll-btn,
.stage-verify-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 12px;
  font-size: 12px;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}

.stage-close-poll-btn {
  border: 1px solid rgba(207, 175, 112, 0.55);
  background-color: var(--accent);
  color: var(--ink-on-brand);
  font-weight: 600;
}
.stage-close-poll-btn:hover:not(:disabled) { background-color: var(--accent-hover); border-color: var(--brass-bright); }
.stage-close-poll-btn:active:not(:disabled),
.stage-verify-toggle:active { transform: translateY(1px) scale(0.985); }
.stage-close-poll-btn:disabled { opacity: 0.6; cursor: not-allowed; }

.stage-verify-toggle {
  border: 1px solid rgba(255, 255, 255, 0.22);
  background-color: transparent;
  color: var(--stage-ink);
  font-weight: 500;
}
.stage-verify-toggle:hover,
.stage-verify-toggle.is-open { background-color: var(--surface-card); border-color: var(--surface-card); color: var(--stage-dark); }

.strip-close-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid transparent;
  flex-shrink: 0;
  cursor: pointer;
  color: var(--ink-muted);
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}
.strip-close-btn:hover { color: var(--ink-primary); border-color: var(--border-default); background-color: var(--surface-hover); }
.strip-close-btn:active { transform: scale(0.95); }

.intercept-inline-notice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 18px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
}
.intercept-inline-left { display: flex; align-items: flex-start; gap: 10px; min-width: 0; }
.intercept-inline-icon { flex-shrink: 0; margin-top: 2px; }
.intercept-inline-text { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; font-size: 13px; color: var(--ink-primary); line-height: 1.5; }
.intercept-inline-text span { color: var(--ink-secondary); }

.block-hint { font-size: 12.5px; color: var(--ink-muted); }
.block-head-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.cand-search-wrap { flex-shrink: 0; }
.cand-search-input {
  width: 224px;
  min-width: 0;
  height: 32px;
  padding: 0 34px 0 34px;
  font-size: 13px;
}
.cand-search-input::-webkit-search-decoration,
.cand-search-input::-webkit-search-cancel-button,
.cand-search-input::-webkit-search-results-button,
.cand-search-input::-webkit-search-results-decoration {
  -webkit-appearance: none;
  appearance: none;
}
.cand-search-clear {
  right: 2px;
  width: 28px;
  height: 28px;
}
.compare-trigger-bar { display: inline-flex; align-items: center; gap: 6px; }

.compare-dock {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 14px;
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  border-top: 2px solid var(--tech-blue);
}
.compare-dock-label { font-size: 11.5px; font-weight: 700; color: var(--tech-blue); white-space: nowrap; flex-shrink: 0; }
.compare-dock-chips { flex: 1; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.compare-dock-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 4px 2px 8px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}
.compare-dock-name { white-space: nowrap; flex-shrink: 0; }
.compare-dock-idx { font-size: 11.5px; color: var(--accent); font-weight: 700; white-space: nowrap; flex-shrink: 0; }
.compare-dock-x {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border: 1px solid transparent;
  color: var(--ink-muted);
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 120ms var(--ease-editorial);
}
.compare-dock-x:hover,
.compare-dock-x:focus-visible {
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
  color: var(--accent);
}
.compare-dock-x:active { transform: scale(0.94); }
.compare-dock-go { flex-shrink: 0; }

.cand-compare-cell {
  position: relative;
  z-index: 0;
  display: flex;
  flex-direction: column;
  background-color: var(--surface-card);
  min-width: 0;
}
.cand-compare-cell:hover,
.cand-compare-cell:focus-within {
  z-index: 2;
}
.cand-compare-card { flex: 1; }
.cand-compare-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 22px 10px;
  border-top: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}
.cand-card-target.is-compare-selected .cand-compare-strip { background-color: var(--tech-blue-soft); }
.cand-card-target.is-voted .cand-compare-strip { background-color: var(--jade-soft); border-top-color: var(--jade-border); }

.cand-compare-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 28px;
  padding: 3px 10px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 160ms var(--ease-editorial), color 160ms var(--ease-editorial), border-color 160ms var(--ease-editorial), transform 140ms var(--ease-editorial);
}
.cand-compare-toggle:hover:not(:disabled),
.cand-compare-toggle:focus-visible:not(:disabled) { background-color: var(--surface-hover); color: var(--ink-primary); border-color: var(--border-strong); }
.cand-compare-toggle:active:not(:disabled) { transform: translateY(0) scale(0.975); }
.cand-compare-toggle.is-active { background-color: var(--tech-blue); color: var(--ink-on-brand); border-color: var(--tech-blue); }
.cand-compare-toggle.is-active:hover:not(:disabled),
.cand-compare-toggle.is-active:focus-visible:not(:disabled) { background-color: var(--tech-blue-hover); border-color: var(--tech-blue-hover); }
.cand-compare-toggle:disabled { opacity: 0.45; cursor: not-allowed; }
.cand-compare-slot { font-size: 11.5px; font-weight: 600; color: var(--tech-blue); white-space: nowrap; flex-shrink: 0; }

.pend-name { font-weight: 600; color: var(--ink-primary); white-space: nowrap; }
.pend-mentor { font-size: 13px; font-weight: 600; color: var(--ink-primary); white-space: nowrap; }
.pend-milestone { display: inline-flex; align-items: center; padding: 2px 7px; background-color: var(--bg-subtle); border: 1px solid var(--tech-blue-border); color: var(--tech-blue); font-size: 11.5px; font-weight: 600; white-space: nowrap; }
.pend-desc-cell { min-width: 200px; max-width: 520px; }
.pend-honors { font-size: 12px; color: var(--brass); margin-bottom: 3px; overflow-wrap: anywhere; word-break: break-word; }
.pend-statement { font-size: 13px; color: var(--ink-secondary); line-height: 1.5; overflow-wrap: anywhere; word-break: break-word; }
.pend-actions { display: inline-flex; align-items: center; justify-content: flex-end; gap: 8px; white-space: nowrap; }
.pend-actions .ed-btn { white-space: nowrap; flex-shrink: 0; }

.cand-card-target {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  background-color: var(--surface-card);
  transition:
    transform 220ms var(--ease-editorial),
    box-shadow 220ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial);
}
.cand-card-target:hover,
.cand-card-target:focus-within {
  transform: translateY(-2px);
  box-shadow: inset 0 0 0 1px var(--accent-border), var(--shadow-card-lift);
}
.cand-card-target.is-voted:hover,
.cand-card-target.is-voted:focus-within {
  box-shadow: inset 0 0 0 1px var(--jade-border), 0 8px 22px -6px rgba(31, 106, 88, 0.14), var(--shadow-sm);
}
.cand-card-target :deep(.cand-vote-btn:active:not(:disabled)) { transform: translateY(1px) scale(0.975); }

.poll-switch-enter-active {
  transition: opacity 200ms var(--ease-editorial), transform 220ms var(--ease-editorial);
}
.poll-switch-leave-active {
  transition: opacity 130ms var(--ease-in-fast), transform 130ms var(--ease-in-fast);
}
.poll-switch-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.poll-switch-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.panel-slide-enter-active,
.panel-slide-leave-active { transition: opacity 220ms var(--ease-editorial), transform 220ms var(--ease-editorial); }
.panel-slide-enter-from,
.panel-slide-leave-to { opacity: 0; transform: translateY(-8px); }

@keyframes raceCardPulse {
  0% { box-shadow: inset 0 0 0 2px var(--accent); background-color: var(--accent-soft); }
  45% { box-shadow: inset 0 0 0 2px var(--accent); background-color: var(--bg-canvas); }
  100% { box-shadow: inset 0 0 0 0 transparent; background-color: var(--surface-card); }
}

.cand-card-target.is-race-pulse {
  position: relative;
  z-index: 2;
  animation: raceCardPulse 1000ms var(--ease-editorial) 1;
}

.section-block.is-context-focus {
  outline: 2px solid var(--brass);
  outline-offset: 6px;
}

.ed-table tbody tr.is-pending-focus td {
  background-color: var(--brass-soft);
}

@media (prefers-reduced-motion: reduce) {
  .poll-switcher-bar :deep(.ed-tabs-shell) { scroll-behavior: auto; }
  .stage-spotlight-layer, .quorum-fill, .stage-verify-toggle, .stage-close-poll-btn, .strip-close-btn, .compare-dock-x, .cand-card-target, .cand-compare-toggle, .panel-slide-enter-active, .panel-slide-leave-active, .poll-switch-enter-active, .poll-switch-leave-active { transition: none; }
  .cand-card-target:hover, .cand-card-target:focus-within, .stage-verify-toggle:active, .stage-close-poll-btn:active, .strip-close-btn:active, .compare-dock-x:active, .cand-compare-toggle:active, .cand-card-target :deep(.cand-vote-btn:active:not(:disabled)) { transform: none; }
  .cand-card-target.is-race-pulse { animation: none; box-shadow: inset 0 0 0 2px var(--accent); }
}

@media (max-width: 1120px) {
  .poll-switcher-bar { gap: 12px; }
  .poll-switcher-bar :deep(.ed-tabs-list) { gap: 14px; }
  .poll-phase-switch .view-switch-btn { padding: 0 10px; font-size: 12px; }
  .candidate-gallery { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .poll-stage-main { grid-template-columns: 1fr; }
  .poll-stage-left { border-right: none; border-bottom: 1px solid var(--stage-hairline); }
  .poll-stage-metrics { grid-template-rows: none; grid-template-columns: repeat(2, 1fr); }
  .poll-stage-metrics.is-voter-only { grid-template-columns: 1fr; }
  .stage-kpi { border-bottom: none; border-right: 1px solid var(--stage-hairline); }
  .stage-kpi:last-child { border-right: none; }
}

@media (max-width: 768px) {
  .poll-switcher-bar {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    border-bottom: none;
  }
  .poll-switcher-bar .filter-tabs {
    flex: none;
    width: 100%;
    margin-bottom: 0;
    border-bottom: 1px solid var(--border-default);
  }
  .poll-phase-switch {
    align-self: flex-start;
    margin-bottom: 0;
    max-width: 100%;
    overflow-x: auto;
  }
  .poll-stage-left, .stage-kpi, .poll-quorum-band, .poll-confidential-band, .poll-stage-bar { padding-left: 20px; padding-right: 20px; }
}

@media (max-width: 680px) {
  .candidate-gallery { grid-template-columns: 1fr; }
}

@media (max-width: 640px) {
  .poll-stage-metrics { grid-template-columns: 1fr; }
  .stage-kpi { border-right: none; border-bottom: 1px solid var(--stage-hairline); }
  .stage-kpi:last-child { border-bottom: none; }
  .poll-stage-left, .stage-kpi, .poll-quorum-band, .poll-confidential-band, .poll-stage-bar, .cand-compare-strip { padding-left: 16px; padding-right: 16px; }
  .cand-search-wrap, .cand-search-input { width: 100%; }
}
</style>
