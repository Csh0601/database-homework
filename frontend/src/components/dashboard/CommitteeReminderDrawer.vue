<script setup>
import { computed, ref, watch } from 'vue'
import {
  RefreshCw,
  Bell,
  Wallet,
  Copy,
  Check,
  CheckCircle2,
} from 'lucide-vue-next'
import SkeletonLoader from '../ui/SkeletonLoader.vue'
import BaseDrawer from '../ui/BaseDrawer.vue'
import { fetchFollowupDigest } from '../../api/client'
import { useCopyFeedback } from '../../composables/useCopyFeedback'
import { getCappedStaggerMs, prefersReducedMotion } from '../../composables/useMotion'
import {
  cleanBookTitle,
  extractErrorMessage,
  formatDateTime,
  formatMoney,
} from '../../utils/format'
import { buildNoticeReminderText } from '../../utils/reminderCopy'
import './workbench-shared.css'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  classId: {
    type: Number,
    default: null,
  },
  className: {
    type: String,
    default: '2024级人工智能（IEEE荣誉班）',
  },
})

const emit = defineEmits(['update:modelValue', 'navigate', 'digest-loaded'])

const drawerOpen = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const followupLoading = ref(false)
const followupError = ref('')
const digestLoaded = ref(false)
const activeFollowupTab = ref('fees')
const digest = ref({ unpaid_fees: [], unread_notices: [] })

let digestReqSeq = 0
const { copy: copyReminderText, isCopied } = useCopyFeedback({ duration: 2400 })
const copiedFee = computed(() => isCopied('fee'))

const allFollowupCleared = computed(
  () =>
    digestLoaded.value &&
    digest.value.unpaid_fees.length === 0 &&
    digest.value.unread_notices.length === 0,
)

const totalUnreadNoticeStudents = computed(() =>
  digest.value.unread_notices.reduce(
    (sum, item) =>
      sum + (Array.isArray(item.unread_students) ? item.unread_students.length : Number(item.unread_count || 0)),
    0,
  ),
)

const followupDrawerSubtitle = computed(
  () => `${props.className} · 未缴班费与未签必读通知实时汇总`,
)

const unpaidFeeTotalAmount = computed(() =>
  digest.value.unpaid_fees.reduce((sum, item) => sum + Number(item.amount_due || 0), 0),
)

const unpaidBatchTitle = computed(() => {
  const raw = digest.value.unpaid_fees[0]?.batch_title
  return raw ? cleanBookTitle(raw) : '当前进行中班费收缴批次'
})

function getStaggerStyle(index, offsetMs = 0) {
  const delayMs = getCappedStaggerMs(index, 32, 280)
  const totalMs = prefersReducedMotion() ? 0 : offsetMs + delayMs
  return {
    '--stagger-i': index,
    animationDelay: `${totalMs}ms`,
  }
}

async function loadFollowupDigest() {
  const seq = ++digestReqSeq
  followupLoading.value = true
  followupError.value = ''
  try {
    const res = await fetchFollowupDigest(props.classId)
    if (seq !== digestReqSeq) return
    const unpaidFees = Array.isArray(res?.unpaid_fees) ? res.unpaid_fees : []
    const unreadNotices = Array.isArray(res?.unread_notices) ? res.unread_notices : []
    digest.value = {
      unpaid_fees: unpaidFees,
      unread_notices: unreadNotices,
    }
    digestLoaded.value = true
    if (activeFollowupTab.value === 'fees' && unpaidFees.length === 0 && unreadNotices.length > 0) {
      activeFollowupTab.value = 'notices'
    } else if (activeFollowupTab.value === 'notices' && unreadNotices.length === 0 && unpaidFees.length > 0) {
      activeFollowupTab.value = 'fees'
    }
    emit('digest-loaded', {
      unpaidCount: unpaidFees.length,
      unreadNoticeCount: unreadNotices.length,
      unreadStudentCount: totalUnreadNoticeStudents.value,
      totalPending: unpaidFees.length + totalUnreadNoticeStudents.value,
    })
  } catch (err) {
    if (seq !== digestReqSeq) return
    followupError.value = extractErrorMessage(err, '获取一键催办清单失败，请稍后重试') || ''
  } finally {
    if (seq === digestReqSeq) followupLoading.value = false
  }
}

