<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Edit3, Monitor } from 'lucide-vue-next'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import { extractErrorMessage, patchCheckinRecord, pushToast } from '../../api/client'
import { formatDateRange, formatDateTime } from '../../utils/format'

const props = defineProps({
  open: { type: Boolean, default: false },
  activity: { type: Object, default: null },
  sessions: { type: Array, default: () => [] },
  attendanceList: { type: Array, default: () => [] },
  registrations: { type: Array, default: () => [] },
  isStudent: { type: Boolean, default: false },
  canManage: { type: Boolean, default: false },
  isTeacher: { type: Boolean, default: false },
  myRegistrationRecord: { type: Object, default: null },
  myAttendanceRecord: { type: Object, default: null },
  myRegStatusMeta: { type: Object, default: () => ({ label: '未报名', tone: 'muted' }) },
  myAttStatusMeta: { type: Object, default: () => ({ label: '待开展考勤', tone: 'muted' }) },
})

const emit = defineEmits(['attendance-adjusted', 'open-projector'])

const canAdjustAttendance = computed(
  () => !props.isStudent && (props.canManage || props.isTeacher),
)

const primarySession = computed(() => {
  const active = props.sessions.find((s) => ['ACTIVE', 'OPEN'].includes(String(s.session_status || '').toUpperCase()))
  return active || props.sessions[0] || null
})

const uncheckedRegisteredStudents = computed(() => {
  if (!canAdjustAttendance.value || !primarySession.value) return []
  const targetSid = Number(primarySession.value.session_id)
  const recordedIds = new Set(
    props.attendanceList
      .filter((r) => Number(r.session_id) === targetSid)
      .map((r) => Number(r.student_id)),
  )
  return props.registrations.filter(
    (r) => String(r.reg_status || '').toUpperCase() === 'REGISTERED' && !recordedIds.has(Number(r.student_id)),
  )
})

const normalPresentCount = computed(
  () => props.attendanceList.filter((r) => String(r.attendance_status || '').toUpperCase() === 'PRESENT').length,
)
const lateCount = computed(
  () => props.attendanceList.filter((r) => String(r.attendance_status || '').toUpperCase() === 'LATE').length,
)
const leaveCount = computed(
  () => props.attendanceList.filter((r) => String(r.attendance_status || '').toUpperCase() === 'LEAVE').length,
)
const absentCount = computed(
  () => props.attendanceList.filter((r) => String(r.attendance_status || '').toUpperCase() === 'ABSENT').length,
)

const ADJUST_STATUS_OPTIONS = [
  { value: 'PRESENT', label: '正常出席' },
  { value: 'LATE', label: '迟到' },
  { value: 'LEAVE', label: '请假免签' },
  { value: 'ABSENT', label: '缺勤' },
]

const ATT_MAP = {
  PRESENT: { label: '正常出席', tone: 'jade' },
  LATE: { label: '迟到', tone: 'tech' },
  LEAVE: { label: '公假自动免签', tone: 'brass' },
  ABSENT: { label: '未到/缺勤', tone: 'accent' },
}
const SESS_MAP = {
  ACTIVE: { label: '签到中', tone: 'jade' },
  SETTLED: { label: '已结算', tone: 'tech' },
}

const attMeta = (s) => ATT_MAP[String(s || '').toUpperCase()] || { label: '未到/缺勤', tone: 'accent' }
const sessMeta = (s) => SESS_MAP[String(s || '').toUpperCase()] || { label: '已关闭', tone: 'muted' }
const isLeave = (s) => String(s || '').toUpperCase() === 'LEAVE'
const isAbsent = (s) => String(s || '').toUpperCase() === 'ABSENT'

const editingAdjustKey = ref('')
const adjustingRecord = ref(false)
const adjustForm = reactive({
  sessionId: null,
  studentId: null,
  studentName: '',
  studentNo: '',
  attendance_status: 'PRESENT',
  remark: '',
})

