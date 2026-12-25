<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import {
  Menu,
  X,
  UserCog,
  Search,
  Bell,
  ChevronDown,
  LayoutDashboard,
  FileText,
  BookOpen,
  KeyRound,
  LogOut,
} from 'lucide-vue-next'
import { useSlidingThumb, getCappedStaggerMs } from '../../composables/useMotion'
import SzuJointBrand from '../ui/SzuJointBrand.vue'

const props = defineProps({
  currentRoleUpper: { type: String, default: 'STUDENT' },
  navModules: { type: Array, default: () => [] },
  activeModuleKey: { type: String, default: 'dashboard' },
  navBadges: { type: Object, default: () => ({}) },
  teacherGradeOptions: { type: Array, default: () => [] },
  activeGradeClassId: { type: Number, default: 1 },
  switchingGrade: { type: Boolean, default: false },
  gradeProgressVisible: { type: Boolean, default: false },
  gradeProgressSeq: { type: Number, default: 0 },
  inboxCount: { type: Number, default: 0 },
  inboxUrgentCount: { type: Number, default: 0 },
  showInboxDrawer: { type: Boolean, default: false },
  showCommandPalette: { type: Boolean, default: false },
  userMenuOpen: { type: Boolean, default: false },
  mobileNavOpen: { type: Boolean, default: false },
  currentUser: { type: Object, default: null },
  userSummary: {
    type: Object,
    default: () => ({
      name: '',
      identity: '',
      accountLabel: '学号',
      accountNo: '—',
      classLabel: '',
    }),
  },
  activeAvatarColor: { type: String, default: '#182F53' },
  profileAvatarInitial: { type: String, default: '用' },
})

const emit = defineEmits([
  'update:userMenuOpen',
  'update:mobileNavOpen',
  'navigate',
  'switch-grade',
  'open-inbox',
  'open-command-palette',
  'open-profile',
  'open-password',
  'logout',
])

const isScrolled = ref(false)
const isDeepScrolled = ref(false)
const navTrackRef = ref(null)
const gradeSwitcherRef = ref(null)
const userMenuWrapRef = ref(null)
const userMenuBtnRef = ref(null)

const { thumbStyle: navThumbStyle, remeasure: remeasureNav } = useSlidingThumb(
  navTrackRef,
  () => props.activeModuleKey,
)

const { thumbStyle: gradeThumbStyle, remeasure: remeasureGrade } = useSlidingThumb(
  gradeSwitcherRef,
  () => props.activeGradeClassId,
)

const hasGradeThumb = computed(() => Number(gradeThumbStyle.value?.opacity) > 0)
const inboxBadgeText = computed(() => (props.inboxCount > 99 ? '99+' : String(props.inboxCount)))

const userQuickLinks = computed(() => {
  const role = props.currentRoleUpper
  return [
    {
      key: 'dashboard',
      label:
        role === 'TEACHER'
          ? '前往督导总览'
          : role === 'COMMITTEE'
            ? '前往班委工作台'
            : '前往个人工作台',
      icon: LayoutDashboard,
    },
    {
      key: 'leaves',
      label: role === 'TEACHER' ? '待批请假审批' : '我的请假申请',
      icon: FileText,
      badge: props.navBadges.leaves?.count || 0,
    },
    {
      key: 'chronicle',
      label: role === 'STUDENT' ? '我的个人档案' : role === 'TEACHER' ? '班级档案总览' : '班级年鉴',
      icon: BookOpen,
    },
  ]
})

function getUserDropStaggerStyle(index) {
  return { '--stagger-delay': `${getCappedStaggerMs(index, 24, 140)}ms` }
}

function toggleUserMenu() {
  emit('update:mobileNavOpen', false)
  emit('update:userMenuOpen', !props.userMenuOpen)
}

function toggleMobileNav() {
  emit('update:userMenuOpen', false)
  emit('update:mobileNavOpen', !props.mobileNavOpen)
}

function closeMobileNav() {
  emit('update:mobileNavOpen', false)
}

watch(() => props.navBadges, remeasureNav, { deep: true })
watch(
  () => props.currentRoleUpper,
  (role) => {
    nextTick(() => {
      remeasureNav()
      if (role === 'TEACHER') remeasureGrade()
    })
  },
)
watch(
  () => props.teacherGradeOptions,
  () => nextTick(remeasureGrade),
  { deep: true },
)

function handleGlobalPointerDown(e) {
  if (!props.userMenuOpen) return
  const wrap = userMenuWrapRef.value
  if (wrap && e.target instanceof Node && !wrap.contains(e.target)) {
    emit('update:userMenuOpen', false)
  }
}

function handleMastheadKeydown(e) {
  if (e.defaultPrevented || e.isComposing || e.key !== 'Escape') return
  if (props.userMenuOpen) {
    emit('update:userMenuOpen', false)
    userMenuBtnRef.value?.focus({ preventScroll: true })
    return
  }
  if (props.mobileNavOpen && !props.showCommandPalette) {
    emit('update:mobileNavOpen', false)
  }
}

let scrollRafId = 0
let gradeBreakpointMql = null
let navBreakpointMql = null

function handleGradeBreakpointChange(e) {
  if (e.matches) remeasureGrade({ snap: true })
}

function handleNavBreakpointChange(e) {
  if (e.matches) remeasureNav({ snap: true })
}

function syncScrollState() {
  if (typeof window === 'undefined') return
  const y = window.scrollY
  const nextScrolled = y > 8
  const nextDeepScrolled = y > 96
  if (isScrolled.value !== nextScrolled) {
    isScrolled.value = nextScrolled
  }
  if (isDeepScrolled.value !== nextDeepScrolled) {
    isDeepScrolled.value = nextDeepScrolled
  }
}

function handleWindowScroll() {
  if (typeof window === 'undefined' || scrollRafId) return
  scrollRafId = window.requestAnimationFrame(() => {
    scrollRafId = 0
    syncScrollState()
  })
}

onMounted(() => {
  document.addEventListener('pointerdown', handleGlobalPointerDown)
  window.addEventListener('keydown', handleMastheadKeydown)
  window.addEventListener('scroll', handleWindowScroll, { passive: true })
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    gradeBreakpointMql = window.matchMedia('(min-width: 721px)')
    navBreakpointMql = window.matchMedia('(min-width: 1024px)')
    gradeBreakpointMql.addEventListener?.('change', handleGradeBreakpointChange)
    navBreakpointMql.addEventListener?.('change', handleNavBreakpointChange)
  }
  syncScrollState()
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', handleGlobalPointerDown)
  window.removeEventListener('keydown', handleMastheadKeydown)
  window.removeEventListener('scroll', handleWindowScroll)
  gradeBreakpointMql?.removeEventListener?.('change', handleGradeBreakpointChange)
  navBreakpointMql?.removeEventListener?.('change', handleNavBreakpointChange)
  gradeBreakpointMql = null
  navBreakpointMql = null
  if (scrollRafId && typeof window !== 'undefined') {
    window.cancelAnimationFrame(scrollRafId)
    scrollRafId = 0
  }
})
</script>

