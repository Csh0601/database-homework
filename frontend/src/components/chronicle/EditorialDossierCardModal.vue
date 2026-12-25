<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Download, Copy, Check, FileImage } from 'lucide-vue-next'
import { pushToast } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { usePrecisionTilt } from '../../composables/usePrecisionTilt'
import { clampNumber, formatDate, formatMentorLabel, formatNumber } from '../../utils/format'
import { SZU_BRAND, loadBrandImagesForCanvas } from '../../utils/brandMeta'
import { buildMatrixCells } from '../../utils/svgQrGenerator'
import BaseModal from '../ui/BaseModal.vue'
import SzuJointBrand from '../ui/SzuJointBrand.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  dossier: { type: Object, default: null },
  transcriptCert: { type: Object, default: null },
  seed: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'close'])

const cardRef = ref(null)
const stageRef = ref(null)
const posterScale = ref(1)
const exporting = ref(false)
const exportDone = ref(false)
const { copied: copiedCode, copy: copyVerifyCode, reset: resetCopyCode } = useCopyFeedback({ duration: 2000 })

let exportResetTimer = null
let stageObserver = null

usePrecisionTilt(cardRef, {
  maxDeg: 2.6,
  perspective: 1150,
  damping: 0.13,
  returnDamping: 0.095,
  glareMaxOpacity: 0.94,
})

const POSTER_BASE_W = 360
const POSTER_BASE_H = 560
const POSTER_CHROME_RESERVE = 276

function measurePosterScale() {
  if (typeof window === 'undefined') return
  const el = stageRef.value
  const availW = el ? el.clientWidth : POSTER_BASE_W
  const availH = window.innerHeight - POSTER_CHROME_RESERVE
  const next = Math.min(1, availW / POSTER_BASE_W, availH / POSTER_BASE_H)
  posterScale.value = Math.round(clampNumber(next, 0.5, 1, 1) * 1000) / 1000
}

function detachStageObserver() {
  if (stageObserver) {
    stageObserver.disconnect()
    stageObserver = null
  }
  if (typeof window !== 'undefined') window.removeEventListener('resize', measurePosterScale)
}

watch(stageRef, (el) => {
  detachStageObserver()
  if (!el || typeof window === 'undefined') return
  measurePosterScale()
  window.addEventListener('resize', measurePosterScale, { passive: true })
  if (typeof ResizeObserver !== 'undefined') {
    stageObserver = new ResizeObserver(() => measurePosterScale())
    stageObserver.observe(el)
  }
})

const posterScalerStyle = computed(() => ({
  width: `${Math.round(POSTER_BASE_W * posterScale.value)}px`,
  height: `${Math.round(POSTER_BASE_H * posterScale.value)}px`,
}))

const FONT_SERIF = "'Newsreader', 'Noto Serif SC', 'Songti SC', Georgia, serif"
const FONT_SANS = "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, -apple-system, sans-serif"
const FONT_MONO = "'JetBrains Mono', Consolas, monospace"

const formatCompactNum = (val) => formatNumber(val, 1, '0').replace(/\.0$/, '')
const asArray = (val) => (Array.isArray(val) ? val : [])