function resetAdjustForm() {
  editingAdjustKey.value = ''
  adjustForm.sessionId = null
  adjustForm.studentId = null
  adjustForm.studentName = ''
  adjustForm.studentNo = ''
  adjustForm.attendance_status = 'PRESENT'
  adjustForm.remark = ''
}

function getAttendanceRowKey(row) {
  return `att-${row.session_id}-${row.student_id}`
}

function getUncheckedRowKey(reg) {
  return `unck-${primarySession.value?.session_id || 0}-${reg.student_id}`
}

function openAdjustForRecord(row) {
  if (!canAdjustAttendance.value || adjustingRecord.value) return
  const key = getAttendanceRowKey(row)
  if (editingAdjustKey.value === key) {
    resetAdjustForm()
    return
  }
  editingAdjustKey.value = key
  adjustForm.sessionId = Number(row.session_id)
  adjustForm.studentId = Number(row.student_id)
  adjustForm.studentName = row.real_name || row.student_name || ''
  adjustForm.studentNo = row.student_no || ''
  adjustForm.attendance_status = String(row.attendance_status || 'PRESENT').toUpperCase()
  adjustForm.remark = ''
}

function openAdjustForUnchecked(reg) {
  if (!canAdjustAttendance.value || !primarySession.value || adjustingRecord.value) return
  const key = getUncheckedRowKey(reg)
  if (editingAdjustKey.value === key) {
    resetAdjustForm()
    return
  }
  editingAdjustKey.value = key
  adjustForm.sessionId = Number(primarySession.value.session_id)
  adjustForm.studentId = Number(reg.student_id)
  adjustForm.studentName = reg.real_name || reg.student_name || ''
  adjustForm.studentNo = reg.student_no || ''
  adjustForm.attendance_status = 'PRESENT'
  adjustForm.remark = ''
}

async function submitAdjustRecord() {
  if (!canAdjustAttendance.value || !adjustForm.sessionId || !adjustForm.studentId || adjustingRecord.value) return
  const reason = String(adjustForm.remark || '').trim()
  if (reason.length < 2) {
    pushToast({
      type: 'warning',
      title: '请填写补录或纠偏原因',
      message: '原因说明不少于 2 个字，用于考勤审计留痕',
    })
    return
  }
  adjustingRecord.value = true
  try {
    const res = await patchCheckinRecord(adjustForm.sessionId, adjustForm.studentId, {
      attendance_status: adjustForm.attendance_status,
      remark: reason,
    })
    const delta = Number(res?.points_delta || 0)
    const isSettled = String(res?.session_status || '').toUpperCase() === 'SETTLED'
    const pointsNote = isSettled
      ? `积分已同步重算（变动 ${delta >= 0 ? `+${delta}` : delta} 分）`
      : '现场考勤已补录，积分将在结算时同步核算'
    pushToast({
      type: 'success',
      title: '考勤补录 / 纠偏已生效',
      message: res?.message ? `${res.message} · ${pointsNote}` : pointsNote,
    })
    resetAdjustForm()
    emit('attendance-adjusted', res)
  } catch (err) {
    pushToast({
      type: 'danger',
      title: '考勤补录 / 纠偏失败',
      message: extractErrorMessage(err, '请检查考勤状态与原因后重试'),
    })
  } finally {
    adjustingRecord.value = false
  }
}

watch(
  () => [props.open, props.activity?.activity_id],
  () => {
    resetAdjustForm()
  },
)

function formatLeaveNote(row) {
  if (!row) return '已关联已批请假单，自动免除缺勤'
  if (row.operator_note) return row.operator_note
  if (row.remark) return row.remark
  if (row.leave_id) return `关联已批请假单 #${row.leave_id} · 自动免签`
  return '已关联已批请假单 · 自动免签'
}

