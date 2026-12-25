<script setup>
import { ref, computed, watch } from 'vue'
import { Eye, EyeOff, Info, Check } from 'lucide-vue-next'
import api, {
  authState,
  getActivePersona,
  setAuthSession,
  pushToast,
} from '../api/client'
import { extractErrorMessage } from '../utils/format'
import BaseModal from './ui/BaseModal.vue'

const props = defineProps({
  profileOpen: { type: Boolean, default: false },
  passwordOpen: { type: Boolean, default: false },
  currentUser: { type: Object, default: null },
  authMode: { type: String, default: 'guest' },
})

const emit = defineEmits([
  'update:profileOpen',
  'update:passwordOpen',
  'profile-updated',
  'password-updated',
])

const PROFILE_AVATAR_PRESETS = Object.freeze([
  { hex: '#7A0C35', label: '荔园绛红' },
  { hex: '#182F53', label: '深大智算蓝' },
  { hex: '#1F6A58', label: '文山青玉' },
  { hex: '#8A6A2F', label: '荔枝古铜' },
  { hex: '#4A3B69', label: '南山黛紫' },
  { hex: '#36536E', label: '沧海石青' },
])

const PROFILE_PHONE_RE = /^1[3-9]\d{9}$/
const PROFILE_LANDLINE_RE = /^0\d{2,3}-\d{7,8}$/
const PROFILE_EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/
const PROFILE_HEX_RE = /^#[0-9A-Fa-f]{6}$/

const resolvedUser = computed(() => props.currentUser || getActivePersona() || {})

const currentRoleUpper = computed(() => {
  const u = resolvedUser.value
  const raw = String(u.role || '').trim().toUpperCase()
  if (raw === 'TEACHER' || u.is_teacher || Number(u.teacher_id) > 0) return 'TEACHER'
  if (raw === 'COMMITTEE' || u.is_committee || Number(u.committee_id) > 0) return 'COMMITTEE'
  return 'STUDENT'
})

const isTeacherProfile = computed(() => currentRoleUpper.value === 'TEACHER')

const profileIdentity = computed(() => {
  const u = resolvedUser.value
  const role = currentRoleUpper.value
  const accountNo =
    String(u.account || u.account_no || u.student_no || u.teacher_no || u.accountNo || '').trim() ||
    '—'

  if (role === 'TEACHER') {
    const rawName = String(u.name || u.real_name || '指导教师').trim()
    return {
      name: rawName.replace(/教授$/, '') || rawName,
      identity: u.position_name || u.duty || u.title || '辅导员',
      accountLabel: '教工号',
      accountNo,
    }
  }

  if (role === 'STUDENT') {
    const rawPos = String(u.position_name || u.duty || '').trim()
    const identity =
      rawPos && !['班级成员', '普通学生', '荣誉班学生', '学生'].includes(rawPos) ? rawPos : '学生'
    return {
      name: String(u.name || u.real_name || '荣誉班同学').trim(),
      identity,
      accountLabel: '学号',
      accountNo,
    }
  }

  return {
    name: String(u.name || u.real_name || '班委成员').trim(),
    identity: u.position_name || u.duty || u.title || '班委',
    accountLabel: '学号',
    accountNo,
  }
})

const profileAvatarInitial = computed(() => {
  const name = String(profileIdentity.value.name || '').trim()
  return name ? name.slice(0, 1) : '用'
})

const profileSubmitting = ref(false)
const profileError = ref('')
const initialProfileForm = ref({
  phone: '',
  email: '',
  avatarColor: '#182F53',
  officeLocation: '',
})
const profileForm = ref({
  phone: '',
  email: '',
  avatarColor: '#182F53',
  officeLocation: '',
})

const normalizedProfileColor = computed(() => {
  const raw = String(profileForm.value.avatarColor || '').trim()
  return PROFILE_HEX_RE.test(raw) ? raw.toUpperCase() : '#182F53'
})

const profileAvatarPreview = computed(() => {
  if (isTeacherProfile.value) return '#7A0C35'
  return normalizedProfileColor.value
})