<template>
  <header class="masthead" :class="{ 'is-scrolled': isScrolled, 'is-deep-scrolled': isDeepScrolled }">
    <div class="masthead-crown" aria-hidden="true"></div>
    <div class="masthead-inner" :class="{ 'has-grade-switcher': currentRoleUpper === 'TEACHER' }">
      <button
        type="button"
        class="brand-anchor"
        aria-label="深圳大学人工智能学院与大数据国家工程实验室 · 返回总览"
        @click="emit('navigate', 'dashboard')"
      >
        <SzuJointBrand
          variant="on-dark"
          size="xl"
          :full-university-logo="true"
          :show-text="false"
          class="masthead-joint-brand"
        />
      </button>

      <nav ref="navTrackRef" class="masthead-nav" aria-label="主导航">
        <button
          v-for="mod in navModules"
          :key="mod.key"
          type="button"
          class="masthead-nav-btn"
          :class="{ 'is-active': activeModuleKey === mod.key }"
          :data-seg-active="activeModuleKey === mod.key ? 'true' : 'false'"
          :aria-current="activeModuleKey === mod.key ? 'page' : undefined"
          @click="emit('navigate', mod.key)"
        >
          <span class="nav-text">{{ mod.title }}</span>
          <sup v-if="navBadges[mod.key]" class="nav-sup tabular-nums">
            {{ navBadges[mod.key].count }}
          </sup>
        </button>
        <span class="nav-active-bar" :style="navThumbStyle" aria-hidden="true"></span>
      </nav>

      <div class="masthead-right">
        <div
          v-if="currentRoleUpper === 'TEACHER'"
          ref="gradeSwitcherRef"
          class="masthead-grade-switcher"
          :class="{ 'has-thumb': hasGradeThumb }"
          role="group"
          aria-label="切换所管理的 IEEE 荣誉班年级"
        >
          <span class="grade-pill-thumb" :style="gradeThumbStyle" aria-hidden="true"></span>
          <button
            v-for="cls in teacherGradeOptions"
            :key="cls.class_id"
            type="button"
            class="grade-pill-btn tabular-nums"
            :class="{ 'is-active': activeGradeClassId === Number(cls.class_id) }"
            :data-seg-active="activeGradeClassId === Number(cls.class_id) ? 'true' : 'false'"
            :aria-pressed="activeGradeClassId === Number(cls.class_id)"
            :disabled="switchingGrade"
            :title="`切换至 ${cls.fullLabel}${cls.student_count ? `（${cls.student_count}人）` : ''}`"
            @click="emit('switch-grade', cls)"
          >
            {{ cls.label }}
          </button>
        </div>

        <button
          type="button"
          class="masthead-inbox-btn"
          :class="{ 'is-open': showInboxDrawer, 'has-items': inboxCount > 0 }"
          :aria-expanded="showInboxDrawer"
          aria-haspopup="dialog"
          :aria-label="
            inboxCount > 0 ? `站内待办中心（${inboxCount} 条待办）` : '站内待办中心（当前无待办）'
          "
          :title="inboxCount > 0 ? `站内待办中心 · ${inboxCount} 条待办` : '站内待办中心'"
          @click="emit('open-inbox')"
        >
          <Bell :size="15" :stroke-width="2.05" class="masthead-inbox-icon" aria-hidden="true" />
          <span
            v-if="inboxCount > 0"
            class="masthead-inbox-badge tabular-nums"
            :class="{ 'is-urgent': inboxUrgentCount > 0 }"
          >
            {{ inboxBadgeText }}
          </span>
        </button>

        <button
          type="button"
          class="masthead-cmd-btn"
          :class="{ 'is-open': showCommandPalette }"
          :aria-expanded="showCommandPalette"
          aria-haspopup="dialog"
          aria-keyshortcuts="Meta+K Control+K"
          aria-label="搜索 (Ctrl+K 或 /)"
          title="搜索 (Ctrl+K 或 /)"
          @click="emit('open-command-palette')"
        >
          <Search :size="14" :stroke-width="2.1" class="masthead-cmd-icon" aria-hidden="true" />
          <span class="masthead-cmd-text">搜索</span>
          <kbd class="masthead-cmd-kbd" translate="no">Ctrl+K</kbd>
        </button>

        <div ref="userMenuWrapRef" class="user-menu-wrap">
          <button
            ref="userMenuBtnRef"
            type="button"
            class="user-menu-trigger"
            :class="{ 'is-open': userMenuOpen }"
            :aria-expanded="userMenuOpen"
            aria-haspopup="menu"
            aria-controls="masthead-user-dropdown"
            :aria-label="`当前登录：${userSummary.name} · ${userSummary.identity}，展开个人菜单`"
            :title="`${userSummary.name} · ${userSummary.identity}`"
            @click="toggleUserMenu"
          >
            <span
              class="user-trigger-icon user-trigger-avatar"
              :style="{ backgroundColor: activeAvatarColor }"
              aria-hidden="true"
            ></span>
            <span
              class="user-trigger-name truncate"
              :title="currentUser?.real_name || userSummary.name"
            >
              {{ userSummary.name }}
            </span>
            <span class="user-trigger-dot" aria-hidden="true">·</span>
            <span class="user-trigger-role">{{ userSummary.identity }}</span>
            <ChevronDown
              :size="13"
              class="user-trigger-caret"
              :class="{ 'is-open': userMenuOpen }"
              aria-hidden="true"
            />
          </button>

          <Transition name="user-drop">
            <div
              v-if="userMenuOpen"
              id="masthead-user-dropdown"
              class="user-dropdown"
              role="menu"
              aria-label="个人账户菜单"
            >
              <div class="user-drop-crown" aria-hidden="true"></div>
              <div class="user-drop-header">
                <span
                  class="user-drop-avatar"
                  :style="{ backgroundColor: activeAvatarColor }"
                  aria-hidden="true"
                >
                  {{ profileAvatarInitial }}
                </span>
                <div class="user-drop-info">
                  <div class="user-drop-top">
                    <strong
                      class="user-drop-name truncate"
                      :title="currentUser?.real_name || userSummary.name"
                    >
                      {{ userSummary.name }}
                    </strong>
                    <span class="user-drop-badge">{{ userSummary.identity }}</span>
                  </div>
                  <div class="user-drop-meta tabular-nums">
                    <span>{{ userSummary.accountLabel }} {{ userSummary.accountNo }}</span>
                  </div>
                  <div class="user-drop-class">{{ userSummary.classLabel }}</div>
                </div>
              </div>

              <div class="user-drop-actions">
                <button
                  v-for="(link, idx) in userQuickLinks"
                  :key="link.key"
                  type="button"
                  role="menuitem"
                  class="user-drop-item user-drop-stagger"
                  :class="{ 'is-current': activeModuleKey === link.key }"
                  :style="getUserDropStaggerStyle(idx)"
                  @click="emit('navigate', link.key)"
                >
                  <component
                    :is="link.icon"
                    :size="14"
                    :stroke-width="2"
                    class="user-item-icon"
                    aria-hidden="true"
                  />
                  <span class="user-item-label">{{ link.label }}</span>
                  <span
                    v-if="activeModuleKey === link.key"
                    class="user-item-current-dot"
                    aria-hidden="true"
                  ></span>
                  <span v-if="link.badge > 0" class="user-item-badge tabular-nums">
                    {{ link.badge }}
                  </span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  class="user-drop-item user-drop-stagger"
                  :style="getUserDropStaggerStyle(userQuickLinks.length)"
                  @click="emit('open-profile')"
                >
                  <UserCog :size="14" :stroke-width="2" class="user-item-icon" aria-hidden="true" />
                  <span class="user-item-label">个人资料</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  class="user-drop-item user-drop-stagger"
                  :style="getUserDropStaggerStyle(userQuickLinks.length + 1)"
                  @click="emit('open-password')"
                >
                  <KeyRound :size="14" :stroke-width="2" class="user-item-icon" aria-hidden="true" />
                  <span class="user-item-label">修改登录密码</span>
                </button>
              </div>

              <div class="user-drop-footer">
                <button
                  type="button"
                  role="menuitem"
                  class="user-logout-btn"
                  @click="emit('logout')"
                >
                  <LogOut :size="14" :stroke-width="2.1" aria-hidden="true" />
                  <span>退出登录</span>
                </button>
              </div>
            </div>
          </Transition>
        </div>

        <button
          type="button"
          class="mobile-toggle-btn"
          :aria-expanded="mobileNavOpen"
          aria-controls="mobile-nav-panel"
          aria-label="展开或收起导航菜单"
          @click="toggleMobileNav"
        >
          <X v-if="mobileNavOpen" :size="18" aria-hidden="true" />
          <Menu v-else :size="18" aria-hidden="true" />
        </button>
      </div>
    </div>

    <Transition name="mobile-drop">
      <div
        v-if="mobileNavOpen"
        id="mobile-nav-panel"
        class="mobile-dropdown"
        role="region"
        aria-label="移动端导航菜单"
      >
        <div v-if="currentRoleUpper === 'TEACHER'" class="mobile-drop-section">
          <div class="mobile-drop-label">切换 IEEE 荣誉班年级</div>
          <div class="mobile-grade-grid" role="group" aria-label="移动端切换年级">
            <button
              v-for="cls in teacherGradeOptions"
              :key="cls.class_id"
              type="button"
              class="mobile-grade-cell tabular-nums"
              :class="{ 'is-active': activeGradeClassId === Number(cls.class_id) }"
              :aria-pressed="activeGradeClassId === Number(cls.class_id)"
              :disabled="switchingGrade"
              @click="emit('switch-grade', cls)"
            >
              <span>{{ cls.label }}</span>
              <small v-if="cls.student_count" class="mobile-grade-cnt">{{ cls.student_count }}人</small>
            </button>
          </div>
        </div>

        <div class="mobile-drop-section">
          <div class="mobile-drop-label">业务模块导航</div>
          <nav class="mobile-nav-grid" aria-label="移动端主导航">
            <button
              v-for="mod in navModules"
              :key="mod.key"
              type="button"
              class="mobile-nav-cell"
              :class="{ 'is-active': activeModuleKey === mod.key }"
              :aria-current="activeModuleKey === mod.key ? 'page' : undefined"
              @click="emit('navigate', mod.key)"
            >
              <span>{{ mod.title }}</span>
              <span v-if="navBadges[mod.key]" class="mobile-nav-count tabular-nums">
                {{ navBadges[mod.key].count }}
              </span>
            </button>
          </nav>
        </div>

        <div class="mobile-drop-foot">
          <div class="mobile-user-summary">
            <span
              class="mobile-account-avatar"
              :style="{ backgroundColor: activeAvatarColor }"
              aria-hidden="true"
            >
              {{ profileAvatarInitial }}
            </span>
            <div class="mobile-user-text">
              <span class="mobile-account-identity truncate">
                {{ userSummary.name }} · {{ userSummary.identity }}
              </span>
              <span class="mobile-account-sub tabular-nums">
                {{ userSummary.accountLabel }} {{ userSummary.accountNo }} · {{ userSummary.classLabel }}
              </span>
            </div>
          </div>

          <div class="mobile-foot-actions">
            <button type="button" class="mobile-password-btn" @click="emit('open-profile')">
              <UserCog :size="14" :stroke-width="2.1" aria-hidden="true" />
              <span>个人资料</span>
            </button>
            <button type="button" class="mobile-password-btn" @click="emit('open-password')">
              <KeyRound :size="14" :stroke-width="2.1" aria-hidden="true" />
              <span>修改登录密码</span>
            </button>
            <button type="button" class="mobile-logout-btn mobile-logout-btn--full" @click="emit('logout')">
              <LogOut :size="14" :stroke-width="2.1" aria-hidden="true" />
              <span>退出登录</span>
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <div
      v-if="gradeProgressVisible"
      :key="gradeProgressSeq"
      class="masthead-grade-progress"
      aria-hidden="true"
    >
      <span class="masthead-grade-progress-bar"></span>
    </div>
  </header>

  <Transition name="drawer-fade">
    <div
      v-if="mobileNavOpen"
      class="mobile-backdrop"
      aria-hidden="true"
      @click="closeMobileNav"
    ></div>
  </Transition>
