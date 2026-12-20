<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import api, { authState, isAuthenticated, setActiveClassContext } from '../api/client'
import { useRoleRefresh, prefersReducedMotion } from '../composables/useMotion'
import { useCurrentUser } from '../composables/useCurrentUser'
import { extractErrorMessage } from '../utils/format'
import StudentWorkbench from '../components/dashboard/StudentWorkbench.vue'
import CommitteeWorkbench from '../components/dashboard/CommitteeWorkbench.vue'
import TeacherWorkbench from '../components/dashboard/TeacherWorkbench.vue'
import ClassScheduleCalendarPanel from '../components/dashboard/ClassScheduleCalendarPanel.vue'
import StudentAffairsRecordPanel from '../components/dashboard/StudentAffairsRecordPanel.vue'
import StudentDossierDrawer from '../components/chronicle/StudentDossierDrawer.vue'

const props = defineProps({
  currentUser: { type: Object, default: null },
  workspace: { type: Object, default: null },
})

const emit = defineEmits(['navigate', 'refresh-user'])

const {
  resolvedUser,
  userRole,
  isStudent,
  isCommittee,
  myStudentId,
  myAccountNo,
  myDisplayName,
} = useCurrentUser(() => props.currentUser)

const loading = ref(true)
const switchingGrade = ref(false)
const errorMsg = ref('')
const overview = ref(null)
const localMe = ref(null)
const dossierOpen = ref(false)
const activeDossierStudentId = ref(null)
const activeDossierSeed = ref(null)
const rosterPanelRef = ref(null)

let requestSeq = 0
let cmdPrefillTimer = null
let switchingGradeTimer = null

const ov = computed(() => overview.value || {})
const cohortList = computed(
  () => ov.value.cohort_engagement_matrix || ov.value.engagement_leaderboard || [],
)
const meContext = computed(() => props.workspace || localMe.value || {})

const canViewClassAffairsTable = computed(
  () => userRole.value === 'COMMITTEE' || userRole.value === 'TEACHER',
)

const activeClassId = computed(() =>
  Number(
    authState.activeClassId ||
      ov.value.class_info?.class_id ||
      meContext.value?.class_info?.class_id ||
      1,
  ),
)

const unpaidBatchInfo = computed(() => ({
  count: Number(meContext.value.unpaid_fee_batch_count ?? 0),
  totalAmount: Number(meContext.value.unpaid_fee_total_amount ?? 0),
}))

const myOwnCohortRecord = computed(() => {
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

const myResolvedStudentId = computed(
  () => Number(myStudentId.value || myOwnCohortRecord.value?.student_id || 0) || null,
)

function navigateTo(targetKey) {
  if (!targetKey) return
  emit('navigate', targetKey === 'leave' ? 'leaves' : targetKey)
}

function openSearchPalette(prefillText = '') {
  if (typeof window === 'undefined') return
  const trimmed = typeof prefillText === 'string' ? prefillText.trim() : ''

  window.dispatchEvent(
    new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true, cancelable: true }),
  )

  if (trimmed && typeof document !== 'undefined') {
    if (cmdPrefillTimer) clearTimeout(cmdPrefillTimer)
    cmdPrefillTimer = setTimeout(() => {
      const cmdInput = document.querySelector('.cmd-input')
      if (cmdInput instanceof HTMLInputElement) {
        cmdInput.value = trimmed
        cmdInput.dispatchEvent(new Event('input', { bubbles: true }))
        cmdInput.focus({ preventScroll: true })
      }
      cmdPrefillTimer = null
    }, 55)
  }
}

function handleSwitchGrade(target) {
  const rawId = target && typeof target === 'object' ? (target.class_id ?? target.id) : target
  const cid = Number(rawId)
  if (!Number.isFinite(cid) || cid <= 0) return
  if (cid === Number(authState.activeClassId) && !switchingGrade.value) return
  switchingGrade.value = true
  if (switchingGradeTimer) {
    clearTimeout(switchingGradeTimer)
    switchingGradeTimer = null
  }
  setActiveClassContext(cid)
  emit('refresh-user')
  switchingGradeTimer = setTimeout(() => {
    if (!loading.value) switchingGrade.value = false
    switchingGradeTimer = null
  }, 240)
}

function scrollToSectionById(elementId) {
  if (typeof document === 'undefined') return
  document.getElementById(elementId)?.scrollIntoView({
    behavior: prefersReducedMotion() ? 'auto' : 'smooth',
    block: 'start',
  })
}

