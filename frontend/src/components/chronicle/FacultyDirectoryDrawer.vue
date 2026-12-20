<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { Search, MapPin, Mail, Phone, Copy, Check, GraduationCap, Compass } from 'lucide-vue-next'
import { pushToast } from '../../api/client'
import { useCurrentUser } from '../../composables/useCurrentUser'
import { copyToClipboard } from '../../utils/format'
import BaseDrawer from '../ui/BaseDrawer.vue'
import StatusBadge from '../ui/StatusBadge.vue'
import EmptyState from '../ui/EmptyState.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  teachers: { type: Array, default: () => [] },
  className: { type: String, default: '' },
  currentClassId: { type: [Number, String], default: null },
  myMentorTeacherId: { type: [Number, String], default: null },
})

const emit = defineEmits(['update:modelValue'])

const { isStudent } = useCurrentUser()

const searchInputRef = ref(null)
const searchQuery = ref('')
const roleFilter = ref('ALL')
const copiedKey = ref('')
const copyAnnouncement = ref('')
let copyResetTimer = null
let isUnmounted = false

const teachersList = computed(() => (Array.isArray(props.teachers) ? props.teachers : []))

const normalizedMyMentorId = computed(() => {
  const n = Number(props.myMentorTeacherId)
  return Number.isFinite(n) && n > 0 ? n : null
})

const normalizedCurrentClassId = computed(() => {
  const n = Number(props.currentClassId)
  return Number.isFinite(n) && n > 0 ? n : null
})

function normalizeRoleType(teacher) {
  return String(teacher?.role_type || '').trim().toUpperCase()
}

function isLeadRole(teacher) {
  const rt = normalizeRoleType(teacher)
  return rt === 'COUNSELOR' || rt === 'HEAD_TEACHER'
}

function isMyMentor(teacher) {
  if (!normalizedMyMentorId.value) return false
  return Number(teacher?.teacher_id) === normalizedMyMentorId.value
}

function isCurrentClassHead(teacher) {
  if (normalizeRoleType(teacher) !== 'HEAD_TEACHER') return false
  if (!normalizedCurrentClassId.value) return false
  return Number(teacher?.class_id) === normalizedCurrentClassId.value
}

function getRoleBadgeMeta(teacher) {
  const rt = normalizeRoleType(teacher)
  if (rt === 'COUNSELOR') return { label: '专职辅导员', tone: 'tech', monoCls: 'is-tech' }
  if (rt === 'HEAD_TEACHER') return { label: '班主任', tone: 'brass', monoCls: 'is-brass' }
  return { label: '学业导师', tone: 'muted', monoCls: 'is-slate' }
}

function parseResearchTags(raw) {
  return String(raw || '')
    .split(/[、,，;；/]+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 5)
}

function maskPhoneForStudent(rawPhone) {
  const text = String(rawPhone || '').trim()
  if (!text) return ''
  if (text.includes('*')) return text
  const compact = text.replace(/\s+/g, '')
  if (compact.length >= 7) return `${compact.slice(0, 3)}****${compact.slice(-4)}`
  if (compact.length >= 4) return `${compact.slice(0, 2)}**${compact.slice(-2)}`
  return '****'
}

function formatDisplayPhone(teacher) {
  const raw = String(teacher?.phone || '').trim()
  if (!raw) return ''
  return isStudent.value ? maskPhoneForStudent(raw) : raw
}

function getInitial(name) {
  return Array.from(String(name || '').trim())[0] || '师'
}

const leadCount = computed(() => teachersList.value.filter((t) => isLeadRole(t)).length)
const advisorCount = computed(() => teachersList.value.filter((t) => !isLeadRole(t)).length)

const filterTabs = computed(() => [
  { key: 'ALL', label: `全部 (${teachersList.value.length})` },
  { key: 'LEADS', label: `辅导员与班主任 (${leadCount.value})` },
  { key: 'ADVISOR', label: `学业导师 (${advisorCount.value})` },
])