watch(
  () => props.modelValue,
  (isOpen) => {
    if (isOpen) {
      loadFollowupDigest()
    }
  },
  { immediate: true },
)

function navigateAndClose(target) {
  drawerOpen.value = false
  if (target) emit('navigate', target)
}

function extractDormBuilding(rawDorm) {
  const cleaned = String(rawDorm || '').trim()
  if (!cleaned || cleaned === '—' || cleaned === '-' || cleaned === '未填' || cleaned === '未填宿舍') {
    return '未登记宿舍'
  }
  const dongMatch = cleaned.match(/^(.+?[栋幢座楼院])/u)
  if (dongMatch?.[1]) return dongMatch[1].trim()
  return cleaned.replace(/[-－—\s]*\d+[A-Za-z0-9\-]*$/u, '').trim() || cleaned
}

function buildFeeReminderByBuildingText(unpaidList) {
  const list = Array.isArray(unpaidList) ? unpaidList : []
  const batchTitle = cleanBookTitle(list[0]?.batch_title || '本学期班费')
  if (list.length === 0) {
    return `各位同学好，「${batchTitle}」目前已全员交齐，谢谢大家配合！`
  }

  const buildingMap = new Map()
  for (const item of list) {
    const building = extractDormBuilding(item?.dorm_room)
    if (!buildingMap.has(building)) buildingMap.set(building, [])
    buildingMap.get(building).push(item)
  }

  const collator = new Intl.Collator('zh-Hans-CN', { numeric: true, sensitivity: 'base' })
  const sortedBuildings = Array.from(buildingMap.entries()).sort(([a], [b]) => {
    if (a === '未登记宿舍') return 1
    if (b === '未登记宿舍') return -1
    return collator.compare(a, b)
  })

  const lines = [
    `各位同学好，「${batchTitle}」目前还有 ${list.length} 位同学待完成缴费，烦请同楼栋室友帮忙顺手提醒一下：`,
    '',
  ]

  for (const [building, members] of sortedBuildings) {
    const sortedMembers = [...members].sort((a, b) =>
      collator.compare(String(a.dorm_room || a.student_no || ''), String(b.dorm_room || b.student_no || '')),
    )
    const memberText = sortedMembers
      .map((m) => {
        const name = String(m.student_name || '同学').trim()
        const rawDorm = String(m.dorm_room || '').trim()
        const roomLabel = (rawDorm.startsWith(building) ? rawDorm.slice(building.length).trim() : rawDorm) || rawDorm
        const dueLabel = formatMoney(m.amount_due ?? 0)
        return roomLabel ? `${name}（${roomLabel}，${dueLabel}）` : `${name}（${dueLabel}）`
      })
      .join('、')
    lines.push(`· ${building}（${sortedMembers.length}人）：${memberText}`)
  }

  lines.push('', '大家完成缴费后可在班费管理页查看核销状态，有特殊情况随时联系生活委员或班长，谢谢大家配合！')
  return lines.join('\n')
}

function copyFeeReminderByBuilding() {
  const unpaidCount = digest.value.unpaid_fees.length
  return copyReminderText(buildFeeReminderByBuildingText(digest.value.unpaid_fees), {
    key: 'fee',
    successToast: {
      type: 'success',
      title: unpaidCount > 0 ? '已复制分楼栋催办话术' : '已复制全员交齐致谢文案',
      message:
        unpaidCount > 0
          ? `已整理 ${unpaidCount} 位待缴同学的分楼栋提醒名单`
          : '可直接粘贴至班级群感谢大家配合',
    },
    errorToast: {
      type: 'warning',
      title: '未能自动复制',
      message: '当前环境剪贴板受限，请前往班费管理页查看名单',
    },
  })
}

function copyNoticeUnreadReminder(notice) {
  if (!notice) return
  const text = buildNoticeReminderText({
    notice,
    unreadList: Array.isArray(notice.unread_students) ? notice.unread_students : [],
  })
  return copyReminderText(text, {
    key: `notice:${notice.notice_id}`,
    successToast: {
      type: 'success',
      title: '已复制未读提醒名单',
      message: `已复制《${cleanBookTitle(notice.title || '班级通知')}》未签收提醒文案`,
    },
    errorToast: {
      type: 'warning',
      title: '未能自动复制',
      message: '当前环境剪贴板受限，请前往通知中心操作',
    },
  })
}
</script>