function handleFilterMentees() {
  rosterPanelRef.value?.focusMenteesFilter?.()
  scrollToSectionById(canViewClassAffairsTable.value ? 'student-records-panel' : 'my-personal-affairs-panel')
}

function findCohortStudent(target) {
  const isObj = target && typeof target === 'object'
  const id = isObj ? (target.student_id ?? target.id) : target
  const no = isObj ? String(target.student_no || '').trim() : ''
  const list = cohortList.value
  return (
    (id != null && id !== '' && list.find((s) => String(s.student_id ?? s.id) === String(id))) ||
    (no && list.find((s) => String(s.student_no || '').trim() === no)) ||
    (isObj ? target : null)
  )
}

function applyDossierTarget(target, open) {
  const seed = findCohortStudent(target)
  const rawId =
    seed?.student_id ??
    (target && typeof target === 'object' ? (target.student_id ?? target.id) : target)
  const numId = Number(rawId)
  if (!Number.isFinite(numId) || numId <= 0) return

  if (!canViewClassAffairsTable.value) {
    const allowedId = myResolvedStudentId.value
    if (!allowedId || numId !== Number(allowedId)) return
  }

  activeDossierStudentId.value = numId
  activeDossierSeed.value = seed
  if (open) dossierOpen.value = true
}

function openStudentDossier(student) {
  applyDossierTarget(student, true)
}

function openMyPersonalDossier() {
  const target = myOwnCohortRecord.value || myResolvedStudentId.value
  const resolvedId = Number(
    target && typeof target === 'object' ? (target.student_id ?? target.id) : target,
  )
  if (!Number.isFinite(resolvedId) || resolvedId <= 0) {
    navigateTo('chronicle')
    return
  }
  applyDossierTarget(target, true)
}

function handleOpenMenteeDossier(payload) {
  if (!canViewClassAffairsTable.value) return
  const isObj = payload && typeof payload === 'object'
  const rawStudentId = isObj ? (payload.studentId ?? payload.student_id ?? payload.id) : payload
  const sid = Number(rawStudentId)
  if (!Number.isFinite(sid) || sid <= 0) return

  const cid = Number(isObj ? (payload.classId ?? payload.class_id) : null)
  if (Number.isFinite(cid) && cid > 0 && cid !== activeClassId.value) {
    handleSwitchGrade(cid)
  }

  applyDossierTarget(isObj ? { ...payload, student_id: sid } : sid, true)
}

function handleSwitchDossierStudent(target) {
  if (!canViewClassAffairsTable.value) return
  applyDossierTarget(target, false)
}

function handleDossierNavigate(target) {
  dossierOpen.value = false
  if (target) navigateTo(target)
}