const posterModel = computed(() => {
  const d = props.dossier || {}
  const p = d.profile || {}
  const snap = d.engagement_snapshot || {}
  const rc = d.radar_comparison || {}
  const cert = props.transcriptCert || {}
  const certStu = cert.student || {}
  const certMetrics = cert.metrics || {}
  const sd = props.seed || {}

  const name = String(p.real_name || certStu.name || sd.real_name || sd.name || '班级成员').trim()
  const studentNo = String(p.student_no || certStu.student_no || sd.student_no || '').trim()
  const positionName = String(p.position_name || certStu.role_title || sd.position_name || '班级成员').trim() || '班级成员'
  const dormRoom = String(p.dorm_room || sd.dorm_room || '').trim()
  const politicalStatus = String(p.political_status || sd.political_status || '').trim()
  const mentorName = formatMentorLabel(p.mentor_name || certStu.mentor_name || sd.mentor_name, '待分配')

  const rankRaw = snap.engagement_rank ?? sd.engagement_rank ?? sd.rank ?? null
  const rank = rankRaw != null && Number.isFinite(Number(rankRaw)) ? Number(rankRaw) : null
  const totalStudents = Number(snap.total_students ?? d.class_info?.student_count ?? 60) || 60

  const activityRecords = asArray(d.activity_records)
  const attendedFromRecords = activityRecords.filter((a) =>
    ['PRESENT', 'LATE'].includes(String(a?.attendance_status || '').toUpperCase()),
  ).length
  const attendedCount = Number.isFinite(Number(certMetrics.attended_count))
    ? Number(certMetrics.attended_count)
    : Number.isFinite(Number(snap.attended_session_count))
      ? Number(snap.attended_session_count)
      : attendedFromRecords

  const pointsRaw =
    p.activity_points ?? certMetrics.activity_points ?? snap.activity_points ?? sd.activity_points ?? sd.points ?? 0
  const activityPoints = Number.isFinite(Number(pointsRaw)) ? Number(pointsRaw) : 0

  const noticeRecords = asArray(d.notice_records)
  const dims = asArray(rc.dimensions)
  const noticeDim = dims.find((item) => item && typeof item === 'object' && item.key === 'notice')
  let noticeRate = 100
  if (
    snap.notice_confirm_rate_pct != null &&
    Number.isFinite(Number(snap.notice_confirm_rate_pct)) &&
    (Number(snap.mandatory_notice_total || 0) > 0 || Number(snap.notice_confirm_rate_pct) > 0)
  ) {
    noticeRate = Number(snap.notice_confirm_rate_pct)
  } else if (noticeDim && Number.isFinite(Number(noticeDim.student_value))) {
    noticeRate = Number(noticeDim.student_value)
  } else if (Number.isFinite(Number(certMetrics?.radar_summary?.notice))) {
    noticeRate = Number(certMetrics.radar_summary.notice)
  } else if (noticeRecords.length > 0) {
    const mandatory = noticeRecords.filter((n) => n.require_confirm !== false)
    const pool = mandatory.length ? mandatory : noticeRecords
    const readCnt = pool.filter((n) => Boolean(n?.is_read || n?.is_confirmed || n?.read_time)).length
    noticeRate = (readCnt * 100) / pool.length
  }
  const noticeRateClamped = clampNumber(noticeRate, 0, 100, 100)

  const studentVec = asArray(rc.student_vector).map(Number).filter(Number.isFinite)
  let growthScore = 0
  let growthIsHundredScale = true
  if (certMetrics.overall_score != null && Number.isFinite(Number(certMetrics.overall_score))) {
    growthScore = Number(certMetrics.overall_score)
  } else if (studentVec.length > 0) {
    growthScore = studentVec.reduce((acc, cur) => acc + cur, 0) / studentVec.length
  } else if (snap.engagement_score != null && Number.isFinite(Number(snap.engagement_score))) {
    growthScore = Number(snap.engagement_score)
    growthIsHundredScale = growthScore <= 100
  } else if (sd.engagement_score != null && Number.isFinite(Number(sd.engagement_score))) {
    growthScore = Number(sd.engagement_score)
    growthIsHundredScale = growthScore <= 100
  }

  const attDim = dims.find((item) => item && typeof item === 'object' && item.key === 'attendance')
  const attScore = Number.isFinite(Number(attDim?.student_value))
    ? Number(attDim.student_value)
    : Number.isFinite(Number(certMetrics?.radar_summary?.attendance))
      ? Number(certMetrics.radar_summary.attendance)
      : 0
  const hasAbsence = activityRecords.some((a) => String(a?.attendance_status || '').toUpperCase() === 'ABSENT')
  const isFullAttendance = attScore >= 80 || (attendedCount >= 3 && !hasAbsence)

  const feePayments = asArray(d.fee_payments)
  const isFeeSettled =
    typeof certMetrics.fee_paid === 'boolean'
      ? certMetrics.fee_paid
      : feePayments.length > 0 && feePayments.every((f) => String(f?.pay_status || '').toUpperCase() === 'PAID')

  const pollList = asArray(d.poll_participation)
  const votesCast = Number.isFinite(Number(certMetrics.votes_count))
    ? Number(certMetrics.votes_count)
    : Number.isFinite(Number(snap.poll_votes_cast))
      ? Number(snap.poll_votes_cast)
      : pollList.reduce((sum, item) => sum + Number(item?.votes_cast || 0), 0)

  const awardCandidacies = asArray(d.award_candidacies)
  const awardsCount = Number.isFinite(Number(certMetrics.awards_count))
    ? Number(certMetrics.awards_count)
    : awardCandidacies.filter(
        (a) => a?.is_within_quota || String(a?.qualify_status || '').toUpperCase() === 'QUALIFIED',
      ).length

  const isCommittee =
    Boolean(p.committee_id) ||
    Boolean(positionName && !['班级成员', '普通学生', '学生', '—'].includes(positionName))

  const allBadges = [
    { key: 'attendance', label: '全勤标兵', lit: isFullAttendance, tone: 'crimson' },
    { key: 'fee', label: '班费已清结', lit: isFeeSettled, tone: 'cyan' },
    { key: 'vote', label: '热心投票', lit: votesCast > 0, tone: 'tech' },
    { key: 'honor', label: '荣誉上榜', lit: awardsCount > 0, tone: 'gold' },
    { key: 'committee', label: '班委骨干', lit: isCommittee, tone: 'crimson-gold' },
  ]
  const litBadges = allBadges.filter((b) => b.lit)
  const displayBadges = litBadges.length > 0 ? litBadges : [{ key: 'member', label: '荣誉班成员', lit: true, tone: 'platinum' }]

  const rawCode =
    cert.code || cert.verification_code || cert.cert_code || cert.certificate?.verification_code || ''
  const verifyCode = String(rawCode).trim().toUpperCase()
  const issuedDate = formatDate(cert.issued_at || cert.generated_at || new Date().toISOString())

  return {
    name,
    studentNo,
    positionName,
    dormRoom,
    politicalStatus,
    mentorName,
    rank,
    totalStudents,
    attendedCount,
    activityPoints,
    noticeRateText: `${formatCompactNum(noticeRateClamped)}%`,
    growthScoreText: formatCompactNum(growthScore),
    growthUnit: growthIsHundredScale ? '/ 100' : '分',
    litCount: litBadges.length,
    totalBadgeSlots: allBadges.length,
    displayBadges,
    verifyCode,
    issuedDate,
  }
})

const matrixSeed = computed(
  () => posterModel.value.verifyCode || `IEEE-2026-${posterModel.value.studentNo || 'MEMBER'}`,
)
const matrixCells = computed(() => buildMatrixCells(matrixSeed.value))
const matrixRects = computed(() => {
  const cells = matrixCells.value
  const rects = []
  for (let r = 0; r < cells.length; r += 1) {
    for (let c = 0; c < cells[r].length; c += 1) {
      if (cells[r][c]) rects.push({ x: c + 1, y: r + 1, k: `${r}-${c}` })
    }
  }
  return rects
})

const posterScaleStyle = computed(() => ({
  transform: posterScale.value < 1 ? `scale(${posterScale.value})` : 'none',
}))

const BADGE_PALETTES = {
  crimson: { bg: 'rgba(122, 12, 53, 0.34)', border: '#C85A7C', pip: '#C85A7C', text: '#FAF8F5' },
  cyan: { bg: 'rgba(31, 106, 88, 0.32)', border: '#6BB3A0', pip: '#6BB3A0', text: '#FAF8F5' },
  tech: { bg: 'rgba(40, 75, 126, 0.36)', border: '#5B82B8', pip: '#5B82B8', text: '#FAF8F5' },
  gold: { bg: 'rgba(138, 106, 47, 0.28)', border: '#CFAF70', pip: '#CFAF70', text: '#FAF8F5' },
  'crimson-gold': { bg: 'rgba(122, 12, 53, 0.42)', border: '#C85A7C', pip: '#CFAF70', text: '#FAF8F5' },
  default: { bg: 'rgba(40, 75, 126, 0.24)', border: '#5B82B8', pip: '#6BB3A0', text: '#FAF8F5' },
}

