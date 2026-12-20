<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { Search, X, ChevronDown, ChevronUp, ArrowRight, ShieldCheck } from 'lucide-vue-next'
import { clampNumber, formatMentorLabel } from '../../utils/format'
import './workbench-shared.css'

const props = defineProps({
  students: { type: Array, default: () => [] },
  myStudentId: { type: [Number, String], default: null },
  myAccountNo: { type: String, default: '' },
  unpaidBatchInfo: { type: Object, default: () => ({}) },
  userRole: { type: String, default: 'COMMITTEE' },
  currentTeacherName: { type: String, default: '' },
})

const emit = defineEmits(['select-student'])

const DEFAULT_VISIBLE_COUNT = 10

const searchQuery = ref('')
const filterMode = ref('all')
const sortMode = ref('student_no')
const isExpanded = ref(false)
const searchInputRef = ref(null)

const isTeacherView = computed(
  () => String(props.userRole || '').trim().toUpperCase() === 'TEACHER',
)

const toNum = (val, fallback = 0) => {
  const n = Number(val)
  return Number.isFinite(n) ? n : fallback
}

const normalizedMyId = computed(() =>
  props.myStudentId != null && props.myStudentId !== '' ? String(props.myStudentId).trim() : '',
)

const normalizedMyNo = computed(() => String(props.myAccountNo || '').trim().toLowerCase())

function cleanPersonName(raw) {
  return String(raw || '')
    .trim()
    .replace(/(教授|副教授|助理教授|讲师|老师|研究员)$/u, '')
    .trim()
}

const cleanTeacherName = computed(() => cleanPersonName(props.currentTeacherName))

const normalizedStudents = computed(() => {
  const raw = Array.isArray(props.students) ? props.students : []
  if (!raw.length) return []

  const maxSessionRef = Math.max(
    ...raw.map((r) =>
      Math.max(toNum(r.attended_session_count, 0), toNum(r.registered_activity_count, 0)),
    ),
    1,
  )

  return raw.map((row, idx) => {
    const studentId = row.student_id ?? row.id ?? idx + 1
    const studentNo = String(row.student_no || '').trim()
    const realName = String(row.real_name || row.name || '—').trim()
    const rawPos = String(row.position_name || '').trim()
    const isCommittee = Boolean(rawPos && rawPos !== '班级成员')
    const dutyLabel = isCommittee ? rawPos : '班级成员'
    const dormRoom = String(row.dorm_room || '').trim() || '—'
    const mentorName = String(row.mentor_name || '').trim()
    const mentorDisplay = formatMentorLabel(mentorName)
    const mentorRemark = String(row.mentor_remark || '').trim()
    const mentorRemarkShort = !mentorRemark ? '' : mentorRemark.length <= 8 ? mentorRemark : '已换导师'

    const isMyMentee = Boolean(
      row.is_my_mentee === true ||
        Number(row.is_my_mentee) === 1 ||
        (isTeacherView.value &&
          cleanTeacherName.value &&
          mentorName &&
          cleanPersonName(mentorName) === cleanTeacherName.value),
    )

    const attended = toNum(row.attended_session_count, 0)
    const registered = toNum(row.registered_activity_count, 0)
    const attendBarPct =
      attended > 0 ? Math.round(clampNumber((attended / maxSessionRef) * 100, 12, 100, 12)) : 0

    const noticeRead = toNum(row.mandatory_notice_read, 0)
    const noticeTotal = toNum(row.mandatory_notice_total, 0)
    const confirmPct = toNum(
      row.notice_confirm_rate_pct,
      noticeTotal > 0 ? (noticeRead / noticeTotal) * 100 : 100,
    )
    const isAllNoticesRead = noticeTotal === 0 || noticeRead >= noticeTotal || confirmPct >= 99.9

    const unpaidCount = toNum(row.unpaid_fee_count, 0)
    const isFeePaid = row.fee_paid !== false && unpaidCount === 0

    const honorCount = isTeacherView.value ? toNum(row.honor_count, 0) : 0
    const leaveCount = isTeacherView.value ? toNum(row.leave_count, 0) : null
    const pendingLeaveCount = isTeacherView.value ? toNum(row.pending_leave_count, 0) : null
    const votesCast = isTeacherView.value ? toNum(row.poll_votes_cast, 0) : null

    const matchById = Boolean(normalizedMyId.value && String(studentId) === normalizedMyId.value)
    const matchByNo = Boolean(
      normalizedMyNo.value &&
        (studentNo.toLowerCase() === normalizedMyNo.value ||
          String(studentId).toLowerCase() === normalizedMyNo.value),
    )

    return {
      ...row,
      rowKey: `${studentId}-${studentNo || idx}`,
      student_id: studentId,
      student_no: studentNo,
      real_name: realName,
      position_name: isCommittee ? rawPos : '',
      dutyLabel,
      isCommittee,
      isMe: matchById || matchByNo,
      dorm_room: dormRoom,
      mentor_name: mentorName,
      mentorDisplay,
      mentorRemark,
      mentorRemarkShort,
      isMyMentee,
      attended_session_count: attended,
      registered_activity_count: registered,
      attendBarPct,
      mandatory_notice_read: noticeRead,
      mandatory_notice_total: noticeTotal,
      isAllNoticesRead,
      isFeePaid,
      unpaid_fee_count: unpaidCount,
      honor_count: honorCount,
      leave_count: leaveCount,
      pending_leave_count: pendingLeaveCount,
      poll_votes_cast: votesCast,
      searchHaystack: `${realName} ${studentNo} ${mentorDisplay} ${mentorRemark} ${dormRoom} ${dutyLabel}`.toLowerCase(),
    }
  })
})

