<script setup>
import { computed, onErrorCaptured, ref, watch } from 'vue'
import { AlertTriangle, Check, ChevronDown, Copy, LayoutDashboard, RotateCw } from 'lucide-vue-next'
import { useCopyFeedback } from '../../composables/useCopyFeedback'

const props = defineProps({
  resetKey: {
    type: [String, Number],
    default: '',
  },
  title: {
    type: String,
    default: '页面局部加载遇到临时异常',
  },
  description: {
    type: String,
    default: '页面局部加载遇到临时异常，您的数据未受影响。您可以重新加载当前视图，或返回工作台继续操作。',
  },
  reloadLabel: {
    type: String,
    default: '重新加载当前视图',
  },
  homeLabel: {
    type: String,
    default: '返回工作台',
  },
  showHomeAction: {
    type: Boolean,
    default: true,
  },
})

const emit = defineEmits(['recover-home', 'retry', 'captured'])

const hasError = ref(false)
const retryKey = ref(0)
const detailsOpen = ref(false)
const errorMeta = ref(null)

let incidentSeq = 1
const { copied, copy } = useCopyFeedback({ duration: 1800 })

function buildIncidentId() {
  const now = new Date()
  const hh = String(now.getHours()).padStart(2, '0')
  const mm = String(now.getMinutes()).padStart(2, '0')
  const ss = String(now.getSeconds()).padStart(2, '0')
  const seq = String(incidentSeq++).padStart(2, '0')
  const rand = Math.floor(0x1000 + Math.random() * 0xefff)
    .toString(16)
    .toUpperCase()
  return `UI-${hh}${mm}${ss}-${seq}${rand}`
}

function sanitizeIdentifier(raw, fallback = 'ViewSubtree', maxLen = 40) {
  const cleaned = String(raw || '')
    .replace(/https?:\/\/\S+/gi, '')
    .replace(/[A-Za-z]:\\[^\s)]+/g, '')
    .replace(/\/[^\s)]+\.(?:vue|js|ts|mjs)(?::\d+:\d+)?/gi, '')
    .replace(/[^a-zA-Z0-9_\-\u4e00-\u9fa5\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  if (!cleaned) return fallback
  return cleaned.length > maxLen ? `${cleaned.slice(0, maxLen)}…` : cleaned
}

function sanitizeSummary(err) {
  const rawMessage = typeof err === 'string' ? err : String(err?.message || '')
  const trimmed = rawMessage.split(/\r?\n/)[0]?.trim() || ''

  if (
    /Loading chunk|ChunkLoadError|Failed to fetch dynamically imported module|Importing a module script failed/i.test(
      trimmed,
    )
  ) {
    return '当前模块资源暂时未能顺利加载，可能由网络波动或页面版本更新引起，重新加载即可恢复。'
  }

  if (err?.code === 'REQUEST_TIMEOUT') {
    return '请求响应超时，请检查网络连接后重新加载当前视图。'
  }

  if (err?.code === 'NETWORK_ERROR') {
    return '网络连接出现短暂波动，请确认网络畅通后重新加载。'
  }

  if (/[\u4e00-\u9fa5]/.test(trimmed) && !/<[a-z][\s\S]*>/i.test(trimmed)) {
    const cleanZh = trimmed
      .replace(/https?:\/\/\S+/gi, '')
      .replace(/\bat\s+\S+\s*\([^)]*\)/gi, '')
      .trim()
    if (cleanZh) {
      return cleanZh.length > 120 ? `${cleanZh.slice(0, 120)}…` : cleanZh
    }
  }

  const errName = String(err?.name || '')
  if (errName === 'TypeError' || errName === 'ReferenceError' || errName === 'RangeError') {
    return '当前视图在解析页面状态或渲染组件时遇到临时异常，重新加载通常可自动恢复。'
  }

  return '视图渲染过程中发生临时异常，已自动隔离故障区域，避免影响其他功能正常使用。'
}

function resolveComponentTag(instance) {
  const raw =
    instance?.$options?.name ||
    instance?.$options?.__name ||
    instance?.type?.name ||
    instance?.type?.__name ||
    ''
  return sanitizeIdentifier(raw, 'ViewSubtree', 36)
}

function clearBoundaryState() {
  hasError.value = false
  errorMeta.value = null
  detailsOpen.value = false
}

onErrorCaptured((err, instance, info) => {
  const incidentId = buildIncidentId()
  const requestId = typeof err?.requestId === 'string' && err.requestId.trim() ? err.requestId.trim() : ''
  const code = sanitizeIdentifier(err?.code || err?.name || 'RenderException', 'RenderException', 32)
  const lifecycleHook = sanitizeIdentifier(info, 'render', 36)
  const componentTag = resolveComponentTag(instance)
  const timestamp = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  const summary = sanitizeSummary(err)

  const record = {
    incidentId,
    code,
    summary,
    lifecycleHook,
    componentTag,
    timestamp,
    requestId,
  }

  errorMeta.value = record
  hasError.value = true
  detailsOpen.value = false

  emit('captured', record)

  if (import.meta.env.DEV) {
    console.error(`[AppErrorBoundary ${incidentId}] (${componentTag} · ${lifecycleHook})`, err)
  }

  // 阻止异常继续向上冒泡导致整个应用白屏
  return false
})