const isProfileDirty = computed(() => {
  if (profileSubmitting.value) return false
  const cur = profileForm.value
  const init = initialProfileForm.value
  if (String(cur.phone || '').trim() !== String(init.phone || '').trim()) return true
  if (String(cur.email || '').trim() !== String(init.email || '').trim()) return true
  if (isTeacherProfile.value) {
    return String(cur.officeLocation || '').trim() !== String(init.officeLocation || '').trim()
  }
  return (
    String(cur.avatarColor || '').trim().toUpperCase() !==
    String(init.avatarColor || '').trim().toUpperCase()
  )
})

function hydrateProfileForm() {
  profileError.value = ''
  const u = resolvedUser.value
  const rawColor = String(u.avatar_color || '#182F53').trim().toUpperCase()
  const snapshot = {
    phone: String(u.phone || '').trim(),
    email: String(u.email || '').trim(),
    avatarColor: PROFILE_HEX_RE.test(rawColor) ? rawColor : '#182F53',
    officeLocation: String(u.office_location || u.office_room || '').trim(),
  }
  initialProfileForm.value = { ...snapshot }
  profileForm.value = { ...snapshot }
}

function closeProfileModal() {
  if (profileSubmitting.value) return
  profileError.value = ''
  emit('update:profileOpen', false)
}

watch(
  () => props.profileOpen,
  (open) => {
    if (open) {
      hydrateProfileForm()
    } else {
      profileError.value = ''
    }
  },
  { immediate: true },
)

watch(
  profileForm,
  () => {
    if (profileError.value) profileError.value = ''
  },
  { deep: true },
)

function selectProfileColor(hex) {
  profileForm.value.avatarColor = String(hex || '#182F53').toUpperCase()
}

function handleProfileColorPicker(event) {
  const val = String(event?.target?.value || '').trim().toUpperCase()
  if (PROFILE_HEX_RE.test(val)) {
    profileForm.value.avatarColor = val
  }
}

async function submitProfileUpdate() {
  if (profileSubmitting.value) return
  profileError.value = ''
  const phone = String(profileForm.value.phone || '').trim()
  const email = String(profileForm.value.email || '').trim()

  if (isTeacherProfile.value) {
    if (phone !== '' && !PROFILE_PHONE_RE.test(phone) && !PROFILE_LANDLINE_RE.test(phone)) {
      profileError.value = '联系电话格式不合法，请输入 11 位手机号、区号座机（如 0755-26946801）或留空'
      return
    }
  } else if (phone !== '' && !PROFILE_PHONE_RE.test(phone)) {
    profileError.value = '手机号格式不合法，请输入 11 位中国大陆手机号或留空'
    return
  }

  if (!email || email.length > 100 || !PROFILE_EMAIL_RE.test(email)) {
    profileError.value = '请输入有效的电子邮箱地址（不超过 100 个字符）'
    return
  }

  const payload = { phone, email }
  if (isTeacherProfile.value) {
    const officeLocation = String(profileForm.value.officeLocation || '').trim()
    if (!officeLocation || officeLocation.length > 80) {
      profileError.value = '办公地点不能为空且长度不能超过 80 个字符'
      return
    }
    payload.office_location = officeLocation
  } else {
    const color = String(profileForm.value.avatarColor || '').trim().toUpperCase()
    if (!PROFILE_HEX_RE.test(color)) {
      profileError.value = '头像主题色请使用 #RRGGBB 十六进制格式（例如 #182F53）'
      return
    }
    payload.avatar_color = color
  }

  profileSubmitting.value = true
  try {
    const res = await api.put('/api/auth/profile', payload)
    const serverUser = res?.user || res?.profile || null
    const baseUser = props.currentUser || authState.user || {}
    const preservedClassId = Number(
      authState.activeClassId || baseUser.active_class_id || baseUser.class_id || 1,
    )
    const mergedUser = {
      ...baseUser,
      ...(serverUser && typeof serverUser === 'object' ? serverUser : {}),
      phone: res?.phone !== undefined ? res.phone : payload.phone,
      email: res?.email !== undefined ? res.email : payload.email,
      ...(isTeacherProfile.value
        ? {
            office_room: res?.office_room ?? res?.office_location ?? payload.office_location,
            office_location: res?.office_location ?? res?.office_room ?? payload.office_location,
          }
        : {
            avatar_color: res?.avatar_color ?? payload.avatar_color,
          }),
      active_class_id: preservedClassId,
    }

    if (authState.mode === 'jwt' && authState.token) {
      setAuthSession({ token: authState.token, user: mergedUser })
    } else {
      authState.user = mergedUser
    }

    initialProfileForm.value = { ...profileForm.value }
    emit('profile-updated', mergedUser)
    emit('update:profileOpen', false)
    pushToast({
      type: 'success',
      title: '个人资料已更新',
      message: res?.message || '您的个人资料已保存并同步生效',
    })
  } catch (err) {
    const msg = extractErrorMessage(err, '保存个人资料失败，请检查输入信息后重试')
    if (msg) profileError.value = msg
  } finally {
    profileSubmitting.value = false
  }
}