</template>

<style scoped>
.masthead {
  position: sticky;
  top: 0;
  z-index: 40;
  width: 100%;
  background-color: var(--accent);
  background-image: linear-gradient(180deg, #7A0C35 0%, #630829 100%);
  border-bottom: 1px solid rgba(207, 175, 112, 0.28);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.09),
    inset 0 -1px 0 rgba(232, 207, 160, 0.12),
    0 2px 8px -2px rgba(20, 28, 38, 0.12);
  transition:
    box-shadow 320ms var(--ease-out-expo),
    border-color 280ms var(--ease-out-expo);
}

.masthead::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 1px;
  pointer-events: none;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(232, 207, 160, 0.28) 18%,
    rgba(243, 223, 180, 0.72) 50%,
    rgba(232, 207, 160, 0.28) 82%,
    transparent 100%
  );
  opacity: 0.62;
  transform: scaleX(0.92);
  transform-origin: center;
  transition:
    opacity 320ms var(--ease-out-expo),
    transform 360ms var(--ease-out-expo);
}

.masthead.is-scrolled {
  border-bottom-color: rgba(207, 175, 112, 0.48);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.13),
    inset 0 -1px 0 rgba(232, 207, 160, 0.2),
    0 1px 2px rgba(18, 28, 45, 0.14),
    0 6px 16px -4px rgba(18, 28, 45, 0.2),
    0 12px 26px -10px rgba(18, 28, 45, 0.14);
}