watch(
  () => props.resetKey,
  (nextVal, prevVal) => {
    if (nextVal !== prevVal && hasError.value) {
      clearBoundaryState()
      retryKey.value += 1
    }
  },
)

const diagnosticRefText = computed(() => {
  const meta = errorMeta.value
  if (!meta) return ''
  const parts = [`ID:${meta.incidentId}`, `TYPE:${meta.code}`, `MOD:${meta.componentTag}`, `HOOK:${meta.lifecycleHook}`]
  if (meta.requestId) parts.push(`REQ:${meta.requestId}`)
  return parts.join(' | ')
})

function handleReload() {
  const prevIncident = errorMeta.value?.incidentId || ''
  clearBoundaryState()
  retryKey.value += 1
  emit('retry', { retryKey: retryKey.value, incidentId: prevIncident })
}

function handleRecoverHome() {
  clearBoundaryState()
  retryKey.value += 1
  emit('recover-home')
}

function handleToggleDetails(event) {
  detailsOpen.value = Boolean(event?.target?.open)
}

function handleCopyDiagnostic() {
  if (!diagnosticRefText.value) return
  copy(diagnosticRefText.value, {
    key: 'error-diagnostic',
    announcementText: '已复制异常标识',
  })
}

defineExpose({
  hasError,
  retryKey,
  reset: handleReload,
})
</script>

<template>
  <div v-if="!hasError" :key="retryKey" class="err-boundary-host">
    <slot />
  </div>

  <section
    v-else
    class="err-boundary-stage"
    role="alert"
    aria-live="assertive"
    aria-labelledby="app-error-boundary-title"
  >
    <article class="err-card">
      <header class="err-card__head">
        <div class="err-card__mark" aria-hidden="true">
          <AlertTriangle :size="19" :stroke-width="1.9" />
        </div>
        <div class="err-card__titles">
          <div class="err-card__kicker-row">
            <span class="err-card__kicker">局部视图保护 · 已隔离异常</span>
            <span v-if="errorMeta?.timestamp" class="err-card__time tabular-nums">
              {{ errorMeta.timestamp }}
            </span>
          </div>
          <h2 id="app-error-boundary-title" class="err-card__title">{{ title }}</h2>
          <p class="err-card__subtitle">{{ description }}</p>
        </div>
      </header>

      <div class="err-card__body">
        <div class="err-summary-box">
          <span class="err-summary-box__label">异常摘要</span>
          <p class="err-summary-box__text">{{ errorMeta?.summary }}</p>
        </div>

        <details class="err-tech-panel" :open="detailsOpen" @toggle="handleToggleDetails">
          <summary class="err-tech-panel__summary">
            <span class="err-tech-panel__summary-text">
              <ChevronDown
                :size="15"
                :stroke-width="2"
                class="err-tech-panel__chevron"
                :class="{ 'is-open': detailsOpen }"
                aria-hidden="true"
              />
              <span>查看技术标识（便于向维护人员反馈）</span>
            </span>
            <code v-if="errorMeta?.incidentId" class="err-tech-panel__id tabular-nums">
              {{ errorMeta.incidentId }}
            </code>
          </summary>

          <div class="err-tech-panel__body">
            <dl class="err-meta-list">
              <div class="err-meta-row">
                <dt class="err-meta-key">事件标识</dt>
                <dd class="err-meta-val tabular-nums">{{ errorMeta?.incidentId || '—' }}</dd>
              </div>
              <div class="err-meta-row">
                <dt class="err-meta-key">异常类别</dt>
                <dd class="err-meta-val">{{ errorMeta?.code || 'RenderException' }}</dd>
              </div>
              <div class="err-meta-row">
                <dt class="err-meta-key">局部模块</dt>
                <dd class="err-meta-val">{{ errorMeta?.componentTag || 'ViewSubtree' }}</dd>
              </div>
              <div class="err-meta-row">
                <dt class="err-meta-key">触发阶段</dt>
                <dd class="err-meta-val">{{ errorMeta?.lifecycleHook || 'render' }}</dd>
              </div>
              <div v-if="errorMeta?.requestId" class="err-meta-row">
                <dt class="err-meta-key">请求追踪号</dt>
                <dd class="err-meta-val tabular-nums">{{ errorMeta.requestId }}</dd>
              </div>
            </dl>

            <div class="err-tech-panel__toolbar">
              <button
                type="button"
                class="ed-btn ed-btn--ghost ed-btn--sm err-copy-btn"
                @click="handleCopyDiagnostic"
              >
                <Check v-if="copied" :size="14" :stroke-width="2.1" aria-hidden="true" />
                <Copy v-else :size="14" :stroke-width="1.9" aria-hidden="true" />
                <span>{{ copied ? '已复制标识' : '复制技术标识' }}</span>
              </button>
            </div>
          </div>
        </details>
      </div>

      <footer class="err-card__foot">
        <span class="err-card__safe-note">
          <span class="err-card__safe-dot" aria-hidden="true" />
          <span>当前会话与已保存数据均未受影响</span>
        </span>

        <div class="err-card__actions">
          <button
            v-if="showHomeAction"
            type="button"
            class="ed-btn ed-btn--outline"
            @click="handleRecoverHome"
          >
            <LayoutDashboard :size="15" :stroke-width="1.9" aria-hidden="true" />
            <span>{{ homeLabel }}</span>
          </button>
          <button type="button" class="ed-btn ed-btn--accent" @click="handleReload">
            <RotateCw :size="15" :stroke-width="2" aria-hidden="true" />
            <span>{{ reloadLabel }}</span>
          </button>
        </div>
      </footer>
    </article>
  </section>