const passwordSubmitting = ref(false)
const passwordError = ref('')
const passwordForm = ref({ oldPassword: '', newPassword: '', confirmPassword: '' })
const passwordVisible = ref({ old: false, new: false, confirm: false })

const isSandboxSession = computed(() => String(props.authMode || '').toLowerCase() === 'sandbox')

const isPasswordDirty = computed(() => {
  if (passwordSubmitting.value) return false
  const f = passwordForm.value
  return Boolean(f.oldPassword || f.newPassword || f.confirmPassword)
})

const passwordStrength = computed(() => {
  const pwd = String(passwordForm.value.newPassword || '')
  const hasMinLen = pwd.length >= 6
  const hasLetter = /[A-Za-z]/.test(pwd)
  const hasDigit = /\d/.test(pwd)
  const hasMixedCase = /[a-z]/.test(pwd) && /[A-Z]/.test(pwd)
  const hasSymbol = /[^A-Za-z0-9]/.test(pwd)

  if (!pwd) {
    return {
      level: 0,
      label: '未输入',
      tone: 'idle',
      checks: { hasMinLen, hasLetter, hasDigit },
    }
  }

  let level = 1
  const charClasses = [hasLetter, hasDigit, hasSymbol].filter(Boolean).length
  if (
    hasMinLen &&
    ((pwd.length >= 8 && (charClasses >= 3 || (hasMixedCase && hasDigit))) ||
      (pwd.length >= 10 && hasLetter && hasDigit))
  ) {
    level = 3
  } else if (hasMinLen && (charClasses >= 2 || pwd.length >= 10)) {
    level = 2
  }

  const metaMap = {
    1: { label: '弱', tone: 'weak' },
    2: { label: '中', tone: 'medium' },
    3: { label: '强', tone: 'strong' },
  }

  return {
    level,
    ...metaMap[level],
    checks: { hasMinLen, hasLetter, hasDigit },
  }
})

function resetPasswordVisibility() {
  passwordVisible.value = { old: false, new: false, confirm: false }
}

function resetPasswordState() {
  passwordError.value = ''
  passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
  resetPasswordVisibility()
}

function togglePasswordVisible(field) {
  if (!(field in passwordVisible.value)) return
  passwordVisible.value = {
    ...passwordVisible.value,
    [field]: !passwordVisible.value[field],
  }
}

function closePasswordModal() {
  if (passwordSubmitting.value) return
  resetPasswordState()
  emit('update:passwordOpen', false)
}

watch(
  () => props.passwordOpen,
  () => {
    resetPasswordState()
  },
  { immediate: true },
)

watch(
  passwordForm,
  () => {
    if (passwordError.value) passwordError.value = ''
  },
  { deep: true },
)

