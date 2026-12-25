<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import {
  GraduationCap,
  ShieldCheck,
  BookOpenCheck,
  AlertCircle,
  Clock,
  Eye,
  EyeOff,
  X,
} from 'lucide-vue-next'
import api, { setAuthSession, pushToast } from '../../api/client'
import { extractErrorMessage } from '../../utils/format'
import SzuJointBrand from '../ui/SzuJointBrand.vue'

const props = defineProps({
  initialMode: { type: String, default: 'login' },
  initialRole: { type: String, default: 'STUDENT' },
})

const emit = defineEmits(['back', 'login-success'])

const GRADE_CLASS_OPTIONS = Object.freeze([
  { value: 1, label: '2024级人工智能（IEEE荣誉班）' },
  { value: 2, label: '2025级人工智能（IEEE荣誉班）' },
  { value: 3, label: '2026级人工智能（IEEE荣誉班）' },
])

const ROLE_OPTIONS = Object.freeze([
  {
    value: 'STUDENT',
    title: '学生登录',
    desc: '活动报名签到、必读通知确认、请销假申请、班费查看与民主评议',
    icon: GraduationCap,
  },
  {
    value: 'COMMITTEE',
    title: '班委登录',
    desc: '组织班级活动、发布必读通知、班费收支经办与日常班务台账',
    icon: ShieldCheck,
  },
  {
    value: 'TEACHER',
    title: '教师登录',
    desc: '2024–2026 级跨年级切换、学生跟进、请假审批与经费核批',
    icon: BookOpenCheck,
  },
])

const GENDERS = Object.freeze([
  { value: 'M', label: '男' },
  { value: 'F', label: '女' },
])

const authMode = ref(props.initialMode === 'register' ? 'register' : 'login')
const selectedRole = ref(
  ROLE_OPTIONS.some((item) => item.value === props.initialRole) ? props.initialRole : 'STUDENT',
)
const account = ref('')
const password = ref('')
const showPassword = ref(false)
const submitting = ref(false)
const errorMsg = ref('')
const errorField = ref('')

const rateLimitRemaining = ref(0)
let rateLimitTimer = null

const regClassId = ref(1)
const regStudentNo = ref('')
const regRealName = ref('')
const regGender = ref('M')
const regDormRoom = ref('')
const regPassword = ref('')
const showRegPassword = ref(false)

const accountInputRef = ref(null)
const passwordInputRef = ref(null)
const regStudentNoInputRef = ref(null)
const regRealNameInputRef = ref(null)
const regPasswordInputRef = ref(null)
const roleBtnRefs = ref([])
const genderBtnRefs = ref([])

let isUnmounted = false
let pendingFormFocus = false

function clearError() {
  errorMsg.value = ''
  errorField.value = ''
}

function clearRateLimitCountdown() {
  if (rateLimitTimer !== null) {
    clearInterval(rateLimitTimer)
    rateLimitTimer = null
  }
  rateLimitRemaining.value = 0
}

function startRateLimitCountdown(seconds) {
  clearRateLimitCountdown()
  const parsed = Number(seconds)
  rateLimitRemaining.value = Number.isFinite(parsed) && parsed > 0 ? Math.ceil(parsed) : 60
  rateLimitTimer = setInterval(() => {
    if (isUnmounted || rateLimitRemaining.value <= 1) {
      clearRateLimitCountdown()
    } else {
      rateLimitRemaining.value -= 1
    }
  }, 1000)
}

watch(account, (nextVal, prevVal) => {
  if (nextVal !== prevVal && rateLimitRemaining.value > 0) clearRateLimitCountdown()
})

const activeRoleMeta = computed(
  () => ROLE_OPTIONS.find((item) => item.value === selectedRole.value) || ROLE_OPTIONS[0],
)

const selectedRoleIndex = computed(() =>
  Math.max(0, ROLE_OPTIONS.findIndex((item) => item.value === selectedRole.value)),
)

const selectedGenderIndex = computed(() =>
  Math.max(0, GENDERS.findIndex((item) => item.value === regGender.value)),
)

const selectedRegClassLabel = computed(
  () =>
    GRADE_CLASS_OPTIONS.find((item) => item.value === Number(regClassId.value))?.label ||
    GRADE_CLASS_OPTIONS[0].label,
)

const accountLabel = computed(() => (selectedRole.value === 'TEACHER' ? '教工号或教师姓名' : '学号'))

const accountPlaceholder = computed(() =>
  selectedRole.value === 'TEACHER'
    ? '请输入教工号或导师/辅导员姓名（如 陆承安 / 方致远）'
    : '请输入深圳大学学号',
)