.masthead.is-deep-scrolled {
  border-bottom-color: rgba(207, 175, 112, 0.56);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.15),
    inset 0 -1px 0 rgba(232, 207, 160, 0.24),
    0 2px 4px rgba(18, 28, 45, 0.16),
    0 10px 24px -6px rgba(18, 28, 45, 0.24),
    0 18px 36px -14px rgba(18, 28, 45, 0.18);
}

.masthead.is-scrolled::after {
  opacity: 1;
  transform: scaleX(1);
}

.masthead-crown {
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, var(--brass-bright) 0%, var(--brass-bright) 22%, var(--tech-blue) 22%, var(--tech-blue) 100%);
}

.masthead-grade-progress {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background-color: rgba(207, 175, 112, 0.16);
  pointer-events: none;
  overflow: hidden;
  z-index: 5;
}

.masthead-grade-progress-bar {
  display: block;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--brass) 32%,
    var(--brass-bright) 58%,
    var(--brass) 82%,
    var(--accent) 100%
  );
  background-size: 200% 100%;
  transform-origin: left center;
  animation: masthead-grade-shimmer 420ms var(--ease-out-expo) forwards;
}

@keyframes masthead-grade-shimmer {
  0% {
    transform: scaleX(0.08);
    background-position: 100% 0;
    opacity: 0.92;
  }
  65% {
    transform: scaleX(1);
    background-position: 0% 0;
    opacity: 1;
  }
  100% {
    transform: scaleX(1);
    background-position: -60% 0;
    opacity: 0;
  }
}

.masthead-inner {
  width: 100%;
  max-width: 1560px;
  height: calc(var(--masthead-h) - 2px);
  margin: 0 auto;
  padding: 0 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 12px;
  min-width: 0;
}

.brand-anchor {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  height: 100%;
  cursor: pointer;
  flex-shrink: 0;
  text-align: left;
  color: #FFFFFF;
  transition: opacity 150ms var(--ease-out-quart);
}

.brand-anchor:hover {
  opacity: 0.92;
}

.brand-anchor:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 3px;
}

.masthead-nav {
  position: relative;
  height: 100%;
  display: flex;
  align-items: stretch;
  justify-content: center;
  flex-wrap: nowrap;
  gap: 2px;
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
}

.masthead-nav-btn {
  position: relative;
  height: 100%;
  padding: 0 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: rgba(255, 255, 255, 0.86);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  user-select: none;
  isolation: isolate;
  transition:
    color 160ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial);
}

.masthead-nav-btn::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.02) 0%,
    rgba(255, 255, 255, 0.1) 66%,
    rgba(232, 207, 160, 0.16) 100%
  );
  opacity: 0;
  transition: opacity 180ms var(--ease-editorial);
}

.masthead-nav-btn:hover {
  color: #FFFFFF;
}

.masthead-nav-btn:hover::before {
  opacity: 1;
}

.masthead-nav-btn.is-active {
  color: #FFFFFF;
  font-weight: 700;
  background-color: rgba(20, 4, 12, 0.26);
  box-shadow: inset 0 1px 0 rgba(232, 207, 160, 0.28);
}

.masthead-nav-btn.is-active::before {
  opacity: 0;
}

.masthead-nav-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: -3px;
}

.nav-text {
  position: relative;
  z-index: 1;
  line-height: 1;
}

.nav-sup {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  background-color: rgba(255, 255, 255, 0.14);
  color: #F5E3BE;
  border: 1px solid rgba(207, 175, 112, 0.42);
  transform: translateY(-5px);
  margin-left: 1px;
}

.masthead-nav-btn.is-active .nav-sup {
  background-color: rgba(232, 207, 160, 0.24);
  color: #FFF3D6;
  border-color: rgba(207, 175, 112, 0.65);
}

.nav-active-bar {
  position: absolute;
  bottom: 0;
  left: 0;
  z-index: 2;
  height: 2px;
  background-color: var(--brass-bright);
  pointer-events: none;
  transition:
    transform 240ms var(--ease-out-expo),
    width 240ms var(--ease-out-expo),
    opacity 160ms var(--ease-out-expo);
}

.masthead-right {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 8px;
  flex-shrink: 0;
}

.masthead-grade-switcher {
  position: relative;
  display: inline-flex;
  align-items: stretch;
  height: 36px;
  border: 1px solid rgba(207, 175, 112, 0.44);
  background-color: rgba(24, 3, 12, 0.3);
  flex-shrink: 0;
  overflow: hidden;
  transition: border-color 180ms var(--ease-editorial);
}

.masthead-grade-switcher:hover {
  border-color: rgba(232, 207, 160, 0.64);
}

.grade-pill-thumb {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 0;
  background-color: #FAF6EC;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.96),
    inset 0 -2px 0 var(--brass-bright),
    0 1px 4px rgba(18, 28, 45, 0.16);
  pointer-events: none;
  transition:
    transform 320ms var(--ease-out-expo),
    width 300ms var(--ease-out-expo),
    opacity 180ms var(--ease-editorial);
}

.grade-pill-btn {
  position: relative;
  z-index: 1;
  height: 100%;
  padding: 0 9px;
  color: rgba(249, 243, 232, 0.88);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.01em;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    transform 150ms var(--ease-spring-soft);
}

.grade-pill-btn + .grade-pill-btn {
  border-left: 1px solid rgba(207, 175, 112, 0.28);
}

.masthead-grade-switcher.has-thumb .grade-pill-btn.is-active,
.masthead-grade-switcher.has-thumb .grade-pill-btn.is-active + .grade-pill-btn {
  border-left-color: transparent;
}

.grade-pill-btn:hover:not(.is-active):not(:disabled) {
  background-color: rgba(255, 255, 255, 0.14);
  color: #FFFFFF;
}

.grade-pill-btn:active:not(:disabled) {
  transform: translate3d(0, 0.5px, 0) scale(0.965);
}

.grade-pill-btn.is-active {
  color: #5C0826;
  font-weight: 800;
}

.masthead-grade-switcher:not(.has-thumb) .grade-pill-btn.is-active {
  background-color: #FAF6EC;
  box-shadow: inset 0 -2px 0 var(--brass-bright);
}

.grade-pill-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: -2px;
}

.grade-pill-btn:disabled {
  opacity: 0.65;
  cursor: wait;
}