function fitFont(ctx, text, maxW, startPx, minPx, weight, family, step = 1) {
  let size = startPx
  ctx.font = `${weight} ${size}px ${family}`
  while (ctx.measureText(text).width > maxW && size > minPx) {
    size = Math.max(minPx, size - step)
    ctx.font = `${weight} ${size}px ${family}`
  }
  return size
}

function drawImageContain(ctx, img, boxX, boxY, boxW, boxH) {
  const nw = Number(img?.naturalWidth || img?.width || 0)
  const nh = Number(img?.naturalHeight || img?.height || 0)
  if (!img || nw <= 0 || nh <= 0) return false
  const scale = Math.min(boxW / nw, boxH / nh)
  const dw = nw * scale
  const dh = nh * scale
  ctx.save()
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(img, boxX + (boxW - dw) / 2, boxY + (boxH - dh) / 2, dw, dh)
  ctx.restore()
  return true
}

function drawPosterToCanvas(canvas, data, cells, brandImages = {}) {
  const W = 720
  const H = 1120
  canvas.width = W
  canvas.height = H
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('当前浏览器不支持 Canvas 2D 渲染')

  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = '#122138'
  ctx.fillRect(0, 0, W, H)

  ctx.strokeStyle = 'rgba(196, 210, 230, 0.08)'
  ctx.lineWidth = 1
  ctx.beginPath()
  for (let x = 36; x < W; x += 36) {
    ctx.moveTo(x + 0.5, 0)
    ctx.lineTo(x + 0.5, H)
  }
  for (let y = 36; y < H; y += 36) {
    ctx.moveTo(0, y + 0.5)
    ctx.lineTo(W, y + 0.5)
  }
  ctx.stroke()

  const topSheen = ctx.createLinearGradient(0, 0, W, 390)
  topSheen.addColorStop(0, 'rgba(40, 75, 126, 0.24)')
  topSheen.addColorStop(0.5, 'rgba(122, 12, 53, 0.14)')
  topSheen.addColorStop(1, 'rgba(18, 33, 56, 0)')
  ctx.fillStyle = topSheen
  ctx.fillRect(0, 0, W, 390)

  ctx.fillStyle = '#7A0C35'
  ctx.fillRect(0, 0, W, 6)

  const M = 28
  ctx.strokeStyle = 'rgba(196, 210, 230, 0.18)'
  ctx.lineWidth = 1
  ctx.strokeRect(M + 0.5, M + 0.5, W - M * 2 - 1, H - M * 2 - 1)

  const tick = 14
  ctx.fillStyle = '#CFAF70'
  ctx.fillRect(M, M, tick, 2)
  ctx.fillRect(M, M, 2, tick)
  ctx.fillRect(W - M - tick, M, tick, 2)
  ctx.fillRect(W - M - 2, M, 2, tick)
  ctx.fillRect(M, H - M - 2, tick, 2)
  ctx.fillRect(M, H - M - tick, 2, tick)
  ctx.fillRect(W - M - tick, H - M - 2, tick, 2)
  ctx.fillRect(W - M - 2, H - M - tick, 2, tick)

  const padX = 48
  const innerW = W - padX * 2
  const brandY = 54
  const slotSize = 44
  let headX = padX

  if (!drawImageContain(ctx, brandImages?.szuWhite, headX, brandY, slotSize, slotSize)) {
    ctx.fillStyle = '#7A0C35'
    ctx.fillRect(headX, brandY, slotSize, slotSize)
    ctx.font = `700 14px ${FONT_MONO}`
    ctx.fillStyle = '#FAF8F5'
    ctx.fillText('SZU', headX + 8, brandY + 27)
  }
  headX += slotSize + 10

  ctx.fillStyle = 'rgba(250, 248, 245, 0.24)'
  ctx.fillRect(headX, brandY + 7, 1, 30)
  headX += 11

  const drawBoxedLogo = (img, fallbackText, fontSize, offsetX) => {
    ctx.fillStyle = '#FFFFFF'
    ctx.fillRect(headX, brandY, slotSize, slotSize)
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.78)'
    ctx.lineWidth = 1
    ctx.strokeRect(headX + 0.5, brandY + 0.5, slotSize - 1, slotSize - 1)
    if (!drawImageContain(ctx, img, headX + 4, brandY + 4, slotSize - 8, slotSize - 8)) {
      ctx.font = `700 ${fontSize}px ${FONT_MONO}`
      ctx.fillStyle = '#182F53'
      ctx.fillText(fallbackText, headX + offsetX, brandY + 27)
    }
  }

  drawBoxedLogo(brandImages?.ai, 'AI', 15, 13)
  headX += slotSize + 8
  drawBoxedLogo(brandImages?.bdsc, 'BDSC', 12, 6)
  headX += slotSize + 12

  const badgeText = 'SZU · AI × BDSC · 2026 秋'
  ctx.font = `700 16px ${FONT_MONO}`
  const badgeW = Math.ceil(ctx.measureText(badgeText).width) + 24
  const badgeH = 36
  const badgeY = brandY + 4
  ctx.fillStyle = '#7A0C35'
  ctx.fillRect(headX, badgeY, badgeW, badgeH)
  ctx.strokeStyle = '#C85A7C'
  ctx.lineWidth = 1
  ctx.strokeRect(headX + 0.5, badgeY + 0.5, badgeW - 1, badgeH - 1)
  ctx.fillStyle = '#FAF8F5'
  ctx.fillText(badgeText, headX + 12, badgeY + 24)

  const rankLabel = data.rank != null ? `排名 #${data.rank}/${data.totalStudents}` : '荣誉档案'
  ctx.font = `600 17px ${FONT_MONO}`
  ctx.fillStyle = '#CFAF70'
  ctx.fillText(rankLabel, W - padX - Math.ceil(ctx.measureText(rankLabel).width), badgeY + 24)

  const rule1Y = 124
  ctx.fillStyle = 'rgba(196, 210, 230, 0.18)'
  ctx.fillRect(padX, rule1Y, innerW, 1)
  ctx.fillStyle = '#C85A7C'
  ctx.fillRect(padX, rule1Y - 1, 52, 3)
  ctx.fillStyle = '#5B82B8'
  ctx.fillRect(padX + 52, rule1Y - 1, 28, 3)

  fitFont(ctx, data.name, innerW, 84, 46, 600, FONT_SERIF, 6)
  ctx.fillStyle = '#FAF8F5'
  ctx.fillText(data.name, padX, 220)

  const metaY = 270
  let cursorX = padX
  ctx.font = `600 20px ${FONT_SANS}`
  const roleW = Math.ceil(ctx.measureText(data.positionName).width) + 26
  const roleH = 36
  ctx.fillStyle = 'rgba(207, 175, 112, 0.14)'
  ctx.fillRect(cursorX, metaY - 26, roleW, roleH)
  ctx.strokeStyle = '#CFAF70'
  ctx.lineWidth = 1.5
  ctx.strokeRect(cursorX + 0.75, metaY - 25.25, roleW - 1.5, roleH - 1.5)
  ctx.fillStyle = '#CFAF70'
  ctx.fillText(data.positionName, cursorX + 13, metaY - 1)
  cursorX += roleW + 18

  if (data.studentNo) {
    ctx.font = `500 22px ${FONT_MONO}`
    ctx.fillStyle = '#FAF8F5'
    ctx.fillText(data.studentNo, cursorX, metaY - 1)
    cursorX += Math.ceil(ctx.measureText(data.studentNo).width) + 16
  }

  const extraInfo = [data.dormRoom, data.politicalStatus].filter(Boolean).join(' · ')
  if (extraInfo) {
    ctx.font = `400 19px ${FONT_SANS}`
    if (ctx.measureText(extraInfo).width <= W - padX - cursorX) {
      ctx.fillStyle = '#9FB0C7'
      ctx.fillText(extraInfo, cursorX, metaY - 2)
    }
  }

  const mentorY = 312
  const mentorPrefix = '指导导师：'
  ctx.font = `500 19px ${FONT_SANS}`
  ctx.fillStyle = '#9FB0C7'
  ctx.fillText(mentorPrefix, padX, mentorY)
  const prefixW = Math.ceil(ctx.measureText(mentorPrefix).width)
  ctx.font = `600 19px ${FONT_SANS}`
  ctx.fillStyle = '#FAF8F5'
  ctx.fillText(data.mentorName || '待分配', padX + prefixW, mentorY)

  const jointSubtitle = `学期个人档案 · ${SZU_BRAND.jointShort}`
  fitFont(ctx, jointSubtitle, innerW, 18, 14, 500, FONT_SANS)
  ctx.fillStyle = '#9FB0C7'
  ctx.fillText(jointSubtitle, padX, 348)

  const gridY = 374
  const gridH = 290
  const halfW = innerW / 2
  const halfH = gridH / 2

  ctx.fillStyle = '#182F53'
  ctx.fillRect(padX, gridY, innerW, gridH)
  ctx.strokeStyle = 'rgba(196, 210, 230, 0.20)'
  ctx.lineWidth = 1
  ctx.strokeRect(padX + 0.5, gridY + 0.5, innerW - 1, gridH - 1)
  ctx.fillStyle = 'rgba(196, 210, 230, 0.14)'
  ctx.fillRect(padX + halfW, gridY, 1, gridH)
  ctx.fillRect(padX, gridY + halfH, innerW, 1)

  const kpiCells = [
    { label: '已参加活动场次', value: String(data.attendedCount), unit: '场', barColor: '#C85A7C', valColor: '#C85A7C', x: padX, y: gridY },
    { label: '活动总积分', value: String(data.activityPoints), unit: '分', barColor: '#CFAF70', valColor: '#CFAF70', x: padX + halfW, y: gridY },
    { label: '已确认通知率', value: data.noticeRateText, unit: '', barColor: '#6BB3A0', valColor: '#6BB3A0', x: padX, y: gridY + halfH },
    { label: '综合成长分', value: data.growthScoreText, unit: data.growthUnit, barColor: '#5B82B8', valColor: '#FAF8F5', x: padX + halfW, y: gridY + halfH },
  ]

  kpiCells.forEach((cell) => {
    ctx.fillStyle = cell.barColor
    ctx.fillRect(cell.x + 24, cell.y + 24, 28, 4)
    ctx.font = `500 20px ${FONT_SANS}`
    ctx.fillStyle = '#9FB0C7'
    ctx.fillText(cell.label, cell.x + 24, cell.y + 60)
    ctx.font = `700 50px ${FONT_MONO}`
    ctx.fillStyle = cell.valColor
    ctx.fillText(cell.value, cell.x + 24, cell.y + 118)
    if (cell.unit) {
      const valW = ctx.measureText(cell.value).width
      ctx.font = `500 20px ${FONT_SANS}`
      ctx.fillStyle = '#9FB0C7'
      ctx.fillText(cell.unit, cell.x + 24 + valW + 8, cell.y + 116)
    }
  })

  const badgeSecY = 706
  ctx.font = `600 20px ${FONT_SANS}`
  ctx.fillStyle = '#9FB0C7'
  ctx.fillText('荣誉印章', padX, badgeSecY)

  const litSummary = `已点亮 ${data.litCount} / ${data.totalBadgeSlots}`
  ctx.font = `600 19px ${FONT_MONO}`
  ctx.fillStyle = '#CFAF70'
  ctx.fillText(litSummary, W - padX - Math.ceil(ctx.measureText(litSummary).width), badgeSecY)

  ctx.fillStyle = 'rgba(196, 210, 230, 0.14)'
  ctx.fillRect(padX, badgeSecY + 14, innerW, 1)

  let bx = padX
  let by = badgeSecY + 36
  const stampH = 48
  ctx.font = `600 21px ${FONT_SANS}`

  data.displayBadges.forEach((badge) => {
    const pal = BADGE_PALETTES[badge.tone] || BADGE_PALETTES.default
    const stampW = Math.ceil(ctx.measureText(badge.label).width) + 50
    if (bx + stampW > padX + innerW && bx > padX) {
      bx = padX
      by += stampH + 14
    }
    ctx.fillStyle = pal.bg
    ctx.fillRect(bx, by, stampW, stampH)
    ctx.strokeStyle = pal.border
    ctx.lineWidth = 1.5
    ctx.strokeRect(bx + 0.75, by + 0.75, stampW - 1.5, stampH - 1.5)
    ctx.fillStyle = pal.pip
    ctx.fillRect(bx + 15, by + 19, 10, 10)
    ctx.fillStyle = pal.text
    ctx.fillText(badge.label, bx + 34, by + 31)
    bx += stampW + 14
  })

  const footY = 918
  const footH = 146
  ctx.fillStyle = '#182F53'
  ctx.fillRect(padX, footY, innerW, footH)
  ctx.strokeStyle = 'rgba(196, 210, 230, 0.20)'
  ctx.lineWidth = 1
  ctx.strokeRect(padX + 0.5, footY + 0.5, innerW - 1, footH - 1)
  ctx.fillStyle = '#C85A7C'
  ctx.fillRect(padX, footY, innerW, 3)

  const cellPx = 5
  const qrSize = 23 * cellPx
  const qrX = padX + 20
  const qrY = footY + Math.floor((footH - qrSize) / 2)
  ctx.fillStyle = '#FFFFFF'
  ctx.fillRect(qrX, qrY, qrSize, qrSize)
  ctx.fillStyle = '#141C26'
  for (let r = 0; r < cells.length; r += 1) {
    for (let c = 0; c < cells[r].length; c += 1) {
      if (cells[r][c]) ctx.fillRect(qrX + (c + 1) * cellPx, qrY + (r + 1) * cellPx, cellPx, cellPx)
    }
  }
  ctx.fillStyle = '#7A0C35'
  ctx.fillRect(qrX + 10 * cellPx, qrY + 10 * cellPx, 3 * cellPx, 3 * cellPx)
  ctx.fillStyle = '#FFFFFF'
  ctx.fillRect(qrX + 11 * cellPx, qrY + 11 * cellPx, cellPx, cellPx)

  const infoX = qrX + qrSize + 24
  const infoMaxW = padX + innerW - infoX - 16
  ctx.font = `600 17px ${FONT_SANS}`
  ctx.fillStyle = '#9FB0C7'
  ctx.fillText('官方防伪核验码', infoX, footY + 40)

  const codeDisplay = data.verifyCode || '档案核验码生成中'
  fitFont(ctx, codeDisplay, infoMaxW, 24, 15, 700, FONT_MONO)
  ctx.fillStyle = '#FAF8F5'
  ctx.fillText(codeDisplay, infoX, footY + 78)

  const footerSign = `${SZU_BRAND.jointShort} · ${data.issuedDate}`
  fitFont(ctx, footerSign, infoMaxW, 15, 11, 400, FONT_SANS)
  ctx.fillStyle = '#9FB0C7'
  ctx.fillText(footerSign, infoX, footY + 114)
}