async function fetchOverview() {
  if (!isAuthenticated()) {
    loading.value = false
    switchingGrade.value = false
    return
  }
  const seq = ++requestSeq
  loading.value = true
  errorMsg.value = ''
  try {
    const params = authState.activeClassId ? { class_id: authState.activeClassId } : {}
    const tasks = [api.get('/dashboard/overview', params)]
    if (!props.workspace) tasks.push(api.get('/auth/me').catch(() => null))
    const [ovData, meData] = await Promise.all(tasks)
    if (seq !== requestSeq) return
    overview.value = ovData
    if (meData) localMe.value = meData
  } catch (err) {
    if (seq !== requestSeq) return
    errorMsg.value = extractErrorMessage(err, '加载总览数据失败，请稍后重试') || ''
  } finally {
    if (seq === requestSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
}

watch(
  () => [authState.activeClassId, authState.user],
  ([nextCid, nextUser], [prevCid, prevUser]) => {
    if (nextCid !== prevCid || nextUser !== prevUser) fetchOverview()
  },
)

useRoleRefresh(() => props.currentUser, fetchOverview, { delay: 80 })

onMounted(() => {
  if (!isAuthenticated()) {
    loading.value = false
    return
  }
  fetchOverview()
})

onBeforeUnmount(() => {
  if (cmdPrefillTimer) clearTimeout(cmdPrefillTimer)
  if (switchingGradeTimer) clearTimeout(switchingGradeTimer)
})
</script>

<template>
  <div class="dashboard-page">
    <Transition name="dash-alert">
      <div v-if="errorMsg" class="dash-error" role="alert">
        <span class="dash-error-text">{{ errorMsg }}</span>
        <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="fetchOverview">
          重新加载
        </button>
      </div>
    </Transition>

    <Transition name="dash-stage" mode="out-in">
      <StudentWorkbench
        v-if="isStudent"
        key="student-workbench"
        :overview="ov"
        :workspace="meContext"
        :current-user="resolvedUser"
        :loading="loading"
        @navigate="navigateTo"
        @open-search="openSearchPalette"
        @open-my-dossier="openMyPersonalDossier"
        @refresh="fetchOverview"
      >
        <template #calendar>
          <div class="dash-slot-stage dash-slot-stage--first wb-stagger">
            <ClassScheduleCalendarPanel
              :overview="ov"
              :user-role="userRole"
              @navigate="navigateTo"
            />
          </div>
        </template>
      </StudentWorkbench>

      <CommitteeWorkbench
        v-else-if="isCommittee"
        key="committee-workbench"
        :overview="ov"
        :workspace="meContext"
        :me-context="meContext"
        :current-user="resolvedUser"
        :loading="loading"
        @navigate="navigateTo"
        @open-search="openSearchPalette"
        @refresh="fetchOverview"
      >
        <template #calendar>
          <div class="dash-slot-stage dash-slot-stage--first wb-stagger">
            <ClassScheduleCalendarPanel
              :overview="ov"
              :user-role="userRole"
              @navigate="navigateTo"
            />
          </div>
        </template>

        <template #roster>
          <div class="dash-slot-stage dash-slot-stage--second wb-stagger">
            <StudentAffairsRecordPanel
              ref="rosterPanelRef"
              :students="cohortList"
              :my-student-id="myStudentId"
              :my-account-no="myAccountNo"
              :unpaid-batch-info="unpaidBatchInfo"
              :user-role="userRole"
              :current-teacher-name="myDisplayName"
              @select-student="openStudentDossier"
            />
          </div>
        </template>
      </CommitteeWorkbench>

      <TeacherWorkbench
        v-else
        key="teacher-workbench"
        :overview="ov"
        :me-context="meContext"
        :workspace="meContext"
        :current-user="resolvedUser"
        :loading="loading"
        :switching-grade="switchingGrade"
        :active-class-id="activeClassId"
        @navigate="navigateTo"
        @open-search="openSearchPalette"
        @switch-grade="handleSwitchGrade"
        @open-mentee-dossier="handleOpenMenteeDossier"
        @filter-mentees="handleFilterMentees"
        @refresh="fetchOverview"
      >
        <template #calendar>
          <div class="dash-slot-stage dash-slot-stage--second wb-stagger">
            <ClassScheduleCalendarPanel
              :overview="ov"
              :user-role="userRole"
              @navigate="navigateTo"
            />
          </div>
        </template>

        <template #roster>
          <div class="dash-slot-stage dash-slot-stage--first wb-stagger">
            <StudentAffairsRecordPanel
              ref="rosterPanelRef"
              :students="cohortList"
              :my-student-id="myStudentId"
              :my-account-no="myAccountNo"
              :unpaid-batch-info="unpaidBatchInfo"
              :user-role="userRole"
              :current-teacher-name="myDisplayName"
              @select-student="openStudentDossier"
            />
          </div>
        </template>
      </TeacherWorkbench>
    </Transition>

    <StudentDossierDrawer
      v-model="dossierOpen"
      :student-id="activeDossierStudentId"
      :seed="activeDossierSeed"
      :allow-switch-student="canViewClassAffairsTable"
      @select-student="handleSwitchDossierStudent"
      @navigate="handleDossierNavigate"
    />
  </div>
</template>

<style scoped>
.dashboard-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}

.dash-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 16px;
  padding: 14px 18px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
}

.dash-error-text {
  font-size: 14px;
  font-weight: 600;
  color: var(--accent);
  min-width: 0;
  word-break: break-word;
}

.dash-slot-stage {
  min-width: 0;
  width: 100%;
}

.dash-slot-stage--first {
  --stagger-i: 3;
}

.dash-slot-stage--second {
  --stagger-i: 4;
}

.dash-stage-enter-active {
  transition:
    opacity 240ms var(--ease-editorial),
    transform 260ms var(--ease-editorial);
}

.dash-stage-leave-active {
  transition:
    opacity 150ms var(--ease-in-fast),
    transform 150ms var(--ease-in-fast);
}

.dash-stage-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.dash-stage-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.dash-alert-enter-active,
.dash-alert-leave-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 200ms var(--ease-editorial);
}

.dash-alert-enter-from,
.dash-alert-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

@media (prefers-reduced-motion: reduce) {
  .dash-stage-enter-active,
  .dash-stage-leave-active,
  .dash-alert-enter-active,
  .dash-alert-leave-active {
    transition: none;
  }

  .dash-stage-enter-from,
  .dash-stage-leave-to,
  .dash-alert-enter-from,
  .dash-alert-leave-to {
    transform: none;
  }
}
</style>