function focusInitialInput() {
  if (isUnmounted) return
  const el = authMode.value === 'register' ? regStudentNoInputRef.value : accountInputRef.value
  el?.focus({ preventScroll: true })
}

function handleBackToWelcome() {
  clearError()
  clearRateLimitCountdown()
  authMode.value = 'login'
  emit('back')
}

function selectRole(roleValue, shouldFocusAccount = false) {
  selectedRole.value = roleValue
  clearError()
  if (shouldFocusAccount && !account.value.trim()) {
    accountInputRef.value?.focus({ preventScroll: true })
  }
}

function stepSegmentedIndex(event, idx, total) {
  if (event.key === 'ArrowRight' || event.key === 'ArrowDown') return (idx + 1) % total
  if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') return (idx - 1 + total) % total
  return -1
}

function handleRoleKeydown(event, idx) {
  const nextIdx = stepSegmentedIndex(event, idx, ROLE_OPTIONS.length)
  if (nextIdx < 0) return
  event.preventDefault()
  selectRole(ROLE_OPTIONS[nextIdx].value, false)
  roleBtnRefs.value[nextIdx]?.focus({ preventScroll: true })
}

function handleGenderKeydown(event, idx) {
  const nextIdx = stepSegmentedIndex(event, idx, GENDERS.length)
  if (nextIdx < 0) return
  event.preventDefault()
  regGender.value = GENDERS[nextIdx].value
  clearError()
  genderBtnRefs.value[nextIdx]?.focus({ preventScroll: true })
}

function handleAccountInput() {
  clearError()
  if (rateLimitRemaining.value > 0) clearRateLimitCountdown()
}

function clearAccountInput() {
  account.value = ''
  clearError()
  clearRateLimitCountdown()
  accountInputRef.value?.focus({ preventScroll: true })
}

function switchAuthMode(mode) {
  clearError()
  clearRateLimitCountdown()
  if (mode === 'login') selectedRole.value = 'STUDENT'
  pendingFormFocus = true
  authMode.value = mode
}

function handleFormEntered() {
  if (isUnmounted || !pendingFormFocus) return
  pendingFormFocus = false
  nextTick(() => {
    focusInitialInput()
  })
}

function formatFriendlyLoginError(err, trimmedAccount, roleMode) {
  const rawMessage =
    extractErrorMessage(err, '登录失败，请核对账号、密码与所选登录身份') ||
    '登录失败，请核对账号、密码与所选登录身份'
  if (rawMessage.includes('不存在')) {
    if (roleMode === 'TEACHER' && /^\d{10,}$/.test(trimmedAccount)) {
      return `未找到对应教师账号「${trimmedAccount}」。若您是同学或班委，请切换为「学生登录」或「班委登录」。`
    }
    if (roleMode !== 'TEACHER' && /^T\d+/i.test(trimmedAccount)) {
      return `未找到学号「${trimmedAccount}」。若您是指导导师或辅导员，请切换为「教师登录」。`
    }
  }
  return rawMessage
}

async function performLogin() {
  if (submitting.value || rateLimitRemaining.value > 0) return

  const trimmedAccount = account.value.trim()
  if (!trimmedAccount) {
    errorField.value = 'account'
    errorMsg.value =
      selectedRole.value === 'TEACHER'
        ? '请输入您的教工号或教师姓名（如 陆承安 / 方致远）'
        : '请输入您的深大学号'
    accountInputRef.value?.focus()
    return
  }
  if (!password.value) {
    errorField.value = 'password'
    errorMsg.value = '请输入登录密码'
    passwordInputRef.value?.focus()
    return
  }

  submitting.value = true
  clearError()
  try {
    const res = await api.post('/auth/login', {
      account: trimmedAccount,
      password: password.value,
      login_type: selectedRole.value,
      expected_role: selectedRole.value,
    })

    clearRateLimitCountdown()
    setAuthSession({ token: res.access_token || res.token, user: res.user })
    pushToast({
      type: 'success',
      title: '登录成功',
      message: `欢迎进入平台，${res.user?.name || ''}`,
    })
    emit('login-success', res.user)
  } catch (err) {
    if (err?.status === 429) {
      clearError()
      startRateLimitCountdown(err.retryAfter || 60)
    } else {
      errorMsg.value = formatFriendlyLoginError(err, trimmedAccount, selectedRole.value)
    }
  } finally {
    if (!isUnmounted) submitting.value = false
  }
}