.masthead-inbox-btn {
  position: relative;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 1px solid rgba(232, 207, 160, 0.36);
  background-color: rgba(24, 3, 12, 0.28);
  color: #F9F3E8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  box-shadow: inset 0 1px 0 rgba(255, 245, 224, 0.08);
  transition:
    background-color 170ms var(--ease-editorial),
    border-color 170ms var(--ease-editorial),
    color 170ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.masthead-inbox-btn:hover,
.masthead-inbox-btn.is-open {
  background-color: var(--tech-blue);
  border-color: #E8CFA0;
  color: #FFFFFF;
  transform: translate3d(0, -1px, 0);
  box-shadow:
    inset 0 1px 0 rgba(255, 245, 224, 0.28),
    0 1px 2px rgba(18, 28, 45, 0.18),
    0 5px 14px -3px rgba(18, 28, 45, 0.3);
}

.masthead-inbox-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.masthead-inbox-btn:active {
  transform: translate3d(0, 0.5px, 0) scale(0.955);
  box-shadow:
    inset 0 1px 2px rgba(14, 22, 36, 0.36),
    0 1px 2px rgba(18, 28, 45, 0.16);
}

.masthead-inbox-icon {
  flex-shrink: 0;
  color: #E8CFA0;
  transform-origin: top center;
  transition:
    color 170ms var(--ease-editorial),
    transform 240ms var(--ease-out-expo);
}

.masthead-inbox-btn:hover .masthead-inbox-icon {
  color: #F6E4BE;
  transform: rotate(-10deg) scale(1.07);
}

.masthead-inbox-btn.is-open .masthead-inbox-icon {
  color: #F6E4BE;
  transform: scale(1.04);
}

.masthead-inbox-badge {
  position: absolute;
  top: -6px;
  right: -6px;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1;
  background-color: #CFAF70;
  color: #2A1604;
  border: 1.5px solid #630829;
  box-shadow: 0 2px 6px rgba(18, 28, 45, 0.26);
  pointer-events: none;
  transition: transform 200ms var(--ease-out-expo);
}

.masthead-inbox-btn:hover .masthead-inbox-badge {
  transform: translate3d(0, -1px, 0) scale(1.04);
}

.masthead-inbox-badge.is-urgent {
  background-color: #D93848;
  color: #FFFFFF;
  border-color: #FAF6EC;
}

.masthead-cmd-btn {
  height: 36px;
  padding: 0 10px;
  border: 1px solid rgba(232, 207, 160, 0.36);
  background-color: rgba(24, 3, 12, 0.28);
  color: #F9F3E8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  flex-shrink: 0;
  box-shadow: inset 0 1px 0 rgba(255, 245, 224, 0.08);
  transition:
    background-color 170ms var(--ease-editorial),
    border-color 170ms var(--ease-editorial),
    color 170ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.masthead-cmd-btn:hover,
.masthead-cmd-btn.is-open {
  background-color: var(--tech-blue);
  border-color: #E8CFA0;
  color: #FFFFFF;
  transform: translate3d(0, -1px, 0);
  box-shadow:
    inset 0 1px 0 rgba(255, 245, 224, 0.28),
    0 1px 2px rgba(18, 28, 45, 0.18),
    0 5px 14px -3px rgba(18, 28, 45, 0.3);
}

.masthead-cmd-btn:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.masthead-cmd-btn:active {
  transform: translate3d(0, 0.5px, 0) scale(0.96);
  box-shadow:
    inset 0 1px 2px rgba(14, 22, 36, 0.36),
    0 1px 2px rgba(18, 28, 45, 0.16);
}

.masthead-cmd-icon {
  flex-shrink: 0;
  color: #E8CFA0;
  transition:
    color 170ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
}

.masthead-cmd-btn:hover .masthead-cmd-icon,
.masthead-cmd-btn.is-open .masthead-cmd-icon {
  color: #F6E4BE;
  transform: scale(1.08) rotate(-4deg);
}

.masthead-cmd-text {
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
}

.masthead-cmd-kbd {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: 0.02em;
  padding: 3px 5px;
  background-color: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(232, 207, 160, 0.26);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.14),
    0 1px 0 rgba(14, 4, 10, 0.34);
  color: #F3E2BE;
  transition:
    border-color 160ms var(--ease-out-quart),
    background-color 160ms var(--ease-out-quart),
    transform 140ms var(--ease-spring-soft);
}

.masthead-cmd-btn:hover .masthead-cmd-kbd,
.masthead-cmd-btn.is-open .masthead-cmd-kbd {
  border-color: rgba(207, 175, 112, 0.58);
  background-color: rgba(255, 255, 255, 0.15);
}

.masthead-cmd-btn:active .masthead-cmd-kbd {
  transform: translate3d(0, 1px, 0);
}

.user-menu-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
}

.user-menu-trigger {
  height: 36px;
  padding: 0 11px;
  border: 1px solid rgba(232, 207, 160, 0.56);
  background-color: #FCF9F2;
  color: var(--ink-primary);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 248px;
  font-size: 13.5px;
  cursor: pointer;
  box-shadow: var(--shadow-inset-top);
  transition:
    background-color 170ms var(--ease-editorial),
    border-color 170ms var(--ease-editorial),
    color 170ms var(--ease-editorial),
    box-shadow 220ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.user-menu-trigger:hover {
  border-color: #E8CFA0;
  background-color: #FFFFFF;
  transform: translate3d(0, -1px, 0);
  box-shadow:
    var(--shadow-inset-top),
    0 1px 2px rgba(20, 28, 38, 0.12),
    0 5px 14px -3px rgba(20, 28, 38, 0.22);
}

.user-menu-trigger:active {
  transform: translate3d(0, 0.5px, 0) scale(0.982);
}

.user-menu-trigger:focus-visible {
  outline: 2px solid #E8CFA0;
  outline-offset: 2px;
}

.user-menu-trigger.is-open {
  border-color: #E8CFA0;
  background-color: var(--tech-blue);
  color: #FFFFFF;
  box-shadow:
    inset 0 1px 0 rgba(255, 245, 224, 0.2),
    0 0 0 1px rgba(232, 207, 160, 0.32);
}

.user-trigger-avatar {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  flex-shrink: 0;
  border: 1.5px solid rgba(255, 255, 255, 0.94);
  box-shadow:
    0 0 0 1px rgba(20, 28, 38, 0.16),
    inset 0 1px 1px rgba(255, 255, 255, 0.34);
  transition:
    background-color 200ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 180ms var(--ease-editorial),
    transform 160ms var(--ease-spring-soft);
}

.user-menu-trigger:hover .user-trigger-avatar {
  transform: scale(1.08);
  box-shadow:
    0 0 0 1px rgba(138, 106, 47, 0.36),
    inset 0 1px 1px rgba(255, 255, 255, 0.42);
}

.user-menu-trigger.is-open .user-trigger-avatar {
  border-color: #F3E2BE;
  box-shadow:
    0 0 0 1px rgba(232, 207, 160, 0.44),
    inset 0 1px 1px rgba(255, 255, 255, 0.36);
}

.user-trigger-name {
  font-weight: 700;
  min-width: 0;
  max-width: 124px;
}

.user-trigger-dot {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.user-menu-trigger.is-open .user-trigger-dot {
  color: rgba(245, 248, 255, 0.56);
}

.user-trigger-role {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 150ms var(--ease-out-quart);
}

.user-menu-trigger.is-open .user-trigger-role {
  color: #F3E2BE;
}

.user-trigger-caret {
  color: var(--ink-secondary);
  flex-shrink: 0;
  transition:
    transform 160ms var(--ease-out-quart),
    color 150ms var(--ease-out-quart);
}

.user-trigger-caret.is-open {
  transform: rotate(180deg);
  color: #FFFFFF;
}

.user-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  z-index: 60;
  width: 304px;
  background-color: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px) saturate(1.16);
  border: 1px solid rgba(20, 28, 38, 0.14);
  box-shadow: var(--shadow-floating-glass);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transform-origin: top right;
}