<template>
  <BaseDrawer
    v-model="drawerOpen"
    title="班委一键催办清单"
    :subtitle="followupDrawerSubtitle"
    width="580px"
  >
    <template #header-actions>
      <button
        type="button"
        class="ed-icon-btn"
        :disabled="followupLoading"
        aria-label="刷新催办清单"
        title="刷新催办清单"
        @click="loadFollowupDigest"
      >
        <RefreshCw :size="15" :class="{ 'is-spinning': followupLoading }" aria-hidden="true" />
      </button>
    </template>

    <div v-if="followupLoading" class="wb-skeleton-stack">
      <SkeletonLoader variant="list" :count="4" label="正在加载一键催办清单" />
    </div>

    <div v-else-if="followupError" class="cw-drawer-error" role="alert">
      <p class="cw-drawer-error-text">{{ followupError }}</p>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        @click="loadFollowupDigest"
      >
        重新加载
      </button>
    </div>

    <div v-else class="cw-drawer-content">
      <div v-if="allFollowupCleared" class="cw-all-clear-banner" role="status">
        <CheckCircle2 :size="16" class="cw-all-clear-icon" aria-hidden="true" />
        <span>全班班费与必读通知已全部清零，暂无待催办事项</span>
      </div>

      <div class="cw-drawer-tabs" role="tablist" aria-label="催办分类切换">
        <button
          type="button"
          role="tab"
          class="cw-drawer-tab"
          :class="{ 'is-active': activeFollowupTab === 'fees' }"
          :aria-selected="activeFollowupTab === 'fees'"
          :title="`未缴班费 (${digest.unpaid_fees.length})`"
          @click="activeFollowupTab = 'fees'"
        >
          <Wallet :size="14" class="cw-tab-icon" aria-hidden="true" />
          <span class="cw-tab-label tabular-nums">未缴班费 ({{ digest.unpaid_fees.length }})</span>
        </button>
        <button
          type="button"
          role="tab"
          class="cw-drawer-tab"
          :class="{ 'is-active': activeFollowupTab === 'notices' }"
          :aria-selected="activeFollowupTab === 'notices'"
          :title="`未签必读通知 (${digest.unread_notices.length})`"
          @click="activeFollowupTab = 'notices'"
        >
          <Bell :size="14" class="cw-tab-icon" aria-hidden="true" />
          <span class="cw-tab-label tabular-nums">未签必读通知 ({{ digest.unread_notices.length }})</span>
        </button>
      </div>

      <div
        v-if="activeFollowupTab === 'fees'"
        role="tabpanel"
        aria-label="未缴班费名单"
        class="cw-tab-panel"
      >
        <div v-if="digest.unpaid_fees.length === 0" class="cw-drawer-empty">
          <div class="cw-empty-seal" aria-hidden="true">
            <CheckCircle2 :size="22" :stroke-width="1.9" />
          </div>
          <p class="cw-drawer-empty-title">全员已缴齐</p>
          <p class="cw-drawer-empty-desc">
            当前进行中的班费批次暂无待缴同学，可前往班费管理核对账本或发起新批次。
          </p>
          <div class="cw-empty-actions">
            <button
              type="button"
              class="cw-copy-btn"
              :class="{ 'is-copied': copiedFee }"
              aria-live="polite"
              @click="copyFeeReminderByBuilding"
            >
              <Check v-if="copiedFee" :size="14" class="cw-copy-check" aria-hidden="true" />
              <Copy v-else :size="14" aria-hidden="true" />
              <span>{{ copiedFee ? '已复制致谢文案' : '复制收齐致谢文案' }}</span>
            </button>
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="navigateAndClose('finance')"
            >
              前往班费管理 →
            </button>
          </div>
        </div>

        <template v-else>
          <div class="cw-digest-summary">
            <div class="wb-panel-heading">
              <span class="cw-digest-batch-title" :title="unpaidBatchTitle">
                {{ unpaidBatchTitle }}
              </span>
              <span class="wb-row-meta tabular-nums">
                待缴 {{ digest.unpaid_fees.length }} 人 · 合计应缴
                {{ formatMoney(unpaidFeeTotalAmount) }}
              </span>
            </div>

            <div class="cw-digest-toolbar">
              <button
                type="button"
                class="cw-copy-btn"
                :class="{ 'is-copied': copiedFee }"
                aria-live="polite"
                @click="copyFeeReminderByBuilding"
              >
                <Check v-if="copiedFee" :size="14" class="cw-copy-check" aria-hidden="true" />
                <Copy v-else :size="14" aria-hidden="true" />
                <span>{{ copiedFee ? '已复制话术' : '复制分楼栋催办话术' }}</span>
              </button>
              <button
                type="button"
                class="wb-foot-action"
                @click="navigateAndClose('finance')"
              >
                前往班费管理确认 →
              </button>
            </div>
          </div>

          <ul class="cw-unpaid-list">
            <li
              v-for="(item, idx) in digest.unpaid_fees"
              :key="`${item.batch_id}-${item.student_id}`"
              class="cw-unpaid-item cw-stagger-item"
              :style="getStaggerStyle(idx)"
            >
              <div class="cw-unpaid-info">
                <div class="cw-unpaid-name-row">
                  <span class="cw-unpaid-name" :title="item.student_name">
                    {{ item.student_name }}
                  </span>
                  <span class="mono-meta wb-row-meta tabular-nums">{{ item.student_no }}</span>
                </div>
                <span class="cw-unpaid-dorm" :title="item.dorm_room || '未登记宿舍'">
                  {{ item.dorm_room || '未登记宿舍' }}
                </span>
              </div>
              <strong class="cw-unpaid-amount tabular-nums">
                {{ formatMoney(item.amount_due) }}
              </strong>
            </li>
          </ul>
        </template>
      </div>

      <div
        v-else
        role="tabpanel"
        aria-label="未签必读通知名单"
        class="cw-tab-panel"
      >
        <div v-if="digest.unread_notices.length === 0" class="cw-drawer-empty">
          <div class="cw-empty-seal" aria-hidden="true">
            <CheckCircle2 :size="22" :stroke-width="1.9" />
          </div>
          <p class="cw-drawer-empty-title">全员已签齐</p>
          <p class="cw-drawer-empty-desc">
            所有必读通知均已完成全员确认签收，无需额外督办。
          </p>
          <div class="cw-empty-actions">
            <button
              type="button"
              class="ed-btn ed-btn--outline ed-btn--sm"
              @click="navigateAndClose('notices')"
            >
              前往通知中心 →
            </button>
          </div>
        </div>

        <div v-else class="cw-notice-list">
          <article
            v-for="(notice, idx) in digest.unread_notices"
            :key="notice.notice_id"
            class="cw-notice-card cw-stagger-item"
            :style="getStaggerStyle(idx)"
          >
            <header class="cw-notice-head">
              <div class="cw-notice-heading">
                <h3 class="cw-notice-title" :title="cleanBookTitle(notice.title)">
                  {{ cleanBookTitle(notice.title) }}
                </h3>
                <p class="wb-row-meta tabular-nums">
                  <span>未读 {{ notice.unread_count ?? notice.unread_students?.length ?? 0 }} 人</span>
                  <template v-if="notice.confirm_deadline">
                    <span class="wb-sep" aria-hidden="true"> · </span>
                    <span>截止 {{ formatDateTime(notice.confirm_deadline, '') }}</span>
                  </template>
                </p>
              </div>

              <button
                type="button"
                class="cw-copy-btn cw-copy-btn--sm"
                :class="{ 'is-copied': isCopied(`notice:${notice.notice_id}`) }"
                aria-live="polite"
                @click="copyNoticeUnreadReminder(notice)"
              >
                <Check
                  v-if="isCopied(`notice:${notice.notice_id}`)"
                  :size="13"
                  class="cw-copy-check"
                  aria-hidden="true"
                />
                <Copy v-else :size="13" aria-hidden="true" />
                <span>{{ isCopied(`notice:${notice.notice_id}`) ? '已复制名单' : '复制未读提醒名单' }}</span>
              </button>
            </header>

            <div class="cw-unread-chips">
              <span
                v-for="stu in notice.unread_students || []"
                :key="`${notice.notice_id}-${stu.student_id}`"
                class="cw-unread-chip"
                :title="`${stu.student_name} · ${stu.dorm_room || '未登记宿舍'}`"
              >
                {{ stu.student_name }} · {{ stu.dorm_room || '未登记宿舍' }}
              </span>
            </div>

            <footer class="cw-notice-foot">
              <button
                type="button"
                class="wb-foot-action"
                @click="navigateAndClose('notices')"
              >
                前往通知督办 →
              </button>
            </footer>
          </article>
        </div>
      </div>
    </div>
  </BaseDrawer>
