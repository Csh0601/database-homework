<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, defineAsyncComponent, h } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import api, { authState, isAuthenticated, setActiveClassContext } from '../api/client'
import { useRoleRefresh, prefersReducedMotion } from '../composables/useMotion'
import { useCurrentUser } from '../composables/useCurrentUser'
import { extractErrorMessage } from '../utils/format'
import ClassScheduleCalendarPanel from '../components/dashboard/ClassScheduleCalendarPanel.vue'
import StudentAffairsRecordPanel from '../components/dashboard/StudentAffairsRecordPanel.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import SkeletonLoader from '../components/ui/SkeletonLoader.vue'

const AsyncWorkbenchSkeleton = {
  render() {
    return h('div', { class: 'dash-async-skeleton' }, [
      h(SkeletonLoader, { variant: 'kpi-row', count: 4, label: '正在加载工作台指标' }),
      h(SkeletonLoader, { variant: 'card-grid', count: 3, label: '正在加载工作台模块' }),
    ])
  },
}

const makeAsyncWorkbench = (loader) =>
  defineAsyncComponent({
    loader,
    loadingComponent: AsyncWorkbenchSkeleton,
    delay: 80,
  })

const StudentWorkbench = makeAsyncWorkbench(
  () => import('../components/dashboard/StudentWorkbench.vue'),
)
const CommitteeWorkbench = makeAsyncWorkbench(
  () => import('../components/dashboard/CommitteeWorkbench.vue'),
)
const TeacherWorkbench = makeAsyncWorkbench(
  () => import('../components/dashboard/TeacherWorkbench.vue'),
)
const StudentDossierDrawer = defineAsyncComponent({
  loader: () => import('../components/chronicle/StudentDossierDrawer.vue'),
  delay: 120,
})

const props = defineProps({
  currentUser: { type: Object, default: null },
  workspace: { type: Object, default: null },
  initialContext: { type: Object, default: null },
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
const dossierMounted = ref(false)
const activeDossierStudentId = ref(null)
const activeDossierSeed = ref(null)
const rosterPanelRef = ref(null)

let fetchSeq = 0
let isUnmounted = false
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

function navigateTo(targetKey, ctx = null) {
  if (!targetKey) return
  if (typeof targetKey === 'object') {
    const rawKey = targetKey.module || targetKey.targetModule || targetKey.targetView || targetKey.key
    if (!rawKey) return
    const normalizedKey = rawKey === 'leave' ? 'leaves' : rawKey
    const mergedCtx = targetKey.context || targetKey.query || targetKey.targetQuery || ctx
    emit('navigate', normalizedKey, mergedCtx ?? null)
    return
  }
  emit('navigate', targetKey === 'leave' ? 'leaves' : targetKey, ctx ?? null)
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
  if (open) {
    dossierMounted.value = true
    dossierOpen.value = true
  }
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

function handleDossierNavigate(target, ctx = null) {
  dossierOpen.value = false
  if (target) navigateTo(target, ctx)
}

watch(dossierOpen, (open) => {
  if (open) dossierMounted.value = true
})

async function fetchOverview() {
  if (!isAuthenticated()) {
    loading.value = false
    switchingGrade.value = false
    return
  }
  const seq = ++fetchSeq
  loading.value = true
  errorMsg.value = ''
  try {
    const params = authState.activeClassId ? { class_id: authState.activeClassId } : {}
    const tasks = [api.get('/dashboard/overview', params)]
    if (!props.workspace) tasks.push(api.get('/auth/me').catch(() => null))
    const [ovData, meData] = await Promise.all(tasks)
    if (isUnmounted || seq !== fetchSeq) return
    overview.value = ovData
    if (meData) localMe.value = meData
  } catch (err) {
    if (isUnmounted || seq !== fetchSeq) return
    errorMsg.value = extractErrorMessage(err, '加载总览数据失败，请稍后重试') || '加载总览数据失败，请稍后重试'
  } finally {
    if (!isUnmounted && seq === fetchSeq) {
      loading.value = false
      switchingGrade.value = false
    }
  }
}

function handleRetryOverview() {
  if (loading.value) return
  fetchOverview()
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
  isUnmounted = true
  fetchSeq += 1
  if (cmdPrefillTimer) clearTimeout(cmdPrefillTimer)
  if (switchingGradeTimer) clearTimeout(switchingGradeTimer)
})
</script>

<template>
  <div class="dashboard-page">
    <Transition name="dash-alert">
      <div v-if="errorMsg && overview" class="dash-error" role="alert">
        <span class="dash-error-text">{{ errorMsg }}</span>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="loading"
          @click="handleRetryOverview"
        >
          <RefreshCw :size="13" :class="{ 'is-spinning': loading }" aria-hidden="true" />
          <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
        </button>
      </div>
    </Transition>

    <Transition name="dash-stage" mode="out-in">
      <div v-if="errorMsg && !overview && !loading" key="dashboard-error">
        <EmptyState
          variant="grid"
          bordered
          code="LOAD FAILED"
          title="工作台总览数据加载失败"
          :description="errorMsg"
        >
          <template #action>
            <button
              type="button"
              class="ed-btn ed-btn--ink ed-btn--sm"
              :disabled="loading"
              @click="handleRetryOverview"
            >
              <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
              <span>{{ loading ? '重新加载中…' : '重新加载' }}</span>
            </button>
          </template>
        </EmptyState>
      </div>

      <StudentWorkbench
        v-else-if="isStudent"
        key="student-workbench"
        :overview="ov"
        :workspace="meContext"
        :current-user="resolvedUser"
        :loading="loading"
        @navigate="(key, ctx) => navigateTo(key, ctx)"
        @open-search="openSearchPalette"
        @open-my-dossier="openMyPersonalDossier"
        @refresh="fetchOverview"
      >
        <template #calendar>
          <div class="dash-slot-stage dash-slot-stage--first wb-stagger">
            <ClassScheduleCalendarPanel
              :overview="ov"
              :user-role="userRole"
              @navigate="(key, ctx) => navigateTo(key, ctx)"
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
        @navigate="(key, ctx) => navigateTo(key, ctx)"
        @open-search="openSearchPalette"
        @refresh="fetchOverview"
      >
        <template #calendar>
          <div class="dash-slot-stage dash-slot-stage--first wb-stagger">
            <ClassScheduleCalendarPanel
              :overview="ov"
              :user-role="userRole"
              @navigate="(key, ctx) => navigateTo(key, ctx)"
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
        @navigate="(key, ctx) => navigateTo(key, ctx)"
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
              @navigate="(key, ctx) => navigateTo(key, ctx)"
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
      v-if="dossierMounted || dossierOpen"
      v-model="dossierOpen"
      :student-id="activeDossierStudentId"
      :seed="activeDossierSeed"
      :allow-switch-student="canViewClassAffairsTable"
      @select-student="handleSwitchDossierStudent"
      @navigate="(key, ctx) => handleDossierNavigate(key, ctx)"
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

:deep(.dash-async-skeleton) {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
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