async function waitFontsReadyBrief() {
  if (typeof document === 'undefined' || !document.fonts?.ready) return
  await Promise.race([
    document.fonts.ready.catch(() => {}),
    new Promise((resolve) => window.setTimeout(resolve, 400)),
  ])
}

async function handleExportPng() {
  if (exporting.value) return
  exporting.value = true
  try {
    const [, brandImages] = await Promise.all([waitFontsReadyBrief(), loadBrandImagesForCanvas()])
    const canvas = document.createElement('canvas')
    drawPosterToCanvas(canvas, posterModel.value, matrixCells.value, brandImages)

    const safeName = posterModel.value.name.replace(/[\\/:*?"<>|\s]+/g, '') || '学生'
    const safeNo = posterModel.value.studentNo.replace(/[^0-9A-Za-z_-]+/g, '')
    const filename = safeNo
      ? `SZU_2024级人工智能荣誉班_学期海报_${safeName}_${safeNo}.png`
      : `SZU_2024级人工智能荣誉班_学期海报_${safeName}.png`

    const triggerDownload = (href, shouldRevoke) => {
      const link = document.createElement('a')
      link.href = href
      link.download = filename
      link.rel = 'noopener'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      if (shouldRevoke) window.setTimeout(() => URL.revokeObjectURL(href), 1500)
    }

    if (typeof canvas.toBlob === 'function') {
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
      if (blob) triggerDownload(URL.createObjectURL(blob), true)
      else triggerDownload(canvas.toDataURL('image/png'), false)
    } else {
      triggerDownload(canvas.toDataURL('image/png'), false)
    }

    exportDone.value = true
    if (exportResetTimer) window.clearTimeout(exportResetTimer)
    exportResetTimer = window.setTimeout(() => {
      exportDone.value = false
      exportResetTimer = null
    }, 2400)

    pushToast({
      type: 'success',
      title: '高清海报已保存',
      message: `已导出 720×1120 高清 PNG（${filename}），可直接发送分享。`,
    })
  } catch (err) {
    pushToast({
      type: 'error',
      title: '生成图片失败',
      message: err?.message || '请稍后重试保存高清图片。',
    })
  } finally {
    exporting.value = false
  }
}

function handleCopyCode() {
  const code = posterModel.value.verifyCode
  if (!code) return
  return copyVerifyCode(code, {
    successToast: { type: 'success', title: '核验码已复制', message: code },
    errorToast: { type: 'error', title: '复制失败', message: '请手动选中核验码复制。' },
  })
}

function handleClose() {
  emit('update:modelValue', false)
  emit('close')
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) {
      exportDone.value = false
      resetCopyCode()
    }
  },
)

