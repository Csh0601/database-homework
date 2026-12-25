<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { Copy, Check } from 'lucide-vue-next'
import { api, pushToast } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { formatDateTime, extractErrorMessage } from '../../utils/format'
import { buildNoticeReminderText } from '../../utils/reminderCopy'
import BaseDrawer from '../ui/BaseDrawer.vue'
import EditorialTabs from '../ui/EditorialTabs.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'
import SkeletonLoader from '../ui/SkeletonLoader.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  notice: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])

const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const loading = ref(false)
const unreadList = ref([])
const readList = ref([])
const activeTab = ref('UNREAD')

const { copied, copy: copyUnreadReminder, reset: resetCopy } = useCopyFeedback({ duration: 2200 })

const isTrue = (v) => Number(v) === 1 || v === true

const trackerTabs = computed(() => [
  { key: 'UNREAD', label: '未读', count: unreadList.value.length },
  { key: 'READ', label: '已确认', count: readList.value.length },
])

let trackerSeq = 0

async function loadUnreadData(targetNotice) {
  if (!targetNotice?.notice_id) return
  const seq = ++trackerSeq
  resetCopy()
  loading.value = true
  unreadList.value = []
  readList.value = []
  activeTab.value = 'UNREAD'
  try {
    const res = await api.get(`/governance/notices/${targetNotice.notice_id}/unread`)
    if (seq !== trackerSeq) return
    unreadList.value = Array.isArray(res?.unread_students) ? res.unread_students : []
    readList.value = Array.isArray(res?.read_records) ? res.read_records : []
    if (!unreadList.value.length && readList.value.length) activeTab.value = 'READ'
  } catch (err) {
    if (seq === trackerSeq) {
      const message = extractErrorMessage(err, '请稍后重试')
      if (message) pushToast({ type: 'danger', title: '加载阅读情况失败', message })
    }
  } finally {
    if (seq === trackerSeq) loading.value = false
  }
}

watch(
  () => [props.modelValue, props.notice?.notice_id],
  ([visible, noticeId]) => {
    if (!visible) {
      trackerSeq += 1
      loading.value = false
      resetCopy()
      return
    }
    if (noticeId && props.notice) {
      loadUnreadData(props.notice)
    }
  },
  { immediate: true },
)

function copyUnreadNames() {
  if (!unreadList.value.length || !props.notice) return
  const text = buildNoticeReminderText({ notice: props.notice, unreadList: unreadList.value })
  return copyUnreadReminder(text, {
    successToast: { type: 'success', title: '提醒文案已复制', message: '已按宿舍整理好，可直接粘贴到班级群' },
    errorToast: { type: 'info', title: '请手动复制提醒文案', message: text },
  })
}

onBeforeUnmount(() => {
  trackerSeq += 1
  resetCopy()
})
</script>

<template>
  <BaseDrawer v-model="drawerVisible" title="未读同学名单与催办" :subtitle="notice?.title || ''" width="640px">
    <template #header-actions>
      <button v-if="unreadList.length" type="button" class="ed-btn ed-btn--outline ed-btn--sm" title="按宿舍分组生成礼貌群提醒文案" @click="copyUnreadNames">
        <Check v-if="copied" :size="13" aria-hidden="true" /><Copy v-else :size="13" aria-hidden="true" /><span>{{ copied ? '已复制' : '复制未读提醒' }}</span>
      </button>
    </template>
    <EditorialTabs v-model="activeTab" :items="trackerTabs" class="drawer-tabs" />
    <SkeletonLoader v-if="loading" variant="table" :count="4" label="正在加载阅读与未读名单" />
    <template v-else-if="activeTab === 'UNREAD'">
      <EmptyState v-if="!unreadList.length" variant="ledger" title="全班同学都已确认阅读" compact />
      <div v-else class="ed-table-wrap">
        <table class="ed-table">
          <thead><tr><th>学号</th><th>姓名</th><th>宿舍</th><th>联系电话</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="s in unreadList" :key="s.student_id || s.student_no">
              <td class="mono-meta text-secondary whitespace-nowrap">{{ s.student_no }}</td>
              <td class="cell-strong whitespace-nowrap" :title="s.real_name || s.student_name">{{ s.real_name || s.student_name }}</td>
              <td class="text-secondary whitespace-nowrap" :title="s.dorm_room || '—'">{{ s.dorm_room || '—' }}</td>
              <td class="mono-meta text-secondary whitespace-nowrap">{{ s.phone || '—' }}</td>
              <td class="whitespace-nowrap"><StatusBadge :tone="isTrue(s.is_overdue) ? 'accent' : 'brass'" :label="isTrue(s.is_overdue) ? '已逾期' : '待确认'" dot size="sm" /></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
    <template v-else>
      <EmptyState v-if="!readList.length" variant="ledger" title="还没有同学确认阅读" compact />
      <div v-else class="ed-table-wrap">
        <table class="ed-table">
          <thead><tr><th>学号</th><th>姓名</th><th>确认时间</th><th>确认留言</th></tr></thead>
          <tbody>
            <tr v-for="r in readList" :key="r.student_id || r.student_no">
              <td class="mono-meta text-secondary whitespace-nowrap">{{ r.student_no }}</td>
              <td class="cell-strong whitespace-nowrap" :title="r.real_name || r.student_name">{{ r.real_name || r.student_name }}</td>
              <td class="mono-meta text-secondary whitespace-nowrap">{{ formatDateTime(r.read_time) }}</td>
              <td class="text-secondary drawer-remark-cell" :title="r.confirm_remark || '已确认阅读'">{{ r.confirm_remark || '已确认阅读' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </BaseDrawer>
</template>

<style scoped>
.drawer-remark-cell {
  overflow-wrap: break-word;
}

.drawer-tabs {
  margin-bottom: 16px;
}

.cell-strong {
  font-weight: 600;
  color: var(--ink-primary);
}
</style>