</template>

<style scoped>
.err-boundary-host {
  width: 100%;
  min-width: 0;
}

.err-boundary-stage {
  width: 100%;
  max-width: 680px;
  margin: 28px auto 40px;
  padding: 0 4px;
  animation: errBoundaryReveal 240ms var(--ease-editorial) both;
}

.err-card {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  border-radius: var(--radius-none);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
  box-shadow: var(--shadow-inset-top), var(--shadow-card-rest);
  overflow: hidden;
}

.err-card__head {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 22px 24px 18px;
  background: linear-gradient(180deg, var(--surface-card) 0%, var(--bg-subtle) 100%);
  border-bottom: 1px solid var(--border-default);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
}

.err-card__mark {
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 2px;
  border-radius: var(--radius-none);
  background: linear-gradient(180deg, #FCF8FA 0%, var(--accent-soft) 100%);
  border: 1px solid var(--accent-border);
  box-shadow: var(--shadow-inset-top), var(--shadow-xs);
  color: var(--accent);
}

.err-card__titles {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  flex: 1 1 0%;
}

.err-card__kicker-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
}

.err-card__kicker {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--accent-ink);
  line-height: 1.35;
}

.err-card__time {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}

.err-card__title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 700;
  line-height: 1.32;
  letter-spacing: -0.015em;
  color: var(--ink-primary);
  text-wrap: balance;
}

.err-card__subtitle {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-secondary);
  text-wrap: pretty;
}

.err-card__body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px 24px 22px;
  background-color: var(--surface-card);
}

.err-summary-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px 16px;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-canvas);
  box-shadow: var(--shadow-inset-top);
}

.err-summary-box__label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
}

.err-summary-box__text {
  margin: 0;
  font-size: 14px;
  line-height: 1.62;
  color: var(--ink-primary);
  word-break: break-word;
  overflow-wrap: anywhere;
}

.err-tech-panel {
  border: 1px solid var(--border-default);
  background-color: var(--bg-canvas);
}

.err-tech-panel__summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  padding: 10px 14px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  cursor: pointer;
  user-select: none;
  transition:
    color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial);
}

.err-tech-panel__summary::-webkit-details-marker {
  display: none;
}

.err-tech-panel__summary:hover {
  color: var(--tech-blue);
  background-color: var(--surface-hover);
}

.err-tech-panel[open] .err-tech-panel__summary {
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
  color: var(--tech-blue);
}

.err-tech-panel__summary-text {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.err-tech-panel__chevron {
  flex-shrink: 0;
  transition: transform 180ms var(--ease-editorial);
}

.err-tech-panel__chevron.is-open {
  transform: rotate(180deg);
}

.err-tech-panel__id {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  background-color: var(--surface-elevated);
  border: 1px solid var(--border-default);
  padding: 2px 8px;
}

.err-tech-panel__body {
  padding: 6px 14px 12px;
  background-color: var(--surface-elevated);
}

.err-meta-list {
  margin: 0;
  display: flex;
  flex-direction: column;
}

.err-meta-row {
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 12.5px;
  line-height: 1.5;
}

.err-meta-row:last-child {
  border-bottom: 0;
}

.err-meta-key {
  min-width: 78px;
  flex-shrink: 0;
  font-weight: 600;
  color: var(--ink-muted);
}

.err-meta-val {
  margin: 0;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-primary);
  word-break: break-all;
  overflow-wrap: anywhere;
}

.err-tech-panel__toolbar {
  display: flex;
  justify-content: flex-end;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.err-copy-btn {
  font-size: 12.5px;
}

.err-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 16px;
  padding: 14px 24px;
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-default);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
}

.err-card__safe-note {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.err-card__safe-dot {
  width: 6px;
  height: 6px;
  flex-shrink: 0;
  background-color: var(--jade);
}

.err-card__actions {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

@keyframes errBoundaryReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

@media (max-width: 560px) {
  .err-boundary-stage {
    margin: 16px auto 28px;
    padding: 0;
  }

  .err-card__head,
  .err-card__body {
    padding: 16px;
  }

  .err-card__foot {
    padding: 14px 16px;
    flex-direction: column;
    align-items: stretch;
  }

  .err-card__actions {
    width: 100%;
    flex-direction: column-reverse;
  }

  .err-card__actions > .ed-btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .err-boundary-stage {
    animation: none;
  }

  .err-tech-panel__summary,
  .err-tech-panel__chevron {
    transition-duration: 0.01ms !important;
  }
}
</style>