onBeforeUnmount(() => {
  detachStageObserver()
  if (exportResetTimer) window.clearTimeout(exportResetTimer)
})
</script>

<template>
  <BaseModal
    :model-value="modelValue"
    title="学期个人海报卡"
    subtitle="依据学期成长档案生成，支持保存 720×1120 PNG 图片"
    max-width="500px"
    @update:model-value="emit('update:modelValue', $event)"
    @close="emit('close')"
  >
    <div ref="stageRef" class="poster-stage">
      <div class="poster-scaler" :style="posterScalerStyle">
        <div class="poster-scale-layer" :style="posterScaleStyle">
          <article
            ref="cardRef"
            class="poster-card"
            :class="{ 'is-exporting': exporting }"
            aria-label="学期个人海报卡预览"
          >
            <div class="poster-glare" aria-hidden="true" />
          <div class="poster-frame" aria-hidden="true">
            <span class="reg-tick is-tl" />
            <span class="reg-tick is-tr" />
            <span class="reg-tick is-bl" />
            <span class="reg-tick is-br" />
          </div>

          <div class="poster-inner">
            <header class="poster-top-bar">
              <div class="poster-brand-cluster">
                <SzuJointBrand variant="on-dark" size="sm" :show-text="false" />
                <span class="poster-corner-tag mono-meta">学期档案 · 2026 秋</span>
              </div>
              <span class="poster-rank-tag mono-meta">
                {{ posterModel.rank != null ? `排名 #${posterModel.rank}/${posterModel.totalStudents}` : '荣誉档案' }}
              </span>
            </header>

            <div class="poster-rule" aria-hidden="true">
              <span class="poster-rule-accent" />
              <span class="poster-rule-tech" />
            </div>

            <section class="poster-hero">
              <h3 class="poster-name">{{ posterModel.name }}</h3>
              <div class="poster-meta-row">
                <span class="poster-role-tag">{{ posterModel.positionName }}</span>
                <span v-if="posterModel.studentNo" class="poster-sno mono-meta">{{ posterModel.studentNo }}</span>
                <span
                  v-if="posterModel.dormRoom || posterModel.politicalStatus"
                  class="poster-extra truncate"
                  :title="[posterModel.dormRoom, posterModel.politicalStatus].filter(Boolean).join(' · ')"
                >
                  {{ [posterModel.dormRoom, posterModel.politicalStatus].filter(Boolean).join(' · ') }}
                </span>
              </div>
              <p class="poster-mentor-line">
                <span class="poster-mentor-label">指导导师：</span>
                <span class="poster-mentor-val truncate" :title="posterModel.mentorName">{{ posterModel.mentorName }}</span>
              </p>
            </section>

            <section class="poster-kpi-grid" aria-label="核心成长数据">
              <div class="poster-kpi-cell">
                <span class="kpi-bar is-crimson" aria-hidden="true" />
                <span class="poster-kpi-label">已参加活动场次</span>
                <div class="kpi-val-line">
                  <strong class="kpi-num mono-meta is-crimson">{{ posterModel.attendedCount }}</strong>
                  <span class="kpi-unit">场</span>
                </div>
              </div>

              <div class="poster-kpi-cell">
                <span class="kpi-bar is-gold" aria-hidden="true" />
                <span class="poster-kpi-label">活动总积分</span>
                <div class="kpi-val-line">
                  <strong class="kpi-num mono-meta is-gold">{{ posterModel.activityPoints }}</strong>
                  <span class="kpi-unit">分</span>
                </div>
              </div>

              <div class="poster-kpi-cell">
                <span class="kpi-bar is-cyan" aria-hidden="true" />
                <span class="poster-kpi-label">已确认通知率</span>
                <div class="kpi-val-line">
                  <strong class="kpi-num mono-meta is-cyan">{{ posterModel.noticeRateText }}</strong>
                </div>
              </div>

              <div class="poster-kpi-cell">
                <span class="kpi-bar is-tech" aria-hidden="true" />
                <span class="poster-kpi-label">综合成长分</span>
                <div class="kpi-val-line">
                  <strong class="kpi-num mono-meta">{{ posterModel.growthScoreText }}</strong>
                  <span class="kpi-unit">{{ posterModel.growthUnit }}</span>
                </div>
              </div>
            </section>

            <section class="poster-badges" aria-label="已点亮荣誉印章">
              <div class="poster-badges-head">
                <span class="badges-title">荣誉印章</span>
                <span class="badges-count mono-meta">已点亮 {{ posterModel.litCount }} / {{ posterModel.totalBadgeSlots }}</span>
              </div>
              <ul class="stamp-list">
                <li
                  v-for="badge in posterModel.displayBadges"
                  :key="badge.key"
                  class="honor-stamp"
                  :class="`tone-${badge.tone}`"
                >
                  <i class="stamp-pip" aria-hidden="true" />
                  <span>{{ badge.label }}</span>
                </li>
              </ul>
            </section>

            <footer class="poster-footer">
              <div class="poster-qr-pad" aria-hidden="true">
                <svg width="56" height="56" viewBox="0 0 23 23" shape-rendering="crispEdges">
                  <rect width="23" height="23" fill="#FFFFFF" />
                  <rect
                    v-for="cell in matrixRects"
                    :key="cell.k"
                    :x="cell.x"
                    :y="cell.y"
                    width="1"
                    height="1"
                    fill="#141C26"
                  />
                  <rect x="10" y="10" width="3" height="3" fill="#7A0C35" />
                  <rect x="11" y="11" width="1" height="1" fill="#FFFFFF" />
                </svg>
              </div>
              <div class="poster-verify-info">
                <span class="verify-cap">官方防伪核验码</span>
                <strong class="verify-code mono-meta" :title="posterModel.verifyCode || '档案核验码生成中…'">{{ posterModel.verifyCode || '档案核验码生成中…' }}</strong>
                <span class="verify-sub">深圳大学 · 人工智能学院 × 大数据国家工程实验室 · {{ posterModel.issuedDate }}</span>
              </div>
            </footer>
          </div>
          </article>
        </div>
      </div>

      <p class="poster-tip">
        <FileImage :size="13" aria-hidden="true" />
        <span>本地画布导出为 720×1120 PNG 图像，可直接保存归档。</span>
      </p>
    </div>

    <template #footer>
      <button
        v-if="posterModel.verifyCode"
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        @click="handleCopyCode"
      >
        <Check v-if="copiedCode" :size="13" aria-hidden="true" />
        <Copy v-else :size="13" aria-hidden="true" />
        <span>{{ copiedCode ? '已复制核验码' : '复制核验码' }}</span>
      </button>

      <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="handleClose">关闭</button>

      <button
        type="button"
        class="ed-btn ed-btn--accent ed-btn--sm poster-download-btn"
        :class="{ 'is-done': exportDone }"
        :disabled="exporting"
        @click="handleExportPng"
      >
        <Check v-if="exportDone" :size="14" aria-hidden="true" />
        <Download v-else :size="14" aria-hidden="true" />
        <span>{{ exporting ? '正在生成…' : exportDone ? '已保存图片' : '保存高清图片' }}</span>
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
@keyframes posterStageReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0) scale(0.985);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) scale(1);
  }
}