function formatSessionWindowMeta(s) {
  if (!s) return ''
  const win = `有效窗口：${formatDateRange(s.valid_from, s.valid_until)}`
  if (!s.creator_name) return win
  const creator = `${s.creator_position ? `${s.creator_position} ` : ''}${s.creator_name}`
  return `${win} · 发起：${creator}`
}
</script>

<template>
  <section v-if="isStudent" class="tab-pane">
    <article class="detail-card">
      <div class="card-head-row">
        <h3 class="card-heading">考勤签到窗口</h3>
        <span class="card-head-btn mono-meta tabular-nums text-muted">{{ sessions.length ? `共 ${sessions.length} 场` : '尚未开启' }}</span>
      </div>
      <div v-if="sessions.length" class="session-strip">
        <div v-for="s in sessions" :key="s.session_id" class="session-row">
          <div class="session-left">
            <span class="session-title truncate" :title="s.session_title">{{ s.session_title }}</span>
            <span
              class="session-window mono-meta tabular-nums text-muted truncate"
              :title="`窗口：${formatDateRange(s.valid_from, s.valid_until)}`"
            >
              窗口：{{ formatDateRange(s.valid_from, s.valid_until) }}
            </span>
          </div>
          <div class="session-right">
            <StatusBadge class="drawer-status-badge" :tone="sessMeta(s.session_status).tone" :label="sessMeta(s.session_status).label" size="sm" />
          </div>
        </div>
      </div>
      <EmptyState
        v-else
        variant="ledger"
        compact
        title="暂未开启现场签到"
        description="活动开始后，组织班委将开启签到窗口并公布现场核验方式"
      />
    </article>

    <article class="detail-card">
      <div class="card-head-row">
        <h3 class="card-heading">我的报名与考勤明细</h3>
        <StatusBadge class="drawer-status-badge" :tone="myAttStatusMeta.tone" :label="myAttStatusMeta.label" dot :pulse="false" size="sm" />
      </div>

      <div class="hairline-grid student-status-grid">
        <div class="student-status-cell">
          <span class="mono-meta text-muted">报名状态</span>
          <div class="student-status-val">
            <StatusBadge class="drawer-status-badge" :tone="myRegStatusMeta.tone" :label="myRegStatusMeta.label" size="sm" />
            <span v-if="myRegistrationRecord?.registered_at" class="mono-meta tabular-nums text-muted whitespace-nowrap">
              {{ formatDateTime(myRegistrationRecord.registered_at) }}
            </span>
          </div>
        </div>
        <div class="student-status-cell">
          <span class="mono-meta text-muted">考勤核验与积分</span>
          <div class="student-status-val">
            <strong class="mono-meta whitespace-nowrap">{{ myAttStatusMeta.label }}</strong>
            <span v-if="myAttendanceRecord && Number(myAttendanceRecord.points_awarded) > 0" class="mono-meta tabular-nums text-jade whitespace-nowrap">
              +{{ myAttendanceRecord.points_awarded }} 分
            </span>
            <span v-else-if="myAttendanceRecord?.checkin_time" class="mono-meta tabular-nums text-muted whitespace-nowrap">
              {{ formatDateTime(myAttendanceRecord.checkin_time) }}
            </span>
          </div>
        </div>
      </div>

      <div
        v-if="myAttendanceRecord && isLeave(myAttendanceRecord.attendance_status)"
        class="leave-banner"
      >
        <StatusBadge class="drawer-status-badge" tone="brass" label="公假自动免签" dot :pulse="false" size="sm" />
        <span class="leave-banner-note" :title="formatLeaveNote(myAttendanceRecord)">
          {{ formatLeaveNote(myAttendanceRecord) }}
        </span>
      </div>

      <div
        v-else-if="myAttendanceRecord && isAbsent(myAttendanceRecord.attendance_status)"
        class="absent-banner"
      >
        <StatusBadge class="drawer-status-badge" tone="accent" label="缺勤未签" dot :pulse="false" size="sm" />
        <span
          class="absent-banner-note"
          :title="myAttendanceRecord.operator_note || activity?.my_checkin_note || '本场次考勤结算暂未记录到有效签到'"
        >
          {{ myAttendanceRecord.operator_note || activity?.my_checkin_note || '本场次考勤结算暂未记录到有效签到，如有疑问请联系组织班委核实补录。' }}
        </span>
      </div>

      <p class="privacy-footnote mono-meta">
        依据班级事务隐私保护规则，全班同学考勤明细、缺勤记录及请假审批联单仅对组织班委与指导教师开放。
      </p>
    </article>
  </section>

  <section v-else class="tab-pane">
    <div class="hairline-grid att-counter-grid">
      <div class="att-counter-cell is-jade">
        <span class="att-counter-label">正常出席</span>
        <strong class="att-counter-val tabular-nums">{{ normalPresentCount }}</strong>
      </div>
      <div class="att-counter-cell is-tech">
        <span class="att-counter-label">迟到</span>
        <strong class="att-counter-val tabular-nums">{{ lateCount }}</strong>
      </div>
      <div class="att-counter-cell is-brass">
        <span class="att-counter-label">公假免签</span>
        <strong class="att-counter-val tabular-nums">{{ leaveCount }}</strong>
      </div>
      <div class="att-counter-cell is-accent">
        <span class="att-counter-label">未到/缺勤</span>
        <strong class="att-counter-val tabular-nums">{{ absentCount }}</strong>
      </div>
    </div>

    <div v-if="sessions.length" class="session-strip">
      <div v-for="s in sessions" :key="s.session_id" class="session-row">
        <div class="session-left">
          <span class="session-title truncate" :title="s.session_title">{{ s.session_title }}</span>
          <span
            class="session-window mono-meta tabular-nums text-muted truncate"
            :title="formatSessionWindowMeta(s)"
          >
            {{ formatSessionWindowMeta(s) }}
          </span>
        </div>
        <div class="session-right">
          <span v-if="s.checkin_code" class="code-chip mono-meta tabular-nums">口令 {{ s.checkin_code }}</span>
          <button
            v-if="String(s.session_status || '').toUpperCase() === 'ACTIVE'"
            type="button"
            class="ed-btn ed-btn--tech ed-btn--sm"
            :aria-label="`打开「${s.session_title}」签到投屏大屏`"
            @click="emit('open-projector', activity, s)"
          >
            <Monitor :size="13" aria-hidden="true" />
            <span>投屏大屏</span>
          </button>
          <StatusBadge class="drawer-status-badge" :tone="sessMeta(s.session_status).tone" :label="sessMeta(s.session_status).label" size="sm" />
        </div>
      </div>
    </div>

    <EmptyState
      v-if="!attendanceList.length && !uncheckedRegisteredStudents.length"
      variant="ledger"
      compact
      title="暂无考勤明细"
      description="开启现场签到或完成考勤结算后，同学出勤与公假免签记录将同步展示于此。"
    />

    <div v-if="attendanceList.length" class="ed-table-wrap drawer-table-scroll">
      <table class="ed-table detail-table detail-table--attendance">
        <colgroup>
          <col class="col-att-no" />
          <col class="col-att-name" />
          <col class="col-att-status" />
          <col class="col-att-time" />
          <col class="col-att-pts" />
          <col class="col-att-note" />
          <col v-if="canAdjustAttendance" class="col-att-op" />
        </colgroup>
        <thead>
          <tr>
            <th>学号</th>
            <th>姓名</th>
            <th>考勤状态</th>
            <th>核验时间</th>
            <th class="num-col">积分</th>
            <th>说明 / 联单</th>
            <th v-if="canAdjustAttendance">操作</th>
          </tr>
        </thead>
        <tbody>
          <template
            v-for="row in attendanceList"
            :key="row.checkin_id || `${row.session_id}-${row.student_id}`"
          >
            <tr
              :class="{
                'is-leave-row': isLeave(row.attendance_status),
                'is-absent-row': isAbsent(row.attendance_status),
                'is-editing-row': editingAdjustKey === getAttendanceRowKey(row),
              }"
            >
              <td class="mono-meta tabular-nums text-secondary">
                <span class="roster-cell-clip roster-time-text truncate" :title="row.student_no">
                  {{ row.student_no }}
                </span>
              </td>
              <td>
                <div
                  class="roster-name-cell"
                  :title="
                    row.position_name
                      ? `${row.real_name || row.student_name}（${row.position_name}）`
                      : row.real_name || row.student_name
                  "
                >
                  <span class="name-main truncate" :title="row.real_name || row.student_name">
                    {{ row.real_name || row.student_name }}
                  </span>
                  <span v-if="row.position_name" class="pos-sub truncate" :title="row.position_name">
                    {{ row.position_name }}
                  </span>
                </div>
              </td>
              <td>
                <StatusBadge
                  class="drawer-status-badge"
                  :tone="attMeta(row.attendance_status).tone"
                  :label="attMeta(row.attendance_status).label"
                  dot
                  :pulse="false"
                  size="sm"
                />
              </td>
              <td class="mono-meta tabular-nums text-secondary">
                <span
                  class="roster-cell-clip roster-time-text truncate"
                  :title="row.checkin_time ? formatDateTime(row.checkin_time) : '系统结算'"
                >
                  {{ row.checkin_time ? formatDateTime(row.checkin_time) : '系统结算' }}
                </span>
              </td>
              <td class="num-col tabular-nums whitespace-nowrap">
                <span v-if="Number(row.points_awarded) > 0" class="text-jade">+{{ row.points_awarded }}</span>
                <span v-else class="text-muted">0</span>
              </td>
              <td>
                <div
                  v-if="isLeave(row.attendance_status)"
                  class="leave-note-pill truncate"
                  :title="formatLeaveNote(row)"
                >
                  {{ formatLeaveNote(row) }}
                </div>
                <span
                  v-else
                  class="note-text roster-cell-clip truncate"
                  :title="row.operator_note || row.remark || '—'"
                >
                  {{ row.operator_note || row.remark || '—' }}
                </span>
              </td>
              <td v-if="canAdjustAttendance">
                <button
                  type="button"
                  class="adjust-trigger-btn"
                  :class="{ 'is-active': editingAdjustKey === getAttendanceRowKey(row) }"
                  :disabled="adjustingRecord"
                  :aria-expanded="editingAdjustKey === getAttendanceRowKey(row)"
                  :aria-label="`为 ${row.real_name || row.student_name} 补录或纠偏考勤`"
                  @click="openAdjustForRecord(row)"
                >
                  <Edit3 :size="12" aria-hidden="true" />
                  <span>补录 / 纠偏</span>
                </button>
              </td>
            </tr>
            <tr v-if="canAdjustAttendance && editingAdjustKey === getAttendanceRowKey(row)" class="adjust-inline-row">
              <td colspan="7">
                <form class="adjust-inline-form" @submit.prevent="submitAdjustRecord">
                  <div class="adjust-form-head">
                    <strong class="adjust-target-name">
                      {{ adjustForm.studentName }}（{{ adjustForm.studentNo }}）· 考勤补录 / 纠偏
                    </strong>
                    <span class="adjust-hint">若该场次已完成结算，提交后将自动重算该同学素拓积分</span>
                  </div>
                  <div class="adjust-status-group" role="radiogroup" aria-label="选择目标考勤状态">
                    <button
                      v-for="opt in ADJUST_STATUS_OPTIONS"
                      :key="opt.value"
                      type="button"
                      role="radio"
                      class="adjust-status-chip"
                      :class="{ 'is-selected': adjustForm.attendance_status === opt.value }"
                      :aria-checked="adjustForm.attendance_status === opt.value"
                      :disabled="adjustingRecord"
                      @click="adjustForm.attendance_status = opt.value"
                    >
                      {{ opt.label }}
                    </button>
                  </div>
                  <div class="adjust-input-row">
                    <input
                      v-model="adjustForm.remark"
                      type="text"
                      maxlength="180"
                      autocomplete="off"
                      class="ed-input adjust-remark-input"
                      :disabled="adjustingRecord"
                      :aria-label="`${adjustForm.studentName} 考勤补录或纠偏原因`"
                      placeholder="请填写补录或纠偏原因（至少 2 字，如：现场核验到场，设备异常代为补录）"
                      required
                    />
                    <div class="adjust-form-actions">
                      <button
                        type="button"
                        class="ed-btn ed-btn--outline ed-btn--sm"
                        :disabled="adjustingRecord"
                        @click="resetAdjustForm"
                      >
                        取消
                      </button>
                      <button
                        type="submit"
                        class="ed-btn ed-btn--accent ed-btn--sm"
                        :disabled="adjustingRecord || String(adjustForm.remark || '').trim().length < 2"
                        :aria-busy="adjustingRecord"
                      >
                        {{ adjustingRecord ? '正在提交…' : '确认提交' }}
                      </button>
                    </div>
                  </div>
                </form>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <article
      v-if="canAdjustAttendance && primarySession && uncheckedRegisteredStudents.length"
      class="detail-card manual-rollcall-card"
    >
      <div class="card-head-row">
        <h3 class="card-heading">未签到报名同学（现场手动补录）</h3>
        <span class="mono-meta tabular-nums text-muted">
          待核验 {{ uncheckedRegisteredStudents.length }} 人
        </span>
      </div>
      <div class="ed-table-wrap drawer-table-scroll drawer-table-scroll--compact">
        <table class="ed-table detail-table detail-table--unchecked">
          <colgroup>
            <col class="col-att-no" />
            <col class="col-att-name" />
            <col class="col-unck-note" />
            <col class="col-att-op" />
          </colgroup>
          <thead>
            <tr>
              <th>学号</th>
              <th>姓名</th>
              <th>报名备注</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="reg in uncheckedRegisteredStudents" :key="reg.reg_id || reg.student_id">
              <tr :class="{ 'is-editing-row': editingAdjustKey === getUncheckedRowKey(reg) }">
                <td class="mono-meta tabular-nums text-secondary">
                  <span class="roster-cell-clip roster-time-text truncate" :title="reg.student_no">
                    {{ reg.student_no }}
                  </span>
                </td>
                <td>
                  <span class="name-main truncate" :title="reg.real_name || reg.student_name">
                    {{ reg.real_name || reg.student_name }}
                  </span>
                </td>
                <td>
                  <span class="note-text roster-cell-clip truncate" :title="reg.apply_remark || '已正式报名'">
                    {{ reg.apply_remark || '已正式报名' }}
                  </span>
                </td>
                <td>
                  <button
                    type="button"
                    class="adjust-trigger-btn"
                    :class="{ 'is-active': editingAdjustKey === getUncheckedRowKey(reg) }"
                    :disabled="adjustingRecord"
                    :aria-expanded="editingAdjustKey === getUncheckedRowKey(reg)"
                    :aria-label="`为 ${reg.real_name || reg.student_name} 手动补录现场考勤`"
                    @click="openAdjustForUnchecked(reg)"
                  >
                    <Edit3 :size="12" aria-hidden="true" />
                    <span>补录 / 纠偏</span>
                  </button>
                </td>
              </tr>
              <tr v-if="editingAdjustKey === getUncheckedRowKey(reg)" class="adjust-inline-row">
                <td colspan="4">
                  <form class="adjust-inline-form" @submit.prevent="submitAdjustRecord">
                    <div class="adjust-form-head">
                      <strong class="adjust-target-name">
                        {{ adjustForm.studentName }}（{{ adjustForm.studentNo }}）· 现场手动点名补录
                      </strong>
                      <span class="adjust-hint">目标场次：{{ primarySession.session_title }}</span>
                    </div>
                    <div class="adjust-status-group" role="radiogroup" aria-label="选择目标考勤状态">
                      <button
                        v-for="opt in ADJUST_STATUS_OPTIONS"
                        :key="opt.value"
                        type="button"
                        role="radio"
                        class="adjust-status-chip"
                        :class="{ 'is-selected': adjustForm.attendance_status === opt.value }"
                        :aria-checked="adjustForm.attendance_status === opt.value"
                        :disabled="adjustingRecord"
                        @click="adjustForm.attendance_status = opt.value"
                      >
                        {{ opt.label }}
                      </button>
                    </div>
                    <div class="adjust-input-row">
                      <input
                        v-model="adjustForm.remark"
                        type="text"
                        maxlength="180"
                        autocomplete="off"
                        class="ed-input adjust-remark-input"
                        :disabled="adjustingRecord"
                        :aria-label="`${adjustForm.studentName} 现场手动补录原因`"
                        placeholder="请填写现场补录原因（至少 2 字，如：现场已核验到场，手机离线由班委代录）"
                        required
                      />
                      <div class="adjust-form-actions">
                        <button
                          type="button"
                          class="ed-btn ed-btn--outline ed-btn--sm"
                          :disabled="adjustingRecord"
                          @click="resetAdjustForm"
                        >
                          取消
                        </button>
                        <button
                          type="submit"
                          class="ed-btn ed-btn--accent ed-btn--sm"
                          :disabled="adjustingRecord || String(adjustForm.remark || '').trim().length < 2"
                          :aria-busy="adjustingRecord"
                        >
                          {{ adjustingRecord ? '正在提交…' : '确认提交' }}
                        </button>
                      </div>
                    </div>
                  </form>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </article>
  </section>