async function performRegister() {
  if (submitting.value) return

  const trimmedStudentNo = regStudentNo.value.trim()
  const trimmedName = regRealName.value.trim()
  const trimmedDorm = regDormRoom.value.trim()

  if (!/^[A-Za-z0-9]{8,20}$/.test(trimmedStudentNo)) {
    errorField.value = 'regStudentNo'
    errorMsg.value = '请输入 8–20 位数字或字母格式的深圳大学学号（如 2026681199）'
    regStudentNoInputRef.value?.focus()
    return
  }
  if (!trimmedName || trimmedName.length > 50) {
    errorField.value = 'regRealName'
    errorMsg.value = '请输入您的真实姓名（1–50 个字符）'
    regRealNameInputRef.value?.focus()
    return
  }
  if (!regPassword.value || regPassword.value.length < 6) {
    errorField.value = 'regPassword'
    errorMsg.value = '请设置不少于 6 位的登录密码'
    regPasswordInputRef.value?.focus()
    return
  }

  submitting.value = true
  clearError()
  try {
    const res = await api.post('/auth/register', {
      class_id: Number(regClassId.value) || 1,
      student_no: trimmedStudentNo,
      real_name: trimmedName,
      gender: regGender.value === 'F' ? 'F' : 'M',
      dorm_room: trimmedDorm || null,
      password: regPassword.value,
    })

    setAuthSession({ token: res.access_token || res.token, user: res.user })
    pushToast({
      type: 'success',
      title: '学籍注册成功',
      message: `欢迎加入${res.user?.class_name || '人工智能（IEEE荣誉班）'}，${res.user?.name || trimmedName}`,
    })
    emit('login-success', res.user)
  } catch (err) {
    errorMsg.value =
      extractErrorMessage(err, '学籍注册失败，请检查学号或输入信息后重试') ||
      '学籍注册失败，请检查学号或输入信息后重试'
  } finally {
    if (!isUnmounted) submitting.value = false
  }
}

onBeforeUnmount(() => {
  isUnmounted = true
  clearRateLimitCountdown()
})

defineExpose({ focusInitialInput })
</script>