.poster-stage { display: flex; flex-direction: column; align-items: center; gap: 12px; width: 100%; min-width: 0; }

.poster-scaler {
  position: relative;
  flex-shrink: 0;
  max-width: 100%;
  animation: posterStageReveal 300ms var(--ease-out-expo) both;
}

.poster-scale-layer {
  width: 360px;
  height: 560px;
  transform-origin: top left;
}

.poster-card {
  position: relative;
  width: 100%;
  height: 100%;
  transform-origin: center center;
  background-color: var(--stage-dark);
  color: #FAF8F5;
  border: 1px solid var(--ink-primary);
  border-top: 2px solid var(--accent);
  overflow: hidden;
  user-select: none;
  box-shadow:
    inset 0 1px 0 rgba(250, 248, 245, 0.16),
    inset 0 0 0 1px rgba(207, 175, 112, 0.16),
    var(--shadow-lg);
  transition: box-shadow 260ms var(--ease-out-expo), border-color 240ms var(--ease-editorial);
}

.poster-card::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 4;
  pointer-events: none;
  opacity: 0;
  background: linear-gradient(
    132deg,
    rgba(250, 248, 245, 0.12) 0%,
    rgba(207, 175, 112, 0.05) 18%,
    transparent 42%
  );
  transition: opacity 260ms var(--ease-out-expo);
}