</template>

<style scoped>
.tab-pane {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
  max-width: 100%;
}

.drawer-status-badge {
  white-space: nowrap;
  flex-shrink: 0;
}

.drawer-table-scroll {
  max-height: 380px;
  overflow: auto;
  border: 1px solid var(--hairline);
}

.drawer-table-scroll--compact {
  max-height: 260px;
}

.detail-table {
  width: 100%;
  table-layout: fixed;
}

.col-att-no {
  width: 84px;
}

.col-att-name {
  width: 76px;
}

.col-att-status {
  width: 94px;
}

.col-att-time {
  width: 98px;
}

.col-att-pts {
  width: 42px;
}

.col-att-note {
  width: auto;
}

.col-att-op {
  width: 92px;
}

.col-unck-note {
  width: auto;
}

.detail-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 8px 6px;
  overflow: hidden;
  border-top: none;
  box-shadow: 0 1px 0 var(--border-brand-navy);
}

.detail-table tbody td {
  padding: 8px 6px;
  font-size: 13px;
  overflow: hidden;
}

.detail-table thead th:first-child,
.detail-table tbody td:first-child {
  padding-left: 10px;
}

.detail-table thead th:last-child,
.detail-table tbody td:last-child {
  padding-right: 10px;
}

.roster-cell-clip {
  display: block;
  max-width: 100%;
  min-width: 0;
}