<template>
  <div class="portal-auth-view">
    <header class="auth-topbar">
      <div class="auth-topbar-inner">
        <div
          class="auth-brand-host"
          title="深圳大学人工智能学院 · 大数据系统计算技术国家工程实验室"
        >
          <SzuJointBrand variant="light" size="md" :full-university-logo="true" />
        </div>

        <button
          type="button"
          class="back-cover-btn"
          title="返回欢迎封面"
          @click="handleBackToWelcome"
        >
          <span class="back-cover-arrow" aria-hidden="true">←</span>
          <span>返回欢迎封面</span>
        </button>
      </div>
    </header>

    <main class="auth-stage-body">
      <section class="auth-card" aria-labelledby="auth-card-title">
        <div class="auth-card-crown" aria-hidden="true" />

        <div class="auth-card-head">
          <h1 id="auth-card-title" class="auth-card-heading">
            {{ authMode === 'register' ? '新生学籍注册' : '统一身份登录' }}
          </h1>
          <p class="auth-card-sub">
            {{
              authMode === 'register'
                ? '面向 2024—2026 级人工智能（IEEE荣誉班）新转入或新报到同学，建档后直接进入个人工作台'
                : '选择您的登录身份，输入学号、教工号或教师姓名与登录密码'
            }}
          </p>
        </div>

        <Transition name="auth-form-switch" mode="out-in" @after-enter="handleFormEntered">
          <form
            v-if="authMode === 'login'"
            key="form-login"
            class="auth-form"
            novalidate
            @submit.prevent="performLogin"
          >
            <div class="auth-step-block">
              <div class="role-segmented-tabs" role="radiogroup" aria-label="选择登录身份">
                <span
                  class="role-seg-indicator"
                  :style="{ '--seg-index': selectedRoleIndex }"
                  aria-hidden="true"
                />
                <button
                  v-for="(item, idx) in ROLE_OPTIONS"
                  :key="item.value"
                  :ref="(el) => { if (el) roleBtnRefs[idx] = el }"
                  type="button"
                  role="radio"
                  class="role-seg-tab"
                  :class="{ 'is-selected': selectedRole === item.value }"
                  :aria-checked="selectedRole === item.value"
                  :tabindex="selectedRole === item.value ? 0 : -1"
                  :title="`${item.title}：${item.desc}`"
                  @click="selectRole(item.value, true)"
                  @keydown="handleRoleKeydown($event, idx)"
                >
                  <component :is="item.icon" :size="15" aria-hidden="true" />
                  <span>{{ item.title }}</span>
                </button>
              </div>

              <Transition name="role-hint" mode="out-in">
                <p :key="activeRoleMeta.value" class="role-scope-hint">
                  {{ activeRoleMeta.desc }}
                </p>
              </Transition>
            </div>

            <div class="credentials-fields">
              <div class="field">
                <label class="field-label" for="portal-account-input">
                  {{ accountLabel }}
                </label>
                <div class="input-frame">
                  <input
                    id="portal-account-input"
                    ref="accountInputRef"
                    v-model="account"
                    name="username"
                    type="text"
                    class="ed-input auth-input tabular-nums"
                    :class="{ 'is-invalid': errorField === 'account' }"
                    :aria-invalid="errorField === 'account' ? 'true' : undefined"
                    :placeholder="accountPlaceholder"
                    autocomplete="username"
                    autocapitalize="off"
                    spellcheck="false"
                    @input="handleAccountInput"
                  />
                  <button
                    v-if="account"
                    type="button"
                    class="input-aux-btn"
                    :aria-label="`清空${accountLabel}`"
                    :title="`清空${accountLabel}`"
                    @click="clearAccountInput"
                  >
                    <X :size="15" aria-hidden="true" />
                  </button>
                </div>
              </div>

              <div class="field">
                <label class="field-label" for="portal-password-input">登录密码</label>
                <div class="input-frame">
                  <input
                    id="portal-password-input"
                    ref="passwordInputRef"
                    v-model="password"
                    name="password"
                    :type="showPassword ? 'text' : 'password'"
                    class="ed-input auth-input"
                    :class="{ 'is-invalid': errorField === 'password' }"
                    :aria-invalid="errorField === 'password' ? 'true' : undefined"
                    placeholder="请输入登录密码"
                    autocomplete="current-password"
                    spellcheck="false"
                    @input="clearError"
                  />
                  <button
                    type="button"
                    class="input-aux-btn"
                    :aria-label="showPassword ? '隐藏登录密码' : '显示登录密码'"
                    :title="showPassword ? '隐藏登录密码' : '显示登录密码'"
                    @click="showPassword = !showPassword"
                  >
                    <EyeOff v-if="showPassword" :size="15" aria-hidden="true" />
                    <Eye v-else :size="15" aria-hidden="true" />
                  </button>
                </div>
              </div>
            </div>

            <Transition name="auth-alert" mode="out-in">
              <div
                v-if="rateLimitRemaining > 0"
                key="rate-limit"
                class="auth-rate-limit-banner"
                role="alert"
                aria-live="polite"
              >
                <Clock :size="16" class="auth-rate-limit-icon" aria-hidden="true" />
                <span class="tabular-nums">
                  登录失败次数过多，请在 {{ rateLimitRemaining }} 秒后重试
                </span>
              </div>

              <div
                v-else-if="errorMsg"
                key="error-msg"
                class="auth-error-banner"
                role="alert"
                aria-live="polite"
              >
                <AlertCircle :size="16" class="auth-error-icon" aria-hidden="true" />
                <span>{{ errorMsg }}</span>
              </div>
            </Transition>

            <button
              type="submit"
              class="auth-submit-btn tabular-nums"
              :disabled="submitting || rateLimitRemaining > 0"
            >
              <template v-if="rateLimitRemaining > 0">
                冷却中（{{ rateLimitRemaining }}s）
              </template>
              <template v-else-if="submitting">正在验证身份并登录…</template>
              <template v-else>确认登录</template>
            </button>

            <div v-if="selectedRole === 'STUDENT'" class="auth-mode-switch-row">
              <span class="auth-switch-hint">尚未在本平台激活学籍？</span>
              <button
                type="button"
                class="auth-switch-link"
                @click="switchAuthMode('register')"
              >
                新转入同学注册激活 →
              </button>
            </div>
          </form>

          <form
            v-else
            key="form-register"
            class="auth-form"
            novalidate
            @submit.prevent="performRegister"
          >
            <div class="credentials-fields">
              <div class="field">
                <label class="field-label" for="reg-class-select">所属年级</label>
                <select
                  id="reg-class-select"
                  v-model.number="regClassId"
                  class="ed-select auth-input auth-select"
                  :title="selectedRegClassLabel"
                  @change="clearError"
                >
                  <option
                    v-for="cls in GRADE_CLASS_OPTIONS"
                    :key="cls.value"
                    :value="cls.value"
                  >
                    {{ cls.label }}
                  </option>
                </select>
              </div>

              <div class="form-grid-2">
                <div class="field">
                  <label class="field-label" for="reg-student-no">学号</label>
                  <input
                    id="reg-student-no"
                    ref="regStudentNoInputRef"
                    v-model="regStudentNo"
                    type="text"
                    class="ed-input auth-input tabular-nums"
                    :class="{ 'is-invalid': errorField === 'regStudentNo' }"
                    :aria-invalid="errorField === 'regStudentNo' ? 'true' : undefined"
                    placeholder="例如 2026681199"
                    autocapitalize="off"
                    spellcheck="false"
                    @input="clearError"
                  />
                </div>

                <div class="field">
                  <label class="field-label" for="reg-real-name">真实姓名</label>
                  <input
                    id="reg-real-name"
                    ref="regRealNameInputRef"
                    v-model="regRealName"
                    type="text"
                    class="ed-input auth-input"
                    :class="{ 'is-invalid': errorField === 'regRealName' }"
                    :aria-invalid="errorField === 'regRealName' ? 'true' : undefined"
                    placeholder="请输入本人姓名"
                    spellcheck="false"
                    @input="clearError"
                  />
                </div>
              </div>

              <div class="form-grid-2">
                <div class="field">
                  <span id="reg-gender-label" class="field-label">性别</span>
                  <div
                    class="gender-segmented"
                    role="radiogroup"
                    aria-labelledby="reg-gender-label"
                  >
                    <span
                      class="gender-seg-indicator"
                      :style="{ '--seg-index': selectedGenderIndex }"
                      aria-hidden="true"
                    />
                    <button
                      v-for="(g, idx) in GENDERS"
                      :key="g.value"
                      :ref="(el) => { if (el) genderBtnRefs[idx] = el }"
                      type="button"
                      role="radio"
                      class="gender-seg-btn"
                      :class="{ 'is-selected': regGender === g.value }"
                      :aria-checked="regGender === g.value"
                      :tabindex="regGender === g.value ? 0 : -1"
                      @click="regGender = g.value; clearError()"
                      @keydown="handleGenderKeydown($event, idx)"
                    >
                      {{ g.label }}
                    </button>
                  </div>
                </div>

                <div class="field">
                  <label class="field-label" for="reg-dorm-room">
                    <span>沧海社区宿舍 <span class="label-optional">（选填）</span></span>
                  </label>
                  <input
                    id="reg-dorm-room"
                    v-model="regDormRoom"
                    type="text"
                    class="ed-input auth-input"
                    placeholder="如 乔木阁 512"
                    spellcheck="false"
                    @input="clearError"
                  />
                </div>
              </div>

              <div class="field">
                <label class="field-label" for="reg-password-input">登录密码</label>
                <div class="input-frame">
                  <input
                    id="reg-password-input"
                    ref="regPasswordInputRef"
                    v-model="regPassword"
                    :type="showRegPassword ? 'text' : 'password'"
                    class="ed-input auth-input"
                    :class="{ 'is-invalid': errorField === 'regPassword' }"
                    :aria-invalid="errorField === 'regPassword' ? 'true' : undefined"
                    placeholder="请设置不少于 6 位的登录密码"
                    autocomplete="new-password"
                    spellcheck="false"
                    @input="clearError"
                  />
                  <button
                    type="button"
                    class="input-aux-btn"
                    :aria-label="showRegPassword ? '隐藏登录密码' : '显示登录密码'"
                    :title="showRegPassword ? '隐藏登录密码' : '显示登录密码'"
                    @click="showRegPassword = !showRegPassword"
                  >
                    <EyeOff v-if="showRegPassword" :size="15" aria-hidden="true" />
                    <Eye v-else :size="15" aria-hidden="true" />
                  </button>
                </div>
              </div>
            </div>

            <Transition name="auth-alert">
              <div v-if="errorMsg" class="auth-error-banner" role="alert" aria-live="polite">
                <AlertCircle :size="16" class="auth-error-icon" aria-hidden="true" />
                <span>{{ errorMsg }}</span>
              </div>
            </Transition>

            <button type="submit" class="auth-submit-btn" :disabled="submitting">
              {{ submitting ? '正在创建学籍档案并进入…' : '提交注册并进入工作台' }}
            </button>

            <div class="auth-mode-switch-row">
              <span class="auth-switch-hint">已有本班学籍账号？</span>
              <button
                type="button"
                class="auth-switch-link"
                @click="switchAuthMode('login')"
              >
                ← 返回已有账号登录
              </button>
            </div>
          </form>
        </Transition>
      </section>
    </main>

    <footer class="portal-footer">
      <div class="portal-footer-inner">
        <span>深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室</span>
        <span>{{ authMode === 'register' ? '2024–2026 级新生学籍注册' : '统一身份认证登录' }}</span>
      </div>
    </footer>
  </div>