const totalHeadcount = computed(() => normalizedStudents.value.length)
const myMenteeCount = computed(() => normalizedStudents.value.filter((s) => s.isMyMentee).length)
const committeeCount = computed(() => normalizedStudents.value.filter((s) => s.isCommittee).length)
const unreadNoticeCount = computed(
  () => normalizedStudents.value.filter((s) => !s.isAllNoticesRead).length,
)
const unpaidFeeStudentCount = computed(
  () => normalizedStudents.value.filter((s) => !s.isFeePaid).length,
)
const paidFeeStudentCount = computed(() => totalHeadcount.value - unpaidFeeStudentCount.value)
const allNoticeReadStudentCount = computed(() => totalHeadcount.value - unreadNoticeCount.value)

const isFiltering = computed(
  () => Boolean(searchQuery.value.trim()) || filterMode.value !== 'all',
)

const filteredAndSortedStudents = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  const filtered = normalizedStudents.value.filter((item) => {
    if (filterMode.value === 'my_mentees' && !item.isMyMentee) return false
    if (filterMode.value === 'committee' && !item.isCommittee) return false
    if (filterMode.value === 'unread_notice' && item.isAllNoticesRead) return false
    if (filterMode.value === 'unpaid_fee' && item.isFeePaid) return false
    if (q && !item.searchHaystack.includes(q)) return false
    return true
  })

  if (sortMode.value === 'attended') {
    return [...filtered].sort(
      (a, b) =>
        b.attended_session_count - a.attended_session_count ||
        b.registered_activity_count - a.registered_activity_count ||
        a.student_no.localeCompare(b.student_no, 'en', { numeric: true }),
    )
  }

  return [...filtered].sort((a, b) =>
    a.student_no.localeCompare(b.student_no, 'en', { numeric: true }),
  )
})

const visibleStudents = computed(() => {
  const list = filteredAndSortedStudents.value
  return isFiltering.value || isExpanded.value ? list : list.slice(0, DEFAULT_VISIBLE_COUNT)
})

const canToggleExpand = computed(
  () => !isFiltering.value && filteredAndSortedStudents.value.length > DEFAULT_VISIBLE_COUNT,
)

