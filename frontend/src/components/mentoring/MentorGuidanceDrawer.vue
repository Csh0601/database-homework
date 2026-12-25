<script setup>
import { computed, ref, watch } from 'vue'
import { AlertCircle, RefreshCw } from 'lucide-vue-next'
import BaseDrawer from '../ui/BaseDrawer.vue'
import MentorStudentTab from './MentorStudentTab.vue'
import MentorAdvisorTab from './MentorAdvisorTab.vue'
import MentorCoverageTab from './MentorCoverageTab.vue'
import {
  getMentorConsultations,
  getMentorCoverageSummary,
} from '../../api/client'
import { extractErrorMessage } from '../../utils/format'
import { formatJointClassName } from '../../utils/brandMeta'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: {
    type: String,
    default: 'student',
    validator: (val) => ['student', 'mentor', 'coverage'].includes(val),
  },
  initialStudentId: { type: [Number, String], default: null },
  initialTab: { type: String, default: '' },
  mentorFallback: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'updated'])

const studentTabRef = ref(null)
const advisorTabRef = ref(null)

const loading = ref(false)
const errorMsg = ref('')

const consultations = ref([])
const summary = ref({
  total: 0,
  requested: 0,
  confirmed: 0,
  completed: 0,
  cancelled: 0,
  no_show: 0,
})
const myMentorApi = ref(null)
const mentees = ref([])
const coverageData = ref(null)

let loadSeq = 0

function extractFriendlyError(err, fallback) {
  if (err?.status === 409) {
    const conflictText =
      (typeof err?.data?.detail === 'string' && err.data.detail.trim()) ||
      (typeof err?.message === 'string' && err.message.trim()) ||
      '该时间段与现有约谈安排冲突，请调整预约时段后重试'
    return conflictText
  }
  return extractErrorMessage(err, fallback) || fallback
}

const boundMentor = computed(() => {
  const apiM = myMentorApi.value
  if (apiM && (apiM.teacher_id || apiM.real_name || apiM.mentor_name)) {
    return {
      teacher_id: apiM.teacher_id,
      mentor_name: apiM.mentor_name || apiM.real_name || '',
      mentor_title: apiM.mentor_title || apiM.title_name || '学业导师',
      office_room: apiM.office_room || apiM.mentor_office || '',
      email: apiM.email || apiM.mentor_email || '',
      research_area: apiM.research_area || '',
      mentor_remark: apiM.mentor_remark || '',
    }
  }
  const fb = props.mentorFallback
  if (fb && fb.mentorName && fb.mentorName !== '待分配') {
    return {
      teacher_id: fb.teacherId || null,
      mentor_name: fb.mentorName,
      mentor_title: fb.mentorTitle || '学业导师',
      office_room: fb.mentorOffice && fb.mentorOffice !== '办公地点待完善' ? fb.mentorOffice : '',
      email: fb.mentorEmail || '',
      research_area: fb.researchArea || '',
      mentor_remark: fb.mentorRemark || '',
    }
  }
  return null
})

const drawerTitle = computed(() => {
  if (props.mode === 'mentor') return '学业导师约谈与指导纪要管理'
  if (props.mode === 'coverage') return '班级学业导师约谈覆盖督导'
  return '学业导师约谈与科研指导'
})

const drawerSubtitle = computed(() => {
  if (props.mode === 'mentor') {
    return `跨 2024–2026 级名下学生 ${mentees.value.length} 人 · 待确认 ${summary.value.requested} · 已确认 ${summary.value.confirmed}`
  }
  if (props.mode === 'coverage') {
    const clsName = formatJointClassName(coverageData.value?.class_info?.class_name)
    return clsName ? `${clsName} · 约谈覆盖进度核查（纪要隐私保护）` : '当前年级导师约谈覆盖进度核查'
  }
  return boundMentor.value?.mentor_name
    ? `绑定导师：${boundMentor.value.mentor_name}${boundMentor.value.mentor_title ? `（${boundMentor.value.mentor_title}）` : ''}`
    : '预约一对一科研与学业指导，查阅归档纪要'
})

const isDrawerDirty = computed(() => {
  if (!props.modelValue || props.mode === 'coverage') return false
  if (props.mode === 'student') {
    return Boolean(studentTabRef.value?.isDirty)
  }
  if (props.mode === 'mentor') {
    return Boolean(advisorTabRef.value?.isDirty)
  }
  return false
})

