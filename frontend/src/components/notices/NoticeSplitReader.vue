<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import {
  Pin, Check, CheckCircle2, Pencil, Trash2, ChevronLeft, ChevronRight,
} from 'lucide-vue-next'
import { prefersReducedMotion, getCappedStaggerMs } from '../../composables/useMotion'
import { formatDateTime, formatShortDate, formatPercent } from '../../utils/format'
import { renderEditorialMarkdown } from '../../utils/markdown'
import StatusBadge from '../ui/StatusBadge.vue'

const props = defineProps({
  notices: { type: Array, required: true },
  selectedNotice: { type: Object, default: null },
  isTeacher: { type: Boolean, default: false },
  canTrackUnread: { type: Boolean, default: false },
  canPublishNotice: { type: Boolean, default: false },
  levelLabelMap: { type: Object, required: true },
  confirmingId: { type: [Number, String, null], default: null },
  remarkValue: { type: String, default: '' },
})

const emit = defineEmits([
  'select-notice',
  'update:remarkValue',
  'confirm-receipt',
  'open-unread',
  'open-edit',
  'open-delete',
])

const queueScrollRef = ref(null)
const docScrollRef = ref(null)
const readingProgress = ref(0)
const docScrollable = ref(false)

const remarkModel = computed({
  get: () => props.remarkValue,
  set: (val) => emit('update:remarkValue', val),
})

const levelBadgeTone = (level) => (level === 'URGENT' ? 'accent' : level === 'IMPORTANT' ? 'brass' : 'tech')
const cardLevelClass = (n) => (n.notice_level === 'URGENT' ? 'is-level-urgent' : n.notice_level === 'IMPORTANT' ? 'is-level-important' : 'is-level-normal')
const barTone = (n) => (n.readRatePct >= 100 ? 'is-jade' : n.readRatePct >= 80 ? 'is-tech' : 'is-accent')
const rateToneText = (n) => (n.readRatePct >= 100 ? 'text-jade' : n.readRatePct >= 80 ? 'text-tech' : 'text-accent')
const isStudentOverdue = (n) => !props.isTeacher && !n.isConfirmed && n.isOverdue
const isAdminOverdue = (n) => props.canTrackUnread && n.isOverdue && n.unreadCount > 0

const queuePendingCount = computed(() =>
  props.notices.filter((n) => !props.isTeacher && n.require_confirm && !n.isConfirmed).length,
)

const selectedNoticeIndex = computed(() => {
  if (!props.selectedNotice) return -1
  return props.notices.findIndex((n) => Number(n.notice_id) === Number(props.selectedNotice.notice_id))
})

const hasPrevNotice = computed(() => selectedNoticeIndex.value > 0)
const hasNextNotice = computed(() => selectedNoticeIndex.value >= 0 && selectedNoticeIndex.value < props.notices.length - 1)
const selectedNoticeHtml = computed(() => renderEditorialMarkdown(props.selectedNotice?.content || ''))
const readingProgressPct = computed(() => Math.round(readingProgress.value * 100))