</template>

<style scoped>
@keyframes authCardArrive {
  from {
    opacity: 0;
    transform: translate3d(0, 10px, 0);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}

.portal-auth-view {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
  background-color: var(--bg-canvas);
  background-image: linear-gradient(180deg, rgba(122, 12, 53, 0.03) 0%, transparent 28%);
}

.auth-topbar {
  background-color: var(--surface-card);
  border-bottom: 1px solid var(--border-subtle);
  padding: 14px clamp(20px, 4vw, 48px);
}

.auth-topbar-inner {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.auth-brand-host {
  display: inline-flex;
  align-items: center;
  min-width: 0;
  max-width: 100%;
}

.back-cover-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 14px;
  background-color: transparent;
  color: var(--ink-secondary);
  border: 1px solid var(--border-default);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    background-color 180ms var(--ease-editorial),
    transform 180ms var(--ease-spring-soft);
}

.back-cover-btn:hover {
  color: var(--accent);
  border-color: var(--accent-border);
  background-color: var(--accent-soft);
}

.back-cover-btn:active {
  transform: scale(0.985);
}

.back-cover-arrow {
  display: inline-block;
  transition: transform 220ms var(--ease-out-expo);
}

.back-cover-btn:hover .back-cover-arrow {
  transform: translate3d(-3px, 0, 0);
}

.auth-stage-body {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(24px, 4vh, 44px) 20px;
}

.auth-card {
  position: relative;
  width: 100%;
  max-width: 540px;
  background-color: var(--surface-elevated);
  border: 1px solid var(--border-default);
  box-shadow: var(--shadow-floating-glass);
  padding: 32px clamp(22px, 4vw, 36px) 28px;
  transition:
    border-color 240ms var(--ease-editorial),
    box-shadow 260ms var(--ease-editorial);
  animation: authCardArrive 460ms var(--ease-out-expo) 60ms both;
}

.auth-card:focus-within {
  border-color: var(--border-brand-wine);
  box-shadow:
    var(--shadow-floating-glass),
    0 12px 28px -12px rgba(122, 12, 53, 0.14);
}

.auth-card-crown {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(
    90deg,
    var(--accent) 0%,
    var(--accent-bright) 52%,
    var(--brass-bright) 82%,
    var(--brass) 100%
  );
}

.auth-card-head {
  margin-bottom: 22px;
}

.auth-card-heading {
  margin: 0 0 6px;
  font-family: var(--font-display);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink-primary);
  letter-spacing: 0.01em;
}