const drawerSubtitle = computed(() => {
  const parts = []
  if (props.className) parts.push(props.className)
  parts.push(`共 ${teachersList.value.length} 位导师`)
  return parts.join(' · ')
})

function sortWeight(teacher) {
  if (isMyMentor(teacher)) return 0
  const rt = normalizeRoleType(teacher)
  if (rt === 'COUNSELOR') return 1
  if (isCurrentClassHead(teacher)) return 2
  if (rt === 'HEAD_TEACHER') return 3
  return 4
}

const filteredTeachers = computed(() => {
  const kw = searchQuery.value.trim().toLowerCase()
  const base = teachersList.value.filter((t) => {
    if (roleFilter.value === 'LEADS' && !isLeadRole(t)) return false
    if (roleFilter.value === 'ADVISOR' && isLeadRole(t)) return false
    if (!kw) return true
    const haystack = [
      t.real_name,
      t.title_name,
      t.role_label,
      getRoleBadgeMeta(t).label,
      t.research_area,
      t.office_room,
      t.teacher_no,
      t.email,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return haystack.includes(kw)
  })

  return [...base].sort((a, b) => {
    const wa = sortWeight(a)
    const wb = sortWeight(b)
    if (wa !== wb) return wa - wb
    const mcDiff = Number(b.mentee_count || 0) - Number(a.mentee_count || 0)
    if (wa >= 4 && mcDiff !== 0) return mcDiff
    return Number(a.teacher_id || 0) - Number(b.teacher_id || 0)
  })
})

function clearCopyState() {
  if (copyResetTimer) {
    clearTimeout(copyResetTimer)
    copyResetTimer = null
  }
  copiedKey.value = ''
  copyAnnouncement.value = ''
}

async function handleCopy(teacher, kind, rawValue, labelText) {
  const val = String(rawValue || '').trim()
  if (!val) return
  const ok = await copyToClipboard(val)
  if (isUnmounted || !props.modelValue) return
  const key = `${teacher.teacher_id}-${kind}`
  if (ok) {
    if (copyResetTimer) clearTimeout(copyResetTimer)
    copiedKey.value = key
    copyAnnouncement.value = `已复制 ${teacher.real_name} 的${labelText}`
    copyResetTimer = setTimeout(() => {
      copyResetTimer = null
      copiedKey.value = ''
      copyAnnouncement.value = ''
    }, 1800)
    pushToast({
      type: 'success',
      title: `已复制${labelText}`,
      message: `${teacher.real_name}：${val}`,
    })
  } else {
    pushToast({
      type: 'warning',
      title: '复制失败',
      message: '未能自动复制，请手动选中复制',
    })
  }
}

function handleSearchEsc(event) {
  if (!searchQuery.value) return
  event.stopPropagation()
  searchQuery.value = ''
}

function clearSearch() {
  searchQuery.value = ''
  searchInputRef.value?.focus({ preventScroll: true })
}

function resetFilters() {
  searchQuery.value = ''
  roleFilter.value = 'ALL'
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) clearCopyState()
  },
)

onBeforeUnmount(() => {
  isUnmounted = true
  clearCopyState()
})
</script>