async function submitPasswordChange() {
  if (passwordSubmitting.value) return
  const { oldPassword: oldPwd, newPassword: newPwd, confirmPassword: confirmPwd } = passwordForm.value
  passwordError.value = ''

  if (!oldPwd) {
    passwordError.value = '请输入原密码'
    return
  }
  if (!newPwd || newPwd.length < 6) {
    passwordError.value = '新密码长度不能少于 6 位'
    return
  }
  if (newPwd !== confirmPwd) {
    passwordError.value = '两次输入的新密码不一致，请核对'
    return
  }
  if (newPwd === oldPwd) {
    passwordError.value = '新密码不能与原密码相同'
    return
  }

  passwordSubmitting.value = true
  try {
    const res = await api.put('/api/auth/password', { old_password: oldPwd, new_password: newPwd })
    const refreshedToken = String(res?.token || res?.access_token || '').trim()
    let mergedUser = null
    if (refreshedToken) {
      const baseUser = props.currentUser || authState.user || {}
      const preservedClassId = Number(
        authState.activeClassId || baseUser.active_class_id || baseUser.class_id || 1,
      )
      mergedUser = {
        ...baseUser,
        active_class_id: preservedClassId,
      }
      setAuthSession({ token: refreshedToken, user: mergedUser })
    }
    resetPasswordState()
    emit('password-updated', {
      token: refreshedToken || null,
      user: mergedUser,
      message: res?.message || '',
    })
    emit('update:passwordOpen', false)
    pushToast({
      type: 'success',
      title: '登录密码修改成功',
      message: refreshedToken
        ? '密码已更新，其他设备登录态已自动失效'
        : res?.message || '您的登录密码已更新，下次登录请使用新密码',
    })
  } catch (err) {
    const msg = extractErrorMessage(err, '修改登录密码失败，请核对原密码后重试')
    if (msg) passwordError.value = msg
  } finally {
    passwordSubmitting.value = false
  }
}
</script>

