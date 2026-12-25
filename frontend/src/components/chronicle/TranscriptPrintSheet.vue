<script setup>
import { computed, watch, onBeforeUnmount } from 'vue'
import { formatDate, formatNumber } from '../../utils/format'
import { SZU_BRAND } from '../../utils/brandMeta'
import SzuJointBrand from '../ui/SzuJointBrand.vue'

const ATT_LABEL_MAP = {
  PRESENT: '正常出席',
  LATE: '迟到',
  LEAVE: '公假免签',
  ABSENT: '缺勤',
  REGISTERED: '已报名',
  CANCELLED: '已退报',
}

const QUALIFY_LABEL_MAP = {
  QUALIFIED: '资格有效',
  PENDING: '待审查',
  REJECTED: '未通过',
}

const MENTOR_TOPIC_MAP = {
  ACADEMIC_PLAN: '学业规划',
  RESEARCH_LAB: '科研入组',
  COMPETITION: '学科竞赛',
  CAREER_GROWTH: '生涯发展',
  CARE_CHECKIN: '学业关怀',
}

const props = defineProps({
  visible: { type: Boolean, default: false },
  dossier: { type: Object, default: null },
  certData: { type: Object, default: null },
  identity: { type: Object, required: true },
  radarRows: { type: Array, default: () => [] },
  activityRecords: { type: Array, default: () => [] },
  feePayments: { type: Array, default: () => [] },
  awardCandidacies: { type: Array, default: () => [] },
  mentorConsultations: { type: Array, default: () => [] },
  certCode: { type: String, default: '' },
  certMatrixRects: { type: Array, default: () => [] },
})

const fmtNum = (v) => formatNumber(v, 1, '0').replace(/\.0$/, '')
const pickLabel = (map, raw, fallback) => map[String(raw || '').toUpperCase()] || fallback

const certIssuedDate = computed(() =>
  formatDate(props.certData?.issued_at || props.certData?.generated_at || props.certData?.created_at || new Date().toISOString()),
)

const hasUnpaidFee = computed(() =>
  props.feePayments.some((f) => String(f.pay_status || '').toUpperCase() !== 'PAID'),
)

const printFeeStatus = computed(() => {
  const rawLabel = props.certData?.fee_status_label || props.certData?.summary?.fee_status_label
  if (rawLabel) return String(rawLabel)
  const certFeePaid = props.certData?.metrics?.fee_paid ?? props.certData?.fee_paid
  if (typeof certFeePaid === 'boolean') return certFeePaid ? '已全部缴清' : '存在待缴'
  if (!props.feePayments.length) return '无待缴记录'
  return hasUnpaidFee.value ? '存在待缴' : '已全部缴清'
})

const printActivities = computed(() => {
  const fromCert = props.certData?.activities || props.certData?.activity_records
  const list = Array.isArray(fromCert) && fromCert.length ? fromCert : props.activityRecords
  return list.slice(0, 10)
})

const printHonors = computed(() => {
  const fromCert = props.certData?.honors || props.certData?.award_candidacies
  return Array.isArray(fromCert) && fromCert.length ? fromCert : props.awardCandidacies
})

const mentorSummaryLine = computed(() => {
  const list = Array.isArray(props.mentorConsultations) ? props.mentorConsultations : []
  if (!list.length) return ''
  const latest = list[0] || {}
  const topic = MENTOR_TOPIC_MAP[String(latest.topic_category || '').toUpperCase()] || latest.topic_category || '科研指导'
  const dateText = formatDate(latest.completed_at)
  const titleText = latest.topic_title || '一对一学业与科研指导'
  return `共 ${list.length} 次归档（最近一次：${dateText ? `${dateText} · ` : ''}${topic} · ${titleText}）`
})

function syncPrintBodyClass(active) {
  if (typeof document === 'undefined' || !document.body) return
  document.body.classList.toggle('has-transcript-print-sheet', Boolean(active))
}

watch(
  () => props.visible,
  (open) => {
    syncPrintBodyClass(open)
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  syncPrintBodyClass(false)
})

defineExpose({ syncPrintBodyClass })
</script>