function getNoticeStaggerStyle(index, stepMs = 30, maxMs = 240) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, stepMs, maxMs)}ms` }
}

function scrollSelectedQueueItemIntoView(noticeId) {
  nextTick(() => {
    const container = queueScrollRef.value
    if (!container || noticeId == null) return
    const target = container.querySelector(`[data-notice-id="${noticeId}"]`)
    if (!target) return
    target.scrollIntoView({ block: 'nearest', behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
  })
}

function selectNotice(notice) {
  if (notice?.notice_id) emit('select-notice', notice)
}

function stepSelectedNotice(delta) {
  const nextIdx = selectedNoticeIndex.value + delta
  if (nextIdx < 0 || nextIdx >= props.notices.length) return
  const nextNotice = props.notices[nextIdx]
  emit('select-notice', nextNotice)
  scrollSelectedQueueItemIntoView(nextNotice.notice_id)
}

let readProgressRaf = 0
let docResizeObserver = null

function computeReadingProgress() {
  const el = docScrollRef.value
  if (!el) {
    docScrollable.value = false
    readingProgress.value = 0
    return
  }
  const maxScroll = el.scrollHeight - el.clientHeight
  if (maxScroll <= 2) {
    docScrollable.value = false
    readingProgress.value = 1
    return
  }
  docScrollable.value = true
  readingProgress.value = Math.min(1, Math.max(0, el.scrollTop / maxScroll))
}

function handleDocScroll() {
  if (readProgressRaf || typeof window === 'undefined') return
  readProgressRaf = window.requestAnimationFrame(() => {
    readProgressRaf = 0
    computeReadingProgress()
  })
}

function disconnectDocObserver() {
  if (docResizeObserver) {
    docResizeObserver.disconnect()
    docResizeObserver = null
  }
}

function observeDocScrollArea() {
  disconnectDocObserver()
  const el = docScrollRef.value
  if (!el || typeof ResizeObserver === 'undefined') return
  docResizeObserver = new ResizeObserver(() => computeReadingProgress())
  docResizeObserver.observe(el)
  if (el.firstElementChild) docResizeObserver.observe(el.firstElementChild)
}

function handleDocSwapEntered() {
  observeDocScrollArea()
  if (docScrollRef.value) docScrollRef.value.scrollTop = 0
  computeReadingProgress()
}

watch(docScrollRef, (el) => {
  if (el) {
    observeDocScrollArea()
    computeReadingProgress()
  } else {
    disconnectDocObserver()
    docScrollable.value = false
    readingProgress.value = 0
  }
})

watch(
  () => [props.selectedNotice?.notice_id, props.selectedNotice?.isConfirmed],
  ([nextId], [prevId]) => {
    nextTick(() => {
      observeDocScrollArea()
      if (nextId !== prevId && docScrollRef.value) docScrollRef.value.scrollTop = 0
      computeReadingProgress()
    })
  },
  { flush: 'post' },
)

onBeforeUnmount(() => {
  disconnectDocObserver()
  if (readProgressRaf && typeof window !== 'undefined') {
    window.cancelAnimationFrame(readProgressRaf)
    readProgressRaf = 0
  }
})

defineExpose({ scrollSelectedQueueItemIntoView })
</script>

<template>
  <div class="split-reader-shell">
    <aside class="split-queue-pane" aria-label="通知队列列表">
      <div class="split-queue-head">
        <div class="split-queue-head-left">
          <span class="split-queue-heading">通知目录</span>
          <Transition name="receipt-chip-swap" mode="out-in">
            <StatusBadge
              v-if="!isTeacher && queuePendingCount > 0"
              key="queue-pending"
              tone="accent"
              dot
              mono
              size="sm"
              :label="`待签 ${queuePendingCount}`"
            />
          </Transition>
        </div>
        <span class="split-queue-count mono-meta text-muted">{{ notices.length }} 条</span>
      </div>
      <div ref="queueScrollRef" class="split-queue-scroll">
        <button
          v-for="(n, idx) in notices"
          :key="n.notice_id"
          :data-notice-id="n.notice_id"
          type="button"
          class="split-queue-item queue-stagger-in"
          :class="[
            cardLevelClass(n),
            {
              'is-selected': selectedNotice && Number(selectedNotice.notice_id) === Number(n.notice_id),
              'is-pending-unread': !isTeacher && n.require_confirm && !n.isConfirmed,
            },
          ]"
          :style="getNoticeStaggerStyle(idx, 30, 240)"
          :aria-current="selectedNotice && Number(selectedNotice.notice_id) === Number(n.notice_id) ? 'true' : undefined"
          @click="selectNotice(n)"
        >
          <div class="split-queue-top">
            <div class="split-queue-badges">
              <Transition name="unread-dot-fade">
                <span
                  v-if="!isTeacher && n.require_confirm && !n.isConfirmed"
                  class="split-unread-dot"
                  title="待确认收到"
                  aria-label="待确认"
                />
              </Transition>
              <StatusBadge
                :tone="levelBadgeTone(n.notice_level)"
                :label="n.notice_level === 'URGENT' ? '紧急' : n.notice_level === 'IMPORTANT' ? '重要' : '常规'"
                size="sm"
              />
              <StatusBadge v-if="n.is_pinned" tone="accent" size="sm"><Pin :size="10" aria-hidden="true" />置顶</StatusBadge>
            </div>
            <span class="split-queue-state mono-meta">
              <Transition name="receipt-chip-swap" mode="out-in">
                <template v-if="!isTeacher">
                  <span v-if="n.isConfirmed" key="confirmed" class="text-jade">已确认</span>
                  <span v-else-if="n.require_confirm" key="pending" :class="n.isOverdue ? 'text-danger' : 'text-accent'">
                    {{ n.isOverdue ? '已逾期' : '待确认' }}
                  </span>
                  <span v-else key="info" class="text-muted">传阅</span>
                </template>
                <span v-else key="teacher-ratio" :class="rateToneText(n)">{{ n.readCount }}/{{ n.totalTarget }}</span>
              </Transition>
            </span>
          </div>

          <div class="split-queue-title" :title="n.title">{{ n.title }}</div>

          <div class="split-queue-meta">
            <span class="split-queue-issuer" :title="n.publisherName">{{ n.publisherName }}</span>
            <span class="split-meta-sep" aria-hidden="true">·</span>
            <span class="split-queue-date mono-meta" :title="`发布时间：${formatDateTime(n.published_at)}`">{{ formatShortDate(n.published_at) }}</span>
            <template v-if="n.require_confirm && n.confirm_deadline">
              <span class="split-meta-sep" aria-hidden="true">·</span>
              <span
                class="split-queue-deadline mono-meta"
                :class="(isStudentOverdue(n) || isAdminOverdue(n)) ? 'is-overdue' : ''"
                :title="`确认截止：${formatDateTime(n.confirm_deadline)}`"
              >
                截止 {{ formatShortDate(n.confirm_deadline) }}
              </span>
            </template>
          </div>
        </button>
      </div>
    </aside>

    <article v-if="selectedNotice" class="split-doc-pane" aria-label="通知正文阅读窗格">
      <div
        class="split-reading-progress"
        :class="{ 'is-complete': !docScrollable || readingProgress >= 0.995, 'is-static-full': !docScrollable }"
        aria-hidden="true"
      >
        <span
          class="split-reading-progress-fill"
          :style="{ '--read-progress': readingProgress.toFixed(4) }"
        />
      </div>

      <div ref="docScrollRef" class="split-doc-scroll" @scroll.passive="handleDocScroll">
        <Transition name="notice-doc-swap" mode="out-in" @after-enter="handleDocSwapEntered">
          <div :key="selectedNotice.notice_id" class="split-doc-sticky">
            <div class="split-doc-toolbar">
              <div class="split-doc-pos">
                <span class="mono-meta text-muted whitespace-nowrap">第 {{ selectedNoticeIndex + 1 }} / {{ notices.length }} 条</span>
                <span class="ed-tag is-muted split-doc-cat" :title="selectedNotice.category_tag">{{ selectedNotice.category_tag }}</span>
                <span
                  v-if="docScrollable"
                  class="split-read-pill mono-meta tabular-nums"
                  :class="{ 'is-done': readingProgress >= 0.995 }"
                >
                  {{ readingProgress >= 0.995 ? '已读全文' : `阅读 ${readingProgressPct}%` }}
                </span>
              </div>
              <div class="split-doc-stepper">
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="!hasPrevNotice" @click="stepSelectedNotice(-1)">
                  <ChevronLeft :size="14" aria-hidden="true" /><span>上一条</span>
                </button>
                <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" :disabled="!hasNextNotice" @click="stepSelectedNotice(1)">
                  <span>下一条</span><ChevronRight :size="14" aria-hidden="true" />
                </button>
              </div>
            </div>

            <header class="split-doc-header">
              <div class="split-doc-badges">
                <StatusBadge :tone="levelBadgeTone(selectedNotice.notice_level)" :label="levelLabelMap[selectedNotice.notice_level] || '常规通知'" size="sm" />
                <StatusBadge v-if="selectedNotice.is_pinned" tone="accent" size="sm"><Pin :size="11" aria-hidden="true" />置顶必读</StatusBadge>
                <Transition name="receipt-chip-swap" mode="out-in">
                  <template v-if="!isTeacher">
                    <StatusBadge v-if="selectedNotice.isConfirmed" key="doc-confirmed" tone="jade" dot label="已确认收到" size="sm" />
                    <StatusBadge
                      v-else-if="selectedNotice.require_confirm"
                      key="doc-pending"
                      :tone="selectedNotice.isOverdue ? 'accent' : 'brass'"
                      dot
                      :label="selectedNotice.isOverdue ? '已逾期待签' : '待确认收到'"
                      size="sm"
                    />
                    <StatusBadge v-else key="doc-info" tone="muted" label="普通传阅" size="sm" />
                  </template>
                  <StatusBadge
                    v-else
                    key="doc-teacher"
                    :tone="selectedNotice.unreadCount === 0 ? 'jade' : 'accent'"
                    dot
                    :label="selectedNotice.unreadCount === 0 ? '全员已读' : `待签 ${selectedNotice.unreadCount} 人`"
                    size="sm"
                  />
                </Transition>
              </div>

              <h2 class="split-doc-title">{{ selectedNotice.title }}</h2>

              <div class="split-doc-byline">
                <span>发布人：<strong class="byline-author">{{ selectedNotice.publisherName }}</strong></span>
                <span class="text-muted" aria-hidden="true">·</span>
                <span>发布时间：<span class="mono-meta">{{ formatDateTime(selectedNotice.published_at) }}</span></span>
                <template v-if="selectedNotice.require_confirm && selectedNotice.confirm_deadline">
                  <span class="text-muted" aria-hidden="true">·</span>
                  <span class="byline-deadline" :class="(isStudentOverdue(selectedNotice) || isAdminOverdue(selectedNotice)) ? 'is-overdue' : ''">
                    确认截止：<span class="mono-meta">{{ formatDateTime(selectedNotice.confirm_deadline) }}</span>
                  </span>
                </template>
              </div>
            </header>

            <div class="split-doc-body md-prose" v-html="selectedNoticeHtml" />

            <Transition name="receipt-state-swap" mode="out-in">
              <div v-if="!isTeacher && !selectedNotice.isConfirmed" key="confirm-form" class="split-confirm-box">
                <div class="split-confirm-fields">
                  <label :for="`split-remark-${selectedNotice.notice_id}`" class="sr-only">确认回执附言</label>
                  <input
                    :id="`split-remark-${selectedNotice.notice_id}`"
                    v-model="remarkModel"
                    name="split_confirm_remark"
                    type="text"
                    autocomplete="off"
                    class="ed-input split-remark-input"
                    placeholder="回执附言（选填，例如：收到，将按时提交材料…）"
                    :disabled="confirmingId === selectedNotice.notice_id"
                    @keyup.enter.prevent="emit('confirm-receipt', selectedNotice)"
                  />
                  <button
                    type="button"
                    class="ed-btn ed-btn--accent"
                    :disabled="confirmingId === selectedNotice.notice_id"
                    :aria-busy="confirmingId === selectedNotice.notice_id"
                    @click="emit('confirm-receipt', selectedNotice)"
                  >
                    <Check :size="15" aria-hidden="true" />
                    <span>{{ confirmingId === selectedNotice.notice_id ? '确认提交中…' : '确认收到通知' }}</span>
                  </button>
                </div>
              </div>

              <div v-else-if="!isTeacher && selectedNotice.isConfirmed" key="confirm-done" class="reader-receipt-note" role="status">
                <span class="receipt-seal-icon" aria-hidden="true">
                  <CheckCircle2 :size="16" />
                </span>
                <div class="receipt-copy">
                  <strong class="receipt-title">已确认收到通知</strong>
                  <span v-if="selectedNotice.myReadTime" class="receipt-time mono-meta tabular-nums">
                    签收时间 {{ formatDateTime(selectedNotice.myReadTime) }}
                  </span>
                </div>
                <span class="receipt-seal-stamp mono-meta" translate="no">已签收 · VERIFIED</span>
              </div>
            </Transition>

            <footer v-if="canTrackUnread || canPublishNotice" class="split-admin-bar">
              <div class="split-admin-progress">
                <div class="progress-meta mono-meta">
                  <span class="cell-strong">全班签收 {{ selectedNotice.readCount }} / {{ selectedNotice.totalTarget }} 人</span>
                  <span :class="rateToneText(selectedNotice)">{{ formatPercent(selectedNotice.readRatePct) }}</span>
                </div>
                <div class="ed-bar-track">
                  <div class="ed-bar-fill" :class="barTone(selectedNotice)" :style="{ width: `${Math.min(100, selectedNotice.readRatePct)}%` }" />
                </div>
              </div>

              <div class="split-admin-actions">
                <button v-if="canTrackUnread" type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="emit('open-unread', selectedNotice)">
                  {{ selectedNotice.unreadCount > 0 ? `查看未读名单 (${selectedNotice.unreadCount})` : '查看未读名单' }}
                </button>
                <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--ghost ed-btn--sm" @click="emit('open-edit', selectedNotice)">
                  <Pencil :size="13" aria-hidden="true" /><span>编辑</span>
                </button>
                <button v-if="canPublishNotice" type="button" class="ed-btn ed-btn--ghost ed-btn--sm btn-danger-ghost" @click="emit('open-delete', selectedNotice)">
                  <Trash2 :size="13" aria-hidden="true" /><span>删除</span>
                </button>
              </div>
            </footer>
          </div>
        </Transition>
      </div>

      <div class="split-doc-footer" aria-label="通知阅读底栏">
        <div class="split-doc-footer-meta mono-meta">
          <span>{{ selectedNotice.category_tag }}</span>
          <span class="split-doc-footer-sep" aria-hidden="true">·</span>
          <span>{{ selectedNotice.require_confirm ? '需签收回执' : '常规传阅' }}</span>
          <span class="split-doc-footer-hint">
            <span class="split-doc-footer-sep" aria-hidden="true">·</span>
            <span>按 <kbd class="split-kbd">/</kbd> 快速检索通知</span>
          </span>
        </div>
        <div class="split-doc-footer-nav">
          <button
            type="button"
            class="split-footer-step-btn"
            :disabled="!hasPrevNotice"
            @click="stepSelectedNotice(-1)"
          >
            <ChevronLeft :size="13" aria-hidden="true" />
            <span>上一条</span>
          </button>
          <span class="split-doc-footer-index mono-meta tabular-nums">
            {{ selectedNoticeIndex + 1 }}/{{ notices.length }}
          </span>
          <button
            type="button"
            class="split-footer-step-btn"
            :disabled="!hasNextNotice"
            @click="stepSelectedNotice(1)"
          >
            <span>下一条</span>
            <ChevronRight :size="13" aria-hidden="true" />
          </button>
        </div>
      </div>
    </article>
  </div>
</template>

<style scoped>
.split-reader-shell {
  display: grid;
  grid-template-columns: minmax(320px, 37%) minmax(0, 63%);
  align-items: start;
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  min-width: 0;
}

.split-queue-pane {
  display: flex;
  flex-direction: column;
  max-height: min(calc(72vh + 45px), 765px);
  min-width: 0;
  background-color: var(--bg-canvas);
  border-right: 1px solid var(--border-default);
}

.split-queue-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-shrink: 0;
  padding: 12px 16px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
  min-width: 0;
}

.split-queue-head-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.split-queue-heading {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
  letter-spacing: 0.03em;
  white-space: nowrap;
}

.split-queue-count,
.split-doc-cat {
  flex-shrink: 0;
  white-space: nowrap;
}

.split-queue-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scroll-behavior: smooth;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px;
}

.queue-stagger-in {
  animation: noticeStaggerReveal 280ms var(--ease-out-expo) both;
  animation-delay: var(--stagger-delay, 0ms);
}

@keyframes noticeStaggerReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.split-queue-item {
  --queue-accent: var(--tech-blue);
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
  width: 100%;
  min-width: 0;
  text-align: left;
  padding: 13px 15px;
  background-color: var(--surface-card);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--shadow-inset-top);
  display: flex;
  flex-direction: column;
  gap: 7px;
  cursor: pointer;
  transition:
    transform 190ms var(--ease-out-expo),
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 200ms var(--ease-editorial);
}

.split-queue-item.is-level-urgent {
  --queue-accent: var(--accent);
}

.split-queue-item.is-level-important {
  --queue-accent: var(--brass);
}

.split-queue-item::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background-color: var(--queue-accent);
  transform: scaleX(0);
  transform-origin: left center;
  transition: transform 240ms var(--ease-out-expo);
}

.split-queue-item::after {
  content: '';
  position: absolute;
  top: 7px;
  right: 7px;
  width: 5px;
  height: 5px;
  background-color: var(--queue-accent);
  opacity: 0;
  transform: scale(0.4);
  transition:
    opacity 180ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.split-queue-item.is-pending-unread {
  --queue-accent: var(--accent);
  background-color: var(--accent-soft);
  border-color: var(--accent-border);
}

.split-queue-item.is-pending-unread::before {
  transform: scaleX(0.35);
}

.split-queue-item:hover {
  transform: translate3d(0, -1.5px, 0);
  background-color: var(--surface-hover);
  border-color: var(--border-default);
  box-shadow: var(--shadow-inset-top), var(--shadow-sm);
}

.split-queue-item:hover::before {
  transform: scaleX(1);
}

.split-queue-item:active {
  transform: translate3d(0, 0, 0) scale(0.992);
}

.split-queue-item.is-selected {
  background-color: var(--tech-blue-soft);
  border-color: var(--tech-blue);
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--tech-blue),
    var(--shadow-sm);
}

.split-queue-item.is-selected::before {
  background-color: var(--tech-blue);
  transform: scaleX(1);
}

.split-queue-item.is-selected::after {
  background-color: var(--tech-blue);
  opacity: 1;
  transform: scale(1);
}

.split-queue-item.is-selected.is-pending-unread {
  background-color: var(--accent-soft);
  border-color: var(--accent);
  box-shadow:
    var(--shadow-inset-top),
    inset 0 -2px 0 var(--accent),
    var(--shadow-sm);
}

.split-queue-item.is-selected.is-pending-unread::before,
.split-queue-item.is-selected.is-pending-unread::after {
  background-color: var(--accent);
}

.split-queue-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.split-queue-badges {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  min-width: 0;
  flex: 1;
}

.split-queue-badges :deep(.status-badge) {
  flex-shrink: 0;
  white-space: nowrap;
}

.split-unread-dot {
  width: 8px;
  height: 8px;
  background-color: var(--accent);
  outline: 2px solid rgba(122, 12, 53, 0.16);
  outline-offset: 0;
  flex-shrink: 0;
  transform-origin: center;
}

.unread-dot-fade-enter-active,
.unread-dot-fade-leave-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.unread-dot-fade-enter-from,
.unread-dot-fade-leave-to {
  opacity: 0;
  transform: scale(0.25);
}

.receipt-chip-swap-enter-active {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.receipt-chip-swap-leave-active {
  transition:
    opacity 110ms var(--ease-in-fast),
    transform 110ms var(--ease-in-fast);
}

.receipt-chip-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 3px, 0);
}

.receipt-chip-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -3px, 0);
}

.receipt-state-swap-enter-active {
  transition:
    opacity 260ms var(--ease-out-expo),
    transform 300ms var(--ease-out-expo);
}

.receipt-state-swap-leave-active {
  transition:
    opacity 130ms var(--ease-in-fast),
    transform 130ms var(--ease-in-fast);
}

.receipt-state-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.receipt-state-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.notice-doc-swap-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-editorial);
}

.notice-doc-swap-leave-active {
  transition:
    opacity 115ms var(--ease-in-fast),
    transform 115ms var(--ease-in-fast);
}

.notice-doc-swap-enter-from {
  opacity: 0;
  transform: translate3d(0, 8px, 0);
}

.notice-doc-swap-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.split-queue-state {
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.split-queue-title {
  min-width: 0;
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.44;
  color: var(--ink-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: break-word;
  transition: color 180ms var(--ease-editorial);
}

.split-queue-item.is-pending-unread .split-queue-title {
  font-weight: 700;
}

.split-queue-item.is-selected .split-queue-title {
  font-weight: 700;
  color: var(--tech-blue);
}

.split-queue-meta {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
  min-width: 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.split-queue-issuer {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 600;
  color: var(--ink-secondary);
}

.split-meta-sep,
.split-queue-date,
.split-queue-deadline {
  flex-shrink: 0;
  white-space: nowrap;
}

.split-queue-deadline,
.byline-deadline {
  font-weight: 600;
  color: var(--brass);
}

.split-queue-deadline.is-overdue,
.byline-deadline.is-overdue {
  color: var(--accent);
}

.split-doc-pane {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 440px;
  max-height: min(calc(72vh + 45px), 765px);
  background-color: var(--surface-card);
  border-bottom: 1px solid var(--border-default);
  margin-bottom: -1px;
  min-width: 0;
}

.split-reading-progress {
  position: relative;
  z-index: 4;
  flex-shrink: 0;
  width: 100%;
  height: 3px;
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-subtle);
  overflow: hidden;
}

.split-reading-progress-fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  transform: scaleX(var(--read-progress, 0));
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 52%, var(--brass-bright) 100%);
  transition:
    transform 120ms var(--ease-editorial),
    opacity 200ms var(--ease-editorial);
}

.split-reading-progress.is-complete:not(.is-static-full) .split-reading-progress-fill {
  background: linear-gradient(90deg, var(--jade) 0%, var(--jade-bright) 100%);
}

.split-reading-progress.is-static-full .split-reading-progress-fill {
  opacity: 0.45;
}

.split-read-pill {
  padding: 1px 7px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial);
}

.split-read-pill.is-done {
  background-color: var(--jade-soft);
  border-color: var(--jade-border);
  color: var(--jade);
}

.split-doc-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 22px 26px 26px;
}

.split-doc-sticky {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.split-doc-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-subtle);
  min-width: 0;
}

.split-doc-pos {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.split-doc-stepper,
.split-admin-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.split-doc-header {
  display: flex;
  flex-direction: column;
  gap: 11px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-default);
}

.split-doc-badges {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.split-doc-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 23px;
  font-weight: 700;
  line-height: 1.34;
  color: var(--ink-primary);
  overflow-wrap: break-word;
}

.split-doc-byline {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.byline-author {
  font-weight: 600;
  color: var(--tech-blue);
}

.split-doc-body {
  padding-bottom: 8px;
  max-width: 72ch;
  overflow-wrap: break-word;
}

.split-doc-body :deep(.md-p:last-child) {
  margin-bottom: 0;
}

.split-confirm-box {
  padding: 15px 18px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
}

.split-confirm-fields {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.split-remark-input {
  flex: 1 1 240px;
  min-width: 0;
  background-color: var(--surface-card);
}

.reader-receipt-note {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 13px 16px;
  background-color: var(--jade-soft);
  background-image: linear-gradient(120deg, rgba(255, 255, 255, 0.45) 0%, rgba(31, 106, 88, 0.05) 100%);
  border: 1px solid var(--jade-border);
  box-shadow:
    var(--shadow-inset-top),
    0 6px 16px -10px rgba(31, 106, 88, 0.24);
  color: var(--jade);
}

.reader-receipt-note::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--jade) 0%, var(--jade-bright) 100%);
  transform-origin: left center;
  animation: receiptRuleDraw 400ms var(--ease-out-expo) both;
}

.receipt-seal-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  background-color: var(--jade);
  color: var(--ink-on-brand);
  flex-shrink: 0;
  animation: receiptIconSettle 300ms var(--ease-out-expo) 40ms both;
}

.receipt-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1 1 auto;
}

.receipt-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--jade);
}

.receipt-time {
  font-size: 12px;
  color: var(--ink-secondary);
}

.receipt-seal-stamp {
  padding: 3px 9px;
  border: 1px solid var(--jade);
  outline: 1px solid rgba(31, 106, 88, 0.28);
  outline-offset: -3px;
  background-color: var(--surface-card);
  color: var(--jade);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  white-space: nowrap;
  flex-shrink: 0;
  animation: receiptStampSettle 360ms var(--ease-out-expo) 80ms both;
}

@keyframes receiptRuleDraw {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

@keyframes receiptIconSettle {
  from {
    opacity: 0;
    transform: scale(0.84);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes receiptStampSettle {
  from {
    opacity: 0;
    transform: translate3d(0, -6px, 0) scale(1.14);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) scale(1);
  }
}

.split-admin-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px 18px;
  flex-wrap: wrap;
  padding: 14px 18px;
  background-color: var(--bg-canvas);
  border: 1px solid var(--border-default);
}

.split-admin-progress {
  flex: 1 1 220px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.progress-meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  font-size: 12px;
  white-space: nowrap;
}

.cell-strong {
  font-weight: 600;
  color: var(--ink-primary);
}

.btn-danger-ghost:hover:not(:disabled) {
  background-color: var(--danger-soft);
  border-color: var(--danger-border);
  color: var(--danger);
}

.split-doc-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
  flex-wrap: wrap;
  flex-shrink: 0;
  padding: 10px 26px;
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-subtle);
  min-width: 0;
}

.split-doc-footer-meta {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  min-width: 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.split-doc-footer-hint {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.split-doc-footer-sep {
  opacity: 0.6;
}

.split-kbd {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
}

.split-doc-footer-nav {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.split-doc-footer-index {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.split-footer-step-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  min-height: 26px;
  padding: 2px 8px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial);
}

.split-footer-step-btn:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.split-footer-step-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

@media (min-width: 1240px) {
  .split-doc-scroll {
    padding: 24px 32px 28px;
  }
  .split-doc-footer {
    padding: 10px 32px;
  }
}

@media (max-width: 1120px) {
  .split-reader-shell {
    grid-template-columns: minmax(0, 1fr);
  }
  .split-queue-pane {
    max-height: none;
    border-right: none;
    border-bottom: 1px solid var(--border-default);
  }
  .split-queue-scroll {
    max-height: 320px;
  }
  .split-doc-pane {
    min-height: 0;
    max-height: none;
    border-bottom: none;
    margin-bottom: 0;
  }
  .split-reading-progress {
    display: none;
  }
  .split-doc-scroll {
    overflow-y: visible;
  }
}

@media (max-width: 680px) {
  .split-doc-scroll {
    padding: 18px 16px;
  }
  .split-doc-footer {
    padding: 10px 16px;
  }
  .split-doc-footer-hint {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .queue-stagger-in,
  .reader-receipt-note::before,
  .receipt-seal-icon,
  .receipt-seal-stamp {
    animation: none;
  }
  .split-queue-item,
  .split-queue-item::before,
  .split-queue-item::after,
  .split-queue-title,
  .split-reading-progress-fill,
  .split-read-pill,
  .split-footer-step-btn,
  .unread-dot-fade-enter-active,
  .unread-dot-fade-leave-active,
  .receipt-chip-swap-enter-active,
  .receipt-chip-swap-leave-active,
  .receipt-state-swap-enter-active,
  .receipt-state-swap-leave-active,
  .notice-doc-swap-enter-active,
  .notice-doc-swap-leave-active {
    transition-duration: 0.01ms !important;
  }
  .split-queue-item:hover,
  .split-queue-item:active {
    transform: none;
  }
  .notice-doc-swap-enter-from,
  .notice-doc-swap-leave-to,
  .receipt-chip-swap-enter-from,
  .receipt-chip-swap-leave-to,
  .receipt-state-swap-enter-from,
  .receipt-state-swap-leave-to,
  .unread-dot-fade-enter-from,
  .unread-dot-fade-leave-to {
    transform: none;
  }
  .split-queue-scroll {
    scroll-behavior: auto;
  }
}
</style>