<template>
  <BaseDrawer
    :model-value="modelValue"
    title="指导教师档案与联系方式"
    :subtitle="drawerSubtitle"
    width="680px"
    aria-label="指导教师档案与联系方式"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="fd-shell">
      <span class="sr-only" aria-live="polite">{{ copyAnnouncement }}</span>
      <div class="fd-controls">
        <div class="search-wrap fd-search-wrap">
          <label for="faculty-directory-search" class="sr-only">按姓名、职称、研究方向或办公室检索</label>
          <Search :size="14" class="search-icon" aria-hidden="true" />
          <input
            id="faculty-directory-search"
            ref="searchInputRef"
            v-model="searchQuery"
            type="text"
            autocomplete="off"
            class="ed-input search-input fd-search-input"
            :class="{ 'has-clear': Boolean(searchQuery) }"
            placeholder="搜姓名、职称、方向、邮箱或办公室"
            aria-label="按姓名、职称、研究方向或办公室检索"
            @keydown.esc="handleSearchEsc"
          />
          <button
            v-if="searchQuery"
            type="button"
            class="fd-clear-btn mono-meta"
            aria-label="清空检索关键词"
            @click="clearSearch"
          >
            清空
          </button>
        </div>

        <div class="fd-filter-row">
          <div class="fd-pill-group" role="tablist" aria-label="导师角色筛选">
            <button
              v-for="tab in filterTabs"
              :key="tab.key"
              type="button"
              role="tab"
              class="fd-pill"
              :class="{ 'is-active': roleFilter === tab.key }"
              :aria-selected="roleFilter === tab.key"
              @click="roleFilter = tab.key"
            >
              {{ tab.label }}
            </button>
          </div>
          <span class="fd-count-meta mono-meta">
            匹配 {{ filteredTeachers.length }}/{{ teachersList.length }} 位
          </span>
        </div>
      </div>

      <div v-if="filteredTeachers.length" class="fd-card-list">
        <article
          v-for="t in filteredTeachers"
          :key="t.teacher_id"
          class="faculty-card"
          :class="{
            'is-my-mentor': isMyMentor(t),
            'is-counselor': !isMyMentor(t) && normalizeRoleType(t) === 'COUNSELOR',
            'is-head': !isMyMentor(t) && isCurrentClassHead(t),
          }"
        >
          <header class="fc-head">
            <div class="fc-identity">
              <span
                class="fc-monogram"
                :class="isMyMentor(t) ? 'is-accent' : getRoleBadgeMeta(t).monoCls"
                aria-hidden="true"
              >
                {{ getInitial(t.real_name) }}
              </span>
              <div class="fc-id-text">
                <div class="fc-name-row">
                  <h3 class="fc-name">{{ t.real_name }}</h3>
                  <span v-if="t.title_name" class="fc-title">{{ t.title_name }}</span>
                  <StatusBadge
                    class="fc-role-badge"
                    :tone="getRoleBadgeMeta(t).tone"
                    :label="isCurrentClassHead(t) ? '本班班主任' : getRoleBadgeMeta(t).label"
                    size="sm"
                  />
                  <span v-if="isMyMentor(t)" class="fc-my-mentor-badge">
                    <GraduationCap :size="12" aria-hidden="true" />
                    <span>我的学业导师</span>
                  </span>
                </div>
                <span v-if="t.teacher_no" class="fc-no mono-meta">工号 {{ t.teacher_no }}</span>
              </div>
            </div>
            <span v-if="Number(t.mentee_count) > 0" class="fc-mentee-count mono-meta">
              本届指导 {{ t.mentee_count }} 人
            </span>
          </header>

          <div v-if="parseResearchTags(t.research_area).length" class="fc-research">
            <span class="fc-research-head">
              <Compass :size="13" class="fc-research-ico" aria-hidden="true" />
              <span class="fc-research-label">研究方向</span>
            </span>
            <div class="fc-research-tags">
              <span v-for="tag in parseResearchTags(t.research_area)" :key="tag" class="fc-research-chip">
                {{ tag }}
              </span>
            </div>
          </div>

          <div class="fc-details">
            <div v-if="String(t.office_room || '').trim()" class="fc-detail-row">
              <span class="fc-detail-key">
                <MapPin :size="13" class="fc-ico" aria-hidden="true" />
                <span>办公室</span>
              </span>
              <span class="fc-detail-val fc-detail-val--plain" :title="t.office_room">{{ t.office_room }}</span>
            </div>

            <div v-if="String(t.email || '').trim()" class="fc-detail-row">
              <span class="fc-detail-key">
                <Mail :size="13" class="fc-ico" aria-hidden="true" />
                <span>电子邮箱</span>
              </span>
              <div class="fc-detail-action">
                <span class="fc-detail-val mono-meta" :title="t.email">{{ t.email }}</span>
                <button
                  type="button"
                  class="fc-copy-btn mono-meta"
                  :class="{ 'is-copied': copiedKey === `${t.teacher_id}-email` }"
                  :aria-pressed="copiedKey === `${t.teacher_id}-email`"
                  :aria-label="copiedKey === `${t.teacher_id}-email` ? `已复制 ${t.real_name} 的电子邮箱` : `复制 ${t.real_name} 的电子邮箱`"
                  @click="handleCopy(t, 'email', t.email, '邮箱')"
                >
                  <Check v-if="copiedKey === `${t.teacher_id}-email`" :size="12" aria-hidden="true" />
                  <Copy v-else :size="12" aria-hidden="true" />
                  <span>{{ copiedKey === `${t.teacher_id}-email` ? '已复制' : '复制' }}</span>
                </button>
              </div>
            </div>

            <div v-if="formatDisplayPhone(t)" class="fc-detail-row">
              <span class="fc-detail-key">
                <Phone :size="13" class="fc-ico" aria-hidden="true" />
                <span>联系电话</span>
              </span>
              <div class="fc-detail-action">
                <span class="fc-detail-val mono-meta" :title="formatDisplayPhone(t)">{{ formatDisplayPhone(t) }}</span>
                <button
                  type="button"
                  class="fc-copy-btn mono-meta"
                  :class="{ 'is-copied': copiedKey === `${t.teacher_id}-phone` }"
                  :aria-pressed="copiedKey === `${t.teacher_id}-phone`"
                  :aria-label="copiedKey === `${t.teacher_id}-phone` ? `已复制 ${t.real_name} 的联系电话` : `复制 ${t.real_name} 的联系电话`"
                  @click="handleCopy(t, 'phone', formatDisplayPhone(t), '电话')"
                >
                  <Check v-if="copiedKey === `${t.teacher_id}-phone`" :size="12" aria-hidden="true" />
                  <Copy v-else :size="12" aria-hidden="true" />
                  <span>{{ copiedKey === `${t.teacher_id}-phone` ? '已复制' : '复制' }}</span>
                </button>
              </div>
            </div>
          </div>
        </article>
      </div>

      <EmptyState
        v-else
        variant="grid"
        compact
        title="未找到匹配的指导教师"
        description="清除关键词或切换角色筛选查看全部导师"
      >
        <template #action>
          <button type="button" class="ed-btn ed-btn--outline ed-btn--sm" @click="resetFilters">
            重置筛选
          </button>
        </template>
      </EmptyState>
    </div>
  </BaseDrawer>