.auth-card-sub {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-secondary);
  line-height: 1.55;
}

.auth-form-switch-enter-active {
  transition:
    opacity 280ms var(--ease-out-expo),
    transform 320ms var(--ease-out-expo);
}

.auth-form-switch-leave-active {
  transition:
    opacity 160ms var(--ease-in-fast),
    transform 160ms var(--ease-editorial);
}

.auth-form-switch-enter-from {
  opacity: 0;
  transform: translate3d(0, 10px, 0);
}

.auth-form-switch-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0);
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.auth-step-block {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.role-segmented-tabs {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
}

.role-seg-indicator {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 4px;
  width: calc((100% - 16px) / 3);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 2px 6px -2px rgba(20, 28, 38, 0.09);
  transform: translate3d(calc(var(--seg-index, 0) * (100% + 4px)), 0, 0);
  transition: transform 300ms var(--ease-out-expo);
  pointer-events: none;
  z-index: 0;
}

.role-seg-tab {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 38px;
  padding: 0 10px;
  border: 1px solid transparent;
  color: var(--ink-secondary);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    transform 150ms var(--ease-spring-soft);
}

.role-seg-tab::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 58%, var(--brass-bright) 100%);
  transform: scaleX(0);
  transform-origin: center;
  opacity: 0;
  pointer-events: none;
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 200ms var(--ease-editorial);
}

.role-seg-tab svg {
  transition:
    transform 220ms var(--ease-out-expo),
    color 180ms var(--ease-editorial);
}

.role-seg-tab:hover:not(.is-selected) {
  color: var(--ink-primary);
  background-color: rgba(255, 255, 255, 0.56);
}

.role-seg-tab:hover:not(.is-selected)::before {
  transform: scaleX(0.46);
  opacity: 0.62;
}

.role-seg-tab:active {
  transform: translate3d(0, 1px, 0) scale(0.982);
}

.role-seg-tab.is-selected {
  color: var(--accent);
  font-weight: 700;
}

.role-seg-tab.is-selected::before {
  transform: scaleX(1);
  opacity: 1;
}

.role-seg-tab.is-selected svg {
  transform: scale(1.06);
}

.role-scope-hint {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-muted);
  min-height: 18px;
}

.role-hint-enter-active,
.role-hint-leave-active {
  transition:
    opacity 180ms var(--ease-out-expo),
    transform 180ms var(--ease-out-expo);
}

.role-hint-enter-from {
  opacity: 0;
  transform: translate3d(0, 4px, 0);
}

.role-hint-leave-to {
  opacity: 0;
  transform: translate3d(0, -3px, 0);
}