function handleSelectStudent(student) {
  if (student) emit('select-student', student)
}

function resetFilters() {
  searchQuery.value = ''
  filterMode.value = 'all'
}

function focusMenteesFilter() {
  if (isTeacherView.value) filterMode.value = 'my_mentees'
}

function handleGlobalKeydown(e) {
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return
  const target = e.target
  if (
    target instanceof HTMLElement &&
    (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable)
  ) {
    return
  }
  if (typeof document !== 'undefined' && document.querySelector('[role="dialog"]')) return
  if (searchInputRef.value) {
    e.preventDefault()
    searchInputRef.value.focus()
  }
}

defineExpose({ focusMenteesFilter })

onMounted(() => {
  if (typeof window !== 'undefined') window.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') window.removeEventListener('keydown', handleGlobalKeydown)
})
</script>

<template>
  <section
    id="student-records-panel"
    class="wb-panel is-navy"
    aria-label="全班学生事务记录台账"
  >
    <header class="rp-toolbar">
      <div class="rp-toolbar-left">
        <h2 class="rp-toolbar-title tabular-nums">
          全班学生事务记录台账 · 共 {{ totalHeadcount }} 名同学
        </h2>
        <span class="wb-chip is-navy">
          <ShieldCheck :size="13" aria-hidden="true" />
          <span>{{ isTeacherView ? '指导教师台账' : '班委台账' }}</span>
        </span>
      </div>

      <div class="rp-controls">
        <div class="search-wrap rp-search-box">
          <Search :size="15" class="search-icon" aria-hidden="true" />
          <input
            ref="searchInputRef"
            v-model="searchQuery"
            type="text"
            class="ed-input search-input rp-search-input"
            placeholder="搜姓名、学号、导师、职务或宿舍…"
            aria-label="按姓名、学号、指导导师、职务或宿舍搜索同学"
            autocomplete="off"
          />
          <kbd v-if="!searchQuery" class="rp-search-kbd" title="按 / 键快速聚焦搜索" aria-hidden="true">/</kbd>
          <button
            v-if="searchQuery"
            type="button"
            class="rp-clear-btn"
            aria-label="清空搜索词"
            @click="searchQuery = ''"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </div>

        <div class="wb-seg-group" role="group" aria-label="快速筛选名单">
          <button
            type="button"
            class="wb-seg-btn rp-seg-btn"
            :class="{ 'is-active': filterMode === 'all' }"
            :aria-pressed="filterMode === 'all'"
            @click="filterMode = 'all'"
          >
            <span>全部</span>
            <span class="rp-seg-cnt tabular-nums">{{ totalHeadcount }}</span>
          </button>
          <button
            v-if="isTeacherView"
            type="button"
            class="wb-seg-btn rp-seg-btn"
            :class="{ 'is-active': filterMode === 'my_mentees' }"
            :aria-pressed="filterMode === 'my_mentees'"
            @click="filterMode = 'my_mentees'"
          >
            <span>我指导的学生</span>
            <span class="rp-seg-cnt tabular-nums">{{ myMenteeCount }}</span>
          </button>
          <button
            type="button"
            class="wb-seg-btn rp-seg-btn"
            :class="{ 'is-active': filterMode === 'committee' }"
            :aria-pressed="filterMode === 'committee'"
            @click="filterMode = 'committee'"
          >
            <span>班委成员</span>
            <span class="rp-seg-cnt tabular-nums">{{ committeeCount }}</span>
          </button>
          <button
            type="button"
            class="wb-seg-btn rp-seg-btn"
            :class="{ 'is-active': filterMode === 'unread_notice' }"
            :aria-pressed="filterMode === 'unread_notice'"
            @click="filterMode = 'unread_notice'"
          >
            <span>通知待确认</span>
            <span
              class="rp-seg-cnt tabular-nums"
              :class="{ 'is-wine': unreadNoticeCount > 0 }"
            >
              {{ unreadNoticeCount }}
            </span>
          </button>
          <button
            v-if="unpaidFeeStudentCount > 0"
            type="button"
            class="wb-seg-btn rp-seg-btn"
            :class="{ 'is-active': filterMode === 'unpaid_fee' }"
            :aria-pressed="filterMode === 'unpaid_fee'"
            @click="filterMode = 'unpaid_fee'"
          >
            <span>班费待缴</span>
            <span class="rp-seg-cnt is-brass tabular-nums">{{ unpaidFeeStudentCount }}</span>
          </button>
        </div>

        <div class="wb-seg-group" role="group" aria-label="排序方式">
          <button
            type="button"
            class="wb-seg-btn"
            :class="{ 'is-active': sortMode === 'student_no' }"
            :aria-pressed="sortMode === 'student_no'"
            @click="sortMode = 'student_no'"
          >
            按学号
          </button>
          <button
            type="button"
            class="wb-seg-btn"
            :class="{ 'is-active': sortMode === 'attended' }"
            :aria-pressed="sortMode === 'attended'"
            @click="sortMode = 'attended'"
          >
            按实到场次
          </button>
        </div>
      </div>
    </header>

    <div class="ed-table-wrap rp-table-wrap">
      <table class="ed-table rp-table">
        <thead>
          <tr>
            <th scope="col" class="col-identity">姓名 / 学号</th>
            <th scope="col" class="col-mentor">指导导师</th>
            <th scope="col" class="col-attend">活动出勤</th>
            <th scope="col" class="col-affairs">通知 / 班费</th>
            <th v-if="isTeacherView" scope="col" class="col-governance">请假 / 评优</th>
            <th scope="col" class="col-action">个人档案</th>
          </tr>
        </thead>

        <tbody v-if="visibleStudents.length > 0">
          <tr
            v-for="stu in visibleStudents"
            :key="stu.rowKey"
            class="rp-row"
            :class="{ 'is-me': stu.isMe, 'is-mentee': isTeacherView && stu.isMyMentee }"
            tabindex="0"
            :aria-label="`${stu.real_name}，学号 ${stu.student_no}，指导导师 ${stu.mentorDisplay}，${stu.dutyLabel}，按回车查看个人档案`"
            @click="handleSelectStudent(stu)"
            @keydown.enter.prevent="handleSelectStudent(stu)"
            @keydown.space.prevent="handleSelectStudent(stu)"
          >
            <td class="col-identity">
              <div class="stu-identity">
                <div class="stu-name-line">
                  <strong class="stu-name" :title="stu.real_name">{{ stu.real_name }}</strong>
                  <span v-if="stu.isMe" class="stu-me-badge">我</span>
                  <span
                    v-if="stu.isCommittee"
                    class="wb-badge is-navy rp-badge stu-duty-badge"
                    :title="stu.position_name"
                  >
                    {{ stu.position_name }}
                  </span>
                </div>
                <div class="stu-sub-line">
                  <span class="stu-no mono-meta tabular-nums" translate="no">{{ stu.student_no }}</span>
                  <template v-if="stu.dorm_room && stu.dorm_room !== '—'">
                    <span class="stu-sub-sep" aria-hidden="true">·</span>
                    <span class="stu-dorm tabular-nums" :title="`宿舍 ${stu.dorm_room}`">
                      {{ stu.dorm_room }}
                    </span>
                  </template>
                </div>
              </div>
            </td>

            <td class="col-mentor">
              <div class="mentor-cell">
                <span
                  class="mentor-name"
                  :class="{ 'is-unassigned': !stu.mentor_name }"
                  :title="stu.mentorDisplay"
                >
                  {{ stu.mentorDisplay }}
                </span>
                <div
                  v-if="(isTeacherView && stu.isMyMentee) || stu.mentorRemark"
                  class="mentor-tags"
                >
                  <span v-if="isTeacherView && stu.isMyMentee" class="wb-badge is-jade rp-badge">
                    指导学生
                  </span>
                  <span
                    v-if="stu.mentorRemark"
                    class="wb-badge is-brass rp-badge"
                    :title="stu.mentorRemark"
                  >
                    {{ stu.mentorRemarkShort }}
                  </span>
                </div>
              </div>
            </td>

            <td class="col-attend">
              <div class="attend-cell">
                <span class="attend-text tabular-nums">
                  实到 <strong>{{ stu.attended_session_count }}</strong> / 报名 {{ stu.registered_activity_count }} 场
                </span>
                <div class="wb-progress-track rp-progress-track" aria-hidden="true">
                  <div class="wb-progress-fill rp-progress-fill" :style="{ width: `${stu.attendBarPct}%` }" />
                </div>
              </div>
            </td>

            <td class="col-affairs">
              <div class="rp-stack-cell">
                <div class="affairs-line">
                  <span class="affairs-k">通知</span>
                  <span class="notice-count tabular-nums">
                    {{ stu.mandatory_notice_read }}/{{ stu.mandatory_notice_total }}
                  </span>
                  <span
                    class="wb-badge rp-badge"
                    :class="stu.isAllNoticesRead ? 'is-jade' : 'is-wine'"
                  >
                    {{ stu.isAllNoticesRead ? '已读齐' : '待确认' }}
                  </span>
                </div>
                <div class="affairs-line">
                  <span class="affairs-k">班费</span>
                  <span v-if="stu.isFeePaid" class="wb-badge is-jade rp-badge">已缴清</span>
                  <span v-else class="wb-badge is-brass rp-badge tabular-nums">
                    待缴 {{ stu.unpaid_fee_count || 1 }} 批
                  </span>
                </div>
              </div>
            </td>

            <td v-if="isTeacherView" class="col-governance">
              <div class="rp-stack-cell">
                <div class="affairs-line">
                  <span class="affairs-k">请假</span>
                  <span v-if="stu.pending_leave_count > 0" class="wb-badge is-wine rp-badge tabular-nums">
                    待批 {{ stu.pending_leave_count }} 单
                  </span>
                  <span v-else-if="stu.leave_count > 0" class="sub-record tabular-nums">
                    累计 {{ stu.leave_count }} 次
                  </span>
                  <span v-else class="stu-member-text">无请假</span>
                </div>
                <div class="affairs-line">
                  <span class="affairs-k">评优</span>
                  <span class="vote-count tabular-nums">已投 {{ stu.poll_votes_cast }} 票</span>
                  <span v-if="stu.honor_count > 0" class="honor-tag tabular-nums">
                    · 荣誉 {{ stu.honor_count }}
                  </span>
                </div>
              </div>
            </td>

            <td class="col-action">
              <button
                type="button"
                class="dossier-btn"
                :aria-label="`查看 ${stu.real_name} 的个人档案`"
                @click.stop="handleSelectStudent(stu)"
              >
                <span>查看档案</span>
                <ArrowRight :size="14" class="dossier-arrow" aria-hidden="true" />
              </button>
            </td>
          </tr>
        </tbody>

        <tbody v-else>
          <tr>
            <td :colspan="isTeacherView ? 6 : 5" class="rp-empty-cell">
              <div class="rp-empty-wrap">
                <span v-if="filterMode === 'my_mentees' && myMenteeCount === 0">
                  当前年级名册中暂无分配在您名下的指导学生，可点击「全部」查看全班台账或在顶部切换年级
                </span>
                <span v-else>未找到符合当前筛选条件的同学记录</span>
                <button
                  v-if="isFiltering"
                  type="button"
                  class="ed-btn ed-btn--outline ed-btn--sm"
                  @click="resetFilters"
                >
                  查看全班同学
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <footer class="wb-panel-foot">
      <div class="rp-summary tabular-nums">
        <span class="rp-stat-item">
          <span>展示</span>
          <strong class="rp-stat-num">{{ visibleStudents.length }}</strong>
          <span class="rp-stat-slash" aria-hidden="true">/</span>
          <strong class="rp-stat-num is-muted">{{ filteredAndSortedStudents.length }}</strong>
          <span>人</span>
        </span>
        <span class="wb-sep" aria-hidden="true">·</span>
        <span class="rp-stat-item">
          <span>通知已读齐</span>
          <strong class="rp-stat-num is-jade">{{ allNoticeReadStudentCount }}</strong>
          <span>人</span>
        </span>
        <span class="wb-sep" aria-hidden="true">·</span>
        <span class="rp-stat-item">
          <span>班费已缴清</span>
          <strong class="rp-stat-num is-navy">{{ paidFeeStudentCount }}</strong>
          <span>人</span>
        </span>
      </div>

      <button
        v-if="canToggleExpand"
        type="button"
        class="rp-expand-btn"
        :aria-expanded="isExpanded"
        @click="isExpanded = !isExpanded"
      >
        <template v-if="!isExpanded">
          <span>展开全部 {{ filteredAndSortedStudents.length }} 名同学</span>
          <ChevronDown :size="15" aria-hidden="true" />
        </template>
        <template v-else>
          <span>收起名单（前 {{ DEFAULT_VISIBLE_COUNT }} 名）</span>
          <ChevronUp :size="15" aria-hidden="true" />
        </template>
      </button>
    </footer>
  </section>