</template>

<style scoped>
.cw-stagger-item {
  animation: edFadeRise 340ms var(--ease-out-expo) backwards;
}

.wb-panel-heading {
  min-width: 0;
}

.wb-foot-action {
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-drawer-error {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 18px;
  background-color: var(--accent-soft);
  border: 1px solid var(--accent-border);
  border-top: 2px solid var(--accent);
}

.cw-drawer-error-text {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--accent);
}

.cw-drawer-content,
.cw-tab-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.cw-all-clear-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
  font-size: 13px;
  font-weight: 600;
  color: var(--jade);
  line-height: 1.45;
}

.cw-all-clear-icon {
  flex-shrink: 0;
}

.cw-drawer-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}

.cw-drawer-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-width: 0;
  min-height: 40px;
  padding: 8px 12px;
  border-bottom: 2px solid transparent;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.cw-tab-icon {
  flex-shrink: 0;
}

.cw-tab-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-drawer-tab:hover {
  background-color: var(--surface-hover);
  color: var(--ink-primary);
}

.cw-drawer-tab.is-active {
  background-color: var(--surface-card);
  border-bottom-color: var(--accent);
  color: var(--accent);
}

.cw-drawer-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 10px;
  padding: 40px 24px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--jade-border);
  border-top: 2px solid var(--jade);
}