.credentials-fields {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.credentials-fields :deep(.field-label),
.credentials-fields .field-label {
  transition: color 200ms var(--ease-editorial);
}

.credentials-fields .field:focus-within .field-label {
  color: var(--accent-ink);
}

.label-optional {
  font-weight: 400;
  color: var(--ink-muted);
}

.input-frame {
  position: relative;
  display: flex;
  align-items: center;
}

.input-frame::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--accent-bright) 54%, var(--brass-bright) 100%);
  transform: scaleX(0);
  transform-origin: center;
  opacity: 0;
  transition:
    transform 280ms var(--ease-out-expo),
    opacity 200ms var(--ease-editorial);
  pointer-events: none;
}

.input-frame:focus-within::after {
  transform: scaleX(1);
  opacity: 1;
}

.input-frame:has(.is-invalid)::after {
  background: var(--danger);
}

.auth-input {
  height: 44px;
  padding: 0 13px;
  font-size: 14px;
  background-color: var(--surface-card);
  transition:
    border-color 220ms var(--ease-out-expo),
    box-shadow 260ms var(--ease-out-expo),
    background-color 200ms var(--ease-editorial);
}

.auth-input:hover:not(:focus):not(.is-invalid) {
  border-color: var(--border-hover-paper);
  background-color: #FFFFFF;
}

.auth-input:focus {
  background-color: #FFFFFF;
  border-color: var(--accent);
  box-shadow:
    inset 0 1px 2px rgba(122, 12, 53, 0.05),
    inset 0 0 0 1px rgba(122, 12, 53, 0.82),
    0 0 0 3px rgba(122, 12, 53, 0.11),
    0 3px 10px -4px rgba(122, 12, 53, 0.16);
}

.auth-input.is-invalid {
  border-color: var(--danger);
  background-color: #FDF9FA;
}

.auth-input.is-invalid:focus {
  box-shadow: inset 0 0 0 1px var(--danger), 0 0 0 3px rgba(142, 27, 58, 0.14);
}

.input-frame .auth-input {
  padding-right: 42px;
}

.auth-select {
  appearance: auto;
  cursor: pointer;
}

.gender-segmented {
  position: relative;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  padding: 3px;
  height: 44px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
}

.gender-seg-indicator {
  position: absolute;
  top: 3px;
  bottom: 3px;
  left: 3px;
  width: calc((100% - 10px) / 2);
  background-color: var(--surface-card);
  border: 1px solid var(--border-default);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 2px 6px -2px rgba(20, 28, 38, 0.09);
  transform: translate3d(calc(var(--seg-index, 0) * (100% + 4px)), 0, 0);
  transition: transform 280ms var(--ease-out-expo);
  pointer-events: none;
  z-index: 0;
}

.gender-seg-btn {
  position: relative;
  z-index: 1;
  border: 1px solid transparent;
  color: var(--ink-secondary);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color 180ms var(--ease-editorial),
    color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    transform 150ms var(--ease-spring-soft);
}

.gender-seg-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--brass-bright) 100%);
  transform: scaleX(0);
  transform-origin: center;
  opacity: 0;
  pointer-events: none;
  transition:
    transform 260ms var(--ease-out-expo),
    opacity 180ms var(--ease-editorial);
}

.gender-seg-btn:hover:not(.is-selected) {
  color: var(--ink-primary);
  background-color: rgba(255, 255, 255, 0.56);
}

.gender-seg-btn:hover:not(.is-selected)::before {
  transform: scaleX(0.45);
  opacity: 0.6;
}

.gender-seg-btn:active {
  transform: translate3d(0, 1px, 0) scale(0.98);
}

.gender-seg-btn.is-selected {
  color: var(--accent);
  font-weight: 700;
}

.gender-seg-btn.is-selected::before {
  transform: scaleX(1);
  opacity: 1;
}

.input-aux-btn {
  position: absolute;
  right: 6px;
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-muted);
  cursor: pointer;
  transition:
    color 160ms var(--ease-editorial),
    background-color 160ms var(--ease-editorial),
    transform 160ms var(--ease-spring-soft);
}

.input-aux-btn:hover {
  color: var(--ink-primary);
  background-color: var(--surface-hover);
}

.input-aux-btn:active {
  transform: scale(0.94);
}

.auth-error-banner,
.auth-rate-limit-banner {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 13px;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.5;
}

.auth-error-banner {
  background-color: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  color: var(--accent-ink);
}

.auth-rate-limit-banner {
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  color: var(--ink-primary);
}

.auth-error-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--danger);
}

.auth-rate-limit-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--brass);
}

.auth-alert-enter-active,
.auth-alert-leave-active {
  transition:
    opacity 180ms var(--ease-editorial),
    transform 180ms var(--ease-editorial);
}