<template>
  <Teleport to="body">
    <article v-if="visible" class="transcript-print-sheet" aria-hidden="true">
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
              <td>{{ pickLabel(ATT_LABEL_MAP, act.attendance_status || act.reg_status, '已记录') }}</td>
              <td class="tp-num tp-mono">{{ Number(act.points_awarded) > 0 ? `+${act.points_awarded}` : '0' }}</td>
            </tr>
            <tr v-if="!printActivities.length">
              <td colspan="6" class="tp-empty">暂无活动出勤记录</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="tp-section">
        <h2 class="tp-sec-title">四、荣誉记录、导师指导摘要与班级职务</h2>
        <div class="tp-honor-box">
          <p class="tp-honor-line">
            <strong>现任班级职务：</strong>{{ identity.positionName }} ·
            <strong>学术导师：</strong>{{ identity.mentorName || '待分配' }} ·
            <strong>辅导员：</strong>{{ identity.counselorName }}
          </p>
          <p v-if="mentorSummaryLine" class="tp-honor-line">
            <strong>导师指导摘要：</strong>{{ mentorSummaryLine }}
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
                    : pickLabel(QUALIFY_LABEL_MAP, aw.qualify_status, '参评记录')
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

<style>
.transcript-print-sheet { display: none; }
@page transcript-sheet { size: A4 portrait; margin: 13mm 15mm; }

@media print {
  body.has-transcript-print-sheet { background-color: #FFFFFF !important; color: #141C26 !important; }
  body.has-transcript-print-sheet > *:not(.transcript-print-sheet) { display: none !important; }
  body.has-transcript-print-sheet > .transcript-print-sheet {
    page: transcript-sheet;
    display: block !important;
    width: 100%;
    color: #141C26;
    background-color: #FFFFFF;
    font-family: 'PingFang SC', 'HarmonyOS Sans SC', 'Microsoft YaHei UI', system-ui, sans-serif;
    font-size: 11.5px;
    line-height: 1.5;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .transcript-print-sheet .tp-header { border-top: 3px solid #7A0C35; border-bottom: 1.5px solid #141C26; padding: 10px 0; margin-bottom: 14px; }
  .transcript-print-sheet .tp-masthead-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 8px; margin-bottom: 6px; border-bottom: 1px solid rgba(24, 47, 83, 0.18); }
  .transcript-print-sheet .tp-brand-row { display: flex; justify-content: space-between; align-items: center; font-size: 11.5px; font-weight: 600; color: #425063; margin-bottom: 6px; }
  .transcript-print-sheet .tp-doc-meta, .transcript-print-sheet .tp-class-code { font-size: 11.5px; color: #425063; white-space: nowrap; }
  .transcript-print-sheet .tp-title { margin: 0 0 8px; font-family: 'Noto Serif SC', 'Songti SC', Georgia, serif; font-size: 19px; font-weight: 700; letter-spacing: 0.03em; color: #141C26; text-align: center; }
  .transcript-print-sheet .tp-code-strip { display: flex; justify-content: space-between; align-items: center; padding: 5px 10px; border: 1px solid #141C26; border-top: 2px solid #7A0C35; background-color: var(--bg-subtle); font-size: 11.5px; }
  .transcript-print-sheet .tp-section { margin-bottom: 13px; break-inside: avoid; }
  .transcript-print-sheet .tp-sec-title { margin: 0 0 6px; padding-bottom: 3px; border-bottom: 1.5px solid #182F53; font-family: 'Noto Serif SC', 'Songti SC', Georgia, serif; font-size: 12.5px; font-weight: 700; color: #141C26; }
  .transcript-print-sheet .tp-info-table, .transcript-print-sheet .tp-data-table { width: 100%; border-collapse: collapse; table-layout: auto; }
  .transcript-print-sheet .tp-info-table th, .transcript-print-sheet .tp-info-table td, .transcript-print-sheet .tp-data-table th, .transcript-print-sheet .tp-data-table td { border: 1px solid #141C26; padding: 5px 7px; text-align: left; vertical-align: middle; }
  .transcript-print-sheet .tp-info-table th, .transcript-print-sheet .tp-data-table th { background-color: var(--bg-subtle); font-weight: 600; color: #141C26; white-space: nowrap; }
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
  .transcript-print-sheet .tp-sign-date { font-size: 11.5px; color: #425063; }
  .transcript-print-sheet .tp-verify-corner { flex-shrink: 0; display: flex; align-items: center; gap: 10px; padding: 6px 8px; border: 1px solid #141C26; background-color: #FFFFFF; }
  .transcript-print-sheet .tp-qr-box { line-height: 0; border: 1px solid #141C26; padding: 2px; background-color: #FFFFFF; }
  .transcript-print-sheet .tp-verify-meta { display: flex; flex-direction: column; gap: 3px; }
  .transcript-print-sheet .tp-verify-title { font-size: 11.5px; font-weight: 700; color: #7A0C35; }
  .transcript-print-sheet .tp-verify-code { font-size: 11.5px; font-weight: 700; color: #141C26; letter-spacing: 0.03em; }
  .transcript-print-sheet .tp-verify-tip { font-size: 11.5px; color: #425063; }
}
</style>