.cw-empty-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  background-color: var(--jade-soft);
  border: 1px solid var(--jade-border);
  color: var(--jade);
  margin-bottom: 2px;
}

.cw-drawer-empty-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
}

.cw-drawer-empty-desc {
  margin: 0;
  max-width: 340px;
  font-size: 13px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.cw-empty-actions {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}

.cw-digest-summary {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--jade);
}

.cw-digest-batch-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.35;
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}

.cw-digest-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.cw-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 0 12px;
  background-color: var(--surface-card);
  border: 1px solid var(--tech-blue-border);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--tech-blue);
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-snap),
    border-color 140ms var(--ease-snap),
    color 140ms var(--ease-snap);
}

.cw-copy-btn:hover,
.cw-copy-btn:focus-visible {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
}

.cw-copy-btn.is-copied,
.cw-copy-btn.is-copied:hover,
.cw-copy-btn.is-copied:focus-visible {
  background-color: var(--jade-soft);
  border-color: var(--jade);
  color: var(--jade);
}

.cw-copy-check {
  flex-shrink: 0;
  animation: cw-check-in 180ms var(--ease-snap) both;
}

@keyframes cw-check-in {
  from {
    opacity: 0;
    transform: scale(0.75);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

.cw-copy-btn--sm {
  min-height: 28px;
  padding: 0 10px;
  font-size: 12px;
  flex-shrink: 0;
}

.cw-unpaid-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 54vh;
  max-height: 54dvh;
  overflow-y: auto;
  overscroll-behavior: contain;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
}

.cw-unpaid-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
}

.cw-unpaid-item + .cw-unpaid-item {
  border-top: 1px solid var(--border-subtle);
}

.cw-unpaid-info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
}

.cw-unpaid-name-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.cw-unpaid-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-unpaid-dorm {
  font-size: 12px;
  color: var(--ink-secondary);
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cw-unpaid-amount {
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 700;
  color: var(--accent);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-notice-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cw-notice-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 15px 16px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  transition:
    transform 200ms var(--ease-out-expo),
    border-color 180ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo);
}

.cw-notice-card:hover {
  transform: translateY(-1px);
  border-color: var(--border-brand-wine);
  border-top-color: var(--accent);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.cw-notice-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 12px;
}

.cw-notice-heading {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
  flex: 1 1 220px;
}

.cw-notice-title {
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--ink-primary);
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}

.cw-unread-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 180px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.cw-unread-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.cw-notice-foot {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

@media (prefers-reduced-motion: reduce) {
  .cw-stagger-item {
    animation: none;
  }

  .cw-notice-card,
  .cw-drawer-tab,
  .cw-copy-btn,
  .cw-copy-check {
    transition: none;
    animation: none;
  }

  .cw-notice-card:hover {
    transform: none;
  }
}
</style>