</template>

<style scoped>
.rp-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px 20px;
  padding: 18px 22px;
  background: linear-gradient(180deg, var(--surface-card) 0%, rgba(246, 247, 248, 0.72) 100%);
  box-shadow: var(--shadow-inset-top);
  border-bottom: 1px solid var(--border-default);
}

.rp-toolbar-left,
.rp-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 12px;
  min-width: 0;
}

.rp-toolbar-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink-primary);
}

.rp-search-box {
  width: 242px;
  max-width: 100%;
}

.rp-search-input {
  width: 100%;
  height: 36px;
  padding-right: 30px;
  background-color: var(--bg-canvas);
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    box-shadow 160ms var(--ease-editorial);
}

.rp-search-input:focus {
  background-color: var(--surface-card);
  border-color: var(--tech-blue);
  box-shadow: var(--focus-ring-navy);
}

.rp-seg-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.rp-seg-cnt {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 17px;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1;
  background-color: rgba(20, 28, 38, 0.07);
  color: var(--ink-secondary);
  transition:
    background-color 150ms var(--ease-editorial),
    color 150ms var(--ease-editorial);
}

.rp-seg-cnt.is-wine {
  background-color: var(--accent-soft);
  color: var(--accent);
}

.rp-seg-cnt.is-brass {
  background-color: var(--brass-soft);
  color: var(--brass);
}