</template>

<style scoped>
.fd-shell { display: flex; flex-direction: column; gap: 16px; min-width: 0; }

.fd-controls {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  padding: 12px 14px;
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--tech-blue);
  background-color: var(--bg-canvas);
}

.fd-search-wrap { width: 100%; }
.fd-search-input { width: 100%; height: 36px; padding-left: 32px; background-color: var(--surface-card); }
.fd-search-input.has-clear { padding-right: 54px; }

.fd-clear-btn {
  position: absolute;
  right: 6px;
  height: 24px;
  padding: 0 8px;
  border: 1px solid var(--border-strong);
  background-color: var(--bg-canvas);
  color: var(--ink-secondary);
  font-size: 11px;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.fd-clear-btn:hover { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--ink-on-brand); }
.fd-clear-btn:focus-visible, .fd-pill:focus-visible, .fc-copy-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.fd-filter-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.fd-pill-group { display: inline-flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.fd-pill {
  height: 30px;
  padding: 0 11px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.fd-pill:hover { border-color: var(--border-strong); color: var(--ink-primary); background-color: var(--surface-hover); }
.fd-pill.is-active { background-color: var(--tech-blue); border-color: var(--tech-blue); color: var(--ink-on-brand); }
.fd-count-meta { font-size: 11.5px; color: var(--ink-muted); font-variant-numeric: tabular-nums; white-space: nowrap; }

.fd-card-list { display: flex; flex-direction: column; gap: 12px; min-width: 0; }

.faculty-card {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
  padding: 16px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  box-shadow: var(--shadow-xs);
  transition: border-color 140ms var(--ease-snap), background-color 140ms var(--ease-snap), box-shadow 140ms var(--ease-snap);
}
.faculty-card:hover { border-color: var(--border-strong); box-shadow: var(--shadow-sm); }
.faculty-card.is-my-mentor { border-top: 2px solid var(--accent); background-color: var(--surface-selected); }
.faculty-card.is-counselor { border-top: 2px solid var(--tech-blue); }
.faculty-card.is-head { border-top: 2px solid var(--brass); }

.fc-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; flex-wrap: wrap; min-width: 0; }
.fc-identity { display: flex; align-items: flex-start; gap: 11px; min-width: 0; flex: 1; }

.fc-monogram {
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-on-brand);
  background-color: var(--ink-secondary);
}
.fc-monogram.is-accent { background-color: var(--accent); }
.fc-monogram.is-tech { background-color: var(--tech-blue); }
.fc-monogram.is-brass { background-color: var(--brass); }
.fc-monogram.is-slate { background-color: var(--tech-blue-mid); }