.roster-time-text {
  font-size: 11.5px;
  letter-spacing: 0;
}

.roster-name-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.detail-card {
  padding: 16px 18px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.card-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
}

.card-heading {
  margin: 0;
  min-width: 0;
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.card-head-btn {
  white-space: nowrap;
  flex-shrink: 0;
}

.student-status-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.student-status-cell {
  padding: 12px 14px;
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.student-status-val {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  color: var(--ink-primary);
}

.leave-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
}

.leave-banner-note {
  min-width: 0;
  font-size: 12.5px;
  color: var(--brass);
  font-weight: 500;
}

.absent-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
}

.absent-banner-note {
  min-width: 0;
  font-size: 12.5px;
  color: var(--accent-ink);
  font-weight: 500;
}

.adjust-trigger-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 26px;
  padding: 3px 9px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  color: var(--tech-blue);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    border-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.adjust-trigger-btn:hover:not(:disabled),
.adjust-trigger-btn.is-active {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.adjust-trigger-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.ed-table tbody tr.is-editing-row td {
  background-color: var(--tech-blue-soft);
}

.ed-table tbody tr.adjust-inline-row td {
  padding: 0;
  background-color: var(--bg-canvas);
  overflow: visible;
}

.adjust-inline-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 14px;
  border-top: 2px solid var(--tech-blue);
  background-color: var(--bg-canvas);
}