.wb-seg-btn.is-active .rp-seg-cnt {
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
}

.wb-seg-btn.is-active .rp-seg-cnt.is-wine {
  background-color: var(--accent);
  color: var(--ink-on-brand);
}

.wb-seg-btn.is-active .rp-seg-cnt.is-brass {
  background-color: var(--brass);
  color: var(--ink-on-brand);
}

.rp-search-kbd {
  position: absolute;
  right: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  pointer-events: none;
}

.rp-clear-btn {
  position: absolute;
  right: 6px;
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-muted);
  cursor: pointer;
  transition: color 140ms var(--ease-editorial);
}

.rp-clear-btn:hover { color: var(--accent); }

.rp-table-wrap {
  max-height: min(72vh, 720px);
  overflow: auto;
}

.rp-table {
  width: 100%;
}

.rp-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 11px 14px;
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
  color: var(--ink-primary);
  font-weight: 700;
  letter-spacing: 0.03em;
  border-top: none;
  border-bottom: 1px solid var(--border-brand-navy);
  box-shadow:
    inset 0 1px 0 var(--border-luminous),
    inset 0 -1px 0 var(--border-brand-navy),
    0 2px 6px -2px rgba(20, 28, 38, 0.06);
  white-space: nowrap;
}

.rp-table tbody td {
  padding: 11px 14px;
  font-size: 13.5px;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.rp-row { cursor: pointer; }
.rp-row.is-mentee td { background-color: var(--jade-soft); }
.rp-row.is-me td { background-color: var(--accent-soft); }
.rp-row:focus-visible { outline: none; }

.rp-row:hover td {
  background-color: rgba(238, 242, 247, 0.78);
  border-bottom-color: var(--border-brand-navy);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
}

.rp-row.is-mentee:hover td {
  background-color: rgba(31, 106, 88, 0.09);
  border-bottom-color: var(--jade-border);
}

.rp-row.is-me:hover td {
  background-color: var(--accent-soft-hover);
  border-bottom-color: var(--accent-border);
}

.rp-row:focus-visible td {
  background-color: var(--tech-blue-soft);
  box-shadow: inset 0 1px 0 var(--tech-blue), inset 0 -1px 0 var(--tech-blue);
}

.stu-identity {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.stu-name-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 6px;
}

.stu-name {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 160ms var(--ease-editorial);
}

.rp-row:hover .stu-name {
  color: var(--tech-blue);
}

.rp-row.is-me:hover .stu-name {
  color: var(--accent);
}

.stu-me-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 18px;
  padding: 0 5px;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  background-color: var(--accent);
  color: var(--ink-on-brand);
  white-space: nowrap;
  flex-shrink: 0;
}