<template>
  <BaseModal
    :model-value="passwordOpen"
    :close-on-overlay="!passwordSubmitting"
    :dirty="isPasswordDirty"
    discard-message="已输入的密码内容尚未提交，关闭后将清空，确认放弃吗？"
    title="修改登录密码"
    subtitle="校验原密码后更新当前账号登录密码（不少于 6 位）"
    max-width="440px"
    @update:model-value="(val) => { if (!val) closePasswordModal() }"
  >
    <form id="change-password-form" class="pwd-modal-form" @submit.prevent="submitPasswordChange">
      <div v-if="isSandboxSession" class="pwd-sandbox-notice" role="note">
        <Info :size="15" :stroke-width="2" class="pwd-sandbox-icon" aria-hidden="true" />
        <span>当前为演示体验会话，修改密码会同步更新该账号登录凭据，建议仅在确认后操作</span>
      </div>

      <div class="field">
        <label class="field-label" for="pwd-old-input">原密码</label>
        <div class="pwd-input-wrap">
          <input
            id="pwd-old-input"
            v-model="passwordForm.oldPassword"
            :type="passwordVisible.old ? 'text' : 'password'"
            class="ed-input pwd-input-with-eye"
            autocomplete="current-password"
            placeholder="请输入当前登录密码"
            :disabled="passwordSubmitting"
            required
          />
          <button
            type="button"
            class="pwd-eye-btn"
            :aria-label="passwordVisible.old ? '隐藏原密码' : '显示原密码'"
            :aria-pressed="passwordVisible.old"
            :disabled="passwordSubmitting"
            @click="togglePasswordVisible('old')"
          >
            <EyeOff v-if="passwordVisible.old" :size="15" :stroke-width="2" aria-hidden="true" />
            <Eye v-else :size="15" :stroke-width="2" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="pwd-new-input">新密码</label>
        <div class="pwd-input-wrap">
          <input
            id="pwd-new-input"
            v-model="passwordForm.newPassword"
            :type="passwordVisible.new ? 'text' : 'password'"
            class="ed-input pwd-input-with-eye"
            autocomplete="new-password"
            placeholder="请输入新密码（至少 6 位，建议含字母与数字）"
            :disabled="passwordSubmitting"
            required
          />
          <button
            type="button"
            class="pwd-eye-btn"
            :aria-label="passwordVisible.new ? '隐藏新密码' : '显示新密码'"
            :aria-pressed="passwordVisible.new"
            :disabled="passwordSubmitting"
            @click="togglePasswordVisible('new')"
          >
            <EyeOff v-if="passwordVisible.new" :size="15" :stroke-width="2" aria-hidden="true" />
            <Eye v-else :size="15" :stroke-width="2" aria-hidden="true" />
          </button>
        </div>

        <div class="pwd-strength-box" aria-live="polite">
          <div class="pwd-strength-head">
            <span class="pwd-strength-caption">密码强度</span>
            <span
              class="pwd-strength-tag"
              :class="`is-${passwordStrength.tone}`"
            >
              {{ passwordStrength.label }}
            </span>
          </div>
          <div class="pwd-strength-bars" aria-hidden="true">
            <span
              class="pwd-strength-seg"
              :class="{ [`is-${passwordStrength.tone}`]: passwordStrength.level >= 1 }"
            ></span>
            <span
              class="pwd-strength-seg"
              :class="{ [`is-${passwordStrength.tone}`]: passwordStrength.level >= 2 }"
            ></span>
            <span
              class="pwd-strength-seg"
              :class="{ [`is-${passwordStrength.tone}`]: passwordStrength.level >= 3 }"
            ></span>
          </div>
          <ul class="pwd-rules-list" role="list">
            <li class="pwd-rule-item" :class="{ 'is-met': passwordStrength.checks.hasMinLen }">
              <Check :size="12" :stroke-width="2.4" class="pwd-rule-icon" aria-hidden="true" />
              <span>长度 ≥ 6 位</span>
            </li>
            <li class="pwd-rule-item" :class="{ 'is-met': passwordStrength.checks.hasLetter }">
              <Check :size="12" :stroke-width="2.4" class="pwd-rule-icon" aria-hidden="true" />
              <span>包含字母</span>
            </li>
            <li class="pwd-rule-item" :class="{ 'is-met': passwordStrength.checks.hasDigit }">
              <Check :size="12" :stroke-width="2.4" class="pwd-rule-icon" aria-hidden="true" />
              <span>包含数字</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="pwd-confirm-input">确认新密码</label>
        <div class="pwd-input-wrap">
          <input
            id="pwd-confirm-input"
            v-model="passwordForm.confirmPassword"
            :type="passwordVisible.confirm ? 'text' : 'password'"
            class="ed-input pwd-input-with-eye"
            autocomplete="new-password"
            placeholder="请再次输入新密码"
            :disabled="passwordSubmitting"
            required
          />
          <button
            type="button"
            class="pwd-eye-btn"
            :aria-label="passwordVisible.confirm ? '隐藏确认密码' : '显示确认密码'"
            :aria-pressed="passwordVisible.confirm"
            :disabled="passwordSubmitting"
            @click="togglePasswordVisible('confirm')"
          >
            <EyeOff v-if="passwordVisible.confirm" :size="15" :stroke-width="2" aria-hidden="true" />
            <Eye v-else :size="15" :stroke-width="2" aria-hidden="true" />
          </button>
        </div>
      </div>

      <p v-if="passwordError" class="pwd-form-error" role="alert">
        {{ passwordError }}
      </p>
    </form>

    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="passwordSubmitting"
        @click="closePasswordModal"
      >
        取消
      </button>
      <button
        type="submit"
        form="change-password-form"
        class="ed-btn ed-btn--accent ed-btn--sm"
        :disabled="passwordSubmitting"
        :aria-busy="passwordSubmitting"
      >
        {{ passwordSubmitting ? '正在保存…' : '确认修改' }}
      </button>
    </template>
  </BaseModal>

  <BaseModal
    :model-value="profileOpen"
    :close-on-overlay="!profileSubmitting"
    :dirty="isProfileDirty"
    discard-message="个人资料修改尚未保存，关闭后修改内容将丢失，确认放弃吗？"
    title="个人资料设置"
    :subtitle="
      isTeacherProfile
        ? '维护本人联系电话、校园邮箱与办公地点信息'
        : '维护本人联系方式、校园邮箱与个人头像主题色'
    "
    max-width="460px"
    @update:model-value="(val) => { if (!val) closeProfileModal() }"
  >
    <form id="edit-profile-form" class="profile-modal-form" @submit.prevent="submitProfileUpdate">
      <div class="profile-identity-strip">
        <span
          class="profile-avatar-badge"
          :style="{ backgroundColor: profileAvatarPreview }"
          aria-hidden="true"
        >
          {{ profileAvatarInitial }}
        </span>
        <div class="profile-identity-copy">
          <div class="profile-identity-top">
            <strong class="profile-identity-name">{{ profileIdentity.name }}</strong>
            <span class="profile-identity-role">{{ profileIdentity.identity }}</span>
          </div>
          <div class="profile-identity-sub tabular-nums">
            {{ profileIdentity.accountLabel }} {{ profileIdentity.accountNo }}
          </div>
        </div>
      </div>

      <div class="field">
        <label class="field-label" for="profile-phone-input">
          {{ isTeacherProfile ? '联系电话（选填）' : '手机号码（选填）' }}
        </label>
        <input
          id="profile-phone-input"
          v-model="profileForm.phone"
          type="tel"
          class="ed-input tabular-nums"
          autocomplete="tel"
          maxlength="20"
          :placeholder="
            isTeacherProfile
              ? '11 位手机号或区号座机（如 0755-26946801），可留空'
              : '请输入 11 位中国大陆手机号，可留空'
          "
          :disabled="profileSubmitting"
        />
      </div>

      <div class="field">
        <label class="field-label" for="profile-email-input">电子邮箱</label>
        <input
          id="profile-email-input"
          v-model="profileForm.email"
          type="email"
          class="ed-input"
          autocomplete="email"
          maxlength="100"
          placeholder="请输入有效邮箱（如 name@szu.edu.cn）"
          :disabled="profileSubmitting"
          required
        />
      </div>

      <div v-if="isTeacherProfile" class="field">
        <label class="field-label" for="profile-office-input">办公地点</label>
        <input
          id="profile-office-input"
          v-model="profileForm.officeLocation"
          type="text"
          class="ed-input"
          maxlength="80"
          placeholder="例如：深圳大学沧海校区致真楼 L1-1015"
          :disabled="profileSubmitting"
          required
        />
      </div>

      <div v-else class="field">
        <span class="field-label">头像主题色</span>
        <div class="profile-color-presets" role="group" aria-label="预设深大与AI学术色快选">
          <button
            v-for="preset in PROFILE_AVATAR_PRESETS"
            :key="preset.hex"
            type="button"
            class="profile-swatch-btn"
            :class="{ 'is-selected': normalizedProfileColor === preset.hex }"
            :aria-pressed="normalizedProfileColor === preset.hex"
            :aria-label="`${preset.label} ${preset.hex}`"
            :title="`${preset.label}（${preset.hex}）`"
            :disabled="profileSubmitting"
            @click="selectProfileColor(preset.hex)"
          >
            <span class="profile-swatch-dot" :style="{ backgroundColor: preset.hex }"></span>
          </button>
        </div>
        <div class="profile-color-custom">
          <label class="profile-color-picker-wrap" title="打开自定义取色盘">
            <input
              type="color"
              class="profile-color-picker"
              :value="normalizedProfileColor"
              :disabled="profileSubmitting"
              aria-label="自定义取色盘"
              @input="handleProfileColorPicker"
            />
            <span
              class="profile-color-chip"
              :style="{ backgroundColor: normalizedProfileColor }"
              aria-hidden="true"
            ></span>
          </label>
          <input
            id="profile-color-input"
            v-model="profileForm.avatarColor"
            type="text"
            class="ed-input profile-color-hex tabular-nums"
            maxlength="7"
            placeholder="#182F53"
            aria-label="自定义十六进制色值"
            :disabled="profileSubmitting"
          />
        </div>
      </div>

      <p v-if="profileError" class="pwd-form-error" role="alert">
        {{ profileError }}
      </p>
    </form>

    <template #footer>
      <button
        type="button"
        class="ed-btn ed-btn--outline ed-btn--sm"
        :disabled="profileSubmitting"
        @click="closeProfileModal"
      >
        取消
      </button>
      <button
        type="submit"
        form="edit-profile-form"
        class="ed-btn ed-btn--accent ed-btn--sm"
        :disabled="profileSubmitting"
        :aria-busy="profileSubmitting"
      >
        {{ profileSubmitting ? '正在保存…' : '保存资料' }}
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.pwd-modal-form,
.profile-modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.pwd-sandbox-notice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  background-color: var(--brass-soft);
  border: 1px solid var(--brass-border);
  border-top: 2px solid var(--brass);
  color: var(--ink-secondary);
  font-size: 12.5px;
  line-height: 1.5;
}