.user-drop-crown {
  height: 3px;
  width: 100%;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent) 68%, var(--tech-blue) 68%, var(--tech-blue) 100%);
}

.user-drop-header {
  padding: 14px 16px 13px;
  background-color: rgba(239, 241, 244, 0.86);
  color: var(--ink-primary);
  border-bottom: 1px solid var(--border-default);
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.user-drop-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #FFFFFF;
  font-size: 14px;
  font-weight: 700;
  margin-top: 2px;
  border: 1.5px solid rgba(255, 255, 255, 0.92);
  box-shadow:
    0 0 0 1px rgba(20, 28, 38, 0.14),
    0 2px 6px rgba(18, 33, 56, 0.14);
  transition: background-color 200ms var(--ease-editorial);
}

.user-drop-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.user-drop-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.user-drop-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
  min-width: 0;
}

.user-drop-badge {
  padding: 2px 8px;
  border: 1px solid var(--accent-border);
  background-color: var(--surface-card);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  flex-shrink: 0;
}

.user-drop-meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-secondary);
}

.user-drop-class {
  font-size: 12.5px;
  color: var(--ink-muted);
  line-height: 1.4;
}

.user-drop-actions {
  display: flex;
  flex-direction: column;
  padding: 4px 0;
  background-color: rgba(255, 255, 255, 0.88);
  border-bottom: 1px solid var(--border-default);
}

@keyframes userDropItemReveal {
  from {
    opacity: 0;
    transform: translate3d(0, 5px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.user-drop-stagger {
  animation: userDropItemReveal 230ms var(--ease-out-expo) backwards;
  animation-delay: var(--stagger-delay, 0ms);
}

.user-drop-item {
  width: 100%;
  padding: 10px 16px;
  background-color: transparent;
  color: var(--ink-primary);
  font-size: 14px;
  font-weight: 600;
  text-align: left;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    transform 140ms var(--ease-spring-soft);
}

.user-drop-item:hover {
  background-color: var(--accent-soft);
  color: var(--accent);
}

.user-drop-item:active {
  transform: scale(0.99);
}

.user-drop-item.is-current {
  background-color: var(--accent-soft);
  color: var(--accent);
  font-weight: 700;
}

.user-item-current-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(122, 12, 53, 0.14);
  flex-shrink: 0;
}

.user-item-icon {
  color: var(--ink-secondary);
  flex-shrink: 0;
  transition:
    color 160ms var(--ease-editorial),
    transform 200ms var(--ease-out-expo);
}

.user-drop-item:hover .user-item-icon,
.user-drop-item.is-current .user-item-icon {
  color: var(--accent);
}

.user-drop-item:hover .user-item-icon {
  transform: translate3d(2px, 0, 0);
}

.user-item-label {
  flex: 1;
  min-width: 0;
}

.user-item-badge {
  padding: 1px 7px;
  background-color: var(--accent);
  color: #FFFFFF;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.45;
  flex-shrink: 0;
}

.user-drop-footer {
  padding: 8px;
  background-color: rgba(255, 255, 255, 0.92);
}

.user-logout-btn {
  width: 100%;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 13.5px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  cursor: pointer;
  transition:
    background-color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial),
    color 160ms var(--ease-editorial),
    transform 150ms var(--ease-spring-soft);
}

.user-logout-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}

.user-logout-btn:active {
  transform: translate3d(0, 0.5px, 0) scale(0.985);
}

.user-drop-enter-active {
  transition:
    opacity 220ms var(--ease-out-expo),
    transform 260ms var(--ease-out-expo);
}

.user-drop-leave-active {
  transition:
    opacity 150ms var(--ease-in-fast),
    transform 150ms var(--ease-in-fast);
}

.user-drop-enter-from {
  opacity: 0;
  transform: translate3d(0, -8px, 0) scale(0.97);
}

.user-drop-leave-to {
  opacity: 0;
  transform: translate3d(0, -5px, 0) scale(0.985);
}

.mobile-toggle-btn {
  display: none;
  width: 36px;
  height: 36px;
  border: 1px solid rgba(232, 207, 160, 0.38);
  background-color: rgba(24, 3, 12, 0.28);
  color: #FFFFFF;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background-color 150ms var(--ease-out-quart),
    border-color 150ms var(--ease-out-quart);
}

.mobile-toggle-btn:hover {
  background-color: var(--tech-blue);
  border-color: var(--brass-bright);
}

.mobile-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  z-index: 45;
  max-height: calc(100dvh - var(--masthead-h) - 1px);
  overflow-y: auto;
  overscroll-behavior: contain;
  background-color: rgba(246, 247, 248, 0.96);
  backdrop-filter: blur(12px) saturate(1.1);
  border-top: 2px solid var(--brass-bright);
  border-bottom: 1px solid var(--border-default);
  box-shadow: var(--shadow-floating-glass);
  padding: 16px 18px 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.mobile-drop-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mobile-drop-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink-secondary);
}

.mobile-grade-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-top: 1px solid var(--border-default);
  border-left: 1px solid var(--border-default);
}

.mobile-grade-cell {
  height: 42px;
  padding: 0 8px;
  background-color: var(--surface-card);
  border-right: 1px solid var(--border-default);
  border-bottom: 1px solid var(--border-default);
  color: var(--ink-primary);
  font-size: 14px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-grade-cell.is-active {
  background-color: var(--accent);
  color: #FFFFFF;
}

.mobile-grade-cnt {
  font-size: 11.5px;
  font-weight: 600;
  opacity: 0.82;
}

.mobile-nav-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid var(--border-default);
  border-left: 1px solid var(--border-default);
}