.stu-sub-line {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  white-space: nowrap;
}

.stu-no {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.stu-sub-sep {
  font-size: 11px;
  color: var(--ink-muted);
  opacity: 0.6;
  flex-shrink: 0;
}

.stu-dorm {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.mentor-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
}

.mentor-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
}

.mentor-name.is-unassigned {
  font-weight: 500;
  color: var(--ink-muted);
}

.mentor-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}

.rp-badge {
  height: 20px;
  padding: 0 6px;
  font-size: 11px;
  white-space: nowrap;
}

.stu-duty-badge {
  max-width: 112px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.attend-cell {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 126px;
  max-width: 184px;
}

.attend-text {
  font-size: 13px;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.attend-text strong {
  font-weight: 700;
  color: var(--tech-blue);
}

@keyframes rpBarGrow {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

.rp-progress-track {
  height: 5px;
  background-color: var(--bg-muted);
  box-shadow: inset 0 1px 1px rgba(20, 28, 38, 0.08);
}

.rp-progress-fill {
  background: linear-gradient(90deg, var(--tech-blue) 0%, var(--tech-blue-bright) 100%);
  transform-origin: left center;
  animation: rpBarGrow 460ms var(--ease-out-expo) both;
  transition:
    width 360ms var(--ease-out-expo),
    filter 180ms var(--ease-editorial);
}

.rp-row:hover .rp-progress-fill {
  filter: brightness(1.1) saturate(1.12);
}

.rp-stack-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
}

.affairs-line {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}

.affairs-k {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.notice-count {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.sub-record {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.stu-member-text {
  font-size: 12.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.vote-count {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
}

.honor-tag {
  font-size: 12px;
  font-weight: 700;
  color: var(--brass);
  white-space: nowrap;
}

.col-action {
  text-align: right;
  white-space: nowrap;
}

.dossier-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--tech-blue-border);
  background-color: var(--tech-blue-soft);
  color: var(--tech-blue);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 170ms var(--ease-editorial),
    border-color 170ms var(--ease-editorial),
    color 170ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.rp-row:hover .dossier-btn {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), 0 3px 8px -2px rgba(24, 47, 83, 0.28);
  transform: translate3d(0, -1px, 0);
}

.rp-row:hover .dossier-btn:hover,
.dossier-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), 0 4px 12px -2px rgba(122, 12, 53, 0.30);
  transform: translate3d(0, -1.5px, 0);
}

.dossier-btn:active {
  transform: translate3d(0, 0, 0) scale(0.98);
  box-shadow: var(--shadow-inset-press);
}

.dossier-arrow {
  flex-shrink: 0;
  transition: transform 180ms var(--ease-editorial);
}

.rp-row:hover .dossier-arrow {
  transform: translate3d(2.5px, 0, 0);
}

.dossier-btn:hover .dossier-arrow {
  transform: translate3d(3.5px, 0, 0);
}

.rp-empty-cell {
  padding: 36px 20px;
  text-align: center;
}

.rp-empty-wrap {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: var(--ink-secondary);
  font-size: 14px;
}

.rp-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-weight: 600;
}

.rp-stat-item {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  white-space: nowrap;
}

.rp-stat-num {
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink-primary);
}