.adjust-form-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.adjust-target-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
}

.adjust-hint {
  font-size: 12px;
  color: var(--ink-muted);
}

.adjust-status-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.adjust-status-chip {
  padding: 4px 11px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    border-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.adjust-status-chip:hover:not(:disabled) {
  border-color: var(--tech-blue);
  color: var(--tech-blue);
}

.adjust-status-chip.is-selected {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
}

.adjust-status-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.adjust-input-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.adjust-remark-input {
  flex: 1 1 240px;
  min-width: 0;
  height: 32px;
  font-size: 12.5px;
}

.adjust-form-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.manual-rollcall-card {
  border-top: 2px solid var(--brass);
}

.privacy-footnote {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-muted);
  padding-top: 2px;
}

.att-counter-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.att-counter-cell {
  padding: 12px 14px;
  background-color: var(--surface-card);
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  border-top: 2px solid var(--border-default);
}

.att-counter-cell.is-jade {
  border-top-color: var(--jade);
}

.att-counter-cell.is-tech {
  border-top-color: var(--tech-blue);
}

.att-counter-cell.is-brass {
  border-top-color: var(--brass);
}

.att-counter-cell.is-accent {
  border-top-color: var(--accent);
}

.att-counter-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.att-counter-val {
  font-family: var(--font-mono);
  font-size: 18px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--ink-primary);
}