.auth-alert-enter-from,
.auth-alert-leave-to {
  opacity: 0;
  transform: translate3d(0, -4px, 0);
}

.auth-submit-btn {
  position: relative;
  overflow: hidden;
  isolation: isolate;
  width: 100%;
  height: 44px;
  background-color: var(--accent);
  color: var(--ink-on-brand);
  border: 1px solid var(--accent-hover);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.03em;
  cursor: pointer;
  box-shadow: var(--shadow-inset-dark), var(--shadow-xs);
  transition:
    background-color 180ms var(--ease-editorial),
    border-color 180ms var(--ease-editorial),
    box-shadow 240ms var(--ease-out-expo),
    transform 160ms var(--ease-spring-soft);
}

.auth-submit-btn::after {
  content: '';
  position: absolute;
  top: -20%;
  bottom: -20%;
  left: -46%;
  width: 40%;
  background: linear-gradient(
    108deg,
    rgba(255, 255, 255, 0) 0%,
    rgba(255, 255, 255, 0.22) 48%,
    rgba(216, 188, 134, 0.16) 66%,
    rgba(255, 255, 255, 0) 100%
  );
  transform: translate3d(-165%, 0, 0) skewX(-22deg);
  transition: transform 0ms linear;
  pointer-events: none;
}

.auth-form:focus-within .auth-submit-btn:not(:disabled) {
  border-color: var(--accent-hover);
  box-shadow: var(--shadow-inset-brand), var(--shadow-brand-glow);
}

.auth-submit-btn:hover:not(:disabled) {
  background-color: var(--accent-hover);
  border-color: var(--accent-active);
  transform: translate3d(0, -1px, 0);
  box-shadow: var(--shadow-inset-brand), var(--shadow-brand-glow);
}

.auth-submit-btn:hover:not(:disabled)::after {
  transform: translate3d(440%, 0, 0) skewX(-22deg);
  transition: transform 620ms var(--ease-out-expo);
}

.auth-submit-btn:active:not(:disabled) {
  transform: translate3d(0, 0, 0) scale(0.988);
  box-shadow: var(--shadow-inset-press), var(--shadow-xs);
}

.auth-submit-btn:disabled {
  opacity: 0.62;
  cursor: not-allowed;
}

.auth-mode-switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-top: 14px;
  margin-top: 2px;
  border-top: 1px solid var(--border-subtle);
}

.auth-switch-hint {
  font-size: 12.5px;
  color: var(--ink-muted);
}

.auth-switch-link {
  padding: 2px 0;
  border-bottom: 1px solid transparent;
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition:
    color 160ms var(--ease-editorial),
    border-color 160ms var(--ease-editorial);
}

.auth-switch-link:hover {
  color: var(--accent-hover);
  border-bottom-color: var(--accent-hover);
}

.portal-footer {
  border-top: 1px solid var(--border-subtle);
  background-color: var(--bg-subtle);
  padding: 14px clamp(20px, 4vw, 48px);
}

.portal-footer-inner {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-muted);
}

@media (max-width: 600px) {
  .role-segmented-tabs {
    grid-template-columns: 1fr;
  }

  .role-seg-indicator {
    display: none;
  }

  .role-seg-tab.is-selected {
    background-color: var(--surface-card);
    border-color: var(--border-default);
    box-shadow: var(--shadow-xs), inset 0 2px 0 var(--accent);
  }
}

@media (prefers-reduced-motion: reduce) {
  .auth-card {
    animation: none !important;
  }

  .auth-form-switch-enter-active,
  .auth-form-switch-leave-active,
  .role-hint-enter-active,
  .role-hint-leave-active,
  .auth-alert-enter-active,
  .auth-alert-leave-active,
  .back-cover-btn,
  .back-cover-arrow,
  .auth-card,
  .role-seg-indicator,
  .role-seg-tab,
  .role-seg-tab::before,
  .role-seg-tab svg,
  .gender-seg-indicator,
  .gender-seg-btn,
  .gender-seg-btn::before,
  .credentials-fields .field-label,
  .input-frame::after,
  .auth-input,
  .input-aux-btn,
  .auth-submit-btn,
  .auth-submit-btn::after,
  .auth-switch-link {
    transition: none !important;
  }

  .auth-submit-btn::after {
    display: none;
  }

  .back-cover-btn:active,
  .back-cover-btn:hover .back-cover-arrow,
  .role-seg-tab:active,
  .role-seg-tab.is-selected svg,
  .gender-seg-btn:active,
  .input-aux-btn:active,
  .auth-submit-btn:hover:not(:disabled),
  .auth-submit-btn:active:not(:disabled) {
    transform: none;
  }
}
</style>