.mobile-nav-cell {
  height: 44px;
  padding: 0 12px;
  background-color: var(--surface-card);
  border-right: 1px solid var(--border-default);
  border-bottom: 1px solid var(--border-default);
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-nav-cell:hover {
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-nav-cell.is-active {
  background-color: var(--accent);
  color: #FFFFFF;
  font-weight: 700;
}

.mobile-nav-count {
  padding: 1px 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-nav-cell.is-active .mobile-nav-count {
  background-color: #FAF6EC;
  color: #5C0826;
}

.mobile-drop-foot {
  border-top: 1px solid var(--border-default);
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mobile-user-summary {
  padding: 11px 13px;
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
  background-color: var(--surface-card);
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.mobile-account-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #FFFFFF;
  font-size: 13px;
  font-weight: 700;
  border: 1.5px solid rgba(255, 255, 255, 0.92);
  box-shadow: 0 0 0 1px rgba(20, 28, 38, 0.14);
  transition: background-color 200ms var(--ease-editorial);
}

.mobile-user-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.mobile-account-identity {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.mobile-account-sub {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.mobile-foot-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.mobile-password-btn,
.mobile-logout-btn {
  width: 100%;
  height: 40px;
  padding: 0 12px;
  font-size: 14px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  cursor: pointer;
  transition:
    background-color 140ms var(--ease-out-quart),
    border-color 140ms var(--ease-out-quart),
    color 140ms var(--ease-out-quart);
}

.mobile-password-btn {
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  color: var(--ink-primary);
}

.mobile-password-btn:hover {
  background-color: var(--bg-subtle);
  border-color: var(--ink-primary);
}

.mobile-logout-btn {
  border: 1px solid var(--accent-border);
  background-color: var(--accent-soft);
  color: var(--accent);
}

.mobile-logout-btn:hover {
  background-color: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}

.mobile-logout-btn--full {
  grid-column: 1 / -1;
}

.mobile-backdrop {
  position: fixed;
  inset: calc(var(--masthead-h) + 1px) 0 0 0;
  z-index: 35;
  background-color: rgba(18, 28, 45, 0.42);
  backdrop-filter: blur(3px);
}

.mobile-drop-enter-active {
  transition:
    opacity 200ms var(--ease-editorial),
    transform 220ms var(--ease-out-expo);
}

.mobile-drop-leave-active {
  transition:
    opacity 140ms var(--ease-in-fast),
    transform 140ms var(--ease-in-fast);
}

.mobile-drop-enter-from,
.mobile-drop-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0);
}

.masthead-joint-brand {
  --crest-h: 44px;
  --crest-word-h: 45px;
  --crest-gap: 10px;
}

.masthead-inner .masthead-joint-brand :deep(.brand-copy) {
  display: none;
}

.masthead-joint-brand :deep(.crest-trio) {
  gap: var(--crest-gap);
}

.masthead-joint-brand :deep(.crest-img) {
  height: var(--crest-h);
  filter: none;
}

.masthead-joint-brand :deep(.crest-img.is-round-emblem) {
  width: var(--crest-h);
  height: var(--crest-h);
  filter: none;
}

.masthead-joint-brand :deep(.crest-slot.is-wordmark .crest-img) {
  height: var(--crest-word-h);
  filter: none;
}

.masthead-inner.has-grade-switcher .masthead-cmd-text,
.masthead-inner.has-grade-switcher .masthead-cmd-kbd {
  display: none;
}

.masthead-inner.has-grade-switcher .masthead-inbox-btn,
.masthead-inner.has-grade-switcher .masthead-cmd-btn {
  width: 34px;
  height: 34px;
  padding: 0;
  justify-content: center;
}

.masthead-inner.has-grade-switcher .masthead-nav-btn {
  padding: 0 7px;
  font-size: 14px;
  gap: 3px;
}

.masthead-inner.has-grade-switcher .grade-pill-btn {
  padding: 0 8px;
  font-size: 12px;
}

@media (max-width: 1500px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 18px;
    gap: 10px;
  }

  .masthead-nav-btn {
    padding: 0 7.5px;
    font-size: 14px;
  }

  .masthead-cmd-kbd {
    display: none;
  }

  .user-menu-trigger {
    max-width: 214px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav {
    gap: 1px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 5.5px;
    font-size: 13.5px;
    gap: 2px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 7px;
    font-size: 12px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-dot,
  .masthead-inner.has-grade-switcher .user-trigger-role {
    display: none;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 156px;
    padding: 0 9px;
    gap: 5px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 100px;
  }

  .masthead-inner.has-grade-switcher .masthead-right {
    gap: 6px;
  }
}

@media (max-width: 1380px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 14px;
    gap: 8px;
  }

  .masthead-joint-brand {
    --crest-h: 36px;
    --crest-word-h: 37px;
    --crest-gap: 7px;
  }

  .masthead-nav {
    gap: 1px;
  }

  .masthead-nav-btn {
    padding: 0 6px;
    font-size: 13.5px;
    gap: 3px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 4px;
    font-size: 13px;
    gap: 2px;
  }

  .masthead-inner.has-grade-switcher .nav-sup {
    min-width: 16px;
    height: 16px;
    padding: 0 3.5px;
    font-size: 11.5px;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 34px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 5.5px;
    font-size: 11.5px;
  }

  .masthead-cmd-text,
  .masthead-cmd-kbd {
    display: none;
  }

  .masthead-inbox-btn,
  .masthead-cmd-btn {
    width: 34px;
    height: 34px;
    padding: 0;
    justify-content: center;
  }

  .user-menu-trigger {
    height: 34px;
    max-width: 176px;
    padding: 0 9px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 136px;
    padding: 0 8px;
    gap: 4px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 88px;
  }

  .masthead-right {
    gap: 5px;
  }
}

@media (max-width: 1260px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 12px;
    gap: 6px;
  }

  .masthead-joint-brand {
    --crest-h: 31px;
    --crest-word-h: 32px;
    --crest-gap: 5px;
  }

  .masthead-inner.has-grade-switcher .masthead-joint-brand {
    --crest-h: 29px;
    --crest-word-h: 30px;
    --crest-gap: 4px;
  }

  .masthead-nav-btn {
    padding: 0 4.5px;
    font-size: 13px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 3px;
    font-size: 12.5px;
    gap: 1.5px;
  }

  .nav-sup {
    min-width: 16px;
    height: 16px;
    padding: 0 3px;
    font-size: 11.5px;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 32px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 4.5px;
    font-size: 11.5px;
  }

  .masthead-inbox-btn,
  .masthead-cmd-btn {
    width: 32px;
    height: 32px;
  }

  .user-menu-trigger {
    height: 32px;
    padding: 0 8px;
    max-width: 152px;
    font-size: 12.5px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 116px;
    padding: 0 7px;
    gap: 4px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 78px;
  }

  .masthead-right {
    gap: 5px;
  }
}

@media (max-width: 1150px) and (min-width: 1024px) {
  .masthead-inner {
    padding: 0 10px;
    gap: 4px;
  }

  .masthead-joint-brand {
    --crest-h: 27px;
    --crest-word-h: 28px;
    --crest-gap: 4px;
  }

  .masthead-inner.has-grade-switcher .masthead-joint-brand {
    --crest-h: 24px;
    --crest-word-h: 25px;
    --crest-gap: 3px;
  }

  .masthead-nav {
    gap: 0;
  }

  .masthead-nav-btn {
    padding: 0 3.5px;
    font-size: 12.5px;
  }

  .masthead-inner.has-grade-switcher .masthead-nav-btn {
    padding: 0 2.5px;
    font-size: 12px;
    gap: 1px;
    letter-spacing: 0;
  }

  .nav-sup {
    min-width: 15px;
    height: 15px;
    padding: 0 2.5px;
    font-size: 11.5px;
    margin-left: 0;
  }

  .masthead-inner.has-grade-switcher .masthead-grade-switcher {
    height: 30px;
  }

  .masthead-inner.has-grade-switcher .grade-pill-btn {
    padding: 0 4px;
    font-size: 11.5px;
    letter-spacing: 0;
  }

  .masthead-inbox-btn,
  .masthead-cmd-btn {
    width: 30px;
    height: 30px;
  }

  .masthead-inbox-badge {
    top: -5px;
    right: -5px;
    min-width: 17px;
    height: 17px;
    padding: 0 3px;
    font-size: 11.5px;
  }

  .user-trigger-dot,
  .user-trigger-role,
  .user-trigger-icon {
    display: none;
  }

  .user-menu-trigger {
    height: 30px;
    max-width: 110px;
    padding: 0 6px;
    gap: 3px;
    font-size: 12px;
  }

  .user-trigger-name {
    max-width: 78px;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 92px;
    padding: 0 6px;
    gap: 3px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-name {
    max-width: 64px;
  }

  .masthead-right {
    gap: 4px;
  }
}

@media (max-width: 1023px) {
  .masthead-inner {
    padding: 0 18px;
  }

  .masthead-joint-brand {
    --crest-h: 42px;
    --crest-word-h: 43px;
  }

  .masthead-nav,
  .masthead-cmd-kbd {
    display: none;
  }

  .mobile-toggle-btn {
    display: inline-flex;
  }
}

@media (max-width: 860px) {
  .masthead-joint-brand {
    --crest-h: 38px;
    --crest-word-h: 39px;
  }

  .masthead-inner.has-grade-switcher .user-trigger-dot,
  .masthead-inner.has-grade-switcher .user-trigger-role {
    display: none;
  }

  .masthead-inner.has-grade-switcher .user-menu-trigger {
    max-width: 136px;
    padding: 0 8px;
  }
}

@media (max-width: 720px) {
  .masthead-grade-switcher {
    display: none;
  }
}

@media (max-width: 640px) {
  .masthead-inner {
    padding: 0 14px;
    gap: 8px;
  }

  .masthead-joint-brand {
    --crest-h: 34px;
    --crest-word-h: 35px;
  }

  .masthead-cmd-text,
  .user-trigger-dot,
  .user-trigger-role {
    display: none;
  }

  .masthead-inbox-btn,
  .masthead-cmd-btn {
    width: 34px;
    height: 34px;
    padding: 0;
  }

  .user-menu-trigger {
    max-width: 108px;
    padding: 0 8px;
  }

  .user-dropdown {
    right: -42px;
    width: min(296px, calc(100vw - 24px));
  }
}

@media (max-width: 520px) {
  .masthead-inner {
    padding: 0 10px;
    gap: 6px;
    max-width: 100%;
    overflow-x: clip;
  }

  .masthead-joint-brand {
    --crest-h: 24px;
    --crest-word-h: 25px;
    --crest-gap: 6px;
    --crest-sep-h: 18px;
    gap: 6px;
  }

  .masthead-right {
    gap: 6px;
  }

  .masthead-inbox-btn,
  .masthead-cmd-btn,
  .mobile-toggle-btn {
    width: 34px;
    height: 34px;
  }

  .user-menu-wrap {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .user-drop-stagger {
    animation: none;
  }

  .masthead,
  .masthead::after,
  .brand-anchor,
  .masthead-nav-btn,
  .masthead-nav-btn::before,
  .masthead-grade-switcher,
  .grade-pill-btn,
  .grade-pill-thumb,
  .masthead-inbox-btn,
  .masthead-inbox-icon,
  .masthead-inbox-badge,
  .masthead-cmd-btn,
  .masthead-cmd-icon,
  .masthead-cmd-kbd,
  .user-menu-trigger,
  .user-trigger-avatar,
  .user-trigger-role,
  .user-trigger-caret,
  .user-drop-avatar,
  .user-drop-item,
  .user-item-icon,
  .user-logout-btn,
  .mobile-toggle-btn,
  .mobile-grade-cell,
  .mobile-nav-cell,
  .mobile-account-avatar,
  .mobile-password-btn,
  .mobile-logout-btn,
  .nav-active-bar,
  .user-drop-enter-active,
  .user-drop-leave-active,
  .mobile-drop-enter-active,
  .mobile-drop-leave-active {
    transition-duration: 0.01ms !important;
  }

  .masthead::after,
  .user-drop-enter-from,
  .user-drop-leave-to,
  .mobile-drop-enter-from,
  .mobile-drop-leave-to,
  .grade-pill-btn:active:not(:disabled),
  .masthead-inbox-btn:hover,
  .masthead-inbox-btn.is-open,
  .masthead-inbox-btn:active,
  .masthead-inbox-btn:hover .masthead-inbox-icon,
  .masthead-inbox-btn.is-open .masthead-inbox-icon,
  .masthead-inbox-btn:hover .masthead-inbox-badge,
  .masthead-cmd-btn:hover,
  .masthead-cmd-btn.is-open,
  .masthead-cmd-btn:active,
  .masthead-cmd-btn:hover .masthead-cmd-icon,
  .masthead-cmd-btn.is-open .masthead-cmd-icon,
  .masthead-cmd-btn:active .masthead-cmd-kbd,
  .user-menu-trigger:hover,
  .user-menu-trigger:active,
  .user-menu-trigger:hover .user-trigger-avatar,
  .user-drop-item:active,
  .user-drop-item:hover .user-item-icon,
  .user-logout-btn:active {
    transform: none;
  }

  .masthead-grade-progress-bar {
    animation: none;
    transform: none;
    background: var(--brass-bright);
    opacity: 0.92;
  }
}
</style>