.att-counter-cell.is-jade .att-counter-val {
  color: var(--jade);
}

.att-counter-cell.is-tech .att-counter-val {
  color: var(--tech-blue);
}

.att-counter-cell.is-brass .att-counter-val {
  color: var(--brass);
}

.att-counter-cell.is-accent .att-counter-val {
  color: var(--accent);
}

.session-strip {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.session-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  min-width: 0;
  padding: 10px 12px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
}

.session-left {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1 1 200px;
  min-width: 0;
}

.session-title {
  display: block;
  max-width: 100%;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.session-window {
  display: block;
  max-width: 100%;
}

.session-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
  white-space: nowrap;
}

.code-chip {
  padding: 2px 8px;
  background-color: var(--tech-blue);
  color: var(--ink-on-brand);
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
  flex-shrink: 0;
}

.name-main {
  display: block;
  max-width: 100%;
  font-weight: 600;
  color: var(--ink-primary);
}

.pos-sub {
  display: block;
  max-width: 100%;
  font-size: 11.5px;
  line-height: 1.25;
  color: var(--ink-muted);
}

.note-text {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.ed-table tbody tr.is-leave-row td {
  background-color: var(--brass-soft);
}

.ed-table tbody tr.is-absent-row td {
  background-color: var(--accent-soft);
}

.leave-note-pill {
  display: block;
  max-width: 100%;
  padding: 2px 7px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--brass);
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
}

@media (max-width: 620px) {
  .detail-table--attendance {
    min-width: 640px;
  }

  .detail-table--unchecked {
    min-width: 480px;
  }
}

@media (max-width: 560px) {
  .student-status-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .att-counter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