.pwd-sandbox-icon {
  color: var(--brass);
  flex-shrink: 0;
  margin-top: 2px;
}

.pwd-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.pwd-input-with-eye {
  width: 100%;
  padding-right: 40px;
}

.pwd-eye-btn {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-muted);
  background-color: transparent;
  cursor: pointer;
  transition:
    color 150ms var(--ease-editorial),
    background-color 150ms var(--ease-editorial);
}

.pwd-eye-btn:hover:not(:disabled) {
  color: var(--ink-primary);
  background-color: var(--bg-subtle);
}

.pwd-eye-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.pwd-eye-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.pwd-strength-box {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 4px;
  padding: 9px 11px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
}

.pwd-strength-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pwd-strength-caption {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
}

.pwd-strength-tag {
  font-size: 12px;
  font-weight: 700;
  line-height: 1.2;
}

.pwd-strength-tag.is-idle {
  color: var(--ink-muted);
}

.pwd-strength-tag.is-weak {
  color: var(--danger);
}

.pwd-strength-tag.is-medium {
  color: var(--brass);
}

.pwd-strength-tag.is-strong {
  color: var(--jade);
}

.pwd-strength-bars {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 5px;
}

.pwd-strength-seg {
  height: 4px;
  background-color: var(--bg-muted);
  transition: background-color 180ms var(--ease-editorial);
}