const drawerDiscardMessage = computed(() => {
  if (props.mode === 'mentor' && advisorTabRef.value?.discardMessage) {
    return advisorTabRef.value.discardMessage
  }
  if (props.mode === 'student' && studentTabRef.value?.discardMessage) {
    return studentTabRef.value.discardMessage
  }
  return '当前存在未保存的编辑内容，关闭抽屉后修改将丢失，确认放弃吗？'
})

async function loadData() {
  const seq = ++loadSeq
  loading.value = true
  errorMsg.value = ''
  try {
    if (props.mode === 'coverage') {
      const res = await getMentorCoverageSummary()
      if (seq !== loadSeq) return
      coverageData.value = res || null
    } else {
      const res = await getMentorConsultations({ limit: 200 })
      if (seq !== loadSeq) return
      consultations.value = Array.isArray(res?.consultations) ? res.consultations : []
      summary.value = {
        total: Number(res?.summary?.total ?? consultations.value.length),
        requested: Number(res?.summary?.requested ?? 0),
        confirmed: Number(res?.summary?.confirmed ?? 0),
        completed: Number(res?.summary?.completed ?? 0),
        cancelled: Number(res?.summary?.cancelled ?? 0),
        no_show: Number(res?.summary?.no_show ?? 0),
      }
      myMentorApi.value = res?.my_mentor || null
      mentees.value = Array.isArray(res?.mentees) ? res.mentees : []
    }
  } catch (err) {
    if (seq !== loadSeq) return
    errorMsg.value = extractFriendlyError(err, '加载学业导师约谈数据失败，请稍后重试')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

watch(
  () => [props.modelValue, props.mode, props.initialStudentId, props.initialTab],
  ([open]) => {
    if (!open) return
    errorMsg.value = ''
    loadData()
  },
  { immediate: true },
)
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    width="700px"
    theme="light"
    :title="drawerTitle"
    :subtitle="drawerSubtitle"
    :dirty="isDrawerDirty"
    :discard-message="drawerDiscardMessage"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header-actions>
      <button
        type="button"
        class="ed-icon-btn mg-refresh-btn"
        :disabled="loading"
        :aria-busy="loading"
        aria-label="刷新导师约谈数据"
        title="刷新数据"
        @click="loadData"
      >
        <RefreshCw :size="14" :class="{ 'is-spinning': loading }" aria-hidden="true" />
      </button>
    </template>

    <div class="mg-stack">
      <div v-if="errorMsg" class="mg-alert is-danger" role="alert">
        <div class="mg-alert-copy">
          <AlertCircle :size="15" aria-hidden="true" />
          <span>{{ errorMsg }}</span>
        </div>
        <button
          type="button"
          class="ed-btn ed-btn--outline ed-btn--sm"
          :disabled="loading"
          :aria-busy="loading"
          aria-label="重新加载学业导师约谈数据"
          @click="loadData"
        >
          {{ loading ? '加载中…' : '重新加载' }}
        </button>
      </div>

      <!-- 模式一：学生 / 班委个人模式 -->
      <MentorStudentTab
        v-if="mode === 'student'"
        ref="studentTabRef"
        :bound-mentor="boundMentor"
        :consultations="consultations"
        :summary="summary"
        :loading="loading"
        :initial-tab="initialTab"
        :reload="loadData"
        @updated="emit('updated')"
      />

      <!-- 模式二：学业导师模式 -->
      <MentorAdvisorTab
        v-else-if="mode === 'mentor'"
        ref="advisorTabRef"
        :consultations="consultations"
        :summary="summary"
        :mentees="mentees"
        :loading="loading"
        :initial-tab="initialTab"
        :initial-student-id="initialStudentId"
        :reload="loadData"
        @updated="emit('updated')"
      />

      <!-- 模式三：辅导员 / 班主任督导覆盖率模式（严格零私密正文） -->
      <MentorCoverageTab
        v-else
        :coverage-data="coverageData"
        :loading="loading"
      />
    </div>
  </BaseDrawer>
</template>

<style scoped>
.mg-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.mg-refresh-btn {
  width: 30px;
  height: 30px;
}

.mg-alert {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  background-color: var(--danger-soft);
  color: var(--danger);
  font-size: 13px;
  line-height: 1.5;
}

.mg-alert-copy {
  display: inline-flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
}

.mg-alert-copy > svg {
  flex-shrink: 0;
  margin-top: 2px;
}
</style>