.fc-id-text { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1; }
.fc-name-row { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }
.fc-name { margin: 0; font-family: var(--font-display); font-size: 16.5px; font-weight: 700; line-height: 1.25; color: var(--ink-primary); white-space: nowrap; flex-shrink: 0; }
.fc-title { font-size: 12.5px; color: var(--ink-secondary); min-width: 0; overflow-wrap: anywhere; }
.fc-role-badge { flex-shrink: 0; }
.fc-no { font-size: 11px; color: var(--ink-muted); white-space: nowrap; }

.fc-my-mentor-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border: 1px solid var(--accent);
  background-color: var(--accent);
  color: var(--ink-on-brand);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.35;
  white-space: nowrap;
  flex-shrink: 0;
}

.fc-mentee-count {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--tech-blue);
  background-color: var(--tech-blue-soft);
  border: 1px solid var(--tech-blue-border);
  padding: 2px 8px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  flex-shrink: 0;
}

.fc-research {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid var(--border-subtle);
  background-color: var(--bg-canvas);
  font-size: 12px;
}
.fc-research-head { display: inline-flex; align-items: center; gap: 5px; flex-shrink: 0; white-space: nowrap; padding-top: 2px; }
.fc-research-ico { color: var(--brass); flex-shrink: 0; }
.fc-research-label { font-weight: 600; color: var(--ink-primary); white-space: nowrap; }
.fc-research-tags { display: flex; flex-wrap: wrap; gap: 5px; flex: 1 1 0; min-width: 0; }
.fc-research-chip {
  max-width: 100%;
  padding: 1px 7px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11.5px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.fc-details { display: flex; flex-direction: column; gap: 6px; min-width: 0; padding-top: 8px; border-top: 1px solid var(--border-subtle); }
.fc-detail-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 26px; min-width: 0; font-size: 12.5px; }
.fc-detail-key { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-muted); flex-shrink: 0; white-space: nowrap; }
.fc-ico { color: var(--ink-secondary); flex-shrink: 0; }
.fc-detail-action { display: inline-flex; align-items: center; gap: 8px; flex: 1 1 0; min-width: 0; justify-content: flex-end; }
.fc-detail-val { color: var(--ink-primary); font-variant-numeric: tabular-nums; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fc-detail-val--plain { flex: 1 1 0; text-align: right; }

.fc-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 8px;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-secondary);
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 140ms var(--ease-snap), border-color 140ms var(--ease-snap), color 140ms var(--ease-snap);
}
.fc-copy-btn:hover { border-color: var(--tech-blue); background-color: var(--tech-blue); color: var(--ink-on-brand); }
.fc-copy-btn.is-copied,
.fc-copy-btn.is-copied:hover { border-color: var(--jade-border); background-color: var(--jade-soft); color: var(--jade); }

@media (max-width: 560px) {
  .fc-detail-row { flex-direction: column; align-items: flex-start; gap: 4px; }
  .fc-detail-action { width: 100%; justify-content: space-between; }
  .fc-detail-val--plain { width: 100%; text-align: left; }
}
@media (prefers-reduced-motion: reduce) {
  .fd-clear-btn, .fd-pill, .faculty-card, .fc-copy-btn { transition: none; }
}
</style>