.pwd-strength-seg.is-weak {
  background-color: var(--danger);
}

.pwd-strength-seg.is-medium {
  background-color: var(--brass);
}

.pwd-strength-seg.is-strong {
  background-color: var(--jade);
}

.pwd-rules-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.pwd-rule-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--ink-muted);
  transition: color 150ms var(--ease-editorial);
}

.pwd-rule-icon {
  opacity: 0.42;
  flex-shrink: 0;
  transition: opacity 150ms var(--ease-editorial);
}

.pwd-rule-item.is-met {
  color: var(--jade);
  font-weight: 600;
}

.pwd-rule-item.is-met .pwd-rule-icon {
  opacity: 1;
}

.profile-identity-strip {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 13px;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-top: 2px solid var(--accent);
}

.profile-avatar-badge {
  width: 38px;
  height: 38px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: #FFFFFF;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.02em;
  border: 1px solid rgba(20, 28, 38, 0.14);
  transition: background-color 160ms var(--ease-out-quart);
}

.profile-identity-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.profile-identity-top {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.profile-identity-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.profile-identity-role {
  padding: 1px 7px;
  border: 1px solid var(--accent-border);
  background-color: var(--surface-card);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.4;
  white-space: nowrap;
  flex-shrink: 0;
}

.profile-identity-sub {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-secondary);
}

.profile-color-presets {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.profile-swatch-btn {
  width: 30px;
  height: 30px;
  padding: 3px;
  border: 1px solid var(--border-default);
  border-radius: 50%;
  background-color: var(--surface-card);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    border-color 140ms var(--ease-out-quart),
    transform 120ms var(--ease-out-quart),
    box-shadow 140ms var(--ease-out-quart);
}

.profile-swatch-btn:hover:not(:disabled) {
  border-color: var(--ink-primary);
  transform: scale(1.06);
}

.profile-swatch-btn.is-selected {
  border-color: var(--ink-primary);
  box-shadow: 0 0 0 2px rgba(20, 28, 38, 0.16);
}

.profile-swatch-dot {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  display: block;
}

.profile-color-custom {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.profile-color-picker-wrap {
  position: relative;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border: 1px solid var(--border-default);
  background-color: var(--surface-card);
  padding: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.profile-color-picker {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.profile-color-chip {
  width: 100%;
  height: 100%;
  display: block;
  border: 1px solid rgba(20, 28, 38, 0.14);
}

.profile-color-hex {
  font-family: var(--font-mono);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.pwd-form-error {
  margin: 0;
  padding: 9px 11px;
  border: 1px solid var(--danger-border);
  border-top: 2px solid var(--danger);
  background-color: var(--danger-soft);
  color: var(--accent-ink);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
}

@media (prefers-reduced-motion: reduce) {
  .pwd-eye-btn,
  .pwd-strength-seg,
  .pwd-rule-item,
  .pwd-rule-icon,
  .profile-avatar-badge,
  .profile-swatch-btn {
    transition-duration: 0.01ms !important;
  }

  .profile-swatch-btn:hover:not(:disabled) {
    transform: none;
  }
}
</style>