.rp-stat-num.is-muted {
  font-weight: 600;
  color: var(--ink-secondary);
}

.rp-stat-num.is-jade {
  color: var(--jade);
}

.rp-stat-num.is-navy {
  color: var(--tech-blue);
}

.rp-stat-slash {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}

.rp-expand-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 13px;
  background-color: var(--surface-card);
  color: var(--tech-blue);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    box-shadow 170ms var(--ease-editorial),
    transform 170ms var(--ease-editorial);
}

.rp-expand-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--tech-blue);
  color: var(--ink-on-brand);
  box-shadow: var(--shadow-inset-brand), 0 3px 8px -2px rgba(24, 47, 83, 0.24);
  transform: translate3d(0, -1px, 0);
}

@media (max-width: 1360px) {
  .rp-toolbar {
    padding: 15px 18px;
    gap: 12px 16px;
  }

  .rp-table thead th {
    padding: 10px 10px;
    font-size: 12px;
  }

  .rp-table tbody td {
    padding: 10px 10px;
    font-size: 13px;
  }

  .attend-cell {
    min-width: 120px;
    max-width: 160px;
  }

  .dossier-btn {
    height: 28px;
    padding: 0 9px;
    font-size: 12px;
    gap: 4px;
  }
}

@media (max-width: 1160px) {
  .rp-toolbar {
    padding: 14px 16px;
  }

  .rp-search-box {
    width: 214px;
  }

  .rp-table thead th {
    padding: 9px 8px;
    font-size: 11.5px;
  }

  .rp-table tbody td {
    padding: 9px 8px;
    font-size: 12.5px;
  }

  .stu-name {
    font-size: 13.5px;
  }

  .stu-no,
  .stu-dorm {
    font-size: 11.5px;
  }

  .mentor-name {
    font-size: 13px;
  }

  .attend-cell {
    min-width: 114px;
    max-width: 146px;
    gap: 5px;
  }

  .attend-text {
    font-size: 12px;
  }

  .affairs-k {
    font-size: 11px;
  }

  .notice-count,
  .sub-record,
  .stu-member-text,
  .vote-count {
    font-size: 12px;
  }

  .honor-tag {
    font-size: 11.5px;
  }

  .dossier-btn {
    height: 27px;
    padding: 0 8px;
    font-size: 11.5px;
  }
}

@media (max-width: 960px) {
  .rp-toolbar { padding: 14px 16px; }
  .rp-search-box { width: 100%; }
}

@media (prefers-reduced-motion: reduce) {
  .rp-search-input,
  .rp-seg-cnt,
  .rp-clear-btn,
  .rp-table tbody td,
  .stu-name,
  .rp-progress-fill,
  .dossier-btn,
  .dossier-arrow,
  .rp-expand-btn {
    transition: none;
  }

  .rp-progress-fill {
    animation: none;
  }

  .rp-row:hover .dossier-btn,
  .rp-row:hover .dossier-btn:hover,
  .dossier-btn:hover,
  .dossier-btn:active,
  .rp-row:hover .dossier-arrow,
  .dossier-btn:hover .dossier-arrow,
  .rp-expand-btn:hover {
    transform: none;
  }
}
</style>
