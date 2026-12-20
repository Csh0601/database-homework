import { computed, toValue } from 'vue'
import { authState, getActivePersona } from '../api/client.js'

const VALID_ROLES = new Set(['TEACHER', 'COMMITTEE', 'STUDENT'])
const IDENTITY_KEYS = [
  'role',
  'account',
  'account_no',
  'accountNo',
  'student_no',
  'teacher_no',
  'student_id',
  'teacher_id',
  'committee_id',
  'user_id',
]

function toPositiveId(val) {
  if (val === undefined || val === null || val === '') return null
  const num = Number(val)
  return Number.isFinite(num) && num > 0 ? num : null
}

function hasIdentityPayload(obj) {
  return Boolean(obj && typeof obj === 'object' && IDENTITY_KEYS.some((k) => Boolean(obj[k])))
}

function unwrapUserObject(raw) {
  if (!raw || typeof raw !== 'object') return null
  const candidate = 'currentUser' in raw ? raw.currentUser : raw
  if (!candidate || typeof candidate !== 'object') return null
  return candidate.user && typeof candidate.user === 'object' ? candidate.user : candidate
}

export function useCurrentUser(propsOrGetter) {
  const resolvedUser = computed(() => {
    const fromProp = unwrapUserObject(toValue(propsOrGetter))
    if (hasIdentityPayload(fromProp)) return fromProp

    if (authState.mode === 'jwt' && authState.user) {
      const fromJwt = unwrapUserObject(authState.user)
      if (hasIdentityPayload(fromJwt)) return fromJwt
    }

    return getActivePersona()
  })

  const userRole = computed(() => {
    const u = resolvedUser.value
    const rawRole = String(u?.role || '').trim().toUpperCase()
    if (VALID_ROLES.has(rawRole)) return rawRole
    if (u?.is_teacher || toPositiveId(u?.teacher_id)) return 'TEACHER'
    if (u?.is_committee || toPositiveId(u?.committee_id)) return 'COMMITTEE'
    return 'STUDENT'
  })

  const isTeacher = computed(() => userRole.value === 'TEACHER')
  const isCommittee = computed(() => userRole.value === 'COMMITTEE')
  const isStudent = computed(() => userRole.value === 'STUDENT')
  const isStudentOrCommittee = computed(
    () =>
      userRole.value === 'STUDENT' ||
      userRole.value === 'COMMITTEE' ||
      Boolean(toPositiveId(resolvedUser.value?.student_id)),
  )

  const myStudentId = computed(() => {
    const u = resolvedUser.value
    if (!u) return null
    const explicit = toPositiveId(u.student_id)
    if (explicit !== null) return explicit
    return userRole.value !== 'TEACHER' ? toPositiveId(u.user_id) : null
  })

  const myTeacherId = computed(() => {
    const u = resolvedUser.value
    if (!u) return null
    const explicit = toPositiveId(u.teacher_id)
    if (explicit !== null) return explicit
    return userRole.value === 'TEACHER' ? toPositiveId(u.user_id) : null
  })

  const myCommitteeId = computed(() => toPositiveId(resolvedUser.value?.committee_id))

  const myAccountNo = computed(() => {
    const u = resolvedUser.value
    if (!u) return ''
    return String(
      u.student_no || u.teacher_no || u.account_no || u.account || u.accountNo || u.username || '',
    ).trim()
  })

  const myDisplayName = computed(() => {
    const name = resolvedUser.value?.real_name || resolvedUser.value?.name
    return name ? String(name).trim() : '当前用户'
  })

  const myPositionName = computed(() => {
    const u = resolvedUser.value
    if (!u) return '深大AI荣誉班成员'
    const label = u.position_name || u.duty || u.title || u.role_label || u.roleName
    if (label) return String(label).trim()
    if (userRole.value === 'TEACHER') return '人工智能学院指导教师'
    if (userRole.value === 'COMMITTEE') return '人工智能荣誉班班委'
    return '人工智能荣誉班学生'
  })

  return {
    resolvedUser,
    userRole,
    isTeacher,
    isCommittee,
    isStudent,
    isStudentOrCommittee,
    myStudentId,
    myTeacherId,
    myCommitteeId,
    myAccountNo,
    myDisplayName,
    myPositionName,
  }
}

export default useCurrentUser