.poster-card:hover {
  border-color: rgba(207, 175, 112, 0.46);
  box-shadow:
    inset 0 1px 0 rgba(250, 248, 245, 0.24),
    inset 0 0 0 1px rgba(207, 175, 112, 0.28),
    0 20px 44px -10px rgba(14, 26, 46, 0.34),
    0 6px 16px -4px rgba(14, 26, 46, 0.16);
}

.poster-card:hover::after {
  opacity: 1;
}

.poster-card.is-exporting {
  transform: none !important;
  transition: none;
}

.poster-glare {
  position: absolute;
  inset: 0;
  z-index: 3;
  pointer-events: none;
  opacity: var(--tilt-glare-opacity, 0);
  background-image:
    radial-gradient(
      248px circle at var(--glare-x, 50%) var(--glare-y, 32%),
      rgba(250, 248, 245, 0.15) 0%,
      rgba(207, 175, 112, 0.10) 34%,
      rgba(200, 90, 124, 0.04) 54%,
      transparent 72%
    ),
    linear-gradient(
      var(--glare-angle, 118deg),
      transparent 24%,
      rgba(207, 175, 112, 0.06) 42%,
      rgba(250, 248, 245, 0.12) 50%,
      rgba(207, 175, 112, 0.05) 58%,
      transparent 76%
    );
  mix-blend-mode: screen;
  transition: opacity 280ms var(--ease-out-expo);
}

.poster-card.is-exporting .poster-glare,
.poster-card.is-exporting::after {
  opacity: 0;
}

.poster-frame { position: absolute; inset: 14px; border: 1px solid rgba(196, 210, 230, 0.18); pointer-events: none; z-index: 1; }
.reg-tick { position: absolute; width: 7px; height: 7px; border-color: var(--brass-bright); border-style: solid; border-width: 0; }
.reg-tick.is-tl { top: -1px; left: -1px; border-top-width: 1.5px; border-left-width: 1.5px; }
.reg-tick.is-tr { top: -1px; right: -1px; border-top-width: 1.5px; border-right-width: 1.5px; }
.reg-tick.is-bl { bottom: -1px; left: -1px; border-bottom-width: 1.5px; border-left-width: 1.5px; }
.reg-tick.is-br { bottom: -1px; right: -1px; border-bottom-width: 1.5px; border-right-width: 1.5px; }

.poster-inner {
  position: relative;
  z-index: 2;
  height: 100%;
  padding: 20px 20px 18px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
}

.poster-top-bar { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: nowrap; }
.poster-brand-cluster { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
.poster-corner-tag { display: inline-flex; align-items: center; padding: 2px 6px; background-color: var(--accent); border: 1px solid var(--accent-bright); color: #FAF8F5; font-size: 11.5px; font-weight: 700; letter-spacing: 0.01em; line-height: 1.2; white-space: nowrap; }
.poster-rank-tag { font-size: 11.5px; font-weight: 600; color: var(--brass-bright); white-space: nowrap; flex-shrink: 0; }

.poster-rule { position: relative; height: 1px; background-color: rgba(196, 210, 230, 0.18); }
.poster-rule-accent { position: absolute; left: 0; top: -0.5px; width: 26px; height: 2px; background-color: var(--accent-bright); }
.poster-rule-tech { position: absolute; left: 26px; top: -0.5px; width: 14px; height: 2px; background-color: var(--tech-blue-bright); }

.poster-hero { display: flex; flex-direction: column; gap: 5px; }
.poster-name { margin: 0; font-family: var(--font-display); font-size: 32px; font-weight: 600; line-height: 1.08; letter-spacing: -0.02em; color: #FAF8F5; overflow-wrap: anywhere; }
.poster-meta-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; min-width: 0; }
.poster-role-tag { display: inline-flex; align-items: center; padding: 2px 7px; border: 1px solid var(--brass-bright); background-color: rgba(207, 175, 112, 0.14); color: var(--brass-bright); font-size: 11.5px; font-weight: 600; line-height: 1.25; white-space: nowrap; }
.poster-sno { font-size: 11.5px; font-weight: 500; color: #FAF8F5; white-space: nowrap; }
.poster-extra { font-size: 11.5px; color: var(--stage-muted); min-width: 0; }
.poster-mentor-line { margin: 0; display: flex; align-items: baseline; gap: 2px; min-width: 0; font-size: 11.5px; line-height: 1.3; }
.poster-mentor-label { color: var(--stage-muted); flex-shrink: 0; white-space: nowrap; }
.poster-mentor-val { min-width: 0; color: #FAF8F5; font-weight: 600; }

.poster-kpi-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; background-color: rgba(196, 210, 230, 0.14); border: 1px solid rgba(196, 210, 230, 0.20); }
.poster-kpi-cell { background-color: var(--tech-blue); padding: 8px 10px 9px; display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.kpi-bar { display: block; width: 14px; height: 2px; }
.kpi-bar.is-crimson { background-color: var(--accent-bright); }
.kpi-bar.is-gold { background-color: var(--brass-bright); }
.kpi-bar.is-cyan { background-color: var(--jade-bright); }
.kpi-bar.is-tech { background-color: var(--tech-blue-bright); }
.poster-kpi-label { font-size: 11.5px; color: var(--stage-muted); line-height: 1.25; }
.kpi-val-line { display: flex; align-items: baseline; gap: 4px; min-width: 0; }
.kpi-num { font-size: 22px; font-weight: 700; line-height: 1.08; color: #FAF8F5; }
.kpi-num.is-crimson { color: var(--accent-bright); }
.kpi-num.is-gold { color: var(--brass-bright); }
.kpi-num.is-cyan { color: var(--jade-bright); }
.kpi-unit { font-size: 11.5px; color: var(--stage-muted); }

.poster-badges { display: flex; flex-direction: column; gap: 6px; }
.poster-badges-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 4px; border-bottom: 1px solid rgba(196, 210, 230, 0.14); }
.badges-title { font-size: 11.5px; font-weight: 600; color: var(--stage-muted); }
.badges-count { font-size: 11.5px; font-weight: 600; color: var(--brass-bright); }
.stamp-list { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 5px; }
.honor-stamp { display: inline-flex; align-items: center; gap: 5px; padding: 3px 7px; border: 1px solid var(--tech-blue-bright); background-color: rgba(40, 75, 126, 0.24); color: #FAF8F5; font-size: 11.5px; font-weight: 600; line-height: 1.25; white-space: nowrap; }
.stamp-pip { display: inline-block; width: 5px; height: 5px; background-color: var(--jade-bright); flex-shrink: 0; }
.honor-stamp.tone-crimson { border-color: var(--accent-bright); background-color: rgba(122, 12, 53, 0.34); }
.honor-stamp.tone-crimson .stamp-pip { background-color: var(--accent-bright); }
.honor-stamp.tone-cyan { border-color: var(--jade-bright); background-color: rgba(31, 106, 88, 0.32); }
.honor-stamp.tone-cyan .stamp-pip { background-color: var(--jade-bright); }
.honor-stamp.tone-tech { border-color: var(--tech-blue-bright); background-color: rgba(40, 75, 126, 0.36); }
.honor-stamp.tone-tech .stamp-pip { background-color: var(--tech-blue-bright); }
.honor-stamp.tone-gold { border-color: var(--brass-bright); background-color: rgba(138, 106, 47, 0.28); }
.honor-stamp.tone-gold .stamp-pip { background-color: var(--brass-bright); }
.honor-stamp.tone-crimson-gold { border-color: var(--accent-bright); background-color: rgba(122, 12, 53, 0.42); }
.honor-stamp.tone-crimson-gold .stamp-pip { background-color: var(--brass-bright); }

.poster-footer { display: flex; align-items: center; gap: 10px; padding: 8px 10px; background-color: var(--tech-blue); border: 1px solid rgba(196, 210, 230, 0.22); border-top: 2px solid var(--accent-bright); }
.poster-qr-pad { flex-shrink: 0; line-height: 0; background-color: #FFFFFF; border: 1px solid rgba(196, 210, 230, 0.26); }
.poster-verify-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1 1 auto; }
.verify-cap { font-size: 11.5px; font-weight: 600; color: var(--stage-muted); line-height: 1.25; }
.verify-code { font-size: 11.5px; font-weight: 700; letter-spacing: 0.02em; color: #FAF8F5; overflow-wrap: anywhere; word-break: break-all; line-height: 1.25; }
.verify-sub { font-size: 11.5px; color: var(--stage-muted); line-height: 1.25; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }

.poster-tip { display: inline-flex; align-items: center; gap: 6px; max-width: 100%; font-size: 12px; color: var(--ink-secondary); text-align: center; }
.poster-download-btn.is-done { background-color: var(--jade); border-color: var(--jade); color: var(--ink-on-brand); }

@media (max-width: 420px) {
  .poster-inner { padding: 20px 18px 18px; gap: 10px; }
  .poster-name { font-size: 34px; }
  .kpi-num { font-size: 20px; }
}
@media (prefers-reduced-motion: reduce) {
  .poster-scaler { animation: none; opacity: 1; transform: none; }
  .poster-card, .poster-card::after, .poster-glare { transition: none; }
  .poster-glare, .poster-card::after { display: none; }
}
@media print {
  .poster-scaler { animation: none; transform: none; }
  .poster-card { transform: none !important; box-shadow: none; }
  .poster-glare, .poster-card::after { display: none; }
}
</style>
